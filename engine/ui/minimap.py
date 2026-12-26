# engine/ui/minimap.py
from __future__ import annotations

from collections import deque
from typing import Any

_DIRECTION_DELTAS: dict[str, tuple[int, int, int]] = {
    "north": (0, -1, 0),
    "south": (0, 1, 0),
    "east": (1, 0, 0),
    "west": (-1, 0, 0),
    "northeast": (1, -1, 0),
    "northwest": (-1, -1, 0),
    "southeast": (1, 1, 0),
    "southwest": (-1, 1, 0),
    "up": (0, 0, 1),
    "down": (0, 0, -1),
}


def build_minimap_layout(minimap_data: dict[str, Any]) -> dict[str, Any]:
    """Berechnet deterministische (x, y, z)-Koordinaten für alle besuchten Räume."""
    rooms: dict[str, dict[str, Any]] = dict(minimap_data.get("rooms", {}) or {})
    current_location = str(minimap_data.get("current_location") or "")
    current_elevation = int(minimap_data.get("current_elevation", 0))
    start_room = str(minimap_data.get("start_room") or current_location)

    if not rooms:
        return {
            "nodes": {},
            "available_levels": [current_elevation],
            "player_level": current_elevation,
            "current_location": current_location,
        }

    root = start_room if start_room in rooms else (
        current_location if current_location in rooms else next(iter(rooms))
    )

    coords: dict[str, tuple[int, int, int]] = {}
    occupied: set[tuple[int, int, int]] = set()

    def _place_room(seed_id: str, seed_coord: tuple[int, int, int]) -> None:
        if seed_id in coords:
            return
        pos = seed_coord
        while pos in occupied:
            pos = (pos[0] + 1, pos[1], pos[2])
        coords[seed_id] = pos
        occupied.add(pos)

        queue: deque[str] = deque([seed_id])
        while queue:
            rid = queue.popleft()
            rx, ry, rz = coords[rid]
            exits = rooms.get(rid, {}).get("exits", {})
            if not isinstance(exits, dict):
                continue
            for direction, target_id in exits.items():
                if target_id not in rooms or target_id in coords:
                    continue
                dx, dy, dz = _DIRECTION_DELTAS.get(str(direction).lower(), (1, 0, 0))
                cand = (rx + dx, ry + dy, rz + dz)
                step_x = dx if dx != 0 else 1
                step_y = dy
                while cand in occupied:
                    cand = (cand[0] + step_x, cand[1] + step_y, cand[2])
                coords[target_id] = cand
                occupied.add(cand)
                queue.append(target_id)

    _place_room(root, (0, 0, 0))
    island_y = 0
    for rid in rooms:
        if rid not in coords:
            island_y += 2
            _place_room(rid, (0, island_y, 0))

    nodes: dict[str, dict[str, Any]] = {}
    levels: set[int] = set()
    for rid, info in rooms.items():
        x, y, z = coords[rid]
        levels.add(z)
        raw_elevs = info.get("elevations", [])
        elevs = [int(e) for e in raw_elevs] if isinstance(raw_elevs, list) else []
        for elev in elevs:
            levels.add(z + elev)

        exits = info.get("exits", {})
        visited_edges: list[tuple[str, str]] = []
        unvisited_dirs: list[str] = []
        has_up = False
        has_down = False
        if isinstance(exits, dict):
            for direction, target_id in exits.items():
                d_low = str(direction).lower()
                if d_low == "up":
                    has_up = True
                elif d_low == "down":
                    has_down = True
                if target_id in coords:
                    visited_edges.append((d_low, target_id))
                else:
                    unvisited_dirs.append(d_low)

        visited_sight_edges: list[tuple[str | None, str]] = []
        raw_sight_edges = info.get("sight_edges", [])
        if isinstance(raw_sight_edges, list):
            for entry in raw_sight_edges:
                if isinstance(entry, (list, tuple)) and len(entry) == 2:
                    s_dir, s_target = entry[0], entry[1]
                    if s_target in coords:
                        visited_sight_edges.append(
                            (str(s_dir).lower() if isinstance(s_dir, str) else None, str(s_target))
                        )

        nodes[rid] = {
            "x": x,
            "y": y,
            "z": z,
            "name": str(info.get("name", rid)),
            "has_npc": bool(info.get("has_npc", False)),
            "has_noise": bool(info.get("has_noise", False)),
            "outdoor": bool(info.get("outdoor", False)),
            "is_dark": bool(info.get("is_dark", False)),
            "elevations": elevs,
            "visited_edges": visited_edges,
            "visited_sight_edges": visited_sight_edges,
            "unvisited_dirs": unvisited_dirs,
            "has_up": has_up,
            "has_down": has_down,
        }

    player_z = coords[current_location][2] if current_location in coords else 0
    player_level = player_z + current_elevation
    levels.add(player_level)

    return {
        "nodes": nodes,
        "available_levels": sorted(levels),
        "player_level": player_level,
        "current_location": current_location,
    }
