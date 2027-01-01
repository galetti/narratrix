from __future__ import annotations

import ast
import copy
import io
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


class RuleBasedParserTests(unittest.TestCase):
    game_config: dict[str, Any]
    ep1_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert config is not None and ep1 is not None
        cls.game_config = config
        cls.ep1_config = ep1

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config))
        self.parser = RuleBasedParser(self.game)

    def test_empty_and_punctuation_inputs_are_safe(self) -> None:
        self.parser.parse("")
        self.parser.parse("   ")
        self.parser.parse("...,,,!?;;")
        self.assertEqual(self.game.location, "central_hub")

    def test_short_direction_commands_navigate(self) -> None:
        self.parser.parse("n")
        self.assertEqual(self.game.location, "test_chamber")
        self.parser.parse("s")
        self.assertEqual(self.game.location, "central_hub")

    def test_climb_directional_phrases_use_room_climbable(self) -> None:
        ep1_cfg = copy.deepcopy(self.ep1_config)
        ep1_game = GameState(ep1_cfg, silent=True)
        ep1_parser = RuleBasedParser(ep1_game)

        # In einem Raum ohne Kletterobjekt schlägt "klettere hoch" weiter fehl
        ep1_parser.parse("klettere hoch")
        self.assertEqual(ep1_game.elevation, 0)

        # In der Müllverarbeitung klettern "klettere hoch" und "klettere nach oben" über die Wartungsleiter
        ep1_game.location = "room_outer_waste"
        ep1_parser.parse("klettere hoch")
        self.assertEqual(ep1_game.elevation, 2)

        ep1_parser.parse("klettere nach unten")
        self.assertEqual(ep1_game.elevation, 0)

        ep1_parser.parse("klettere nach oben")
        self.assertEqual(ep1_game.elevation, 2)

        ep1_parser.parse("klettere leiter runter")
        self.assertEqual(ep1_game.elevation, 0)

    def test_canonical_and_synonym_verbs(self) -> None:
        self.parser.parse("schaue")
        self.assertTrue(any("Zentraler Test-Hub" in entry["text"] for entry in self.game.logs))

        self.parser.parse("nimm Greifzange")
        self.assertEqual(self.game.objects["grabber"]["location"], "inventory")

    def test_fuzzy_verb_matching_handles_minor_typos(self) -> None:
        # "inwentar" -> "inventar"
        self.parser.parse("inwentar")
        self.assertTrue(any("Inventar" in entry["text"] for entry in self.game.logs))

        # "nehme" -> "nehmen" -> "take"
        self.parser.parse("nehme Greifzange")
        self.assertEqual(self.game.objects["grabber"]["location"], "inventory")

    def test_pending_interaction_and_disambiguation_forwarding(self) -> None:
        self.game.pending_interaction = {"verb": "use", "args": ["Greifzange"]}
        self.parser.parse("mit Wartungsleiter")
        self.assertIsNone(self.game.pending_interaction)


class HidingSpotAndClockTests(unittest.TestCase):
    def _build_config(self, clock_start_minutes: int | None = 600) -> dict[str, Any]:
        meta: dict[str, Any] = {"start_room": "room_a", "title": "Test"}
        if clock_start_minutes is not None:
            meta["clock_start_minutes"] = clock_start_minutes
        return {
            "meta": meta,
            "rooms": {
                "room_a": {
                    "id": "room_a",
                    "name": "Raum A",
                    "desc": "Ein Schlafzimmer.",
                    "exits": {},
                }
            },
            "objects": {
                "curtain": {
                    "id": "curtain",
                    "name": "Vorhang",
                    "aliases": ["vorhang"],
                    "location": "room_a",
                    "type": "fixture",
                    "hiding_spot": True,
                    "desc": "Ein langer Vorhang.",
                },
                "broken_bed": {
                    "id": "broken_bed",
                    "name": "Kaputtes Bett",
                    "aliases": ["kaputtes bett"],
                    "location": "room_a",
                    "type": "fixture",
                    "hiding_spot": True,
                    "state": "broken",
                    "desc": "Ein eingestürztes Bett.",
                },
            },
            "npcs": [],
            "combinations": [],
            "narrative_matrix": [],
            "events": [],
            "quests": {},
        }

    def test_hiding_spot_fixture_and_broken_state(self) -> None:
        from engine.handlers.exploration import ExplorationHandler
        from engine.handlers.movement import MovementHandler

        game = GameState(self._build_config(), silent=True)
        ExplorationHandler.hide(game, ["vorhang"])
        self.assertEqual(game.hidden_in, "curtain")

        MovementHandler.handle(game, ["raus"])
        self.assertIsNone(game.hidden_in)

        ExplorationHandler.hide(game, ["kaputtes", "bett"])
        self.assertIsNone(game.hidden_in)

    def test_hidden_condition_variants_and_schema_validation(self) -> None:
        cfg = self._build_config()
        game = GameState(cfg, silent=True)

        self.assertFalse(game.events.evaluate_condition({"type": "hidden"}))
        self.assertTrue(game.events.evaluate_condition({"type": "hidden", "not": True}))

        game.hidden_in = "curtain"
        self.assertTrue(game.events.evaluate_condition({"type": "hidden"}))
        self.assertTrue(game.events.evaluate_condition({"type": "hidden", "item": "curtain"}))
        self.assertFalse(game.events.evaluate_condition({"type": "hidden", "item": "broken_bed"}))

        bad_cfg = copy.deepcopy(cfg)
        bad_cfg["events"] = [
            {"id": "bad_hidden", "trigger": "condition", "condition": {"type": "hidden", "item": "missing_obj"}}
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_cfg)

    def test_clock_start_minutes_formatting_and_midnight_wrap(self) -> None:
        game = GameState(self._build_config(clock_start_minutes=600), silent=True)
        self.assertEqual(game.format_time_display(), "10:00")
        self.assertEqual(game.get_snapshot()["time_display"], "10:00")

        game.tick(15)
        self.assertEqual(game.format_time_display(), "10:15")
        self.assertEqual(game.get_snapshot()["time_display"], "10:15")

        late_game = GameState(self._build_config(clock_start_minutes=23 * 60 + 55), silent=True)
        late_game.tick(10)
        self.assertEqual(late_game.format_time_display(), "00:05")

        relative_game = GameState(self._build_config(clock_start_minutes=None), silent=True)
        relative_game.tick(15)
        self.assertEqual(relative_game.format_time_display(), "T+15m")
        self.assertEqual(relative_game.get_snapshot()["time_display"], "T+15m")

    def test_learn_effect_respects_show_knowledge_notifications_config(self) -> None:
        game = GameState(self._build_config(), silent=False)

        start_idx = len(game.logs)
        game.effects.process({"type": "learn", "fact": "secret_clue"})
        self.assertIn("secret_clue", game.knowledge)
        self.assertFalse(
            any("Wissen erhalten" in e["text"] or "secret_clue" in e["text"] for e in game.logs[start_idx:])
        )

        game.config["show_knowledge_notifications"] = True
        start_idx = len(game.logs)
        game.effects.process({"type": "learn", "fact": "another_clue"})
        self.assertIn("another_clue", game.knowledge)
        self.assertTrue(
            any("(Wissen erhalten: another_clue)" in e["text"] for e in game.logs[start_idx:])
        )

        start_idx = len(game.logs)
        game.effects.process({"type": "learn", "fact": "task_internal"})
        self.assertIn("task_internal", game.knowledge)
        self.assertFalse(
            any("Wissen erhalten" in e["text"] for e in game.logs[start_idx:])
        )


class EngineCoreTests(unittest.TestCase):
    ep0: dict[str, Any]
    ep0_arrival: dict[str, Any]
    ep1: dict[str, Any]
    ep2: dict[str, Any]
    ep3: dict[str, Any]
    maupiti_ep1: dict[str, Any]
    maupiti_ep3: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep0 = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep0_arrival = StoryLoader.load_chapter(EP0_ARRIVAL, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        ep2 = StoryLoader.load_chapter(EP2, raise_on_error=True)
        ep3 = StoryLoader.load_chapter(EP3, raise_on_error=True)
        maupiti_ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        maupiti_ep3 = StoryLoader.load_chapter(MAUPITI_EP3, raise_on_error=True)
        assert (
            ep0 is not None
            and ep0_arrival is not None
            and ep1 is not None
            and ep2 is not None
            and ep3 is not None
            and maupiti_ep1 is not None
            and maupiti_ep3 is not None
        )
        cls.ep0 = ep0
        cls.ep0_arrival = ep0_arrival
        cls.ep1 = ep1
        cls.ep2 = ep2
        cls.ep3 = ep3
        cls.maupiti_ep1 = maupiti_ep1
        cls.maupiti_ep3 = maupiti_ep3

    def test_chapters_validate_and_intro_is_loaded(self) -> None:
        validate_game_config(copy.deepcopy(self.ep0))
        validate_game_config(copy.deepcopy(self.ep0_arrival))
        validate_game_config(copy.deepcopy(self.ep1))
        validate_game_config(copy.deepcopy(self.ep2))
        validate_game_config(copy.deepcopy(self.ep3))
        validate_game_config(copy.deepcopy(self.maupiti_ep1))
        self.assertEqual(validate_quest_state_graph(self.maupiti_ep1), [])
        validate_game_config(copy.deepcopy(self.maupiti_ep3))
        self.assertEqual(validate_quest_state_graph(self.maupiti_ep3), [])
        game = GameState(self.ep1)
        texts = [entry["text"] for entry in game.logs]
        self.assertTrue(any("Andockklammern" in text for text in texts))
        self.assertTrue(any("C.O.R.E." in text for text in texts))

    def test_json_chapter_from_world_editor_is_loadable(self) -> None:
        fixture = os.path.join(
            os.path.dirname(__file__), "fixtures", "minimal_chapter.json"
        )
        config = StoryLoader.load_chapter(fixture, raise_on_error=True)
        assert config is not None
        self.assertEqual(config["meta"]["name"], "JSON Fixture")
        self.assertIn("json_room", config["rooms"])

    def test_crafting_consumes_resources_and_spawns_result(self) -> None:
        game = GameState(self.ep0, silent=True)
        game.location = "lower_deck"
        game.objects["scrap_metal_1"]["location"] = "inventory"
        game.objects["wire_coil"]["location"] = "inventory"

        result = game.perform_combine("Metallschrott", "Werkbank")

        self.assertTrue(result.success)
        self.assertEqual(game.objects["scrap_metal_1"]["count"], 1)
        self.assertEqual(game.objects["wire_coil"]["count"], 1)
        self.assertEqual(
            game.objects["improvised_shiv"]["location"], "inventory"
        )
        second = game.perform_combine("Metallschrott", "Werkbank")
        self.assertFalse(second.success)
        self.assertEqual(game.objects["scrap_metal_1"]["count"], 1)

    def test_reward_items_and_explicit_quest_completion(self) -> None:
        game = GameState(self.ep1)
        game.events.trigger_event_by_id("quest_start_rusty")
        game.events.trigger_event_by_id("rusty_shutdown")
        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        reward_entry = sato["dialogue"]["grateful"]["reward"]
        assert isinstance(reward_entry, dict)
        reward = reward_entry["effect"]

        game.effects.process(reward, context_npc=sato)

        self.assertEqual(game.objects["keycard_quarters"]["location"], "inventory")
        self.assertEqual(game.objects["tool_omni"]["location"], "inventory")
        self.assertEqual(
            game.quests.states["noise_pollution"]["status"], "completed"
        )
        self.assertEqual(game.pending_chapter_load, EP2)
        self.assertFalse(game.game_over)

    def test_map_tracks_visited_rooms_and_empty_move_is_safe(self) -> None:
        game = GameState(self.ep1)
        MovementHandler.handle(game, [])
        self.assertEqual(game.logs[-1]["text"], "Wohin willst du gehen?")
        MovementHandler.handle(game, ["east"])
        SystemHandler.map(game, [])

        self.assertTrue(game.rooms["room_outer_docking"]["visited"])
        self.assertTrue(game.rooms["room_inner_corridor_north"]["visited"])
        map_output = "\n".join(entry["text"] for entry in game.logs)
        self.assertIn("Hangar Bay 4", map_output)
        self.assertIn("Innerer Ring (Nord)", map_output)

    def test_object_behavior_is_connected_to_tick(self) -> None:
        config = copy.deepcopy(self.ep0)
        config["objects"]["red_key"]["behavior"] = {
            "type": "random_open_close",
            "chance": 100,
        }
        config["objects"]["red_key"]["is_open"] = False
        game = GameState(config)

        with patch("engine.systems.object_behavior.rng.chance", return_value=True):
            game.tick(1)

        self.assertTrue(game.objects["red_key"]["is_open"])

    def test_save_roundtrip_and_chapter_guard(self) -> None:
        game = GameState(self.ep1)
        MovementHandler.handle(game, ["east"])
        game.events.trigger_event_by_id("quest_start_rusty")
        saved = game.serialize_state()

        restored = GameState(self.ep1, silent=True)
        self.assertTrue(restored.deserialize_state(saved))
        self.assertEqual(restored.location, game.location)
        self.assertEqual(restored.time, game.time)
        self.assertEqual(restored.quests.states, game.quests.states)

        other_chapter = GameState(self.ep0, silent=True)
        with self.assertLogs("engine.game_state", level="ERROR"):
            self.assertFalse(other_chapter.deserialize_state(saved))
        with self.assertRaises(ValueError):
            SystemHandler._save_filename(["../../outside"])

    def test_future_matrix_uses_event_manager_timestamps(self) -> None:
        config = copy.deepcopy(self.ep1)
        config["events"].append(
            {
                "id": "future_test",
                "trigger": "time",
                "trigger_time": 10,
                "origin_id": "room_outer_docking",
                "title": "Zukunft",
            }
        )
        validate_game_config(config)
        game = GameState(config)

        timeline = generate_future_matrix(game, minutes_to_simulate=10, step_size=5)

        self.assertIn(
            "Zukunft",
            timeline[-1]["rooms"]["room_outer_docking"]["events"],
        )

    def test_schema_rejects_key_id_mismatch(self) -> None:
        config = copy.deepcopy(self.ep1)
        config["objects"]["tool_wrench"]["id"] = "wrong_id"
        with self.assertRaises(ConfigurationError):
            validate_game_config(config)

    def test_parser_handles_short_direction_and_hyphenated_commands(self) -> None:
        game = GameState(self.ep0, silent=True)
        parser = SpacyParser(game)
        parser.parse("n")
        self.assertEqual(game.location, "test_chamber")
        parser.parse("s")
        self.assertEqual(game.location, "central_hub")
        parser.parse("gehe nach norden")
        self.assertEqual(game.location, "test_chamber")
        parser.parse("gehe nach süden")
        self.assertEqual(game.location, "central_hub")
        self.assertFalse(any("--" in entry["text"] for entry in game.logs))

    def test_short_direction_without_exit_does_not_raise_ambiguity(self) -> None:
        # 1. Maupiti start room (jerome_cabin) has no 'north' exit and multiple objects containing 'n'
        maupiti_game = GameState(self.maupiti_ep1)
        parser = RuleBasedParser(maupiti_game)
        start_idx = len(maupiti_game.logs)
        parser.parse("n")
        logs_after_parse = [e["text"] for e in maupiti_game.logs[start_idx:]]
        self.assertIn(Texts.MOVE_NO_WAY.format(target="Norden"), logs_after_parse)
        self.assertIsNone(maupiti_game.disambiguation)

        start_idx = len(maupiti_game.logs)
        ActionDispatcher.dispatch(maupiti_game, "n", [])
        logs_after_dispatch = [e["text"] for e in maupiti_game.logs[start_idx:]]
        self.assertIn(Texts.MOVE_NO_WAY.format(target="Norden"), logs_after_dispatch)
        self.assertIsNone(maupiti_game.disambiguation)

        # 2. Known direction without exit must not fall back to climbing a matching object
        config = copy.deepcopy(self.ep0)
        config["rooms"]["central_hub"]["exits"].pop("north", None)
        config["objects"]["wall_ladder"] = {
            "id": "wall_ladder",
            "name": "Wandleiter",
            "aliases": [],
            "location": "central_hub",
            "type": TYPE_FIXTURE,
            "climbable": True,
            "target_elevation": 2,
            "desc": "Eine Leiter an der Wand.",
            "temp": 20,
            "matter": "solid",
        }
        game = GameState(config)
        start_idx = len(game.logs)
        ActionDispatcher.dispatch(game, "n", [])
        logs_after_n = [e["text"] for e in game.logs[start_idx:]]
        self.assertIn(Texts.MOVE_NO_WAY.format(target="Norden"), logs_after_n)
        self.assertEqual(game.elevation, 0)
        self.assertIsNone(game.disambiguation)

        # 3. Ambiguous non-direction query matching only non-climbable objects logs MOVE_NO_WAY
        config["objects"]["test_box_a"] = {
            "id": "test_box_a",
            "name": "Metallkiste Alpha",
            "location": "central_hub",
            "type": TYPE_FIXTURE,
            "desc": "Erste Kiste.",
            "temp": 20,
            "matter": "solid",
        }
        config["objects"]["test_box_b"] = {
            "id": "test_box_b",
            "name": "Metallkiste Beta",
            "location": "central_hub",
            "type": TYPE_FIXTURE,
            "desc": "Zweite Kiste.",
            "temp": 20,
            "matter": "solid",
        }
        game_non_climb = GameState(config)
        start_idx = len(game_non_climb.logs)
        ActionDispatcher.dispatch(game_non_climb, "move", ["Metallkiste"])
        logs_after_box = [e["text"] for e in game_non_climb.logs[start_idx:]]
        self.assertIn(Texts.MOVE_NO_WAY.format(target="metallkiste"), logs_after_box)
        self.assertIsNone(game_non_climb.disambiguation)

        # 4. Ambiguous non-direction query matching multiple climbable objects disambiguates only climbables
        config["objects"]["second_ladder"] = {
            "id": "second_ladder",
            "name": "Seilleiter",
            "location": "central_hub",
            "type": TYPE_FIXTURE,
            "climbable": True,
            "target_elevation": 2,
            "desc": "Eine zweite Leiter.",
            "temp": 20,
            "matter": "solid",
        }
        config["objects"]["non_climbable_sign"] = {
            "id": "non_climbable_sign",
            "name": "Leiterschild",
            "location": "central_hub",
            "type": TYPE_FIXTURE,
            "climbable": False,
            "desc": "Ein Hinweisschild.",
            "temp": 20,
            "matter": "solid",
        }
        game_climb = GameState(config)
        ActionDispatcher.dispatch(game_climb, "move", ["leiter"])
        self.assertIsNotNone(game_climb.disambiguation)
        assert game_climb.disambiguation is not None
        cand_ids = {c["id"] for c in game_climb.disambiguation["candidates"]}
        self.assertEqual(cand_ids, {"wall_ladder", "second_ladder"})

    def test_module_discovery_isolation_and_assets(self) -> None:
        modules = StoryLoader.discover_modules()
        self.assertIn("test_lab", modules)
        self.assertIn("deep_zero", modules)
        self.assertEqual(StoryLoader.resolve_start_chapter("test_lab"), EP0)
        self.assertEqual(StoryLoader.resolve_start_chapter("deep_zero"), EP0_ARRIVAL)

        # Testlab darf keinen Sci-Fi-Common-Layer erben und trägt eigenes Theme/Assets
        self.assertEqual(self.ep0["theme"], "cyan")
        self.assertIsNone(self.ep0["common_module"])
        self.assertFalse(
            any(ev.get("id") == "evt_global_ambience" for ev in self.ep0["narrative_matrix"])
        )

        # Deep Zero erhält seinen eigenen Common-Layer und kapitel-spezifische Themes
        self.assertEqual(self.ep1["theme"], "amber")
        self.assertEqual(self.ep2["theme"], "emerald")
        self.assertEqual(self.ep3["theme"], "crimson")
        self.assertTrue(
            any(ev.get("id") == "evt_global_ambience" for ev in self.ep1["narrative_matrix"])
        )

        loader = AssetLoader(self.ep0["asset_dir"])
        self.assertIsNotNone(loader._find_image_path("hub_main"))
        self.assertIsNone(loader._find_image_path("scifi_bridge"))
        loader.set_base_dir(self.ep1["asset_dir"])
        self.assertIsNotNone(loader._find_image_path("scifi_bridge"))
        self.assertIsNone(loader._find_image_path("hub_main"))

    def test_codebase_hygiene_and_type_annotations(self) -> None:
        root = Path(__file__).resolve().parent.parent
        issues: list[str] = []
        excluded_dirs = {".git", "__pycache__", ".venv", "venv", "env", "build", "dist"}
        py311_typing = {"Self", "NotRequired", "Required", "Never", "LiteralString"}

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in excluded_dirs)
            for filename in sorted(filenames):
                if not filename.endswith(".py"):
                    continue
                py_file = Path(dirpath) / filename
                rel = py_file.relative_to(root)
                tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(rel))

                if rel.parts[0] == "engine" and py_file.name != "__init__.py":
                    has_future_annotations = any(
                        isinstance(stmt, ast.ImportFrom)
                        and stmt.module == "__future__"
                        and any(alias.name == "annotations" for alias in stmt.names)
                        for stmt in tree.body
                    )
                    if not has_future_annotations:
                        issues.append(f"{rel}:1 missing 'from __future__ import annotations'")

                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if node.returns is None:
                            issues.append(f"{rel}:{node.lineno} {node.name} missing return type")
                        all_args = (
                            node.args.posonlyargs
                            + node.args.args
                            + node.args.kwonlyargs
                            + ([node.args.vararg] if node.args.vararg else [])
                            + ([node.args.kwarg] if node.args.kwarg else [])
                        )
                        for arg in all_args:
                            if arg.arg not in ("self", "cls") and arg.annotation is None:
                                issues.append(
                                    f"{rel}:{node.lineno} {node.name}({arg.arg}) missing type"
                                )
                    elif isinstance(node, ast.ImportFrom):
                        if any(alias.name == "*" for alias in node.names):
                            issues.append(f"{rel}:{node.lineno} wildcard import")
                        if rel.parts[0] == "engine" and node.module == "typing":
                            for alias in node.names:
                                if alias.name in py311_typing:
                                    issues.append(
                                        f"{rel}:{node.lineno} Python 3.11+ typing.{alias.name}"
                                    )
                    elif isinstance(node, ast.ExceptHandler) and node.type is None:
                        issues.append(f"{rel}:{node.lineno} bare except")
                    elif (
                        rel.parts[0] == "engine"
                        and isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Name)
                        and node.func.id == "print"
                    ):
                        issues.append(f"{rel}:{node.lineno} print() in engine/")

        self.assertEqual(issues, [])

    def test_engine_module_neutrality(self) -> None:
        import re

        root = Path(__file__).resolve().parent.parent
        engine_dir = root / "engine"
        module_ids = sorted(StoryLoader.discover_modules().keys())
        self.assertTrue(module_ids, "Expected at least one discovered module")

        forbidden_literals = (
            "Stationslüftung",
            "STATION KRITISCH",
            "Stations-Integrität",
            "Station stability",
            'startswith("1950s")',
            "anita",
        )
        mod_id_patterns = [
            (mod_id, re.compile(rf"\b{re.escape(mod_id)}\b", re.IGNORECASE))
            for mod_id in module_ids
        ]

        issues: list[str] = []
        for py_file in sorted(engine_dir.rglob("*.py")):
            rel = py_file.relative_to(root)
            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(rel))

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "data" or alias.name.startswith("data."):
                            issues.append(f"{rel}:{node.lineno} imports {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    mod_name = node.module or ""
                    if mod_name == "data" or mod_name.startswith("data."):
                        issues.append(f"{rel}:{node.lineno} imports from {mod_name}")

            for line_no, line in enumerate(source.splitlines(), start=1):
                for mod_id, pattern in mod_id_patterns:
                    if pattern.search(line):
                        issues.append(
                            f"{rel}:{line_no} references module ID '{mod_id}': {line.strip()}"
                        )
                for literal in forbidden_literals:
                    if literal in line:
                        issues.append(
                            f"{rel}:{line_no} contains legacy module-specific text '{literal}': {line.strip()}"
                        )

        self.assertEqual(issues, [])

    def test_runtime_german_strings_centralized_in_strings_py(self) -> None:
        import re

        german_diag_re = re.compile(
            r"[äöüÄÖÜß]|\b(Fehler|Ungültig|Unbekannt|Fehlt|muss|darf|nicht|keine|kein|Laden|Speichern|Raum|Objekt|Kapitel|Zwischenablage|Dialog|Uhr|Baum|Quest|Szene)\b"
        )
        root = Path(__file__).resolve().parent.parent
        runtime_files: list[Path] = [
            root / "engine" / "game_state.py",
            root / "engine" / "bridge.py",
            root / "engine" / "llm_bridge.py",
        ]
        runtime_files.extend(sorted((root / "engine" / "handlers").glob("*.py")))
        runtime_files.extend(sorted((root / "engine" / "ui").glob("*.py")))
        runtime_files.extend(
            p
            for p in sorted((root / "engine" / "systems").glob("*.py"))
            if p.name != "llm_grounding.py"
        )

        # Minimal allowlist for German parser/grammar inflection & command tokens in handlers.
        allowed_tokens: dict[str, set[str]] = {
            "engine/handlers/common.py": {"fläche", "tüte", "hülle", "röhre"},
            "engine/handlers/dialogue.py": {"tschüss"},
            "engine/handlers/movement.py": {"zurück"},
        }
        hits: list[str] = []
        for py_file in runtime_files:
            rel = str(py_file.relative_to(root))
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel)
            doc_nodes: set[ast.AST] = set()
            for node in ast.walk(tree):
                if isinstance(
                    node,
                    (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
                ):
                    if (
                        node.body
                        and isinstance(node.body[0], ast.Expr)
                        and isinstance(node.body[0].value, ast.Constant)
                        and isinstance(node.body[0].value.value, str)
                    ):
                        doc_nodes.add(node.body[0].value)
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and node not in doc_nodes
                ):
                    if node.value in allowed_tokens.get(rel, set()):
                        continue
                    if german_diag_re.search(node.value):
                        hits.append(f"{rel}:{node.lineno}: {node.value!r}")

        self.assertEqual(hits, [])

    def test_parse_cli_args_module_shorthand_flags(self) -> None:
        from main_gui import parse_cli_args

        self.assertEqual(parse_cli_args(["--maupiti"]).module, "maupiti")
        self.assertEqual(parse_cli_args(["--deepzero"]).module, "deep_zero")
        self.assertEqual(parse_cli_args(["--deep-zero"]).module, "deep_zero")
        self.assertEqual(parse_cli_args(["--testlab"]).module, "test_lab")
        self.assertEqual(parse_cli_args(["--module", "maupiti"]).module, "maupiti")

    def test_meta_intro_logged_on_start(self) -> None:
        cfg = {
            "meta": {
                "title": "Intro Test",
                "start_room": "room_a",
                "intro": "Willkommen auf der Insel.",
            },
            "rooms": {
                "room_a": {"id": "room_a", "name": "Hafen", "desc": "Ein ruhiger Hafen.", "exits": {}}
            },
            "objects": {},
            "npcs": [],
            "events": [],
        }
        game_live = GameState(copy.deepcopy(cfg), silent=False)
        self.assertTrue(
            any(
                entry["type"] == "story" and "Willkommen auf der Insel." in entry["text"]
                for entry in game_live.logs
            )
        )

        game_silent = GameState(copy.deepcopy(cfg), silent=True)
        self.assertEqual(game_silent.logs, [])

    def test_open_locked_door_fixture_shows_locked_msg(self) -> None:
        cfg = {
            "meta": {"title": "Door Open Test", "start_room": "hall"},
            "rooms": {
                "hall": {"id": "hall", "name": "Flur", "desc": "Ein Flur.", "exits": {"north": "study"}},
                "study": {"id": "study", "name": "Büro", "desc": "Ein Büro.", "exits": {"south": "hall"}},
            },
            "objects": {
                "study_door": {
                    "id": "study_door",
                    "name": "Bürotür",
                    "aliases": ["tür", "bürotür"],
                    "location": "hall",
                    "linked_exit": "north",
                    "type": TYPE_FIXTURE,
                    "is_open": False,
                    "is_locked": True,
                    "key_id": "study_key",
                    "locked_msg": "Die Bürotür ist abgeschlossen. Du brauchst den Schlüssel.",
                    "desc": "Eine schwere Holztür.",
                },
                "study_key": {
                    "id": "study_key",
                    "name": "Büroschlüssel",
                    "aliases": ["schlüssel"],
                    "location": "hall",
                    "type": "item",
                    "desc": "Ein kleiner Messingschlüssel.",
                },
            },
            "npcs": [],
            "events": [],
        }
        game = GameState(cfg, silent=False)
        start_idx = len(game.logs)
        MechanicsHandler.open(game, ["Bürotür"])
        new_logs = [entry["text"] for entry in game.logs[start_idx:]]
        self.assertTrue(
            any("Die Bürotür ist abgeschlossen. Du brauchst den Schlüssel." in text for text in new_logs)
        )
        self.assertFalse(game.objects["study_door"]["is_open"])
        self.assertTrue(game.objects["study_door"]["is_locked"])

        # Mit Schlüssel im Inventar lässt sich die Tür-Fixture aufschließen und öffnen
        game.objects["study_key"]["location"] = "inventory"
        MechanicsHandler.open(game, ["Bürotür"])
        self.assertFalse(game.objects["study_door"]["is_locked"])
        self.assertTrue(game.objects["study_door"]["is_open"])

    def test_pull_verb_does_not_fuzzy_match_journal_ziele(self) -> None:
        from engine.parser.rule_based import RuleBasedParser
        from engine.parser.spacy_parser import SpacyParser

        game = GameState(self.maupiti_ep1, silent=False)
        game.location = "garden"
        rb_parser = RuleBasedParser(game)
        spacy_parser = SpacyParser(game)

        for parser in (rb_parser, spacy_parser):
            start_idx = len(game.logs)
            parser.parse("ziehe platte")
            new_logs = [entry["text"] for entry in game.logs[start_idx:]]
            self.assertFalse(any("LOGBUCH" in text for text in new_logs))
            self.assertTrue(any("verankert" in text or "schwer" in text for text in new_logs))

    def test_look_under_preposition_resolves_local_bed(self) -> None:
        game = GameState(self.maupiti_ep1, silent=False)
        game.location = "maguy_room"
        rb_parser = RuleBasedParser(game)
        spacy_parser = SpacyParser(game)

        for parser in (rb_parser, spacy_parser):
            start_idx = len(game.logs)
            parser.parse("schaue unter bett")
            new_logs = [entry["text"] for entry in game.logs[start_idx:]]
            self.assertTrue(any("Himmelbett" in text for text in new_logs))
            self.assertFalse(any("sues bett" in text.lower() for text in new_logs))

    def test_ui_mode_schema_validation_and_maupiti_outdoor_flags(self) -> None:
        from engine.schema import ConfigurationError, validate_game_config

        for valid_mode in ("classic", "cinematic"):
            cfg = copy.deepcopy(self.maupiti_ep1)
            cfg["ui_mode"] = valid_mode
            validate_game_config(cfg)

        bad_cfg = copy.deepcopy(self.maupiti_ep1)
        bad_cfg["ui_mode"] = "split_unknown"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_cfg)

        game = GameState(self.maupiti_ep1, silent=True)
        game.rooms["pier"]["visited"] = True
        game.location = "pier"
        snap = game.get_snapshot()
        mm_rooms = snap["minimap_data"]["rooms"]
        self.assertTrue(mm_rooms["pier"]["outdoor"])
        self.assertFalse(mm_rooms["jerome_cabin"]["outdoor"])

    def test_play_command_edge_cases_and_schema_validation(self) -> None:
        from engine.strings import Texts

        config = copy.deepcopy(self.maupiti_ep1)
        game = GameState(config)
        game.location = "saloon"
        parser = RuleBasedParser(game)

        # Fehlendes Ziel
        start_idx = len(game.logs)
        parser.parse("spiele")
        missing_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertIn(Texts.PLAY_MISSING_TARGET, missing_logs)

        # Nicht spielbares Objekt
        start_idx = len(game.logs)
        parser.parse("spiele palme")
        not_playable_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertTrue(
            any("nicht spielen" in t for t in not_playable_logs)
        )

        # Beschädigtes spielbares Objekt
        game.objects["saloon_piano"]["state"] = "broken"
        start_idx = len(game.logs)
        parser.parse("spiel klavier")
        broken_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertTrue(any("beschädigt" in t for t in broken_logs))

        # Negative Schema-Validierung
        bad_playable = copy.deepcopy(config)
        bad_playable["objects"]["saloon_piano"]["playable"] = "yes"  # type: ignore[typeddict-item]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_playable)

        bad_play_text = copy.deepcopy(config)
        bad_play_text["objects"]["saloon_piano"]["play_text"] = ""
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_play_text)

        bad_audience_text = copy.deepcopy(config)
        bad_audience_text["objects"]["saloon_piano"]["play_audience_text"] = 123  # type: ignore[typeddict-item]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_audience_text)

        bad_noise = copy.deepcopy(config)
        bad_noise["objects"]["saloon_piano"]["play_noise"] = -0.5
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_noise)



class EffectAndHardeningTests(unittest.TestCase):
    game_config: dict[str, Any]
    ep1: dict[str, Any]
    maupiti_ep1: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        maupiti_ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        assert config is not None and ep1 is not None and maupiti_ep1 is not None
        cls.game_config = config
        cls.ep1 = ep1
        cls.maupiti_ep1 = maupiti_ep1

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config))
        self.parser = RuleBasedParser(self.game)

    @staticmethod
    def _base_config() -> dict[str, Any]:
        return {
            "meta": {"name": "Audit Repro", "start_room": "r1"},
            "rooms": {
                "r1": {
                    "id": "r1",
                    "name": "Room 1",
                    "desc": "Start room.",
                    "exits": {"northeast": "r2", "northwest": "r2", "east": "r2"},
                },
                "r2": {
                    "id": "r2",
                    "name": "Room 2",
                    "desc": "Second room.",
                    "exits": {"southwest": "r1", "southeast": "r1", "west": "r1"},
                },
            },
            "objects": {
                "bag": {
                    "id": "bag",
                    "name": "Tasche",
                    "location": "inventory",
                    "type": "container",
                    "is_open": True,
                    "weight": 1.0,
                },
                "key": {
                    "id": "key",
                    "name": "Schlüssel",
                    "location": "bag",
                    "type": "item",
                },
                "crate": {
                    "id": "crate",
                    "name": "Kiste",
                    "location": "r1",
                    "type": "container",
                    "is_open": True,
                    "weight": 150.0,
                },
                "inner_box": {
                    "id": "inner_box",
                    "name": "Schachtel",
                    "location": "crate",
                    "type": "container",
                    "is_open": True,
                },
                "coin": {
                    "id": "coin",
                    "name": "Münze",
                    "location": "inner_box",
                    "type": "item",
                },
            },
            "npcs": [
                {
                    "id": "bob",
                    "name": "Bob",
                    "location": "r1",
                    "behavior_id": "guard",
                    "state": "ok",
                    "states": {"ok": {"behavior": {}, "visuals": {}}},
                    "orders": {"enabled": True},
                }
            ],
            "quests": {"q1": {"title": "Q1", "stages": {0: "Start", 1: "End"}}},
            "events": [{"id": "ev1", "trigger": "manual"}],
            "narrative_trees": {},
            "combinations": [],
        }

    def test_move_player_effect(self) -> None:
        self.assertEqual(self.game.location, "central_hub")
        self.game.effects.process({"type": "move_player", "target": "lower_deck"})
        self.assertEqual(self.game.location, "lower_deck")

    def test_connecting_door_two_way_resolution_and_blocking(self) -> None:
        self.game.location = "briefing_anteroom"
        # 1. Vorraum-Tür muss im Vorraum auffindbar sein, obwohl location == central_hub
        resolved = Resolver.resolve_target(self.game, ["vorraum-tür"], location_filter=FILTER_ROOM)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved["id"], "anteroom_door")

        # 2. Wenn Vorraum-Tür geschlossen ist, muss Rückweg nach Osten blockiert sein
        self.game.objects["anteroom_door"]["is_open"] = False
        MovementHandler.handle(self.game, ["east"])
        self.assertEqual(self.game.location, "briefing_anteroom")
        error_logs = [entry["text"] for entry in self.game.logs if entry["type"] == "error"]
        self.assertTrue(any("Vorraum-Tür" in msg for msg in error_logs))

    def test_custom_locked_msg_on_open(self) -> None:
        self.game.location = "briefing_anteroom"
        MechanicsHandler.open(self.game, ["schallschutztür"])
        error_logs = [entry["text"] for entry in self.game.logs if entry["type"] == "error"]
        self.assertTrue(any("Hydraulikfeder" in msg for msg in error_logs))

    def test_cyclic_repeatable_events_do_not_recurse_infinitely(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        cfg["events"] = [
            {
                "id": "evt_a",
                "trigger": "manual",
                "repeat": True,
                "effects": [{"type": "trigger_event", "id": "evt_b"}],
            },
            {
                "id": "evt_b",
                "trigger": "manual",
                "repeat": True,
                "effects": [{"type": "trigger_event", "id": "evt_a"}],
            },
        ]
        game = GameState(cfg)
        self.assertTrue(game.events.trigger_event_by_id("evt_a"))

    def test_crafting_resolves_multi_stack_resource_id_and_preserves_ambiguity(self) -> None:
        from engine.resolver import AmbiguityError

        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        cfg["objects"]["scrap_a"] = {
            "id": "scrap_a",
            "name": "Metallschrott A",
            "desc": "Schrott",
            "aliases": ["schrott", "metallschrott"],
            "location": LOC_INVENTORY,
            "type": "item",
            "resource_id": "scrap_metal",
            "is_resource": True,
            "count": 1,
        }
        cfg["objects"]["scrap_b"] = {
            "id": "scrap_b",
            "name": "Metallschrott B",
            "desc": "Schrott",
            "aliases": ["schrott", "metallschrott"],
            "location": LOC_INVENTORY,
            "type": "item",
            "resource_id": "scrap_metal",
            "is_resource": True,
            "count": 1,
        }
        cfg["objects"]["wire_bundle"] = {
            "id": "wire_bundle",
            "name": "Drahtbündel",
            "desc": "Draht",
            "aliases": ["draht", "drahtbündel"],
            "location": LOC_INVENTORY,
            "type": "item",
        }
        cfg["objects"]["repaired_sensor"] = {
            "id": "repaired_sensor",
            "name": "Reparierter Sensor",
            "desc": "Sensor",
            "aliases": ["sensor"],
            "location": "void",
            "type": "item",
        }
        cfg["combinations"] = [
            {
                "verb": "use",
                "items": ["scrap_metal", "wire_bundle"],
                "ingredients": {"scrap_metal": 2, "wire_bundle": 1},
                "result": "repaired_sensor",
            }
        ]
        game = GameState(cfg)
        res = game.perform_combine("schrott", "drahtbündel")
        self.assertTrue(res.success, res.message)
        self.assertEqual(game.objects["repaired_sensor"]["location"], LOC_INVENTORY)

        # Unrelated ambiguous items must still raise AmbiguityError
        cfg["objects"]["key_alpha"] = {
            "id": "key_alpha",
            "name": "Alpha-Schlüssel",
            "desc": "A",
            "aliases": ["schlüssel"],
            "location": LOC_INVENTORY,
            "type": "item",
        }
        cfg["objects"]["key_beta"] = {
            "id": "key_beta",
            "name": "Beta-Schlüssel",
            "desc": "B",
            "aliases": ["schlüssel"],
            "location": LOC_INVENTORY,
            "type": "item",
        }
        game2 = GameState(cfg)
        with self.assertRaises(AmbiguityError):
            game2.perform_combine("schlüssel", "drahtbündel")

    def test_deserialize_state_atomic_rollback_and_event_reset(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.location = "room_inner_corridor_north"
        game.time = 15
        game.log("info", "vorher")
        game.dialogue_system._conversation_history.append(
            {"role": "user", "content": "alt"}
        )

        # Valid save snapshot before corruption
        valid_save = game.serialize_state()

        # Corrupt save: non-existent hidden_in should roll back atomically
        corrupt_save = copy.deepcopy(valid_save)
        corrupt_save["location"] = "room_cryo_depot"
        corrupt_save["time"] = 999
        corrupt_save["hidden_in"] = "does_not_exist"
        self.assertFalse(game.deserialize_state(corrupt_save))
        self.assertEqual(game.location, "room_inner_corridor_north")
        self.assertEqual(game.time, 15)

        # Trigger an event in current session, then load valid_save lacking that event
        game.events.events[0]["triggered"] = True
        game.events.events[0]["last_triggered_at"] = 15
        valid_save["events"] = []
        self.assertTrue(game.deserialize_state(valid_save))
        self.assertFalse(game.events.events[0]["triggered"])
        self.assertIsNone(game.events.events[0]["last_triggered_at"])
        self.assertEqual(game.dialogue_system._conversation_history, [])
        self.assertEqual(game.logs, [])

    def test_system_handler_rejects_non_dict_json_and_reserved_windows_names(self) -> None:
        import json
        import tempfile
        from engine.handlers.system import SystemHandler

        for bad_name in ("CON", "nul", "COM1", "LPT9"):
            with self.assertRaises(ValueError):
                SystemHandler._save_filename([bad_name])

        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        with tempfile.TemporaryDirectory() as tmp_dir:
            save_path = os.path.join(tmp_dir, "bad_list.json")
            with open(save_path, "w", encoding="utf-8") as handle:
                json.dump([1, 2, 3], handle)
            with patch.object(SystemHandler, "get_save_dir", return_value=tmp_dir):
                SystemHandler.load(game, ["bad_list"])
            self.assertTrue(any(e["type"] == "error" for e in game.logs))

    def test_schema_validates_runtime_refs_and_validator_runs_quest_graph(self) -> None:
        from engine.schema import ConfigurationError, validate_game_config
        import tools.validator as validator_mod

        base_cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert base_cfg is not None

        # 1. Self-nested object
        c1 = copy.deepcopy(base_cfg)
        c1["objects"]["amplifying_glass"]["location"] = "amplifying_glass"
        with self.assertRaises(ConfigurationError):
            validate_game_config(c1)

        # 2. Invalid key_id
        c2 = copy.deepcopy(base_cfg)
        c2["objects"]["soundproof_door"]["key_id"] = "missing_key"
        with self.assertRaises(ConfigurationError):
            validate_game_config(c2)

        # 3. Empty outcomes: {}
        c3 = copy.deepcopy(base_cfg)
        first_q = next(iter(c3["quests"].values()))
        first_q["outcomes"] = {}
        with self.assertRaises(ConfigurationError):
            validate_game_config(c3)

        # 4. set_npc_state without context npc at event level
        c4 = copy.deepcopy(base_cfg)
        c4["events"].append(
            {
                "id": "bad_evt",
                "trigger": "manual",
                "effects": [{"type": "set_npc_state", "value": "idle"}],
            }
        )
        with self.assertRaises(ConfigurationError):
            validate_game_config(c4)

        # 5. validator.validate_integrity fails on broken quest graph (unreachable stage 1)
        broken_graph_cfg = copy.deepcopy(base_cfg)
        broken_graph_cfg["quests"]["broken_q"] = {
            "title": "Broken",
            "desc": "Broken",
            "stages": {0: "Start", 1: "Unreachable", 2: "End"},
            "transitions": {0: [2], 1: [], 2: []},
            "completion_stage": 2,
        }
        with patch("tools.validator.StoryLoader.load_chapter", return_value=broken_graph_cfg):
            rc = validator_mod.validate_integrity("dummy")
        self.assertEqual(rc, 1)

    def test_effect_short_circuit_and_crafting_no_double_count(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        sato = next(n for n in game.npcs if n["id"] == "sato")
        game.dialogue_active = True
        game.dialogue_partner = sato

        game.effects.process(
            [
                {"type": "game_over", "reason": "Ende"},
                {"type": "learn", "fact": "must_not_run"},
            ]
        )
        self.assertTrue(game.game_over)
        self.assertNotIn("must_not_run", game.knowledge)
        self.assertFalse(game.dialogue_active)

        # Overlapping id + resource_id with count=1 must not double-count
        cfg0 = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg0 is not None
        cfg0["objects"]["single_wire"] = {
            "id": "single_wire",
            "resource_id": "wire_res",
            "name": "Einzeldraht",
            "desc": "Draht",
            "aliases": ["einzeldraht"],
            "location": LOC_INVENTORY,
            "type": "item",
            "is_resource": True,
            "count": 1,
        }
        cfg0["objects"]["crafted_gizmo"] = {
            "id": "crafted_gizmo",
            "name": "Gizmo",
            "desc": "Gizmo",
            "aliases": ["gizmo"],
            "location": "void",
            "type": "item",
        }
        cfg0["combinations"] = [
            {
                "verb": "use",
                "items": ["single_wire", "amplifying_glass"],
                "ingredients": {"single_wire": 1, "wire_res": 1},
                "result": "crafted_gizmo",
            }
        ]
        game0 = GameState(cfg0)
        game0.location = "central_hub"
        game0.objects["amplifying_glass"]["location"] = LOC_INVENTORY
        res = game0.perform_combine("einzeldraht", "glas")
        self.assertFalse(res.success)
        self.assertEqual(res.code, "ingredients")

    def test_episode_transfer_preserves_fired_common_events_and_logs(self) -> None:
        ep1 = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        ep2 = copy.deepcopy(StoryLoader.load_chapter("data.modules.deep_zero.chapters.ep2_habitat_sector.config", raise_on_error=True))
        assert ep1 is not None and ep2 is not None
        game1 = GameState(ep1)
        game1.time = 105
        game1.events.update()
        amb1 = next(ev for ev in game1.events.events if ev["id"] == "evt_global_ambience")
        self.assertTrue(amb1["triggered"])
        game1.log("character", "Abschiedsnachricht")

        transfer = game1.export_transfer_state()
        game2 = GameState(ep2, transfer_state=transfer)
        amb2 = next(ev for ev in game2.events.events if ev["id"] == "evt_global_ambience")
        self.assertTrue(amb2["triggered"])
        self.assertTrue(any(e["text"] == "Abschiedsnachricht" for e in game2.logs))

    def test_sim_viewer_bfs_layout_separates_deep_zero_rooms(self) -> None:
        from tools.sim_viewer import compute_room_layout

        cfg = copy.deepcopy(self.ep1)
        layout = compute_room_layout(cfg["rooms"])
        self.assertEqual(set(layout.keys()), set(cfg["rooms"].keys()))
        self.assertEqual(len(set(layout.values())), len(cfg["rooms"]))

    def test_validator_rejects_broken_room_desc_placeholder(self) -> None:
        import tools.validator as validator_mod

        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        first_room = next(iter(cfg["rooms"].values()))
        first_room["desc"] += " {missing_placeholder_xyz}"
        with patch("tools.validator.StoryLoader.load_chapter", return_value=cfg):
            self.assertEqual(validator_mod.validate_integrity("dummy"), 1)

    def test_world_editor_preserves_v6_fields_roundtrip(self) -> None:
        from tools.world_editor import build_export_payload, extract_extra_data

        sample_v6: dict[str, Any] = {
            "meta": {"name": "V6", "start_room": "r1"},
            "rooms": {"r1": {"id": "r1", "name": "R1", "desc": "D", "exits": {}}},
            "objects": {},
            "npcs": [],
            "theme": "amber",
            "asset_dir": "data/modules/deep_zero/assets/images",
            "common_module": "data.modules.deep_zero.common.config",
            "settings": {"language": "de"},
            "vocabulary": {"verbs": {"scan": ["scannen"]}},
            "events": [],
            "combinations": [],
            "quests": {},
        }
        extra = extract_extra_data(sample_v6)
        rooms_editor = {"r1": {"data": sample_v6["rooms"]["r1"], "x": 100, "y": 200, "z": 0}}
        exported = build_export_payload(
            sample_v6["meta"], rooms_editor, sample_v6["objects"], sample_v6["npcs"], extra
        )
        self.assertEqual(exported["theme"], "amber")
        self.assertEqual(exported["asset_dir"], sample_v6["asset_dir"])
        self.assertEqual(exported["common_module"], sample_v6["common_module"])
        self.assertEqual(exported["settings"], {"language": "de"})
        self.assertEqual(exported["vocabulary"], {"verbs": {"scan": ["scannen"]}})

    def test_effect_and_condition_key_aliases_match_schema(self) -> None:
        from engine.schema import validate_game_config

        cfg = self._base_config()
        cfg["events"][0]["effects"] = [
            {"type": "learn", "value": "fact_from_value"},
            {"type": "message", "text": "Text alias message"},
        ]
        validate_game_config(cfg)
        game = GameState(cfg, silent=False)
        game.effects.process(cfg["events"][0]["effects"])
        self.assertIn("fact_from_value", game.knowledge)
        self.assertTrue(any(entry["text"] == "Text alias message" for entry in game.logs))

        game.events.events[0]["triggered"] = True
        game.quests.start_quest("q1")
        for cond in (
            {"type": "event_triggered", "event": "ev1"},
            {"type": "quest_state", "id": "q1"},
            {"type": "inventory", "value": "key"},
            {"type": "object_state", "item": "bob", "state": "ok"},
        ):
            self.assertTrue(game.events.evaluate_condition(cond), f"Failed for {cond}")

    def test_advance_time_effect_validation_and_runtime(self) -> None:
        from engine.schema import ConfigurationError, validate_game_config
        from engine.systems.effect_processor import EffectProcessingError

        cfg = self._base_config()
        cfg["events"][0]["effects"] = [{"type": "advance_time", "value": 480}]
        validate_game_config(cfg)
        game = GameState(cfg, silent=True)
        start_time = game.time
        game.effects.process(cfg["events"][0]["effects"])
        self.assertEqual(game.time, start_time + 480)

        for bad_val in (0, -10, 1.5, True, "60"):
            bad_cfg = self._base_config()
            bad_cfg["events"][0]["effects"] = [{"type": "advance_time", "value": bad_val}]
            with self.assertRaises(ConfigurationError):
                validate_game_config(bad_cfg)
            with self.assertRaises(EffectProcessingError):
                game.effects.process({"type": "advance_time", "value": bad_val})

    def test_schema_rejects_invalid_tree_effects_npc_conditions_and_cycles(self) -> None:
        from engine.schema import ConfigurationError, validate_game_config

        bad_tree_state = self._base_config()
        bad_tree_state["narrative_trees"] = {
            "t1": {
                "start_node": "n0",
                "nodes": {
                    "n0": {
                        "on_enter": {"effects": [{"type": "set_state", "value": "ok"}]},
                        "terminal": True,
                    }
                },
            }
        }
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_tree_state)

        bad_tree_grav = self._base_config()
        bad_tree_grav["narrative_trees"] = {
            "t1": {
                "start_node": "n0",
                "nodes": {
                    "n0": {
                        "on_enter": {
                            "effects": [{"type": "set_gravity", "room": "nope", "value": 0.0}]
                        },
                        "terminal": True,
                    }
                },
            }
        }
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_tree_grav)

        bad_tree_stage = self._base_config()
        bad_tree_stage["narrative_trees"] = {
            "t1": {
                "start_node": "n0",
                "nodes": {
                    "n0": {
                        "branches": [
                            {"to": "n1", "quest_update": {"id": "q1", "stage": 99}}
                        ]
                    },
                    "n1": {"terminal": True},
                },
            }
        }
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_tree_stage)

        bad_npc_cond = self._base_config()
        bad_npc_cond["events"][0]["condition"] = {
            "type": "npc_location",
            "npc": "missing_npc",
            "location": "r1",
        }
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_npc_cond)

        cycle_cfg = self._base_config()
        cycle_cfg["objects"]["crate"]["location"] = "inner_box"
        with self.assertRaises(ConfigurationError):
            validate_game_config(cycle_cfg)

    def test_dynamic_room_object_rendering_weather_forget_and_transfer(self) -> None:
        cfg = validate_game_config(
            {
                "meta": {
                    "title": "DynTest",
                    "start_room": "dock",
                    "clock_start_minutes": 480,
                },
                "settings": {"weather": "clear"},
                "rooms": {
                    "dock": {
                        "id": "dock",
                        "name": "Pier",
                        "desc": "Ein ruhiger Pier mit {locker}.",
                        "outdoor": True,
                        "exits": {"north": "hut"},
                        "state": "intact",
                        "desc_variants": [
                            {
                                "condition": {"type": "room_state", "room": "dock", "state": "wrecked"},
                                "text": "Zerborstene Planken ächzen um {locker}.",
                                "priority": 10,
                            }
                        ],
                        "desc_addons": [
                            {
                                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                                "text": "Peitschender Regen schlägt über die Kaimauer.",
                            }
                        ],
                        "img_variants": [
                            {
                                "condition": {"type": "weather", "value": "storm"},
                                "img": "dock_storm",
                                "priority": 5,
                            }
                        ],
                        "img": "dock_clear",
                    },
                    "hut": {
                        "id": "hut",
                        "name": "Hütte",
                        "desc": "Eine schlichte Hütte.",
                        "exits": {"south": "dock"},
                    },
                },
                "objects": {
                    "locker": {
                        "id": "locker",
                        "name": "Spind",
                        "location": "dock",
                        "type": "container",
                        "is_open": False,
                        "hide_container_tag": True,
                        "persist_across_chapters": True,
                        "desc": "Ein Metallspind.",
                        "desc_addons": [
                            {
                                "condition": {"type": "weather", "value": "storm"},
                                "text": "Regentropfen perlen am Schloss ab.",
                            }
                        ],
                    }
                },
                "npcs": [],
                "narrative_matrix": [],
                "events": [],
                "combinations": [],
                "quests": {},
            }
        )
        g = GameState(cfg, silent=False)
        # hide_container_tag omits [GESCHLOSSEN]/[VERSCHLOSSEN] from room description,
        # room entry listing, look, examine, and inventory while closed
        initial_desc = g.render_room_desc("dock")
        self.assertIn("Ein ruhiger Pier mit Spind.", initial_desc)
        self.assertNotIn("[GESCHLOSSEN]", initial_desc)
        self.assertNotIn("[VERSCHLOSSEN]", initial_desc)
        self.assertEqual(g.get_room_img("dock"), "dock_clear")

        from engine.handlers.exploration import ExplorationHandler
        from engine.handlers.movement import MovementHandler

        g.logs.clear()
        MovementHandler._list_room_items(g, "dock")
        move_text = " ".join(e["text"] for e in g.logs)
        self.assertIn("Spind", move_text)
        self.assertNotIn("Spind (geschlossen)", move_text)

        g.logs.clear()
        ExplorationHandler.look(g, [])
        look_text = " ".join(e["text"] for e in g.logs)
        self.assertIn("Spind", look_text)
        self.assertNotIn("[GESCHLOSSEN]", look_text)
        self.assertNotIn("[VERSCHLOSSEN]", look_text)

        g.logs.clear()
        ExplorationHandler.look(g, ["spind"])
        exam_text = " ".join(e["text"] for e in g.logs)
        self.assertNotIn("Geschlossen.", exam_text)
        self.assertNotIn("Verschlossen.", exam_text)

        g.objects["locker"]["is_locked"] = True
        g.logs.clear()
        ExplorationHandler.look(g, ["spind"])
        exam_locked_text = " ".join(e["text"] for e in g.logs)
        self.assertNotIn("Verschlossen.", exam_locked_text)
        g.objects["locker"]["is_locked"] = False

        # Portable closed container with hide_container_tag omits (geschlossen) in inventory
        g.objects["secret_box"] = {
            "id": "secret_box",
            "name": "Holzfigur",
            "location": LOC_INVENTORY,
            "type": TYPE_CONTAINER,
            "is_open": False,
            "hide_container_tag": True,
            "weight": 0.2,
            "desc": "Eine geschnitzte Figur.",
        }
        inv_text = g.build_inventory_table()["text"]
        self.assertIn("Holzfigur", inv_text)
        self.assertNotIn("Holzfigur (geschlossen)", inv_text)
        del g.objects["secret_box"]

        # Once opened, both room entry and examine reveal open state / contents
        g.objects["locker"]["is_open"] = True
        g.logs.clear()
        MovementHandler._list_room_items(g, "dock")
        self.assertIn("Spind (offen)", " ".join(e["text"] for e in g.logs))
        g.logs.clear()
        ExplorationHandler.look(g, ["spind"])
        self.assertIn("Leer.", " ".join(e["text"] for e in g.logs))
        g.objects["locker"]["is_open"] = False

        # set_weather + set_room_state + forget
        g.add_knowledge("temp_clue")
        g.effects.process({"type": "set_weather", "value": "storm"})
        g.effects.process({"type": "set_room_state", "room": "dock", "value": "wrecked"})
        g.effects.process({"type": "forget", "fact": "temp_clue"})
        self.assertNotIn("temp_clue", g.knowledge)
        updated_desc = g.render_room_desc("dock")
        self.assertIn("Zerborstene Planken", updated_desc)
        self.assertIn("Peitschender Regen", updated_desc)
        self.assertEqual(g.get_room_img("dock"), "dock_storm")
        self.assertIn("Regentropfen", g.render_object_desc(g.objects["locker"]))

        # Chapter transfer preserves room_states, weather (when target chapter doesn't override), and persist_across_chapters objects
        g.objects["locker"]["is_open"] = True
        transfer = g.export_transfer_state()
        cfg2 = copy.deepcopy(cfg)
        cfg2["settings"].pop("weather", None)
        cfg2["rooms"]["dock"].pop("state", None)
        g2 = GameState(cfg2, silent=True, transfer_state=transfer)
        self.assertEqual(g2.weather, "storm")
        self.assertEqual(g2.rooms["dock"].get("state"), "wrecked")
        self.assertTrue(g2.objects["locker"].get("is_open"))

    def test_map_disambiguation_hidden_orders_and_llm_grounding(self) -> None:
        from engine.action_dispatcher import ActionDispatcher
        from engine.handlers.orders import OrderHandler
        from engine.handlers.system import SystemHandler
        from engine.systems.llm_grounding import build_world_context

        cfg = self._base_config()
        cfg["objects"]["gold_key"] = {
            "id": "gold_key",
            "name": "Goldener Schlüssel",
            "location": "r1",
            "type": "item",
        }
        game = GameState(cfg, silent=False)

        SystemHandler.map(game, [])
        map_text = "\n".join(entry["text"] for entry in game.logs)
        self.assertIn("NE ->", map_text)
        self.assertIn("NW ->", map_text)

        # Disambiguation prefers exact match
        game.disambiguation = {
            "verb": "look",
            "full_args": ["schlüssel"],
            "ambiguous_words": ["schlüssel"],
            "candidates": [cfg["objects"]["key"], cfg["objects"]["gold_key"]],
        }
        redispatch = ActionDispatcher._handle_disambiguation(game, "schlüssel", [])
        self.assertIsNotNone(redispatch)
        assert redispatch is not None
        self.assertEqual(redispatch[0], "look")
        self.assertIsNone(game.disambiguation)

        # Numeric 1-based choice resolves disambiguation; out-of-range fails cleanly
        game.disambiguation = {
            "verb": "look",
            "full_args": ["schlüssel"],
            "ambiguous_words": ["schlüssel"],
            "candidates": [cfg["objects"]["key"], cfg["objects"]["gold_key"]],
        }
        num_dispatch = ActionDispatcher._handle_disambiguation(game, "disambiguate", ["2"])
        self.assertIsNotNone(num_dispatch)
        assert num_dispatch is not None
        self.assertEqual(num_dispatch[1], ["Goldener", "Schlüssel"])
        self.assertIsNone(game.disambiguation)

        game.disambiguation = {
            "verb": "look",
            "full_args": ["schlüssel"],
            "ambiguous_words": ["schlüssel"],
            "candidates": [cfg["objects"]["key"], cfg["objects"]["gold_key"]],
        }
        self.assertIsNone(ActionDispatcher._handle_disambiguation(game, "disambiguate", ["99"]))
        self.assertIsNotNone(game.disambiguation)

        # Conjugated German verb prefix ('schaue'), articles ('den'), and reordered tokens resolve cleanly
        verb_dispatch = ActionDispatcher._handle_disambiguation(
            game, "disambiguate", ["schaue den goldener schlüssel"]
        )
        self.assertIsNotNone(verb_dispatch)
        assert verb_dispatch is not None
        self.assertEqual(verb_dispatch[1], ["Goldener", "Schlüssel"])
        self.assertIsNone(game.disambiguation)

        game.disambiguation = {
            "verb": "look",
            "full_args": ["schlüssel"],
            "ambiguous_words": ["schlüssel"],
            "candidates": [cfg["objects"]["key"], cfg["objects"]["gold_key"]],
        }
        reordered = ActionDispatcher._handle_disambiguation(
            game, "disambiguate", ["schlüssel gold"]
        )
        self.assertIsNotNone(reordered)
        assert reordered is not None
        self.assertEqual(reordered[1], ["Goldener", "Schlüssel"])
        self.assertIsNone(game.disambiguation)

        # 'schaue um' / 'schaue umher' / 'schaue dich um' perform room look and never match 'Petroleumlampe'
        game.objects["oil_lamp"] = {
            "id": "oil_lamp",
            "name": "Petroleumlampe",
            "aliases": ["petroleumlampe", "umschlag"],
            "location": "r1",
            "type": "fixture",
            "desc": "Eine Lampe.",
        }
        from engine.handlers.exploration import ExplorationHandler
        from engine.resolver import ResolutionError, Resolver

        for phrase_args in (["um"], ["umher"], ["dich", "um"]):
            game.logs.clear()
            ExplorationHandler.look(game, phrase_args)
            self.assertIsNone(game.disambiguation)
            self.assertTrue(any(game.rooms["r1"]["name"] in e["text"] for e in game.logs))
        with self.assertRaises(ResolutionError):
            Resolver.resolve_target(game, ["um"], location_filter=FILTER_ROOM)

        # Recursive container contents & held items in LLM grounding
        ctx = build_world_context(game, game.npcs[0])
        self.assertIn("Münze", ctx)
        self.assertIn("Schlüssel", ctx)

        # Hidden blocks local orders & guard greeting, leaving hide is case-insensitive
        game.hidden_in = "crate"
        game.logs.clear()
        OrderHandler.handle(game, ["bob", "bleib"])
        self.assertTrue(any(e["type"] == "error" for e in game.logs))
        self.assertFalse(game.ai._cond_player_visible(game.npcs[0], game.ai))
        game.ai.move_npc("bob", "r2")
        departs = [e for e in game.logs if "bricht nach" in e["text"] or "verlässt" in e["text"]]
        self.assertEqual(len(departs), 0)
        from engine.handlers.movement import MovementHandler
        MovementHandler.handle(game, ["Raus"])
        self.assertIsNone(game.hidden_in)

    def test_hide_reflexive_pronoun_and_exit_synonyms(self) -> None:
        cfg = copy.deepcopy(self.maupiti_ep1)
        g = GameState(cfg)
        g.location = "marie_room"
        p = RuleBasedParser(g)

        p.parse("verstecke dich unter Bett")
        self.assertEqual(g.hidden_in, "marie_bed")

        p.parse("herauskommen")
        self.assertIsNone(g.hidden_in)

        p.parse("verstecke dich unter Bett")
        self.assertEqual(g.hidden_in, "marie_bed")

        p.parse("verlasse versteck")
        self.assertIsNone(g.hidden_in)

    def test_three_seed_playtest_engine_regressions(self) -> None:
        cfg = self._base_config()
        cfg["meta"]["clock_start_minutes"] = 600  # 10:00
        cfg["objects"]["inv_letter"] = {
            "id": "inv_letter",
            "name": "Brief an Dich",
            "aliases": ["brief"],
            "location": "inventory",
            "type": "item",
        }
        cfg["objects"]["room_letter"] = {
            "id": "room_letter",
            "name": "Anonymer Brief",
            "aliases": ["brief"],
            "location": "r1",
            "type": "item",
            "weight": 0.1,
        }
        cfg["objects"]["far_item"] = {
            "id": "far_item",
            "name": "Protestblatt",
            "aliases": ["protestblatt"],
            "location": "r2",
            "type": "item",
        }
        g = GameState(cfg)
        p = RuleBasedParser(g)

        # 1. take disambiguates away from already-held inventory items
        p.parse("nimm brief")
        self.assertIsNone(g.disambiguation)
        self.assertEqual(g.objects["room_letter"]["location"], "inventory")

        # 2. Resolver does not rewrite unknown local word to unrelated global item
        g.logs.clear()
        p.parse("nimm notenblatt")
        self.assertFalse(any("protestblatt" in e["text"].lower() for e in g.logs))

        # 3. warte bis HH:MM when already at HH:MM is a clean no-op
        t_before = g.time
        cur_clock = g.format_time_display()
        g.logs.clear()
        p.parse(f"warte bis {cur_clock}")
        self.assertEqual(g.time, t_before)
        self.assertTrue(any(f"bereits {cur_clock}" in e["text"] for e in g.logs))

        # 4. SpacyParser strips conversational pronouns/modals & does not fuzzy-map questions to help
        sp = SpacyParser(g)
        if sp.available:
            g.objects["room_letter"]["location"] = "r1"
            sp.parse("ich möchte bitte den anonymen brief nehmen")
            self.assertEqual(g.objects["room_letter"]["location"], "inventory")
            g.logs.clear()
            sp.parse("Was ist hier geschehen?")
            self.assertFalse(any("VERFÜGBARE BEFEHLE" in e["text"] for e in g.logs))

    def test_wave1_wave2_pending_ambiguity_crafting_stacks_and_mach_commands(self) -> None:
        from engine.action_dispatcher import ActionDispatcher

        cfg = copy.deepcopy(self.game_config)
        cfg["objects"]["wire_a"] = {
            "id": "wire_a",
            "name": "Silberdraht",
            "aliases": ["draht"],
            "type": "item",
            "location": "inventory",
            "weight": 0.1,
        }
        cfg["objects"]["wire_b"] = {
            "id": "wire_b",
            "name": "Kupferdraht",
            "aliases": ["draht"],
            "type": "item",
            "location": "inventory",
            "weight": 0.1,
        }
        cfg["objects"]["scrap_1"] = {
            "id": "scrap_1",
            "name": "Schrott",
            "resource_id": "scrap",
            "is_resource": True,
            "count": 1,
            "type": "item",
            "location": "inventory",
            "weight": 0.2,
        }
        cfg["objects"]["tool_broken"] = {
            "id": "tool_broken",
            "name": "Lötkolben",
            "type": "item",
            "location": "inventory",
            "state": "broken",
            "weight": 0.5,
        }
        cfg["objects"]["crafted_gizmo"] = {
            "id": "crafted_gizmo",
            "name": "Testgerät",
            "type": "item",
            "location": "void",
            "weight": 0.5,
        }
        cfg["objects"]["toggle_lamp"] = {
            "id": "toggle_lamp",
            "name": "Testlampe",
            "aliases": ["lampe"],
            "type": "fixture",
            "location": cfg["meta"]["start_room"],
            "light_source": True,
            "lit": False,
        }
        cfg["combinations"].extend(
            [
                {
                    "id": "craft_need_2_scrap_overlap",
                    "verb": "use",
                    "ingredients": {"scrap_1": 1, "scrap": 1},
                    "result": "crafted_gizmo",
                },
                {
                    "id": "craft_need_tool",
                    "verb": "use",
                    "items": ["wire_a", "tool_broken"],
                    "tools": ["tool_broken"],
                    "result": "crafted_gizmo",
                },
            ]
        )
        g = GameState(validate_game_config(cfg), silent=False)
        p = RuleBasedParser(g)

        # 1. Pending interaction handles cancel and catches AmbiguityError instead of crashing
        g.pending_interaction = {"verb": "use", "args": ["Schrott"]}
        ActionDispatcher.dispatch(g, "stop", [])
        self.assertIsNone(g.pending_interaction)

        g.pending_interaction = {"verb": "use", "args": ["Schrott"]}
        ActionDispatcher.dispatch(g, "draht", [])
        self.assertIsNone(g.pending_interaction)
        self.assertIsNotNone(g.disambiguation)
        g.disambiguation = None

        # 2. Overlapping stack identifiers never double-consume a single 1-count stack; broken tools fail
        res_overlap = g.crafting.perform_recipe("craft_need_2_scrap_overlap")
        self.assertFalse(res_overlap.success)
        res_broken = g.crafting.perform_recipe("craft_need_tool")
        self.assertFalse(res_broken.success)
        self.assertEqual(res_broken.code, "tool")

        # 3. Separable "mach ... an/aus" works cleanly in RuleBasedParser and SpacyParser
        p.parse("mach lampe an")
        self.assertTrue(g.objects["toggle_lamp"]["lit"])
        p.parse("mach lampe aus")
        self.assertFalse(g.objects["toggle_lamp"]["lit"])

        sp = SpacyParser(g)
        if sp.available:
            sp.parse("mach das lampe an")
            self.assertTrue(g.objects["toggle_lamp"]["lit"])
            sp.parse("mach die lampe aus")
            self.assertFalse(g.objects["toggle_lamp"]["lit"])


class InventoryTableTests(unittest.TestCase):
    base_vocab: dict[str, Any]
    ep0: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep0_cfg = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert ep0_cfg is not None
        cls.ep0 = ep0_cfg
        cls.base_vocab = copy.deepcopy(ep0_cfg.get("vocabulary", {}))

    @classmethod
    def _table_config(cls, *, with_scale: bool = True, comb_mode: str = "discovered") -> dict[str, Any]:
        from engine.schema import validate_game_config

        cfg: dict[str, Any] = {
            "meta": {"name": "Inv Table Test", "start_room": "hall"},
            "settings": {"inventory_combinable_hint": comb_mode},
            "vocabulary": copy.deepcopy(cls.base_vocab),
            "rooms": {
                "hall": {"id": "hall", "name": "Große Halle", "desc": "Eine Halle.", "exits": {"east": "study"}},
                "study": {"id": "study", "name": "Arbeitszimmer", "desc": "Ein Zimmer.", "exits": {"west": "hall"}},
            },
            "objects": {
                "badge": {
                    "id": "badge",
                    "name": "Ausweis",
                    "aliases": ["ausweis"],
                    "location": "inventory",
                    "type": "item",
                    "weight": 0.05,
                },
                "flashlight": {
                    "id": "flashlight",
                    "name": "Taschenlampe",
                    "aliases": ["lampe"],
                    "location": "inventory",
                    "type": "item",
                    "weight": 0.4,
                    "light_source": True,
                    "lit": False,
                    "fuel": 60,
                },
                "bag": {
                    "id": "bag",
                    "name": "Umhängetasche",
                    "aliases": ["tasche"],
                    "location": "hall",
                    "type": "container",
                    "is_open": True,
                    "weight": 0.5,
                },
                "note": {
                    "id": "note",
                    "name": "Notizzettel",
                    "aliases": ["notiz", "zettel"],
                    "location": "study",
                    "type": "item",
                    "weight": 0.02,
                    "read_text": "Code 4711",
                },
                "box": {
                    "id": "box",
                    "name": "Schatulle",
                    "aliases": ["schatulle"],
                    "location": "study",
                    "type": "container",
                    "is_open": True,
                    "weight": 50.0,
                },
                "idol": {
                    "id": "idol",
                    "name": "Bronzeidol",
                    "aliases": ["idol"],
                    "location": "box",
                    "type": "item",
                    "weight": 0.67,
                },
                "key_chest": {
                    "id": "key_chest",
                    "name": "Messingschlüssel",
                    "aliases": ["schlüssel"],
                    "location": "study",
                    "type": "item",
                    "weight": 0.1,
                },
                "locked_door": {
                    "id": "locked_door",
                    "name": "Truhe",
                    "aliases": ["truhe"],
                    "location": "study",
                    "type": "container",
                    "is_open": False,
                    "is_locked": True,
                    "key_id": "key_chest",
                },
                "flute": {
                    "id": "flute",
                    "name": "Flöte",
                    "aliases": ["flöte"],
                    "location": "hall",
                    "type": "item",
                    "weight": 0.3,
                    "playable": True,
                    "play_text": "Eine klare Melodie erklingt.",
                },
                "glass": {
                    "id": "glass",
                    "name": "Trinkglas",
                    "aliases": ["glas"],
                    "location": "hall",
                    "type": "item",
                    "weight": 0.25,
                    "acoustic_boost": 0.7,
                },
                "study_door": {
                    "id": "study_door",
                    "name": "Studierzimmertür",
                    "aliases": ["tür"],
                    "location": "hall",
                    "type": "fixture",
                    "linked_exit": "east",
                    "is_open": False,
                },
                "dollars_1": {
                    "id": "dollars_1",
                    "name": "Dollarnoten",
                    "aliases": ["geld", "dollar"],
                    "location": "hall",
                    "type": "item",
                    "is_resource": True,
                    "resource_id": "dollars",
                    "count": 35,
                    "weight": 0.01,
                },
                "wire": {
                    "id": "wire",
                    "name": "Kupferdraht",
                    "aliases": ["draht"],
                    "location": "study",
                    "type": "item",
                    "weight": 0.1,
                    "combinable_hint": False,
                },
                "cell": {
                    "id": "cell",
                    "name": "Batteriezelle",
                    "aliases": ["batterie"],
                    "location": "study",
                    "type": "item",
                    "weight": 0.2,
                },
                "beacon": {
                    "id": "beacon",
                    "name": "Signalboje",
                    "aliases": ["boje"],
                    "location": "void",
                    "type": "item",
                    "weight": 0.3,
                },
                "reward": {
                    "id": "reward",
                    "name": "Briefmarke",
                    "aliases": ["briefmarke"],
                    "location": "void",
                    "type": "item",
                    "weight": 0.01,
                },
            },
            "npcs": [
                {
                    "id": "inspector",
                    "name": "Inspektor",
                    "location": "study",
                    "behavior_id": "idle",
                    "dialogue": {
                        "default": {
                            "show_badge": {
                                "label": "Ausweis",
                                "show_item": "badge",
                                "text": "Der Inspektor nickt.",
                            },
                            "gift_note": {
                                "label": "Notiz",
                                "condition": {"type": "knowledge", "value": "received_flute"},
                                "text": "Danke für die Flöte!",
                            },
                        }
                    },
                }
            ],
            "combinations": [
                {
                    "id": "make_beacon",
                    "verb": "use",
                    "items": ["wire", "cell"],
                    "blueprint": "know_beacon",
                    "result": "beacon",
                }
            ],
            "quests": {},
            "events": [],
            "narrative_trees": {},
        }
        if with_scale:
            cfg["objects"]["scale"] = {
                "id": "scale",
                "name": "Präzisionswaage",
                "aliases": ["waage"],
                "location": "hall",
                "type": "surface",
                "is_scale": True,
            }
        return validate_game_config(cfg)

    def test_empty_inventory_and_schema_validation(self) -> None:
        from engine.schema import ConfigurationError, validate_game_config
        from engine.strings import Texts

        cfg = self._table_config(with_scale=False)
        cfg["objects"]["badge"]["location"] = "hall"
        cfg["objects"]["flashlight"]["location"] = "hall"
        game = GameState(cfg)
        parser = RuleBasedParser(game)
        parser.parse("inventar")
        self.assertEqual(game.logs[-1]["text"], Texts.INV_EMPTY)
        snap = game.get_snapshot()
        self.assertTrue(snap["inventory_table"]["empty"])

        bad_hint = copy.deepcopy(cfg)
        bad_hint["settings"]["inventory_combinable_hint"] = "spoiler"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_hint)

        bad_weight = copy.deepcopy(cfg)
        bad_weight["settings"]["inventory_show_weight"] = "maybe"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_weight)

        bad_obj_hint = copy.deepcopy(cfg)
        bad_obj_hint["objects"]["badge"]["combinable_hint"] = "yes"  # type: ignore[typeddict-item]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_obj_hint)

    def test_found_location_tiered_weight_combinable_and_usage_tracking(self) -> None:
        from engine.strings import Texts

        # Without scale: weight column omitted in auto mode
        no_scale_game = GameState(self._table_config(with_scale=False))
        no_scale_cols = [c["key"] for c in no_scale_game.build_inventory_table()["columns"]]
        self.assertNotIn("weight", no_scale_cols)

        # Weighing by hand activates the adaptive weight column dynamically
        RuleBasedParser(no_scale_game).parse("wiege ausweis")
        no_scale_cols_after = [c["key"] for c in no_scale_game.build_inventory_table()["columns"]]
        self.assertIn("weight", no_scale_cols_after)

        # With scale & full playthrough checks
        game = GameState(self._table_config(with_scale=True, comb_mode="discovered"))
        parser = RuleBasedParser(game)

        # Pick up resource + container + room items + nested container item
        parser.parse("nimm dollarnoten")
        parser.parse("nimm flöte")
        parser.parse("nimm glas")
        parser.parse("lausche an tür mit glas")
        parser.parse("spiele flöte")
        parser.parse("schalte lampe ein")
        parser.parse("wiege taschenlampe")
        parser.parse("nimm umhängetasche")
        parser.parse("öffne tür")
        parser.parse("gehe osten")
        parser.parse("nimm notizzettel")
        parser.parse("lies notizzettel")
        parser.parse("nimm idol")
        parser.parse("nimm schlüssel")
        parser.parse("öffne truhe")
        # Show item that NPC ignores vs item NPC reacts to
        parser.parse("zeige notizzettel an inspektor")
        parser.parse("zeige ausweis an inspektor")
        # Check idol picked up in Arbeitszimmer (Schatulle) & preserved if dropped elsewhere
        parser.parse("gehe westen")
        parser.parse("lass idol fallen")
        parser.parse("nimm idol")

        # Weigh idol -> qualitative first, exact only after single-item scale measurement
        table_before_scale = {r["id"]: r for r in game.build_inventory_table()["rows"]}
        self.assertEqual(table_before_scale["idol"]["weight"], Texts.INV_WEIGHT_UNKNOWN)
        parser.parse("wiege idol")
        table_hand = {r["id"]: r for r in game.build_inventory_table()["rows"]}
        self.assertEqual(table_hand["idol"]["weight"], Texts.INV_WEIGHT_FEEL_LIGHT)

        # Putting two items on scale together must NOT assign combined weight to second item
        parser.parse("lege flöte auf waage")
        parser.parse("lege idol auf waage")
        self.assertEqual(game.item_meta["flute"].get("weighed_exact_kg"), 0.3)
        self.assertIsNone(game.item_meta["idol"].get("weighed_exact_kg"))

        # Taking flute off leaves idol alone on scale, measuring idol at 0,67 kg (never combined 0,97 kg)
        parser.parse("nimm flöte")
        self.assertEqual(game.item_meta["idol"].get("weighed_exact_kg"), 0.67)
        parser.parse("nimm idol")
        table_after_scale = {r["id"]: r for r in game.build_inventory_table()["rows"]}
        self.assertEqual(table_after_scale["flute"]["weight"], "0,30 kg")
        self.assertEqual(table_after_scale["idol"]["weight"], "0,67 kg")

        # Test receive_item + crafting result found_at + blueprint discovery
        parser.parse("gehe osten")
        parser.parse("nimm draht")
        parser.parse("nimm batteriezelle")
        # Before knowing blueprint: cell is "—", wire has combinable_hint=False -> "—"
        pre_bp = {r["id"]: r for r in game.build_inventory_table()["rows"]}
        self.assertEqual(pre_bp["cell"]["combinable"], Texts.INV_COMBINABLE_UNKNOWN)
        self.assertEqual(pre_bp["wire"]["combinable"], Texts.INV_COMBINABLE_UNKNOWN)

        game.add_knowledge("know_beacon")
        post_bp = {r["id"]: r for r in game.build_inventory_table()["rows"]}
        self.assertEqual(post_bp["cell"]["combinable"], Texts.INV_BOOL_YES)
        self.assertEqual(post_bp["wire"]["combinable"], Texts.INV_COMBINABLE_UNKNOWN)

        parser.parse("benutze draht mit batteriezelle")
        game.effects.process({"type": "receive_item", "item": "reward"})

        parser.parse("inventar")
        inv_log = game.logs[-1]
        self.assertIn("table", inv_log)
        self.assertIn("Inventar:", inv_log["text"])
        rows_by_id = {r["id"]: r for r in game.get_snapshot()["inventory_table"]["rows"]}

        self.assertEqual(rows_by_id["badge"]["found_at"], "Startbesitz")
        self.assertEqual(rows_by_id["badge"]["used"], "Ja")
        self.assertIn("[LEUCHTET,", rows_by_id["flashlight"]["item"])
        self.assertEqual(rows_by_id["flashlight"]["weight"], Texts.INV_WEIGHT_FEEL_LIGHT)
        self.assertEqual(rows_by_id["flashlight"]["used"], "Ja")
        self.assertEqual(rows_by_id["dollars_1"]["item"], "35x Dollarnoten")
        self.assertEqual(rows_by_id["dollars_1"]["found_at"], "Große Halle")
        self.assertEqual(rows_by_id["idol"]["found_at"], "Arbeitszimmer (Schatulle)")
        self.assertEqual(rows_by_id["idol"]["weight"], "0,67 kg")
        self.assertEqual(rows_by_id["idol"]["used"], "Ja")
        self.assertEqual(rows_by_id["note"]["used"], "Ja")
        self.assertEqual(rows_by_id["key_chest"]["used"], "Ja")
        self.assertEqual(rows_by_id["glass"]["used"], "Ja")
        self.assertEqual(rows_by_id["beacon"]["found_at"], "Arbeitszimmer")
        self.assertEqual(rows_by_id["beacon"]["used"], "Nein")
        self.assertEqual(rows_by_id["reward"]["found_at"], "Arbeitszimmer")
        self.assertIn("[OFFEN]", rows_by_id["bag"]["item"])

    def test_combinable_modes_save_load_v2_and_episode_transfer(self) -> None:
        from engine.strings import Texts

        # Mode "all" vs "off"
        cfg_all = self._table_config(with_scale=False, comb_mode="all")
        cfg_all["objects"]["cell"]["location"] = "inventory"
        cfg_all["objects"]["wire"]["location"] = "inventory"
        g_all = GameState(cfg_all)
        rows_all = {r["id"]: r for r in g_all.build_inventory_table()["rows"]}
        self.assertEqual(rows_all["cell"]["combinable"], Texts.INV_BOOL_YES)
        self.assertEqual(rows_all["wire"]["combinable"], Texts.INV_BOOL_NO)
        self.assertEqual(rows_all["badge"]["combinable"], Texts.INV_BOOL_NO)

        cfg_off = self._table_config(with_scale=False, comb_mode="off")
        g_off = GameState(cfg_off)
        cols_off = [c["key"] for c in g_off.build_inventory_table()["columns"]]
        self.assertNotIn("combinable", cols_off)

        # Save/Load v2 persistence + backwards compatibility without item_meta
        g = GameState(self._table_config(with_scale=True))
        p = RuleBasedParser(g)
        p.parse("öffne tür")
        p.parse("gehe osten")
        p.parse("nimm idol")
        p.parse("gehe westen")
        p.parse("lege idol auf waage")
        p.parse("nimm idol")
        p.parse("schalte lampe ein")

        saved = g.serialize_state()
        self.assertIn("item_meta", saved)

        g_reloaded = GameState(self._table_config(with_scale=True))
        self.assertTrue(g_reloaded.deserialize_state(saved))
        rows_reloaded = {r["id"]: r for r in g_reloaded.build_inventory_table()["rows"]}
        self.assertEqual(rows_reloaded["idol"]["found_at"], "Arbeitszimmer (Schatulle)")
        self.assertEqual(rows_reloaded["idol"]["weight"], "0,67 kg")
        self.assertEqual(rows_reloaded["idol"]["used"], "Ja")
        self.assertEqual(rows_reloaded["flashlight"]["used"], "Ja")

        legacy_save = copy.deepcopy(saved)
        legacy_save.pop("item_meta", None)
        g_legacy = GameState(self._table_config(with_scale=True))
        self.assertTrue(g_legacy.deserialize_state(legacy_save))

        # Episode transfer preserves held item_meta
        transfer = g.export_transfer_state()
        g_ep2 = GameState(self._table_config(with_scale=True), transfer_state=transfer)
        rows_ep2 = {r["id"]: r for r in g_ep2.build_inventory_table()["rows"]}
        self.assertEqual(rows_ep2["idol"]["found_at"], "Arbeitszimmer (Schatulle)")
        self.assertEqual(rows_ep2["idol"]["weight"], "0,67 kg")
        self.assertEqual(rows_ep2["idol"]["used"], "Ja")

    def test_stand_up_command_surface_dative_and_dialogue_active_condition(self) -> None:
        from engine.schema import ConfigurationError, validate_game_config
        from engine.strings import Texts

        cfg = self._table_config(with_scale=True)
        cfg["settings"]["allow_oracle"] = False
        cfg["objects"]["sill"] = {
            "id": "sill",
            "name": "Fensterbank",
            "location": "hall",
            "type": "surface",
        }
        cfg["objects"]["marie_chest"] = {
            "id": "marie_chest",
            "name": "Maries Kommode",
            "location": "hall",
            "type": "surface",
        }
        cfg["objects"]["bench_item"] = {
            "id": "bench_item",
            "name": "Glasmurmel",
            "location": "sill",
            "type": "item",
            "weight": 0.05,
        }
        cfg["objects"]["chest_item"] = {
            "id": "chest_item",
            "name": "Haarnadel",
            "location": "marie_chest",
            "type": "item",
            "weight": 0.02,
        }
        cfg["objects"]["hide_cabinet"] = {
            "id": "hide_cabinet",
            "name": "Wandschrank",
            "aliases": ["wandschrank"],
            "location": "hall",
            "type": "container",
            "is_open": True,
            "hiding_spot": True,
        }
        game = GameState(validate_game_config(cfg))
        rb = RuleBasedParser(game)

        # 1. stehe auf when standing replies MOVE_ALREADY_STANDING (not ORACLE_DISABLED)
        game.logs.clear()
        rb.parse("stehe auf")
        self.assertEqual(game.logs[-1]["text"], Texts.MOVE_ALREADY_STANDING)
        self.assertNotIn(Texts.ORACLE_DISABLED, [e["text"] for e in game.logs])

        # 2. stehe auf when hiding leaves hiding spot cleanly
        rb.parse("verstecke wandschrank")
        self.assertEqual(game.hidden_in, "hide_cabinet")
        rb.parse("stehe auf")
        self.assertIsNone(game.hidden_in)

        sp = SpacyParser(game)
        if sp.available:
            game.logs.clear()
            sp.parse("stehe auf")
            self.assertEqual(game.logs[-1]["text"], Texts.MOVE_ALREADY_STANDING)

        # 3. Surface dative grammar formatting
        game.logs.clear()
        rb.parse("schaue")
        look_text = "\n".join(e["text"] for e in game.logs)
        self.assertIn("Auf der Fensterbank: Glasmurmel", look_text)
        self.assertIn("Auf Maries Kommode: Haarnadel", look_text)
        self.assertIn("Auf der Präzisionswaage ist nichts.", look_text)

        # 4. dialogue_active condition + NPC knowledge/greetings schema validation
        self.assertFalse(game.events.evaluate_condition({"type": "dialogue_active"}))
        self.assertTrue(game.events.evaluate_condition({"type": "dialogue_active", "not": True}))
        game.dialogue_active = True
        self.assertTrue(game.events.evaluate_condition({"type": "dialogue_active"}))
        self.assertFalse(game.events.evaluate_condition({"type": "dialogue_active", "not": True}))

        bad_knowledge = copy.deepcopy(cfg)
        bad_knowledge["npcs"][0]["knowledge"] = [""]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_knowledge)

        bad_greetings = copy.deepcopy(cfg)
        bad_greetings["npcs"][0]["dialogue"]["default"]["greetings"] = [{"priority": 1}]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_greetings)

    def test_clickable_affordances_modes_anti_spoiler_and_validation(self) -> None:
        from engine.schema import ConfigurationError, validate_game_config

        cfg = self._table_config(with_scale=False)
        cfg["knowledge_notes"] = {"seen_clue": "Eine wichtige Spur."}
        cfg["objects"]["scenery_dust"] = {
            "id": "scenery_dust",
            "name": "Staubflocken",
            "location": "hall",
            "type": "scenery",
            "desc": "Staub.",
        }
        cfg["objects"]["peek_window"] = {
            "id": "peek_window",
            "name": "Flurfenster",
            "aliases": ["fenster"],
            "location": "hall",
            "type": "fixture",
            "connects_to": "study",
            "sight": "peek",
            "desc": "Ein Fenster ins Arbeitszimmer.",
        }
        cfg["objects"]["glow_button"] = {
            "id": "glow_button",
            "name": "Notknopf",
            "aliases": ["notknopf"],
            "location": "hall",
            "type": "fixture",
            "visible_in_dark": True,
            "desc": "Leuchtet im Dunkeln.",
        }
        cfg["objects"]["hide_cupboard"] = {
            "id": "hide_cupboard",
            "name": "Besenschrank",
            "aliases": ["besenschrank"],
            "location": "hall",
            "type": "container",
            "is_open": True,
            "hiding_spot": True,
            "desc": "Geräumiger Schrank.",
        }
        cfg["npcs"].extend(
            [
                {
                    "id": "guard_masked",
                    "name": "Räuber",
                    "location": "hall",
                    "behavior_id": "idle",
                    "overrides": [
                        {
                            "id": "mask_override",
                            "condition": {"type": "knowledge", "value": "mask_on"},
                            "target": "hall",
                            "priority": 50,
                            "concealed_name": "Vermummte Gestalt",
                        }
                    ],
                    "dialogue": {
                        "default": {
                            "greeting": "Wer da?",
                            "visible_topic": {
                                "label": "Nach dem Schlüssel fragen",
                                "text": "Welcher Schlüssel?",
                            },
                            "hidden_secret": {
                                "label": "Geheimnis",
                                "hidden": True,
                                "keywords": ["geheimnis"],
                                "text": "Psst.",
                            },
                            "locked_topic": {
                                "label": "Verschlossenes Thema",
                                "condition": {"type": "knowledge", "value": "never_learned"},
                                "text": "Nein.",
                            },
                        }
                    },
                },
                {
                    "id": "remote_voice",
                    "name": "Funkzentrale",
                    "location": "void",
                    "remote_comms": True,
                    "behavior_id": "idle",
                },
                {
                    "id": "dead_npc",
                    "name": "Leiche",
                    "location": "hall",
                    "alive": False,
                    "behavior_id": "idle",
                },
            ]
        )

        # Schema validation for settings.show_affordances
        validate_game_config(cfg)
        bad_aff = copy.deepcopy(cfg)
        bad_aff["settings"]["show_affordances"] = "yes"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_aff)

        game = GameState(validate_game_config(cfg))

        # 1. Explore mode: exits, closed door -> öffne, peekable portal -> schaue durch,
        # safe object -> schaue, excludes scenery / dead / remote NPCs
        aff_explore = game.get_snapshot()["affordances"]
        self.assertTrue(aff_explore["enabled"])
        self.assertEqual(aff_explore["mode"], "explore")
        cmds = [c["command"] for c in aff_explore["chips"]]
        labels = [c["label"] for c in aff_explore["chips"]]
        self.assertIn("osten", cmds)
        self.assertIn("öffne Studierzimmertür", cmds)
        self.assertIn("schaue durch Flurfenster", cmds)
        self.assertIn("rede mit Räuber", cmds)
        self.assertIn("notizen", cmds)
        self.assertNotIn("schaue Staubflocken", cmds)
        self.assertNotIn("rede mit Funkzentrale", cmds)
        self.assertNotIn("rede mit Leiche", cmds)
        self.assertTrue(any(l == "Osten" for l in labels))

        # Concealed NPC hides real name in command & label
        game.add_knowledge("mask_on")
        aff_masked = game.build_affordances()
        npc_cmds = [c["command"] for c in aff_masked["chips"] if c["kind"] == "npc"]
        self.assertIn("schaue Vermummte Gestalt", npc_cmds)
        self.assertFalse(any("Räuber" in cmd for cmd in npc_cmds))

        # Dark room hides non-visible_in_dark items & NPCs
        game.rooms["hall"]["dark"] = True
        aff_dark = game.build_affordances()
        dark_cmds = [c["command"] for c in aff_dark["chips"]]
        self.assertFalse(any(c["kind"] == "npc" for c in aff_dark["chips"]))
        self.assertIn("schaue Notknopf", dark_cmds)
        self.assertNotIn("schaue Flöte", dark_cmds)
        game.rooms["hall"]["dark"] = False

        # 2. Hidden mode
        game.hidden_in = "hide_cupboard"
        aff_hidden = game.build_affordances()
        self.assertEqual(aff_hidden["mode"], "hidden")
        self.assertEqual(
            [c["command"] for c in aff_hidden["chips"]],
            ["raus", "schaue", "lausche", "warte"],
        )
        game.hidden_in = None

        # 3. Dialogue mode exposes only unlocked visible topics (never hidden/locked)
        guard = next(n for n in game.npcs if n["id"] == "guard_masked")
        game.dialogue_active = True
        game.dialogue_partner = guard
        aff_dlg = game.build_affordances()
        self.assertEqual(aff_dlg["mode"], "dialogue")
        dlg_labels = [c["label"] for c in aff_dlg["chips"]]
        self.assertTrue(any("Nach dem Schlüssel fragen" in lbl for lbl in dlg_labels))
        self.assertFalse(any("Geheimnis" in lbl for lbl in dlg_labels))
        self.assertFalse(any("Verschlossenes Thema" in lbl for lbl in dlg_labels))
        self.assertIn("tschüss", [c["command"] for c in aff_dlg["chips"]])
        game.dialogue_active = False
        game.dialogue_partner = None

        # 4. Disambiguation mode
        game.disambiguation = {
            "verb": "take",
            "full_args": ["brief"],
            "ambiguous_words": ["brief"],
            "candidates": [{"id": "a", "name": "Brief A"}, {"id": "b", "name": "Brief B"}],
        }
        aff_dis = game.build_affordances()
        self.assertEqual(aff_dis["mode"], "disambiguation")
        self.assertEqual([c["command"] for c in aff_dis["chips"]], ["1", "2", "stop"])
        game.disambiguation = None

        # 5. settings.show_affordances = False disables snapshot affordances
        game.config["settings"]["show_affordances"] = False
        aff_off = game.get_snapshot()["affordances"]
        self.assertFalse(aff_off["enabled"])
        self.assertEqual(aff_off["chips"], [])

    def test_wave1_story_loader_dups_clone_isolation_ausgang_and_disambiguation(self) -> None:
        from engine.schema import ConfigurationError
        from engine.story_loader import StoryLoader

        # 1. StoryLoader rejects intra-layer duplicate IDs (while allowing overlay over base)
        with self.assertRaises(ConfigurationError):
            StoryLoader._merge_by_id(
                [],
                [{"id": "dup_e", "trigger": "manual"}, {"id": "dup_e", "trigger": "manual"}],
            )
        with self.assertRaises(ConfigurationError):
            StoryLoader._merge_by_id(
                [{"id": "dup_c", "trigger": "manual"}, {"id": "dup_c", "trigger": "manual"}],
                [],
            )
        merged = StoryLoader._merge_by_id(
            [{"id": "shared", "val": 1}], [{"id": "shared", "val": 2}]
        )
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["val"], 2)

        # 2. GameState.clone() preserves source RNG and isolates config/quests, deserialize resets last_subject_id
        cfg = validate_game_config(
            {
                "meta": {"title": "Clone & Disambig", "start_room": "room_a", "module": "w1"},
                "rooms": {
                    "room_a": {
                        "id": "room_a",
                        "name": "Raum A",
                        "desc": "Start.",
                        "exits": {"out": "room_b"},
                    },
                    "room_b": {
                        "id": "room_b",
                        "name": "Draußen",
                        "desc": "Außen.",
                        "exits": {"south": "room_a"},
                    },
                },
                "objects": {
                    "book_1": {
                        "id": "book_1",
                        "name": "Buch der Geheimnisse Alpha",
                        "aliases": ["buch geheimnisse"],
                        "desc": "A",
                        "location": "room_a",
                        "type": "item",
                        "weight": 0.5,
                    },
                    "book_2": {
                        "id": "book_2",
                        "name": "Buch der Geheimnisse Beta",
                        "aliases": ["buch geheimnisse"],
                        "desc": "B",
                        "location": "room_a",
                        "type": "item",
                        "weight": 0.5,
                    },
                    "red_ball": {
                        "id": "red_ball",
                        "name": "Rote Kugel",
                        "desc": "Kugel",
                        "location": "inventory",
                        "type": "item",
                        "weight": 0.2,
                    },
                    "crate_1": {
                        "id": "crate_1",
                        "name": "Rote Kiste Holz",
                        "desc": "Holz",
                        "location": "room_a",
                        "type": "container",
                        "is_open": True,
                    },
                    "crate_2": {
                        "id": "crate_2",
                        "name": "Rote Kiste Metall",
                        "desc": "Metall",
                        "location": "room_a",
                        "type": "container",
                        "is_open": True,
                    },
                },
                "npcs": [],
                "quests": {
                    "q1": {
                        "title": "Quest 1",
                        "stages": {0: {"desc": "Start"}},
                        "start_stage": 0,
                    }
                },
                "vocabulary": StoryLoader._get_default_vocabulary(),
            }
        )
        g = GameState(cfg, silent=False)
        rng_before = g.rng.getstate()
        cloned = g.clone()
        self.assertEqual(g.rng.getstate(), rng_before)
        cloned.config["meta"]["title"] = "Mutated"
        cloned.quests.definitions["q1"]["title"] = "MutatedQ"
        self.assertEqual(g.config["meta"]["title"], "Clone & Disambig")
        self.assertEqual(g.quests.definitions["q1"]["title"], "Quest 1")

        g.last_subject_id = "stale_entity"
        snap_save = g.serialize_state()
        self.assertTrue(g.deserialize_state(snap_save))
        self.assertIsNone(g.last_subject_id)

        # 3. Disambiguation with pre-cleaned stopwords ("buch der geheimnisse")
        p = RuleBasedParser(g)
        p.parse("untersuche buch der geheimnisse")
        self.assertIsNotNone(g.disambiguation)
        p.parse("Buch der Geheimnisse Beta")
        self.assertIsNone(g.disambiguation)
        self.assertTrue(any(e["text"] == "B" for e in g.logs))

        # 4. Disambiguation with shared prefix tokens in two-object command ("put rote kugel in rote kiste")
        p.parse("lege rote kugel in rote kiste")
        self.assertIsNotNone(g.disambiguation)
        p.parse("Rote Kiste Metall")
        self.assertIsNone(g.disambiguation)
        self.assertEqual(g.objects["red_ball"]["location"], "crate_2")

        # 5. Clickable "Ausgang" exit affordance command ("ausgang") moves via "out"
        aff_out = [c["command"] for c in g.build_affordances()["chips"] if c["kind"] == "exit"]
        self.assertIn("ausgang", aff_out)
        p.parse("ausgang")
        self.assertEqual(g.location, "room_b")

    def test_wave2_parser_pending_escape_orders_cli_debug_and_tools(self) -> None:
        from tools.cli_debug import compute_state_diff, main as cli_debug_main
        from tools.sim_viewer import _DIR_OFFSETS, run_viewer

        cfg = copy.deepcopy(self.ep0)
        cfg["npcs"].append(
            {
                "id": "jean_luc",
                "name": "Jean Luc",
                "aliases": ["jean luc"],
                "location": "central_hub",
                "orders": {"enabled": True},
                "dialogue": {"default": {"greeting": "Ja?"}},
            }
        )
        g = GameState(validate_game_config(cfg), silent=True)
        p = RuleBasedParser(g)

        # 1. "nach norden" & "in richtung süden"
        p.parse("nach norden")
        self.assertEqual(g.location, "test_chamber")
        p.parse("in richtung süden")
        self.assertEqual(g.location, "central_hub")

        # 2. _handle_pending lets meta command "look"/"help" escape cleanly
        p.parse("benutze")
        ActionDispatcher.dispatch(g, "use", ["stahlschlüssel"])
        g.pending_interaction = {"verb": "use", "args": ["laterne"]}
        p.parse("hilfe")
        self.assertIsNone(g.pending_interaction)

        # 3. Unpunctuated multi-word NPC order & <3 char room substring rejected
        from engine.handlers.orders import OrderHandler

        self.assertIsNotNone(OrderHandler.extract_addressed_order(g, "Jean Luc geh nach norden"))
        self.assertIsNone(OrderHandler._resolve_room_target(g, ["ce"]))

        # 4. cli_debug --jsonl emits JSON on missing script & diffs extended fields
        err_buf = io.StringIO()
        code = cli_debug_main(["--module", "test_lab", "--script", "/no/such/file.txt", "--jsonl"], stdout=err_buf)
        self.assertEqual(code, 1)
        self.assertIn('"error":', err_buf.getvalue())
        diffs = compute_state_diff(
            {"location": "a", "elevation": 0, "stability": 100.0, "clocks": {"c": {"current": 0}}},
            {"location": "a", "elevation": 1, "stability": 80.0, "clocks": {"c": {"current": 2}}},
        )
        self.assertEqual(diffs["elevation"], {"from": 0, "to": 1})
        self.assertEqual(diffs["stability"], {"from": 100.0, "to": 80.0})

        # 5. sim_viewer supports diagonal directions and handles missing chapter
        for d in ("northeast", "northwest", "southeast", "southwest"):
            self.assertIn(d, _DIR_OFFSETS)
        with patch("tools.sim_viewer.StoryLoader.load_chapter", return_value=None), patch(
            "sys.argv", ["sim_viewer", "nonexistent_mod"]
        ):
            run_viewer()

    def test_playtest_polish_regressions(self) -> None:
        from engine.handlers.exploration import ExplorationHandler
        from engine.handlers.mechanics import MechanicsHandler
        from engine.parser.spacy_parser import SpacyParser

        cfg = copy.deepcopy(self.ep0)
        cfg["objects"].update(
            {
                "scrap_stack": {
                    "id": "scrap_stack",
                    "name": "Metallschrott",
                    "desc": "Ein Haufen Schrott.",
                    "location": "central_hub",
                    "type": "item",
                    "is_resource": True,
                    "count": 3,
                    "aliases": ["schrott"],
                },
                "test_crate": {
                    "id": "test_crate",
                    "name": "Versuchskiste",
                    "desc": "Eine Kiste.",
                    "location": "central_hub",
                    "type": "item",
                    "aliases": ["kiste"],
                },
                "repair_tool": {
                    "id": "repair_tool",
                    "name": "Werkzeug",
                    "desc": "Ein Schraubenschlüssel.",
                    "location": "inventory",
                    "type": "item",
                    "is_tool": True,
                    "aliases": ["werkzeug"],
                },
            }
        )
        g = GameState(validate_game_config(cfg), silent=False)

        # 1. SpacyParser ignores punctuation tokens for verb matching on freeform questions
        sp = SpacyParser(g)
        if sp.available:
            g.logs.clear()
            sp.parse("Können Sie mir erzählen was mit Marie passiert ist?")
            self.assertFalse(any(Texts.HELP_TEXT in entry["text"] for entry in g.logs))
            self.assertTrue(any(entry["type"] == "error" for entry in g.logs))

            g.logs.clear()
            sp.parse("?")
            self.assertTrue(any(Texts.HELP_TEXT in entry["text"] for entry in g.logs))

        # 2. ExplorationHandler.look shows resource stack count ("3x Metallschrott")
        g.logs.clear()
        ExplorationHandler.look(g, [])
        self.assertTrue(any("3x Metallschrott" in entry["text"] for entry in g.logs))

        # 3. receive_item does not re-log EFFECT_ITEM_RECEIVED when already in inventory
        g.logs.clear()
        g.effects.process({"type": "receive_item", "item": "test_crate"})
        received_logs_first = [
            e for e in g.logs if Texts.EFFECT_ITEM_RECEIVED.format(name="Versuchskiste") in e["text"]
        ]
        self.assertEqual(len(received_logs_first), 1)
        g.logs.clear()
        g.effects.process({"type": "receive_item", "item": "test_crate"})
        received_logs_second = [
            e for e in g.logs if Texts.EFFECT_ITEM_RECEIVED.format(name="Versuchskiste") in e["text"]
        ]
        self.assertEqual(len(received_logs_second), 0)

        # 4. _mark_broken appends BROKEN_SUFFIX and fix restores original name
        crate = g.objects["test_crate"]
        MechanicsHandler._mark_broken(crate)
        self.assertEqual(crate["name"], f"Versuchskiste{Texts.BROKEN_SUFFIX}")
        MechanicsHandler.fix(g, ["kiste", "mit", "werkzeug"])
        self.assertEqual(crate["name"], "Versuchskiste")


if __name__ == "__main__":
    unittest.main()
