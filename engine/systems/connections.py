from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from engine.access import (
    get_door_direction,
    get_door_target_room,
    get_exit_doors,
)
from engine.constants import (
    ACOUSTIC_CLOSED_DOOR,
    ACOUSTIC_OPEN_AIR,
    ACOUSTIC_OPEN_DOOR,
    ATTR_ID,
    STATE_BROKEN,
)
from engine.schema import EntityData, ObjectData

if TYPE_CHECKING:
    from engine.game_state import GameState

OPPOSITE_DIRECTIONS: dict[str, str] = {
    "north": "south",
    "south": "north",
    "east": "west",
    "west": "east",
    "up": "down",
    "down": "up",
    "northeast": "southwest",
    "southwest": "northeast",
    "northwest": "southeast",
    "southeast": "northwest",
    "out": "in",
    "in": "out",
}


@dataclass(frozen=True)
class RoomConnection:
    """Unified multi-channel edge connecting two rooms."""

    source_room: str
    target_room: str
    direction: str | None
    direction_text: str | None
    kind: str
    portal_obj: ObjectData | None
    doors: tuple[ObjectData, ...]
    passable: bool
    passable_if_unlocked: bool
    can_peek: bool
    clear_sight: bool
    light_mode: str
    acoustic_transmission: float
    can_pass_items: bool
    max_pass_weight: float


class ConnectionSystem:
    """Single source of truth for exits, doors, windows, holes, and acoustic links."""

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game

    @staticmethod
    def get_opposite_direction(direction: str | None) -> str | None:
        if not direction:
            return None
        return OPPOSITE_DIRECTIONS.get(direction)

    def get_room_portals(self, room_id: str) -> list[ObjectData]:
        """Return all ``connects_to`` portal objects accessible from ``room_id``."""
        if room_id not in self.game.rooms:
            return []
        portals: list[ObjectData] = []
        for obj in self.game.objects.values():
            target = obj.get("connects_to")
            if not isinstance(target, str) or not target:
                continue
            loc = obj.get("location")
            if loc == room_id and target in self.game.rooms:
                portals.append(obj)
            elif (
                target == room_id
                and obj.get("two_way", True) is not False
                and isinstance(loc, str)
                and loc in self.game.rooms
            ):
                portals.append(obj)
        return portals

    def is_object_visible_in_dark(self, obj: EntityData, room_id: str) -> bool:
        """Return whether ``obj`` can be perceived in pitch darkness from ``room_id``."""
        if obj.get("visible_in_dark"):
            return True
        if obj.get("connects_to") or obj.get("linked_exit"):
            if self.is_portal_lit_from_beyond(obj, room_id):
                return True
            if room_id == self.game.location and self.game.previous_location:
                target = (
                    self.get_portal_target_room(obj, room_id)
                    if obj.get("connects_to")
                    else get_door_target_room(self.game, obj, room_id)
                )
                if target == self.game.previous_location:
                    return True
        return False

    def is_room_portal(self, obj: EntityData, room_id: str) -> bool:
        target = obj.get("connects_to")
        if not isinstance(target, str) or target not in self.game.rooms:
            return False
        loc = obj.get("location")
        if loc == room_id:
            return True
        return (
            target == room_id
            and obj.get("two_way", True) is not False
            and isinstance(loc, str)
            and loc in self.game.rooms
        )

    def get_portal_target_room(
        self, obj: EntityData, from_room_id: str
    ) -> str | None:
        target = obj.get("connects_to")
        if not isinstance(target, str) or target not in self.game.rooms:
            return None
        loc = obj.get("location")
        if loc == from_room_id:
            return target
        if (
            target == from_room_id
            and obj.get("two_way", True) is not False
            and isinstance(loc, str)
            and loc in self.game.rooms
        ):
            return loc
        return None

    def get_portal_direction(
        self, obj: EntityData, from_room_id: str
    ) -> str | None:
        raw_dir = obj.get("direction")
        if not isinstance(raw_dir, str) or not raw_dir:
            return None
        if obj.get("location") == from_room_id:
            return raw_dir
        if self.get_portal_target_room(obj, from_room_id):
            return self.get_opposite_direction(raw_dir)
        return None

    @staticmethod
    def _resolve_light_mode(raw_light: Any, *, is_see_through: bool, default_mode: str) -> str:
        if raw_light in (False, "none"):
            return "none"
        if raw_light == "full":
            return "full" if is_see_through else "none"
        if raw_light in (True, "spill"):
            return "spill" if is_see_through else "none"
        return default_mode if is_see_through else "none"

    def build_portal_connection(
        self, from_room_id: str, obj: ObjectData
    ) -> RoomConnection | None:
        target_room = self.get_portal_target_room(obj, from_room_id)
        if not target_room or target_room not in self.game.rooms:
            return None

        is_broken = obj.get("state") == STATE_BROKEN
        is_open = bool(obj.get("is_open", True))
        is_transparent = bool(obj.get("transparent", False))
        is_locked = bool(obj.get("is_locked", False))
        is_see_through = is_open or is_broken or is_transparent

        raw_pass = obj.get("passable", False)
        broken_passable = bool(obj.get("broken_passable", False))
        if raw_pass == "always":
            passable = True
            passable_if_unlocked = True
        elif raw_pass == "broken_only":
            passable = is_broken
            passable_if_unlocked = is_broken
        elif raw_pass in (True, "open"):
            passable = is_open or is_broken
            passable_if_unlocked = passable or (bool(obj.get("openable", False)) and not is_locked)
        else:
            passable = is_broken and broken_passable
            passable_if_unlocked = passable

        raw_sight = obj.get("sight", "peek")
        if raw_sight is False:
            can_peek = False
            clear_sight = False
        elif raw_sight == "clear":
            can_peek = is_see_through
            clear_sight = is_see_through
        else:
            can_peek = is_see_through
            clear_sight = False

        light_mode = self._resolve_light_mode(
            obj.get("light_spill"),
            is_see_through=is_see_through,
            default_mode="spill",
        )

        ac_open = float(obj.get("acoustic_open", ACOUSTIC_OPEN_DOOR))
        ac_closed = float(obj.get("acoustic_closed", ACOUSTIC_CLOSED_DOOR))
        acoustic_tx = max(0.0, min(1.0, ac_open if (is_open or is_broken) else ac_closed))

        raw_pass_items = obj.get("pass_items", False)
        if raw_pass_items == "always":
            can_pass_items = True
        elif raw_pass_items is True:
            can_pass_items = is_open or is_broken
        else:
            can_pass_items = is_broken and broken_passable
        max_pass_weight = float(obj.get("max_pass_weight", float("inf")))

        return RoomConnection(
            source_room=from_room_id,
            target_room=target_room,
            direction=self.get_portal_direction(obj, from_room_id),
            direction_text=None,
            kind="portal",
            portal_obj=obj,
            doors=(),
            passable=passable,
            passable_if_unlocked=passable_if_unlocked,
            can_peek=can_peek,
            clear_sight=clear_sight,
            light_mode=light_mode,
            acoustic_transmission=acoustic_tx,
            can_pass_items=can_pass_items,
            max_pass_weight=max_pass_weight,
        )

    def get_portal_connection(
        self, from_room_id: str, obj: EntityData
    ) -> RoomConnection | None:
        """Build a live RoomConnection for either a ``connects_to`` portal or ``linked_exit`` door."""
        if obj.get("connects_to"):
            return self.build_portal_connection(from_room_id, obj)  # type: ignore[arg-type]

        if obj.get("linked_exit"):
            target_room = get_door_target_room(self.game, obj, from_room_id)
            if not target_room or target_room not in self.game.rooms:
                return None
            direction = get_door_direction(self.game, obj, from_room_id)
            is_broken = obj.get("state") == STATE_BROKEN
            is_open = bool(obj.get("is_open", True))
            is_transparent = bool(obj.get("transparent", False))
            is_locked = bool(obj.get("is_locked", False))
            is_see_through = is_open or is_broken or is_transparent
            passable = is_open or is_broken
            passable_if_unlocked = passable or (not is_locked)

            raw_sight = obj.get("sight")
            if raw_sight is False:
                can_peek = False
                clear_sight = False
            else:
                can_peek = is_see_through
                clear_sight = is_see_through

            light_mode = self._resolve_light_mode(
                obj.get("light_spill"),
                is_see_through=is_see_through,
                default_mode="spill",
            )
            ac_tx = (
                ACOUSTIC_OPEN_DOOR
                if passable
                else float(obj.get("acoustic_damping", ACOUSTIC_CLOSED_DOOR))
            )
            raw_pass_items = obj.get("pass_items")
            can_pass_items = (raw_pass_items == "always") or (
                passable if raw_pass_items is not False else False
            )
            max_pass_weight = float(obj.get("max_pass_weight", float("inf")))
            return RoomConnection(
                source_room=from_room_id,
                target_room=target_room,
                direction=direction,
                direction_text=None,
                kind="exit",
                portal_obj=obj,  # type: ignore[arg-type]
                doors=(obj,),  # type: ignore[arg-type]
                passable=passable,
                passable_if_unlocked=passable_if_unlocked,
                can_peek=can_peek,
                clear_sight=clear_sight,
                light_mode=light_mode,
                acoustic_transmission=max(0.0, min(1.0, ac_tx)),
                can_pass_items=can_pass_items,
                max_pass_weight=max_pass_weight,
            )

        return None

    def get_connections_from(self, room_id: str) -> list[RoomConnection]:
        """Return all outgoing exit, portal, and acoustic connections from ``room_id``."""
        room = self.game.rooms.get(room_id)
        if not room:
            return []

        connections: list[RoomConnection] = []
        for direction, target_id in room.get("exits", {}).items():
            if target_id not in self.game.rooms:
                continue
            doors = tuple(get_exit_doors(self.game, room_id, direction))
            if not doors:
                passable = True
                passable_if_unlocked = True
                can_peek = True
                clear_sight = True
                light_mode = "spill"
                ac_tx = ACOUSTIC_OPEN_AIR
                can_pass_items = True
                max_pass_weight = float("inf")
            else:
                passable = all(
                    bool(d.get("is_open", True)) or d.get("state") == STATE_BROKEN
                    for d in doors
                )
                passable_if_unlocked = all(
                    bool(d.get("is_open", True))
                    or d.get("state") == STATE_BROKEN
                    or not bool(d.get("is_locked", False))
                    for d in doors
                )
                is_see_through = all(
                    bool(d.get("is_open", True))
                    or d.get("state") == STATE_BROKEN
                    or bool(d.get("transparent", False))
                    for d in doors
                )
                can_peek = is_see_through and all(d.get("sight") is not False for d in doors)
                clear_sight = is_see_through and all(
                    d.get("sight") not in {False, "peek"} for d in doors
                )
                door_light_modes = [
                    self._resolve_light_mode(
                        d.get("light_spill"),
                        is_see_through=(
                            bool(d.get("is_open", True))
                            or d.get("state") == STATE_BROKEN
                            or bool(d.get("transparent", False))
                        ),
                        default_mode="spill",
                    )
                    for d in doors
                ]
                if any(mode == "none" for mode in door_light_modes):
                    light_mode = "none"
                elif any(mode == "full" for mode in door_light_modes):
                    light_mode = "full"
                else:
                    light_mode = "spill"
                ac_tx = min(
                    ACOUSTIC_OPEN_DOOR
                    if (bool(d.get("is_open", True)) or d.get("state") == STATE_BROKEN)
                    else float(d.get("acoustic_damping", ACOUSTIC_CLOSED_DOOR))
                    for d in doors
                )
                can_pass_items = all(
                    (d.get("pass_items") == "always")
                    or (passable if d.get("pass_items") is not False else False)
                    for d in doors
                )
                max_pass_weight = min(
                    float(d.get("max_pass_weight", float("inf"))) for d in doors
                )

            connections.append(
                RoomConnection(
                    source_room=room_id,
                    target_room=target_id,
                    direction=direction,
                    direction_text=None,
                    kind="exit",
                    portal_obj=doors[0] if doors else None,
                    doors=doors,
                    passable=passable,
                    passable_if_unlocked=passable_if_unlocked,
                    can_peek=can_peek,
                    clear_sight=clear_sight,
                    light_mode=light_mode,
                    acoustic_transmission=max(0.0, min(1.0, ac_tx)),
                    can_pass_items=can_pass_items,
                    max_pass_weight=max_pass_weight,
                )
            )

        for portal in self.get_room_portals(room_id):
            conn = self.build_portal_connection(room_id, portal)
            if conn is not None:
                connections.append(conn)

        for target_id, data in room.get("acoustics", {}).items():
            if target_id not in self.game.rooms:
                continue
            raw_tx = (
                float(data)
                if isinstance(data, (int, float))
                else float(data.get("transmission", 0.0))
            )
            dir_text = data.get("direction_text") if isinstance(data, dict) else None
            connections.append(
                RoomConnection(
                    source_room=room_id,
                    target_room=target_id,
                    direction=None,
                    direction_text=dir_text,
                    kind="acoustic",
                    portal_obj=None,
                    doors=(),
                    passable=False,
                    passable_if_unlocked=False,
                    can_peek=False,
                    clear_sight=False,
                    light_mode="none",
                    acoustic_transmission=max(0.0, min(1.0, raw_tx)),
                    can_pass_items=False,
                    max_pass_weight=0.0,
                )
            )

        return connections

    def get_connections_to(self, room_id: str) -> list[RoomConnection]:
        """Return all incoming connections targeting ``room_id``."""
        if room_id not in self.game.rooms:
            return []
        incoming: list[RoomConnection] = []
        for other_id in self.game.rooms:
            if other_id == room_id:
                continue
            for conn in self.get_connections_from(other_id):
                if conn.target_room == room_id:
                    incoming.append(conn)
        return incoming

    def is_portal_lit_from_beyond(
        self,
        obj: EntityData,
        room_id: str,
        *,
        _visited: frozenset[str] = frozenset(),
    ) -> bool:
        """Return True if ``obj`` lets light spill in from a lit room on the far side."""
        conn = self.get_portal_connection(room_id, obj)
        if conn is None or conn.light_mode not in {"spill", "full"}:
            return False
        target = conn.target_room
        if target in _visited:
            return False
        return not self.game.is_room_dark(target, _visited=_visited | {room_id})

    def get_passable_neighbors(
        self,
        room_id: str,
        *,
        respect_blockers: bool = True,
        can_open_unlocked_doors: bool = False,
    ) -> list[tuple[str, str | None, ObjectData | None]]:
        """Return ``(target_room_id, direction, portal_obj)`` for walkable connections."""
        neighbors: list[tuple[str, str | None, ObjectData | None]] = []
        for conn in self.get_connections_from(room_id):
            if conn.kind == "acoustic":
                continue
            if respect_blockers:
                allowed = conn.passable_if_unlocked if can_open_unlocked_doors else conn.passable
                if not allowed:
                    continue
            elif conn.kind == "portal":
                obj = conn.portal_obj
                if not obj:
                    continue
                raw_pass = obj.get("passable", False)
                if raw_pass is False and not obj.get("broken_passable", False):
                    continue
            neighbors.append(
                (
                    conn.target_room,
                    conn.direction,
                    conn.portal_obj if conn.kind == "portal" else None,
                )
            )
        return neighbors

    def get_directional_portal(
        self, room_id: str, direction: str
    ) -> tuple[ObjectData, RoomConnection] | None:
        """Return a ``connects_to`` portal aligned with ``direction`` from ``room_id``."""
        fallback: tuple[ObjectData, RoomConnection] | None = None
        for portal in self.get_room_portals(room_id):
            conn = self.build_portal_connection(room_id, portal)
            if conn is not None and conn.direction == direction:
                if conn.passable or conn.passable_if_unlocked:
                    return portal, conn
                if fallback is None:
                    fallback = (portal, conn)
        return fallback
