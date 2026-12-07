from __future__ import annotations

import copy
import logging
import random
import re
import threading
from typing import Any, Callable

from engine.constants import (
    ATTR_DESC,
    ATTR_MATTER,
    ATTR_NAME,
    ATTR_TEMP,
    DEFAULT_TIME_COSTS,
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
from engine.systems.clock import WorldClock
from engine.systems.crafting import CraftResult, CraftingSystem
from engine.systems.dialogue_system import DialogueSystem
from engine.systems.effect_processor import EffectProcessingError, EffectProcessor
from engine.systems.event_manager import EventManager
from engine.systems.object_behavior import ObjectBehaviorSystem
from engine.systems.pathfinder import Pathfinder
from engine.systems.quest_manager import QuestManager
from engine.systems.schedule import ScheduleSystem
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
        self.chapter_started_at: int = 0
        self._last_shift_change_time: int | None = None
        self.topology_rev: int = 0
        self.player_transit: dict[str, Any] | None = None
        self.sightings: dict[str, dict[str, Any]] = {}
        self._recent_encounters: list[dict[str, Any]] = []
        raw_ranks = config.get("ranks")
        self.ranks: dict[str, int] = (
            {str(k): int(v) for k, v in raw_ranks.items() if isinstance(v, int) and not isinstance(v, bool)}
            if isinstance(raw_ranks, dict)
            else {}
        )
        self.appointments_state: dict[str, dict[str, Any]] = {}
        self._recent_appointment_events: list[dict[str, Any]] = []
        self.is_resting: bool = False
        self.rest_mode: str = "awake"
        self.rest_spot_quality: float = 1.0
        self._rest_interrupt_reason: tuple[str, str] | None = None
        self._recovery_hooks: list[Callable[[GameState, str, float], None]] = []
        self.time_costs: dict[str, int] = dict(DEFAULT_TIME_COSTS)
        raw_time_costs = config.get("time_costs")
        if isinstance(raw_time_costs, dict):
            for key, val in raw_time_costs.items():
                if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
                    self.time_costs[str(key)] = val
        self.clock: WorldClock = WorldClock(self, config.get("clock"))
        raw_player_cfg = config.get("player")
        self.player_shift: str | None = (
            str(raw_player_cfg["shift"])
            if isinstance(raw_player_cfg, dict) and isinstance(raw_player_cfg.get("shift"), str)
            else None
        )
        self.player_rank: str | None = (
            str(raw_player_cfg["rank"])
            if isinstance(raw_player_cfg, dict) and isinstance(raw_player_cfg.get("rank"), str)
            else None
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

        if self.clock.start_spec is not None and str(self.clock.start_spec).strip().lower() != "continue":
            self.time = self.clock.parse(self.clock.start_spec, default_day=1)
        self.chapter_started_at = self.time

        for npc in self.npcs:
            self._prepare_npc_state(npc)
        for obj in self.objects.values():
            obj.setdefault(ATTR_TEMP, 20)
            obj.setdefault(ATTR_MATTER, MATTER_SOLID)

        self.effects: EffectProcessor = EffectProcessor(self)
        self.dialogue_system: DialogueSystem = DialogueSystem(self)
        self.crafting: CraftingSystem = CraftingSystem(self)
        self.pathfinder: Pathfinder = Pathfinder(self)
        self.schedule: ScheduleSystem = ScheduleSystem(self)
        self.ai: AISystem = AISystem(self)
        self.object_behavior: ObjectBehaviorSystem = ObjectBehaviorSystem(self)
        self.acoustics: AcousticsSystem = AcousticsSystem(self)
        self.quests: QuestManager = QuestManager(self)
        self.quests.load_definitions(config.get("quests", {}))
        self.events: EventManager = EventManager(self)
        self.events.load_events(self.matrix + self.dynamic_events)
        if transfer_state:
            fired_ids = set(transfer_state.get("fired_common_event_ids", []))
            for event in self.events.events:
                if event.get("id") in fired_ids:
                    event["triggered"] = True

        if not self.silent:
            self.events.update()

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

            fired_ids = [
                str(ev["id"])
                for ev in self.events.events
                if ev.get("triggered") and ev.get("id")
            ]
            return {
                "knowledge": sorted(self.knowledge),
                "time": self.time,
                "stability": self.stability,
                "player_shift": self.player_shift,
                "player_rank": self.player_rank,
                "inventory_objects": held,
                "fired_common_event_ids": fired_ids,
                "recent_logs": list(self.logs[-5:]),
            }

    def apply_transfer_state(self, transfer_state: dict[str, Any]) -> None:
        """Merge carried inventory items and player state from a previous episode."""

        with self.lock:
            self.knowledge = set(transfer_state.get("knowledge", set()))
            self.time = int(transfer_state.get("time", self.time))
            self.stability = float(transfer_state.get("stability", self.stability))
            if self.player_shift is None and isinstance(transfer_state.get("player_shift"), str):
                self.player_shift = str(transfer_state["player_shift"])
            if self.player_rank is None and isinstance(transfer_state.get("player_rank"), str):
                self.player_rank = str(transfer_state["player_rank"])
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
            if not clone.deserialize_state(self.serialize_state(), allow_chapter_mismatch=False):
                raise ValueError("GameState konnte nicht geklont werden.")
            clone.rng = random.Random(self.rng.randrange(1 << 30))
            clone.silent = True
            return clone

    def visit_room(self, room_id: str) -> None:
        with self.lock:
            if room_id in self.rooms:
                self.rooms[room_id]["visited"] = True

    def render_room_desc(self, room_id: str) -> str:
        with self.lock:
            if self.hidden_in:
                container = self.objects.get(self.hidden_in)
                name = container[ATTR_NAME] if container else Texts.STATE_HIDDEN_CONTAINER_FALLBACK
                return Texts.STATE_HIDDEN_DESC.format(name=name)

            room = self.rooms.get(room_id)
            if not room:
                return f"ERROR: Raum '{room_id}' nicht gefunden."

            def replace_match(match: re.Match[str]) -> str:
                key = match.group(1)
                obj = self.objects.get(key)
                if obj:
                    display = obj[ATTR_NAME]
                    if obj.get("state") == STATE_SABOTAGED:
                        display += Texts.STATE_TAG_SABOTAGED
                    elif obj.get("state") == STATE_BROKEN:
                        display += Texts.STATE_TAG_BROKEN
                    elif obj.get("type") == "container":
                        display += Texts.STATE_TAG_OPEN if obj.get("is_open") else Texts.STATE_TAG_CLOSED
                    return display
                target_room = self.rooms.get(key)
                return target_room[ATTR_NAME] if target_room else f"ERROR:{key}"

            description = re.sub(r"\{(\w+)\}", replace_match, room.get(ATTR_DESC, ""))
            if self.elevation > 0:
                description += Texts.STATE_ELEVATION_NOTE.format(level=self.elevation)
            return description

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
                if npc.get("location") != self.location:
                    continue
                npc_level = int(npc.get("level", 0))
                label = npc[ATTR_NAME]
                if npc_level > self.elevation:
                    label += Texts.LEVEL_INFO_UP.format(level=npc_level)
                elif npc_level < self.elevation:
                    label += Texts.LEVEL_INFO_DOWN.format(level=npc_level)
                if hasattr(self, "schedule") and self.schedule.is_npc_sleeping(npc):
                    label += Texts.NPC_SLEEPING_TAG
                present_npcs.append(label)
                npc_img = npc.get("img")
                if isinstance(npc_img, str) and npc_img:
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
                if isinstance(n.get("location"), str)
            }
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
                if rdata.get("visited") or rid == self.location:
                    visited_rooms[rid] = {
                        "name": rdata.get(ATTR_NAME, rid),
                        "exits": dict(rdata.get("exits", {})),
                        "has_npc": rid in npc_rooms,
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
                "clock": self.clock.get_snapshot_data(),
                "stability": self.stability,
                "game_over": self.game_over,
                "pending_chapter_load": self.pending_chapter_load,
                "location": self.location,
                "room_name": room[ATTR_NAME] if room else Texts.MAP_UNKNOWN_ROOM,
                "room_img": room.get("img", "???") if room else "???",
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
            }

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

    def get_time_cost(
        self, category: str = "action", *, override: int | None = None
    ) -> int:
        if override is not None:
            return max(0, int(override))
        return max(0, int(self.time_costs.get(category, DEFAULT_TIME_COSTS.get(category, 5))))

    def spend_time(
        self,
        category: str = "action",
        *,
        override: int | None = None,
        multiplier: int = 1,
    ) -> int:
        minutes = self.get_time_cost(category, override=override) * max(0, int(multiplier))
        if minutes > 0:
            self.tick(minutes)
        return minutes

    def get_rank_level(self, rank_name: str | None) -> int | None:
        if not rank_name or rank_name not in self.ranks:
            return None
        return int(self.ranks[rank_name])

    def register_recovery_hook(
        self, hook: Callable[[GameState, str, float], None]
    ) -> None:
        if hook not in self._recovery_hooks:
            self._recovery_hooks.append(hook)

    def bump_topology_rev(self) -> None:
        with self.lock:
            self.topology_rev += 1

    def _record_encounter(
        self,
        npc: NPCData,
        kind: str,
        *,
        room_id: str,
        edge: list[str] | None = None,
        direction: str | None = None,
    ) -> None:
        if self.hidden_in:
            return
        npc_id = str(npc.get("id", ""))
        if not npc_id:
            return
        payload: dict[str, Any] = {
            "time": self.time,
            "room": room_id,
            "edge": edge,
            "direction": direction,
            "kind": kind,
        }
        memory = npc.setdefault("memory", {})
        if isinstance(memory, dict):
            memory["last_seen_player"] = dict(payload)
        self.sightings[npc_id] = dict(payload)
        self._recent_encounters.append({"time": self.time, "npc": npc_id, "kind": kind})

    def _check_encounters(self) -> bool:
        before_count = len(self._recent_encounters)
        transit = self.player_transit
        if isinstance(transit, dict):
            p_from = str(transit.get("from", ""))
            p_to = str(transit.get("to", ""))
            p_elapsed = int(transit.get("elapsed", 0))
            p_total = max(1, int(transit.get("total", 1)))
            p_dir = transit.get("direction")
            seen_npcs: set[str] = transit.setdefault("seen_npcs", set())
            p_prog = min(1.0, p_elapsed / p_total)
            from_name = self.rooms.get(p_from, {}).get(ATTR_NAME, p_from)
            to_name = self.rooms.get(p_to, {}).get(ATTR_NAME, p_to)

            for npc in self.npcs:
                if npc.get("remote_comms"):
                    continue
                npc_id = npc.get("id")
                if not isinstance(npc_id, str) or npc_id in seen_npcs:
                    continue
                npc_loc = npc.get("location")
                if npc_loc not in self.rooms:
                    continue
                npc_path = npc.get("path") or []
                npc_acc = float(npc.get("move_acc", 0.0))
                last_step = npc.get("_last_step")

                is_cross = (
                    npc_loc == p_to
                    and bool(npc_path)
                    and npc_path[0] == p_from
                    and npc_acc > 0.0
                ) or (last_step == (self.time, p_to, p_from))
                if is_cross:
                    seen_npcs.add(npc_id)
                    self.log(
                        "character",
                        Texts.ENCOUNTER_CROSS.format(
                            from_room=from_name,
                            to_room=to_name,
                            npc=npc.get(ATTR_NAME, npc_id),
                        ),
                    )
                    self._record_encounter(
                        npc,
                        "cross",
                        room_id=p_from,
                        edge=[p_from, p_to],
                        direction=str(p_dir) if isinstance(p_dir, str) else None,
                    )
                    continue

                if (
                    npc_loc == p_from
                    and bool(npc_path)
                    and npc_path[0] == p_to
                    and npc_acc > 0.0
                ):
                    step_cost = max(0.1, float(npc.get("_step_cost", 1.0)))
                    npc_prog = min(1.0, npc_acc / step_cost)
                    if abs(p_prog - npc_prog) <= 0.35:
                        seen_npcs.add(npc_id)
                        self.log(
                            "character",
                            Texts.ENCOUNTER_FOLLOW.format(
                                to_room=to_name,
                                npc=npc.get(ATTR_NAME, npc_id),
                            ),
                        )
                        self._record_encounter(
                            npc,
                            "follow",
                            room_id=p_from,
                            edge=[p_from, p_to],
                            direction=str(p_dir) if isinstance(p_dir, str) else None,
                        )
        else:
            for npc in self.npcs:
                if npc.get("remote_comms"):
                    continue
                if npc.get("location") == self.location:
                    self._record_encounter(npc, "same_room", room_id=self.location)

        return len(self._recent_encounters) > before_count

    def _tick_one_minute(self) -> None:
        self._recent_encounters.clear()
        self._recent_appointment_events.clear()
        prev_shift = self.clock.shift
        self.time += 1
        if self.clock.shift != prev_shift:
            self._last_shift_change_time = self.time
        if isinstance(self.player_transit, dict):
            self.player_transit["elapsed"] = int(self.player_transit.get("elapsed", 0)) + 1

        ambient_factor = 0.1
        for obj in self.objects.values():
            current = float(obj.get(ATTR_TEMP, 20))
            if current != 20:
                updated = current + (20 - current) * ambient_factor
                obj[ATTR_TEMP] = 20 if abs(updated - 20) < 0.5 else updated

        try:
            self.events.update()
            self.object_behavior.update(1)
            self.ai.process_all_npcs(1)
            if self._check_encounters():
                self.events.update()
            if self.schedule.update_appointments():
                self.events.update()
            for hook in self._recovery_hooks:
                hook(self, self.rest_mode, self.rest_spot_quality)
        except (EffectProcessingError, KeyError, ValueError, TypeError, RuntimeError) as exc:
            logger.exception("Simulationsfehler: %s", exc)
            self.log("error", Texts.STATE_SIM_ERROR.format(error=exc))

        if self.stability <= 0 and not self.game_over:
            self.log("alarm", Texts.STATE_GAME_OVER_CRITICAL)
            self.game_over = True

    def tick(self, minutes: int) -> None:
        if minutes <= 0:
            return
        with self.lock:
            for _ in range(minutes):
                if self.game_over or self.pending_chapter_load:
                    break
                self._tick_one_minute()

    def _serialize_rng_state(self) -> dict[str, Any]:
        version, internal_state, gauss_next = self.rng.getstate()
        return {
            "version": int(version),
            "state": list(internal_state),
            "gauss": gauss_next,
        }

    @staticmethod
    def _parse_rng_state(raw: Any) -> tuple[int, tuple[int, ...], float | None]:
        if not isinstance(raw, dict):
            raise ValueError("'rng_state' im Spielstand ungültig.")
        version = raw.get("version")
        internal = raw.get("state")
        gauss = raw.get("gauss")
        if not isinstance(version, int) or isinstance(version, bool):
            raise ValueError("'rng_state.version' im Spielstand ungültig.")
        if (
            not isinstance(internal, list)
            or len(internal) != 625
            or not all(isinstance(v, int) and not isinstance(v, bool) for v in internal)
        ):
            raise ValueError("'rng_state.state' im Spielstand ungültig.")
        if gauss is not None and (not isinstance(gauss, (int, float)) or isinstance(gauss, bool)):
            raise ValueError("'rng_state.gauss' im Spielstand ungültig.")
        return (version, tuple(internal), float(gauss) if gauss is not None else None)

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
            "_opened_doors",
            "_last_step",
            "_step_cost",
            "_effective_speed",
            "_active_appointment",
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
                "chapter_started_at": self.chapter_started_at,
                "player_shift": self.player_shift,
                "player_rank": self.player_rank,
                "appointments_state": copy.deepcopy(self.appointments_state),
                "rng_state": self._serialize_rng_state(),
                "stability": self.stability,
                "elevation": self.elevation,
                "knowledge": sorted(self.knowledge),
                "sightings": copy.deepcopy(self.sightings),
                "hidden_in": self.hidden_in,
                "game_over": self.game_over,
                "rooms": copy.deepcopy(self.rooms),
                "objects": copy.deepcopy(self.objects),
                "npcs": [self._clean_npc_for_save(npc) for npc in self.npcs],
                "quests": copy.deepcopy(self.quests.get_save_data()),
                "events": copy.deepcopy(self.events.events),
                "combinations": copy.deepcopy(self.combinations),
            }

    def deserialize_state(
        self, data: dict[str, Any], allow_chapter_mismatch: bool = False
    ) -> bool:
        with self.lock:
            old_quest_states = copy.deepcopy(self.quests.states)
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
                new_chapter_started_at = int(data.get("chapter_started_at", 0))
                raw_player_shift = data.get("player_shift", self.player_shift)
                if raw_player_shift is not None and not isinstance(raw_player_shift, str):
                    raise ValueError("'player_shift' im Spielstand ungültig.")
                raw_player_rank = data.get("player_rank", self.player_rank)
                if raw_player_rank is not None and not isinstance(raw_player_rank, str):
                    raise ValueError("'player_rank' im Spielstand ungültig.")
                raw_appts_state = data.get("appointments_state", {})
                if not isinstance(raw_appts_state, dict):
                    raise ValueError("'appointments_state' im Spielstand ungültig.")
                new_appts_state = copy.deepcopy(raw_appts_state)
                new_rng_state = (
                    self._parse_rng_state(data["rng_state"])
                    if "rng_state" in data and data["rng_state"] is not None
                    else None
                )
                new_stability = float(data.get("stability", 100))
                new_elevation = int(data.get("elevation", 0))
                new_knowledge = set(raw_knowledge)
                raw_sightings = data.get("sightings", {})
                if not isinstance(raw_sightings, dict):
                    raise ValueError("'sightings' im Spielstand ungültig.")
                new_sightings = copy.deepcopy(raw_sightings)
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
                self.chapter_started_at = new_chapter_started_at
                self.player_shift = raw_player_shift
                self.player_rank = raw_player_rank
                self.appointments_state = new_appts_state
                self._recent_appointment_events.clear()
                self._last_shift_change_time = None
                if new_rng_state is not None:
                    self.rng.setstate(new_rng_state)
                self.stability = new_stability
                self.elevation = new_elevation
                self.knowledge = new_knowledge
                self.sightings = new_sightings
                self.player_transit = None
                self._recent_encounters.clear()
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
                self.bump_topology_rev()
                return True
            except (KeyError, ValueError, TypeError, AttributeError) as exc:
                self.quests.states = old_quest_states
                logger.error("Laden fehlgeschlagen: %s", exc)
                return False
