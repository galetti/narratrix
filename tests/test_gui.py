# tests/test_gui.py
from __future__ import annotations

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import engine.theme as theme
from engine.game_state import GameState
from engine.handlers.movement import MovementHandler
from engine.story_loader import StoryLoader
from engine.ui import AssetLoader, copy_to_clipboard, load_system_config

EP0: str = "data.modules.test_lab.chapters.sandbox.config"
EP0_ARRIVAL: str = "data.modules.deep_zero.chapters.ep0_arrival.config"
EP1: str = "data.modules.deep_zero.chapters.ep1_deep_zero.config"
EP2: str = "data.modules.deep_zero.chapters.ep2_habitat_sector.config"
EP3: str = "data.modules.deep_zero.chapters.ep3_reactor_core.config"


class GUIAndMinimapTests(unittest.TestCase):
    ep0: dict[str, Any]
    ep0_arrival: dict[str, Any]
    ep1: dict[str, Any]
    ep2: dict[str, Any]
    ep3: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep0 = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep0_arrival = StoryLoader.load_chapter(EP0_ARRIVAL, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        ep2 = StoryLoader.load_chapter(EP2, raise_on_error=True)
        ep3 = StoryLoader.load_chapter(EP3, raise_on_error=True)
        assert (
            ep0 is not None
            and ep0_arrival is not None
            and ep1 is not None
            and ep2 is not None
            and ep3 is not None
        )
        cls.ep0 = ep0
        cls.ep0_arrival = ep0_arrival
        cls.ep1 = ep1
        cls.ep2 = ep2
        cls.ep3 = ep3

    def test_ui_helpers_work_headless(self) -> None:
        sys_conf = load_system_config()
        self.assertIn("game", sys_conf)
        self.assertIn("system", sys_conf)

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

    def test_minimap_outdoor_line_of_sight_and_noise_indicator(self) -> None:
        from engine.constants import STATE_BROKEN
        from engine.schema import ConfigurationError, validate_game_config
        from engine.ui.minimap import build_minimap_layout

        base_cfg: dict[str, Any] = {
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

        # Layout-Flags inkl. Outdoor & Geräuschsymbol
        game.objects["door_ad"].pop("acoustic_damping", None)
        snap_render = game.get_snapshot()
        layout = build_minimap_layout(snap_render["minimap_data"])
        self.assertTrue(layout["nodes"]["room_b"]["outdoor"])
        self.assertTrue(layout["nodes"]["room_d"]["has_noise"])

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
        self.assertTrue(copy_to_clipboard(""))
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

        self.assertIn("exits", snap)
        self.assertIn("north", snap["exits"])
        self.assertIn("west", snap["exits"])
        self.assertIn("active_quest_info", snap)
        self.assertIn("Operation Resonanz-Kern", str(snap["active_quest_info"]))

    def test_llm_bridge_list_available_models(self) -> None:
        from types import SimpleNamespace
        from engine.llm_bridge import LLMBridge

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

    def test_theme_color_panel_alias_and_blink_speed_clamp(self) -> None:
        self.addCleanup(theme.set_active_theme, "default")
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

    def test_asset_loader_read_only_and_extension_support(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            non_existent = Path(tmp_dir) / "missing_assets_dir"
            loader = AssetLoader(non_existent)
            self.assertFalse(non_existent.exists())

            existing_dir = Path(tmp_dir) / "real_assets"
            existing_dir.mkdir()
            png_file = existing_dir / "sample.png"
            png_file.write_bytes(b"")
            webp_file = existing_dir / "portrait.webp"
            webp_file.write_bytes(b"")
            loader.set_base_dir(existing_dir)
            self.assertEqual(loader._find_image_path("sample.png"), png_file)
            self.assertEqual(loader._find_image_path("sample"), png_file)
            self.assertEqual(loader._find_image_path("portrait"), webp_file)
            self.assertEqual(loader._find_image_path("portrait.webp"), webp_file)

    def test_theme_dataclass_snapshot_is_immutable(self) -> None:
        from dataclasses import FrozenInstanceError

        self.addCleanup(theme.set_active_theme, "default")
        theme.set_active_theme("crimson")
        snap = theme.get_active_theme()
        self.assertEqual(snap.name, "crimson")
        self.assertEqual(snap.color_bg, theme.COLOR_BG)
        with self.assertRaises(FrozenInstanceError):
            snap.name = "mutated"  # type: ignore[misc]

    def test_main_gui_launcher_forwards_to_web_bridge_and_cli(self) -> None:
        import main_gui

        fake_web_main = MagicMock(return_value=0)
        with patch("tools.web_bridge.main", fake_web_main):
            with self.assertRaises(SystemExit) as cm:
                main_gui.main(["--module", "maupiti", "--cinematic", "--port", "9001"])
            self.assertEqual(cm.exception.code, 0)
        forwarded = fake_web_main.call_args.args[0]
        self.assertIn("--open", forwarded)
        self.assertIn("--module", forwarded)
        self.assertIn("maupiti", forwarded)
        self.assertIn("--ui-mode", forwarded)
        self.assertIn("cinematic", forwarded)
        self.assertIn("9001", forwarded)

        fake_web_main.reset_mock()
        with patch("tools.web_bridge.main", fake_web_main):
            with self.assertRaises(SystemExit) as cm2:
                main_gui.main(["--no-open", "--no-llm"])
            self.assertEqual(cm2.exception.code, 0)
        forwarded2 = fake_web_main.call_args.args[0]
        self.assertNotIn("--open", forwarded2)
        self.assertIn("--no-llm", forwarded2)

        fake_cli_main = MagicMock(return_value=0)
        with patch("tools.cli_debug.main", fake_cli_main):
            with self.assertRaises(SystemExit) as cm3:
                main_gui.main(["--cli", "--module", "deep_zero"])
            self.assertEqual(cm3.exception.code, 0)
        self.assertEqual(fake_cli_main.call_args.args[0], ["--module", "deep_zero"])


if __name__ == "__main__":
    unittest.main()
