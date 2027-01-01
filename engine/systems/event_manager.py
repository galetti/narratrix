from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.constants import LOC_VOID, STATE_BROKEN, STATE_SABOTAGED
from engine.handlers.common import CommonHandler
from engine.schema import ConditionSpec, EventData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class EventManager:
    MAX_TRIGGER_DEPTH: int = 16
    TIME_PHASES: dict[str, tuple[int, int]] = {
        "morning": (360, 720),
        "afternoon": (720, 1080),
        "evening": (1080, 1260),
        "night": (1260, 360),
        "day": (360, 1110),
        "dark": (1110, 360),
    }

    @staticmethod
    def _parse_hhmm(value: Any) -> int | None:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return int(value) % 1440
        if not isinstance(value, str) or ":" not in value:
            return None
        parts = value.strip().split(":", 1)
        try:
            hours = int(parts[0])
            minutes = int(parts[1])
        except ValueError:
            return None
        if hours == 24 and minutes == 0:
            return 1440
        if not (0 <= hours < 24 and 0 <= minutes < 60):
            return None
        return hours * 60 + minutes

    @staticmethod
    def _minute_in_range(minute: int, start_min: int, end_min: int) -> bool:
        if start_min == end_min:
            return True
        if end_min == 1440:
            return start_min <= minute < 1440
        if start_min < end_min:
            return start_min <= minute < end_min
        return minute >= start_min or minute < end_min

    def _find_npc(self, npc_id: Any) -> dict[str, Any] | None:
        return next(
            (
                entry
                for entry in self.game.npcs
                if entry.get("id") == npc_id or entry.get("name") == npc_id
            ),
            None,
        )

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.events: list[EventData] = []
        self._active_events: set[str] = set()
        self._trigger_depth: int = 0
        self._suppressed_sound_keys: set[tuple[Any, Any, Any]] = set()

    @staticmethod
    def _compare_numeric(actual: float, target: float, op: str, tolerance: float) -> bool:
        if op == "==":
            return abs(actual - target) <= tolerance
        if op == ">=":
            return actual >= target - tolerance
        if op == "<=":
            return actual <= target + tolerance
        if op == ">":
            return actual > target + tolerance
        if op == "<":
            return actual < target - tolerance
        return False

    def load_events(self, events_data: list[EventData]) -> None:
        self.events = events_data
        for event in self.events:
            event.setdefault("triggered", False)

    def has_event(self, event_id: str | None) -> bool:
        return any(event.get("id") == event_id for event in self.events)

    def update(self) -> None:
        for event in self.events:
            if self.game.game_over or self.game.pending_chapter_load:
                break
            if event.get("triggered") and not event.get("repeat", False):
                continue
            if (
                event.get("repeat", False)
                and event.get("last_triggered_at") == self.game.time
            ):
                continue
            if self._check_trigger(event):
                self._execute_event(event)

    def trigger_event_by_id(self, event_id: str) -> bool:
        if (
            event_id in self._active_events
            or self._trigger_depth >= self.MAX_TRIGGER_DEPTH
        ):
            return False
        event = next((entry for entry in self.events if entry.get("id") == event_id), None)
        if not event:
            return False
        if event.get("triggered") and not event.get("repeat", False):
            return False
        self._execute_event(event)
        return True

    def _check_trigger(self, event: EventData) -> bool:
        trigger_type = event.get("trigger", "manual")

        if trigger_type == "time":
            base_result = self.game.time >= event.get("trigger_time", 0)
        elif trigger_type == "location":
            target = event.get("location", event.get("value"))
            base_result = self.game.location == target
        elif trigger_type == "condition":
            base_result = self.evaluate_condition(event.get("condition", {}))
        elif trigger_type == "complex":
            conditions = event.get("conditions", [])
            operator = event.get("operator", "AND").upper()
            results = [self.evaluate_condition(condition) for condition in conditions]
            base_result = bool(results) and (
                all(results) if operator == "AND" else any(results)
            )
        else:  # manual
            return False

        # A time/location trigger may carry an additional guard condition.
        if trigger_type != "condition" and "condition" in event:
            base_result = base_result and self.evaluate_condition(event["condition"])
        return base_result

    def evaluate_condition(self, condition: ConditionSpec | Any) -> bool:
        if isinstance(condition, str):
            return condition in self.game.knowledge
        if not isinstance(condition, dict):
            return False

        condition_type = condition.get("type")
        negate = bool(condition.get("not", False))
        result = False

        if condition_type == "knowledge":
            result = condition.get("value") in self.game.knowledge
        elif condition_type == "location":
            result = self.game.location == condition.get("value")
        elif condition_type == "room_state":
            room_id = condition.get("room") or self.game.location
            room = self.game.rooms.get(room_id) if isinstance(room_id, str) else None
            target_state = condition.get("state", condition.get("value"))
            result = bool(room is not None and room.get("state", "normal") == target_state)
        elif condition_type == "room_dark":
            room_id = condition.get("room") or self.game.location
            expected = bool(condition.get("value", True))
            if isinstance(room_id, str) and room_id in self.game.rooms:
                result = self.game.is_room_dark(room_id) == expected
            else:
                result = False
        elif condition_type == "weather":
            values = condition.get("values")
            if isinstance(values, list):
                result = self.game.weather in values
            else:
                result = self.game.weather == condition.get("value")
        elif condition_type == "item_location":
            item_id = condition.get("item")
            item = self.game.objects.get(item_id) if isinstance(item_id, str) else None
            result = bool(item and item.get("location") == condition.get("location"))
        elif condition_type == "object_state":
            item_id = condition.get("item") or condition.get("id")
            entity: dict[str, Any] | None = (
                self.game.objects.get(item_id) if isinstance(item_id, str) else None
            )
            if entity is None and item_id is not None:
                entity = self._find_npc(item_id)
            if entity is not None:
                matches = True
                if "state" in condition:
                    matches = matches and entity.get("state") == condition.get("state")
                if "is_open" in condition:
                    matches = matches and bool(entity.get("is_open")) == bool(
                        condition.get("is_open")
                    )
                if "is_locked" in condition:
                    matches = matches and bool(entity.get("is_locked")) == bool(
                        condition.get("is_locked")
                    )
                if "lit" in condition:
                    matches = matches and bool(entity.get("lit", False)) == bool(
                        condition.get("lit")
                    )
                result = matches
        elif condition_type == "scale_weight":
            scale_id = (
                condition.get("item")
                or condition.get("id")
                or condition.get("target")
                or condition.get("container")
            )
            try:
                target_weight = float(condition.get("value", 0.0))
                tolerance = float(condition.get("tolerance", 1e-3))
            except (TypeError, ValueError):
                return False
            op = str(condition.get("op", "=="))
            scale_obj = self.game.objects.get(scale_id) if isinstance(scale_id, str) else None
            if (
                scale_obj is not None
                and isinstance(scale_id, str)
                and scale_obj.get("state") not in {STATE_BROKEN, STATE_SABOTAGED}
                and not CommonHandler.is_zero_gravity(self.game, scale_obj)
            ):
                total_weight = CommonHandler.get_scale_measured_weight(self.game, scale_id)
                result = self._compare_numeric(total_weight, target_weight, op, tolerance)
        elif condition_type == "gravity":
            room_id = condition.get("room") or self.game.location
            current_gravity = self.game.get_room_gravity(
                room_id if isinstance(room_id, str) else self.game.location
            )
            try:
                target_gravity = float(condition.get("value", 1.0))
                tolerance = float(condition.get("tolerance", 1e-3))
            except (TypeError, ValueError):
                return False
            op = str(condition.get("op", "=="))
            result = self._compare_numeric(current_gravity, target_gravity, op, tolerance)
        elif condition_type == "resource":
            identifier = (
                condition.get("item")
                or condition.get("resource")
                or condition.get("id")
                or condition.get("value")
            )
            try:
                amount = float(condition.get("amount", condition.get("count", 1)))
                tolerance = float(condition.get("tolerance", 1e-3))
            except (TypeError, ValueError):
                return False
            op = str(condition.get("op", ">="))
            if isinstance(identifier, str):
                available = float(
                    CommonHandler.count_resource_in_inventory(self.game, identifier)
                )
                result = self._compare_numeric(available, amount, op, tolerance)
        elif condition_type == "npc_state":
            npc_id = condition.get("npc")
            npc = next(
                (
                    entry
                    for entry in self.game.npcs
                    if entry.get("id") == npc_id or entry.get("name") == npc_id
                ),
                None,
            )
            result = bool(npc and npc.get("state") == condition.get("state"))
        elif condition_type == "npc_location":
            npc_id = condition.get("npc")
            npc = next(
                (
                    entry
                    for entry in self.game.npcs
                    if entry.get("id") == npc_id or entry.get("name") == npc_id
                ),
                None,
            )
            result = bool(npc and npc.get("location") == condition.get("location"))
        elif condition_type == "npc_order":
            npc_id = condition.get("npc")
            npc = next(
                (
                    entry
                    for entry in self.game.npcs
                    if entry.get("id") == npc_id or entry.get("name") == npc_id
                ),
                None,
            )
            active = npc.get("active_order") if npc else None
            active_type = active.get("type") if isinstance(active, dict) else None
            result = bool(npc and active_type == condition.get("order"))
        elif condition_type == "quest_state":
            quest_id = condition.get("quest") or condition.get("id")
            quest = self.game.quests.states.get(quest_id, {}) if isinstance(quest_id, str) else {}
            matches = True
            if "status" in condition or (
                "stage" not in condition
                and "outcome" not in condition
                and "visited_stage" not in condition
            ):
                matches = matches and quest.get("status") == condition.get("status", "active")
            if "stage" in condition:
                try:
                    matches = matches and quest.get("stage") == int(condition["stage"])
                except (TypeError, ValueError):
                    return False
            if "outcome" in condition:
                matches = matches and quest.get("outcome") == condition.get("outcome")
            if "visited_stage" in condition:
                try:
                    matches = matches and int(condition["visited_stage"]) in quest.get(
                        "history", []
                    )
                except (TypeError, ValueError):
                    return False
            result = matches
        elif condition_type in {"all", "any", "complex"}:
            sub_conditions = condition.get("conditions", [])
            if not isinstance(sub_conditions, list) or not sub_conditions:
                return False
            if condition_type == "all":
                operator = "AND"
            elif condition_type == "any":
                operator = "OR"
            else:
                raw_op = condition.get("operator", "AND")
                if not isinstance(raw_op, str) or raw_op.upper() not in {"AND", "OR"}:
                    return False
                operator = raw_op.upper()
            sub_results = [self.evaluate_condition(sub) for sub in sub_conditions]
            result = all(sub_results) if operator == "AND" else any(sub_results)
        elif condition_type == "stability":
            try:
                threshold = float(condition.get("value", 0))
            except (TypeError, ValueError):
                return False
            operator = condition.get("op", "<")
            comparisons = {
                "<": self.game.stability < threshold,
                "<=": self.game.stability <= threshold,
                ">": self.game.stability > threshold,
                ">=": self.game.stability >= threshold,
                "==": self.game.stability == threshold,
                "!=": self.game.stability != threshold,
            }
            if operator not in comparisons:
                return False
            result = comparisons[operator]
        elif condition_type == "event_triggered":
            event_ref = condition.get("id") or condition.get("event")
            target = next(
                (entry for entry in self.events if entry.get("id") == event_ref),
                None,
            )
            result = bool(target and target.get("triggered"))
        elif condition_type == "inventory":
            # Backward-compatible convenience condition.
            item_id = condition.get("item") or condition.get("value")
            item = self.game.objects.get(item_id) if isinstance(item_id, str) else None
            result = bool(item and CommonHandler.is_held_by_player(self.game, item))
        elif condition_type == "hidden":
            target_id = condition.get("value") or condition.get("item")
            if isinstance(target_id, str) and target_id:
                result = self.game.hidden_in == target_id
            else:
                result = bool(self.game.hidden_in)
        elif condition_type == "dialogue_active":
            expected = bool(condition.get("value", True))
            result = bool(self.game.dialogue_active) == expected
        elif condition_type == "tree_state":
            tree_id = condition.get("tree") or condition.get("id")
            tree_state = (
                self.game.trees.states.get(tree_id, {})
                if isinstance(tree_id, str)
                else {}
            )
            matches = bool(tree_state)
            if "status" in condition:
                matches = matches and tree_state.get("status") == condition.get("status")
            if "node" in condition:
                matches = matches and tree_state.get("active_node") == condition.get("node")
            if "visited_node" in condition:
                matches = matches and condition.get("visited_node") in tree_state.get(
                    "history", []
                )
            if "visited_branch" in condition:
                matches = matches and condition.get("visited_branch") in tree_state.get(
                    "choices", []
                )
            if "outcome" in condition:
                matches = matches and tree_state.get("outcome") == condition.get("outcome")
            result = matches
        elif condition_type == "time_of_day":
            clock_start = self.game.config.get("meta", {}).get("clock_start_minutes", 0)
            try:
                base_min = int(clock_start) if clock_start is not None else 0
            except (TypeError, ValueError):
                base_min = 0
            current_min = (base_min + int(self.game.time)) % 1440
            phase = condition.get("phase")
            if isinstance(phase, str) and phase in self.TIME_PHASES:
                start_min, end_min = self.TIME_PHASES[phase]
                result = self._minute_in_range(current_min, start_min, end_min)
            else:
                start_min = self._parse_hhmm(condition.get("from"))
                end_min = self._parse_hhmm(condition.get("to"))
                if start_min is None or end_min is None:
                    return False
                result = self._minute_in_range(current_min, start_min, end_min)
        elif condition_type == "time_in_node":
            tree_id = condition.get("tree") or condition.get("id")
            elapsed = float(
                self.game.trees.get_time_in_node(
                    tree_id if isinstance(tree_id, str) else None
                )
            )
            try:
                target_min = float(condition.get("value", 0))
            except (TypeError, ValueError):
                return False
            op = str(condition.get("op", ">="))
            result = self._compare_numeric(elapsed, target_min, op, 1e-6)
        elif condition_type == "npc_with_player":
            npc = self._find_npc(condition.get("npc"))
            result = bool(npc and npc.get("location") == self.game.location)
        elif condition_type == "npcs_together":
            npc_list = condition.get("npcs", [])
            if not isinstance(npc_list, list) or len(npc_list) < 2:
                return False
            locations: list[str] = []
            for npc_ref in npc_list:
                npc = self._find_npc(npc_ref)
                loc = npc.get("location") if npc else None
                if not isinstance(loc, str) or not loc or loc == LOC_VOID:
                    locations = []
                    break
                locations.append(loc)
            result = len(locations) == len(npc_list) and len(set(locations)) == 1
        elif condition_type == "rel_value":
            result = self.game.relationships.evaluate_condition(condition)
        elif condition_type == "clock_state":
            result = self.game.clocks.evaluate_condition(condition)
        elif condition_type == "has_trait":
            trait_val = condition.get("trait") or condition.get("value")
            result = isinstance(trait_val, str) and self.game.passive_effects.has_trait(trait_val)
        else:
            return False

        return not result if negate else result

    def emit_narrative_payload(self, payload: dict[str, Any]) -> None:
        origin = payload.get("origin_id")
        if "description" in payload and (not origin or origin == self.game.location):
            if payload.get("title"):
                self.game.log("event", payload["title"])
            self.game.log("story", self.game.render_text(str(payload["description"])))

        if "sound_msg" in payload:
            try:
                source_volume = max(0.0, float(payload.get("volume", 1.0)))
            except (TypeError, ValueError):
                source_volume = 1.0
            if origin:
                self.game.ai.notify_noise(origin, source_volume)

            sound_key = (payload.get("id"), origin, payload.get("sound_msg"))
            if sound_key in self._suppressed_sound_keys:
                pass
            elif origin and origin != self.game.location:
                propagated, direction = self.game.acoustics.get_audibility_info(
                    origin, self.game.location, use_player_tools=False
                )
                heard_volume = min(1.0, propagated * source_volume)
                if heard_volume > 0.05:
                    prefix = Texts.LISTEN_PREFIX_QUIET if heard_volume < 0.3 else ""
                    if heard_volume > 0.8:
                        prefix = Texts.LISTEN_PREFIX_LOUD
                    formatted_direction = (
                        direction[0].upper() + direction[1:]
                        if direction
                        else Texts.LISTEN_SOMEWHERE
                    )
                    use_muffled = "muffled_msg" in payload and (
                        heard_volume < 0.3
                        or (bool(payload.get("listen_effects")) and origin != self.game.location)
                    )
                    msg = self.game.render_text(
                        str(
                            payload["muffled_msg"]
                            if use_muffled
                            else payload["sound_msg"]
                        )
                    )
                    self.game.log(
                        "event",
                        Texts.LISTEN_HEAR_SOUND.format(
                            direction=formatted_direction, prefix=prefix, sound=msg
                        ),
                    )
            elif origin == self.game.location and "description" not in payload:
                self.game.log("event", self.game.render_text(str(payload["sound_msg"])))

        if "message" in payload:
            self.game.log("info", self.game.render_text(str(payload["message"])))
        if "quest" in payload:
            q_val = payload["quest"]
            if isinstance(q_val, str) and q_val:
                self.game.quests.start_quest(q_val)
            elif isinstance(q_val, dict):
                qid = q_val.get("id")
                stage = q_val.get("stage")
                if isinstance(qid, str) and qid:
                    if stage is not None:
                        self.game.quests.update_quest(qid, int(stage))
                    else:
                        self.game.quests.start_quest(qid)
        if "quest_start" in payload:
            self.game.quests.start_quest(payload["quest_start"])
        if "quest_update" in payload:
            q_payload = payload["quest_update"]
            self.game.quests.update_quest(q_payload["id"], q_payload["stage"])
        if "quest_complete" in payload:
            self.game.quests.complete_quest(payload["quest_complete"])
        effects_payload = payload.get("effects", payload.get("effect"))
        if effects_payload:
            self.game.effects.process(effects_payload)

    def _execute_event(self, event: EventData) -> None:
        if self._trigger_depth >= self.MAX_TRIGGER_DEPTH:
            return
        event_id = event.get("id")
        if isinstance(event_id, str) and event_id:
            if event_id in self._active_events:
                return
            self._active_events.add(event_id)
        else:
            event_id = None

        self._trigger_depth += 1
        try:
            event["triggered"] = True
            event["last_triggered_at"] = self.game.time
            self.emit_narrative_payload(dict(event))
        finally:
            self._trigger_depth -= 1
            if event_id is not None:
                self._active_events.discard(event_id)

    def get_active_sound_sources(self) -> list[dict[str, Any]]:
        """Return currently active sound-emitting events and narrative-tree branches."""
        sources: list[dict[str, Any]] = []
        for ev in self.events:
            if not ev.get("sound_msg") or not ev.get("origin_id"):
                continue
            trigger_type = ev.get("trigger", "manual")
            if (
                "trigger" in ev
                and trigger_type == "manual"
                and not ev.get("triggered", False)
                and "condition" not in ev
                and "conditions" not in ev
            ):
                continue
            if trigger_type == "location" and not ev.get("triggered", False):
                if ev.get("location", ev.get("value")) != self.game.location:
                    continue
            if trigger_type == "time" and self.game.time < ev.get("trigger_time", 0):
                continue
            if trigger_type == "complex":
                conditions = ev.get("conditions", [])
                operator = str(ev.get("operator", "AND")).upper()
                results = [self.evaluate_condition(c) for c in conditions]
                complex_ok = bool(results) and (
                    all(results) if operator == "AND" else any(results)
                )
                if not complex_ok:
                    continue
            cond = ev.get("condition")
            if cond and not self.evaluate_condition(cond):
                continue
            sources.append(dict(ev))

        trees = getattr(self.game, "trees", None)
        if trees is not None:
            for tree_id, state in trees.states.items():
                if state.get("status") != "active":
                    continue
                active_node = state.get("active_node")
                tree_def = trees.definitions.get(tree_id, {})
                node_def = tree_def.get("nodes", {}).get(active_node, {}) if active_node else {}
                prev_tree_id = trees.current_tree_id
                trees.current_tree_id = tree_id
                try:
                    for branch in node_def.get("branches", []):
                        if not branch.get("sound_msg") or not branch.get("origin_id"):
                            continue
                        cond = branch.get("condition")
                        if cond and not self.evaluate_condition(cond):
                            continue
                        sources.append(dict(branch))
                finally:
                    trees.current_tree_id = prev_tree_id
        return sources
