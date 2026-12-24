from __future__ import annotations

import heapq
from typing import TYPE_CHECKING, Iterable

from engine.access import _root_entity_and_location, get_exit_doors
from engine.constants import (
    ACOUSTIC_CLOSED_DOOR,
    ACOUSTIC_OPEN_AIR,
    ACOUSTIC_OPEN_DOOR,
    ATTR_NAME,
    LOC_INVENTORY,
    STATE_BROKEN,
)
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class AcousticsSystem:
    """Propagate sound along the path with the highest transmission."""

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.max_propagation_distance: int = 30

    def get_audibility_info(
        self,
        source_room_id: str,
        listener_room_id: str,
        use_player_tools: bool = True,
    ) -> tuple[float, str]:
        if source_room_id not in self.game.rooms or listener_room_id not in self.game.rooms:
            return 0.0, ""
        if source_room_id == listener_room_id:
            return 1.0, Texts.HERE

        tool_bonus = self._player_tool_bonus() if use_player_tools else 0.0
        listener_edges: dict[str, tuple[float, str | None]] = {
            nbr: (tx, direction)
            for nbr, tx, direction in self._neighbors(listener_room_id)
        }
        inbound_candidates: set[str] = set(listener_edges)
        for room_id in self.game.rooms:
            if room_id == listener_room_id:
                continue
            if self._edge_transmission(room_id, listener_room_id) > 0.01:
                inbound_candidates.add(room_id)

        best_volume = 0.0
        best_direction = ""
        for neighbor in inbound_candidates:
            transmission = self._edge_transmission(neighbor, listener_room_id)
            if transmission <= 0.01:
                continue
            remote_volume = self._max_transmission(
                source_room_id,
                neighbor,
                forbidden={listener_room_id},
            )
            effective = transmission
            if tool_bonus > 0.0:
                effective = min(1.0, transmission + tool_bonus)
            total = remote_volume * effective
            if total > best_volume:
                best_volume = total
                direction = listener_edges.get(neighbor, (0.0, None))[1]
                best_direction = self._direction_text(
                    listener_room_id, neighbor, direction
                )

        return (best_volume, best_direction) if best_volume >= 0.01 else (0.0, "")

    def get_audibility_through_neighbor(
        self,
        source_room_id: str,
        listener_room_id: str,
        target_neighbor_id: str,
        tool_bonus: float = 0.0,
    ) -> float:
        """Compute sound transmission from source to listener through a specific neighbor."""
        if (
            source_room_id not in self.game.rooms
            or listener_room_id not in self.game.rooms
            or target_neighbor_id not in self.game.rooms
        ):
            return 0.0
        transmission = self._edge_transmission(target_neighbor_id, listener_room_id)
        if transmission <= 0.01:
            return 0.0
        effective = transmission
        if tool_bonus > 0.0:
            effective = min(1.0, transmission + tool_bonus)
        remote = self._max_transmission(
            source_room_id,
            target_neighbor_id,
            forbidden={listener_room_id},
        )
        return remote * effective

    def _edge_transmission(self, from_room_id: str, to_room_id: str) -> float:
        for neighbor, transmission, _ in self._neighbors(from_room_id):
            if neighbor == to_room_id:
                return transmission
        return 0.0

    def _player_tool_bonus(self) -> float:
        best = 0.0
        for obj in self.game.objects.values():
            if obj.get("state") == STATE_BROKEN:
                continue
            boost = float(obj.get("acoustic_boost", 0.0))
            if boost <= best:
                continue
            _, root_loc, blocked = _root_entity_and_location(self.game, obj)
            if root_loc == LOC_INVENTORY and not blocked:
                best = boost
        return best

    def _max_transmission(
        self,
        source_id: str,
        target_id: str,
        forbidden: Iterable[str] | None = None,
    ) -> float:
        if source_id == target_id:
            return 1.0
        forbidden_set = set(forbidden or ())
        queue: list[tuple[float, int, str]] = [(-1.0, 0, source_id)]
        best: dict[str, float] = {source_id: 1.0}

        while queue:
            negative_volume, distance, room_id = heapq.heappop(queue)
            volume = -negative_volume
            if room_id == target_id:
                return volume
            if distance >= self.max_propagation_distance:
                continue
            if volume < best.get(room_id, 0):
                continue
            for neighbor, transmission, _ in self._neighbors(room_id):
                if neighbor in forbidden_set or transmission <= 0.01:
                    continue
                propagated = volume * transmission
                if propagated <= 0.01 or propagated <= best.get(neighbor, 0):
                    continue
                best[neighbor] = propagated
                heapq.heappush(queue, (-propagated, distance + 1, neighbor))
        return 0.0

    def _weather_damping_factor(self, room_a: str, room_b: str) -> float:
        if getattr(self.game, "weather", "clear") not in {"storm", "cyclone"}:
            return 1.0
        a_out = bool(self.game.rooms.get(room_a, {}).get("outdoor", False))
        b_out = bool(self.game.rooms.get(room_b, {}).get("outdoor", False))
        return 0.5 if (a_out or b_out) else 1.0

    def _neighbors(self, room_id: str) -> list[tuple[str, float, str | None]]:
        room = self.game.rooms.get(room_id, {})
        found: dict[str, tuple[float, str | None, bool]] = {}
        for direction, target_id in room.get("exits", {}).items():
            raw_tx = self._calculate_exit_transmission(room_id, direction) * self._weather_damping_factor(
                room_id, target_id
            )
            tx = max(0.0, min(1.0, raw_tx))
            has_door = bool(get_exit_doors(self.game, room_id, direction))
            if target_id not in found or tx > found[target_id][0]:
                found[target_id] = (tx, direction, has_door)

        for target_id, data in room.get("acoustics", {}).items():
            raw_tx = (
                float(data)
                if isinstance(data, (int, float))
                else float(data.get("transmission", 0.0))
            )
            tx = max(0.0, min(1.0, raw_tx * self._weather_damping_factor(room_id, target_id)))
            direction = (
                data.get("direction_text")
                if isinstance(data, dict)
                else None
            )
            if target_id not in found:
                found[target_id] = (tx, direction, False)
            else:
                cur_tx, cur_dir, has_door = found[target_id]
                if not has_door:
                    found[target_id] = (tx, direction or cur_dir, False)
                elif direction:
                    found[target_id] = (cur_tx, direction, True)

        return [
            (target_id, transmission, direction)
            for target_id, (transmission, direction, _) in found.items()
            if target_id in self.game.rooms
        ]

    def _direction_text(
        self, listener_id: str, neighbor_id: str, direction: str | None
    ) -> str:
        if direction:
            return Texts.direction_from(direction)

        neighbor = self.game.rooms.get(neighbor_id, {})
        exits = neighbor.get("exits", {})
        if exits.get("down") == listener_id:
            return Texts.ACOUSTIC_FROM_ABOVE_CEILING
        if exits.get("up") == listener_id:
            return Texts.ACOUSTIC_FROM_BELOW_FLOOR
        return Texts.ACOUSTIC_BEHIND_WALL.format(name=neighbor.get(ATTR_NAME, neighbor_id))

    def _calculate_exit_transmission(self, room_id: str, direction: str) -> float:
        doors = get_exit_doors(self.game, room_id, direction)
        if not doors:
            return ACOUSTIC_OPEN_AIR
        return min(
            ACOUSTIC_OPEN_DOOR
            if obj.get("is_open", True)
            else float(obj.get("acoustic_damping", ACOUSTIC_CLOSED_DOOR))
            for obj in doors
        )
