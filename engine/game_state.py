from __future__ import annotations

import copy
import logging
import random
import re
import threading
from typing import Any

from engine.access import get_exit_doors
from engine.constants import (
    ATTR_DESC,
    ATTR_MATTER,
    ATTR_NAME,
    ATTR_TEMP,
    LOC_INVENTORY,
    LOC_VOID,
    MATTER_SOLID,
    STATE_BROKEN,
    STATE_SABOTAGED,
)
from engine.schema import (
    EventData,
    GameSnapshot,
    LogEntry,
    NPCData,
    ObjectData,
    RecipeData,
    RoomData,
)
from engine.systems.acoustics import AcousticsSystem
from engine.systems.ai import AISystem
from engine.systems.crafting import CraftResult, CraftingSystem
from engine.systems.dialogue_system import DialogueSystem
from engine.systems.effect_processor import EffectProcessingError, EffectProcessor
from engine.systems.narrative_tree import NarrativeTreeManager
from engine.systems.event_manager import EventManager
from engine.systems.object_behavior import ObjectBehaviorSystem
from engine.systems.pathfinder import Pathfinder
from engine.systems.quest_manager import QuestManager
from engine.strings import Texts


logger = logging.getLogger(__name__)
SAVE_SCHEMA_VERSION: int = 2


class GameState:
    def __init__(
        self,
        config: dict[str, Any],
        silent: bool = False,
        transfer_state: dict[str, Any] | None = None,
    ) -> None:
        self.config: dict[str, Any] = config
        self.silent: bool = silent
        self.lock: threading.RLock = threading.RLock()
        self.rng: random.Random = random.Random()

        self.time: int = 0
        self.weather: str = str(
            config.get("settings", {}).get("weather")
            or config.get("meta", {}).get("weather")
            or "clear"
        )
        self.logs: list[LogEntry] = []
        self.pending_chapter_load: str | None = None
        self.hidden_in: str | None = None
        self.elevation: int = 0
        self.stability: float = 100
        self.game_over: bool = False
        self.last_subject_id: str | None = None
        self.disambiguation: dict[str, Any] | None = None
        self.pending_interaction: dict[str, Any] | None = None
        self.dialogue_active: bool = False
        self.dialogue_partner: NPCData | None = None
        self.knowledge: set[str] = set()

        self.rooms: dict[str, RoomData] = copy.deepcopy(config["rooms"])
        self.npcs: list[NPCData] = copy.deepcopy(config["npcs"])
        self.matrix: list[EventData] = copy.deepcopy(config.get("narrative_matrix", []))
        self.dynamic_events: list[EventData] = copy.deepcopy(config.get("events", []))
        self.objects: dict[str, ObjectData] = copy.deepcopy(config["objects"])
        self.combinations: list[RecipeData] = copy.deepcopy(config.get("combinations", []))

        start_room = config.get("meta", {}).get("start_room")
        self.location: str = start_room if start_room in self.rooms else LOC_VOID
        self.visit_room(self.location)

        if transfer_state:
            self.apply_transfer_state(transfer_state)

        for npc in self.npcs:
            self._prepare_npc_state(npc)
        for obj in self.objects.values():
            obj.setdefault(ATTR_TEMP, 20)
            obj.setdefault(ATTR_MATTER, MATTER_SOLID)

        self.effects: EffectProcessor = EffectProcessor(self)
        self.dialogue_system: DialogueSystem = DialogueSystem(self)
        self.crafting: CraftingSystem = CraftingSystem(self)
        self.pathfinder: Pathfinder = Pathfinder(self)
        self.ai: AISystem = AISystem(self)
        self.object_behavior: ObjectBehaviorSystem = ObjectBehaviorSystem(self)
        self.acoustics: AcousticsSystem = AcousticsSystem(self)
        self.quests: QuestManager = QuestManager(self)
        self.quests.load_definitions(config.get("quests", {}))
        self.events: EventManager = EventManager(self)
        self.events.load_events(self.matrix + self.dynamic_events)
        if transfer_state:
            fired_ids = set(transfer_state.get("fired_common_event_ids", []))
            common_ids_cfg = config.get("common_event_ids")
            if common_ids_cfg is not None:
                fired_ids &= set(common_ids_cfg)
            for event in self.events.events:
                if event.get("id") in fired_ids:
                    event["triggered"] = True
        self.trees: NarrativeTreeManager = NarrativeTreeManager(self)
        self.trees.load_definitions(
            config.get("narrative_trees", {}),
            transfer_trees=transfer_state.get("trees") if transfer_state else None,
        )

        if not self.silent:
            intro = config.get("meta", {}).get("intro")
            if isinstance(intro, str) and intro.strip():
                self.log("story", intro.strip())
            self.events.update()
            self.trees.update()

    def export_transfer_state(self) -> dict[str, Any]:
        """Export carried inventory items, knowledge, time, and stability for chapter linking."""

        with self.lock:
            held: list[ObjectData] = []
            for obj in self.objects.values():
                location = obj.get("location")
                visited: set[str] = set()
                while location in self.objects and location not in visited:
                    visited.add(location)
                    location = self.objects[location].get("location")
                if location == LOC_INVENTORY:
                    held.append(copy.deepcopy(obj))

            common_ids_cfg = self.config.get("common_event_ids")
            allowed_common_ids = (
                set(common_ids_cfg) if common_ids_cfg is not None else None
            )
            fired_ids = [
                str(ev["id"])
                for ev in self.events.events
                if ev.get("triggered")
                and ev.get("id")
                and (allowed_common_ids is None or ev["id"] in allowed_common_ids)
            ]
            persisted_objects: dict[str, dict[str, Any]] = {}
            for obj_id, obj in self.objects.items():
                if not obj.get("persist_across_chapters") or obj.get("location") == LOC_INVENTORY:
                    continue
                snapshot_fields: dict[str, Any] = {}
                for field in ("state", "is_open", "is_locked", "desc", "name", "_orig_desc", "location"):
                    if field in obj:
                        snapshot_fields[field] = copy.deepcopy(obj[field])  # type: ignore[literal-required]
                if snapshot_fields:
                    persisted_objects[obj_id] = snapshot_fields
            room_states: dict[str, str] = {
                rid: str(r["state"])
                for rid, r in self.rooms.items()
                if isinstance(r.get("state"), str) and r["state"]
            }
            return {
                "knowledge": sorted(self.knowledge),
                "time": self.time,
                "weather": self.weather,
                "stability": self.stability,
                "inventory_objects": held,
                "fired_common_event_ids": fired_ids,
                "persisted_objects": persisted_objects,
                "room_states": room_states,
                "trees": self.trees.export_transfer_trees(),
                "recent_logs": list(self.logs[-5:]),
            }

    def apply_transfer_state(self, transfer_state: dict[str, Any]) -> None:
        """Merge carried inventory items and player state from a previous episode."""

        with self.lock:
            self.knowledge = set(transfer_state.get("knowledge", set()))
            clock_start = self.config.get("meta", {}).get("clock_start_minutes")
            if clock_start is None:
                self.time = int(transfer_state.get("time", self.time))
            transferred_weather = transfer_state.get("weather")
            if (
                isinstance(transferred_weather, str)
                and transferred_weather
                and not self.config.get("settings", {}).get("weather")
                and not self.config.get("meta", {}).get("weather")
            ):
                self.weather = transferred_weather
            self.stability = float(transfer_state.get("stability", self.stability))
            for entry in transfer_state.get("recent_logs", []):
                if isinstance(entry, dict) and "text" in entry:
                    self.logs.append(copy.deepcopy(entry))  # type: ignore[arg-type]
            for old_item in transfer_state.get("inventory_objects", []):
                item_id = old_item.get("id")
                if not item_id:
                    continue
                if item_id in self.objects:
                    target_obj = self.objects[item_id]
                    if target_obj.get("type") == "fixture":
                        continue
                    target_obj["location"] = old_item.get("location", LOC_INVENTORY)
                    for state_key in (
                        "is_open",
                        "is_locked",
                        "state",
                        "count",
                        ATTR_TEMP,
                        ATTR_NAME,
                        ATTR_DESC,
                        "jammed",
                    ):
                        if state_key in old_item:
                            target_obj[state_key] = copy.deepcopy(old_item[state_key])  # type: ignore[literal-required]
                else:
                    self.objects[item_id] = copy.deepcopy(old_item)

            for room_id, r_state in transfer_state.get("room_states", {}).items():
                if room_id in self.rooms and not self.rooms[room_id].get("state"):
                    self.rooms[room_id]["state"] = str(r_state)

            for obj_id, saved_fields in transfer_state.get("persisted_objects", {}).items():
                target_obj = self.objects.get(obj_id)
                if not target_obj or target_obj.get("location") == LOC_INVENTORY:
                    continue
                if not isinstance(saved_fields, dict):
                    continue
                for state_key in ("state", "is_open", "is_locked", "desc", "name", "_orig_desc"):
                    if state_key in saved_fields:
                        target_obj[state_key] = copy.deepcopy(saved_fields[state_key])  # type: ignore[literal-required]
                saved_loc = saved_fields.get("location")
                if isinstance(saved_loc, str) and saved_loc != LOC_INVENTORY and (
                    saved_loc in self.rooms or saved_loc in self.objects or saved_loc == LOC_VOID
                ):
                    target_obj["location"] = saved_loc

    def _prepare_npc_state(self, npc: NPCData) -> None:
        states = npc.get("states", {})
        if not states:
            return
        if "state" not in npc:
            npc["state"] = npc.get("initial_state", next(iter(states)))

        managed_keys: set[str] = set()
        for state_data in states.values():
            managed_keys.update(state_data.get("behavior", {}))
            managed_keys.update(state_data.get("visuals", {}))
        npc["_state_managed_keys"] = sorted(managed_keys)
        npc["_state_base_values"] = {
            key: copy.deepcopy(npc[key]) for key in managed_keys if key in npc  # type: ignore[literal-required]
        }
        npc["_state_missing_keys"] = [key for key in managed_keys if key not in npc]
        self._hydrate_npc(npc)

    def _hydrate_npc(self, npc: NPCData) -> None:
        states = npc.get("states", {})
        if not states:
            return
        state = npc.get("state")
        if state not in states:
            raise ValueError(f"NPC '{npc.get('id')}' hat unbekannten Zustand '{state}'.")

        for key in npc.get("_state_managed_keys", []):
            if key in npc.get("_state_base_values", {}):
                npc[key] = copy.deepcopy(npc["_state_base_values"][key])  # type: ignore[literal-required]
            else:
                npc.pop(key, None)  # type: ignore[misc]
        state_data = states[state]
        for section in ("behavior", "visuals"):
            for key, value in state_data.get(section, {}).items():  # type: ignore[literal-required]
                npc[key] = copy.deepcopy(value)  # type: ignore[literal-required]

    def set_npc_state(self, npc: NPCData, new_state: str | None) -> None:
        with self.lock:
            if npc.get("states") and new_state not in npc["states"]:
                raise ValueError(f"NPC '{npc.get('id')}': Zustand '{new_state}' fehlt.")
            if new_state is not None:
                npc["state"] = new_state
            self._hydrate_npc(npc)

    def clone(self) -> GameState:
        with self.lock:
            clone = GameState(self.config, silent=True)
            clone.rng = random.Random(self.rng.randrange(1 << 30))
            if not clone.deserialize_state(self.serialize_state(), allow_chapter_mismatch=False):
                raise ValueError("GameState konnte nicht geklont werden.")
            clone.silent = True
            return clone

    def visit_room(self, room_id: str) -> None:
        with self.lock:
            if room_id in self.rooms:
                self.rooms[room_id]["visited"] = True

    def _substitute_room_placeholders(self, text: str) -> str:
        def replace_match(match: re.Match[str]) -> str:
            key = match.group(1)
            obj = self.objects.get(key)
            if obj:
                display = obj[ATTR_NAME]
                if obj.get("state") == STATE_SABOTAGED:
                    display += Texts.STATE_TAG_SABOTAGED
                elif obj.get("state") == STATE_BROKEN:
                    display += Texts.STATE_TAG_BROKEN
                elif obj.get("type") == "container" and not obj.get("hide_container_tag"):
                    if obj.get("is_open"):
                        display += Texts.STATE_TAG_OPEN
                    else:
                        display += (
                            Texts.STATE_TAG_LOCKED
                            if obj.get("is_locked")
                            else Texts.STATE_TAG_CLOSED
                        )
                return display
            target_room = self.rooms.get(key)
            return target_room[ATTR_NAME] if target_room else f"ERROR:{key}"

        return re.sub(r"\{(\w+)\}", replace_match, text)

    def _select_variant_text(
        self, variants: Any, default_text: str
    ) -> str:
        if not isinstance(variants, list) or not variants or not hasattr(self, "events"):
            return default_text
        sorted_variants = sorted(
            (v for v in variants if isinstance(v, dict)),
            key=lambda v: int(v.get("priority", 0)),
            reverse=True,
        )
        for variant in sorted_variants:
            cond = variant.get("condition")
            if cond is not None and self.events.evaluate_condition(cond):
                text = variant.get("text")
                if isinstance(text, str):
                    return text
        return default_text

    def _collect_addon_texts(self, addons: Any) -> list[str]:
        if not isinstance(addons, list) or not addons or not hasattr(self, "events"):
            return []
        collected: list[str] = []
        for addon in addons:
            if not isinstance(addon, dict):
                continue
            cond = addon.get("condition")
            text = addon.get("text")
            if cond is not None and isinstance(text, str) and text and self.events.evaluate_condition(cond):
                collected.append(text)
        return collected

    def render_room_desc(self, room_id: str) -> str:
        with self.lock:
            if self.hidden_in:
                container = self.objects.get(self.hidden_in)
                name = container[ATTR_NAME] if container else Texts.STATE_HIDDEN_CONTAINER_FALLBACK
                return Texts.STATE_HIDDEN_DESC.format(name=name)

            room = self.rooms.get(room_id)
            if not room:
                return f"ERROR: Raum '{room_id}' nicht gefunden."

            base_desc = self._select_variant_text(
                room.get("desc_variants"), str(room.get(ATTR_DESC, ""))
            )
            description = self._substitute_room_placeholders(base_desc)
            addons = self._collect_addon_texts(room.get("desc_addons"))
            if addons:
                addon_block = " ".join(self._substitute_room_placeholders(a) for a in addons)
                description = f"{description} {addon_block}".strip() if description else addon_block
            if self.elevation > 0:
                description += Texts.STATE_ELEVATION_NOTE.format(level=self.elevation)
            return description

    def render_object_desc(self, obj: ObjectData) -> str:
        with self.lock:
            if (
                (obj.get("openable") or obj.get("type") == "container")
                and obj.get("is_open")
                and obj.get("open_desc")
            ):
                base_desc = str(obj["open_desc"])
            else:
                base_desc = self._select_variant_text(
                    obj.get("desc_variants"), str(obj.get(ATTR_DESC, Texts.LOOK_DEFAULT))
                )
            addons = self._collect_addon_texts(obj.get("desc_addons"))
            if addons:
                addon_block = " ".join(addons)
                return f"{base_desc} {addon_block}".strip() if base_desc else addon_block
            return base_desc

    def get_room_img(self, room_id: str) -> str:
        with self.lock:
            room = self.rooms.get(room_id)
            if not room:
                return "???"
            variants = room.get("img_variants")
            if isinstance(variants, list) and variants and hasattr(self, "events"):
                sorted_variants = sorted(
                    (v for v in variants if isinstance(v, dict)),
                    key=lambda v: int(v.get("priority", 0)),
                    reverse=True,
                )
                for variant in sorted_variants:
                    cond = variant.get("condition")
                    img = variant.get("img")
                    if cond is not None and isinstance(img, str) and img and self.events.evaluate_condition(cond):
                        return img
            return str(room.get("img", "???"))

    def log(self, type_str: str, text: Any) -> None:
        if self.silent:
            return
        with self.lock:
            self.logs.append({"type": type_str, "text": str(text), "turn": self.time})

    def get_logs(self) -> list[LogEntry]:
        with self.lock:
            return list(self.logs)

    def get_snapshot(self) -> GameSnapshot:
        with self.lock:
            room = self.rooms.get(self.location)
            partner_name = None
            partner_img = None
            if self.dialogue_active and self.dialogue_partner:
                partner_name = self.dialogue_partner[ATTR_NAME]
                partner_img = self.dialogue_partner.get("img")
            present_npcs: list[str] = []
            present_npc_imgs: list[str] = []
            for npc in self.npcs:
                if npc.get("location") != self.location or npc.get("alive") is False:
                    continue
                npc_level = int(npc.get("level", 0))
                display_name = (
                    self.ai.get_display_name(npc)
                    if hasattr(self, "ai")
                    else str(npc[ATTR_NAME])
                )
                label = display_name
                if npc_level > self.elevation:
                    label += Texts.LEVEL_INFO_UP.format(level=npc_level)
                elif npc_level < self.elevation:
                    label += Texts.LEVEL_INFO_DOWN.format(level=npc_level)
                present_npcs.append(label)
                npc_img = npc.get("img")
                if (
                    display_name == str(npc[ATTR_NAME])
                    and isinstance(npc_img, str)
                    and npc_img
                ):
                    present_npc_imgs.append(npc_img)
            active_quest_info: str | None = None
            if hasattr(self, "quests") and hasattr(self.quests, "states"):
                for q_id, q_state in self.quests.states.items():
                    if q_state.get("status") == "active":
                        q_def = self.quests.definitions.get(q_id, {})
                        title = q_def.get("title", q_id)
                        stage_num = q_state.get("stage", 0)
                        stage_desc = q_def.get("stages", {}).get(stage_num, "")
                        active_quest_info = f"{title}: {stage_desc}" if stage_desc else title
                        break

            visible_exits = list(room.get("exits", {}).keys()) if room else []

            raw_minimap = self.config.get("minimap", False)
            if isinstance(raw_minimap, dict):
                minimap_enabled = bool(raw_minimap.get("enabled", False))
                minimap_position = str(raw_minimap.get("position", "left_of_graphic"))
            else:
                minimap_enabled = bool(raw_minimap)
                minimap_position = "left_of_graphic"

            npc_rooms = {
                str(n.get("location"))
                for n in self.npcs
                if isinstance(n.get("location"), str) and not n.get("remote_comms")
            }
            visible_rooms = self._visible_minimap_rooms()
            visited_room_ids = {
                rid
                for rid, rdata in self.rooms.items()
                if rdata.get("visited") or rid == self.location
            }
            audible_noise_rooms = self._audible_noise_rooms(
                visited_room_ids=visited_room_ids,
                visible_rooms=visible_rooms,
            )
            room_elevations: dict[str, set[int]] = {}
            for obj in self.objects.values():
                obj_loc = obj.get("location")
                if obj_loc in self.rooms and obj.get("climbable"):
                    try:
                        target_elev = int(obj.get("target_elevation", 0))
                    except (TypeError, ValueError):
                        target_elev = 0
                    if target_elev != 0:
                        room_elevations.setdefault(str(obj_loc), set()).add(target_elev)

            visited_rooms: dict[str, dict[str, Any]] = {}
            for rid, rdata in self.rooms.items():
                if rid in visited_room_ids:
                    tags = rdata.get("tags") or []
                    is_outdoor = bool(
                        rdata.get("outdoor", False)
                        or "outdoor" in tags
                        or "outside" in tags
                    )
                    visited_rooms[rid] = {
                        "name": rdata.get(ATTR_NAME, rid),
                        "exits": dict(rdata.get("exits", {})),
                        "has_npc": rid in npc_rooms and rid in visible_rooms,
                        "has_noise": rid in audible_noise_rooms and rid not in visible_rooms,
                        "outdoor": is_outdoor,
                        "elevations": sorted(room_elevations.get(rid, set())),
                    }

            start_room = str(self.config.get("meta", {}).get("start_room") or self.location)
            minimap_data: dict[str, Any] = {
                "rooms": visited_rooms,
                "current_location": self.location,
                "current_elevation": self.elevation,
                "start_room": start_room,
            }

            return {
                "time": self.time,
                "time_display": self.format_time_display(),
                "weather": self.weather,
                "stability": self.stability,
                "show_stability": bool(self.config.get("settings", {}).get("show_stability", True)),
                "game_over": self.game_over,
                "pending_chapter_load": self.pending_chapter_load,
                "location": self.location,
                "room_name": room[ATTR_NAME] if room else Texts.MAP_UNKNOWN_ROOM,
                "room_img": self.get_room_img(self.location) if room else "???",
                "dialogue_active": self.dialogue_active,
                "dialogue_header": (
                    Texts.STATE_DIALOGUE_SNAPSHOT_HEADER.format(npc=partner_name.upper())
                    if partner_name
                    else ""
                ),
                "dialogue_img": partner_img or partner_name or "???",
                "logs": list(self.logs),
                "elevation": self.elevation,
                "present_npcs": present_npcs,
                "present_npc_imgs": present_npc_imgs,
                "exits": visible_exits,
                "active_quest_info": active_quest_info,
                "minimap_enabled": minimap_enabled,
                "minimap_position": minimap_position,
                "minimap_data": minimap_data,
                "ui_mode": str(self.config.get("ui_mode") or "classic"),
            }

    def _visible_minimap_rooms(self) -> set[str]:
        """Return room IDs with direct line-of-sight from the player's current room."""
        visible: set[str] = {self.location} if self.location in self.rooms else set()
        cur_room = self.rooms.get(self.location)
        if not cur_room:
            return visible
        for direction, dest_id in cur_room.get("exits", {}).items():
            if dest_id not in self.rooms:
                continue
            doors = get_exit_doors(self, self.location, direction)
            if all(
                bool(d.get("is_open", False))
                or d.get("state") == STATE_BROKEN
                or bool(d.get("transparent", False))
                for d in doors
            ):
                visible.add(dest_id)
        return visible

    def _audible_noise_rooms(
        self, visited_room_ids: set[str], visible_rooms: set[str]
    ) -> set[str]:
        """Return visited non-visible rooms emitting an audible sound to the player."""
        noisy: set[str] = set()
        sources = (
            self.events.get_active_sound_sources()
            if hasattr(self.events, "get_active_sound_sources")
            else []
        )
        for source in sources:
            origin = source.get("origin_id")
            if (
                not isinstance(origin, str)
                or origin not in visited_room_ids
                or origin in visible_rooms
                or "sound_msg" not in source
            ):
                continue
            vol, _ = self.acoustics.get_audibility_info(
                origin, self.location, use_player_tools=True
            )
            heard_volume = min(1.0, vol * float(source.get("volume", 1.0)))
            if heard_volume > 0.05:
                noisy.add(origin)
        return noisy

    def format_time_display(self) -> str:
        """Return formatted clock time (HH:MM) when meta.clock_start_minutes is set, else T+<min>m."""
        with self.lock:
            start_min = self.config.get("meta", {}).get("clock_start_minutes")
            if isinstance(start_min, int) and not isinstance(start_min, bool) and start_min >= 0:
                total = (start_min + self.time) % (24 * 60)
                return f"{total // 60:02d}:{total % 60:02d}"
            return f"T+{self.time}m"

    def get_room(self, room_id: str) -> RoomData | None:
        with self.lock:
            return self.rooms.get(room_id)

    def get_room_gravity(self, room_id: str | None = None) -> float:
        """Return effective gravity (in g, >= 0.0) for a room, defaulting to 1.0."""
        with self.lock:
            room = self.rooms.get(room_id or self.location)
            if not room:
                return 1.0
            return max(0.0, float(room.get("gravity", 1.0)))

    def add_knowledge(self, fact_id: str) -> bool:
        with self.lock:
            if fact_id in self.knowledge:
                return False
            self.knowledge.add(fact_id)
            return True

    def remove_knowledge(self, fact_id: str) -> bool:
        with self.lock:
            if fact_id not in self.knowledge:
                return False
            self.knowledge.discard(fact_id)
            return True

    def perform_combine(
        self, item1_name: str, item2_name: str, verb: str = "use"
    ) -> CraftResult:
        with self.lock:
            return self.crafting.perform_combine(item1_name, item2_name, verb)

    def find_path(self, start: str, target: str) -> list[str] | None:
        with self.lock:
            return self.pathfinder.find_path(start, target)

    def get_direction_to(self, target_room_id: str) -> str | None:
        with self.lock:
            return self.pathfinder.get_direction_to(self.location, target_room_id)

    def tick(self, minutes: int) -> None:
        if minutes <= 0:
            return
        with self.lock:
            self.time += minutes
            ambient_factor = 1 - (0.9 ** minutes)
            for obj in self.objects.values():
                current = float(obj.get(ATTR_TEMP, 20))
                if current != 20:
                    updated = current + (20 - current) * ambient_factor
                    obj[ATTR_TEMP] = 20 if abs(updated - 20) < 0.5 else updated

            try:
                self.events.update()
                self.trees.update()
                self.object_behavior.update(minutes)
                self.ai.process_all_npcs(minutes)
                self.events.update()
                self.trees.update()
            except (EffectProcessingError, KeyError, ValueError, TypeError, RuntimeError) as exc:
                logger.exception("Simulationsfehler: %s", exc)
                self.log("error", Texts.STATE_SIM_ERROR.format(error=exc))

            if self.stability <= 0 and not self.game_over:
                show_stab = bool(self.config.get("settings", {}).get("show_stability", True))
                msg = (
                    Texts.STATE_GAME_OVER_CRITICAL
                    if show_stab
                    else Texts.GAME_OVER_CONDITION_CRITICAL
                )
                self.log("alarm", msg)
                self.game_over = True

    @staticmethod
    def _clean_npc_for_save(npc: NPCData) -> NPCData:
        cleaned = copy.deepcopy(npc)
        for key in cleaned.get("_state_managed_keys", []):
            if key in cleaned.get("_state_base_values", {}):
                cleaned[key] = copy.deepcopy(cleaned["_state_base_values"][key])  # type: ignore[literal-required]
            else:
                cleaned.pop(key, None)  # type: ignore[misc]
        for key in (
            "_state_managed_keys",
            "_state_base_values",
            "_state_missing_keys",
        ):
            cleaned.pop(key, None)  # type: ignore[misc]
        return cleaned

    def serialize_state(self) -> dict[str, Any]:
        with self.lock:
            return {
                "meta": {
                    "schema_version": SAVE_SCHEMA_VERSION,
                    "chapter": self.config.get("meta", {}).get("module"),
                },
                "location": self.location,
                "time": self.time,
                "weather": self.weather,
                "stability": self.stability,
                "elevation": self.elevation,
                "knowledge": sorted(self.knowledge),
                "hidden_in": self.hidden_in,
                "game_over": self.game_over,
                "rooms": copy.deepcopy(self.rooms),
                "objects": copy.deepcopy(self.objects),
                "npcs": [self._clean_npc_for_save(npc) for npc in self.npcs],
                "quests": copy.deepcopy(self.quests.get_save_data()),
                "trees": copy.deepcopy(self.trees.serialize()),
                "events": copy.deepcopy(self.events.events),
                "combinations": copy.deepcopy(self.combinations),
            }

    def deserialize_state(
        self, data: dict[str, Any], allow_chapter_mismatch: bool = False
    ) -> bool:
        with self.lock:
            old_quest_states = copy.deepcopy(self.quests.states)
            old_tree_states = copy.deepcopy(self.trees.states)
            try:
                if not isinstance(data, dict):
                    raise ValueError("Spielstand muss ein JSON-Objekt sein.")
                meta = data.get("meta", {})
                if not isinstance(meta, dict):
                    raise ValueError("Metadaten im Spielstand fehlen oder sind ungültig.")
                if meta.get("schema_version") != SAVE_SCHEMA_VERSION:
                    raise ValueError(
                        f"Saveformat {meta.get('schema_version')} wird nicht unterstützt "
                        f"(erwartet: {SAVE_SCHEMA_VERSION})."
                    )
                saved_chapter = meta.get("chapter")
                current_chapter = self.config.get("meta", {}).get("module")
                if (
                    not allow_chapter_mismatch
                    and saved_chapter
                    and current_chapter
                    and saved_chapter != current_chapter
                ):
                    raise ValueError(
                        f"Spielstand gehört zu '{saved_chapter}', nicht zu '{current_chapter}'."
                    )

                raw_rooms = data["rooms"]
                raw_objects = data["objects"]
                raw_npcs = data["npcs"]
                if not isinstance(raw_rooms, dict) or not raw_rooms:
                    raise ValueError("'rooms' im Spielstand ungültig.")
                if not isinstance(raw_objects, dict):
                    raise ValueError("'objects' im Spielstand ungültig.")
                if not isinstance(raw_npcs, list):
                    raise ValueError("'npcs' im Spielstand ungültig.")

                raw_combinations = data.get("combinations", self.combinations)
                if not isinstance(raw_combinations, list):
                    raise ValueError("'combinations' im Spielstand ungültig.")
                raw_events = data.get("events", [])
                if not isinstance(raw_events, list):
                    raise ValueError("'events' im Spielstand ungültig.")
                raw_quests = data.get("quests", {})
                if not isinstance(raw_quests, dict):
                    raise ValueError("'quests' im Spielstand ungültig.")
                raw_knowledge = data.get("knowledge", [])
                if not isinstance(raw_knowledge, (list, set, tuple)):
                    raise ValueError("'knowledge' im Spielstand ungültig.")

                new_rooms = copy.deepcopy(raw_rooms)
                new_location = data["location"]
                if not isinstance(new_location, str) or new_location not in new_rooms:
                    raise ValueError(f"Gespeicherter Raum '{new_location}' fehlt.")

                new_objects = copy.deepcopy(raw_objects)
                new_npcs = copy.deepcopy(raw_npcs)
                new_combinations = copy.deepcopy(raw_combinations)
                new_time = int(data.get("time", 0))
                raw_weather = data.get("weather")
                new_weather = (
                    str(raw_weather)
                    if isinstance(raw_weather, str) and raw_weather
                    else str(
                        self.config.get("settings", {}).get("weather")
                        or self.config.get("meta", {}).get("weather")
                        or "clear"
                    )
                )
                new_stability = float(data.get("stability", 100))
                new_elevation = int(data.get("elevation", 0))
                new_knowledge = set(raw_knowledge)
                new_hidden_in = data.get("hidden_in")
                if new_hidden_in is not None and new_hidden_in not in new_objects:
                    raise ValueError(f"Versteck-Objekt '{new_hidden_in}' fehlt.")
                new_game_over = bool(data.get("game_over", False))

                for npc in new_npcs:
                    if not isinstance(npc, dict):
                        raise ValueError("NPC-Eintrag im Spielstand ungültig.")
                    self._prepare_npc_state(npc)
                for obj in new_objects.values():
                    if not isinstance(obj, dict):
                        raise ValueError("Objekt-Eintrag im Spielstand ungültig.")
                    obj.setdefault(ATTR_TEMP, 20)
                    obj.setdefault(ATTR_MATTER, MATTER_SOLID)

                self.quests.load_save_data(raw_quests)
                validated_trees = self.trees.validate_serialized(data.get("trees", {}))
                self.trees.load_save_data(validated_trees)

                saved_events = {
                    event["id"]: event
                    for event in raw_events
                    if isinstance(event, dict) and "id" in event
                }

                # Atomar committen, nachdem alle Validierungen bestanden wurden
                self.rooms = new_rooms
                self.objects = new_objects
                self.npcs = new_npcs
                self.combinations = new_combinations
                self.location = new_location
                self.time = new_time
                self.weather = new_weather
                self.stability = new_stability
                self.elevation = new_elevation
                self.knowledge = new_knowledge
                self.hidden_in = new_hidden_in
                self.game_over = new_game_over
                self.pending_chapter_load = None
                self.pending_interaction = None
                self.disambiguation = None
                self.dialogue_active = False
                self.dialogue_partner = None
                self.logs.clear()
                self.dialogue_system._conversation_history.clear()

                for event in self.events.events:
                    saved = saved_events.get(event.get("id"))
                    if saved:
                        event["triggered"] = bool(saved.get("triggered", False))
                        event["last_triggered_at"] = saved.get("last_triggered_at")
                    else:
                        event["triggered"] = False
                        event["last_triggered_at"] = None

                self.visit_room(self.location)
                return True
            except (KeyError, ValueError, TypeError, AttributeError) as exc:
                self.quests.states = old_quest_states
                self.trees.states = old_tree_states
                logger.error("Laden fehlgeschlagen: %s", exc)
                return False
