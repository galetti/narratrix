from __future__ import annotations

from collections import deque
from pathlib import Path
import sys
from typing import Any

import pygame

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.story_loader import StoryLoader
from engine.game_state import GameState
from engine.analysis import generate_future_matrix
from engine.constants import ATTR_NAME
from engine.theme import ColorTuple

# Farben
COL_BG: ColorTuple = (20, 20, 30)
COL_NODE: ColorTuple = (50, 50, 80)
COL_NODE_ACTIVE: ColorTuple = (100, 100, 150)
COL_LINK: ColorTuple = (100, 100, 100)
COL_NPC: ColorTuple = (255, 200, 0)
COL_EVENT: ColorTuple = (255, 50, 50)
COL_TEXT: ColorTuple = (200, 200, 200)
COL_ACCENT: ColorTuple = (0, 255, 136) 

SCREEN_W: int = 800
SCREEN_H: int = 600


_DIR_OFFSETS: dict[str, tuple[int, int]] = {
    "north": (0, -1),
    "south": (0, 1),
    "east": (1, 0),
    "west": (-1, 0),
    "northeast": (1, -1),
    "northwest": (-1, -1),
    "southeast": (1, 1),
    "southwest": (-1, 1),
    "up": (1, -1),
    "down": (-1, 1),
}


def compute_room_layout(
    rooms: dict[str, dict[str, Any]],
    spacing: int = 140,
) -> dict[str, tuple[int, int]]:
    """Compute 2D layout coordinates from `_editor` metadata or BFS grid fallback."""
    if not rooms:
        return {}
    if all(isinstance(r.get("_editor"), dict) and "x" in r["_editor"] and "y" in r["_editor"] for r in rooms.values()):
        coords: dict[str, tuple[int, int]] = {}
        for rid, room in rooms.items():
            ed = room["_editor"]
            z = int(ed.get("z", 0))
            coords[rid] = (int(ed["x"]) + z * 24, int(ed["y"]) - z * 24)
        return coords

    grid: dict[str, tuple[int, int]] = {}
    occupied: set[tuple[int, int]] = set()
    for start_id in rooms:
        if start_id in grid:
            continue
        start_pos = (0, len(grid) * 2)
        while start_pos in occupied:
            start_pos = (start_pos[0] + 1, start_pos[1])
        grid[start_id] = start_pos
        occupied.add(start_pos)
        queue: deque[str] = deque([start_id])
        while queue:
            cur = queue.popleft()
            cx, cy = grid[cur]
            for direction, target_id in rooms[cur].get("exits", {}).items():
                if target_id not in rooms or target_id in grid:
                    continue
                dx, dy = _DIR_OFFSETS.get(direction, (1, 0))
                cand = (cx + dx, cy + dy)
                while cand in occupied:
                    cand = (cand[0] + (dx or 1), cand[1] + dy)
                grid[target_id] = cand
                occupied.add(cand)
                queue.append(target_id)

    xs = [pos[0] for pos in grid.values()]
    ys = [pos[1] for pos in grid.values()]
    mid_x = (min(xs) + max(xs)) / 2.0
    mid_y = (min(ys) + max(ys)) / 2.0
    return {
        rid: (int((gx - mid_x) * spacing), int((gy - mid_y) * spacing))
        for rid, (gx, gy) in grid.items()
    }


def run_viewer() -> None:
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("Narratrix Simulation Viewer v6.0")
    try:
        font = pygame.font.SysFont("Arial", 16)
    except (pygame.error, OSError):
        font = pygame.font.Font(None, 24)
        
    clock = pygame.time.Clock()

    # 1. Initiale Simulation mit neuem Loader
    print("Lade Kapiteldaten...")
    target = sys.argv[1] if len(sys.argv) > 1 else "deep_zero"
    chapter_source = StoryLoader.resolve_start_chapter(target)
    config = StoryLoader.load_chapter(chapter_source)
    
    if not config:
        print("[ERROR] Konnte Config nicht laden. Abbruch.")
        pygame.quit()
        return

    print("Starte Simulation...")
    initial_game = GameState(config, silent=True)
    
    # Simuliere 120 Minuten in 5-Minuten-Schritten
    # WICHTIG: Das Klonen im Analysis-Tool muss mit der neuen GameState-Logik kompatibel sein
    timeline = generate_future_matrix(initial_game, minutes_to_simulate=120, step_size=5)
    print(f"Simulation abgeschlossen. {len(timeline)} Snapshots generiert.")
    if not timeline:
        pygame.quit()
        return

    layout = compute_room_layout(config["rooms"])

    slider_val = 0 # Index in der Timeline
    dragging = False

    # Map Offset berechnen (Zentrieren)
    center_x, center_y = SCREEN_W // 2, SCREEN_H // 2
    running = True
    while running:
        # Input
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = pygame.mouse.get_pos()
                # Slider Hitbox (Unten)
                if my > SCREEN_H - 60:
                    dragging = True
            elif event.type == pygame.MOUSEBUTTONUP:
                dragging = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging:
                    mx = event.pos[0]
                    # Map x to slider index
                    # Slider Area: 50 to Width-50
                    ratio = (mx - 50) / (SCREEN_W - 100)
                    ratio = max(0, min(1, ratio))
                    slider_val = int(ratio * (len(timeline) - 1))

        # Draw
        screen.fill(COL_BG)
        
        # A. MAP ZEICHNEN
        current_snap = timeline[slider_val]
        
        # Wir holen die Räume aus der Config (die ist statisch für die Map-Struktur)
        rooms = config['rooms']
        
        # Verbindungen zeichnen
        for r_id, room in rooms.items():
            px1, py1 = layout.get(r_id, (0, 0))
            x1 = center_x + px1
            y1 = center_y + py1
            
            for exit_dir, target_id in room.get('exits', {}).items():
                if target_id in rooms:
                    px2, py2 = layout.get(target_id, (0, 0))
                    x2 = center_x + px2
                    y2 = center_y + py2
                    pygame.draw.line(screen, COL_LINK, (x1, y1), (x2, y2), 2)

        # Räume & Inhalte zeichnen
        for r_id, room in rooms.items():
            px, py = layout.get(r_id, (0, 0))
            rx = center_x + px
            ry = center_y + py
            
            # Raum Node
            col = COL_NODE
            # Wenn Events in diesem Raum im aktuellen Tick aktiv sind, pulsieren
            room_data = current_snap["rooms"].get(r_id)
            if room_data and room_data["events"]:
                col = COL_EVENT
            
            pygame.draw.circle(screen, col, (rx, ry), 30)
            
            # Label
            lbl = font.render(room[ATTR_NAME], True, COL_TEXT)
            screen.blit(lbl, (rx - lbl.get_width()//2, ry - 45))
            
            # Inhalte aus Snapshot
            if room_data:
                # NPCs
                for i, npc_name in enumerate(room_data["npcs"]):
                    pygame.draw.circle(screen, COL_NPC, (rx - 10 + (i*10), ry), 8)
                    # Kürzel für NPC Name
                    short_name = npc_name[:2]
                    n_lbl = font.render(short_name, True, (0,0,0)) 
                    screen.blit(n_lbl, (rx - 10 + (i*10) - 3, ry - 5))
                
                # Events Text
                if room_data["events"]:
                    # Zeige Event-Namen unter dem Raum
                    y_off = 35
                    for ev_name in room_data["events"]:
                        ev_lbl = font.render(ev_name, True, COL_EVENT)
                        screen.blit(ev_lbl, (rx - ev_lbl.get_width()//2, ry + y_off))
                        y_off += 15

        # B. UI / SLIDER
        time_lbl = font.render(f"ZEIT: T+{current_snap['time']} min", True, COL_TEXT)
        screen.blit(time_lbl, (50, SCREEN_H - 80))
        
        # Slider Leiste
        pygame.draw.rect(screen, (50, 50, 50), (50, SCREEN_H - 40, SCREEN_W - 100, 10))
        # Slider Knopf
        slider_denominator = max(1, len(timeline) - 1)
        slider_x = 50 + (slider_val / slider_denominator) * (SCREEN_W - 100)
        pygame.draw.circle(screen, COL_ACCENT, (int(slider_x), SCREEN_H - 35), 10)

        # Legende
        legend = ["Gelb: NPC", "Rot: Event"]
        for i, l in enumerate(legend):
            t = font.render(l, True, COL_TEXT)
            screen.blit(t, (SCREEN_W - 150, 20 + i*20))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()

if __name__ == "__main__":
    run_viewer()
