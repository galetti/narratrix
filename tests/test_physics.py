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


class PhysicsAndSimulationStressTests(unittest.TestCase):
    game_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert config is not None
        cls.game_config = config

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config), silent=False)
        room_id = self.game.location
        self.game.objects["test_scale"] = {
            "id": "test_scale",
            "name": "Präzisionswaage",
            "desc": "Eine digitale Waage.",
            "type": TYPE_SURFACE,
            "is_scale": True,
            "location": room_id,
            "weight": float("inf"),
            "level": 0,
        }
        self.game.objects["small_pouch"] = {
            "id": "small_pouch",
            "name": "Lederbeutel",
            "desc": "Ein kleiner Beutel.",
            "type": TYPE_CONTAINER,
            "is_open": True,
            "location": LOC_INVENTORY,
            "weight": 0.5,
            "max_weight": 3.0,
            "level": 0,
        }
        self.game.objects["inner_case"] = {
            "id": "inner_case",
            "name": "Metallkassette",
            "desc": "Eine robuste Kassette.",
            "type": TYPE_CONTAINER,
            "is_open": True,
            "location": LOC_INVENTORY,
            "weight": 1.0,
            "max_weight": 10.0,
            "level": 0,
        }
        self.game.objects["lead_ingot"] = {
            "id": "lead_ingot",
            "name": "Bleibarren",
            "desc": "Schweres Blei.",
            "type": "item",
            "location": LOC_INVENTORY,
            "weight": 2.0,
            "level": 0,
        }
        self.game.objects["heavy_anvil"] = {
            "id": "heavy_anvil",
            "name": "Stahlblock",
            "desc": "Extrem schwer.",
            "type": "item",
            "location": LOC_INVENTORY,
            "weight": 25.0,
            "level": 0,
        }
        self.game.objects["raw_acid"] = {
            "id": "raw_acid",
            "name": "Säurepfütze",
            "desc": "Ätzende Flüssigkeit.",
            "type": "item",
            "matter": MATTER_LIQUID,
            "location": room_id,
            "weight": 1.0,
            "level": 0,
        }

    def test_nested_container_scale_weight_and_cyclic_guard(self) -> None:
        # Bleibarren (2kg) in Lederbeutel (0.5kg), Lederbeutel in Metallkassette (1kg)
        MechanicsHandler.put(self.game, ["Bleibarren", "in", "Lederbeutel"])
        self.assertEqual(self.game.objects["lead_ingot"]["location"], "small_pouch")
        MechanicsHandler.put(self.game, ["Lederbeutel", "in", "Metallkassette"])
        self.assertEqual(self.game.objects["small_pouch"]["location"], "inner_case")

        # Zyklische Verschachtelung (Metallkassette in Lederbeutel) muss scheitern
        self.game.objects["small_pouch"]["location"] = LOC_INVENTORY
        self.game.objects["inner_case"]["location"] = "small_pouch"
        MechanicsHandler.put(self.game, ["Lederbeutel", "in", "Metallkassette"])
        self.assertEqual(self.game.objects["small_pouch"]["location"], LOC_INVENTORY)

        # Korrekte Schachtelung auf die Waage legen -> 1.0 + 0.5 + 2.0 = 3.5 kg
        self.game.objects["inner_case"]["location"] = LOC_INVENTORY
        self.game.objects["small_pouch"]["location"] = "inner_case"
        self.game.objects["lead_ingot"]["location"] = "small_pouch"
        MechanicsHandler.put(self.game, ["Metallkassette", "auf", "Präzisionswaage"])
        self.assertEqual(self.game.objects["inner_case"]["location"], "test_scale")

        self.assertTrue(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "id": "test_scale", "value": 3.5}
            )
        )
        ExplorationHandler.look(self.game, ["Präzisionswaage"])
        self.assertIn("3.50 kg", self.game.logs[-1]["text"])

    def test_scale_weight_keys_operators_tolerance_and_schema(self) -> None:
        MechanicsHandler.put(self.game, ["Bleibarren", "auf", "Präzisionswaage"])
        for key in ("item", "id", "target", "container"):
            self.assertTrue(
                self.game.events.evaluate_condition(
                    {"type": "scale_weight", key: "test_scale", "value": 2.0}
                )
            )
        self.assertTrue(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "op": ">=", "value": 2.0}
            )
        )
        self.assertTrue(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "op": "<=", "value": 2.0}
            )
        )
        self.assertTrue(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "op": ">", "value": 1.5}
            )
        )
        self.assertTrue(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "op": "<", "value": 2.5}
            )
        )
        self.assertTrue(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "value": 2.05, "tolerance": 0.1}
            )
        )

        # Schema validation checks for scale_weight
        base_cfg = copy.deepcopy(self.game_config)
        base_cfg["objects"]["test_scale"] = {
            "id": "test_scale",
            "name": "Testwaage",
            "desc": "Waage",
            "location": self.game.location,
            "type": TYPE_SURFACE,
            "is_scale": True,
        }
        for bad_cond in (
            {"type": "scale_weight", "item": "test_scale"},
            {"type": "scale_weight", "item": "test_scale", "value": True},
            {"type": "scale_weight", "item": "test_scale", "value": 2.0, "op": "!="},
            {"type": "scale_weight", "item": "test_scale", "value": 2.0, "tolerance": -0.1},
        ):
            cfg = copy.deepcopy(base_cfg)
            cfg["events"] = [{"id": "bad_scale_evt", "trigger": "condition", "condition": bad_cond, "effects": []}]
            with self.assertRaises(ConfigurationError):
                validate_game_config(cfg)

    def test_empty_resource_stack_weighs_zero(self) -> None:
        self.game.objects["empty_bolts"] = {
            "id": "empty_bolts",
            "name": "Schrauben",
            "desc": "Leerer Vorrat.",
            "type": "item",
            "is_resource": True,
            "count": 0,
            "location": "test_scale",
            "weight": 0.5,
            "level": 0,
        }
        self.assertEqual(CommonHandler.get_contained_weight(self.game, "test_scale"), 0.0)
        self.assertEqual(
            CommonHandler.get_total_weight(self.game, self.game.objects["empty_bolts"]),
            0.0,
        )

    def test_broken_and_sabotaged_scale_behavior(self) -> None:
        MechanicsHandler.put(self.game, ["Bleibarren", "auf", "Präzisionswaage"])
        for broken_state in (STATE_BROKEN, STATE_SABOTAGED):
            self.game.objects["test_scale"]["state"] = broken_state
            self.assertFalse(
                self.game.events.evaluate_condition(
                    {"type": "scale_weight", "item": "test_scale", "value": 2.0}
                )
            )
            ExplorationHandler.look(self.game, ["Präzisionswaage"])
            self.assertIn(Texts.LOOK_SCALE_DISPLAY_BROKEN, self.game.logs[-1]["text"])

            start = len(self.game.logs)
            MechanicsHandler.put(self.game, ["Lederbeutel", "auf", "Präzisionswaage"])
            self.assertIn(
                Texts.SCALE_DISPLAY_BROKEN.format(scale="Präzisionswaage"),
                [e["text"] for e in self.game.logs[start:]],
            )
            self.game.objects["small_pouch"]["location"] = LOC_INVENTORY

    def test_live_scale_display_on_put_nested_and_take(self) -> None:
        # 1. Direkt auf Waage legen -> Live-Display
        start = len(self.game.logs)
        MechanicsHandler.put(self.game, ["Metallkassette", "auf", "Präzisionswaage"])
        self.assertIn(
            Texts.SCALE_DISPLAY_UPDATE.format(scale="Präzisionswaage", weight=1.0),
            [e["text"] for e in self.game.logs[start:]],
        )
        # 2. In verschachtelten Container auf Waage legen -> Live-Display
        start = len(self.game.logs)
        MechanicsHandler.put(self.game, ["Bleibarren", "in", "Metallkassette"])
        self.assertIn(
            Texts.SCALE_DISPLAY_UPDATE.format(scale="Präzisionswaage", weight=3.0),
            [e["text"] for e in self.game.logs[start:]],
        )
        # 3. Einzelnes Item von Waage nehmen -> Live-Display
        start = len(self.game.logs)
        InventoryHandler.take(self.game, ["Bleibarren"])
        self.assertIn(
            Texts.SCALE_DISPLAY_UPDATE.format(scale="Präzisionswaage", weight=1.0),
            [e["text"] for e in self.game.logs[start:]],
        )
        # 4. take all nimmt Metallkassette von Waage -> Live-Display 0.00 kg
        start = len(self.game.logs)
        InventoryHandler.take(self.game, ["all"])
        self.assertIn(
            Texts.SCALE_DISPLAY_UPDATE.format(scale="Präzisionswaage", weight=0.0),
            [e["text"] for e in self.game.logs[start:]],
        )

    def test_weigh_command_with_parsers_and_edge_cases(self) -> None:
        rule_parser = RuleBasedParser(self.game)
        spacy_parser = SpacyParser(self.game)

        # 1. Einzelobjekt in der Hand abschätzen (2.0 kg -> medium)
        rule_parser.parse("wiege Bleibarren")
        self.assertEqual(self.game.objects["lead_ingot"]["location"], LOC_INVENTORY)
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.WEIGH_FEEL_MEDIUM.format(item="Bleibarren"),
        )

        # 2. Individueller weight_hint hat Vorrang
        self.game.objects["lead_ingot"]["weight_hint"] = "Verdächtig leicht – vielleicht hohl?"
        rule_parser.parse("abwägen Bleibarren")
        self.assertEqual(self.game.logs[-1]["text"], "Verdächtig leicht – vielleicht hohl?")
        self.game.objects["lead_ingot"].pop("weight_hint", None)

        # 3. Hinweis auf 'lege ... auf ...' bei Waagen-Präposition
        rule_parser.parse("wiege Bleibarren auf Präzisionswaage")
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.WEIGH_USE_PUT_FOR_SCALE.format(
                item="Bleibarren", scale="Präzisionswaage"
            ),
        )

        # 4. Zwei Objekte vergleichen (Bleibarren 2.0 kg vs Lederbeutel 0.5 kg)
        rule_parser.parse("wiege Bleibarren gegen Lederbeutel")
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.WEIGH_COMPARE_HEAVIER.format(
                heavier="Bleibarren", lighter="Lederbeutel"
            ),
        )

        # 5. Gleich schwere Objekte (innerhalb Wahrnehmungstoleranz)
        self.game.objects["small_pouch"]["weight"] = 2.04
        spacy_parser.parse("wiege Bleibarren gegen Lederbeutel")
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.WEIGH_COMPARE_EQUAL.format(a="Bleibarren", b="Lederbeutel"),
        )

        # 6. Identisches Objekt vergleichen
        rule_parser.parse("wiege Bleibarren mit Bleibarren")
        self.assertEqual(self.game.logs[-1]["text"], Texts.WEIGH_COMPARE_SAME)

        # 7. Flüssigkeit und Waage selbst lassen sich nicht abwägen
        self.game.objects["raw_acid"]["location"] = LOC_INVENTORY
        rule_parser.parse("wiege Säurepfütze")
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.WEIGH_LIQUID.format(item="Säurepfütze"),
        )
        rule_parser.parse("wiege Präzisionswaage")
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.WEIGH_TOO_HEAVY.format(item="Präzisionswaage"),
        )

    def test_systemic_gravity_effects_scales_and_weighing(self) -> None:
        # 1. Schwerelosigkeit (0.0 g)
        self.game.effects.process({"type": "set_gravity", "value": 0.0})
        self.assertEqual(self.game.get_room_gravity(), 0.0)
        self.assertTrue(
            self.game.events.evaluate_condition({"type": "gravity", "value": 0.0})
        )

        # Raum-Look zeigt Schwerelosigkeits-Hinweis, Waagen-Look zeigt Zero-G-Display
        start = len(self.game.logs)
        ExplorationHandler.look(self.game, [])
        self.assertIn(Texts.LOOK_ZERO_G, [e["text"] for e in self.game.logs[start:]])

        ExplorationHandler.look(self.game, ["Präzisionswaage"])
        self.assertIn(Texts.LOOK_SCALE_DISPLAY_ZERO_G, self.game.logs[-1]["text"])

        # Ablegen auf Waage meldet 0.00 kg / Schwerelosigkeit, scale_weight triggert nicht
        start = len(self.game.logs)
        MechanicsHandler.put(self.game, ["Bleibarren", "auf", "Präzisionswaage"])
        self.assertIn(
            Texts.SCALE_DISPLAY_ZERO_G.format(scale="Präzisionswaage"),
            [e["text"] for e in self.game.logs[start:]],
        )
        self.assertFalse(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "value": 2.0}
            )
        )
        self.assertFalse(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "value": 0.0}
            )
        )

        # Hand-Wiegen in Schwerelosigkeit nicht möglich
        MechanicsHandler.weigh(self.game, ["Lederbeutel"])
        self.assertEqual(self.game.logs[-1]["text"], Texts.WEIGH_ZERO_G)

        # 2. Reduzierte Schwerkraft (0.5 g): 2.0 kg Masse -> 1.00 kg auf Waage
        self.game.effects.process({"type": "set_gravity", "value": 0.5})
        ExplorationHandler.look(self.game, ["Präzisionswaage"])
        self.assertIn("1.00 kg", self.game.logs[-1]["text"])
        self.assertTrue(
            self.game.events.evaluate_condition(
                {"type": "scale_weight", "item": "test_scale", "value": 1.0}
            )
        )
        # 1.5 kg Kiste wiegt bei 0.5 g gefühlt 0.75 kg -> light (statt medium)
        self.game.objects["inner_case"]["weight"] = 1.5
        MechanicsHandler.weigh(self.game, ["Metallkassette"])
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.WEIGH_FEEL_LIGHT.format(item="Metallkassette"),
        )

        # 3. set_gravity "all" und Persistenz über Save/Load
        self.game.effects.process({"type": "set_gravity", "room": "all", "value": 0.25})
        for rid in self.game.rooms:
            self.assertEqual(self.game.get_room_gravity(rid), 0.25)
        saved = self.game.serialize_state()
        restored = GameState(copy.deepcopy(self.game_config), silent=True)
        restored.deserialize_state(saved)
        self.assertEqual(restored.get_room_gravity(), 0.25)

        # 4. Schema-Validierung für ungültige gravity / set_gravity
        base_cfg = copy.deepcopy(self.game_config)
        bad_room_cfg = copy.deepcopy(base_cfg)
        bad_room_cfg["rooms"][self.game.location]["gravity"] = -0.5
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_room_cfg)

        bad_eff_cfg = copy.deepcopy(base_cfg)
        bad_eff_cfg["events"] = [
            {
                "id": "bad_grav_eff",
                "trigger": "manual",
                "effects": [{"type": "set_gravity", "value": -1.0}],
            }
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_eff_cfg)

    def test_zero_g_elevation_drop_and_liquid_lifecycle(self) -> None:
        # 1. Elevation & Reachability in Zero-G
        self.game.objects["high_panel"] = {
            "id": "high_panel",
            "name": "Wartungsklappe",
            "desc": "Hoch oben.",
            "type": "item",
            "location": self.game.location,
            "weight": 1.0,
            "level": 3,
        }
        self.assertFalse(is_directly_reachable(self.game, self.game.objects["high_panel"]))

        # Container with liquid: one open, one closed
        self.game.objects["closed_flask"] = {
            "id": "closed_flask",
            "name": "Thermoskanne",
            "desc": "Dicht verschlossen.",
            "type": TYPE_CONTAINER,
            "is_open": False,
            "location": LOC_INVENTORY,
            "weight": 0.5,
            "max_weight": 5.0,
            "level": 0,
        }
        self.game.objects["coolant_drop"] = {
            "id": "coolant_drop",
            "name": "Kühlmittel",
            "desc": "Blaues Kühlmittel.",
            "type": "item",
            "matter": MATTER_LIQUID,
            "location": "closed_flask",
            "weight": 0.5,
            "level": 0,
        }
        # Open container holding raw_acid
        self.game.objects["raw_acid"]["location"] = "inner_case"

        # Schwerkraft abschalten -> offener Behälter verliert Flüssigkeit, geschlossener behält sie
        start = len(self.game.logs)
        self.game.effects.process({"type": "set_gravity", "value": 0.0})
        self.assertTrue(is_directly_reachable(self.game, self.game.objects["high_panel"]))
        self.assertEqual(self.game.objects["raw_acid"]["location"], self.game.location)
        self.assertTrue(self.game.objects["raw_acid"].get("floating"))
        self.assertEqual(self.game.objects["coolant_drop"]["location"], "closed_flask")
        self.assertIn(
            Texts.LIQUID_FLOAT_ESCAPE.format(item="Säurepfütze", container="Metallkassette"),
            [e["text"] for e in self.game.logs[start:]],
        )

        # Geschlossenen Behälter in Zero-G öffnen -> Flüssigkeit entweicht ebenfalls
        MechanicsHandler.open(self.game, ["Thermoskanne"])
        self.assertEqual(self.game.objects["coolant_drop"]["location"], self.game.location)
        self.assertTrue(self.game.objects["coolant_drop"].get("floating"))

        # Schweben zwischen Ebenen ohne Leiter (in Raum ohne up/down-Exit)
        self.game.rooms[self.game.location]["exits"].pop("up", None)
        self.game.rooms[self.game.location]["exits"].pop("down", None)
        start = len(self.game.logs)
        MovementHandler.handle(self.game, ["up"])
        self.assertEqual(self.game.elevation, 3)
        self.assertIn(
            Texts.MOVE_FLOAT_UP.format(level=3),
            [e["text"] for e in self.game.logs[start:]],
        )
        start = len(self.game.logs)
        MovementHandler.handle(self.game, ["down"])
        self.assertEqual(self.game.elevation, 0)
        self.assertIn(
            Texts.MOVE_FLOAT_DOWN.format(level=0),
            [e["text"] for e in self.game.logs[start:]],
        )

        # Drop in Zero-G schwebt
        start = len(self.game.logs)
        InventoryHandler.drop(self.game, ["Bleibarren"])
        self.assertIn(
            Texts.DROP_ZERO_G_SUCCESS.format(item="Bleibarren"),
            [e["text"] for e in self.game.logs[start:]],
        )

        # Schwebende Flüssigkeit ohne Behälter greifen -> Hinweis
        InventoryHandler.take(self.game, ["Kühlmittel"])
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.TAKE_LIQUID_ZERO_G_HINT.format(item="Kühlmittel"),
        )

        # Schwebende Flüssigkeit mit offenem Behälter einfangen ('fange ... mit ...')
        rule_parser = RuleBasedParser(self.game)
        rule_parser.parse("fange Kühlmittel mit Thermoskanne")
        self.assertEqual(self.game.objects["coolant_drop"]["location"], "closed_flask")
        self.assertFalse(self.game.objects["coolant_drop"].get("floating"))
        MechanicsHandler.close(self.game, ["Thermoskanne"])

        # Schwerkraft wieder an -> eingefangenes Kühlmittel überlebt, schwebende Säurepfütze geht verloren (Dead Man Walking)
        start = len(self.game.logs)
        self.game.effects.process({"type": "set_gravity", "value": 1.0})
        self.assertEqual(self.game.objects["coolant_drop"]["location"], "closed_flask")
        self.assertEqual(self.game.objects["raw_acid"]["location"], LOC_VOID)
        self.assertFalse(self.game.objects["raw_acid"].get("floating"))
        self.assertIn(
            Texts.LIQUID_GRAVITY_CRASH.format(item="Säurepfütze"),
            [e["text"] for e in self.game.logs[start:]],
        )

    def test_destruction_repair_spilling_fragile_tools_broken_invariants_and_noise(self) -> None:
        # 1. break_ + fix stellt Original-Beschreibung wieder her; defektes Reparaturwerkzeug abgelehnt
        self.game.objects["delicate_sensor"] = {
            "id": "delicate_sensor",
            "name": "Lasersensor",
            "desc": "Ein hochpräziser Lasersensor.",
            "type": "item",
            "fragile": True,
            "location": self.game.location,
            "weight": 0.5,
            "level": 0,
        }
        self.game.objects["repair_wrench"] = {
            "id": "repair_wrench",
            "name": "Schraubenschlüssel",
            "desc": "Robustes Werkzeug.",
            "type": "item",
            "is_tool": True,
            "damage": 10,
            "location": LOC_INVENTORY,
            "weight": 1.0,
            "level": 0,
        }
        MechanicsHandler.break_(self.game, ["Lasersensor"])
        self.assertEqual(self.game.objects["delicate_sensor"]["state"], STATE_BROKEN)
        self.assertEqual(self.game.objects["delicate_sensor"]["desc"], Texts.BROKEN_DESC)

        MechanicsHandler.fix(self.game, ["Lasersensor", "mit", "Schraubenschlüssel"])
        self.assertEqual(self.game.objects["delicate_sensor"]["state"], "normal")
        self.assertEqual(self.game.objects["delicate_sensor"]["desc"], "Ein hochpräziser Lasersensor.")

        self.game.objects["repair_wrench"]["state"] = STATE_BROKEN
        MechanicsHandler.break_(self.game, ["Lasersensor"])
        MechanicsHandler.fix(self.game, ["Lasersensor", "mit", "Schraubenschlüssel"])
        self.assertEqual(self.game.objects["delicate_sensor"]["state"], STATE_BROKEN)
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.TOOL_BROKEN_ERROR.format(tool="Schraubenschlüssel"),
        )
        self.game.objects["repair_wrench"]["state"] = "normal"

        # 2. 'gegen' / 'an' löst Raumobjekte via FILTER_RECURSIVE auf + zerbrechliches Werkzeug zerspringt
        self.game.objects["hard_wall_plate"] = {
            "id": "hard_wall_plate",
            "name": "Panzerplatte",
            "desc": "Massiver Stahl.",
            "type": "fixture",
            "toughness": 100,
            "location": self.game.location,
            "weight": float("inf"),
            "level": 0,
        }
        self.game.objects["fragile_vial"] = {
            "id": "fragile_vial",
            "name": "Glasphiole",
            "desc": "Dünnes Glas.",
            "type": "item",
            "fragile": True,
            "damage": 1,
            "location": LOC_INVENTORY,
            "weight": 0.2,
            "level": 0,
        }
        MechanicsHandler.break_(self.game, ["Glasphiole", "gegen", "Panzerplatte"])
        self.assertEqual(self.game.objects["fragile_vial"]["state"], STATE_BROKEN)

        # Zerbrechliches Werkzeug zerspringt auch als 'tool' gegen hartes Ziel
        self.game.objects["fragile_hammer"] = {
            "id": "fragile_hammer",
            "name": "Keramikhammer",
            "desc": "Spröde.",
            "type": "item",
            "fragile": True,
            "damage": 2,
            "location": LOC_INVENTORY,
            "weight": 0.8,
            "level": 0,
        }
        MechanicsHandler.break_(self.game, ["Panzerplatte", "mit", "Keramikhammer"])
        self.assertEqual(self.game.objects["fragile_hammer"]["state"], STATE_BROKEN)
        self.assertNotEqual(self.game.objects["hard_wall_plate"].get("state"), STATE_BROKEN)

        # 3. Verschlossener Container beim Zerstören: Inhalt fällt heraus, Flüssigkeit versickert, break_drops spawnen
        self.game.objects["locked_crate"] = {
            "id": "locked_crate",
            "name": "Versorgungsbox",
            "desc": "Eine Holzkiste.",
            "type": TYPE_CONTAINER,
            "is_open": False,
            "is_locked": True,
            "toughness": 5,
            "break_drops": ["crate_splinter"],
            "location": self.game.location,
            "weight": 10.0,
            "level": 0,
        }
        self.game.objects["crate_splinter"] = {
            "id": "crate_splinter",
            "name": "Holzsplitter",
            "desc": "Scharfer Splitter.",
            "type": "item",
            "location": LOC_VOID,
            "weight": 0.1,
            "level": 0,
        }
        self.game.objects["secret_chip"] = {
            "id": "secret_chip",
            "name": "Datenchipsatz",
            "desc": "Wichtig.",
            "type": "item",
            "location": "locked_crate",
            "weight": 0.1,
            "level": 0,
        }
        self.game.objects["raw_acid"]["location"] = "locked_crate"
        MechanicsHandler.break_(self.game, ["Versorgungsbox", "mit", "Schraubenschlüssel"])
        self.assertEqual(self.game.objects["locked_crate"]["state"], STATE_BROKEN)
        self.assertEqual(self.game.objects["secret_chip"]["location"], self.game.location)
        self.assertEqual(self.game.objects["crate_splinter"]["location"], self.game.location)
        self.assertEqual(self.game.objects["raw_acid"]["location"], LOC_VOID)

        # 4. Defekte Tools (Reichweite, Akustik) und defektes Kletterobjekt blockiert
        self.game.objects["high_item"] = {
            "id": "high_item",
            "name": "Deckenkabel",
            "desc": "Oben.",
            "type": "item",
            "location": self.game.location,
            "weight": 0.5,
            "level": 2,
        }
        self.game.objects["broken_pole"] = {
            "id": "broken_pole",
            "name": "Greifstange",
            "desc": "Verbogen.",
            "type": "item",
            "is_tool": True,
            "reach": 3,
            "state": STATE_BROKEN,
            "location": LOC_INVENTORY,
            "weight": 1.0,
            "level": 0,
        }
        InventoryHandler.take(self.game, ["Deckenkabel", "mit", "Greifstange"])
        self.assertEqual(self.game.objects["high_item"]["location"], self.game.location)
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.TOOL_BROKEN_ERROR.format(tool="Greifstange"),
        )

        self.game.objects["broken_glass"] = {
            "id": "broken_glass",
            "name": "Lauschglas",
            "desc": "Gesprungen.",
            "type": "item",
            "acoustic_boost": 0.6,
            "state": STATE_BROKEN,
            "location": LOC_INVENTORY,
            "weight": 0.2,
            "level": 0,
        }
        self.assertEqual(self.game.acoustics._player_tool_bonus(), 0.0)

        self.game.objects["broken_ladder"] = {
            "id": "broken_ladder",
            "name": "Wartungsleiter",
            "desc": "Gebrochen.",
            "type": "fixture",
            "climbable": True,
            "target_elevation": 2,
            "state": STATE_BROKEN,
            "location": self.game.location,
            "weight": float("inf"),
            "level": 0,
        }
        MovementHandler.climb(self.game, ["Wartungsleiter"])
        self.assertEqual(self.game.elevation, 0)
        self.assertEqual(
            self.game.logs[-1]["text"],
            Texts.MOVE_CLIMB_BROKEN.format(target="Wartungsleiter"),
        )

        # 5. Akustik-Alarm beim Zerstören (hörbarer Guard vs. schallisolierter Raum)
        audible_guard = {
            "id": "audible_guard",
            "name": "Wachdrohne Alpha",
            "desc": "Patrouille.",
            "location": "test_chamber",
            "behavior_id": "guard",
            "memory": {},
        }
        isolated_guard = {
            "id": "isolated_guard",
            "name": "Wachdrohne Beta",
            "desc": "Im Büro.",
            "location": "soundproof_office",
            "behavior_id": "guard",
            "memory": {},
        }
        self.game.npcs.extend([audible_guard, isolated_guard])
        self.game.objects["noise_pot"] = {
            "id": "noise_pot",
            "name": "Keramiktopf",
            "desc": "Laut beim Zerbrechen.",
            "type": "item",
            "fragile": True,
            "break_noise": 0.9,
            "location": self.game.location,
            "weight": 1.0,
            "level": 0,
        }
        MechanicsHandler.break_(self.game, ["Keramiktopf"])
        self.assertEqual(audible_guard["memory"].get("last_noise_loc"), self.game.location)
        self.assertIsNone(isolated_guard["memory"].get("last_noise_loc"))

        # 6. Schema-Validierung für break_drops / break_noise
        base_cfg = copy.deepcopy(self.game_config)
        bad_drops_cfg = copy.deepcopy(base_cfg)
        bad_drops_cfg["objects"]["central_terminal"]["break_drops"] = ["nonexistent_drop"]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_drops_cfg)

        bad_noise_cfg = copy.deepcopy(base_cfg)
        bad_noise_cfg["objects"]["central_terminal"]["break_noise"] = -0.2
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_noise_cfg)

    def test_container_scale_immovable_and_take_all_omitted_weight(self) -> None:
        self.game.objects["container_scale"] = {
            "id": "container_scale",
            "name": "Waagschale",
            "desc": "Eine tiefe Waagschale.",
            "type": TYPE_CONTAINER,
            "is_open": True,
            "is_scale": True,
            "location": self.game.location,
            "weight": 5.0,
            "level": 0,
        }
        self.game.objects["heavy_statue"] = {
            "id": "heavy_statue",
            "name": "Granitsockel",
            "desc": "Kein Gewicht definiert.",
            "type": "item",
            "location": self.game.location,
            "level": 0,
        }
        InventoryHandler.take(self.game, ["Waagschale"])
        self.assertEqual(self.game.objects["container_scale"]["location"], self.game.location)

        InventoryHandler.take(self.game, ["all"])
        self.assertEqual(self.game.objects["heavy_statue"]["location"], self.game.location)

        self.game.objects["container_scale"]["movable"] = True
        InventoryHandler.take(self.game, ["Waagschale"])
        self.assertEqual(self.game.objects["container_scale"]["location"], LOC_INVENTORY)

    def test_container_capacity_and_liquid_surface_constraints(self) -> None:
        # 25kg Stahlblock passt nicht in 3kg-Lederbeutel
        MechanicsHandler.put(self.game, ["Stahlblock", "in", "Lederbeutel"])
        self.assertEqual(self.game.objects["heavy_anvil"]["location"], LOC_INVENTORY)

        # Flüssigkeit im Raum nicht mit bloßen Händen nehmbar
        InventoryHandler.take(self.game, ["Säurepfütze"])
        self.assertNotEqual(self.game.objects["raw_acid"]["location"], LOC_INVENTORY)

        # Flüssigkeit im Inventar darf nicht auf flache Oberfläche (Waage) gelegt werden,
        # wohl aber in einen offenen Behälter (Metallkassette)
        self.game.objects["raw_acid"]["location"] = LOC_INVENTORY
        MechanicsHandler.put(self.game, ["Säurepfütze", "auf", "Präzisionswaage"])
        self.assertEqual(self.game.objects["raw_acid"]["location"], LOC_INVENTORY)
        MechanicsHandler.put(self.game, ["Säurepfütze", "in", "Metallkassette"])
        self.assertEqual(self.game.objects["raw_acid"]["location"], "inner_case")

    def test_elevation_and_closed_container_reachability_invariants(self) -> None:
        # Kassette steht im Raum auf Ebene 0, Bleibarren liegt darin
        self.game.objects["inner_case"]["location"] = self.game.location
        self.game.objects["lead_ingot"]["location"] = "inner_case"
        self.assertTrue(is_directly_reachable(self.game, self.game.objects["lead_ingot"]))

        # Kassette schließen -> Inhalt ist physisch nicht mehr direkt greifbar
        self.game.objects["inner_case"]["is_open"] = False
        self.assertFalse(is_directly_reachable(self.game, self.game.objects["lead_ingot"]))

        # Kassette wieder öffnen, aber auf Ebene 3 verschieben -> vom Boden (Ebene 0) unerreichbar
        self.game.objects["inner_case"]["is_open"] = True
        self.game.objects["inner_case"]["level"] = 3
        self.assertFalse(is_directly_reachable(self.game, self.game.objects["lead_ingot"]))
        MechanicsHandler.put(self.game, ["Lederbeutel", "in", "Metallkassette"])
        self.assertEqual(self.game.objects["small_pouch"]["location"], LOC_INVENTORY)

    def test_take_respects_closed_container_and_crafting_reads_open_carried_bag(self) -> None:
        # Item in anderem Raum oder geschlossenem Behälter darf nicht via take (auch nicht mit Greifzange) gegriffen werden
        self.game.objects["inner_case"]["location"] = self.game.location
        self.game.objects["inner_case"]["is_open"] = False
        self.game.objects["lead_ingot"]["location"] = "inner_case"
        self.game.objects["reaching_pole"] = {
            "id": "reaching_pole",
            "name": "Greifzange",
            "desc": "Lange Zange.",
            "type": "item",
            "is_tool": True,
            "reach": 2,
            "location": LOC_INVENTORY,
            "weight": 0.5,
            "level": 0,
        }
        InventoryHandler.take(self.game, ["Bleibarren", "mit", "Greifzange"])
        self.assertEqual(self.game.objects["lead_ingot"]["location"], "inner_case")

        # Zutat in offenem Beutel im Inventar soll für Crafting nutzbar sein, in geschlossenem Beutel nicht
        ep0_cfg = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert ep0_cfg is not None
        game = GameState(ep0_cfg, silent=True)
        game.location = "lower_deck"
        game.objects["small_pouch"] = {
            "id": "small_pouch",
            "name": "Lederbeutel",
            "location": LOC_INVENTORY,
            "type": "container",
            "is_open": False,
            "weight": 0.5,
        }
        game.objects["scrap_metal_1"]["location"] = "small_pouch"
        game.objects["wire_coil"]["location"] = LOC_INVENTORY

        blocked_res = game.perform_combine("Metallschrott", "Werkbank")
        self.assertFalse(blocked_res.success)

        game.objects["small_pouch"]["is_open"] = True
        open_res = game.perform_combine("Metallschrott", "Werkbank")
        self.assertTrue(open_res.success)

    def test_get_exit_doors_is_symmetric(self) -> None:
        ep0_cfg = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert ep0_cfg is not None
        game = GameState(ep0_cfg, silent=True)
        from_hub = get_exit_doors(game, "central_hub", "west")
        from_anteroom = get_exit_doors(game, "briefing_anteroom", "east")
        self.assertEqual([d["id"] for d in from_hub], ["anteroom_door"])
        self.assertEqual([d["id"] for d in from_anteroom], ["anteroom_door"])

    def test_put_rejects_fixture_and_connecting_door(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.location = "central_hub"
        game.objects["amplifying_glass"]["location"] = LOC_INVENTORY

        ActionDispatcher.dispatch(game, "put", ["Akustik-Glas", "auf", "Werkbank"])
        self.assertEqual(game.objects["amplifying_glass"]["location"], LOC_INVENTORY)

        game.objects["anteroom_door"]["is_open"] = True
        ActionDispatcher.dispatch(game, "put", ["Akustik-Glas", "in", "Vorraum-Tür"])
        self.assertEqual(game.objects["amplifying_glass"]["location"], LOC_INVENTORY)

    def test_break_protects_npcs_doors_and_blocks_unchecked_void(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.location = "room_inner_corridor_north"
        game.objects["parents_photo"]["location"] = LOC_INVENTORY

        # Normal item cannot break NPC
        ActionDispatcher.dispatch(game, "break", ["Sato", "mit", "Foto"])
        sato = next(n for n in game.npcs if n["id"] == "sato")
        self.assertNotEqual(sato.get("state"), "broken")

        # Self-target rejected
        ActionDispatcher.dispatch(game, "break", ["Foto", "mit", "Foto"])
        self.assertNotEqual(game.objects["parents_photo"].get("state"), "broken")

        # Hot/on fixture cannot void a locked door via separator "in"
        cfg0 = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg0 is not None
        game0 = GameState(cfg0)
        game0.location = "central_hub"
        game0.objects["workbench"]["state"] = "on"
        ActionDispatcher.dispatch(game0, "break", ["Vorraum-Tür", "in", "Werkbank"])
        self.assertEqual(game0.objects["anteroom_door"]["location"], "central_hub")

    def test_climb_reachability_use_state_guard_and_closed_container_held(self) -> None:
        from engine.handlers.common import CommonHandler
        from engine.parser.spacy_parser import SpacyParser

        cfg = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.location = "room_outer_waste"
        game.elevation = 0
        # maintenance_shaft is at level 2 -> cannot climb from elevation 0
        ActionDispatcher.dispatch(game, "climb", ["wartungsschacht"])
        self.assertEqual(game.elevation, 0)

        # use must not overwrite STATE_SABOTAGED
        cfg0 = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg0 is not None
        game0 = GameState(cfg0)
        game0.location = "central_hub"
        ActionDispatcher.dispatch(game0, "use", ["relais"])
        self.assertEqual(game0.objects["sabotaged_relay"]["state"], "sabotaged")

        # Key inside closed carried container is NOT held
        game0.objects["closed_box"] = {
            "id": "closed_box",
            "name": "Box",
            "desc": "Box",
            "aliases": ["box"],
            "location": LOC_INVENTORY,
            "type": TYPE_CONTAINER,
            "is_open": False,
        }
        game0.objects["amplifying_glass"]["location"] = "closed_box"
        self.assertFalse(CommonHandler.is_held_by_player(game0, game0.objects["amplifying_glass"]))

        # Resolver normalizes periods ("dr sato")
        game.location = "room_inner_corridor_north"
        sato = Resolver.find_mentioned_npc(game, ["dr", "sato"])
        self.assertIsNotNone(sato)
        assert sato is not None
        self.assertEqual(sato["id"], "sato")

        # SpacyParser prefers VERB over noun alias ("karte")
        parser = SpacyParser(game0)
        if parser.available:
            game0.objects["test_card"] = {
                "id": "test_card",
                "name": "Karte",
                "desc": "Karte",
                "aliases": ["karte"],
                "location": "central_hub",
                "type": "item",
                "weight": 0.1,
            }
            parser.parse("die karte nehmen")
            self.assertEqual(game0.objects["test_card"]["location"], LOC_INVENTORY)

    def test_use_item_with_private_object_triggers_tamper_check(self) -> None:
        cfg = validate_game_config(
            {
                "meta": {"title": "Tamper Combine", "start_room": "room", "module": "tamper"},
                "rooms": {
                    "room": {"id": "room", "name": "Büro", "desc": "Büro.", "exits": {}}
                },
                "objects": {
                    "crowbar": {
                        "id": "crowbar",
                        "name": "Brecheisen",
                        "aliases": ["brecheisen"],
                        "desc": "Eisen.",
                        "location": LOC_INVENTORY,
                        "type": "item",
                        "weight": 1.0,
                    },
                    "safe": {
                        "id": "safe",
                        "name": "Wandtresor",
                        "aliases": ["wandtresor"],
                        "desc": "Tresor.",
                        "location": "room",
                        "type": "fixture",
                        "private": True,
                        "owner": "bob",
                        "restricted_actions": ["use", "open", "take", "break"],
                    },
                    "loot": {
                        "id": "loot",
                        "name": "Akte",
                        "desc": "Akte.",
                        "location": "void",
                        "type": "item",
                        "weight": 0.1,
                    },
                },
                "npcs": [
                    {
                        "id": "bob",
                        "name": "Bob",
                        "desc": "Wächter.",
                        "location": "room",
                        "behavior_id": "idle",
                        "dialogue": {
                            "default": {"caught_snooping": "Hände weg vom Wandtresor!"}
                        },
                    }
                ],
                "combinations": [
                    {
                        "id": "pry_safe",
                        "verb": "use",
                        "items": ["crowbar", "safe"],
                        "result": "loot",
                        "message": "Aufgehebelt.",
                    }
                ],
            }
        )
        game = GameState(cfg, silent=False)
        ActionDispatcher.dispatch(game, "use", ["brecheisen", "mit", "wandtresor"])
        self.assertEqual(game.objects["loot"]["location"], "void")
        self.assertTrue(any("Hände weg vom Wandtresor!" in e["text"] for e in game.logs))

    def test_wave2_crafting_rollback_effect_safety_and_container_weights(self) -> None:
        from engine.systems.effect_processor import EffectProcessingError

        cfg = validate_game_config(
            {
                "meta": {"title": "W2 Physics", "start_room": "room", "module": "w2phys"},
                "rooms": {
                    "room": {"id": "room", "name": "Labor", "desc": "Labor.", "exits": {}}
                },
                "npcs": [],
                "objects": {
                    "tray": {
                        "id": "tray",
                        "name": "Tablett",
                        "aliases": ["tablett"],
                        "location": "room",
                        "level": 2,
                        "type": TYPE_SURFACE,
                        "movable": True,
                        "weight": 0.5,
                    },
                    "heavy_bolt": {
                        "id": "heavy_bolt",
                        "name": "Schwerbolzen",
                        "aliases": ["bolzen"],
                        "location": "tray",
                        "level": 2,
                        "type": "item",
                        "movable": False,
                    },
                    "crate_default": {
                        "id": "crate_default",
                        "name": "Kiste",
                        "aliases": ["kiste"],
                        "location": LOC_INVENTORY,
                        "type": TYPE_CONTAINER,
                        "weight": 1.0,
                    },
                    "ore": {
                        "id": "ore",
                        "name": "Erz",
                        "aliases": ["erz"],
                        "location": LOC_INVENTORY,
                        "type": "item",
                        "weight": 0.5,
                    },
                    "broken_craft": {
                        "id": "broken_craft",
                        "name": "Produkt",
                        "location": LOC_VOID,
                        "type": "item",
                    },
                },
                "combinations": [
                    {
                        "id": "bad_recipe",
                        "verb": "use",
                        "items": ["ore", "crate_default"],
                        "ingredients": {"ore": 1},
                        "result": "broken_craft",
                        "effects": [{"type": "learn", "fact": "tmp"}],
                    }
                ],
                "clocks": {"c1": {"id": "c1", "name": "C1", "max": 3}},
            }
        )
        g = GameState(cfg, silent=True)

        # 1. Container omitting is_open defaults open in put/open/close
        ActionDispatcher.dispatch(g, "put", ["erz", "in", "kiste"])
        self.assertEqual(g.objects["ore"]["location"], "crate_default")

        # 2. Failed effect in crafting rolls back ingredients & result
        g.combinations[0]["effects"] = [
            {"type": "spawn_item", "item": "ore", "location": "missing_room"}
        ]
        with self.assertRaises(EffectProcessingError):
            g.crafting.perform_recipe("bad_recipe")
        self.assertEqual(g.objects["ore"]["location"], "crate_default")
        self.assertEqual(g.objects["broken_craft"]["location"], LOC_VOID)

        # 3. Taking tray resets level=0 and leaves immovable child in room
        g.elevation = 2
        ActionDispatcher.dispatch(g, "take", ["tablett"])
        self.assertEqual(g.objects["tray"]["location"], LOC_INVENTORY)
        self.assertEqual(g.objects["tray"]["level"], 0)
        self.assertEqual(g.objects["heavy_bolt"]["location"], "room")

        # 4. drop invalidates weighed container metadata
        g.item_meta["crate_default"] = {"weighed_exact_kg": 1.5}
        ActionDispatcher.dispatch(g, "drop", ["erz"])
        self.assertIsNone(g.item_meta["crate_default"]["weighed_exact_kg"])

        # 5. damage_stability halts at <=0; bad clock delta raises EffectProcessingError
        g.effects.process(
            [
                {"type": "damage_stability", "value": 150},
                {"type": "learn", "fact": "should_not_run"},
            ]
        )
        self.assertNotIn("should_not_run", g.knowledge)
        with self.assertRaises(EffectProcessingError):
            g.effects.process({"type": "clock_tick", "clock": "c1", "delta": "bad"})


if __name__ == "__main__":
    unittest.main()
