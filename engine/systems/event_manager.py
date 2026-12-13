from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.constants import LOC_INVENTORY, STATE_BROKEN, STATE_SABOTAGED
from engine.handlers.common import CommonHandler
from engine.schema import ConditionSpec, EventData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class EventManager:
    MAX_TRIGGER_DEPTH: int = 16

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.events: list[EventData] = []
        self._active_events: set[str] = set()
        self._trigger_depth: int = 0

    @staticmethod
    def _compare_numeric(actual: float, target: float, op: str, tolerance: float) -> bool:
        if op == "==":
            return abs(actual - target) < tolerance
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
        elif condition_type == "item_location":
            item_id = condition.get("item")
            item = self.game.objects.get(item_id) if isinstance(item_id, str) else None
            result = bool(item and item.get("location") == condition.get("location"))
        elif condition_type == "object_state":
            item_id = condition.get("item") or condition.get("id")
            item = self.game.objects.get(item_id) if isinstance(item_id, str) else None
            if item is not None:
                matches = True
                if "state" in condition:
                    matches = matches and item.get("state") == condition.get("state")
                if "is_open" in condition:
                    matches = matches and bool(item.get("is_open")) == bool(
                        condition.get("is_open")
                    )
                if "is_locked" in condition:
                    matches = matches and bool(item.get("is_locked")) == bool(
                        condition.get("is_locked")
                    )
                result = matches
        elif condition_type == "scale_weight":
            scale_id = (
                condition.get("item")
                or condition.get("id")
                or condition.get("target")
                or condition.get("container")
            )
            target_weight = float(condition.get("value", 0.0))
            op = str(condition.get("op", "=="))
            tolerance = float(condition.get("tolerance", 1e-3))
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
            target_gravity = float(condition.get("value", 1.0))
            op = str(condition.get("op", "=="))
            tolerance = float(condition.get("tolerance", 1e-3))
            result = self._compare_numeric(current_gravity, target_gravity, op, tolerance)
        elif condition_type == "resource":
            identifier = (
                condition.get("item")
                or condition.get("resource")
                or condition.get("id")
                or condition.get("value")
            )
            amount = float(condition.get("amount", condition.get("count", 1)))
            op = str(condition.get("op", ">="))
            tolerance = float(condition.get("tolerance", 1e-3))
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
            quest_id = condition.get("quest")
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
            target = next(
                (entry for entry in self.events if entry.get("id") == condition.get("id")),
                None,
            )
            result = bool(target and target.get("triggered"))
        elif condition_type == "inventory":
            # Backward-compatible convenience condition.
            item_id = condition.get("item")
            item = self.game.objects.get(item_id) if isinstance(item_id, str) else None
            result = bool(item and CommonHandler.is_held_by_player(self.game, item))
        elif condition_type == "hidden":
            target_id = condition.get("value") or condition.get("item")
            if isinstance(target_id, str) and target_id:
                result = self.game.hidden_in == target_id
            else:
                result = bool(self.game.hidden_in)
        else:
            return False

        return not result if negate else result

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

            origin = event.get("origin_id")
            if "description" in event and (not origin or origin == self.game.location):
                if event.get("title"):
                    self.game.log("event", event["title"])
                self.game.log("story", event["description"])

            if "sound_msg" in event:
                source_volume = max(0.0, float(event.get("volume", 1.0)))
                if origin:
                    self.game.ai.notify_noise(origin, source_volume)

                if origin and origin != self.game.location:
                    propagated, direction = self.game.acoustics.get_audibility_info(
                        origin, self.game.location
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
                        msg = (
                            event["muffled_msg"]
                            if heard_volume < 0.3 and "muffled_msg" in event
                            else event["sound_msg"]
                        )
                        self.game.log(
                            "event",
                            Texts.LISTEN_HEAR_SOUND.format(
                                direction=formatted_direction, prefix=prefix, sound=msg
                            ),
                        )
                elif origin == self.game.location and "description" not in event:
                    self.game.log("event", event["sound_msg"])

            if "message" in event:
                self.game.log("info", event["message"])
            if "quest_start" in event:
                self.game.quests.start_quest(event["quest_start"])
            if "quest_update" in event:
                payload = event["quest_update"]
                self.game.quests.update_quest(payload["id"], payload["stage"])
            if "quest_complete" in event:
                self.game.quests.complete_quest(event["quest_complete"])
            if "effects" in event:
                self.game.effects.process(event["effects"])
        finally:
            self._trigger_depth -= 1
            if event_id is not None:
                self._active_events.discard(event_id)
