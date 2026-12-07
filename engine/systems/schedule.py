from __future__ import annotations

import copy
import math
from typing import TYPE_CHECKING, Any

from engine.constants import ATTR_NAME, MINUTES_PER_DAY
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState
    from engine.schema import NPCData


DEFAULT_ACTIVITIES: dict[str, dict[str, Any]] = {
    "sleep": {"awareness": 0.1, "orders": False, "wake_threshold": 0.35, "sleeping": True},
    "wake_up": {"awareness": 0.5, "orders": True},
    "eat": {"awareness": 0.8, "orders": True},
    "work": {"awareness": 0.8, "orders": True},
    "sport": {"awareness": 0.7, "orders": True},
    "drink": {"awareness": 0.7, "orders": True},
    "meeting": {"awareness": 0.9, "orders": True},
    "search": {"awareness": 1.0, "orders": True},
}


class ScheduleSystem:
    """Resolve reusable routines, 24h/shift slots, rest spots, sleep state, and search."""

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        raw_routines = game.config.get("routines")
        self.routines: dict[str, list[dict[str, Any]]] = (
            copy.deepcopy(raw_routines) if isinstance(raw_routines, dict) else {}
        )
        self.activities: dict[str, dict[str, Any]] = copy.deepcopy(DEFAULT_ACTIVITIES)
        raw_activities = game.config.get("activities")
        if isinstance(raw_activities, dict):
            for key, spec in raw_activities.items():
                if isinstance(spec, dict):
                    merged = dict(self.activities.get(str(key), {}))
                    merged.update(copy.deepcopy(spec))
                    self.activities[str(key)] = merged
        raw_appts = game.config.get("appointments")
        self.appointments: list[dict[str, Any]] = (
            copy.deepcopy(raw_appts) if isinstance(raw_appts, list) else []
        )

    def get_activity_def(self, activity_id: str | None) -> dict[str, Any]:
        if not activity_id:
            return {}
        return self.activities.get(str(activity_id), {})

    def is_npc_sleeping(self, npc: NPCData) -> bool:
        activity = npc.get("current_activity")
        if not activity:
            return False
        act_def = self.get_activity_def(activity)
        if not (act_def.get("sleeping", False) or activity == "sleep"):
            return False
        woken_until = int(npc.get("_woken_until", 0) or 0)
        return self.game.time >= woken_until

    def wake_npc(
        self,
        npc: NPCData,
        *,
        by_player: bool = False,
        reason: str = "talk",
        duration: int = 15,
    ) -> bool:
        if not self.is_npc_sleeping(npc):
            return False
        npc["_woken_until"] = self.game.time + max(1, int(duration))  # type: ignore[typeddict-unknown-key]
        npc["current_activity"] = None
        npc["resting_in"] = None
        npc["level"] = 0
        if by_player:
            memory = npc.setdefault("memory", {})
            if isinstance(memory, dict):
                memory["woken_by_player"] = True  # type: ignore[typeddict-unknown-key]
        if npc.get("location") == self.game.location:
            npc_name = str(npc.get(ATTR_NAME, npc.get("id", "NPC")))
            template = Texts.NPC_WAKES_UP if reason == "talk" else Texts.NPC_WOKEN_BY_NOISE
            self.game.log("character", template.format(npc=npc_name))
        return True

    def resolve_home_ref(self, npc: NPCData, ref: str) -> str:
        if not isinstance(ref, str) or not ref.startswith("@"):
            return str(ref)
        home = npc.get("home")
        if isinstance(home, dict):
            resolved = home.get(ref[1:])
            if isinstance(resolved, str) and resolved:
                return resolved
        return ref

    def resolve_spot_room(self, spot_id: str) -> str | None:
        obj = self.game.objects.get(spot_id)
        if not obj:
            return None
        loc = obj.get("location")
        return str(loc) if isinstance(loc, str) and loc in self.game.rooms else None

    def get_spot_occupants(self, spot_id: str) -> list[str]:
        return [
            str(n.get("id"))
            for n in self.game.npcs
            if n.get("resting_in") == spot_id and n.get("id")
        ]

    def can_occupy_spot(self, npc: NPCData, spot_id: str) -> bool:
        obj = self.game.objects.get(spot_id)
        if not obj:
            return False
        rest_cfg = obj.get("rest_spot")
        if not isinstance(rest_cfg, dict):
            return False
        owner = rest_cfg.get("owner")
        npc_id = str(npc.get("id", ""))
        if isinstance(owner, str) and owner and owner != npc_id:
            return False
        capacity = max(1, int(rest_cfg.get("capacity", 1)))
        occupants = self.get_spot_occupants(spot_id)
        return npc_id in occupants or len(occupants) < capacity

    def occupy_spot(self, npc: NPCData, spot_id: str) -> bool:
        obj = self.game.objects.get(spot_id)
        if not obj or obj.get("location") != npc.get("location"):
            return False
        if not self.can_occupy_spot(npc, spot_id):
            return False
        npc["resting_in"] = spot_id
        npc["level"] = int(obj.get("level", 0))
        return True

    def leave_spot(self, npc: NPCData) -> None:
        if npc.get("resting_in") is not None:
            npc["resting_in"] = None
            npc["level"] = 0

    def get_effective_schedule(self, npc: NPCData) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        routine_name = npc.get("routine")
        if isinstance(routine_name, str) and routine_name in self.routines:
            entries.extend(self.routines[routine_name])
        own_schedule = npc.get("schedule")
        if isinstance(own_schedule, list):
            entries.extend(own_schedule)
        return entries

    def is_entry_active(self, npc: NPCData, entry: dict[str, Any]) -> bool:
        days = entry.get("days")
        if isinstance(days, list) and days and self.game.clock.day not in days:
            return False

        start_t = entry.get("start_time")
        end_t = entry.get("end_time")
        if isinstance(start_t, str) and isinstance(end_t, str):
            try:
                if not self.game.clock.is_between(start_t, end_t, shift_id=npc.get("shift")):
                    return False
            except ValueError:
                return False
        else:
            elapsed = self.game.time - self.game.chapter_started_at
            if isinstance(start_t, int) and not isinstance(start_t, bool) and elapsed < start_t:
                return False
            if isinstance(end_t, int) and not isinstance(end_t, bool) and elapsed >= end_t:
                return False

        if "condition" in entry:
            return self.game.events.evaluate_condition(entry["condition"])
        return True

    def resolve_entry_targets(
        self, npc: NPCData, entry: dict[str, Any]
    ) -> tuple[dict[str, float], str | None]:
        spot_ref = entry.get("spot")
        if isinstance(spot_ref, str) and spot_ref:
            spot_id = self.resolve_home_ref(npc, spot_ref)
            room_id = self.resolve_spot_room(spot_id)
            if room_id:
                return {room_id: 1.0}, spot_id
            return {}, None

        resolved: dict[str, float] = {}
        rooms = entry.get("rooms")
        if isinstance(rooms, dict) and rooms:
            for raw_room, weight in rooms.items():
                w = float(weight)
                if w <= 0.0:
                    continue
                room_id = self.resolve_home_ref(npc, str(raw_room))
                if room_id in self.game.rooms:
                    resolved[room_id] = resolved.get(room_id, 0.0) + w
            return resolved, None

        target = entry.get("target")
        if isinstance(target, str) and target:
            room_id = self.resolve_home_ref(npc, target)
            if room_id in self.game.rooms:
                return {room_id: 1.0}, None
        return {}, None

    def pick_slot_target(
        self,
        npc: NPCData,
        entry: dict[str, Any],
        valid_rooms: dict[str, float],
        slot_key: str,
    ) -> str:
        is_clock_slot = isinstance(entry.get("start_time"), str)
        roll_once = bool(entry.get("roll_once", is_clock_slot))
        if is_clock_slot and roll_once:
            state = npc.setdefault("schedule_state", {})
            day = self.game.clock.day
            if (
                isinstance(state, dict)
                and state.get("day") == day
                and state.get("slot_key") == slot_key
                and state.get("chosen_room") in valid_rooms
            ):
                return str(state["chosen_room"])
            room_ids = list(valid_rooms.keys())
            weights = [valid_rooms[rid] for rid in room_ids]
            chosen = self.game.rng.choices(room_ids, weights=weights, k=1)[0]
            if isinstance(state, dict):
                state["day"] = day
                state["slot_key"] = slot_key
                state["chosen_room"] = chosen
            return chosen

        room_ids = list(valid_rooms.keys())
        weights = [valid_rooms[rid] for rid in room_ids]
        return self.game.rng.choices(room_ids, weights=weights, k=1)[0]

    def apply_activity(
        self, npc: NPCData, entry: dict[str, Any] | None, spot_id: str | None = None
    ) -> None:
        if entry is None:
            self.leave_spot(npc)
            npc["current_activity"] = None
            return
        activity = entry.get("activity")
        if not isinstance(activity, str) or not activity:
            self.leave_spot(npc)
            npc["current_activity"] = None
            return
        act_def = self.get_activity_def(activity)
        is_sleep = bool(act_def.get("sleeping", False) or activity == "sleep")
        woken_until = int(npc.get("_woken_until", 0) or 0)
        if is_sleep and self.game.time < woken_until:
            self.leave_spot(npc)
            npc["current_activity"] = None
            return
        npc["current_activity"] = activity
        if spot_id:
            self.occupy_spot(npc, spot_id)
        else:
            self.leave_spot(npc)

    def execute_search(self, npc: NPCData, entry: dict[str, Any]) -> bool:
        """Generic search activity starting from last_seen_player and expanding over rooms."""
        npc["current_activity"] = "search"
        self.leave_spot(npc)
        if npc.get("location") == self.game.location and not self.game.hidden_in:
            return True
        if npc.get("path") and npc.get("target_location"):
            return True

        state = npc.setdefault("schedule_state", {})
        visited = state.setdefault("search_visited", [])
        if not isinstance(visited, list):
            visited = []
            state["search_visited"] = visited

        current_loc = str(npc.get("location", ""))
        if current_loc and current_loc not in visited:
            visited.append(current_loc)

        candidates: list[str] = []
        last_seen = npc.get("memory", {}).get("last_seen_player")
        if isinstance(last_seen, dict):
            seen_room = last_seen.get("room")
            if isinstance(seen_room, str) and seen_room in self.game.rooms and seen_room not in visited:
                candidates.append(seen_room)

        explicit_rooms, _ = self.resolve_entry_targets(npc, entry)
        for rid in explicit_rooms:
            if rid not in visited and rid not in candidates:
                candidates.append(rid)

        if current_loc in self.game.rooms:
            for neighbor in self.game.rooms[current_loc].get("exits", {}).values():
                if neighbor in self.game.rooms and neighbor not in visited and neighbor not in candidates:
                    candidates.append(neighbor)

        for target in candidates:
            if self.game.ai.move_npc(str(npc.get("id", "")), target):
                return True

        visited.clear()
        return True

    # --- APPOINTMENTS & AUTHORITY ---

    def get_appointment_window(self, appt: dict[str, Any]) -> tuple[int, int]:
        start_abs = self.game.clock.parse(appt["at"], default_day=1)
        if "until" in appt and appt["until"] is not None:
            start_day = (start_abs // MINUTES_PER_DAY) + 1
            end_abs = self.game.clock.parse(appt["until"], default_day=start_day)
            if end_abs <= start_abs:
                end_abs += MINUTES_PER_DAY
        else:
            end_abs = start_abs + max(1, int(appt.get("duration", 30)))
        return start_abs, end_abs

    def _get_appt_state(self, appt_id: str) -> dict[str, Any]:
        return self.game.appointments_state.setdefault(
            appt_id,
            {
                "status": "pending",
                "started": False,
                "all_present": False,
                "ended": False,
                "missed": False,
                "late_event_fired": False,
            },
        )

    def can_player_override_appointment(self, appt: dict[str, Any]) -> bool:
        if appt.get("locked", False):
            return False
        appt_auth = self.game.get_rank_level(appt.get("authority"))
        if appt_auth is None:
            return True
        player_lvl = self.game.get_rank_level(self.game.player_rank)
        if player_lvl is None:
            return False
        return player_lvl > appt_auth

    def get_active_appointment_for_npc(
        self, npc: NPCData
    ) -> tuple[dict[str, Any], float | None, int, int] | None:
        npc_id = npc.get("id")
        if not isinstance(npc_id, str) or not self.appointments:
            return None

        best: tuple[tuple[int, int, int], dict[str, Any], float | None, int, int] | None = None
        base_speed = max(0.1, float(npc.get("speed", 1.0)))
        npc_loc = npc.get("location")

        for appt in self.appointments:
            if npc_id not in appt.get("npcs", []):
                continue
            if "condition" in appt and not self.game.events.evaluate_condition(appt["condition"]):
                continue
            start_abs, end_abs = self.get_appointment_window(appt)
            if self.game.time >= end_abs:
                continue

            target_room = appt.get("room")
            if not isinstance(target_room, str) or target_room not in self.game.rooms:
                continue

            if npc_loc == target_room:
                eta: float | None = 0.0
            else:
                eta = self.game.pathfinder.estimate_travel_time(
                    npc_loc, target_room, actor=npc, speed=base_speed
                )

            buffer = max(0, int(appt.get("buffer", 2)))
            if eta is None:
                relevant = self.game.time >= (start_abs - buffer)
            else:
                departure = start_abs - math.ceil(eta) - buffer
                relevant = self.game.time >= departure

            if not relevant:
                continue

            locked_rank = 1 if appt.get("locked", False) else 0
            auth_level = self.game.get_rank_level(appt.get("authority")) or 0
            score = (locked_rank, auth_level, -start_abs)
            if best is None or score > best[0]:
                best = (score, appt, eta, start_abs, end_abs)

        if best is None:
            return None
        return best[1], best[2], best[3], best[4]

    def _fire_late_event(self, appt: dict[str, Any], state: dict[str, Any]) -> None:
        on_late = appt.get("on_late")
        if not isinstance(on_late, dict):
            return
        event_id = on_late.get("event")
        if isinstance(event_id, str) and event_id and not state.get("late_event_fired"):
            state["late_event_fired"] = True
            self.game.events.trigger_event_by_id(event_id)

    def update_appointments(self) -> bool:
        if not self.appointments:
            return False
        before = len(self.game._recent_appointment_events)

        for appt in self.appointments:
            appt_id = str(appt.get("id", ""))
            if not appt_id:
                continue
            if "condition" in appt and not self.game.events.evaluate_condition(appt["condition"]):
                continue

            start_abs, end_abs = self.get_appointment_window(appt)
            state = self._get_appt_state(appt_id)
            target_room = str(appt.get("room", ""))
            participants = [str(nid) for nid in appt.get("npcs", [])]

            if not state["started"] and self.game.time >= start_abs:
                state["started"] = True
                if state["status"] == "pending":
                    state["status"] = "active"
                self.game._recent_appointment_events.append({"id": appt_id, "phase": "start"})

            if state["started"] and not state["all_present"] and self.game.time < end_abs:
                missing_npcs = [
                    n for n in self.game.npcs if n.get("id") in participants and n.get("location") != target_room
                ]
                if not missing_npcs:
                    state["all_present"] = True
                    self.game._recent_appointment_events.append(
                        {"id": appt_id, "phase": "all_present"}
                    )
                else:
                    blocked = any(
                        self.game.pathfinder.estimate_travel_time(
                            n.get("location"), target_room, actor=n
                        )
                        is None
                        for n in missing_npcs
                    )
                    if blocked and not state["missed"]:
                        state["missed"] = True
                        state["status"] = "missed"
                        self.game._recent_appointment_events.append(
                            {"id": appt_id, "phase": "missed"}
                        )
                        self._fire_late_event(appt, state)

            if not state["ended"] and self.game.time >= end_abs:
                state["ended"] = True
                if not state["all_present"] and not state["missed"]:
                    state["missed"] = True
                    state["status"] = "missed"
                    self.game._recent_appointment_events.append(
                        {"id": appt_id, "phase": "missed"}
                    )
                    self._fire_late_event(appt, state)
                elif state["status"] != "missed":
                    state["status"] = "completed"
                self.game._recent_appointment_events.append({"id": appt_id, "phase": "end"})

        return len(self.game._recent_appointment_events) > before
