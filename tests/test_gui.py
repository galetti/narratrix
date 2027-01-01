from __future__ import annotations

import ast
import copy
import os
from pathlib import Path
from typing import Any
import unittest
from unittest.mock import patch

from engine.access import get_exit_doors, is_directly_reachable
from engine.action_dispatcher import ActionDispatcher
from engine.analysis import generate_future_matrix, validate_quest_state_graph
from engine.constants import (
    FILTER_ROOM,
    LOC_INVENTORY,
    LOC_VOID,
    MATTER_LIQUID,
    STATE_BROKEN,
    STATE_SABOTAGED,
    TYPE_CONTAINER,
    TYPE_FIXTURE,
    TYPE_SURFACE,
)
from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.handlers.dialogue import DialogueHandler
from engine.handlers.exploration import ExplorationHandler
from engine.handlers.inventory import InventoryHandler
from engine.handlers.mechanics import MechanicsHandler
from engine.handlers.movement import MovementHandler
from engine.handlers.system import SystemHandler
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.resolver import Resolver
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader
from engine.strings import Texts
from engine.systems.acoustics import AcousticsSystem
from engine.systems.ai import Action, AISystem, Condition, Selector, Sequence
from engine.systems.llm_grounding import (
    build_prompts,
    build_world_context,
    preserves_core_facts,
    sanitize_reply,
)
import engine.theme as theme
from engine.ui import AssetLoader, RichTextRenderer, copy_to_clipboard, load_system_config

EP0: str = "data.modules.test_lab.chapters.sandbox.config"
EP0_ARRIVAL: str = "data.modules.deep_zero.chapters.ep0_arrival.config"
EP1: str = "data.modules.deep_zero.chapters.ep1_deep_zero.config"
EP2: str = "data.modules.deep_zero.chapters.ep2_habitat_sector.config"
EP3: str = "data.modules.deep_zero.chapters.ep3_reactor_core.config"
MAUPITI_EP1: str = "data.modules.maupiti.chapters.ep1_disappearance.config"
MAUPITI_EP1B: str = "data.modules.maupiti.chapters.ep1b_bamboo_heist.config"
MAUPITI_EP2: str = "data.modules.maupiti.chapters.ep2_night.config"
MAUPITI_EP3: str = "data.modules.maupiti.chapters.ep3_finale.config"


class GUIAndMinimapTests(unittest.TestCase):
    ep0: dict[str, Any]
    ep0_arrival: dict[str, Any]
    ep1: dict[str, Any]
    ep2: dict[str, Any]
    ep3: dict[str, Any]
    maupiti_ep1: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep0 = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep0_arrival = StoryLoader.load_chapter(EP0_ARRIVAL, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        ep2 = StoryLoader.load_chapter(EP2, raise_on_error=True)
        ep3 = StoryLoader.load_chapter(EP3, raise_on_error=True)
        maupiti_ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        assert (
            ep0 is not None
            and ep0_arrival is not None
            and ep1 is not None
            and ep2 is not None
            and ep3 is not None
            and maupiti_ep1 is not None
        )
        cls.ep0 = ep0
        cls.ep0_arrival = ep0_arrival
        cls.ep1 = ep1
        cls.ep2 = ep2
        cls.ep3 = ep3
        cls.maupiti_ep1 = maupiti_ep1

    def setUp(self) -> None:
        # Avoid loading Spacy's de_core_news_md model inside Pygame GUI/layout tests.
        patcher = patch("main_gui.PARSER_MODE", "RULE")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_ui_helpers_work_headless(self) -> None:
        class _DummyFont:
            def size(self, text: str) -> tuple[int, int]:
                return (len(text) * 8, 16)

        renderer = RichTextRenderer(_DummyFont(), (200, 200, 200))  # type: ignore[arg-type]
        wrapped = renderer.parse_and_wrap("Hallo <alert>Welt!</alert>", max_width=200)
        self.assertEqual(len(wrapped), 1)
        self.assertEqual([seg["text"] for seg in wrapped[0]], ["Hallo", " ", "Welt!"])
        self.assertEqual(wrapped[0][2]["color"], renderer.color_map["alert"])

        sys_conf = load_system_config()
        self.assertIn("game", sys_conf)
        self.assertIn("system", sys_conf)

    def test_scene_composites_npc_portraits_over_room_background(self) -> None:
        import pygame
        from main_gui import GameGUI

        game = GameState(self.ep0_arrival)
        snap = game.get_snapshot()
        self.assertEqual(snap.get("present_npc_imgs"), ["face_aris_calm"])

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                screen = pygame.display.set_mode((1200, 800))
                assets = AssetLoader(self.ep0_arrival["asset_dir"])

                for img_name in (
                    "face_aris_calm",
                    "face_val_calm",
                    "face_mira_warm",
                    "bot_rusty_green",
                    "bot_rusty_npu",
                ):
                    surf = assets.get_image(img_name)
                    self.assertIsNotNone(surf, f"Portrait '{img_name}' fehlt.")
                    assert surf is not None
                    self.assertEqual(surf.get_at((0, 0))[3], 0, f"'{img_name}' hat keinen transparenten Hintergrund.")

                gui = GameGUI.__new__(GameGUI)
                gui.screen = screen
                gui.assets = assets
                gui.cursor_blink = 0
                gui.font_header = pygame.font.SysFont(None, 24)
                gui.font_badge = pygame.font.SysFont(None, 18)
                gui.font_small = pygame.font.SysFont(None, 18)
                gui.font_med = pygame.font.SysFont(None, 20)
                gui.font_sensor = pygame.font.SysFont(None, 18)

                rect = pygame.Rect(0, 0, 1200, 260)

                # 1) Nur Raumhintergrund
                bg_only_snap = dict(snap)
                bg_only_snap["present_npc_imgs"] = []
                bg_only_snap["dialogue_active"] = False
                gui.draw_scene_area(rect, bg_only_snap, True)  # type: ignore[arg-type]
                bg_bytes = pygame.image.tobytes(screen, "RGBA")

                # 2) Außerhalb eines Dialogs wird KEIN NPC-Portrait eingeblendet (nur Raumhintergrund)
                npc_snap = dict(snap)
                npc_snap["dialogue_active"] = False
                gui.draw_scene_area(rect, npc_snap, True)  # type: ignore[arg-type]
                npc_bytes = pygame.image.tobytes(screen, "RGBA")
                self.assertEqual(bg_bytes, npc_bytes)

                # 3) Raumhintergrund + aktives Dialog-Portrait davor
                dlg_snap = dict(snap)
                dlg_snap["dialogue_active"] = True
                dlg_snap["dialogue_header"] = "DIALOG MIT DR. SATO"
                dlg_snap["dialogue_img"] = "face_aris_calm"
                gui.draw_scene_area(rect, dlg_snap, True)  # type: ignore[arg-type]
                dlg_bytes = pygame.image.tobytes(screen, "RGBA")
                self.assertNotEqual(bg_bytes, dlg_bytes)
            finally:
                pygame.quit()

    def test_minimap_fog_of_war_levels_and_deep_zero_config(self) -> None:
        from engine.ui.minimap import build_minimap_layout

        # Deep Zero aktiviert Minimap links neben der Grafik; Testlabor bleibt deaktiviert
        game_dz = GameState(self.ep0_arrival)
        snap0 = game_dz.get_snapshot()
        self.assertTrue(snap0.get("minimap_enabled"))
        self.assertEqual(snap0.get("minimap_position"), "left_of_graphic")
        self.assertEqual(set(snap0["minimap_data"]["rooms"].keys()), {"hangar_bay_4"})

        game_lab = GameState(self.ep0)
        self.assertFalse(game_lab.get_snapshot().get("minimap_enabled"))

        # Beim Laufen wird die Karte dynamisch aufgedeckt
        MovementHandler.handle(game_dz, ["east"])
        snap1 = game_dz.get_snapshot()
        self.assertEqual(
            set(snap1["minimap_data"]["rooms"].keys()), {"hangar_bay_4", "central_hub"}
        )
        layout_dz = build_minimap_layout(snap1["minimap_data"])
        self.assertEqual(layout_dz["nodes"]["hangar_bay_4"]["x"], 0)
        self.assertEqual(layout_dz["nodes"]["central_hub"]["x"], 1)
        self.assertEqual(layout_dz["available_levels"], [0])

        # Kletterbare Ebenen (Ep1 Leiter level=2) & up/down Ebenen (Testlabor lower_deck/upper_deck)
        game_ep1 = GameState(self.ep1)
        MovementHandler.handle(game_ep1, ["east"])
        MovementHandler.handle(game_ep1, ["east"])
        MovementHandler.handle(game_ep1, ["east"])
        layout_ep1 = build_minimap_layout(game_ep1.get_snapshot()["minimap_data"])
        self.assertIn(0, layout_ep1["available_levels"])
        self.assertIn(2, layout_ep1["available_levels"])

        MovementHandler.handle(game_lab, ["down"])
        layout_lab = build_minimap_layout(game_lab.get_snapshot()["minimap_data"])
        self.assertIn(-1, layout_lab["available_levels"])
        self.assertEqual(layout_lab["player_level"], -1)

    def test_gui_minimap_rendering_and_input_wrapping_scrolling(self) -> None:
        import pygame
        from main_gui import GameGUI

        game = GameState(self.ep0_arrival)
        MovementHandler.handle(game, ["east"])
        snap = game.get_snapshot()

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                screen = pygame.display.set_mode((1200, 800))
                assets = AssetLoader(self.ep0_arrival["asset_dir"])

                gui = GameGUI.__new__(GameGUI)
                gui.screen = screen
                gui.assets = assets
                gui.cursor_blink = 0
                gui.font_header = pygame.font.SysFont(None, 24)
                gui.font_badge = pygame.font.SysFont(None, 18)
                gui.font_small = pygame.font.SysFont(None, 18)
                gui.font_med = pygame.font.SysFont(None, 20)
                gui.font_sensor = pygame.font.SysFont(None, 18)
                gui.font_log = pygame.font.SysFont(None, 20)
                gui.minimap_level = 0
                gui._last_minimap_player_key = None
                gui._last_minimap_levels = [0]
                gui.minimap_minus_rect = pygame.Rect(0, 0, 0, 0)
                gui.minimap_plus_rect = pygame.Rect(0, 0, 0, 0)
                gui.user_text = ""
                gui.cursor_pos = 0
                gui.input_scroll_line = 0
                gui._last_input_height = 50

                scene_rect = pygame.Rect(0, 0, 1200, 260)
                gui.draw_scene_area(scene_rect, snap, True)

                # Minimap-Buttons liegen links vom Grafikfenster (x < 1200 - 360)
                self.assertGreater(gui.minimap_minus_rect.width, 0)
                self.assertGreater(gui.minimap_plus_rect.width, 0)
                self.assertLess(gui.minimap_plus_rect.right, 1200 - 360)

                # +/- Level-Umschaltung
                self.assertEqual(gui.step_minimap_level(1), 1)
                self.assertEqual(gui.step_minimap_level(-1), 0)
                self.assertEqual(gui.step_minimap_level(-1), -1)

                # Langes Eingabe-Textfeld: Umbruch, dynamische Höhe und automatisches Scrollen
                gui.user_text = ("Das ist ein sehr langer Eingabetext fuer das Eingabefeld " * 6).strip()
                gui.cursor_pos = len(gui.user_text)
                lines, cursor_line, _, input_h, _ = gui._compute_input_layout(600)
                self.assertGreater(len(lines), 4)
                self.assertEqual(cursor_line, len(lines) - 1)
                self.assertGreater(input_h, 50)

                input_rect = pygame.Rect(0, 800 - input_h, 600, input_h)
                gui.draw_input_area(input_rect, snap)
                self.assertGreater(gui.input_scroll_line, 0)
            finally:
                pygame.quit()

    def test_minimap_hover_tracks_node_rects_and_renders_tooltip(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=False)
                gui.game = GameState(self.maupiti_ep1, silent=True)
                snap = gui.game.get_snapshot()
                map_rect = pygame.Rect(10, 10, 180, 180)
                gui._draw_minimap(map_rect, snap)
                self.assertIn("jerome_cabin", gui._minimap_node_rects)

                target_rect = gui._minimap_node_rects["jerome_cabin"]
                with patch("pygame.mouse.get_pos", return_value=target_rect.center):
                    gui._draw_minimap(map_rect, snap)
            finally:
                pygame.quit()

    def test_scene_area_layout_respects_minimap_bounds_and_quest_hud_toggle(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=False)
                gui.game = GameState(self.maupiti_ep1, silent=True)
                snap = gui.game.get_snapshot()

                self.assertFalse(gui.show_quest_hud)
                scene_rect = pygame.Rect(0, 0, 1024, 210)
                gui.draw_scene_area(scene_rect, snap, has_image=True)

                minimap_left = min(r.left for r in gui._minimap_node_rects.values())
                self.assertLessEqual(gui.copy_btn_rect.right, minimap_left)

                # Sehr schmaler Bereich + aktiviertes Quest-HUD darf nicht überlaufen
                gui.show_quest_hud = True
                gui.draw_scene_area(pygame.Rect(0, 0, 520, 180), snap, has_image=True)

                truncated = gui._truncate_to_width(
                    gui.font_sensor,
                    "Sehr langer Text über das Verschwinden von Marie und den geheimen Brunnen",
                    90,
                )
                self.assertTrue(truncated.endswith("…"))
                self.assertLessEqual(gui.font_sensor.size(truncated)[0], 90)
            finally:
                pygame.quit()

    def test_minimap_outdoor_line_of_sight_and_noise_indicator(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from engine.constants import STATE_BROKEN
        from engine.schema import ConfigurationError, validate_game_config
        from engine.ui.minimap import build_minimap_layout
        from main_gui import GameGUI

        base_cfg: dict = {
            "meta": {"id": "minimap_los_test", "title": "LOS", "start_room": "room_a"},
            "minimap": True,
            "rooms": {
                "room_a": {
                    "id": "room_a",
                    "name": "Halle",
                    "desc": "Innenraum.",
                    "exits": {"east": "room_b", "north": "room_d"},
                    "visited": True,
                },
                "room_b": {
                    "id": "room_b",
                    "name": "Hof",
                    "desc": "Außenbereich.",
                    "outdoor": True,
                    "exits": {"west": "room_a", "east": "room_c"},
                    "visited": True,
                },
                "room_c": {
                    "id": "room_c",
                    "name": "Garten",
                    "desc": "Entfernter Außenbereich.",
                    "tags": ["outdoor"],
                    "exits": {"west": "room_b"},
                    "visited": True,
                },
                "room_d": {
                    "id": "room_d",
                    "name": "Lager",
                    "desc": "Hinter der Tür.",
                    "exits": {"south": "room_a"},
                    "visited": True,
                },
            },
            "objects": {
                "door_ad": {
                    "id": "door_ad",
                    "name": "Stahltür",
                    "desc": "Eine schwere Tür.",
                    "type": "door",
                    "location": "room_a",
                    "linked_exit": "north",
                    "is_open": False,
                }
            },
            "npcs": [
                {"id": "npc_b", "name": "Bob", "location": "room_b", "desc": "Bob."},
                {"id": "npc_c", "name": "Carol", "location": "room_c", "desc": "Carol."},
                {"id": "npc_d", "name": "Dan", "location": "room_d", "desc": "Dan."},
            ],
            "events": [
                {
                    "id": "noise_d",
                    "origin_id": "room_d",
                    "sound_msg": "Dumpfes Klopfen.",
                    "volume": 1.0,
                },
                {
                    "id": "noise_b",
                    "origin_id": "room_b",
                    "sound_msg": "Windrauschen.",
                    "volume": 1.0,
                },
            ],
            "quests": {},
        }

        # Schema-Validierung für 'outdoor'
        validate_game_config(base_cfg)
        bad_cfg = copy.deepcopy(base_cfg)
        bad_cfg["rooms"]["room_b"]["outdoor"] = "yes"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_cfg)

        game = GameState(base_cfg, silent=True)
        snap = game.get_snapshot()
        rooms_data = snap["minimap_data"]["rooms"]

        # Innen- vs. Außenraum
        self.assertFalse(rooms_data["room_a"]["outdoor"])
        self.assertTrue(rooms_data["room_b"]["outdoor"])
        self.assertTrue(rooms_data["room_c"]["outdoor"])
        self.assertFalse(rooms_data["room_d"]["outdoor"])

        # Sichtlinie: B (offen angrenzend) sichtbar, C (2 Räume weg) & D (geschlossene Tür) nicht sichtbar
        self.assertTrue(rooms_data["room_b"]["has_npc"])
        self.assertFalse(rooms_data["room_c"]["has_npc"])
        self.assertFalse(rooms_data["room_d"]["has_npc"])

        # Geräusch-Symbol: nur auf nicht einsehbarem Raum D, nicht auf einsehbarem Raum B
        self.assertTrue(rooms_data["room_d"]["has_noise"])
        self.assertFalse(rooms_data["room_b"]["has_noise"])

        # Tür öffnen -> D wird einsehbar: NPC sichtbar, Geräusch-Symbol entfällt
        game.objects["door_ad"]["is_open"] = True
        rooms_open = game.get_snapshot()["minimap_data"]["rooms"]
        self.assertTrue(rooms_open["room_d"]["has_npc"])
        self.assertFalse(rooms_open["room_d"]["has_noise"])

        # Tür wieder schließen & zerstören -> ebenfalls freier Blick
        game.objects["door_ad"]["is_open"] = False
        game.objects["door_ad"]["state"] = STATE_BROKEN
        rooms_broken = game.get_snapshot()["minimap_data"]["rooms"]
        self.assertTrue(rooms_broken["room_d"]["has_npc"])
        self.assertFalse(rooms_broken["room_d"]["has_noise"])

        # Geschlossene Tür + schalldichte Tür -> kein Geräusch-Symbol
        game.objects["door_ad"]["state"] = "intact"
        game.objects["door_ad"]["acoustic_damping"] = 0.0
        rooms_muted = game.get_snapshot()["minimap_data"]["rooms"]
        self.assertFalse(rooms_muted["room_d"]["has_noise"])

        # Layout & Headless-GUI-Rendering inkl. Outdoor-Farbunterschied & Geräuschsymbol
        game.objects["door_ad"].pop("acoustic_damping", None)
        snap_render = game.get_snapshot()
        layout = build_minimap_layout(snap_render["minimap_data"])
        self.assertTrue(layout["nodes"]["room_b"]["outdoor"])
        self.assertTrue(layout["nodes"]["room_d"]["has_noise"])

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                pygame.display.set_mode((800, 600))
                gui = GameGUI(show_start_menu=False)
                gui.game = game
                map_rect = pygame.Rect(10, 10, 220, 180)
                gui._draw_minimap(map_rect, snap_render)
                b_rect = gui._minimap_node_rects["room_b"]
                d_rect = gui._minimap_node_rects["room_d"]
                self.assertNotEqual(
                    gui.screen.get_at(b_rect.center)[:3],
                    gui.screen.get_at(d_rect.center)[:3],
                )
            finally:
                pygame.quit()

    def test_cinematic_mode_layout_split_and_rendering(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from main_gui import GameGUI, parse_cli_args

        self.assertEqual(parse_cli_args(["--ui-mode", "cinematic"]).ui_mode, "cinematic")
        self.assertTrue(parse_cli_args(["--cinematic"]).cinematic)

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=False, ui_mode="cinematic")
                gui.game = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
                snap = gui.game.get_snapshot()

                rects = gui.compute_layout_rects(1024, 768, snap, has_image=True)
                self.assertIsNotNone(rects["media"])
                self.assertEqual(rects["scene"].width, 512)
                self.assertEqual(rects["log"].width, 512)
                self.assertEqual(rects["input"].width, 512)
                self.assertEqual(rects["media"].x, 512)
                self.assertEqual(rects["media"].width, 512)

                gui.draw()
                self.assertEqual(gui._last_input_rect, rects["input"])
                self.assertIsNone(
                    gui._get_row_index_at_y(rects["log"].centery, rects["media"].centerx)
                )
                gui.draw_loading_spinner(1024, 768, snap)

                # Auch mit deaktivierter Minimap im Cinematic Mode sauber rendern
                gui.game.config["minimap"] = {"enabled": False, "position": "left_of_graphic"}
                gui.draw()
            finally:
                pygame.quit()

    def test_theme_presets_and_customization(self) -> None:
        self.addCleanup(theme.set_active_theme, "default")
        # 1. Preset "cyan"
        cyan_theme = theme.set_active_theme("cyan")
        self.assertEqual(cyan_theme["name"], "cyan")
        self.assertEqual(theme.COLOR_ACCENT, (0, 215, 255))

        # 2. Preset "crimson" mit Farb-Override
        custom = theme.set_active_theme(
            {"preset": "crimson", "color_accent": [255, 140, 20]}
        )
        self.assertEqual(custom["name"], "crimson")
        self.assertEqual(theme.COLOR_ACCENT, (255, 140, 20))

        # 3. Hex-Farben Unterstützung
        hex_theme = theme.set_active_theme({"accent": "#00ff88"})
        self.assertEqual(hex_theme["color_accent"], (0, 255, 136))

    def test_clipboard_copy_mechanism(self) -> None:
        # Leerer String ist immer erfolgreich
        self.assertTrue(copy_to_clipboard(""))
        # Nicht-leerer String funktioniert über Plattform-Fallback (gemockt, ohne OS-Clipboard zu überschreiben)
        with patch("engine.ui.config.sys.platform", "linux"), patch.dict(
            "os.environ", {"WAYLAND_DISPLAY": ""}, clear=False
        ), patch("engine.ui.config.subprocess.run") as mock_run:
            mock_run.return_value.returncode = 0
            result = copy_to_clipboard("Narratrix Modulares Testen")
        self.assertTrue(result)
        mock_run.assert_called_once()

    def test_game_snapshot_exits_and_quest_info(self) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert config is not None
        game = GameState(config, silent=True)
        game.quests.start_quest("core_calibration")
        snap = game.get_snapshot()

        # Ausgänge müssen im Snapshot enthalten sein
        self.assertIn("exits", snap)
        self.assertIn("north", snap["exits"])
        self.assertIn("west", snap["exits"])

        # Aktive Quest Info muss enthalten sein
        self.assertIn("active_quest_info", snap)
        self.assertIn("Operation Resonanz-Kern", str(snap["active_quest_info"]))

    def test_headless_game_gui_lifecycle_and_selection(self) -> None:
        import pygame
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}), patch(
            "main_gui.copy_to_clipboard", return_value=True
        ):
            pygame.init()
            try:
                gui = GameGUI(show_start_menu=False)
                # 1. Render-Zyklus ohne Fehler
                gui.draw()

                # 2. Kopieren ohne Auswahl -> sauberes Log
                gui.copy_selection_or_log()
                self.assertEqual(gui.toast_msg, "✓ In Zwischenablage kopiert")

                # 3. Textauswahl im Log
                gui.all_render_rows = [
                    [{"text": "Zeile A", "raw": "Zeile A"}],
                    [{"text": "Zeile B", "raw": "Zeile B"}],
                    [{"text": "Zeile C", "raw": "Zeile C"}],
                ]
                gui.selection_start_idx = 0
                gui.selection_end_idx = 1
                gui.copy_selection_or_log()
                self.assertEqual(gui.toast_msg, "✓ In Zwischenablage kopiert")
            finally:
                pygame.quit()

    def test_llm_bridge_list_available_models(self) -> None:
        from types import SimpleNamespace
        from engine.llm_bridge import LLMBridge

        # 1. OpenAI-kompatibles /v1/models
        fake_ok = SimpleNamespace(
            ok=True,
            json=lambda: {"data": [{"id": "gemma4:12b"}, {"id": "llama3.1:8b"}]},
        )
        with patch("engine.llm_bridge.requests.get", return_value=fake_ok):
            active, models = LLMBridge.list_available_models(
                "http://127.0.0.1:11434/v1/chat/completions"
            )
        self.assertTrue(active)
        self.assertEqual(models, ["gemma4:12b", "llama3.1:8b"])

        # 2. Fallback auf Ollama /api/tags
        fake_404 = SimpleNamespace(ok=False)
        fake_tags = SimpleNamespace(
            ok=True,
            json=lambda: {"models": [{"name": "mistral:7b"}, {"name": "gemma4:12b"}]},
        )
        with patch("engine.llm_bridge.requests.get", side_effect=[fake_404, fake_tags]):
            active, models = LLMBridge.list_available_models(
                "http://127.0.0.1:11434/v1/chat/completions"
            )
        self.assertTrue(active)
        self.assertEqual(models, ["mistral:7b", "gemma4:12b"])

        # 3. Server nicht erreichbar
        import requests as req_lib

        with patch(
            "engine.llm_bridge.requests.get",
            side_effect=req_lib.exceptions.ConnectionError("refused"),
        ):
            active, models = LLMBridge.list_available_models(
                "http://127.0.0.1:11434/v1/chat/completions"
            )
        self.assertFalse(active)
        self.assertEqual(models, [])

    def test_headless_start_menu_modes_and_save_loading(self) -> None:
        import json
        import tempfile
        import pygame
        from engine.handlers.system import SystemHandler
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                # 1. Startmenü-Rendering & Normaler Modus
                gui = GameGUI(show_start_menu=True)
                self.assertEqual(gui.menu_state, "main")
                gui.draw()
                gui._trigger_menu_action("mode_normal")
                self.assertIsNone(gui.menu_state)
                self.assertFalse(gui.game.config["use_llm_dialogue"])

                # 2. KI-Modus: Ollama-Ergebnis anwenden, Modell wählen & starten
                gui_ai = GameGUI(show_start_menu=True)
                gui_ai._apply_ollama_check_result(True, ["llama3.1:8b", "gemma4:12b"])
                self.assertEqual(gui_ai.menu_state, "ai_setup")
                self.assertTrue(gui_ai.ollama_active)
                gui_ai.draw()
                gui_ai._trigger_menu_action("model:0")
                gui_ai._trigger_menu_action("ai_start")
                self.assertIsNone(gui_ai.menu_state)
                self.assertTrue(gui_ai.game.config["use_llm_dialogue"])
                self.assertEqual(gui_ai.game.config["llm_model"], "llama3.1:8b")

                # 3. Spiel laden über Startmenü
                with tempfile.TemporaryDirectory() as tmp_dir:
                    save_path = os.path.join(tmp_dir, "slot1.json")
                    gui.game.time = 42
                    with open(save_path, "w", encoding="utf-8") as f:
                        json.dump(gui.game.serialize_state(), f)

                    saves = SystemHandler.list_saves(save_dir=tmp_dir)
                    self.assertEqual(len(saves), 1)
                    self.assertEqual(saves[0]["filename"], "slot1.json")

                    gui_load = GameGUI(show_start_menu=True)
                    gui_load.save_list = saves
                    gui_load.menu_state = "load_game"
                    gui_load.draw()
                    gui_load._trigger_menu_action("load_selected")
                    self.assertIsNone(gui_load.menu_state)
                    self.assertEqual(gui_load.game.time, 42)
            finally:
                pygame.quit()

    def test_clipboard_platform_commands_mocked(self) -> None:
        import subprocess

        fake_ok = subprocess.CompletedProcess(args=[], returncode=0)

        with patch("engine.ui.config.sys.platform", "win32"), patch(
            "engine.ui.config.subprocess.run", return_value=fake_ok
        ) as mock_run:
            self.assertTrue(copy_to_clipboard("ÄÖÜß"))
            kwargs = mock_run.call_args.kwargs
            self.assertEqual(kwargs["input"], "ÄÖÜß".encode("utf-16"))
            self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)
            self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)

        with patch("engine.ui.config.sys.platform", "linux"), patch.dict(
            os.environ, {}, clear=True
        ), patch("engine.ui.config.subprocess.run", return_value=fake_ok) as mock_run:
            self.assertTrue(copy_to_clipboard("Linux"))
            self.assertEqual(mock_run.call_args.args[0], ["xclip", "-selection", "clipboard"])
            self.assertEqual(mock_run.call_args.kwargs["stdout"], subprocess.DEVNULL)

        with patch("engine.ui.config.sys.platform", "darwin"), patch(
            "engine.ui.config.subprocess.run", return_value=fake_ok
        ) as mock_run:
            self.assertTrue(copy_to_clipboard("Mac"))
            self.assertEqual(mock_run.call_args.args[0], ["pbcopy"])

    def test_gui_ollama_probe_cancel_and_session_token(self) -> None:
        import pygame
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=True)
                gui.menu_state = "ai_checking"
                probe_id = gui._ollama_probe_id
                gui._trigger_menu_action("back")
                self.assertEqual(gui.menu_state, "main")

                # Stale probe result must be ignored
                gui.ollama_check_queue.put((probe_id, True, ["gemma4:12b"]))
                gui.update()
                self.assertEqual(gui.menu_state, "main")

                # Stale session DONE token must not clear is_processing
                gui.load_game_chapter(EP0, run_initial_look=False)
                gui.is_processing = True
                gui.result_queue.put((gui._session_id - 1, "DONE"))
                gui.handle_events()
                self.assertTrue(gui.is_processing)

                gui.result_queue.put((gui._session_id, "DONE"))
                gui.handle_events()
                self.assertFalse(gui.is_processing)
            finally:
                pygame.quit()

    def test_rich_text_preserves_tag_punctuation_unknown_tags_and_long_words(self) -> None:
        import pygame
        from engine.ui import RichTextRenderer

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                font = pygame.font.SysFont("Arial", 16)
                renderer = RichTextRenderer(font, (255, 255, 255))
                rows = renderer.parse_and_wrap("Wort (<accent>Test</accent>) <Enter>", 400)
                rendered = "".join(seg["raw"] for row in rows for seg in row)
                self.assertEqual(rendered, "Wort (Test) <Enter>")

                long_rows = renderer.parse_and_wrap("A" * 80, 60)
                self.assertGreater(len(long_rows), 1)
                self.assertTrue(all(len(row) > 0 for row in long_rows))
            finally:
                pygame.quit()

    def test_theme_color_panel_alias_and_blink_speed_clamp(self) -> None:
        theme.set_active_theme(
            {
                "color_panel_bg": "#112233",
                "color_accent": "#GGGGGG",
                "cursor_blink_speed": 0,
            }
        )
        self.assertEqual(theme.COLOR_PANEL_BG, (0x11, 0x22, 0x33))
        self.assertEqual(theme.COLOR_ACCENT, theme.DEFAULT_THEME["color_accent"])
        self.assertGreaterEqual(theme.CURSOR_BLINK_SPEED, 1)
        theme.set_active_theme("default")

    def test_asset_loader_read_only_and_extension_support(self) -> None:
        import tempfile
        from pathlib import Path
        from engine.ui import AssetLoader

        with tempfile.TemporaryDirectory() as tmp_dir:
            non_existent = Path(tmp_dir) / "missing_assets_dir"
            loader = AssetLoader(non_existent)
            self.assertFalse(non_existent.exists())

            existing_dir = Path(tmp_dir) / "real_assets"
            existing_dir.mkdir()
            img_file = existing_dir / "sample.png"
            img_file.write_bytes(b"")
            loader.set_base_dir(existing_dir)
            self.assertEqual(loader._find_image_path("sample.png"), img_file)
            self.assertEqual(loader._find_image_path("sample"), img_file)

    def test_theme_dataclass_snapshot_is_immutable(self) -> None:
        from dataclasses import FrozenInstanceError

        theme.set_active_theme("crimson")
        snap = theme.get_active_theme()
        self.assertEqual(snap.name, "crimson")
        self.assertEqual(snap.color_bg, theme.COLOR_BG)
        with self.assertRaises(FrozenInstanceError):
            snap.name = "mutated"  # type: ignore[misc]
        theme.set_active_theme("default")

    def test_gui_renders_inventory_table_in_classic_and_cinematic_without_wrapping(self) -> None:
        import pygame
        from main_gui import GameGUI

        cfg = copy.deepcopy(self.ep0)
        cfg["objects"]["flask"] = {
            "id": "flask",
            "name": "Sehr lange Sicherheits-Taschenlampe",
            "aliases": ["taschenlampe"],
            "location": "central_hub",
            "type": "item",
            "weight": 0.67,
            "light_source": True,
            "lit": True,
            "fuel": 12,
        }
        game = GameState(validate_game_config(cfg))
        parser = RuleBasedParser(game)
        parser.parse("nimm sicherheits-taschenlampe")
        parser.parse("wiege sicherheits-taschenlampe")
        parser.parse("inventar")

        snap = game.get_snapshot()
        inv_table = snap["inventory_table"]
        self.assertFalse(inv_table["empty"])
        expected_table_rows = 3 + len(inv_table["rows"])  # title + header + divider + items

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                screen = pygame.display.set_mode((1200, 800))
                gui = GameGUI.__new__(GameGUI)
                gui.screen = screen
                gui.font_log = pygame.font.SysFont("Consolas", 16)
                gui.font_sensor = pygame.font.SysFont("Consolas", 13)
                gui.renderer = RichTextRenderer(gui.font_log, theme.COLOR_TEXT)
                gui.line_height = 22
                gui.scroll_offset = 0.0
                gui.selection_start_idx = None
                gui.selection_end_idx = None
                gui.rendered_line_rects = []
                gui.all_render_rows = []
                gui._log_pane_rect = pygame.Rect(0, 0, 0, 0)
                gui._log_wrap_cache = None

                # Keep only the inventory log entry so row counts measure table rendering directly
                inv_only_snap = dict(snap)
                inv_only_snap["logs"] = [entry for entry in snap["logs"] if "table" in entry][-1:]
                self.assertEqual(len(inv_only_snap["logs"]), 1)

                # Classic wide log pane
                classic_rect = pygame.Rect(0, 260, 1200, 480)
                gui.draw_log_area(classic_rect, inv_only_snap)  # type: ignore[arg-type]
                self.assertEqual(len(gui.all_render_rows), expected_table_rows)

                # Cinematic narrow 50% log pane: must not wrap table rows into extra lines
                gui._log_wrap_cache = None
                cinematic_rect = pygame.Rect(0, 152, 600, 588)
                gui.draw_log_area(cinematic_rect, inv_only_snap)  # type: ignore[arg-type]
                self.assertEqual(len(gui.all_render_rows), expected_table_rows)
                self.assertEqual(len(gui.rendered_line_rects), expected_table_rows)
                raw_joined = "\n".join(raw for _, _, raw in gui.rendered_line_rects)
                self.assertIn("Sehr lange Sicherheits-Taschenlampe", raw_joined)
            finally:
                pygame.quit()

    def test_gui_affordances_bar_layout_clicks_and_toggle(self) -> None:
        import pygame
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=False, ui_mode="classic")
                if gui.is_processing:
                    gui.result_queue.get(timeout=5)
                    gui.handle_events()
                    gui.is_processing = False
                gui.game = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
                gui.show_affordances = True

                # 1. Classic layout places affordances strictly between log and input
                gui.draw()
                snap = gui.game.get_snapshot()
                rects_classic = gui.compute_layout_rects(1024, 768, snap, has_image=True)
                aff_rect = rects_classic.get("affordances")
                log_rect = rects_classic["log"]
                inp_rect = rects_classic["input"]
                assert aff_rect is not None and log_rect is not None and inp_rect is not None
                self.assertEqual(aff_rect.width, 1024)
                self.assertEqual(aff_rect.top, log_rect.bottom)
                self.assertEqual(aff_rect.bottom, inp_rect.top)
                self.assertGreater(len(gui._affordance_chip_rects), 0)
                for c_rect, _ in gui._affordance_chip_rects:
                    self.assertTrue(aff_rect.contains(c_rect))

                # 2. Left-click triggers parser command; right-click inserts insert_text into input
                first_rect, first_chip = gui._affordance_chip_rects[0]
                with patch.object(gui, "submit_command") as mock_submit:
                    gui._trigger_affordance_chip(first_chip, insert_only=False)
                    mock_submit.assert_called_once_with(first_chip["command"])

                # Simulate pygame mouse events (left-click & right-click) via handle_events
                target_rect, target_chip = gui._affordance_chip_rects[0]
                gui.user_text = ""
                gui.cursor_pos = 0
                right_evt = pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, {"button": 3, "pos": target_rect.center}
                )
                pygame.event.post(right_evt)
                gui.handle_events()
                self.assertIn(
                    str(target_chip.get("insert_text") or target_chip["command"]),
                    gui.user_text,
                )

                left_evt = pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": first_rect.center}
                )
                with patch.object(gui, "submit_command") as mock_submit:
                    pygame.event.post(left_evt)
                    gui.handle_events()
                    mock_submit.assert_called_once_with(first_chip["command"])

                # 3. Cinematic mode aligns affordances bar width to left split pane (512px)
                gui.ui_mode_override = "cinematic"
                gui.draw()
                rects_cin = gui.compute_layout_rects(1024, 768, snap, has_image=True)
                cin_aff = rects_cin.get("affordances")
                cin_media = rects_cin.get("media")
                assert cin_aff is not None and cin_media is not None
                self.assertEqual(cin_aff.width, 512)
                for c_rect, _ in gui._affordance_chip_rects:
                    self.assertTrue(cin_aff.contains(c_rect))
                    self.assertFalse(c_rect.colliderect(cin_media))

                # 4. F3 toggles affordances visibility off cleanly
                f3_evt = pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_F3})
                pygame.event.post(f3_evt)
                gui.handle_events()
                self.assertFalse(gui.show_affordances)
                rects_off = gui.compute_layout_rects(1024, 768, snap, has_image=True)
                self.assertIsNone(rects_off.get("affordances"))
                gui.draw()
                self.assertEqual(gui._affordance_chip_rects, [])
            finally:
                pygame.quit()


if __name__ == "__main__":
    unittest.main()
