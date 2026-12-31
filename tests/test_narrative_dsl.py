from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
from typing import Any
import unittest

from engine.analysis import validate_narrative_trees
from engine.game_state import GameState
from engine.narrative_dsl import (
    DSLCompileError,
    compile_dialogue_dsl,
    compile_narrative_dsl,
    compile_tree_dsl,
)
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader


def _base_config() -> dict[str, Any]:
    return {
        "meta": {
            "id": "dsl_test",
            "name": "DSL Test Chapter",
            "start_room": "dock",
            "clock_start_minutes": 480,
        },
        "settings": {"weather": "rain"},
        "rooms": {
            "dock": {
                "id": "dock",
                "name": "Alter Steg",
                "desc": "Am Steg liegen Taue.",
                "exits": {"north": "saloon"},
            },
            "saloon": {
                "id": "saloon",
                "name": "Salon",
                "desc": "Im Salon brennt eine Lampe.",
                "exits": {"south": "dock"},
            },
        },
        "objects": {
            "sea_chest": {
                "id": "sea_chest",
                "name": "Seekiste",
                "type": "container",
                "location": "saloon",
                "is_open": False,
                "is_locked": True,
            },
            "brass_key": {
                "id": "brass_key",
                "name": "Messingschlüssel",
                "type": "item",
                "location": "void",
            },
        },
        "npcs": [
            {
                "id": "bob",
                "name": "Kapitän Bob",
                "location": "dock",
                "state": "default",
                "dialogue": {},
            },
            {
                "id": "maguy",
                "name": "Maguy",
                "location": "saloon",
                "state": "default",
                "dialogue": {"default": {"greeting": "Willkommen."}},
            },
        ],
        "relationships": [
            {"source": "bob", "target": "player", "trust": 10, "suspicion": 0},
        ],
        "clocks": {
            "suspicion": {"title": "Argwohn", "max": 4, "initial": 0, "active": True},
        },
        "quests": {
            "ep1_case": {
                "title": "Der Fall",
                "stages": {0: "Beginn", 1: "Fortschritt"},
                "start_stage": 0,
            }
        },
        "events": [
            {"id": "storm_bell", "trigger": "manual", "message": "Die Hafenglocke läutet."},
        ],
        "snippets": {
            "rain_remark": "@if weather:rain: Draußen peitscht der Regen.@else: Still am Kai.@endif",
        },
        "combinations": [],
    }


class TestNarrativeDSL(unittest.TestCase):
    def test_dialogue_dsl_sticky_onetime_greetings_and_effects(self) -> None:
        cfg = _base_config()
        cfg["npcs"][0]["dialogue_dsl"] = """
greeting: Ahoi, Detektiv.
greeting priority=20 if rel:bob.trust >= 25: Willkommen an Deck! ({time})
default: Keine Zeit für Rätselraten.
caught_stealing: Finger weg von {target}!

+ ask_weather "Wetterlage" keywords="wetter, regen, sturm" intent="Ask Bob about weather":
  @include rain_remark
  Das Barometer fällt weiter.

* secret_tip label="Vertraulicher Hinweis" keywords="geheimnis, schlüssel" if rel:bob.trust >= 10:
  Hier, nimm den Ersatzschlüssel.
  > receive_item brass_key
  > rel bob trust +20 attitude=friendly add_tag=helped
  > clock suspicion +1
  > quest ep1_case start
  > quest ep1_case stage 1
  > update_object sea_chest is_locked=false
  > learn bob_gave_tip
"""
        validated = validate_game_config(cfg)
        game = GameState(validated, silent=False)
        bob = game.npcs[0]

        game.dialogue_system.start_dialogue(bob)
        visible_before, _ = game.dialogue_system.get_visible_topics(bob)
        keys_before = [k for k, _ in visible_before]
        self.assertEqual(keys_before, ["ask_weather", "secret_tip"])

        game.dialogue_system.handle_selection(visible_before[1][1], topic_key="secret_tip")

        self.assertTrue(game.events.evaluate_condition({"type": "inventory", "item": "brass_key"}))
        self.assertEqual(game.relationships.get("bob", "player")["trust"], 30)
        self.assertEqual(game.relationships.get("bob", "player")["attitude"], "friendly")
        self.assertIn("helped", game.relationships.get("bob", "player")["tags"])
        self.assertEqual(game.clocks.get_state("suspicion")["current"], 1)
        self.assertEqual(game.quests.states["ep1_case"]["stage"], 1)
        self.assertFalse(game.objects["sea_chest"]["is_locked"])
        self.assertIn("bob_gave_tip", game.knowledge)

        # Sticky remains visible, one-time `* secret_tip` vanishes after first selection
        visible_after, _ = game.dialogue_system.get_visible_topics(bob)
        self.assertEqual([k for k, _ in visible_after], ["ask_weather"])

        # Sticky renders inline snippet from Abschnitt 2.1
        game.dialogue_system.handle_selection(visible_after[0][1], topic_key="ask_weather")
        logs = [e["text"] for e in game.get_logs()]
        self.assertTrue(any("Draußen peitscht der Regen." in line for line in logs))

        # High-priority greeting triggers now that bob trust == 30 >= 25
        game.dialogue_system.end_dialogue()
        game.dialogue_system.start_dialogue(bob)
        logs = [e["text"] for e in game.get_logs()]
        self.assertTrue(any("Willkommen an Deck! (08:00)" in line for line in logs))

        # One-time topic stays hidden across Save/Load roundtrip
        saved = game.serialize_state()
        reloaded = GameState(validate_game_config(_base_config() | {"npcs": copy.deepcopy(cfg["npcs"])}), silent=True)
        # Keep compiled DSL dialogue on reloaded config
        reloaded = GameState(copy.deepcopy(validated), silent=True)
        self.assertTrue(reloaded.deserialize_state(saved, allow_chapter_mismatch=False))
        visible_reloaded, _ = reloaded.dialogue_system.get_visible_topics(reloaded.npcs[0])
        self.assertEqual([k for k, _ in visible_reloaded], ["ask_weather"])

    def test_narrative_tree_dsl_validation_and_runtime_transitions(self) -> None:
        cfg = _base_config()
        cfg["narrative_trees_dsl"] = """
:: tree dock_intrusion title="Eindringling am Kai" auto_start carry_over
  :: node idle
    -> alert id=spot_intruder priority=100 if knows:spotted and not in:saloon
      origin_id: dock
      volume: 0.8
      sound_msg: Schritte knarren auf den Planken des Stegs!
      muffled_msg: Leise Schritte von draußen.
      message: Du hörst Bewegung am Steg.
      quest_update: ep1_case 1
      > clock suspicion +1
      > learn intruder_seen
  :: node alert
    on_enter:
      message: Der Eindringling hält inne.
      > trigger_event storm_bell
    -> escaped priority=50 if time_in_node >= 5
      > weather storm
  :: node escaped terminal outcome="escaped"
    on_enter:
      message: Der Unbekannte verschwindet im Regen.
"""
        validated = validate_game_config(cfg)
        self.assertEqual(validate_narrative_trees(validated), [])

        game = GameState(validated, silent=False)
        self.assertEqual(game.trees.states["dock_intrusion"]["active_node"], "idle")

        game.add_knowledge("spotted")
        game.trees.update()
        self.assertEqual(game.trees.states["dock_intrusion"]["active_node"], "alert")
        self.assertIn("intruder_seen", game.knowledge)
        self.assertTrue(game.events.evaluate_condition({"type": "event_triggered", "event": "storm_bell"}))
        self.assertEqual(game.clocks.get_state("suspicion")["current"], 1)

        game.tick(5)
        self.assertEqual(game.trees.states["dock_intrusion"]["status"], "completed")
        self.assertEqual(game.trees.states["dock_intrusion"]["outcome"], "escaped")
        self.assertEqual(game.weather, "storm")

    def test_macros_and_multi_state_dialogue(self) -> None:
        dsl = """
:: macro courtesy_topics(topic_id, label="Höflich fragen", hint="Nichts Neues.")
  + {topic_id} "{label}" keywords="stadt, insel":
    {hint}
    > learn asked_{topic_id}

:: dialogue bob.default
  greeting: Hallo.
  @include courtesy_topics(topic_id="harbor", label="Nach dem Hafen fragen", hint="Die Brisban ankert draußen.")

:: state alert
  greeting: Halt! Wer da?!
  * surrender "Hände hoch":
    Schon gut, beruhigen Sie sich.
    > state default
"""
        compiled = compile_narrative_dsl(dsl, source_name="macros.ndsl")
        self.assertIn("default", compiled["dialogues"]["bob"])
        self.assertIn("alert", compiled["dialogues"]["bob"])
        self.assertEqual(
            compiled["dialogues"]["bob"]["default"]["harbor"]["text"],
            "Die Brisban ankert draußen.",
        )
        self.assertEqual(
            compiled["dialogues"]["bob"]["alert"]["surrender"]["effects"][0],
            {"type": "set_npc_state", "npc": "bob", "value": "default"},
        )

    def test_story_loader_external_ndsl_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            ndsl_path = tmp_path / "extra.ndsl"
            ndsl_path.write_text(
                """
:: dialogue bob
  greeting: Aus externer .ndsl-Datei!
  + inspect "Steg":
    Alles ruhig.
""",
                encoding="utf-8",
            )
            cfg = _base_config()
            cfg["dsl_files"] = ["extra.ndsl"]
            chapter_path = tmp_path / "chapter.json"
            chapter_path.write_text(json.dumps(cfg), encoding="utf-8")

            loaded = StoryLoader.load_chapter(str(chapter_path), raise_on_error=True)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(
                loaded["npcs"][0]["dialogue"]["default"]["greeting"],
                "Aus externer .ndsl-Datei!",
            )

    def test_dsl_safety_rejects_py_cycles_unknown_npc_and_bad_syntax(self) -> None:
        for bad_dsl in (
            ":: dialogue bob\n@py: import os\n",
            ":: dialogue bob\n  + a:\n    @python\n",
            ":: macro a\n  @include b\n:: macro b\n  @include a\n:: dialogue bob\n  @include a\n",
            ":: dialogue bob\n  @include missing_macro\n",
            ":: dialogue bob\n  + empty_topic:\n",
            ":: tree broken\n  :: node n1\n    -> n2\n      > unknown_effect foo\n",
        ):
            with self.subTest(dsl=bad_dsl):
                with self.assertRaises(DSLCompileError):
                    compile_narrative_dsl(bad_dsl, source_name="bad.ndsl")

        cfg_unknown_npc = _base_config()
        cfg_unknown_npc["dsl"] = ":: dialogue nobody\n  greeting: Hi.\n"
        with self.assertRaises(ConfigurationError):
            validate_game_config(cfg_unknown_npc)

        cfg_bad_tree = _base_config()
        cfg_bad_tree["narrative_trees_dsl"] = """
:: tree dead_end_tree
  :: node start
    -> dead
  :: node dead
    desc: Keine Ausgänge und kein terminal!
"""
        loaded_bad = validate_game_config(cfg_bad_tree)
        self.assertTrue(validate_narrative_trees(loaded_bad))

        with self.assertRaises(DSLCompileError):
            compile_tree_dsl(":: dialogue bob\n  greeting: Nein\n")
        with self.assertRaises(DSLCompileError):
            compile_dialogue_dsl(":: tree t\n  :: node n terminal\n", npc_id="bob")

    def test_dsl_macro_dag_expansion_budget_raises_compile_error(self) -> None:
        lines: list[str] = []
        for idx in range(6):
            lines.append(f":: macro m{idx}")
            for _ in range(4):
                lines.append(f"  @include m{idx + 1}")
        lines.extend([":: macro m6", "  Hallo.", ":: dialogue bob", "  greeting:", "    @include m0"])
        with self.assertRaises(DSLCompileError):
            compile_narrative_dsl("\n".join(lines), source_name="dag.ndsl")

    def test_wave2_inline_macros_in_dsl_files_and_missing_default_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "ext.ndsl").write_text(
                ":: dialogue bob\n  + shared:\n    @include inline_macro\n",
                encoding="utf-8",
            )
            cfg = _base_config()
            cfg["dsl"] = ":: macro inline_macro\n  Shared Macro Text!\n"
            cfg["dsl_files"] = ["ext.ndsl"]
            chapter_path = tmp_path / "chapter.json"
            chapter_path.write_text(json.dumps(cfg), encoding="utf-8")

            loaded = StoryLoader.load_chapter(str(chapter_path), raise_on_error=True)
            assert loaded is not None
            self.assertEqual(
                loaded["npcs"][0]["dialogue"]["default"]["shared"]["text"],
                "Shared Macro Text!",
            )

        bad_state_cfg = _base_config()
        bad_state_cfg["npcs"][0] = {
            "id": "bob",
            "name": "Bob",
            "desc": "Stegwart.",
            "location": "dock",
            "state": "alert",
            "states": {"alert": {"dialogue": {"greeting": "Achtung!"}}},
        }
        bad_state_cfg["dsl"] = ":: dialogue bob\n  greeting: Hallo.\n"
        with self.assertRaises((ConfigurationError, DSLCompileError)):
            validate_game_config(bad_state_cfg)


if __name__ == "__main__":
    unittest.main()
