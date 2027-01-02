from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from typing import Any

from engine.game_state import GameState
from engine.handlers.system import SystemHandler
from engine.parser.command_runner import split_command_chain
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.schema import validate_game_config


def _make_test_config() -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "meta": {
            "module": "tests.ergonomics",
            "title": "Ergonomics Test",
            "start_room": "foyer",
        },
        "settings": {
            "show_stability": False,
            "allow_oracle": False,
        },
        "vocabulary": {
            "directions": {
                "north": ["n", "norden", "nord"],
                "south": ["s", "süden", "sueden", "süd"],
                "east": ["o", "osten", "ost", "e", "east"],
                "west": ["w", "westen", "west"],
            },
            "verbs": {
                "look": ["schaue", "schau", "untersuche", "l", "x"],
                "take": ["nimm", "nehme", "take", "get"],
                "drop": ["drop", "lege"],
                "open": ["öffne", "oeffne", "open"],
                "close": ["schließe", "schliesse", "close"],
                "move": ["gehe", "geh", "lauf", "move"],
                "goto": ["goto"],
                "talk": ["rede", "sprich", "talk"],
                "give": ["gib", "give"],
                "show": ["zeige", "zeig", "show"],
                "wait": ["warte", "wait"],
                "inv": ["inv", "i", "inventar"],
                "undo": ["undo", "rückgängig", "rueckgaengig"],
                "again": ["again", "nochmal", "wiederhole", "g", "repeat"],
            },
        },
        "rooms": {
            "foyer": {
                "id": "foyer",
                "name": "Foyer",
                "desc": "Das Eingangsfoyer.",
                "exits": {"east": "hall"},
            },
            "hall": {
                "id": "hall",
                "name": "Flur",
                "desc": "Ein langer Flur.",
                "exits": {"west": "foyer", "east": "study", "north": "secret"},
            },
            "study": {
                "id": "study",
                "name": "Arbeitszimmer",
                "desc": "Ein stilles Arbeitszimmer.",
                "exits": {"west": "hall"},
            },
            "secret": {
                "id": "secret",
                "name": "Geheimraum",
                "desc": "Ein noch unbesuchter Raum.",
                "exits": {"south": "hall"},
            },
        },
        "objects": {
            "brass_key": {
                "id": "brass_key",
                "name": "Messingschlüssel",
                "aliases": ["schlüssel", "schluessel", "key"],
                "location": "foyer",
                "type": "item",
                "movable": True,
                "weight": 0.1,
                "desc": "Ein glänzender Messingschlüssel.",
            },
            "wooden_box": {
                "id": "wooden_box",
                "name": "Holzkiste",
                "aliases": ["kiste", "box"],
                "location": "foyer",
                "type": "container",
                "is_open": False,
                "desc": "Eine kleine Holzkiste.",
            },
            "note_item": {
                "id": "note_item",
                "name": "Zettel",
                "aliases": ["zettel", "notiz"],
                "location": "foyer",
                "type": "item",
                "desc": "Ein kurzer Zettel.",
                "on_examine": [
                    {"type": "learn", "value": "read_note_fact"},
                ],
            },
            "study_door": {
                "id": "study_door",
                "name": "Studiezimmertür",
                "aliases": ["tür", "tuer"],
                "location": "hall",
                "type": "door",
                "linked_exit": "east",
                "is_open": True,
                "is_locked": False,
                "desc": "Eine Holztür.",
            },
        },
        "npcs": [
            {
                "id": "anna",
                "name": "Anna",
                "aliases": ["anna"],
                "desc": "Eine aufmerksame Bibliothekarin.",
                "location": "foyer",
                "behavior_id": "idle",
                "dialogue": {
                    "default": {
                        "greeting": "Guten Tag.",
                        "default": "Ich sortiere nur die Bücher.",
                    }
                },
            }
        ],
        "events": [],
        "combinations": [],
    }
    return validate_game_config(cfg)


class ErgonomicsAndTravelTests(unittest.TestCase):
    def _new_game(self, *, extra_events: list[dict[str, Any]] | None = None) -> tuple[GameState, RuleBasedParser]:
        cfg = copy.deepcopy(_make_test_config())
        if extra_events:
            cfg["events"].extend(copy.deepcopy(extra_events))
        game = GameState(cfg, silent=False)
        parser = RuleBasedParser(game)
        return game, parser

    def test_undo_restores_move_take_and_preserves_rng_and_logs(self) -> None:
        game, parser = self._new_game()
        self.assertFalse(game.can_undo())

        parser.parse("nimm Messingschlüssel")
        self.assertTrue(game.can_undo())
        self.assertEqual(game.objects["brass_key"]["location"], "inventory")
        time_after_take = game.time

        parser.parse("gehe osten")
        self.assertEqual(game.location, "hall")
        self.assertGreater(game.time, time_after_take)

        # Undo movement -> back in foyer, still holding key
        parser.parse("rückgängig")
        self.assertEqual(game.location, "foyer")
        self.assertEqual(game.objects["brass_key"]["location"], "inventory")
        self.assertEqual(game.time, time_after_take)

        # Undo take -> key back on floor, undo stack now empty
        parser.parse("undo")
        self.assertEqual(game.objects["brass_key"]["location"], "foyer")
        self.assertFalse(game.can_undo())

        # Extra undo logs friendly empty message
        start = len(game.logs)
        parser.parse("undo")
        self.assertTrue(any("keinen früheren Zug" in e["text"] for e in game.logs[start:]))

    def test_undo_ignores_read_only_look_but_captures_on_examine_effects(self) -> None:
        game, parser = self._new_game()
        parser.parse("schaue Holzkiste")
        self.assertFalse(game.can_undo())

        parser.parse("untersuche Zettel")
        self.assertIn("read_note_fact", game.knowledge)
        self.assertTrue(game.can_undo())

        parser.parse("undo")
        self.assertNotIn("read_note_fact", game.knowledge)

    def test_undo_during_dialogue_and_after_game_over(self) -> None:
        game, parser = self._new_game()
        parser.parse("rede mit Anna")
        self.assertTrue(game.dialogue_active)
        self.assertTrue(game.can_undo())

        # Inside dialogue, 'undo' restores pre-dialogue state cleanly
        from engine.action_dispatcher import ActionDispatcher

        ActionDispatcher.dialogue_step(game, "undo")
        self.assertFalse(game.dialogue_active)
        self.assertIsNone(game.dialogue_partner)

        # Simulate lethal action with undo snapshot
        game.push_undo_snapshot()
        game.game_over = True
        parser.parse("undo")
        self.assertFalse(game.game_over)

    def test_autosave_helper_writes_atomically_to_custom_dir(self) -> None:
        game, _parser = self._new_game()
        with tempfile.TemporaryDirectory() as tmpdir:
            ok = SystemHandler.autosave(game, slot="autosave", save_dir=tmpdir, announce=True)
            self.assertTrue(ok)
            path = os.path.join(tmpdir, "autosave.json")
            self.assertTrue(os.path.isfile(path))
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["location"], "foyer")
            self.assertTrue(any("autosave.json" in e["text"] for e in game.logs))

    def test_fast_travel_visited_only_and_interrupted_by_door_or_alarm(self) -> None:
        game, parser = self._new_game()
        # Unvisited room is rejected (anti-spoiler)
        start = len(game.logs)
        parser.parse("gehe zu Geheimraum")
        self.assertEqual(game.location, "foyer")
        self.assertTrue(any("keinen besuchten Ort" in e["text"] for e in game.logs[start:]))

        # Visit hall and study manually, then return to foyer
        parser.parse("gehe osten")
        parser.parse("gehe osten")
        self.assertEqual(game.location, "study")
        parser.parse("gehe westen")
        parser.parse("gehe westen")
        self.assertEqual(game.location, "foyer")
        t_before = game.time

        # Fast-travel back to Arbeitszimmer (2 steps)
        start = len(game.logs)
        parser.parse("gehe zu Arbeitszimmer")
        self.assertEqual(game.location, "study")
        self.assertEqual(game.time - t_before, 2)
        self.assertTrue(any("2 Schritte" in e["text"] for e in game.logs[start:]))

        # Close study_door and try travelling from foyer -> blocked
        parser.parse("gehe zu Foyer")
        game.objects["study_door"]["is_open"] = False
        start = len(game.logs)
        parser.parse("gehe zu Arbeitszimmer")
        self.assertEqual(game.location, "foyer")
        self.assertTrue(any("versperrt" in e["text"] for e in game.logs[start:]))

        # Open door again, add alarm event in hall -> fast travel pauses in hall
        game.objects["study_door"]["is_open"] = True
        game.events.load_events(
            [
                {
                    "id": "hall_alarm",
                    "trigger": "location",
                    "location": "hall",
                    "title": "ALARM",
                    "description": "Ein Alarm schrillt im Flur!",
                }
            ]
        )
        start = len(game.logs)
        parser.parse("gehe zu Arbeitszimmer")
        self.assertEqual(game.location, "hall")
        self.assertTrue(any("hältst du bei Flur inne" in e["text"] for e in game.logs[start:]))

    def test_pronouns_objects_and_npcs(self) -> None:
        game, parser = self._new_game()
        # No prior reference -> friendly prompt
        start = len(game.logs)
        parser.parse("nimm es")
        self.assertTrue(any("Worauf genau" in e["text"] for e in game.logs[start:]))

        # Object pronoun chain: look -> open -> take
        parser.parse("untersuche Holzkiste")
        self.assertEqual(game.last_subject_id, "wooden_box")
        parser.parse("öffne sie")
        self.assertTrue(game.objects["wooden_box"]["is_open"])

        parser.parse("untersuche Messingschlüssel")
        parser.parse("nimm es")
        self.assertEqual(game.objects["brass_key"]["location"], "inventory")

        # Person pronoun: examine Anna -> talk to her
        parser.parse("untersuche Anna")
        self.assertEqual(game.last_npc_id, "anna")
        parser.parse("rede mit ihr")
        self.assertTrue(game.dialogue_active)
        self.assertEqual(game.dialogue_partner["id"], "anna")  # type: ignore[index]

    def test_repeat_command_and_rule_parser_chaining(self) -> None:
        game, parser = self._new_game()
        start = len(game.logs)
        parser.parse("nochmal")
        self.assertTrue(any("keinen vorherigen Befehl" in e["text"] for e in game.logs[start:]))

        parser.parse("warte")
        t_after_wait = game.time
        parser.parse("g")
        self.assertEqual(game.time, t_after_wait + 10)

        # Chain splitting utility
        self.assertEqual(
            split_command_chain("nimm Messingschlüssel; gehe osten, dann warte"),
            ["nimm Messingschlüssel", "gehe osten", "warte"],
        )

        # Chain executes sequentially and reverts in ONE undo step
        game, parser = self._new_game()
        parser.parse("nimm Messingschlüssel; gehe osten, dann gehe osten")
        self.assertEqual(game.objects["brass_key"]["location"], "inventory")
        self.assertEqual(game.location, "study")
        parser.parse("undo")
        self.assertEqual(game.objects["brass_key"]["location"], "foyer")
        self.assertEqual(game.location, "foyer")

        # Chain aborts on error
        game, parser = self._new_game()
        parser.parse("gehe norden; nimm Messingschlüssel")
        self.assertEqual(game.objects["brass_key"]["location"], "foyer")

    def test_spacy_parser_routes_repeat_undo_and_chains(self) -> None:
        game, _rule = self._new_game()
        spacy_parser = SpacyParser(game)
        spacy_parser.parse("nimm Messingschlüssel; gehe osten")
        self.assertEqual(game.objects["brass_key"]["location"], "inventory")
        self.assertEqual(game.location, "hall")

        spacy_parser.parse("undo")
        self.assertEqual(game.objects["brass_key"]["location"], "foyer")
        self.assertEqual(game.location, "foyer")

        spacy_parser.parse("nochmal")
        self.assertEqual(game.objects["brass_key"]["location"], "inventory")
        self.assertEqual(game.location, "hall")

    def test_noop_commands_do_not_pollute_undo_stack_and_travel_messages(self) -> None:
        game, parser = self._new_game()
        # Move to hall (real state change)
        parser.parse("gehe osten")
        self.assertEqual(game.location, "hall")
        depth_after_move = len(game.undo_stack)

        # Failed / no-op commands must NOT push onto undo_stack
        start = len(game.logs)
        parser.parse("gehe zu Geheimraum")
        self.assertTrue(
            any("namens 'geheimraum'" in e["text"].lower() for e in game.logs[start:]),
            "Expected stripped room name without leading 'zu '",
        )
        parser.parse("gehe süden")
        parser.parse("nimm es")
        parser.parse("rede mit Niemand")
        self.assertEqual(len(game.undo_stack), depth_after_move)

        # Single undo reverts directly back to foyer!
        parser.parse("rückgängig")
        self.assertEqual(game.location, "foyer")

        # 1-step fast-travel uses singular '1 Schritt'
        parser.parse("gehe osten")
        parser.parse("gehe westen")
        start = len(game.logs)
        parser.parse("gehe zu Flur")
        self.assertTrue(any("(1 Schritt)" in e["text"] for e in game.logs[start:]))


if __name__ == "__main__":
    unittest.main()
