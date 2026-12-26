from __future__ import annotations

import copy
import os
import tempfile
from typing import Any
import unittest
from unittest.mock import patch

from engine.constants import LOC_INVENTORY, LOC_VOID, TYPE_CONTAINER, TYPE_FIXTURE, TYPE_ITEM
from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader
from engine.strings import Texts
from engine.systems.llm_grounding import build_prompts, build_world_context


def _make_lighting_config(
    *,
    clock_start_minutes: int = 720,
    outdoor_dark_at_night: bool = False,
) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "meta": {
            "title": "Lighting Test",
            "start_room": "hall",
            "clock_start_minutes": clock_start_minutes,
        },
        "settings": {
            "language": "de",
            "outdoor_dark_at_night": outdoor_dark_at_night,
        },
        "language": "de",
        "vocabulary": StoryLoader._get_default_vocabulary(),
        "rooms": {
            "hall": {
                "id": "hall",
                "name": "Halle",
                "desc": "Eine helle Halle.",
                "exits": {"north": "cellar", "east": "courtyard"},
            },
            "cellar": {
                "id": "cellar",
                "name": "Keller",
                "desc": "Ein staubiger Keller mit Regalen.",
                "dark": True,
                "dark_desc": "Im Keller ist es stockdunkel.",
                "exits": {"south": "hall", "west": "vault"},
            },
            "vault": {
                "id": "vault",
                "name": "Tresorraum",
                "desc": "Ein dunkler Tresorraum.",
                "dark": True,
                "exits": {"east": "cellar"},
            },
            "courtyard": {
                "id": "courtyard",
                "name": "Innenhof",
                "desc": "Ein offener Innenhof.",
                "outdoor": True,
                "exits": {"west": "hall"},
            },
        },
        "objects": {
            "flashlight": {
                "id": "flashlight",
                "name": "Taschenlampe",
                "aliases": ["lampe", "taschenlampe"],
                "desc": "Eine robuste Taschenlampe.",
                "location": LOC_INVENTORY,
                "type": TYPE_ITEM,
                "weight": 0.4,
                "light_source": True,
                "lit": False,
                "fuel": 10,
                "max_fuel": 10,
                "fuel_warn_at": 3,
            },
            "wall_switch": {
                "id": "wall_switch",
                "name": "Lichtschalter",
                "aliases": ["schalter", "lichtschalter"],
                "desc": "Ein Wandschalter mit kleiner LED.",
                "location": "cellar",
                "type": TYPE_FIXTURE,
                "switchable": True,
                "state": "off",
                "visible_in_dark": True,
                "on_turn_on": [{"type": "set_room_dark", "room": "cellar", "value": False}],
                "on_turn_off": [{"type": "set_room_dark", "room": "cellar", "value": True}],
            },
            "secret_key": {
                "id": "secret_key",
                "name": "Kellerschlüssel",
                "aliases": ["schluessel", "schlüssel"],
                "desc": "Ein schwerer Eisenschlüssel.",
                "location": "cellar",
                "type": TYPE_ITEM,
                "weight": 0.2,
            },
            "cellar_note": {
                "id": "cellar_note",
                "name": "Notizzettel",
                "aliases": ["zettel", "notiz"],
                "desc": "Ein vergilbter Zettel.",
                "read_text": "Der Code lautet 4219.",
                "location": "cellar",
                "type": TYPE_ITEM,
                "weight": 0.1,
            },
            "metal_box": {
                "id": "metal_box",
                "name": "Blechkiste",
                "aliases": ["kiste", "blechkiste"],
                "desc": "Eine undurchsichtige Blechkiste.",
                "location": LOC_INVENTORY,
                "type": TYPE_CONTAINER,
                "is_open": True,
                "weight": 1.0,
            },
            "glass_jar": {
                "id": "glass_jar",
                "name": "Einmachglas",
                "aliases": ["glas"],
                "desc": "Ein klares Einmachglas.",
                "location": LOC_INVENTORY,
                "type": TYPE_CONTAINER,
                "is_open": True,
                "transparent": True,
                "weight": 0.5,
            },
            "cellar_door": {
                "id": "cellar_door",
                "name": "Kellertür",
                "aliases": ["tuer", "tür", "kellertür"],
                "desc": "Eine schwere Holztür.",
                "location": "hall",
                "linked_exit": "north",
                "is_open": True,
                "acoustic_damping": 0.5,
            },
            "unlit_torch": {
                "id": "unlit_torch",
                "name": "Fackel",
                "aliases": ["fackel"],
                "desc": "Eine harzige Holzfackel.",
                "location": LOC_INVENTORY,
                "type": TYPE_ITEM,
                "weight": 0.6,
                "light_source": True,
                "lit": False,
                "switchable": False,
            },
            "matches": {
                "id": "matches",
                "name": "Streichhölzer",
                "aliases": ["streichholz", "streichhoelzer"],
                "desc": "Eine Schachtel Streichhölzer.",
                "location": LOC_INVENTORY,
                "type": TYPE_ITEM,
                "weight": 0.1,
            },
            "private_ledger": {
                "id": "private_ledger",
                "name": "Kassenbuch",
                "aliases": ["buch", "kassenbuch"],
                "desc": "Ein geheimes Kassenbuch.",
                "location": "cellar",
                "type": TYPE_ITEM,
                "weight": 0.5,
                "private": True,
                "owner": "caretaker",
            },
        },
        "combinations": [
            {
                "id": "light_torch_with_matches",
                "items": ["unlit_torch", "matches"],
                "verb": "use",
                "effects": [{"type": "set_light", "target": "unlit_torch", "value": True}],
                "message": "Du entzündest die Fackel mit den Streichhölzern.",
            }
        ],
        "npcs": [
            {
                "id": "caretaker",
                "name": "Hausmeister",
                "aliases": ["hausmeister"],
                "desc": "Ein misstrauischer Hausmeister.",
                "location": "cellar",
                "personality": "Gruff, cautious caretaker.",
                "state": "default",
                "dialogue": {
                    "default": {
                        "greet": "Wer ist da?",
                    }
                },
            },
            {
                "id": "radio_op",
                "name": "Funker",
                "aliases": ["funker"],
                "desc": "Ein Funker am anderen Ende der Leitung.",
                "location": LOC_VOID,
                "remote_comms": True,
                "img": "radio_portrait",
                "personality": "Calm radio operator.",
                "state": "default",
                "dialogue": {
                    "default": {
                        "status": "Verbindung steht.",
                    }
                },
            },
        ],
        "events": [],
        "narrative_matrix": [],
        "quests": {},
        "narrative_trees": {},
    }
    return validate_game_config(cfg)


class LightingSystemTests(unittest.TestCase):
    def test_dark_room_obscurity_and_non_visual_actions(self) -> None:
        game = GameState(_make_lighting_config(), silent=False)
        parser = RuleBasedParser(game)

        # Move into dark cellar from lit hall
        parser.parse("norden")
        self.assertEqual(game.location, "cellar")
        self.assertEqual(game.previous_location, "hall")
        self.assertTrue(game.is_room_dark("cellar"))

        # Look in dark room hides normal objects and NPCs, shows visible_in_dark switch and retreat/lit exits
        start = len(game.logs)
        parser.parse("schaue")
        look_text = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("stockdunkel", look_text.lower())
        self.assertIn("Lichtschalter", look_text)
        self.assertNotIn("Kellerschlüssel", look_text)
        self.assertNotIn("Hausmeister", look_text)
        self.assertIn("Süden", look_text)
        self.assertNotIn("Westen", look_text)

        # Blind exit (west -> vault, also dark) is blocked without moving
        start = len(game.logs)
        parser.parse("westen")
        move_err = "\n".join(e["text"] for e in game.logs[start:])
        self.assertEqual(game.location, "cellar")
        self.assertIn("Süden", move_err)

        # Visual commands on unseen objects/items fail without leaking names
        for cmd, expected in (
            ("nimm schlüssel", Texts.ACTION_TOO_DARK),
            ("nimm alles", Texts.ACTION_TOO_DARK),
            ("lies zettel", Texts.ACTION_TOO_DARK),
            ("schaue taschenlampe", Texts.LOOK_TOO_DARK),
            ("zeige taschenlampe an hausmeister", Texts.SHOW_TOO_DARK),
        ):
            start = len(game.logs)
            parser.parse(cmd)
            out = "\n".join(e["text"] for e in game.logs[start:])
            self.assertIn(expected, out)

        # Non-visual commands work in pitch darkness: inventory, listen, remote_comms talk, retreat
        start = len(game.logs)
        parser.parse("inventar")
        self.assertIn("Taschenlampe", "\n".join(e["text"] for e in game.logs[start:]))

        start = len(game.logs)
        parser.parse("lausche an kellertür")
        self.assertIn("Kellertür", "\n".join(e["text"] for e in game.logs[start:]))

        parser.parse("rede mit funker")
        self.assertTrue(game.dialogue_active)
        self.assertEqual(game.dialogue_partner["id"], "radio_op")  # type: ignore[index]
        game.dialogue_system.end_dialogue()

        # Retreat via "zurück" returns to previous room
        parser.parse("zurück")
        self.assertEqual(game.location, "hall")

    def test_portable_light_fuel_warning_depletion_and_relook(self) -> None:
        game = GameState(_make_lighting_config(), silent=False)
        parser = RuleBasedParser(game)
        parser.parse("norden")
        self.assertTrue(game.is_room_dark("cellar"))

        # Turn on flashlight via separable German phrase -> illuminates room & auto-looks
        start = len(game.logs)
        parser.parse("schalte taschenlampe ein")
        out = "\n".join(e["text"] for e in game.logs[start:])
        self.assertFalse(game.is_room_dark("cellar"))
        self.assertTrue(game.objects["flashlight"]["lit"])
        self.assertIn("Kellerschlüssel", out)
        self.assertIn("Hausmeister", out)

        # Reading & taking work now that room is lit
        start = len(game.logs)
        parser.parse("lies zettel")
        self.assertIn("4219", "\n".join(e["text"] for e in game.logs[start:]))

        # Wait through fuel warning and depletion (1 tick already used on turn_on -> fuel=9)
        start = len(game.logs)
        parser.parse("warte 7")
        warn_out = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("flackert schwach", warn_out)
        self.assertTrue(game.objects["flashlight"]["lit"])

        start = len(game.logs)
        parser.parse("warte 3")
        deplete_out = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("erlischt endgültig", deplete_out)
        self.assertIn(Texts.LIGHT_ROOM_NOW_DARK, deplete_out)
        self.assertFalse(game.objects["flashlight"]["lit"])
        self.assertEqual(game.objects["flashlight"]["fuel"], 0)
        self.assertTrue(game.is_room_dark("cellar"))

        # Cannot turn back on when fuel == 0
        start = len(game.logs)
        parser.parse("schalte taschenlampe ein")
        self.assertIn("keine Energie", "\n".join(e["text"] for e in game.logs[start:]))

    def test_wall_switch_hooks_opaque_vs_transparent_containers_and_crafting(self) -> None:
        game = GameState(_make_lighting_config(), silent=False)
        parser = RuleBasedParser(game)
        parser.parse("norden")

        # Wall switch is visible_in_dark and toggles cellar["dark"] via on_turn_on/on_turn_off
        start = len(game.logs)
        parser.parse("schalte lichtschalter ein")
        self.assertFalse(game.is_room_dark("cellar"))
        self.assertIn("Kellerschlüssel", "\n".join(e["text"] for e in game.logs[start:]))

        start = len(game.logs)
        parser.parse("schalte lichtschalter aus")
        self.assertTrue(game.is_room_dark("cellar"))
        self.assertIn(Texts.LIGHT_ROOM_NOW_DARK, "\n".join(e["text"] for e in game.logs[start:]))

        # Combine match + unswitchable torch in dark room -> lights torch and auto-looks
        start = len(game.logs)
        parser.parse("benutze fackel mit streichhölzer")
        self.assertTrue(game.objects["unlit_torch"]["lit"])
        self.assertFalse(game.is_room_dark("cellar"))
        self.assertIn("Kellerschlüssel", "\n".join(e["text"] for e in game.logs[start:]))

        # Unswitchable torch cannot be toggled with turn_on/turn_off
        start = len(game.logs)
        parser.parse("puste fackel aus")
        self.assertIn("nicht einfach so", "\n".join(e["text"] for e in game.logs[start:]))
        self.assertTrue(game.objects["unlit_torch"]["lit"])

        # Put lit flashlight (refueled) into opaque vs transparent container
        game.objects["unlit_torch"]["lit"] = False
        game.objects["flashlight"]["lit"] = True
        parser.parse("lege taschenlampe in blechkiste")
        self.assertFalse(game.is_room_dark("cellar"))
        start = len(game.logs)
        parser.parse("schließe blechkiste")
        self.assertTrue(game.is_room_dark("cellar"))
        self.assertIn(Texts.LIGHT_ROOM_NOW_DARK, "\n".join(e["text"] for e in game.logs[start:]))

        start = len(game.logs)
        parser.parse("öffne blechkiste")
        self.assertFalse(game.is_room_dark("cellar"))
        self.assertIn("Kellerschlüssel", "\n".join(e["text"] for e in game.logs[start:]))

        parser.parse("nimm taschenlampe")
        parser.parse("lege taschenlampe in einmachglas")
        parser.parse("schließe einmachglas")
        self.assertFalse(game.is_room_dark("cellar"))

    def test_night_phases_outdoor_opt_in_npc_lantern_and_breakage(self) -> None:
        # Day (12:00): outdoor_dark_at_night does not darken courtyard
        day_game = GameState(
            _make_lighting_config(clock_start_minutes=720, outdoor_dark_at_night=True),
            silent=True,
        )
        self.assertFalse(day_game.is_room_dark("courtyard"))

        # Night (20:00): outdoor_dark_at_night darkens courtyard, unless room["dark"] is False
        night_cfg = _make_lighting_config(clock_start_minutes=1200, outdoor_dark_at_night=True)
        night_cfg["rooms"]["lit_street"] = {
            "id": "lit_street",
            "name": "Laternenstraße",
            "desc": "Straßenlaternen brennen.",
            "outdoor": True,
            "dark": False,
            "exits": {},
        }
        night_cfg["rooms"]["night_shed"] = {
            "id": "night_shed",
            "name": "Schuppen",
            "desc": "Ein Schuppen mit Dachluke.",
            "dark_at_night": True,
            "exits": {},
        }
        night_game = GameState(validate_game_config(night_cfg), silent=True)
        self.assertTrue(night_game.is_room_dark("courtyard"))
        self.assertFalse(night_game.is_room_dark("lit_street"))
        self.assertTrue(night_game.is_room_dark("night_shed"))
        self.assertFalse(night_game.is_room_dark("hall"))

        # NPC carrying lit light illuminates dark room; breaking lit lamp turns it off
        night_game.objects["flashlight"]["lit"] = True
        night_game.objects["flashlight"]["location"] = "caretaker"
        self.assertFalse(night_game.is_room_dark("cellar"))
        night_game.npcs[0]["location"] = "hall"
        self.assertTrue(night_game.is_room_dark("cellar"))

        night_game.location = "hall"
        night_game.objects["flashlight"]["location"] = LOC_INVENTORY
        night_game.objects["flashlight"]["fragile"] = True
        RuleBasedParser(night_game).parse("zerstöre taschenlampe")
        self.assertFalse(night_game.objects["flashlight"]["lit"])

    def test_ai_privacy_conditions_effects_save_load_and_transfer(self) -> None:
        cfg = _make_lighting_config()
        cfg["events"] = [
            {
                "id": "cellar_lit_event",
                "trigger": "condition",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "room_dark", "room": "cellar", "value": False},
                        {"type": "object_state", "item": "flashlight", "lit": True},
                    ],
                },
                "effects": [{"type": "learn", "fact": "cellar_illuminated"}],
            }
        ]
        game = GameState(validate_game_config(cfg), silent=False)
        parser = RuleBasedParser(game)
        parser.parse("norden")

        # AI visibility & observation protection in dark room
        self.assertFalse(game.ai._cond_player_visible(game.npcs[0], game.ai))
        self.assertTrue(
            CommonHandler.check_observed_action(game, game.objects["private_ledger"], "take")
        )
        # NPC movement broadcast in dark room hides identity & direction
        start = len(game.logs)
        game.ai._broadcast_movement(game.npcs[0], "hall", "cellar")
        self.assertIn(Texts.NPC_MOVES_IN_DARK, "\n".join(e["text"] for e in game.logs[start:]))

        # Light up and trigger room_dark + object_state.lit event
        parser.parse("schalte taschenlampe ein")
        self.assertIn("cellar_illuminated", game.knowledge)
        self.assertTrue(game.ai._cond_player_visible(game.npcs[0], game.ai))

        # Save & load preserves previous_location, dark, lit, fuel
        saved = game.serialize_state()
        restored = GameState(validate_game_config(cfg), silent=True)
        self.assertTrue(restored.deserialize_state(saved))
        self.assertEqual(restored.location, "cellar")
        self.assertEqual(restored.previous_location, "hall")
        self.assertTrue(restored.objects["flashlight"]["lit"])
        self.assertEqual(restored.objects["flashlight"]["fuel"], 9)

        # Older savegames without previous_location deserialize cleanly
        legacy_saved = copy.deepcopy(saved)
        legacy_saved.pop("previous_location", None)
        self.assertTrue(restored.deserialize_state(legacy_saved))
        self.assertIsNone(restored.previous_location)

        # Chapter transfer preserves lit & fuel
        transfer = game.export_transfer_state()
        next_game = GameState(validate_game_config(cfg), silent=True, transfer_state=transfer)
        self.assertTrue(next_game.objects["flashlight"]["lit"])
        self.assertEqual(next_game.objects["flashlight"]["fuel"], 9)

    def test_spacy_parser_if_available_handles_separable_light_commands(self) -> None:
        game = GameState(_make_lighting_config(), silent=True)
        spacy_parser = SpacyParser(game)
        if not spacy_parser.available:
            self.skipTest("Spacy model not installed")
        spacy_parser.parse("schalte taschenlampe ein")
        self.assertTrue(game.objects["flashlight"]["lit"])
        spacy_parser.parse("schalte taschenlampe aus")
        self.assertFalse(game.objects["flashlight"]["lit"])

    def test_schema_validation_rejects_invalid_lighting_fields(self) -> None:
        bad_room = _make_lighting_config()
        bad_room["rooms"]["hall"]["dark"] = "yes"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_room)

        bad_fuel = _make_lighting_config()
        bad_fuel["objects"]["flashlight"]["fuel"] = -5
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_fuel)

        bad_cond = _make_lighting_config()
        bad_cond["events"] = [
            {
                "id": "bad_dark_cond",
                "trigger": "condition",
                "condition": {"type": "room_dark", "room": "missing_room"},
            }
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_cond)

        bad_eff = _make_lighting_config()
        bad_eff["events"] = [
            {
                "id": "bad_light_eff",
                "trigger": "manual",
                "effects": [{"type": "set_light", "target": "flashlight", "value": "on"}],
            }
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_eff)

    def test_llm_grounding_and_headless_gui_respect_darkness(self) -> None:
        cfg = _make_lighting_config()
        cfg["rooms"]["cellar"]["img"] = "cellar_pic"
        game = GameState(validate_game_config(cfg), silent=True)
        game.location = "cellar"
        game.previous_location = "hall"

        # LLM Grounding in dark room
        npc = game.npcs[0]
        ctx = build_world_context(game, npc)
        sys_prompt, _ = build_prompts(game, npc, player_text="Was siehst du?")
        self.assertIn("Lighting: pitch-dark", ctx)
        self.assertIn("Lichtschalter", ctx)
        self.assertNotIn("Kellerschlüssel", ctx)
        self.assertIn("Items visibly carried by the player: none", ctx)
        self.assertIn("pitch-dark", sys_prompt)

        # Snapshot obscurity
        snap = game.get_snapshot()
        self.assertTrue(snap["room_is_dark"])
        self.assertFalse(snap["room_has_dark_img"])
        self.assertEqual(snap["present_npcs"], [])
        self.assertEqual(snap["present_npc_imgs"], [])
        self.assertEqual(snap["exits"], ["south"])
        self.assertFalse(snap["minimap_data"]["rooms"]["cellar"]["has_npc"])

        # Local NPC dialogue hides portrait in dark room; remote_comms keeps portrait
        game.dialogue_active = True
        game.dialogue_partner = game.npcs[0]
        game.npcs[0]["img"] = "caretaker_portrait"
        snap_local = game.get_snapshot()
        self.assertEqual(snap_local["dialogue_img"], "???")
        game.dialogue_partner = game.npcs[1]
        snap_remote = game.get_snapshot()
        self.assertEqual(snap_remote["dialogue_img"], "radio_portrait")

        # dark_img overrides room_img when room is dark
        game.rooms["cellar"]["dark_img"] = "cellar_dark_pic"
        snap_dark_img = game.get_snapshot()
        self.assertTrue(snap_dark_img["room_has_dark_img"])
        self.assertEqual(snap_dark_img["room_img"], "cellar_dark_pic")
        game.rooms["cellar"].pop("dark_img", None)

        # Headless GUI draw in classic and cinematic modes with dark room image overlay
        import pygame
        from main_gui import GameGUI

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}), patch(
                "main_gui.PARSER_MODE", "RULE"
            ):
                pygame.init()
                try:
                    img_path = os.path.join(tmpdir, "cellar_pic.png")
                    surf = pygame.Surface((64, 64))
                    surf.fill((80, 120, 160))
                    pygame.image.save(surf, img_path)
                    game.config["asset_dir"] = tmpdir
                    gui = GameGUI(show_start_menu=False)
                    gui.game = game
                    gui.assets.set_base_dir(tmpdir)
                    self.assertIsNone(gui.menu_state)
                    gui.draw()
                    self.assertIsNotNone(gui._last_input_rect)
                    gui.ui_mode_override = "cinematic"
                    gui.draw()
                    self.assertIsNotNone(gui._log_pane_rect)
                finally:
                    pygame.quit()

    def test_wave1_wave2_linked_exit_dark_retreat_and_transparency(self) -> None:
        cfg = _make_lighting_config()
        cfg["objects"]["cellar_door"] = {
            "id": "cellar_door",
            "name": "Stahltür",
            "aliases": ["tür", "stahlttür"],
            "type": TYPE_FIXTURE,
            "location": "hall",
            "linked_exit": "north",
            "openable": True,
            "is_open": True,
            "transparent": False,
            "light_spill": "none",
        }
        game = GameState(validate_game_config(cfg), silent=False)
        parser = RuleBasedParser(game)

        # Enter cellar through open door, then close door -> retreat exit to previous_location stays visible & openable
        parser.parse("norden")
        parser.parse("schließe stahltür")
        self.assertTrue(game.is_room_dark("cellar"))
        self.assertEqual(game.get_visible_exits("cellar"), ["south"])
        self.assertTrue(
            game.connections.is_object_visible_in_dark(game.objects["cellar_door"], "cellar")
        )
        parser.parse("öffne stahltür")
        self.assertTrue(game.objects["cellar_door"]["is_open"])

        # Per-door light_spill="none" keeps closed door hidden; default transparent="spill" makes closed door & exit visible
        game.objects["cellar_door"]["is_open"] = False
        game.objects["cellar_door"]["transparent"] = True
        game.previous_location = None
        self.assertFalse(
            game.connections.is_object_visible_in_dark(game.objects["cellar_door"], "cellar")
        )
        self.assertEqual(game.get_visible_exits("cellar"), [])
        game.objects["cellar_door"].pop("light_spill", None)
        self.assertTrue(
            game.connections.is_object_visible_in_dark(game.objects["cellar_door"], "cellar")
        )
        self.assertEqual(game.get_visible_exits("cellar"), ["south"])

    def test_wave2_one_way_skylight_and_cyclic_light_spill_full(self) -> None:
        cfg = _make_lighting_config()
        cfg["rooms"]["loft"] = {
            "id": "loft",
            "name": "Dachboden",
            "desc": "Ein dunkler Dachboden.",
            "dark": True,
            "exits": {},
        }
        cfg["objects"]["cellar_portal_a"] = {
            "id": "cellar_portal_a",
            "name": "Schacht A",
            "type": TYPE_FIXTURE,
            "location": "cellar",
            "connects_to": "loft",
            "two_way": True,
            "is_open": True,
            "light_spill": "full",
        }
        cfg["objects"]["skylight"] = {
            "id": "skylight",
            "name": "Dachfenster",
            "type": TYPE_FIXTURE,
            "location": "loft",
            "connects_to": "courtyard",
            "two_way": False,
            "is_open": True,
            "light_spill": "full",
        }
        game = GameState(validate_game_config(cfg), silent=True)

        # Courtyard is lit -> one-way skylight in loft illuminates loft and spills cyclically to cellar
        self.assertFalse(game.is_room_dark("loft"))
        self.assertFalse(game.is_room_dark("cellar"))

        # Make courtyard dark too -> cyclic full spill between two dark rooms terminates and both stay dark
        game.rooms["courtyard"]["dark"] = True
        self.assertTrue(game.is_room_dark("loft"))
        self.assertTrue(game.is_room_dark("cellar"))

    def test_wave2_hiding_look_set_light_clamp_and_handler_transitions(self) -> None:
        cfg = _make_lighting_config()
        cfg["objects"]["closet"] = {
            "id": "closet",
            "name": "Besenschrank",
            "type": TYPE_CONTAINER,
            "location": "cellar",
            "hiding_spot": True,
            "is_open": True,
        }
        cfg["objects"]["flashlight"]["max_fuel"] = 10
        cfg["objects"]["metal_box"]["is_open"] = False
        cfg["objects"]["hidden_pin"] = {
            "id": "hidden_pin",
            "name": "Dunkler Stift",
            "type": TYPE_ITEM,
            "location": "metal_box",
            "weight": 0.1,
        }
        cfg["objects"]["glow_bead"] = {
            "id": "glow_bead",
            "name": "Leuchtperle",
            "type": TYPE_ITEM,
            "location": "metal_box",
            "weight": 0.1,
            "visible_in_dark": True,
        }
        game = GameState(validate_game_config(cfg), silent=False)
        parser = RuleBasedParser(game)

        # set_light clamps fuel to max_fuel and blocks lit=True when broken or empty
        game.effects.process({"type": "set_light", "target": "flashlight", "value": True, "fuel": 99})
        self.assertEqual(game.objects["flashlight"]["fuel"], 10.0)
        self.assertTrue(game.objects["flashlight"]["lit"])
        game.effects.process({"type": "set_light", "target": "flashlight", "value": True, "fuel": 0})
        self.assertFalse(game.objects["flashlight"]["lit"])
        game.objects["flashlight"]["fuel"] = 5
        game.objects["flashlight"]["state"] = "broken"
        game.effects.process({"type": "set_light", "target": "flashlight", "value": True})
        self.assertFalse(game.objects["flashlight"]["lit"])
        game.objects["flashlight"]["state"] = "normal"

        # Hiding in dark cellar suppresses NPC list, opening container only shows visible_in_dark item
        parser.parse("norden")
        game.hidden_in = "closet"
        start = len(game.logs)
        parser.parse("schau")
        out_hide = "\n".join(e["text"] for e in game.logs[start:])
        self.assertNotIn("Hausmeister", out_hide)
        game.hidden_in = None

        start = len(game.logs)
        parser.parse("öffne blechkiste")
        out_open = "\n".join(e["text"] for e in game.logs[start:])
        self.assertIn("Leuchtperle", out_open)
        self.assertNotIn("Dunkler Stift", out_open)

        # turn_on with "mit" delegates to use & lights unswitchable torch; switch ... um strips "um"; break_ logs LIGHT_ROOM_NOW_DARK
        parser.parse("schalte fackel mit streichhölzer ein")
        self.assertTrue(game.objects["unlit_torch"]["lit"])
        parser.parse("schalte fackel")  # unswitchable stays lit
        parser.parse("schalte taschenlampe um")
        self.assertTrue(game.objects["flashlight"]["lit"])
        game.objects["unlit_torch"]["lit"] = False
        game.objects["flashlight"]["fragile"] = True
        start = len(game.logs)
        parser.parse("zerstöre taschenlampe")
        self.assertIn(Texts.LIGHT_ROOM_NOW_DARK, "\n".join(e["text"] for e in game.logs[start:]))


if __name__ == "__main__":
    unittest.main()
