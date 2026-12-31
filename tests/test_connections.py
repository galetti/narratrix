from __future__ import annotations

import copy
import os
from typing import Any
import unittest
from unittest.mock import patch

from engine.constants import LOC_INVENTORY, TYPE_CONTAINER, TYPE_FIXTURE, TYPE_ITEM, TYPE_SCENERY
from engine.game_state import GameState
from engine.parser.rule_based import RuleBasedParser
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader
from engine.systems.llm_grounding import build_world_context
from engine.ui.minimap import build_minimap_layout


def _make_connections_config() -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "meta": {
            "title": "Connections Test",
            "start_room": "courtyard",
        },
        "settings": {"language": "de"},
        "minimap": True,
        "language": "de",
        "vocabulary": StoryLoader._get_default_vocabulary(),
        "rooms": {
            "courtyard": {
                "id": "courtyard",
                "name": "Innenhof",
                "desc": "Ein gepflasterter Innenhof.",
                "outdoor": True,
                "visited": True,
                "exits": {"east": "corridor"},
            },
            "corridor": {
                "id": "corridor",
                "name": "Flur",
                "desc": "Ein langer Flur.",
                "visited": True,
                "exits": {"west": "courtyard"},
            },
            "cellar": {
                "id": "cellar",
                "name": "Keller",
                "desc": "Ein kühler Kellerraum.",
                "visited": True,
                "exits": {},
            },
            "dark_vault": {
                "id": "dark_vault",
                "name": "Dunkler Tresor",
                "desc": "Ein enger Tresorraum.",
                "dark": True,
                "dark_desc": "Im Tresorraum herrscht tiefe Finsternis.",
                "visited": True,
                "exits": {"west": "corridor"},
            },
            "hidden_study": {
                "id": "hidden_study",
                "name": "Arbeitszimmer",
                "desc": "Ein geheimes Arbeitszimmer.",
                "visited": True,
                "exits": {},
            },
        },
        "objects": {
            "cellar_window": {
                "id": "cellar_window",
                "name": "Kellerfenster",
                "aliases": ["fenster", "kellerfenster"],
                "desc": "Ein niedriges Kellerfenster aus Glas.",
                "location": "courtyard",
                "type": TYPE_FIXTURE,
                "connects_to": "cellar",
                "two_way": True,
                "direction": "south",
                "transparent": True,
                "openable": True,
                "is_open": False,
                "passable": False,
                "broken_passable": True,
                "fragile": True,
                "sight": "clear",
                "light_spill": "full",
                "acoustic_closed": 0.25,
                "acoustic_open": 0.9,
                "pass_items": True,
                "max_pass_weight": 1.0,
                "on_peek": [{"type": "learn", "fact": "peeked_cellar"}],
            },
            "peephole": {
                "id": "peephole",
                "name": "Spionloch",
                "aliases": ["loch", "spionloch"],
                "desc": "Ein winziges Loch in der Vertäfelung.",
                "location": "corridor",
                "type": TYPE_SCENERY,
                "connects_to": "hidden_study",
                "two_way": False,
                "sight": "peek",
                "passable": False,
                "pass_items": False,
            },
            "vault_shutter": {
                "id": "vault_shutter",
                "name": "Sichtklappe",
                "aliases": ["klappe", "sichtklappe"],
                "desc": "Eine schwere Eisenklappe in der Wand.",
                "location": "corridor",
                "type": TYPE_FIXTURE,
                "connects_to": "dark_vault",
                "two_way": True,
                "openable": True,
                "is_open": False,
                "transparent": False,
                "sight": "peek",
                "light_spill": "full",
                "view_blocked_msg": "Die Sichtklappe ist fest geschlossen.",
            },
            "cellar_desk": {
                "id": "cellar_desk",
                "name": "Werkbank",
                "aliases": ["werkbank"],
                "desc": "Eine alte Werkbank.",
                "location": "cellar",
                "type": TYPE_FIXTURE,
            },
            "study_ledger": {
                "id": "study_ledger",
                "name": "Geheimakte",
                "aliases": ["akte", "geheimakte"],
                "desc": "Eine dicke Akte.",
                "location": "hidden_study",
                "type": TYPE_ITEM,
                "weight": 0.5,
            },
            "vault_beacon": {
                "id": "vault_beacon",
                "name": "Notlicht",
                "aliases": ["notlicht"],
                "desc": "Eine schwach glimmende Diode.",
                "location": "dark_vault",
                "type": TYPE_FIXTURE,
                "visible_in_dark": True,
            },
            "small_key": {
                "id": "small_key",
                "name": "Messingschlüssel",
                "aliases": ["schlüssel", "schluessel", "messingschlüssel"],
                "desc": "Ein kleiner Messingschlüssel.",
                "location": LOC_INVENTORY,
                "type": TYPE_ITEM,
                "weight": 0.2,
            },
            "heavy_anvil": {
                "id": "heavy_anvil",
                "name": "Eisenamboss",
                "aliases": ["amboss", "eisenamboss"],
                "desc": "Ein massiver Amboss.",
                "location": LOC_INVENTORY,
                "type": TYPE_ITEM,
                "weight": 25.0,
            },
            "hiding_closet": {
                "id": "hiding_closet",
                "name": "Besenschrank",
                "aliases": ["schrank", "besenschrank"],
                "desc": "Ein schmaler Schrank.",
                "location": "courtyard",
                "type": TYPE_CONTAINER,
                "is_open": True,
                "weight": 150.0,
            },
        },
        "npcs": [
            {
                "id": "cellar_guard",
                "name": "Wachmann",
                "aliases": ["wachmann"],
                "desc": "Ein aufmerksamer Wachmann.",
                "location": "cellar",
                "behavior_id": "guard",
                "personality": "Vigilant guard.",
                "state": "default",
                "dialogue": {"default": {"greet": "Stehen bleiben!"}},
            },
            {
                "id": "study_scholar",
                "name": "Gelehrter",
                "aliases": ["gelehrter"],
                "desc": "Ein Gelehrter mit Brille.",
                "location": "hidden_study",
                "personality": "Quiet scholar.",
                "state": "default",
                "dialogue": {"default": {"greet": "Hm?"}},
            },
        ],
        "events": [
            {
                "id": "cellar_clanking",
                "trigger": "manual",
                "origin_id": "cellar",
                "sound_msg": "Metallisches Klirren.",
                "volume": 1.0,
                "triggered": True,
            }
        ],
        "narrative_matrix": [],
        "quests": {},
        "narrative_trees": {},
    }
    return validate_game_config(cfg)


class ConnectionSystemTests(unittest.TestCase):
    def test_peek_one_way_two_way_and_remote_view_isolation(self) -> None:
        game = GameState(_make_connections_config(), silent=False)
        parser = RuleBasedParser(game)

        # Look through closed transparent window from courtyard -> sees live cellar + NPC + fires on_peek
        start = len(game.logs)
        parser.parse("schaue durch kellerfenster")
        out = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("Keller", out)
        self.assertIn("kühler Kellerraum", out)
        self.assertIn("Werkbank", out)
        self.assertIn("Wachmann", out)
        self.assertIn("peeked_cellar", game.knowledge)

        # Cannot walk through intact window (passable: False) or take items from the far room
        start = len(game.logs)
        parser.parse("gehe durch kellerfenster")
        self.assertEqual(game.location, "courtyard")
        self.assertIn("nicht hindurchgehen", "\n".join(e["text"] for e in game.logs[start:]).lower())

        start = len(game.logs)
        parser.parse("nimm werkbank")
        self.assertIn("kein", "\n".join(e["text"] for e in game.logs[start:]).lower())
        self.assertEqual(game.objects["cellar_desk"]["location"], "cellar")

        # Player hides & climbs to level 2, then peeks via explicit `peek` command -> remote view ignores hidden_in & elevation
        game.location = "corridor"
        game.hidden_in = "hiding_closet"
        game.objects["peephole"]["level"] = 2
        game.elevation = 2
        start = len(game.logs)
        parser.parse("spähe durch spionloch")
        study_out = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("geheimes Arbeitszimmer", study_out)
        self.assertIn("Geheimakte", study_out)
        self.assertIn("Gelehrter", study_out)
        self.assertNotIn("versteckt", study_out.lower())
        self.assertNotIn("Ebene 2", study_out)
        game.hidden_in = None
        game.elevation = 0

        # One-way peephole is NOT resolvable from the far side (hidden_study)
        game.location = "hidden_study"
        start = len(game.logs)
        parser.parse("spähe durch spionloch")
        self.assertIn("kein", "\n".join(e["text"] for e in game.logs[start:]).lower())

    def test_lighting_spill_and_dark_room_peeking(self) -> None:
        game = GameState(_make_connections_config(), silent=False)
        parser = RuleBasedParser(game)
        game.location = "corridor"

        # Closed shutter blocks peeking & keeps dark_vault dark
        self.assertTrue(game.is_room_dark("dark_vault"))
        start = len(game.logs)
        parser.parse("schaue durch sichtklappe")
        self.assertIn("fest geschlossen", "\n".join(e["text"] for e in game.logs[start:]))

        # Opening shutter with light_spill="full" illuminates dark_vault from lit corridor
        parser.parse("öffne sichtklappe")
        self.assertFalse(game.is_room_dark("dark_vault"))
        start = len(game.logs)
        parser.parse("schaue durch sichtklappe")
        self.assertIn("enger Tresorraum", "\n".join(e["text"] for e in game.logs[start:]))

        # With light_spill="spill", dark_vault stays dark, and peeking into it shows dark_desc + visible_in_dark only
        game.objects["vault_shutter"]["light_spill"] = "spill"
        self.assertTrue(game.is_room_dark("dark_vault"))
        start = len(game.logs)
        parser.parse("schaue durch sichtklappe")
        dark_peek = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("tiefe Finsternis", dark_peek)
        self.assertIn("Notlicht", dark_peek)

        # Standing inside dark_vault, looking out through open shutter sees lit corridor & lit shutter
        game.location = "dark_vault"
        start = len(game.logs)
        parser.parse("schaue")
        self.assertIn("Sichtklappe", "\n".join(e["text"] for e in game.logs[start:]))
        start = len(game.logs)
        parser.parse("schaue durch sichtklappe")
        self.assertIn("langer Flur", "\n".join(e["text"] for e in game.logs[start:]))

    def test_smashing_fragile_portal_opens_movement_and_pathfinding_and_acoustics(self) -> None:
        game = GameState(_make_connections_config(), silent=False)
        parser = RuleBasedParser(game)

        # Intact window blocks pathfinder between courtyard and cellar
        self.assertIsNone(game.find_path("courtyard", "cellar"))

        # Sound transmits across closed window (0.25) and louder when open/broken (0.9)
        closed_vol, closed_dir = game.acoustics.get_audibility_info("cellar", "courtyard")
        self.assertAlmostEqual(closed_vol, 0.25, places=2)
        self.assertIn("Süden", closed_dir)
        start = len(game.logs)
        parser.parse("lausche an kellerfenster")
        self.assertIn("Gemurmel", "\n".join(e["text"] for e in game.logs[start:]))

        # Smash fragile window -> becomes passable via `broken_passable: True`
        parser.parse("zerstöre kellerfenster")
        self.assertEqual(game.find_path("courtyard", "cellar"), ["cellar"])
        open_vol, _ = game.acoustics.get_audibility_info("cellar", "courtyard")
        self.assertAlmostEqual(open_vol, 0.9, places=2)

        # Move south (portal direction) into cellar, then back north (opposite portal direction)
        parser.parse("süden")
        self.assertEqual(game.location, "cellar")
        self.assertEqual(game.previous_location, "courtyard")
        parser.parse("norden")
        self.assertEqual(game.location, "courtyard")

        # Also works via "gehe durch kellerfenster"
        parser.parse("gehe durch kellerfenster")
        self.assertEqual(game.location, "cellar")

    def test_phase2_pass_items_through_portal(self) -> None:
        game = GameState(_make_connections_config(), silent=False)
        parser = RuleBasedParser(game)

        # Closed window rejects passing items
        start = len(game.logs)
        parser.parse("wirf messingschlüssel durch kellerfenster")
        self.assertIn("geschlossen", "\n".join(e["text"] for e in game.logs[start:]).lower())
        self.assertEqual(game.objects["small_key"]["location"], LOC_INVENTORY)

        # Open window allows small key (0.2 kg <= 1.0 kg) and rejects anvil (25 kg)
        parser.parse("öffne kellerfenster")
        start = len(game.logs)
        with patch.object(game.ai, "notify_noise", wraps=game.ai.notify_noise) as mock_noise:
            parser.parse("wirf messingschlüssel durch kellerfenster")
        self.assertEqual(game.objects["small_key"]["location"], "cellar")
        self.assertIn("Keller", "\n".join(e["text"] for e in game.logs[start:]))
        mock_noise.assert_called_once_with("cellar", 0.4)

        start = len(game.logs)
        parser.parse("schiebe eisenamboss durch kellerfenster")
        self.assertIn("zu schwer", "\n".join(e["text"] for e in game.logs[start:]).lower())
        self.assertEqual(game.objects["heavy_anvil"]["location"], LOC_INVENTORY)

    def test_phase2_ai_sightline_llm_grounding_minimap_and_gui(self) -> None:
        game = GameState(_make_connections_config(), silent=False)

        # Guard in cellar spots unhidden player in courtyard through clear window
        self.assertTrue(game.ai._cond_player_visible(game.npcs[0], game.ai))
        start = len(game.logs)
        game.tick(1)
        self.assertIn("bemerkt dich", "\n".join(e["text"] for e in game.logs[start:]))
        self.assertTrue(game.npcs[0]["has_greeted"])

        # Hiding or making courtyard dark (without full light_spill from cellar) breaks cross-room guard visibility
        game.hidden_in = "hiding_closet"
        self.assertFalse(game.ai._cond_player_visible(game.npcs[0], game.ai))
        game.hidden_in = None
        game.objects["cellar_window"]["light_spill"] = "spill"
        game.rooms["courtyard"]["dark"] = True
        self.assertFalse(game.ai._cond_player_visible(game.npcs[0], game.ai))
        game.rooms["courtyard"].pop("dark", None)
        game.objects["cellar_window"]["light_spill"] = "full"

        # LLM Grounding includes "Visible through openings:"
        ctx = build_world_context(game, game.npcs[0])
        self.assertIn("Visible through openings:", ctx)
        self.assertIn("Innenhof", ctx)

        # Minimap snapshot includes sight_edges & clear_sight NPC visibility
        snap = game.get_snapshot()
        courtyard_mm = snap["minimap_data"]["rooms"]["courtyard"]
        cellar_mm = snap["minimap_data"]["rooms"]["cellar"]
        self.assertTrue(cellar_mm["has_npc"])
        self.assertIn(("south", "cellar"), courtyard_mm["sight_edges"])
        layout = build_minimap_layout(snap["minimap_data"])
        self.assertIn(("south", "cellar"), layout["nodes"]["courtyard"]["visited_sight_edges"])

        # Headless GUI draw with dashed sightline edges
        import pygame
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}), patch(
            "main_gui.PARSER_MODE", "RULE"
        ):
            pygame.init()
            try:
                gui = GameGUI(show_start_menu=False)
                gui.game = game
                self.assertIsNone(gui.menu_state)
                gui.draw()
                self.assertIn("courtyard", gui._minimap_node_rects)
                self.assertIn("cellar", gui._minimap_node_rects)
            finally:
                pygame.quit()

    def test_schema_validation_rejects_invalid_portal_fields(self) -> None:
        bad_target = copy.deepcopy(_make_connections_config())
        bad_target["objects"]["cellar_window"]["connects_to"] = "missing_room"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_target)

        bad_self = copy.deepcopy(_make_connections_config())
        bad_self["objects"]["cellar_window"]["connects_to"] = "courtyard"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_self)

        bad_ac = copy.deepcopy(_make_connections_config())
        bad_ac["objects"]["cellar_window"]["acoustic_open"] = 1.5
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_ac)

        bad_weight = copy.deepcopy(_make_connections_config())
        bad_weight["objects"]["cellar_window"]["max_pass_weight"] = -1.0
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_weight)

    def test_wave1_wave2_acoustics_take_guard_map_and_validator_checks(self) -> None:
        from contextlib import redirect_stdout
        import io
        from tools.validator import validate_integrity

        cfg = copy.deepcopy(_make_connections_config())
        # Lower static room acoustics must NOT override higher open/broken portal acoustics
        cfg["rooms"]["courtyard"]["acoustics"] = {"cellar": 0.15}
        # Finite-weight item portal must still not be takeable
        cfg["objects"]["takeable_portal"] = {
            "id": "takeable_portal",
            "name": "Luke",
            "aliases": ["luke"],
            "type": TYPE_ITEM,
            "location": "courtyard",
            "weight": 2.0,
            "connects_to": "cellar",
            "direction": "down",
            "passable": "always",
            "pass_items": "always",
        }
        game = GameState(validate_game_config(cfg), silent=False)
        parser = RuleBasedParser(game)

        # Open/broken portal tx overrides lower room["acoustics"] via max(tx)
        game.objects["cellar_window"]["is_open"] = True
        open_vol, _ = game.acoustics.get_audibility_info("cellar", "courtyard")
        self.assertAlmostEqual(open_vol, 0.9, places=2)

        # Connects_to item cannot be picked up
        parser.parse("nimm luke")
        self.assertEqual(game.objects["takeable_portal"]["location"], "courtyard")

        # pass_items="always" works with "reiche ... durch ... hindurch"
        game.objects["cellar_window"]["is_open"] = False
        parser.parse("reiche messingschlüssel durch luke hindurch")
        self.assertEqual(game.objects["small_key"]["location"], "cellar")

        # Text map includes passable directional portal
        game.rooms["cellar"]["visited"] = True
        start = len(game.logs)
        parser.parse("karte")
        map_out = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("D -> Keller", map_out)

        # Resolver returns RESOLVE_NOT_HERE for off-room known object without rewriting invented terms
        start = len(game.logs)
        parser.parse("nimm werkbank")
        self.assertIn("Ich sehe hier kein", "\n".join(e["text"] for e in game.logs[start:]))

        # validator catches bad dark_desc placeholder and missing dark_img asset warning
        bad_desc_cfg = copy.deepcopy(cfg)
        bad_desc_cfg.setdefault("combinations", [])
        bad_desc_cfg["rooms"]["cellar"]["dark_desc"] = "Fehlender {unknown_dark_ref}."
        buf_desc = io.StringIO()
        with patch("tools.validator.StoryLoader.load_chapter", return_value=bad_desc_cfg), redirect_stdout(
            buf_desc
        ):
            code_desc = validate_integrity("dummy_dark")
        self.assertEqual(code_desc, 1)
        self.assertIn("unknown_dark_ref", buf_desc.getvalue())

        bad_img_cfg = copy.deepcopy(cfg)
        bad_img_cfg.setdefault("combinations", [])
        bad_img_cfg["rooms"]["cellar"]["dark_img"] = "nonexistent_dark_asset"
        buf_img = io.StringIO()
        with patch("tools.validator.StoryLoader.load_chapter", return_value=bad_img_cfg), redirect_stdout(
            buf_img
        ):
            code_img = validate_integrity("dummy_dark_img")
        self.assertEqual(code_img, 0)
        self.assertIn("nonexistent_dark_asset", buf_img.getvalue())

    def test_wave2_portal_door_parity_peek_read_guards_and_acoustics(self) -> None:
        from engine.schema import validate_game_config

        cfg = _make_connections_config()
        cfg["rooms"]["courtyard"]["acoustics"] = {}
        cfg["objects"]["sight_door"] = {
            "id": "sight_door",
            "name": "Lukentür",
            "aliases": ["lukentür", "tür"],
            "desc": "Eine Tür mit Sichtschlitz.",
            "location": "courtyard",
            "type": TYPE_FIXTURE,
            "linked_exit": "south",
            "is_open": False,
            "transparent": True,
            "sight": "peek",
            "light_spill": "full",
            "acoustic_open": 0.95,
            "acoustic_closed": 0.42,
        }
        cfg["objects"]["open_side_door"] = {
            "id": "open_side_door",
            "name": "Zweite Tür",
            "aliases": ["zweite tür"],
            "desc": "Leicht",
            "location": "courtyard",
            "type": TYPE_FIXTURE,
            "linked_exit": "south",
            "is_open": True,
            "light_spill": "spill",
        }
        cfg["objects"]["courtyard_mirror"] = {
            "id": "courtyard_mirror",
            "name": "Schild",
            "aliases": ["schild"],
            "desc": "Ein Schild.",
            "location": "courtyard",
            "type": "item",
            "read_text": "Geheimtext.",
        }
        cfg["rooms"]["courtyard"]["exits"] = {"south": "corridor", "north": "cellar"}
        cfg["rooms"]["corridor"]["exits"] = {"north": "courtyard"}
        cfg["rooms"]["cellar"]["exits"] = {"south": "courtyard"}
        game = GameState(validate_game_config(cfg), silent=False)

        # 1. linked_exit sight="peek" -> clear_sight=False & acoustic_closed honored
        conn = game.connections.get_portal_connection("courtyard", game.objects["sight_door"])
        assert conn is not None
        self.assertTrue(conn.can_peek)
        self.assertFalse(conn.clear_sight)
        self.assertAlmostEqual(conn.acoustic_transmission, 0.42)

        # 2. get_connections_from: light_mode precedence none > spill > full
        conns_south = [c for c in game.connections.get_connections_from("courtyard") if c.kind == "exit" and c.direction == "south"]
        self.assertTrue(conns_south and conns_south[0].light_mode == "spill")

        # 3. Bare open exit to cellar (0.8) not downgraded by closed window (0.25); <0.01 clamped to 0.0
        neighbors = dict((n, tx) for n, tx, _ in game.acoustics._neighbors("courtyard"))
        self.assertGreaterEqual(neighbors["cellar"], 0.8)
        game.objects["sight_door"]["acoustic_closed"] = 0.011
        self.assertEqual(game.acoustics.get_audibility_through_neighbor("corridor", "cellar", "courtyard"), 0.0)

        # 4. Closed opaque hiding spot blocks peek and non-held read
        game.hidden_in = "hiding_closet"
        game.objects["hiding_closet"]["is_open"] = False
        parser = RuleBasedParser(game)
        start = len(game.logs)
        parser.parse("spähe durch kellerfenster")
        self.assertIn("versteckt", "\n".join(e["text"] for e in game.logs[start:]).lower())
        start = len(game.logs)
        parser.parse("lies schild")
        self.assertIn("versteckt", "\n".join(e["text"] for e in game.logs[start:]).lower())


if __name__ == "__main__":
    unittest.main()
