from __future__ import annotations

import heapq
from typing import TYPE_CHECKING, Any

from engine.access import get_exit_doors
from engine.constants import STATE_BROKEN, STATE_SABOTAGED
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState
    from engine.schema import NPCData, ObjectData


class Pathfinder:
    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self._cache_rev: int = -1
        self._path_cache: dict[tuple[Any, ...], tuple[list[str], float] | None] = {}

    def _invalidate_if_needed(self) -> None:
        rev = getattr(self.game, "topology_rev", 0)
        if rev != self._cache_rev:
            self._path_cache.clear()
            self._cache_rev = rev

    def get_edge_time(self, room_id: str, direction: str) -> int:
        """Return travel time in minutes for leaving room_id via direction (symmetric fallback)."""
        room = self.game.rooms.get(room_id)
        if not room:
            return self.game.get_time_cost("move")
        exit_times = room.get("exit_times")
        if isinstance(exit_times, dict) and direction in exit_times:
            return max(1, int(exit_times[direction]))
        target_id = room.get("exits", {}).get(direction)
        if target_id and target_id in self.game.rooms:
            target_room = self.game.rooms[target_id]
            target_times = target_room.get("exit_times")
            if isinstance(target_times, dict):
                for rev_dir, rev_target in target_room.get("exits", {}).items():
                    if rev_target == room_id and rev_dir in target_times:
                        return max(1, int(target_times[rev_dir]))
        return self.game.get_time_cost("move")

    def get_travel_time_between(self, source_id: str, target_id: str) -> int:
        """Return minimum travel time among exits directly connecting source_id to target_id."""
        room = self.game.rooms.get(source_id)
        if not room:
            return self.game.get_time_cost("move")
        times = [
            self.get_edge_time(source_id, direction)
            for direction, dest in room.get("exits", {}).items()
            if dest == target_id
        ]
        if times:
            return min(times)
        return self.game.get_time_cost("move")

    def npc_has_door_access(self, npc: NPCData, door: ObjectData) -> bool:
        """Check whether an NPC can unlock a locked door via carried key or declarative access list."""
        npc_id = npc.get("id")
        key_id = door.get("key_id")
        if isinstance(key_id, str) and key_id:
            key_obj = self.game.objects.get(key_id)
            if key_obj and npc_id and key_obj.get("location") == npc_id:
                return True
        access_list = door.get("access")
        if isinstance(access_list, list) and access_list:
            tokens = {
                str(val)
                for val in (npc_id, npc.get("rank"), npc.get("shift"))
                if isinstance(val, str) and val
            }
            if tokens.intersection(str(a) for a in access_list):
                return True
        return False

    def can_npc_pass_door(self, npc: NPCData, door: ObjectData) -> tuple[bool, int]:
        """Return (passable, extra_minutes) for an NPC encountering a door."""
        if door.get("is_open", True):
            return True, 0
        if door.get("jammed", False) or door.get("state") in {STATE_BROKEN, STATE_SABOTAGED}:
            return False, 0
        if not door.get("is_locked", False):
            return True, 1
        if self.npc_has_door_access(npc, door):
            return True, 1
        return False, 0

    def _exit_traversal_cost(
        self,
        room_id: str,
        direction: str,
        *,
        respect_blockers: bool = True,
        actor: NPCData | None = None,
        speed: float = 1.0,
    ) -> float | None:
        """Return traversal time in minutes for an exit, or None if blocked."""
        doors = get_exit_doors(self.game, room_id, direction)
        extra_minutes = 0
        if respect_blockers:
            for door in doors:
                if actor is None:
                    if not door.get("is_open", True):
                        return None
                else:
                    passable, extra = self.can_npc_pass_door(actor, door)
                    if not passable:
                        return None
                    extra_minutes += extra
        base_time = self.get_edge_time(room_id, direction)
        eff_speed = max(0.1, float(speed))
        return (base_time / eff_speed) + extra_minutes

    def _is_exit_passable(
        self, room_id: str, direction: str, *, actor: NPCData | None = None
    ) -> bool:
        return (
            self._exit_traversal_cost(
                room_id, direction, respect_blockers=True, actor=actor
            )
            is not None
        )

    def _actor_cache_key(self, actor: NPCData | None) -> tuple[Any, ...] | None:
        if actor is None:
            return None
        npc_id = actor.get("id")
        held_keys = tuple(
            sorted(
                obj_id
                for obj_id, obj in self.game.objects.items()
                if npc_id and obj.get("location") == npc_id
            )
        )
        return (npc_id, actor.get("rank"), actor.get("shift"), held_keys)

    def find_path_with_eta(
        self,
        start_room_id: str | None,
        target_room_id: str | None,
        respect_blockers: bool = True,
        *,
        actor: NPCData | None = None,
        speed: float | None = None,
    ) -> tuple[list[str], float] | None:
        """Weighted Dijkstra pathfinder returning (room_sequence, eta_minutes) or None."""
        if not start_room_id or not target_room_id:
            return None
        if start_room_id not in self.game.rooms or target_room_id not in self.game.rooms:
            return None
        if start_room_id == target_room_id:
            return [], 0.0

        eff_speed = (
            float(speed)
            if speed is not None
            else (float(actor.get("speed", 1.0)) if actor is not None else 1.0)
        )
        eff_speed = max(0.1, eff_speed)

        self._invalidate_if_needed()
        cache_key = (
            start_room_id,
            target_room_id,
            respect_blockers,
            self._actor_cache_key(actor),
            round(eff_speed, 3),
        )
        if cache_key in self._path_cache:
            cached = self._path_cache[cache_key]
            return (list(cached[0]), cached[1]) if cached is not None else None

        heap: list[tuple[float, str, list[str]]] = [(0.0, start_room_id, [])]
        best_cost: dict[str, float] = {start_room_id: 0.0}

        result: tuple[list[str], float] | None = None
        while heap:
            cost, current, path = heapq.heappop(heap)
            if cost > best_cost.get(current, float("inf")):
                continue
            if current == target_room_id:
                result = (path, cost)
                break
            room = self.game.rooms[current]
            for direction, target in room.get("exits", {}).items():
                if target not in self.game.rooms:
                    continue
                edge_cost = self._exit_traversal_cost(
                    current,
                    direction,
                    respect_blockers=respect_blockers,
                    actor=actor,
                    speed=eff_speed,
                )
                if edge_cost is None:
                    continue
                new_cost = cost + edge_cost
                if new_cost < best_cost.get(target, float("inf")):
                    best_cost[target] = new_cost
                    heapq.heappush(heap, (new_cost, target, [*path, target]))

        self._path_cache[cache_key] = (list(result[0]), result[1]) if result is not None else None
        return result

    def find_path(
        self,
        start_room_id: str | None,
        target_room_id: str | None,
        respect_blockers: bool = True,
        *,
        actor: NPCData | None = None,
    ) -> list[str] | None:
        res = self.find_path_with_eta(
            start_room_id,
            target_room_id,
            respect_blockers=respect_blockers,
            actor=actor,
        )
        return res[0] if res is not None else None

    def estimate_travel_time(
        self,
        start_room_id: str | None,
        target_room_id: str | None,
        *,
        respect_blockers: bool = True,
        actor: NPCData | None = None,
        speed: float | None = None,
    ) -> float | None:
        res = self.find_path_with_eta(
            start_room_id,
            target_room_id,
            respect_blockers=respect_blockers,
            actor=actor,
            speed=speed,
        )
        return res[1] if res is not None else None

    def get_direction_to(self, start_room: str, target_room_id: str) -> str | None:
        if start_room == target_room_id:
            return Texts.HERE
        path = self.find_path(start_room, target_room_id)
        if not path:
            return None
        next_step = path[0]
        for direction, room_id in self.game.rooms[start_room].get("exits", {}).items():
            if room_id == next_step:
                return Texts.direction_name(direction, long_form=True)
        return Texts.SOMEWHERE
