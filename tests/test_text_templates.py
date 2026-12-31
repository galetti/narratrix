from __future__ import annotations

import copy
from typing import Any
import unittest

from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.handlers.exploration import ExplorationHandler
from engine.schema import ConfigurationError, validate_game_config
from engine.text_template import (
    TemplateSyntaxError,
    extract_bare_room_placeholders,
    parse_inline_condition,
    render_text_template,
    validate_snippet_registry,
    validate_text_template,
)


def _base_config() -> dict[str, Any]:
    return {
        "meta": {
            "id": "tpl_test",
            "name": "Template Test Chapter",
            "start_room": "dock",
            "clock_start_minutes": 480,
        },
        "settings": {"weather": "rain"},
        "rooms": {
            "dock": {
                "id": "dock",
                "name": "Alter Steg",
                "desc": "Am {dock} riecht es nach Salz. Zeit: {time}, Wetter: {weather}.",
                "exits": {"north": "cabin"},
            },
            "cabin": {
                "id": "cabin",
                "name": "Kajüte",
                "desc": "Eine enge Kajüte.",
                "dark": True,
                "exits": {"south": "dock"},
            },
        },
        "objects": {
            "brass_lantern": {
                "id": "brass_lantern",
                "name": "Messinglaterne",
                "type": "item",
                "location": "dock",
                "lit": True,
                "is_light_source": True,
                "passive_effects": [
                    {"trait": "smells_of_kerosene", "condition": {"type": "inventory", "item": "brass_lantern"}}
                ],
            },
            "sea_chest": {
                "id": "sea_chest",
                "name": "Seekiste",
                "type": "container",
                "location": "dock",
                "is_open": False,
                "is_locked": True,
                "passive_effects": [],
            },
            "silver_coin": {
                "id": "silver_coin",
                "name": "Silbermünzen",
                "type": "item",
                "location": "inventory",
                "is_resource": True,
                "count": 12,
            },
        },
        "npcs": [
            {
                "id": "bob",
                "name": "Kapitän Bob",
                "location": "dock",
                "state": "default",
                "dialogue": {
                    "default": {
                        "greeting": (
                            "@if rel:bob.trust >= 25: Schön dich zu sehen ({time})!"
                            "@elif weather:rain: Scheußliches Wetter."
                            "@else: Was willst du?"
                            "@endif"
                        ),
                        "default": "Nicht jetzt.",
                        "clue": {
                            "label": "Hinweis",
                            "text": (
                                "@if knows:seen_ledger and not dark:"
                                " Das Hauptbuch nennt {clock:suspicion.ratio}."
                                "@else:"
                                " @include cautious_reply(speaker=\"Bob\")"
                                "@endif"
                            ),
                        },
                    }
                },
            }
        ],
        "relationships": [
            {"source": "bob", "target": "player", "trust": 15, "suspicion": 5, "tags": ["veteran"]},
        ],
        "clocks": {
            "suspicion": {
                "name": "Argwohn",
                "max": 4,
                "initial": 1,
                "active": True,
                "on_threshold": [
                    {"at": 2, "message": "Argwohn in {room}: {clock:suspicion.ratio}."}
                ],
                "complete_message": "Alarm in {room} bei {time}!",
            }
        },
        "quests": {
            "find_log": {
                "title": "Logbuch finden",
                "stages": {0: "Start", 1: "Gefunden"},
                "auto_start": True,
            }
        },
        "events": [
            {
                "id": "dock_splash",
                "trigger": "manual",
                "message": "Wellen schlagen gegen {room} (Stabilität {stability}%).",
            }
        ],
        "snippets": {
            "cautious_reply": {
                "defaults": {"speaker": "Jemand", "tone": "kühl"},
                "text": (
                    "{speaker} mustert dich ({tone}). <>\n"
                    "@if param:tone == \"herzlicher\":\n"
                    "Vielleicht hilft man dir.<>\n"
                    "@else:\n"
                    "Nichts für fremde Ohren.<>\n"
                    "@endif"
                ),
            },
            "weather_tail": "@if weather:rain: Regen trommelt aufs Holz.@endif",
        },
        "combinations": [],
    }


class TestTextTemplates(unittest.TestCase):
    def test_inline_and_multiline_if_elif_else(self) -> None:
        cfg = _base_config()
        game = GameState(validate_game_config(cfg), silent=True)

        inline_tpl = (
            "@if weather:storm: Orkan!@elif weather:rain: Dauerregen.@else: Klarer Himmel.@endif"
        )
        self.assertEqual(game.render_text(inline_tpl), "Dauerregen.")

        multiline_tpl = (
            "Vorwort.\n"
            "@if knows:secret_code:\n"
            "  @if rel:bob.trust >= 10:\n"
            "Vertrauter Code bekannt.\n"
            "  @endif\n"
            "@else:\n"
            "Kein Code bekannt.\n"
            "@endif\n"
            "Nachwort."
        )
        self.assertEqual(
            game.render_text(multiline_tpl),
            "Vorwort.\nKein Code bekannt.\nNachwort.",
        )
        game.add_knowledge("secret_code")
        self.assertEqual(
            game.render_text(multiline_tpl),
            "Vorwort.\nVertrauter Code bekannt.\nNachwort.",
        )

    def test_boolean_condition_compiler_and_simulation_predicates(self) -> None:
        cfg = _base_config()
        game = GameState(validate_game_config(cfg), silent=True)

        self.assertTrue(
            game.events.evaluate_condition(parse_inline_condition("rel:bob.trust >= 15 and not dark"))
        )
        self.assertTrue(
            game.events.evaluate_condition(parse_inline_condition("rel:bob.tag:veteran and (clock:suspicion == 1 or stability < 50)"))
        )
        self.assertTrue(
            game.events.evaluate_condition(parse_inline_condition("obj:sea_chest.is_locked and not obj:sea_chest.is_open"))
        )
        self.assertTrue(
            game.events.evaluate_condition(parse_inline_condition("npc_here:bob and npc_at:bob@dock and npc_state:bob.default"))
        )
        self.assertTrue(
            game.events.evaluate_condition(parse_inline_condition("quest:find_log.inactive and resource:silver_coin >= 10"))
        )
        game.quests.start_quest("find_log")
        self.assertTrue(
            game.events.evaluate_condition(parse_inline_condition("quest:find_log.active and resource:silver_coin >= 10"))
        )
        self.assertFalse(
            game.events.evaluate_condition(parse_inline_condition("trait:smells_of_kerosene"))
        )
        game.objects["brass_lantern"]["location"] = "inventory"
        self.assertTrue(
            game.events.evaluate_condition(parse_inline_condition("trait:smells_of_kerosene"))
        )

    def test_glue_operator_and_expressions(self) -> None:
        cfg = _base_config()
        game = GameState(validate_game_config(cfg), silent=True)

        text_space = "Erster Satz. <>\n   Zweiter Satz.\n<> Dritter Satz."
        self.assertEqual(
            game.render_text(text_space),
            "Erster Satz. Zweiter Satz. Dritter Satz.",
        )

        text_tight = "Schiffs<>\nplanke"
        self.assertEqual(game.render_text(text_tight), "Schiffsplanke")

        expr_text = (
            "Raum={room}, Zeit={time}, Zug={turn}, NPC={npc_name:bob}, "
            "Kiste={obj:sea_chest}, Geld={resource:silver_coin}, "
            "Vertrauen={rel:bob.trust}, Haltung={rel:bob.attitude}, "
            "Uhr={clock:suspicion.ratio}, Legacy={npc}"
        )
        rendered = game.render_text(expr_text)
        self.assertIn("Raum=Alter Steg", rendered)
        self.assertIn("Zeit=08:00", rendered)
        self.assertIn("Zug=0", rendered)
        self.assertIn("NPC=Kapitän Bob", rendered)
        self.assertIn("Kiste=Seekiste [VERSCHLOSSEN]", rendered)
        self.assertIn("Geld=12", rendered)
        self.assertIn("Vertrauen=15", rendered)
        self.assertIn("Haltung=neutral", rendered)
        self.assertIn("Uhr=1/4", rendered)
        self.assertIn("Legacy={npc}", rendered)

    def test_parameterized_snippets_and_include(self) -> None:
        cfg = _base_config()
        game = GameState(validate_game_config(cfg), silent=True)

        res_default = game.render_text("@include cautious_reply")
        self.assertEqual(res_default, "Jemand mustert dich (kühl). Nichts für fremde Ohren.")

        res_custom = game.render_text('{snippet:cautious_reply(speaker="Bob", tone="herzlicher")}')
        self.assertEqual(res_custom, "Bob mustert dich (herzlicher). Vielleicht hilft man dir.")

    def test_engine_integration_paths(self) -> None:
        cfg = _base_config()
        cfg["rooms"]["dock"]["desc"] = (
            "Am {sea_chest} ({time}, {weather}). <>\n{snippet:weather_tail}"
        )
        cfg["objects"]["sea_chest"]["desc"] = (
            "@if obj:sea_chest.is_locked: Fest verschlossen.@else: Offen.@endif"
        )
        game = GameState(validate_game_config(cfg), silent=False)

        room_desc = game.render_room_desc("dock")
        self.assertEqual(
            room_desc,
            "Am Seekiste [VERSCHLOSSEN] (08:00, rain). Regen trommelt aufs Holz.",
        )
        self.assertEqual(game.render_object_desc(game.objects["sea_chest"]), "Fest verschlossen.")

        bob = game.npcs[0]
        game.dialogue_system.start_dialogue(bob)
        game.dialogue_system.handle_selection(bob["dialogue"]["default"]["clue"], topic_key="clue")
        logs = [entry["text"] for entry in game.get_logs()]
        self.assertTrue(any("Scheußliches Wetter." in line for line in logs))
        self.assertTrue(any("Bob mustert dich (kühl). Nichts für fremde Ohren." in line for line in logs))

        game.add_knowledge("seen_ledger")
        facts = game.dialogue_system._known_facts_for_npc(bob)
        self.assertIn("Das Hauptbuch nennt 1/4.", facts)
        self.assertNotIn("@if", " ".join(facts))

        game.effects.process({"type": "message", "message": "Status: {room} ({clock:suspicion.ratio})"})
        self.assertEqual(game.get_logs()[-1]["text"], "Status: Alter Steg (1/4)")

        game.events.trigger_event_by_id("dock_splash")
        self.assertIn("Alter Steg (Stabilität 100%)", game.get_logs()[-1]["text"])

        game.clocks.tick("suspicion", delta=1)
        self.assertTrue(any("Argwohn in Alter Steg: 2/4." in entry["text"] for entry in game.get_logs()))

    def test_validation_rejects_py_cycles_and_broken_templates(self) -> None:
        for forbidden in (
            "@py: import os @endpy",
            "@py x = 1",
            "@python print(1)",
            "@exec danger",
            "@unknown_directive foo",
            "@if dark: ohne ende",
            "nur ein @endif",
            "@include missing_snippet",
            "Hallo {snippet:missing_snippet}",
            "@if rel:missing_npc.trust >= 10: hi@endif",
        ):
            with self.subTest(tpl=forbidden):
                cfg = _base_config()
                cfg["rooms"]["dock"]["desc"] = forbidden
                with self.assertRaises((TemplateSyntaxError, ConfigurationError)):
                    validate_game_config(copy.deepcopy(cfg))

        # Emails must not be mistaken for directives
        self.assertEqual(validate_text_template("Kontakt: info@maupiti.example"), [])

        # Snippet cycles must be rejected statically
        with self.assertRaises(TemplateSyntaxError):
            validate_snippet_registry(
                {
                    "a": "@include b",
                    "b": "{snippet:a}",
                }
            )

    def test_room_placeholder_extractor_keeps_missing_check_intact(self) -> None:
        placeholders = extract_bare_room_placeholders(
            "Hier steht {sea_chest} um {time} bei {weather}, plus {missing_placeholder_xyz}."
        )
        self.assertEqual(placeholders, ["sea_chest", "missing_placeholder_xyz"])

        game = GameState(validate_game_config(_base_config()), silent=True)
        self.assertEqual(
            render_text_template(game, "Mail an info@example.com im {room}"),
            "Mail an info@example.com im Alter Steg",
        )

    def test_listen_caught_reaction_and_meta_intro_render_templates(self) -> None:
        cfg = _base_config()
        cfg["meta"]["intro"] = "@if weather:rain: Regen trommelt um {time} auf den {room}.@endif"
        cfg["rooms"]["dock"]["exits"] = {"north": "cabin"}
        cfg["objects"]["cabin_door"] = {
            "id": "cabin_door",
            "name": "Kajütentür",
            "type": "fixture",
            "location": "dock",
            "linked_exit": "north",
            "is_open": True,
            "openable": True,
        }
        cfg["objects"]["crate"] = {
            "id": "crate",
            "name": "Frachtkiste",
            "type": "container",
            "location": "dock",
            "private": True,
            "owner": "bob",
            "is_open": False,
        }
        cfg["npcs"][0]["dialogue"]["default"]["caught_snooping"] = {
            "text": "@if weather:rain: Finger weg von {target} bei diesem Sauwetter ({time})!@endif"
        }
        cfg["events"].append(
            {
                "id": "cabin_noise",
                "trigger": "condition",
                "condition": {"type": "knowledge", "value": "listen_active"},
                "origin_id": "cabin",
                "volume": 0.9,
                "sound_msg": "Im Nebenraum flüstert man bei {weather} ({time}).",
            }
        )
        game = GameState(validate_game_config(cfg), silent=False)
        self.assertIn("Regen trommelt um 08:00 auf den Alter Steg.", game.get_logs()[0]["text"])

        game.add_knowledge("listen_active")
        start_idx = len(game.get_logs())
        ExplorationHandler.listen(game, [])
        listen_logs = [entry["text"] for entry in game.get_logs()[start_idx:]]
        self.assertTrue(any("Im Nebenraum flüstert man bei rain (08:00)." in line for line in listen_logs))

        start_idx = len(game.get_logs())
        CommonHandler.check_observed_action(game, game.objects["crate"], "open")
        caught_logs = [entry["text"] for entry in game.get_logs()[start_idx:]]
        self.assertTrue(any("Finger weg von Frachtkiste bei diesem Sauwetter" in line for line in caught_logs))

    def test_snippet_dag_explosion_recursion_limits_and_linear_glue(self) -> None:
        from engine.text_template import _apply_glue, parse_inline_condition

        # 1. Exponential snippet DAG ("Billion Laughs") rejected statically and bounded at runtime
        dag_snippets = {
            f"s{i}": " ".join([f"@include s{i + 1}"] * 4)
            for i in range(6)
        }
        dag_snippets["s6"] = "boom"
        with self.assertRaises(TemplateSyntaxError):
            validate_snippet_registry(dag_snippets)

        cfg = _base_config()
        cfg["snippets"] = dag_snippets
        game = GameState(cfg, silent=True)
        rendered = render_text_template(game, "@include s0")
        self.assertLessEqual(len(rendered), 100_000)

        # 2. Deeply nested conditions and @if blocks fail cleanly with TemplateSyntaxError
        with self.assertRaises(TemplateSyntaxError):
            parse_inline_condition(("not " * 40) + "dark")
        with self.assertRaises(TemplateSyntaxError):
            parse_inline_condition(("(" * 40) + "dark" + (")" * 40))
        deep_if = ("@if dark: " * 30) + "x" + ("@endif" * 30)
        with self.assertRaises(TemplateSyntaxError):
            validate_text_template(deep_if)

        # 3. Linear glue matches expected edge cases and handles 5,000 markers quickly
        self.assertEqual(_apply_glue("A <>   <> B"), "A B")
        self.assertEqual(_apply_glue("A\n   <>   \nB"), "A B")
        self.assertEqual(_apply_glue("A<><>B"), "AB")
        self.assertEqual(_apply_glue("A <>   \n"), "A")
        many = ("wort <>\n   ") * 5000 + "ende"
        glued = _apply_glue(many)
        self.assertTrue(glued.startswith("wort wort "))
        self.assertTrue(glued.endswith(" ende"))

    def test_wave2_crlf_visited_stage_and_unknown_snippet_args(self) -> None:
        cfg = _base_config()
        cfg["rooms"]["dock"]["desc"] = "@if dark:\r\nDunkel.\r\n@else:\r\nHell.\r\n@endif"
        cfg["objects"]["sea_chest"]["desc"] = (
            "@if quest:main_case.visited_stage == 0: Bekannt.@endif"
        )
        cfg["quests"] = {
            "main_case": {
                "title": "Main Case",
                "stages": {0: {"desc": "Start"}},
                "start_stage": 0,
            }
        }
        game = GameState(validate_game_config(copy.deepcopy(cfg)), silent=True)
        game.quests.start_quest("main_case")
        self.assertEqual(game.render_room_desc("dock"), "\r\nHell.\r\n")
        self.assertEqual(game.render_object_desc(game.objects["sea_chest"]), "Bekannt.")

        bad_cfg = _base_config()
        bad_cfg["rooms"]["dock"]["desc"] = '{snippet:cautious_reply(bogus="x")}'
        with self.assertRaises((TemplateSyntaxError, ConfigurationError)):
            validate_game_config(bad_cfg)


if __name__ == "__main__":
    unittest.main()
