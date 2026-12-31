from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

from engine.schema import ClockDefinitionData, ClockStateData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class ClockManager:
    """Manages named progression and escalation clocks."""

    MAX_RECURSION_DEPTH: int = 8

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.definitions: dict[str, ClockDefinitionData] = {}
        self.states: dict[str, ClockStateData] = {}
        self._depth: int = 0
        self._reset_gen: dict[str, int] = {}

    def load_definitions(
        self,
        definitions: dict[str, ClockDefinitionData],
        transfer_clocks: dict[str, ClockStateData] | None = None,
    ) -> None:
        self.definitions = copy.deepcopy(definitions or {})
        self.states = {}
        self._reset_gen = {}
        for clock_id, clock_def in self.definitions.items():
            max_val = max(1, int(clock_def.get("max", 4)))
            init_val = max(0, min(max_val, int(clock_def.get("initial", 0))))
            self.states[clock_id] = {
                "current": init_val,
                "active": bool(clock_def.get("active", True)),
                "completed": init_val >= max_val,
                "fired_thresholds": [],
                "time_acc": 0,
            }

        if isinstance(transfer_clocks, dict):
            for clock_id, saved_state in transfer_clocks.items():
                if clock_id not in self.definitions or not isinstance(saved_state, dict):
                    continue
                clock_def = self.definitions[clock_id]
                if not clock_def.get("carry_over", False):
                    continue
                max_val = max(1, int(clock_def.get("max", 4)))
                cur_val = max(0, min(max_val, int(saved_state.get("current", 0))))
                fired_raw = saved_state.get("fired_thresholds", [])
                fired = (
                    [int(t) for t in fired_raw if isinstance(t, int) and not isinstance(t, bool)]
                    if isinstance(fired_raw, list)
                    else []
                )
                self.states[clock_id] = {
                    "current": cur_val,
                    "active": bool(saved_state.get("active", clock_def.get("active", True))),
                    "completed": bool(saved_state.get("completed", cur_val >= max_val)),
                    "fired_thresholds": fired,
                    "time_acc": max(0, int(saved_state.get("time_acc", 0))),
                }

    def get_state(self, clock_id: str) -> ClockStateData | None:
        state = self.states.get(clock_id)
        return copy.deepcopy(state) if state is not None else None

    def _complete_clock(
        self, clock_id: str, clock_def: ClockDefinitionData, state: ClockStateData
    ) -> None:
        max_val = max(1, int(clock_def.get("max", 4)))
        if int(state.get("current", 0)) < max_val or state.get("completed", False):
            return
        state["completed"] = True
        comp_msg = clock_def.get("complete_message")
        if isinstance(comp_msg, str) and comp_msg:
            self.game.log("alarm", self.game.render_text(comp_msg))
        on_complete = clock_def.get("on_complete")
        if on_complete:
            self.game.effects.process(on_complete)

    def _run_thresholds_and_completion(
        self, clock_id: str, old_val: int, new_val: int
    ) -> None:
        clock_def = self.definitions.get(clock_id)
        state = self.states.get(clock_id)
        if clock_def is None or state is None or new_val <= old_val:
            return

        if self._depth >= self.MAX_RECURSION_DEPTH:
            return
        self._depth += 1
        start_gen = self._reset_gen.get(clock_id, 0)
        try:
            grouped: dict[int, list[dict[str, Any]]] = {}
            for entry in clock_def.get("on_threshold", []):
                at_val = int(entry.get("at", 0))
                grouped.setdefault(at_val, []).append(entry)

            for at_val in sorted(grouped):
                if (
                    self.game.game_over
                    or self.game.pending_chapter_load
                    or self._reset_gen.get(clock_id, 0) != start_gen
                ):
                    break
                if not (old_val < at_val <= new_val):
                    continue
                fired_list = state.setdefault("fired_thresholds", [])
                already_fired = at_val in fired_list
                to_run = [
                    entry
                    for entry in grouped[at_val]
                    if (not already_fired) or (not bool(entry.get("once", True)))
                ]
                if not to_run:
                    continue
                if at_val not in fired_list:
                    fired_list.append(at_val)

                for entry in to_run:
                    if (
                        self.game.game_over
                        or self.game.pending_chapter_load
                        or self._reset_gen.get(clock_id, 0) != start_gen
                    ):
                        break
                    msg = entry.get("message")
                    if isinstance(msg, str) and msg:
                        log_type = str(entry.get("log_type", "event"))
                        self.game.log(log_type, self.game.render_text(msg))
                    effects = entry.get("effects", entry.get("effect"))
                    if effects:
                        self.game.effects.process(effects)

            if (
                not self.game.game_over
                and not self.game.pending_chapter_load
                and self._reset_gen.get(clock_id, 0) == start_gen
            ):
                self._complete_clock(clock_id, clock_def, state)
        finally:
            self._depth -= 1

    def tick(self, clock_id: str, delta: int = 1, *, activate: bool = False) -> bool:
        """Advance (or rewind) a clock by delta ticks and trigger crossed thresholds."""
        if clock_id not in self.definitions or clock_id not in self.states:
            return False
        clock_def = self.definitions[clock_id]
        state = self.states[clock_id]
        if activate:
            state["active"] = True
        max_val = max(1, int(clock_def.get("max", 4)))
        old_val = int(state.get("current", 0))
        new_val = max(0, min(max_val, old_val + int(delta)))
        if new_val == old_val:
            return False
        state["current"] = new_val
        if new_val < max_val:
            state["completed"] = False
        self._run_thresholds_and_completion(clock_id, old_val, new_val)
        return True

    def set_value(
        self,
        clock_id: str,
        value: int,
        *,
        active: bool | None = None,
        reset_thresholds: bool = False,
    ) -> bool:
        """Set a clock directly to an absolute value (clamped to [0, max])."""
        if clock_id not in self.definitions or clock_id not in self.states:
            return False
        clock_def = self.definitions[clock_id]
        state = self.states[clock_id]
        if active is not None:
            state["active"] = bool(active)
        max_val = max(1, int(clock_def.get("max", 4)))
        old_val = int(state.get("current", 0))
        new_val = max(0, min(max_val, int(value)))
        state["current"] = new_val
        if new_val < max_val:
            state["completed"] = False
        if reset_thresholds:
            self._reset_gen[clock_id] = self._reset_gen.get(clock_id, 0) + 1
            state["fired_thresholds"] = [
                t for t in state.get("fired_thresholds", []) if t <= new_val and new_val > 0
            ]
        if new_val > old_val:
            self._run_thresholds_and_completion(clock_id, old_val, new_val)
        elif new_val >= max_val and not state.get("completed", False):
            self._complete_clock(clock_id, clock_def, state)
        return True

    def set_active(self, clock_id: str, active: bool) -> bool:
        """Start or stop a clock's automatic progression."""
        if clock_id not in self.states:
            return False
        self.states[clock_id]["active"] = bool(active)
        return True

    def _passes_clock_condition(self, clock_id: str) -> bool:
        cond = self.definitions.get(clock_id, {}).get("condition")
        if cond is None:
            return True
        return self.game.events.evaluate_condition(cond)

    def on_time_elapsed(self, minutes: int) -> None:
        if minutes <= 0:
            return
        for clock_id, clock_def in self.definitions.items():
            if self.game.game_over or self.game.pending_chapter_load:
                break
            interval = clock_def.get("tick_on_time")
            if not interval or int(interval) < 1:
                continue
            state = self.states.get(clock_id)
            if state is None or not state.get("active", True) or state.get("completed", False):
                continue
            if not self._passes_clock_condition(clock_id):
                continue
            acc = int(state.get("time_acc", 0)) + int(minutes)
            steps = acc // int(interval)
            state["time_acc"] = acc % int(interval)
            if steps > 0:
                self.tick(clock_id, delta=steps)

    def on_noise(self, origin_id: str, volume: float) -> None:
        vol = max(0.0, float(volume))
        for clock_id, clock_def in self.definitions.items():
            if self.game.game_over or self.game.pending_chapter_load:
                break
            step = clock_def.get("tick_on_noise")
            if not step or int(step) < 1:
                continue
            state = self.states.get(clock_id)
            if state is None or not state.get("active", True) or state.get("completed", False):
                continue
            min_vol = float(clock_def.get("noise_min_volume", 0.5))
            if vol < min_vol:
                continue
            rooms_filter = clock_def.get("noise_rooms")
            if isinstance(rooms_filter, list) and origin_id not in rooms_filter:
                continue
            if not self._passes_clock_condition(clock_id):
                continue
            self.tick(clock_id, delta=int(step))

    def on_witness(self, npc_id: str, action: str, *, is_owner: bool) -> None:
        for clock_id, clock_def in self.definitions.items():
            if self.game.game_over or self.game.pending_chapter_load:
                break
            step = clock_def.get("tick_on_witness")
            if not step or int(step) < 1:
                continue
            state = self.states.get(clock_id)
            if state is None or not state.get("active", True) or state.get("completed", False):
                continue
            if not self._passes_clock_condition(clock_id):
                continue
            self.tick(clock_id, delta=int(step))

    @staticmethod
    def _compare_numeric(actual: float, target: float, op: str) -> bool:
        if op == "==":
            return abs(actual - target) <= 1e-6
        if op == ">=":
            return actual >= target
        if op == "<=":
            return actual <= target
        if op == ">":
            return actual > target
        if op == "<":
            return actual < target
        return False

    def evaluate_condition(self, condition: dict[str, Any]) -> bool:
        clock_id = condition.get("clock") or condition.get("id")
        if not isinstance(clock_id, str) or clock_id not in self.states or clock_id not in self.definitions:
            return False
        state = self.states[clock_id]
        clock_def = self.definitions[clock_id]
        max_val = max(1, int(clock_def.get("max", 4)))
        op = str(condition.get("op", ">="))

        if "value" in condition and condition.get("value") is not None:
            if not self._compare_numeric(float(state.get("current", 0)), float(condition["value"]), op):
                return False
        if "ratio" in condition and condition.get("ratio") is not None:
            actual_ratio = float(state.get("current", 0)) / float(max_val)
            if not self._compare_numeric(actual_ratio, float(condition["ratio"]), op):
                return False
        if "completed" in condition and condition.get("completed") is not None:
            if bool(state.get("completed", False)) != bool(condition["completed"]):
                return False
        if "active" in condition and condition.get("active") is not None:
            if bool(state.get("active", True)) != bool(condition["active"]):
                return False
        return True

    def serialize(self) -> dict[str, ClockStateData]:
        return copy.deepcopy(self.states)

    def validate_serialized(self, raw: Any) -> dict[str, ClockStateData]:
        if not isinstance(raw, dict):
            raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="clocks"))
        validated: dict[str, ClockStateData] = {}
        for clock_id, clock_def in self.definitions.items():
            max_val = max(1, int(clock_def.get("max", 4)))
            init_val = max(0, min(max_val, int(clock_def.get("initial", 0))))
            entry = raw.get(clock_id)
            if entry is None:
                validated[clock_id] = {
                    "current": init_val,
                    "active": bool(clock_def.get("active", True)),
                    "completed": init_val >= max_val,
                    "fired_thresholds": [],
                    "time_acc": 0,
                }
                continue
            if not isinstance(entry, dict):
                raise ValueError(
                    Texts.ERR_CLOCK_SAVE_ENTRY_INVALID.format(clock_id=clock_id)
                )
            cur_val = int(entry.get("current", init_val))
            if cur_val < 0 or cur_val > max_val:
                raise ValueError(
                    Texts.ERR_CLOCK_SAVE_VALUE_RANGE.format(
                        clock_id=clock_id, value=cur_val, max_value=max_val
                    )
                )
            fired_raw = entry.get("fired_thresholds", [])
            if not isinstance(fired_raw, list):
                raise ValueError(
                    Texts.ERR_CLOCK_SAVE_THRESHOLDS_INVALID.format(clock_id=clock_id)
                )
            validated[clock_id] = {
                "current": cur_val,
                "active": bool(entry.get("active", clock_def.get("active", True))),
                "completed": bool(entry.get("completed", cur_val >= max_val)),
                "fired_thresholds": [int(t) for t in fired_raw],
                "time_acc": max(0, int(entry.get("time_acc", 0))),
            }
        return validated

    def load_save_data(self, states: dict[str, ClockStateData]) -> None:
        self.states = copy.deepcopy(states)
        self._reset_gen = {}

    def export_transfer_clocks(self) -> dict[str, ClockStateData]:
        exported: dict[str, ClockStateData] = {}
        for clock_id, clock_def in self.definitions.items():
            if clock_def.get("carry_over", False) and clock_id in self.states:
                exported[clock_id] = copy.deepcopy(self.states[clock_id])
        return exported
