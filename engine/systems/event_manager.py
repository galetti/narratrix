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
            elapsed = self.game.time - self.game.chapter_started_at
            base_result = elapsed >= event.get("trigger_time", 0)
        elif trigger_type == "clock":
            at_spec = event.get("at")
            base_result = isinstance(at_spec, str) and self.game.clock.matches_clock_trigger(
                at_spec, repeat=event.get("repeat", False)
            )
        elif trigger_type == "shift_change":
            changed_now = self.game._last_shift_change_time == self.game.time
            target_shift = event.get("shift")
            if target_shift is not None:
                base_result = changed_now and self.game.clock.shift == target_shift
            else:
                base_result = changed_now
        elif trigger_type == "encounter":
            target_npc = event.get("npc")
            target_kind = str(event.get("kind", "any"))
            base_result = any(
                (target_npc is None or enc.get("npc") == target_npc)
                and (target_kind == "any" or enc.get("kind") == target_kind)
                for enc in self.game._recent_encounters
            )
        elif trigger_type == "appointment":
            target_appt = event.get("appointment_id") or event.get("appointment")
            target_phase = event.get("phase")
            base_result = any(
                (target_appt is None or ev.get("id") == target_appt)
                and (target_phase is None or ev.get("phase") == target_phase)
                for ev in self.game._recent_appointment_events
            )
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
        elif condition_type == "time_between":
            start_spec = condition.get("from", condition.get("start"))
            end_spec = condition.get("to", condition.get("end"))
            if start_spec is None or end_spec is None:
                return False
            try:
                result = self.game.clock.is_between(start_spec, end_spec)
            except ValueError:
                return False
        elif condition_type == "day":
            try:
                target_day = int(condition.get("value", 1))
            except (TypeError, ValueError):
                return False
            operator = str(condition.get("op", "=="))
            current_day = self.game.clock.day
            comparisons = {
                "<": current_day < target_day,
                "<=": current_day <= target_day,
                ">": current_day > target_day,
                ">=": current_day >= target_day,
                "==": current_day == target_day,
                "!=": current_day != target_day,
            }
            if operator not in comparisons:
                return False
            result = comparisons[operator]
        elif condition_type == "shift":
            expected = condition.get("value")
            current_shift = self.game.clock.shift
            if isinstance(expected, list):
                result = current_shift in expected
            else:
                result = current_shift == expected
        elif condition_type == "player_on_shift":
            result = bool(
                self.game.player_shift is not None
                and self.game.clock.shift == self.game.player_shift
            )
        elif condition_type == "npc_saw_player":
            npc_id = condition.get("npc")
            npc = next(
                (
                    entry
                    for entry in self.game.npcs
                    if entry.get("id") == npc_id or entry.get("name") == npc_id
                ),
                None,
            )
            seen = npc.get("memory", {}).get("last_seen_player") if npc else None
            if isinstance(seen, dict) and "time" in seen:
                within = condition.get("within_minutes")
                if within is not None:
                    result = (self.game.time - int(seen["time"])) <= int(within)
                else:
                    result = True
        elif condition_type == "player_saw_npc":
            npc_id = condition.get("npc")
            seen = self.game.sightings.get(str(npc_id)) if npc_id is not None else None
            if isinstance(seen, dict) and "time" in seen:
                within = condition.get("within_minutes")
                if within is not None:
                    result = (self.game.time - int(seen["time"])) <= int(within)
                else:
                    result = True
        elif condition_type == "npc_activity":
            npc_id = condition.get("npc")
            npc = next(
                (
                    entry
                    for entry in self.game.npcs
                    if entry.get("id") == npc_id or entry.get("name") == npc_id
                ),
                None,
            )
            if npc is not None:
                result = npc.get("current_activity") == condition.get("value")
        elif condition_type == "player_rank":
            val = condition.get("value")
            op = condition.get("op")
            if op is None:
                result = self.game.player_rank == val
            else:
                p_lvl = self.game.get_rank_level(self.game.player_rank)
                target_lvl = (
                    val
                    if isinstance(val, int) and not isinstance(val, bool)
                    else self.game.get_rank_level(str(val) if val is not None else None)
                )
                if p_lvl is not None and target_lvl is not None:
                    comparisons = {
                        "<": p_lvl < target_lvl,
                        "<=": p_lvl <= target_lvl,
                        ">": p_lvl > target_lvl,
                        ">=": p_lvl >= target_lvl,
                        "==": p_lvl == target_lvl,
                        "!=": p_lvl != target_lvl,
                    }
                    result = comparisons.get(str(op), False)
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
            in_room = (not origin) or (origin == self.game.location)
            heard_volume = 0.0
            if "description" in event and in_room:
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
                    heard_volume = source_volume
                    self.game.log("event", event["sound_msg"])

            if self.game.is_resting and self.game._rest_interrupt_reason is None:
                default_int = (
                    "if_perceived"
                    if ("description" in event or "sound_msg" in event or "message" in event)
                    else "never"
                )
                interrupt_mode = str(event.get("interrupt", default_int))
                ev_label = str(event.get("title") or event_id or "")
                if interrupt_mode == "always":
                    self.game._rest_interrupt_reason = ("event", ev_label)
                elif interrupt_mode == "if_perceived":
                    if self.game.rest_mode in {"wait", "rest"} and (
                        in_room or heard_volume > 0.05
                    ):
                        self.game._rest_interrupt_reason = ("event", ev_label)
                    elif self.game.rest_mode == "sleep" and heard_volume > 0.5:
                        self.game._rest_interrupt_reason = ("event", ev_label)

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
