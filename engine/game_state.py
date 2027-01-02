from __future__ import annotations

import copy
import logging
import random
import threading
from collections import deque
from collections.abc import Mapping
from typing import Any

from engine.access import get_connecting_doors, get_connecting_portals, get_exit_doors
from engine.constants import (
    ATTR_DESC,
    ATTR_ID,
    ATTR_MATTER,
    ATTR_NAME,
    ATTR_TEMP,
    LOC_INVENTORY,
    LOC_VOID,
    MATTER_SOLID,
    STATE_BROKEN,
    STATE_NORMAL,
    STATE_SABOTAGED,
    TYPE_CONTAINER,
    TYPE_FIXTURE,
    TYPE_ITEM,
    TYPE_SCENERY,
    TYPE_SURFACE,
)
from engine.schema import (
    AffordanceChip,
    AffordancesData,
    EventData,
    GameSnapshot,
    InventoryTableColumn,
    InventoryTableData,
    InventoryTableRow,
    ItemMetaData,
    LogEntry,
    NPCData,
    ObjectData,
    RecipeData,
    RoomData,
)
from engine.strings import Texts
from engine.systems.acoustics import AcousticsSystem
from engine.systems.ai import AISystem
from engine.systems.clocks import ClockManager
from engine.systems.connections import ConnectionSystem
from engine.systems.crafting import CraftingSystem, CraftResult
from engine.systems.dialogue_system import DialogueSystem
from engine.systems.effect_processor import EffectProcessingError, EffectProcessor
from engine.systems.event_manager import EventManager
from engine.systems.narrative_tree import NarrativeTreeManager
from engine.systems.object_behavior import ObjectBehaviorSystem
from engine.systems.passive_effects import PassiveEffectSystem
from engine.systems.pathfinder import Pathfinder
from engine.systems.quest_manager import QuestManager
from engine.systems.relationships import RelationshipManager
from engine.text_template import render_text_template

logger = logging.getLogger(__name__)
SAVE_SCHEMA_VERSION: int = 2


class GameState:
    _TAMPER_FIELDS: tuple[str, ...] = ("is_open", "is_locked", "state", "lit")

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
        self.last_npc_id: str | None = None
        self.last_command: str | None = None
        self.undo_stack: list[dict[str, Any]] = []
        self._undo_max_depth: int = 30
        self._in_chain_execution: bool = False
        self._suppress_undo_record: bool = False
        self._in_again_execution: bool = False
        self.disambiguation: dict[str, Any] | None = None
        self.pending_interaction: dict[str, Any] | None = None
        self.dialogue_active: bool = False
        self.dialogue_partner: NPCData | None = None
        self.knowledge: set[str] = set()
        self.item_meta: dict[str, ItemMetaData] = {}
        self.tamper_tracker: dict[str, dict[str, Any]] = {}

        self.rooms: dict[str, RoomData] = copy.deepcopy(config["rooms"])
        self.npcs: list[NPCData] = copy.deepcopy(config["npcs"])
        self.matrix: list[EventData] = copy.deepcopy(config.get("narrative_matrix", []))
        self.dynamic_events: list[EventData] = copy.deepcopy(config.get("events", []))
        self.objects: dict[str, ObjectData] = copy.deepcopy(config["objects"])
        self.combinations: list[RecipeData] = copy.deepcopy(config.get("combinations", []))

        start_room = config.get("meta", {}).get("start_room")
        self.location: str = start_room if start_room in self.rooms else LOC_VOID
        self.previous_location: str | None = None
        self.visit_room(self.location)
        self.relationships: RelationshipManager = RelationshipManager(self)

        if transfer_state:
            self.apply_transfer_state(transfer_state)

        for npc in self.npcs:
            self._prepare_npc_state(npc)
        for obj in self.objects.values():
            obj.setdefault(ATTR_TEMP, 20)
            obj.setdefault(ATTR_MATTER, MATTER_SOLID)
        self._init_starting_item_meta()

        self.effects: EffectProcessor = EffectProcessor(self)
        self.dialogue_system: DialogueSystem = DialogueSystem(self)
        self.crafting: CraftingSystem = CraftingSystem(self)
        self.connections: ConnectionSystem = ConnectionSystem(self)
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
        self.clocks: ClockManager = ClockManager(self)
        self.clocks.load_definitions(
            config.get("clocks", {}),
            transfer_clocks=transfer_state.get("clocks") if transfer_state else None,
        )
        self.passive_effects: PassiveEffectSystem = PassiveEffectSystem(self)
        self.trees: NarrativeTreeManager = NarrativeTreeManager(self)
        self.trees.load_definitions(
            config.get("narrative_trees", {}),
            transfer_trees=transfer_state.get("trees") if transfer_state else None,
        )

        if not self.silent:
            intro = config.get("meta", {}).get("intro")
            if isinstance(intro, str) and intro.strip():
                self.log("story", self.render_text(intro.strip()))
            self.events.update()
            self.trees.update()

    def export_transfer_state(self) -> dict[str, Any]:
        """Export carried inventory items, knowledge, time, and stability for chapter linking."""

        with self.lock:
            held: list[ObjectData] = []
            held_ids: set[str] = set()
            for obj_id, obj in self.objects.items():
                location = obj.get("location")
                visited: set[str] = set()
                while location in self.objects and location not in visited:
                    visited.add(location)
                    location = self.objects[location].get("location")
                if location == LOC_INVENTORY:
                    held.append(copy.deepcopy(obj))
                    held_ids.add(obj_id)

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
                for field in ("state", "is_open", "is_locked", "lit", "fuel", "desc", "name", "_orig_desc", "location"):
                    if field in obj:
                        snapshot_fields[field] = copy.deepcopy(obj[field])  # type: ignore[literal-required]
                if snapshot_fields:
                    persisted_objects[obj_id] = snapshot_fields
            room_states: dict[str, str] = {
                rid: str(r["state"])
                for rid, r in self.rooms.items()
                if isinstance(r.get("state"), str) and r["state"]
            }
            transferred_item_meta = {
                oid: copy.deepcopy(self.item_meta[oid])
                for oid in held_ids
                if oid in self.item_meta
            }
            return {
                "knowledge": sorted(self.knowledge),
                "time": self.time,
                "weather": self.weather,
                "stability": self.stability,
                "inventory_objects": held,
                "item_meta": transferred_item_meta,
                "fired_common_event_ids": fired_ids,
                "persisted_objects": persisted_objects,
                "room_states": room_states,
                "relationships": self.relationships.export_transfer_data(),
                "clocks": self.clocks.export_transfer_clocks(),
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
                        "lit",
                        "fuel",
                        "state",
                        "count",
                        ATTR_TEMP,
                        ATTR_NAME,
                        ATTR_DESC,
                        "_orig_desc",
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
                if target_obj.get("persist_across_chapters") is False:
                    continue
                if not isinstance(saved_fields, dict):
                    continue
                for state_key in ("state", "is_open", "is_locked", "lit", "fuel", "desc", "name", "_orig_desc"):
                    if state_key in saved_fields:
                        target_obj[state_key] = copy.deepcopy(saved_fields[state_key])  # type: ignore[literal-required]
                saved_loc = saved_fields.get("location")
                if isinstance(saved_loc, str) and saved_loc != LOC_INVENTORY and (
                    saved_loc in self.rooms or saved_loc in self.objects or saved_loc == LOC_VOID
                ):
                    target_obj["location"] = saved_loc

            transferred_meta = transfer_state.get("item_meta")
            if isinstance(transferred_meta, dict):
                for item_id, meta_entry in transferred_meta.items():
                    if isinstance(item_id, str) and isinstance(meta_entry, dict):
                        self.item_meta[item_id] = copy.deepcopy(meta_entry)  # type: ignore[assignment]

            if hasattr(self, "relationships") and "relationships" in transfer_state:
                self.relationships.apply_transfer_data(transfer_state.get("relationships"))

            if hasattr(self, "clocks") and "clocks" in transfer_state:
                self.clocks.load_definitions(
                    self.config.get("clocks", {}),
                    transfer_clocks=transfer_state.get("clocks"),
                )

            if hasattr(self, "trees") and "trees" in transfer_state:
                self.trees.load_definitions(
                    self.config.get("narrative_trees", {}),
                    transfer_trees=transfer_state.get("trees"),
                )

    def _is_object_held_at_init(self, obj: ObjectData) -> bool:
        loc = obj.get("location")
        visited: set[str] = set()
        while isinstance(loc, str) and loc in self.objects and loc not in visited:
            visited.add(loc)
            loc = self.objects[loc].get("location")
        return loc == LOC_INVENTORY

    @staticmethod
    def snapshot_tamper_state(obj: Mapping[str, Any]) -> dict[str, Any]:
        """Erstellt einen Vergleichs-Schnappschuss der manipulierbaren Objektzustände."""
        return {
            "is_open": bool(obj.get("is_open", False)),
            "is_locked": bool(obj.get("is_locked", False)),
            "state": str(obj.get("state", STATE_NORMAL)),
            "lit": bool(obj.get("lit", False)),
        }

    def record_player_tamper(self, obj: Mapping[str, Any]) -> None:
        """Speichert den Ausgangszustand eines vom Spieler veränderten Objekts."""
        with self.lock:
            obj_id = obj.get(ATTR_ID)
            if not isinstance(obj_id, str) or not obj_id or obj.get("linked_exit"):
                return
            if obj_id not in self.tamper_tracker:
                self.tamper_tracker[obj_id] = {
                    "baseline": self.snapshot_tamper_state(obj),
                    "reported_signature": None,
                }

    def prune_restored_tamper(self, obj: Mapping[str, Any]) -> None:
        """Entfernt den Tracker-Eintrag, wenn der Spieler den Ausgangszustand wiederhergestellt hat."""
        with self.lock:
            obj_id = obj.get(ATTR_ID)
            if not isinstance(obj_id, str) or obj_id not in self.tamper_tracker:
                return
            entry = self.tamper_tracker[obj_id]
            if self.snapshot_tamper_state(obj) == entry.get("baseline"):
                self.tamper_tracker.pop(obj_id, None)

    def _init_starting_item_meta(self) -> None:
        with self.lock:
            for obj_id, obj in self.objects.items():
                if obj_id in self.item_meta or not self._is_object_held_at_init(obj):
                    continue
                self.item_meta[obj_id] = {
                    "found_room_id": None,
                    "found_room_name": Texts.INV_FOUND_START,
                    "found_in_container": None,
                    "weighed_hand": False,
                    "hand_feel": None,
                    "weighed_exact_kg": None,
                    "ever_used": False,
                    "used_actions": [],
                }

    def _ensure_item_meta(self, item_id: str) -> ItemMetaData:
        meta = self.item_meta.get(item_id)
        if meta is None:
            meta = {
                "found_room_id": None,
                "found_room_name": "",
                "found_in_container": None,
                "weighed_hand": False,
                "hand_feel": None,
                "weighed_exact_kg": None,
                "ever_used": False,
                "used_actions": [],
            }
            self.item_meta[item_id] = meta
        return meta

    def record_item_found(
        self,
        item: ObjectData | dict[str, Any],
        source_location: str | None = None,
        *,
        force: bool = False,
    ) -> None:
        """Record the room (and optional container) where an item was first obtained."""
        with self.lock:
            item_id = item.get(ATTR_ID)
            if not isinstance(item_id, str) or not item_id:
                return
            meta = self._ensure_item_meta(item_id)
            if not force and meta.get("found_room_name"):
                return

            loc = source_location if source_location is not None else item.get("location")
            container_name: str | None = None
            if isinstance(loc, str) and loc in self.objects:
                container_name = str(self.objects[loc].get(ATTR_NAME, loc))

            visited: set[str] = set()
            curr = loc
            while isinstance(curr, str) and curr in self.objects and curr not in visited:
                visited.add(curr)
                curr = self.objects[curr].get("location")

            if isinstance(curr, str) and curr in self.rooms:
                found_room_id: str | None = curr
                found_room_name = str(self.rooms[curr].get(ATTR_NAME, curr))
            elif self.location in self.rooms:
                found_room_id = self.location
                found_room_name = str(self.rooms[self.location].get(ATTR_NAME, self.location))
            else:
                found_room_id = None
                found_room_name = Texts.INV_FOUND_UNKNOWN

            meta["found_room_id"] = found_room_id
            meta["found_room_name"] = found_room_name
            meta["found_in_container"] = container_name

    def record_item_hand_weighed(
        self, item: ObjectData | dict[str, Any], feel_label: str
    ) -> None:
        """Record qualitative hand-weighing feedback for an item."""
        with self.lock:
            item_id = item.get(ATTR_ID)
            if not isinstance(item_id, str) or not item_id:
                return
            meta = self._ensure_item_meta(item_id)
            meta["weighed_hand"] = True
            meta["hand_feel"] = feel_label

    def record_item_exact_weight(
        self, item: ObjectData | dict[str, Any], weight_kg: float
    ) -> None:
        """Record an exact single-item scale measurement in kilograms."""
        with self.lock:
            item_id = item.get(ATTR_ID)
            if not isinstance(item_id, str) or not item_id:
                return
            meta = self._ensure_item_meta(item_id)
            meta["weighed_exact_kg"] = round(max(0.0, float(weight_kg)), 4)
            meta["weighed_hand"] = True

    def invalidate_container_weight(self, container_id: str | None) -> None:
        """Clear cached weight measurements for ancestor containers when contents change."""
        with self.lock:
            curr = container_id
            visited: set[str] = set()
            while isinstance(curr, str) and curr in self.objects and curr not in visited:
                visited.add(curr)
                meta = self.item_meta.get(curr)
                if meta is not None:
                    meta["weighed_exact_kg"] = None
                    meta["weighed_hand"] = False
                    meta["hand_feel"] = None
                curr = self.objects[curr].get("location")

    def record_item_used(self, item: ObjectData | dict[str, Any], action: str) -> None:
        """Mark an item as having been meaningfully used for a given action."""
        with self.lock:
            item_id = item.get(ATTR_ID)
            if not isinstance(item_id, str) or not item_id:
                return
            meta = self._ensure_item_meta(item_id)
            meta["ever_used"] = True
            actions = meta.setdefault("used_actions", [])
            if action and action not in actions:
                actions.append(action)

    def is_item_combinable(self, obj: ObjectData, mode: str) -> bool:
        """Determine whether ``obj`` should be shown as combinable under ``mode``."""
        with self.lock:
            obj_id = obj.get(ATTR_ID)
            res_id = obj.get("resource_id")

            def _recipe_uses_obj(recipe: RecipeData) -> bool:
                if isinstance(obj_id, str) and (
                    obj_id in recipe.get("items", [])
                    or obj_id in recipe.get("tools", [])
                    or obj_id in recipe.get("ingredients", {})
                ):
                    return True
                if isinstance(res_id, str) and res_id and res_id in recipe.get("ingredients", {}):
                    return True
                return False

            if mode == "all":
                if obj.get("combinable_hint") is False:
                    return False
                return obj.get("combinable_hint") is True or any(
                    _recipe_uses_obj(recipe) for recipe in self.combinations
                )
            if mode == "discovered":
                if obj.get("combinable_hint") is True:
                    return True
                if obj.get("combinable_hint") is False:
                    return False
                return any(
                    _recipe_uses_obj(recipe)
                    and isinstance(recipe.get("blueprint"), str)
                    and bool(recipe.get("blueprint"))
                    and recipe["blueprint"] in self.knowledge
                    for recipe in self.combinations
                )
            return False

    def build_inventory_table(self) -> InventoryTableData:
        """Build the structured tabular inventory view for CLI, GUI, and snapshot consumers."""
        from engine.handlers.common import CommonHandler

        with self.lock:
            settings = self.config.get("settings", {})
            comb_mode = str(settings.get("inventory_combinable_hint", "discovered")).lower()
            if comb_mode not in {"discovered", "all", "off"}:
                comb_mode = "discovered"
            show_weight_cfg = settings.get("inventory_show_weight", "auto")

            items = [o for o in self.objects.values() if o.get("location") == LOC_INVENTORY]
            normal_items: list[ObjectData] = []
            resources: dict[str, dict[str, Any]] = {}

            for item in items:
                if item.get("is_resource"):
                    count = int(item.get("count", 1))
                    if count <= 0:
                        continue
                    r_id = str(item.get("resource_id") or item[ATTR_ID])
                    if r_id in resources:
                        resources[r_id]["count"] += count
                        resources[r_id]["objs"].append(item)
                    else:
                        resources[r_id] = {
                            "name": str(item[ATTR_NAME]),
                            "count": count,
                            "objs": [item],
                        }
                else:
                    normal_items.append(item)

            entries: list[tuple[str, str, ObjectData, ItemMetaData, bool, bool]] = []
            carried_metas: list[ItemMetaData] = []

            for res in resources.values():
                objs: list[ObjectData] = res["objs"]
                primary = objs[0]
                meta = next(
                    (self.item_meta[o[ATTR_ID]] for o in objs if o.get(ATTR_ID) in self.item_meta),
                    {},
                )
                ever_used = any(
                    bool(self.item_meta.get(o.get(ATTR_ID, ""), {}).get("ever_used", False))
                    for o in objs
                )
                is_comb = any(self.is_item_combinable(o, comb_mode) for o in objs)
                display_name = f"{res['count']}x {res['name']}"
                entries.append((str(primary[ATTR_ID]), display_name, primary, meta, ever_used, is_comb))
                carried_metas.append(meta)

            for item in normal_items:
                item_id = str(item[ATTR_ID])
                meta = self.item_meta.get(item_id, {})
                name = str(item[ATTR_NAME])
                if CommonHandler.is_open_container(item):
                    content_str = CommonHandler.format_contents_recursive(self, item_id)
                    name += Texts.INV_TAG_OPEN
                    if content_str:
                        name += Texts.INV_CONTAINS.format(content_str)
                    else:
                        name += Texts.INV_EMPTY_CONTAINER_LABEL
                elif item.get("type") == TYPE_CONTAINER and not CommonHandler.should_hide_closed_container_state(item):
                    name += Texts.INV_TAG_CLOSED
                if self.is_object_emitting_light(item):
                    fuel = item.get("fuel")
                    if fuel is not None:
                        name += Texts.INV_TAG_LIT_FUEL.format(fuel=float(fuel))
                    else:
                        name += Texts.INV_TAG_LIT
                ever_used = bool(meta.get("ever_used", False))
                is_comb = self.is_item_combinable(item, comb_mode)
                entries.append((item_id, name, item, meta, ever_used, is_comb))
                carried_metas.append(meta)

            if show_weight_cfg is True:
                show_weight = True
            elif show_weight_cfg is False:
                show_weight = False
            else:
                has_scale = any(bool(o.get("is_scale")) for o in self.objects.values())
                has_weighed = any(
                    bool(m.get("weighed_hand")) or m.get("weighed_exact_kg") is not None
                    for m in carried_metas
                )
                show_weight = has_scale or has_weighed
            show_combinable = comb_mode != "off"

            columns: list[InventoryTableColumn] = [
                {"key": "item", "label": Texts.INV_COL_ITEM, "align": "left"},
                {"key": "found_at", "label": Texts.INV_COL_FOUND, "align": "left"},
            ]
            if show_weight:
                columns.append({"key": "weight", "label": Texts.INV_COL_WEIGHT, "align": "right"})
            if show_combinable:
                columns.append({"key": "combinable", "label": Texts.INV_COL_COMBINABLE, "align": "left"})
            columns.append({"key": "used", "label": Texts.INV_COL_USED, "align": "left"})

            rows: list[InventoryTableRow] = []
            for item_id, display_name, item_obj, meta, ever_used, is_comb in entries:
                found_room = str(meta.get("found_room_name") or Texts.INV_FOUND_UNKNOWN)
                found_container = meta.get("found_in_container")
                if found_container and found_room != Texts.INV_FOUND_START:
                    found_label = Texts.INV_FOUND_WITH_CONTAINER.format(
                        room=found_room, container=found_container
                    )
                else:
                    found_label = found_room

                exact_kg = meta.get("weighed_exact_kg")
                if exact_kg is not None:
                    weight_label = f"{float(exact_kg):.2f}".replace(".", ",") + Texts.INV_WEIGHT_EXACT_UNIT
                elif meta.get("weighed_hand") and meta.get("hand_feel"):
                    weight_label = str(meta["hand_feel"])
                else:
                    weight_label = Texts.INV_WEIGHT_UNKNOWN

                if comb_mode == "all":
                    comb_label = Texts.INV_BOOL_YES if is_comb else Texts.INV_BOOL_NO
                elif comb_mode == "discovered":
                    comb_label = Texts.INV_BOOL_YES if is_comb else Texts.INV_COMBINABLE_UNKNOWN
                else:
                    comb_label = ""

                used_label = Texts.INV_BOOL_YES if ever_used else Texts.INV_BOOL_NO

                row: InventoryTableRow = {
                    "id": item_id,
                    "item": display_name,
                    "raw_name": str(item_obj[ATTR_NAME]),
                    "found_at": found_label,
                    "used": used_label,
                    "ever_used": ever_used,
                    "is_lit": self.is_object_emitting_light(item_obj),
                }
                if show_weight:
                    row["weight"] = weight_label
                if show_combinable:
                    row["combinable"] = comb_label
                rows.append(row)

            if not rows:
                return {
                    "title": Texts.INV_TABLE_TITLE,
                    "empty": True,
                    "columns": columns,
                    "rows": [],
                    "text": Texts.INV_EMPTY,
                }

            col_widths: list[int] = []
            for col in columns:
                c_key = col["key"]
                max_len = len(col["label"])
                for row in rows:
                    max_len = max(max_len, len(str(row.get(c_key, ""))))
                col_widths.append(max_len)

            def _format_cells(values: list[str]) -> str:
                padded: list[str] = []
                for col, width, val in zip(columns, col_widths, values, strict=False):
                    padded.append(val.rjust(width) if col["align"] == "right" else val.ljust(width))
                return " | ".join(padded).rstrip()

            lines: list[str] = [
                f"{Texts.INV_TABLE_TITLE}:",
                _format_cells([col["label"] for col in columns]),
                "-+-".join("-" * width for width in col_widths),
            ]
            for row in rows:
                lines.append(_format_cells([str(row.get(col["key"], "")) for col in columns]))

            return {
                "title": Texts.INV_TABLE_TITLE,
                "empty": False,
                "columns": columns,
                "rows": rows,
                "text": "\n".join(lines),
            }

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
                raise ValueError(
                    Texts.ERR_NPC_STATE_MISSING.format(
                        npc_id=npc.get("id"), state=new_state
                    )
                )
            if new_state is not None:
                npc["state"] = new_state
            self._hydrate_npc(npc)

    def clone(self) -> GameState:
        with self.lock:
            clone = GameState(copy.deepcopy(self.config), silent=True)
            clone.rng = random.Random()
            clone.rng.setstate(self.rng.getstate())
            if not clone.deserialize_state(self.serialize_state(), allow_chapter_mismatch=False):
                raise ValueError(Texts.ERR_CLONE_FAILED)
            clone.undo_stack.clear()
            clone.silent = True
            return clone

    def push_undo_snapshot(self) -> dict[str, Any]:
        """Record a compact rollback snapshot on the bounded in-memory undo stack."""
        with self.lock:
            entry: dict[str, Any] = {
                "state": self.serialize_state(),
                "logs": copy.deepcopy(self.logs),
                "rng_state": self.rng.getstate(),
                "last_subject_id": self.last_subject_id,
                "last_npc_id": self.last_npc_id,
                "last_command": self.last_command,
            }
            self.undo_stack.append(entry)
            if len(self.undo_stack) > self._undo_max_depth:
                del self.undo_stack[: -self._undo_max_depth]
            return entry

    def can_undo(self) -> bool:
        """Return True if at least one previous turn snapshot can be restored."""
        with self.lock:
            return bool(self.undo_stack)

    def state_fingerprint(self) -> tuple[Any, ...]:
        """Compute a lightweight hashable snapshot to detect no-op commands."""
        with self.lock:
            partner_id = (
                self.dialogue_partner.get("id")
                if isinstance(self.dialogue_partner, dict)
                else None
            )
            objects_sig = tuple(
                (
                    oid,
                    obj.get("location"),
                    obj.get("is_open"),
                    obj.get("is_locked"),
                    obj.get("state"),
                    obj.get("lit"),
                    obj.get("count"),
                    obj.get("fuel"),
                    obj.get("floating"),
                )
                for oid, obj in sorted(self.objects.items())
            )
            npcs_sig = tuple(
                (
                    npc.get("id"),
                    npc.get("location"),
                    npc.get("state"),
                    npc.get("alive"),
                    npc.get("incapacitated"),
                    bool(npc.get("active_order")),
                )
                for npc in self.npcs
            )
            rooms_sig = tuple(
                (rid, room.get("state"), room.get("visited"), room.get("gravity"))
                for rid, room in sorted(self.rooms.items())
            )
            return (
                self.time,
                self.location,
                self.previous_location,
                self.elevation,
                self.hidden_in,
                self.weather,
                self.stability,
                self.game_over,
                self.pending_chapter_load,
                self.dialogue_active,
                partner_id,
                frozenset(self.knowledge),
                len(self.tamper_tracker),
                objects_sig,
                npcs_sig,
                rooms_sig,
            )

    def pop_undo(self) -> bool:
        """Restore the most recent turn snapshot, preserving older undo entries."""
        with self.lock:
            if not self.undo_stack:
                return False
            entry = self.undo_stack.pop()
            if not self.deserialize_state(entry["state"], _preserve_undo=True):
                self.undo_stack.append(entry)
                return False
            self.logs = copy.deepcopy(entry["logs"])
            self.rng.setstate(entry["rng_state"])
            self.last_subject_id = entry.get("last_subject_id")
            self.last_npc_id = entry.get("last_npc_id")
            self.last_command = entry.get("last_command")
            self.pending_chapter_load = None
            self.dialogue_active = False
            self.dialogue_partner = None
            self.disambiguation = None
            self.pending_interaction = None
            return True

    def visit_room(self, room_id: str) -> None:
        with self.lock:
            if room_id in self.rooms:
                self.rooms[room_id]["visited"] = True

    def render_text(
        self,
        text: str,
        *,
        context_npc: NPCData | None = None,
        allow_room_placeholders: bool = False,
    ) -> str:
        """Render declarative inline directives, {expr} interpolations, snippets, and <> glue."""
        with self.lock:
            return render_text_template(
                self,
                text,
                context_npc=context_npc,
                allow_room_placeholders=allow_room_placeholders,
            )

    def _substitute_room_placeholders(self, text: str) -> str:
        return self.render_text(text, allow_room_placeholders=True)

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

    def is_dark_time_phase(self) -> bool:
        """Return whether the current in-game clock falls within the 'dark' phase (18:30-06:00)."""
        with self.lock:
            clock_start = self.config.get("meta", {}).get("clock_start_minutes", 0)
            base_min = (
                int(clock_start)
                if isinstance(clock_start, int) and not isinstance(clock_start, bool)
                else 0
            )
            current_min = (base_min + int(self.time)) % 1440
            start_min, end_min = EventManager.TIME_PHASES["dark"]
            return EventManager._minute_in_range(current_min, start_min, end_min)

    @staticmethod
    def is_object_emitting_light(obj: ObjectData) -> bool:
        """Return whether an object is an active, fueled, unbroken lit light source."""
        if not obj.get("light_source") or not obj.get("lit"):
            return False
        if obj.get("state") in {STATE_BROKEN, STATE_SABOTAGED}:
            return False
        fuel = obj.get("fuel")
        if fuel is not None and float(fuel) <= 0.0:
            return False
        return True

    def _light_reaches_room(self, obj: ObjectData, room_id: str) -> bool:
        """Return whether light from ``obj`` reaches ``room_id`` (unblocked by opaque containers)."""
        loc = obj.get("location")
        visited: set[str] = set()
        obj_id = obj.get("id")
        if isinstance(obj_id, str):
            visited.add(obj_id)
        while isinstance(loc, str):
            if loc == room_id:
                return True
            if loc == LOC_INVENTORY:
                if room_id != self.location:
                    return False
                if self.hidden_in:
                    hide_obj = self.objects.get(self.hidden_in)
                    if (
                        hide_obj
                        and hide_obj.get("type") == TYPE_CONTAINER
                        and not hide_obj.get("is_open", True)
                        and not hide_obj.get("transparent", False)
                    ):
                        return False
                return True
            if loc in self.objects:
                if loc in visited:
                    return False
                visited.add(loc)
                parent = self.objects[loc]
                if (
                    parent.get("type") == TYPE_CONTAINER
                    and not parent.get("is_open", True)
                    and not parent.get("transparent", False)
                ):
                    return False
                loc = parent.get("location")
                continue
            npc = next((n for n in self.npcs if n.get("id") == loc), None)
            if npc is not None:
                return (
                    not npc.get("remote_comms", False)
                    and npc.get("alive", True) is not False
                    and not bool(npc.get("incapacitated", False))
                    and npc.get("location") == room_id
                )
            return False
        return False

    def get_active_light_sources(self, room_id: str | None = None) -> list[ObjectData]:
        """Return all active light sources illuminating ``room_id`` (defaults to player's room)."""
        with self.lock:
            rid = room_id or self.location
            return [
                obj
                for obj in self.objects.values()
                if self.is_object_emitting_light(obj) and self._light_reaches_room(obj, rid)
            ]

    def is_room_naturally_dark(self, room_id: str | None = None) -> bool:
        """Return whether ``room_id`` has no ambient light (ignoring active light sources)."""
        with self.lock:
            rid = room_id or self.location
            room = self.rooms.get(rid)
            if not room:
                return False
            if room.get("dark") is True:
                return True
            if room.get("dark") is False:
                return False
            if room.get("dark_at_night") is True:
                return self.is_dark_time_phase()
            if self.config.get("settings", {}).get("outdoor_dark_at_night", False):
                tags = room.get("tags") or []
                if bool(
                    room.get("outdoor", False)
                    or "outdoor" in tags
                    or "outside" in tags
                ):
                    return self.is_dark_time_phase()
            return False

    def _player_provides_light(self) -> bool:
        if not (hasattr(self, "passive_effects") and self.passive_effects.provides_light()):
            return False
        if self.hidden_in:
            spot = self.objects.get(self.hidden_in)
            if spot and spot.get("type") == TYPE_CONTAINER and not spot.get("is_open", False):
                if not spot.get("transparent", False):
                    return False
        return True

    def is_room_dark(
        self, room_id: str | None = None, *, _visited: frozenset[str] = frozenset()
    ) -> bool:
        """Return whether ``room_id`` is currently pitch-dark (naturally dark and unlit)."""
        with self.lock:
            rid = room_id or self.location
            if not self.is_room_naturally_dark(rid):
                return False
            if self.get_active_light_sources(rid):
                return False
            if rid == self.location and self._player_provides_light():
                return False
            if not hasattr(self, "connections"):
                return True

            visited: set[str] = set(_visited) - {rid}
            queue: deque[str] = deque([rid])
            while queue:
                curr = queue.popleft()
                if curr in visited:
                    continue
                visited.add(curr)
                if curr != rid:
                    if (
                        not self.is_room_naturally_dark(curr)
                        or self.get_active_light_sources(curr)
                        or (curr == self.location and self._player_provides_light())
                    ):
                        return False
                for conn in self.connections.get_connections_to(curr):
                    if conn.light_mode == "full" and conn.source_room not in visited:
                        queue.append(conn.source_room)
                for conn in self.connections.get_connections_from(curr):
                    if (
                        conn.kind == "portal"
                        and conn.light_mode == "full"
                        and conn.target_room not in visited
                    ):
                        queue.append(conn.target_room)
            return True

    def get_visible_exits(self, room_id: str | None = None) -> list[str]:
        """Return exits perceptible to the player from ``room_id``."""
        with self.lock:
            rid = room_id or self.location
            room = self.rooms.get(rid)
            if not room:
                return []
            exits = room.get("exits", {})
            is_dark = self.is_room_dark(rid)
            visible: list[str] = []
            if not is_dark:
                visible.extend(exits.keys())
                if hasattr(self, "connections"):
                    for conn in self.connections.get_connections_from(rid):
                        if (
                            conn.kind == "portal"
                            and conn.passable
                            and conn.direction
                            and conn.direction not in visible
                        ):
                            visible.append(conn.direction)
                return visible
            if hasattr(self, "connections"):
                for conn in self.connections.get_connections_from(rid):
                    if conn.kind == "acoustic" or not conn.direction:
                        continue
                    if conn.kind == "portal" and not conn.passable:
                        continue
                    if conn.direction in visible:
                        continue
                    if (
                        (rid == self.location and self.previous_location and conn.target_room == self.previous_location)
                        or (conn.light_mode in {"spill", "full"} and not self.is_room_dark(conn.target_room))
                    ):
                        visible.append(conn.direction)
                return visible
            for direction, dest in exits.items():
                if rid == self.location and self.previous_location and dest == self.previous_location:
                    visible.append(direction)
                    continue
                if dest in self.rooms and not self.is_room_dark(dest):
                    doors = get_exit_doors(self, rid, direction)
                    if all(
                        bool(d.get("is_open", True))
                        or d.get("state") == STATE_BROKEN
                        or bool(d.get("transparent", False))
                        for d in doors
                    ):
                        visible.append(direction)
            return visible

    def render_room_desc(self, room_id: str, *, for_remote_view: bool = False) -> str:
        with self.lock:
            if not for_remote_view and self.hidden_in:
                container = self.objects.get(self.hidden_in)
                name = container[ATTR_NAME] if container else Texts.STATE_HIDDEN_CONTAINER_FALLBACK
                return Texts.STATE_HIDDEN_DESC.format(name=name)

            room = self.rooms.get(room_id)
            if not room:
                return Texts.ERR_ROOM_NOT_FOUND.format(room_id=room_id)

            if self.is_room_dark(room_id):
                dark_raw = room.get("dark_desc")
                if isinstance(dark_raw, str) and dark_raw:
                    description = self._substitute_room_placeholders(dark_raw)
                else:
                    description = Texts.LOOK_DARK_ROOM_DEFAULT
                if not for_remote_view and self.elevation > 0:
                    description += Texts.STATE_ELEVATION_NOTE.format(level=self.elevation)
                return description

            base_desc = self._select_variant_text(
                room.get("desc_variants"), str(room.get(ATTR_DESC, ""))
            )
            description = self._substitute_room_placeholders(base_desc)
            addons = self._collect_addon_texts(room.get("desc_addons"))
            if addons:
                addon_block = " ".join(self._substitute_room_placeholders(a) for a in addons)
                description = f"{description} {addon_block}".strip() if description else addon_block
            if not for_remote_view and self.elevation > 0:
                description += Texts.STATE_ELEVATION_NOTE.format(level=self.elevation)
            return description

    def render_object_desc(self, obj: ObjectData) -> str:
        with self.lock:
            if (
                (obj.get("openable") or obj.get("type") == "container")
                and obj.get("is_open")
                and obj.get("open_desc")
            ):
                base_raw = str(obj["open_desc"])
            else:
                base_raw = self._select_variant_text(
                    obj.get("desc_variants"), str(obj.get(ATTR_DESC, Texts.LOOK_DEFAULT))
                )
            base_desc = self.render_text(base_raw)
            addons = self._collect_addon_texts(obj.get("desc_addons"))
            if addons:
                addon_block = " ".join(self.render_text(a) for a in addons)
                return f"{base_desc} {addon_block}".strip() if base_desc else addon_block
            return base_desc

    def get_room_img(self, room_id: str, *, ignore_dark: bool = False) -> str:
        with self.lock:
            room = self.rooms.get(room_id)
            if not room:
                return "???"
            if not ignore_dark and self.is_room_dark(room_id):
                dark_img = room.get("dark_img")
                if isinstance(dark_img, str) and dark_img:
                    return dark_img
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

    def log(self, type_str: str, text: Any, *, table: InventoryTableData | None = None) -> None:
        if self.silent:
            return
        with self.lock:
            entry: LogEntry = {"type": type_str, "text": str(text), "turn": self.time}
            if table is not None:
                entry["table"] = table
            self.logs.append(entry)

    def get_logs(self) -> list[LogEntry]:
        with self.lock:
            return list(self.logs)

    def get_snapshot(self) -> GameSnapshot:
        with self.lock:
            room = self.rooms.get(self.location)
            room_is_dark = self.is_room_dark(self.location)
            room_has_dark_img = bool(
                room_is_dark
                and room
                and isinstance(room.get("dark_img"), str)
                and room["dark_img"]
            )
            partner_name = None
            partner_img = None
            dialogue_img_val = "???"
            if self.dialogue_active and self.dialogue_partner:
                partner_name = self.dialogue_partner[ATTR_NAME]
                if not room_is_dark or self.dialogue_partner.get("remote_comms", False):
                    partner_img = self.dialogue_partner.get("img")
                    dialogue_img_val = partner_img or partner_name or "???"
            present_npcs: list[str] = []
            present_npc_imgs: list[str] = []
            if not room_is_dark:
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

            visible_exits = self.get_visible_exits(self.location) if room else []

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
                    sight_edges: list[tuple[str | None, str]] = []
                    if hasattr(self, "connections"):
                        for conn in self.connections.get_connections_from(rid):
                            if (
                                conn.kind == "portal"
                                and conn.target_room in visited_room_ids
                                and (conn.can_peek or conn.clear_sight)
                            ):
                                sight_edges.append((conn.direction, conn.target_room))
                    visited_rooms[rid] = {
                        "name": rdata.get(ATTR_NAME, rid),
                        "exits": dict(rdata.get("exits", {})),
                        "sight_edges": sight_edges,
                        "has_npc": rid in npc_rooms and rid in visible_rooms and not self.is_room_dark(rid),
                        "has_noise": rid in audible_noise_rooms and rid not in visible_rooms,
                        "outdoor": is_outdoor,
                        "is_dark": self.is_room_dark(rid),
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
                "room_img_fallback": self.get_room_img(self.location, ignore_dark=True) if room else "???",
                "dialogue_active": self.dialogue_active,
                "dialogue_header": (
                    Texts.STATE_DIALOGUE_SNAPSHOT_HEADER.format(npc=partner_name.upper())
                    if partner_name
                    else ""
                ),
                "dialogue_img": dialogue_img_val,
                "logs": list(self.logs),
                "elevation": self.elevation,
                "present_npcs": present_npcs,
                "present_npc_imgs": present_npc_imgs,
                "room_is_dark": room_is_dark,
                "room_has_dark_img": room_has_dark_img,
                "exits": visible_exits,
                "active_quest_info": active_quest_info,
                "minimap_enabled": minimap_enabled,
                "minimap_position": minimap_position,
                "minimap_data": minimap_data,
                "ui_mode": str(self.config.get("ui_mode") or "classic"),
                "inventory_table": self.build_inventory_table(),
                "affordances": self.build_affordances(),
            }

    def build_affordances(self) -> AffordancesData:
        """Build clickable parser affordance chips for the current game state."""
        from engine.handlers.common import CommonHandler

        with self.lock:
            enabled = bool(self.config.get("settings", {}).get("show_affordances", True))
            if not enabled or self.game_over:
                return {"enabled": False, "mode": "explore", "chips": []}

            chips: list[AffordanceChip] = []

            if self.disambiguation is not None:
                for idx, cand in enumerate(self.disambiguation.get("candidates", []), start=1):
                    name = str(cand.get(ATTR_NAME, f"Option {idx}"))
                    num_cmd = str(idx)
                    chips.append(
                        {
                            "id": f"disambig:{idx}",
                            "label": f"[{idx}] {name}",
                            "command": num_cmd,
                            "kind": "dialogue",
                            "insert_text": num_cmd,
                            "hint": num_cmd,
                        }
                    )
                chips.append(
                    {
                        "id": "action:cancel",
                        "label": Texts.AFFORDANCE_LABEL_CANCEL,
                        "command": Texts.AFFORDANCE_CMD_CANCEL,
                        "kind": "action",
                        "insert_text": Texts.AFFORDANCE_CMD_CANCEL,
                        "hint": Texts.AFFORDANCE_CMD_CANCEL,
                    }
                )
                return {"enabled": True, "mode": "disambiguation", "chips": chips}

            if self.dialogue_active and self.dialogue_partner is not None:
                visible_topics, _ = self.dialogue_system.get_visible_topics(self.dialogue_partner)
                for idx, (topic_key, entry) in enumerate(visible_topics, start=1):
                    raw_lbl = (
                        str(entry.get("label", topic_key))
                        if isinstance(entry, dict)
                        else topic_key.capitalize()
                    )
                    short_lbl = (
                        raw_lbl if len(raw_lbl) <= 38 else raw_lbl[:37].rstrip() + "…"
                    )
                    num_cmd = str(idx)
                    chips.append(
                        {
                            "id": f"dialogue:{topic_key}",
                            "label": f"[{idx}] {short_lbl}",
                            "command": num_cmd,
                            "kind": "dialogue",
                            "insert_text": num_cmd,
                            "hint": raw_lbl,
                        }
                    )
                if self.config.get("knowledge_notes") or self.knowledge:
                    chips.append(
                        {
                            "id": "action:notes",
                            "label": Texts.AFFORDANCE_LABEL_NOTES,
                            "command": Texts.AFFORDANCE_CMD_NOTES,
                            "kind": "action",
                            "insert_text": Texts.AFFORDANCE_CMD_NOTES,
                            "hint": Texts.AFFORDANCE_CMD_NOTES,
                        }
                    )
                chips.append(
                    {
                        "id": "action:end_dialogue",
                        "label": Texts.AFFORDANCE_LABEL_END_DIALOGUE,
                        "command": Texts.AFFORDANCE_CMD_END_DIALOGUE,
                        "kind": "action",
                        "insert_text": Texts.AFFORDANCE_CMD_END_DIALOGUE,
                        "hint": Texts.AFFORDANCE_CMD_END_DIALOGUE,
                    }
                )
                return {"enabled": True, "mode": "dialogue", "chips": chips}

            if self.hidden_in is not None:
                chips.extend(
                    [
                        {
                            "id": "action:leave_hide",
                            "label": Texts.AFFORDANCE_LABEL_LEAVE_HIDE,
                            "command": Texts.AFFORDANCE_CMD_LEAVE_HIDE,
                            "kind": "exit",
                            "insert_text": Texts.AFFORDANCE_CMD_LEAVE_HIDE,
                            "hint": Texts.AFFORDANCE_CMD_LEAVE_HIDE,
                        },
                        {
                            "id": "action:look",
                            "label": Texts.AFFORDANCE_LABEL_LOOK,
                            "command": Texts.AFFORDANCE_CMD_LOOK,
                            "kind": "action",
                            "insert_text": Texts.AFFORDANCE_CMD_LOOK,
                            "hint": Texts.AFFORDANCE_CMD_LOOK,
                        },
                        {
                            "id": "action:listen",
                            "label": Texts.AFFORDANCE_LABEL_LISTEN,
                            "command": Texts.AFFORDANCE_CMD_LISTEN,
                            "kind": "action",
                            "insert_text": Texts.AFFORDANCE_CMD_LISTEN,
                            "hint": Texts.AFFORDANCE_CMD_LISTEN,
                        },
                        {
                            "id": "action:wait",
                            "label": Texts.AFFORDANCE_LABEL_WAIT,
                            "command": Texts.AFFORDANCE_CMD_WAIT,
                            "kind": "action",
                            "insert_text": Texts.AFFORDANCE_CMD_WAIT,
                            "hint": Texts.AFFORDANCE_CMD_WAIT,
                        },
                    ]
                )
                return {"enabled": True, "mode": "hidden", "chips": chips}

            room_is_dark = self.is_room_dark(self.location)
            room = self.rooms.get(self.location)

            # 1. Exits
            if room:
                for direction in self.get_visible_exits(self.location):
                    dir_label = Texts.direction_name(direction)
                    cmd = dir_label.lower()
                    chips.append(
                        {
                            "id": f"exit:{direction}",
                            "label": dir_label,
                            "command": cmd,
                            "kind": "exit",
                            "insert_text": cmd,
                            "hint": cmd,
                        }
                    )

            # 2. Present NPCs
            if not room_is_dark:
                for npc in self.npcs:
                    if (
                        npc.get("location") != self.location
                        or npc.get("alive") is False
                        or npc.get("remote_comms", False)
                    ):
                        continue
                    disp_name = (
                        self.ai.get_display_name(npc)
                        if hasattr(self, "ai")
                        else str(npc[ATTR_NAME])
                    )
                    if disp_name != str(npc[ATTR_NAME]):
                        cmd = f"{Texts.AFFORDANCE_CMD_LOOK} {disp_name}"
                    else:
                        cmd = f"{Texts.AFFORDANCE_CMD_TALK} {disp_name}"
                    chips.append(
                        {
                            "id": f"npc:{npc.get(ATTR_ID, disp_name)}",
                            "label": disp_name,
                            "command": cmd,
                            "kind": "npc",
                            "insert_text": disp_name,
                            "hint": cmd,
                        }
                    )

            # 3. Closed Doors & Visible Portals
            listed_obj_ids: set[str] = set()
            doors = get_connecting_doors(self, self.location)
            for door in doors:
                did = str(door.get(ATTR_ID, ""))
                if room_is_dark and not self.connections.is_object_visible_in_dark(
                    door, self.location
                ):
                    continue
                if did:
                    listed_obj_ids.add(did)
                if not door.get("is_open", True):
                    d_name = str(door[ATTR_NAME])
                    cmd = f"{Texts.AFFORDANCE_CMD_OPEN} {d_name}"
                    chips.append(
                        {
                            "id": f"door:{did or d_name}",
                            "label": Texts.AFFORDANCE_PREFIX_OPEN.format(name=d_name),
                            "command": cmd,
                            "kind": "portal",
                            "insert_text": d_name,
                            "hint": cmd,
                        }
                    )

            portals = get_connecting_portals(self, self.location)
            for portal in portals:
                pid = str(portal.get(ATTR_ID, ""))
                if (pid and pid in listed_obj_ids) or portal.get("type") == TYPE_SCENERY:
                    continue
                if room_is_dark and not self.connections.is_object_visible_in_dark(
                    portal, self.location
                ):
                    continue
                if pid:
                    listed_obj_ids.add(pid)
                p_name = str(portal[ATTR_NAME])
                conn = (
                    self.connections.get_portal_connection(self.location, portal)
                    if hasattr(self, "connections")
                    else None
                )
                if (
                    portal.get("openable")
                    and not portal.get("is_open", True)
                    and not CommonHandler.should_hide_closed_container_state(portal)
                ):
                    cmd = f"{Texts.AFFORDANCE_CMD_OPEN} {p_name}"
                    label = Texts.AFFORDANCE_PREFIX_OPEN.format(name=p_name)
                elif conn is not None and conn.can_peek:
                    cmd = f"{Texts.AFFORDANCE_CMD_PEEK} {p_name}"
                    label = Texts.AFFORDANCE_PREFIX_PEEK.format(name=p_name)
                else:
                    cmd = f"{Texts.AFFORDANCE_CMD_LOOK} {p_name}"
                    label = p_name
                chips.append(
                    {
                        "id": f"portal:{pid or p_name}",
                        "label": label,
                        "command": cmd,
                        "kind": "portal",
                        "insert_text": p_name,
                        "hint": cmd,
                    }
                )

            # 4. Visible Room Objects & Open Container Contents (safe inspect on left-click)
            direct_objs = [
                o for o in self.objects.values() if o.get("location") == self.location
            ]
            priority_objs: list[ObjectData] = []
            secondary_objs: list[ObjectData] = []

            def _is_dark_hidden(obj: ObjectData) -> bool:
                return room_is_dark and not self.connections.is_object_visible_in_dark(
                    obj, self.location
                )

            for obj in direct_objs:
                oid = str(obj.get(ATTR_ID, ""))
                if (oid and oid in listed_obj_ids) or obj.get("type") == TYPE_SCENERY:
                    continue
                if _is_dark_hidden(obj):
                    continue
                obj_type = obj.get("type")
                if CommonHandler.is_open_container(obj):
                    for child in self.objects.values():
                        if child.get("location") != oid or child.get("type") == TYPE_SCENERY:
                            continue
                        cid = str(child.get(ATTR_ID, ""))
                        if cid and cid in listed_obj_ids:
                            continue
                        if not _is_dark_hidden(child):
                            priority_objs.append(child)
                            if cid:
                                listed_obj_ids.add(cid)
                    secondary_objs.append(obj)
                elif obj_type == TYPE_ITEM or (not obj_type and obj.get("weight", float("inf")) < float("inf")):
                    priority_objs.append(obj)
                elif obj_type in (TYPE_CONTAINER, TYPE_SURFACE, TYPE_FIXTURE):
                    secondary_objs.append(obj)
                if oid:
                    listed_obj_ids.add(oid)

            for obj in (priority_objs + secondary_objs)[:10]:
                oid = str(obj.get(ATTR_ID, ""))
                o_name = str(obj[ATTR_NAME])
                cmd = f"{Texts.AFFORDANCE_CMD_LOOK} {o_name}"
                chips.append(
                    {
                        "id": f"obj:{oid or o_name}",
                        "label": o_name,
                        "command": cmd,
                        "kind": "object",
                        "insert_text": o_name,
                        "hint": cmd,
                    }
                )

            # 5. Utility Actions
            chips.extend(
                [
                    {
                        "id": "action:look",
                        "label": Texts.AFFORDANCE_LABEL_LOOK,
                        "command": Texts.AFFORDANCE_CMD_LOOK,
                        "kind": "action",
                        "insert_text": Texts.AFFORDANCE_CMD_LOOK,
                        "hint": Texts.AFFORDANCE_CMD_LOOK,
                    },
                    {
                        "id": "action:inv",
                        "label": Texts.AFFORDANCE_LABEL_INV,
                        "command": Texts.AFFORDANCE_CMD_INV,
                        "kind": "action",
                        "insert_text": Texts.AFFORDANCE_CMD_INV,
                        "hint": Texts.AFFORDANCE_CMD_INV,
                    },
                ]
            )
            if self.config.get("knowledge_notes"):
                chips.append(
                    {
                        "id": "action:notes",
                        "label": Texts.AFFORDANCE_LABEL_NOTES,
                        "command": Texts.AFFORDANCE_CMD_NOTES,
                        "kind": "action",
                        "insert_text": Texts.AFFORDANCE_CMD_NOTES,
                        "hint": Texts.AFFORDANCE_CMD_NOTES,
                    }
                )
            chips.extend(
                [
                    {
                        "id": "action:listen",
                        "label": Texts.AFFORDANCE_LABEL_LISTEN,
                        "command": Texts.AFFORDANCE_CMD_LISTEN,
                        "kind": "action",
                        "insert_text": Texts.AFFORDANCE_CMD_LISTEN,
                        "hint": Texts.AFFORDANCE_CMD_LISTEN,
                    },
                    {
                        "id": "action:wait",
                        "label": Texts.AFFORDANCE_LABEL_WAIT,
                        "command": Texts.AFFORDANCE_CMD_WAIT,
                        "kind": "action",
                        "insert_text": Texts.AFFORDANCE_CMD_WAIT,
                        "hint": Texts.AFFORDANCE_CMD_WAIT,
                    },
                ]
            )
            return {"enabled": True, "mode": "explore", "chips": chips}

    def _visible_minimap_rooms(self) -> set[str]:
        """Return room IDs with direct line-of-sight from the player's current room."""
        visible: set[str] = {self.location} if self.location in self.rooms else set()
        cur_room = self.rooms.get(self.location)
        if not cur_room:
            return visible
        cur_dark = self.is_room_dark(self.location)
        for direction, dest_id in cur_room.get("exits", {}).items():
            if dest_id not in self.rooms:
                continue
            if cur_dark and self.is_room_dark(dest_id):
                continue
            doors = get_exit_doors(self, self.location, direction)
            if all(
                bool(d.get("is_open", True))
                or d.get("state") == STATE_BROKEN
                or bool(d.get("transparent", False))
                for d in doors
            ):
                visible.add(dest_id)
        if hasattr(self, "connections"):
            for conn in self.connections.get_connections_from(self.location):
                if conn.kind == "portal" and conn.clear_sight and conn.target_room in self.rooms:
                    if not cur_dark or not self.is_room_dark(conn.target_room):
                        visible.add(conn.target_room)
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
        self,
        item1_name: str,
        item2_name: str,
        verb: str = "use",
        *,
        log_success_before_effects: bool = False,
    ) -> CraftResult:
        with self.lock:
            return self.crafting.perform_combine(
                item1_name,
                item2_name,
                verb,
                log_success_before_effects=log_success_before_effects,
            )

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
            was_dark = self.is_room_dark(self.location)
            self.time += minutes
            ambient_factor = 1 - (0.9 ** minutes)
            for obj in self.objects.values():
                current = float(obj.get(ATTR_TEMP, 20))
                if current != 20:
                    updated = current + (20 - current) * ambient_factor
                    obj[ATTR_TEMP] = 20 if abs(updated - 20) < 0.5 else updated
                if obj.get("light_source") and obj.get("lit") and obj.get("state") not in {STATE_BROKEN, STATE_SABOTAGED}:
                    raw_fuel = obj.get("fuel")
                    if raw_fuel is not None:
                        old_fuel = float(raw_fuel)
                        if old_fuel <= 0.0:
                            obj["lit"] = False
                        else:
                            new_fuel = max(0.0, old_fuel - float(minutes))
                            obj["fuel"] = (
                                int(new_fuel)
                                if isinstance(raw_fuel, int) and float(new_fuel).is_integer()
                                else new_fuel
                            )
                            is_near = self._light_reaches_room(obj, self.location)
                            warn_at = obj.get("fuel_warn_at")
                            if (
                                warn_at is not None
                                and new_fuel > 0.0
                                and old_fuel > float(warn_at) >= new_fuel
                                and is_near
                            ):
                                self.log("info", Texts.LIGHT_FUEL_LOW.format(name=obj[ATTR_NAME]))
                            if new_fuel <= 0.0:
                                obj["lit"] = False
                                if is_near:
                                    self.log("alarm", Texts.LIGHT_FUEL_DEPLETED.format(name=obj[ATTR_NAME]))

            try:
                self.clocks.on_time_elapsed(minutes)
                self.events.update()
                self.trees.update()
                self.object_behavior.update(minutes)
                self.ai.process_all_npcs(minutes)
                self.events.update()
                self.trees.update()
            except (EffectProcessingError, KeyError, ValueError, TypeError, RuntimeError) as exc:
                logger.exception("Simulationsfehler: %s", exc)
                self.log("error", Texts.STATE_SIM_ERROR.format(error=exc))

            is_now_dark = self.is_room_dark(self.location)
            if not was_dark and is_now_dark:
                self.log("info", Texts.LIGHT_ROOM_NOW_DARK)
            elif was_dark and not is_now_dark:
                self.log("info", Texts.LIGHT_ROOM_NOW_LIT)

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
            "_door_prewarn_id",
            "_approach_warn_sig",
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
                "previous_location": self.previous_location,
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
                "relationships": copy.deepcopy(self.relationships.get_save_data()),
                "clocks": copy.deepcopy(self.clocks.serialize()),
                "trees": copy.deepcopy(self.trees.serialize()),
                "events": copy.deepcopy(self.events.events),
                "combinations": copy.deepcopy(self.combinations),
                "item_meta": copy.deepcopy(self.item_meta),
                "tamper_tracker": copy.deepcopy(self.tamper_tracker),
            }

    def deserialize_state(
        self,
        data: dict[str, Any],
        allow_chapter_mismatch: bool = False,
        *,
        _preserve_undo: bool = False,
    ) -> bool:
        with self.lock:
            old_quest_states = copy.deepcopy(self.quests.states)
            old_tree_states = copy.deepcopy(self.trees.states)
            old_relationships = copy.deepcopy(self.relationships.relations)
            old_clock_states = copy.deepcopy(self.clocks.states)
            try:
                if not isinstance(data, dict):
                    raise ValueError(Texts.ERR_SAVE_NOT_DICT)
                meta = data.get("meta", {})
                if not isinstance(meta, dict):
                    raise ValueError(Texts.ERR_SAVE_META_INVALID)
                if meta.get("schema_version") != SAVE_SCHEMA_VERSION:
                    raise ValueError(
                        Texts.ERR_SAVE_SCHEMA_UNSUPPORTED.format(
                            found=meta.get("schema_version"),
                            expected=SAVE_SCHEMA_VERSION,
                        )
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
                        Texts.ERR_SAVE_CHAPTER_MISMATCH.format(
                            saved=saved_chapter, current=current_chapter
                        )
                    )

                raw_rooms = data["rooms"]
                raw_objects = data["objects"]
                raw_npcs = data["npcs"]
                if not isinstance(raw_rooms, dict) or not raw_rooms:
                    raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="rooms"))
                if not isinstance(raw_objects, dict):
                    raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="objects"))
                if not isinstance(raw_npcs, list):
                    raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="npcs"))

                raw_combinations = data.get("combinations", self.combinations)
                if not isinstance(raw_combinations, list):
                    raise ValueError(
                        Texts.ERR_SAVE_FIELD_INVALID.format(field="combinations")
                    )
                raw_events = data.get("events", [])
                if not isinstance(raw_events, list):
                    raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="events"))
                raw_quests = data.get("quests", {})
                if not isinstance(raw_quests, dict):
                    raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="quests"))
                raw_knowledge = data.get("knowledge", [])
                if not isinstance(raw_knowledge, (list, set, tuple)):
                    raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="knowledge"))
                raw_item_meta = data.get("item_meta", {})
                if not isinstance(raw_item_meta, dict):
                    raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="item_meta"))
                new_item_meta: dict[str, ItemMetaData] = {
                    str(k): copy.deepcopy(v)
                    for k, v in raw_item_meta.items()
                    if isinstance(k, str) and isinstance(v, dict)
                }
                raw_tamper = data.get("tamper_tracker", {})
                if not isinstance(raw_tamper, dict):
                    raise ValueError(
                        Texts.ERR_SAVE_FIELD_INVALID.format(field="tamper_tracker")
                    )
                new_tamper_tracker: dict[str, dict[str, Any]] = {}
                for k, v in raw_tamper.items():
                    if not isinstance(k, str) or not isinstance(v, dict):
                        raise ValueError(Texts.ERR_SAVE_TAMPER_ENTRY_INVALID)
                    new_tamper_tracker[k] = copy.deepcopy(v)

                new_rooms = copy.deepcopy(raw_rooms)
                new_location = data["location"]
                if not isinstance(new_location, str) or new_location not in new_rooms:
                    raise ValueError(
                        Texts.ERR_SAVE_ROOM_MISSING.format(room_id=new_location)
                    )
                raw_prev = data.get("previous_location")
                new_previous_location = (
                    raw_prev if isinstance(raw_prev, str) and raw_prev in new_rooms else None
                )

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
                    raise ValueError(
                        Texts.ERR_SAVE_HIDDEN_MISSING.format(obj_id=new_hidden_in)
                    )
                new_game_over = bool(data.get("game_over", False))

                for npc in new_npcs:
                    if not isinstance(npc, dict):
                        raise ValueError(Texts.ERR_SAVE_NPC_ENTRY_INVALID)
                    self._prepare_npc_state(npc)
                for obj in new_objects.values():
                    if not isinstance(obj, dict):
                        raise ValueError(Texts.ERR_SAVE_OBJECT_ENTRY_INVALID)
                    obj.setdefault(ATTR_TEMP, 20)
                    obj.setdefault(ATTR_MATTER, MATTER_SOLID)

                self.quests.load_save_data(raw_quests)
                if "relationships" in data and data.get("relationships") is not None:
                    self.relationships.load_save_data(data["relationships"])
                else:
                    self.relationships.reset_to_defaults()
                if "clocks" in data and data.get("clocks") is not None:
                    validated_clocks = self.clocks.validate_serialized(data["clocks"])
                    self.clocks.load_save_data(validated_clocks)
                else:
                    self.clocks.load_definitions(self.config.get("clocks", {}))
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
                self.previous_location = new_previous_location
                self.time = new_time
                self.weather = new_weather
                self.stability = new_stability
                self.elevation = new_elevation
                self.knowledge = new_knowledge
                self.item_meta = new_item_meta
                self.tamper_tracker = new_tamper_tracker
                self.hidden_in = new_hidden_in
                self.game_over = new_game_over
                self.pending_chapter_load = None
                self.pending_interaction = None
                self.disambiguation = None
                self.dialogue_active = False
                self.dialogue_partner = None
                self.last_subject_id = None
                self.last_npc_id = None
                self.last_command = None
                if not _preserve_undo:
                    self.undo_stack.clear()
                self.logs.clear()
                self.dialogue_system._session_seq += 1
                self.dialogue_system._conversation_history.clear()
                self.dialogue_system.last_route_info = None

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
                self.relationships.relations = old_relationships
                self.clocks.states = old_clock_states
                logger.error(Texts.LOG_LOAD_FAILED, exc)
                return False
