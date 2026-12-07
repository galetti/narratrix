from __future__ import annotations

import copy
import os
from typing import Any
import unittest
from unittest.mock import patch

from engine.action_dispatcher import ActionDispatcher
from engine.access import get_exit_doors, is_directly_reachable
from engine.analysis import validate_quest_state_graph
from engine.constants import (
    FILTER_ROOM,
    LOC_INVENTORY,
    LOC_VOID,
    MATTER_LIQUID,
    STATE_BROKEN,
    STATE_SABOTAGED,
    TYPE_CONTAINER,
    TYPE_SURFACE,
)
from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.handlers.exploration import ExplorationHandler
from engine.handlers.inventory import InventoryHandler
from engine.handlers.mechanics import MechanicsHandler
from engine.handlers.movement import MovementHandler
from engine.resolver import Resolver
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.schema import ConfigurationError, validate_game_config
from engine.strings import Texts
from engine.story_loader import StoryLoader
from engine.systems.acoustics import AcousticsSystem
from engine.systems.ai import (
    Action,
    AISystem,
    Condition,
    Selector,
    Sequence,
)
from engine.systems.llm_grounding import (
    build_prompts,
    build_world_context,
    preserves_core_facts,
    sanitize_reply,
)
import engine.theme as theme
from engine.ui import copy_to_clipboard


EP0: str = "data.modules.test_lab.chapters.sandbox.config"
EP1: str = "data.modules.deep_zero.chapters.ep1_deep_zero.config"


class RuleBasedParserTests(unittest.TestCase):
    game_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert config is not None
        cls.game_config = config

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
        ep1_cfg = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert ep1_cfg is not None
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


class AcousticsSystemTests(unittest.TestCase):
    game_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert config is not None
        cls.game_config = config

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config), silent=False)
        self.acoustics = AcousticsSystem(self.game)

    def test_same_room_audibility_is_maximum(self) -> None:
        volume, direction = self.acoustics.get_audibility_info(
            "room_outer_docking", "room_outer_docking"
        )
        self.assertEqual(volume, 1.0)
        self.assertEqual(direction, "hier")

    def test_adjacent_room_audibility_and_direction(self) -> None:
        # room_outer_docking hat Exit "east" -> room_inner_corridor_north
        # Aus Sicht von room_inner_corridor_north kommt der Schall von room_outer_docking
        volume, direction = self.acoustics.get_audibility_info(
            source_room_id="room_outer_docking",
            listener_room_id="room_inner_corridor_north",
        )
        self.assertGreater(volume, 0.0)
        self.assertIn("Westen", direction)

    def test_door_damping_reduces_transmission(self) -> None:
        # Schott zur Luftschleuse/Hangar mit Tür-Dämpfung
        self.game.objects["docking_airlock_door"] = {
            "id": "docking_airlock_door",
            "name": "Schott",
            "location": "room_inner_corridor_north",
            "linked_exit": "west",
            "is_open": False,
            "acoustic_damping": 0.2,
        }
        vol_closed, _ = self.acoustics.get_audibility_info(
            "room_outer_docking", "room_inner_corridor_north", use_player_tools=False
        )

        self.game.objects["docking_airlock_door"]["is_open"] = True
        vol_open, _ = self.acoustics.get_audibility_info(
            "room_outer_docking", "room_inner_corridor_north", use_player_tools=False
        )

        self.assertGreater(vol_open, vol_closed)

    def test_player_tool_bonus_amplifies_faint_sound(self) -> None:
        self.game.objects["test_scanner"] = {
            "id": "test_scanner",
            "name": "Verstärker",
            "location": "inventory",
            "acoustic_boost": 0.3,
        }
        vol_boosted, _ = self.acoustics.get_audibility_info(
            "room_outer_waste", "room_inner_corridor_north", use_player_tools=True
        )
        vol_raw, _ = self.acoustics.get_audibility_info(
            "room_outer_waste", "room_inner_corridor_north", use_player_tools=False
        )
        self.assertGreaterEqual(vol_boosted, vol_raw)

    def test_symmetric_exit_transmission_with_door(self) -> None:
        self.game.rooms["room_test_a"] = {
            "id": "room_test_a",
            "name": "Raum A",
            "exits": {"east": "room_test_b"},
            "acoustics": {},
        }
        self.game.rooms["room_test_b"] = {
            "id": "room_test_b",
            "name": "Raum B",
            "exits": {"west": "room_test_a"},
            "acoustics": {},
        }
        self.game.objects["test_door"] = {
            "id": "test_door",
            "name": "Schott",
            "location": "room_test_a",
            "linked_exit": "east",
            "is_open": False,
            "acoustic_damping": 0.15,
        }
        vol_a_to_b, _ = self.acoustics.get_audibility_info(
            "room_test_a", "room_test_b", use_player_tools=False
        )
        vol_b_to_a, _ = self.acoustics.get_audibility_info(
            "room_test_b", "room_test_a", use_player_tools=False
        )
        self.assertAlmostEqual(vol_a_to_b, vol_b_to_a, places=2)


class AISystemTests(unittest.TestCase):
    game_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert config is not None
        cls.game_config = config

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config), silent=False)
        self.ai = AISystem(self.game)

    def test_behavior_tree_primitives(self) -> None:
        test_npc = self.game.npcs[0]

        # Action Node
        action_true = Action(lambda npc, ai: True)
        action_false = Action(lambda npc, ai: False)
        self.assertTrue(action_true.execute(test_npc, self.ai))
        self.assertFalse(action_false.execute(test_npc, self.ai))

        # Condition Node
        cond = Condition(lambda npc, ai, val: val == 42, 42)
        self.assertTrue(cond.execute(test_npc, self.ai))

        # Selector: erstes True bricht ab
        selector = Selector([action_false, action_true, action_false])
        self.assertTrue(selector.execute(test_npc, self.ai))

        # Sequence: erstes False bricht ab
        sequence = Sequence([action_true, action_false])
        self.assertFalse(sequence.execute(test_npc, self.ai))

    def test_idle_npc_does_not_wander(self) -> None:
        drone = next(npc for npc in self.game.npcs if npc["id"] == "shy_drone")
        start_loc = drone["location"]
        drone["behavior_id"] = "idle"

        self.ai.process_all_npcs(minutes=5)
        self.assertEqual(drone["location"], start_loc)

    def test_fearful_npc_flees_from_player_presence(self) -> None:
        drone = next(npc for npc in self.game.npcs if npc["id"] == "shy_drone")
        self.game.location = "test_chamber"
        drone["location"] = "test_chamber"
        drone["behavior_id"] = "fearful"

        # Tick 1: AI registriert Spieler und plant Fluchtweg
        self.ai.process_all_npcs(minutes=1)
        self.assertIsNotNone(drone.get("target_location"))

        # Tick 2: Bewegung wird ausgeführt (5 Min. Standard-Wegzeit) -> Drohne hat Raum verlassen
        self.ai.process_all_npcs(minutes=5)
        self.assertNotEqual(drone["location"], "test_chamber")

    def test_pathfinder_respects_connecting_door_from_adjacent_room(self) -> None:
        # Pfad von briefing_anteroom nach central_hub
        # Die Vorraum-Tür befindet sich physikalisch in central_hub mit linked_exit west
        self.game.objects["anteroom_door"]["is_open"] = False
        self.game.bump_topology_rev()
        path_blocked = self.game.pathfinder.find_path("briefing_anteroom", "central_hub")
        self.assertIsNone(path_blocked)

        self.game.objects["anteroom_door"]["is_open"] = True
        self.game.bump_topology_rev()
        path_open = self.game.pathfinder.find_path("briefing_anteroom", "central_hub")
        self.assertEqual(path_open, ["central_hub"])

    def test_weighted_schedule_selection_and_stay_minutes_from_arrival(self) -> None:
        self.game.rng.seed(42)
        drone = next(npc for npc in self.game.npcs if npc["id"] == "shy_drone")
        drone["behavior_id"] = "routine"
        drone["location"] = "central_hub"
        drone["speed"] = 1.0
        drone["schedule"] = [
            {
                "id": "weighted_zone",
                "rooms": {"dialogue_lab": 85, "test_chamber": 10, "lower_deck": 5},
                "stay_minutes": 4,
            }
        ]

        visits: dict[str, int] = {"dialogue_lab": 0, "test_chamber": 0, "lower_deck": 0}
        for _ in range(120):
            self.game.tick(1)
            loc = drone["location"]
            if loc in visits:
                visits[loc] += 1

        self.assertGreater(visits["dialogue_lab"], visits["test_chamber"])
        self.assertGreater(visits["dialogue_lab"], visits["lower_deck"])

        # Verweildauer erst ab Ankunft prüfen
        drone["location"] = "central_hub"
        drone["path"] = []
        drone["target_location"] = None
        drone["move_acc"] = 0.0
        drone["stay_until"] = 0
        drone["schedule"] = [
            {
                "id": "single_zone",
                "rooms": {"dialogue_lab": 100},
                "stay_minutes": 5,
            }
        ]
        self.game.tick(1)  # plant Pfad -> _pending_stay = 5
        self.assertEqual(drone.get("_pending_stay"), 5)
        self.game.tick(5)  # Ankunft in dialogue_lab nach 5 Min. Kantenzeit -> stay_until = game.time + 5
        self.assertEqual(drone["location"], "dialogue_lab")
        self.assertEqual(drone.get("stay_until"), self.game.time + 5)

    def test_schedule_time_window_condition_and_mandatory_override_priority(self) -> None:
        guard = next(npc for npc in self.game.npcs if npc["id"] == "runner_bot")
        guard["behavior_id"] = "guard"
        guard["location"] = "central_hub"
        guard["has_greeted"] = True
        guard["speed"] = 2.0
        guard["orders"] = {"enabled": True, "allowed": ["stay", "move", "goto"]}
        guard["schedule"] = [
            {
                "id": "morning_briefing",
                "start_time": 5,
                "end_time": 12,
                "target": "briefing_anteroom",
                "mandatory": True,
                "priority": 10,
            },
            {
                "id": "shift_work",
                "condition": {"type": "knowledge", "value": "night_shift", "not": True},
                "rooms": {"dialogue_lab": 100},
                "stay_minutes": 3,
            },
            {
                "id": "night_rest",
                "condition": {"type": "knowledge", "value": "night_shift"},
                "rooms": {"lower_deck": 100},
                "stay_minutes": 3,
            },
        ]
        guard["overrides"] = [
            {
                "id": "sector_alarm",
                "condition": {"type": "knowledge", "value": "alarm_vault"},
                "target": "test_chamber",
                "priority": 100,
            },
            {
                "id": "low_prio_check",
                "condition": {"type": "knowledge", "value": "alarm_vault"},
                "target": "upper_deck",
                "priority": 20,
            },
        ]

        # 1. t=0..4: shift_work -> dialogue_lab (Tick 1 plant Pfad, dann 5 Min / speed 2.0 = 2.5 Min -> 3 Ticks)
        self.game.tick(1)
        self.game.tick(3)
        self.assertEqual(guard["location"], "dialogue_lab")

        # 2. t=5..11: mandatory briefing überstimmt auch Lärm (reaktive KI), 2 Hops à 2.5 Min.
        self.game.time = self.game.chapter_started_at + 5
        guard.setdefault("memory", {})["last_noise_loc"] = "lower_deck"
        self.game.tick(1)
        self.game.tick(5)
        self.assertEqual(guard["location"], "briefing_anteroom")

        # 3. Während mandatory: Override (Alarm) hat höhere Priorität als mandatory (2 Hops à 2.5 Min.)
        self.game.add_knowledge("alarm_vault")
        self.game.tick(1)
        self.game.tick(5)
        self.assertEqual(guard["location"], "test_chamber")

        # 4. Spieler-Order (active_order) schlägt auch aktiven Override
        guard["active_order"] = {"type": "move", "target": "central_hub"}
        self.ai.move_npc(guard["id"], "central_hub")
        self.game.tick(3)
        self.assertEqual(guard["location"], "central_hub")

        # 5. Order & Alarm & Briefing beendet, night_shift aktiv -> automatische Rückkehr zu night_rest
        guard["active_order"] = None
        self.game.knowledge.discard("alarm_vault")
        self.game.time = self.game.chapter_started_at + 20
        self.game.add_knowledge("night_shift")
        self.game.tick(1)
        self.game.tick(3)
        self.assertEqual(guard["location"], "lower_deck")

    def test_schedule_and_overrides_schema_validation(self) -> None:
        base_cfg = copy.deepcopy(self.game_config)

        bad_sched_room = copy.deepcopy(base_cfg)
        bad_sched_room["npcs"][0]["schedule"] = [{"rooms": {"unknown_room": 50}}]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_sched_room)

        bad_sched_weight = copy.deepcopy(base_cfg)
        bad_sched_weight["npcs"][0]["schedule"] = [{"rooms": {"central_hub": 0}}]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_sched_weight)

        bad_sched_time = copy.deepcopy(base_cfg)
        bad_sched_time["npcs"][0]["schedule"] = [
            {"target": "central_hub", "start_time": 10, "end_time": 5}
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_sched_time)

        bad_override = copy.deepcopy(base_cfg)
        bad_override["npcs"][0]["overrides"] = [
            {"condition": {"type": "knowledge", "value": "x"}, "target": "missing_room"}
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_override)


class EffectProcessorAndListenTests(unittest.TestCase):
    game_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert config is not None
        cls.game_config = config

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config), silent=False)

    def test_move_player_effect(self) -> None:
        self.assertEqual(self.game.location, "central_hub")
        self.game.effects.process({"type": "move_player", "target": "lower_deck"})
        self.assertEqual(self.game.location, "lower_deck")

    def test_listen_bare_and_with_glass(self) -> None:
        # 1. Zu Beginn: Schutztür zu, kein Laut dringt durch
        ExplorationHandler.listen(self.game, ["an", "Vorraum-Tür"])
        logs_before = [entry["text"] for entry in self.game.logs if entry["type"] == "info"]
        self.assertTrue(any("vollkommen still" in msg for msg in logs_before))

        # 2. Schutztür verkeilt, Vorraum-Tür verriegelt
        self.game.quests.start_quest("investigate_sabotage")
        self.game.objects["soundproof_door"]["is_open"] = True
        self.game.objects["soundproof_door"]["jammed"] = True
        self.game.objects["anteroom_door"]["is_open"] = False
        self.game.objects["anteroom_door"]["is_locked"] = True
        self.game.add_knowledge("soundproof_door_wedged")

        # Lauschen ohne Glas: gedämpftes Gemurmel
        ExplorationHandler.listen(self.game, ["an", "Vorraum-Tür"])
        logs_muffled = [entry["text"] for entry in self.game.logs if entry["type"] == "info"]
        self.assertTrue(any("gedämpftes Gemurmel" in msg for msg in logs_muffled))

        # Lauschen mit Akustik-Glas: glasklares Belauschen der Sabotage
        self.game.objects["amplifying_glass"]["location"] = "inventory"
        ExplorationHandler.listen(self.game, ["an", "Vorraum-Tür", "mit", "Akustik-Glas"])
        self.assertIn("sabotage_plan_uncovered", self.game.knowledge)
        self.assertEqual(
            self.game.quests.states["investigate_sabotage"]["status"], "completed"
        )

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


class LLMGroundingAndDialogueTests(unittest.TestCase):
    game_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert config is not None
        cls.game_config = config

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config), silent=False)
        self.game.config["use_llm_dialogue"] = True
        self.npc = next(n for n in self.game.npcs if n["id"] == "sato")
        self.game.location = self.npc["location"]

    def test_english_prompts_and_central_language_config(self) -> None:
        self.game.config["language"] = "de"
        sys_de, user_de = build_prompts(
            self.game, self.npc, core_text="Der Code lautet 4210."
        )
        self.assertIn("WORLD FACTS (authoritative, complete):", sys_de)
        self.assertIn("Respond ONLY in German (language code: 'de').", sys_de)
        self.assertEqual(user_de, "Core statement: Der Code lautet 4210.")

        self.game.config["language"] = "en"
        sys_en, user_en = build_prompts(
            self.game, self.npc, player_text="Where is the reactor?"
        )
        self.assertIn("Respond ONLY in English (language code: 'en').", sys_en)
        self.assertNotIn("Where is the reactor?", sys_en)
        self.assertEqual(user_en, "The player says: Where is the reactor?")

    def test_world_context_tracks_inventory_and_stability(self) -> None:
        first_obj = next(iter(self.game.objects.values()))
        first_obj["location"] = "inventory"
        self.game.stability = 35
        ctx = build_world_context(self.game, self.npc, known_facts=["Sektor B ist kalt."])
        self.assertIn(first_obj["name"], ctx)
        self.assertIn("stress level: HIGH", ctx)
        self.assertIn("- Sektor B ist kalt.", ctx)

    def test_sanitize_and_numeric_fact_guardrails(self) -> None:
        self.assertEqual(
            sanitize_reply("<think>internal</think> Dr. Sato: \"Alles ruhig.\"", "Dr. Sato"),
            "Alles ruhig.",
        )
        self.assertIsNone(sanitize_reply("Als KI kann ich das nicht beantworten."))
        self.assertTrue(preserves_core_facts("Code 4210 für Sektor 7.", "Nutze 4210 in Sektor 7!"))
        self.assertFalse(preserves_core_facts("Code 4210.", "Ich kenne den Code nicht."))

    def test_dialogue_falls_back_when_llm_drops_numbers_or_fails(self) -> None:
        with patch("engine.systems.dialogue_system.LLMBridge.call", return_value="Gehe zum Schott."):
            self.game.dialogue_system.print_dialogue(
                self.npc, "Der Zugangscode ist 7741."
            )
        self.assertIn("7741", self.game.logs[-1]["text"])

        with patch("engine.systems.dialogue_system.LLMBridge.call", return_value=None):
            self.game.dialogue_system.print_dialogue(
                self.npc, "LLM_AUTO_REPLY", prompt_context="Test?"
            )
        self.assertNotIn("LLM_AUTO_REPLY", self.game.logs[-1]["text"])

    def test_core_ai_remote_comms_dialogue_and_grounding(self) -> None:
        from engine.handlers.dialogue import DialogueHandler

        self.game.location = "room_outer_docking"
        self.assertNotIn("C.O.R.E.", self.game.get_snapshot()["present_npcs"])

        with patch("engine.systems.dialogue_system.LLMBridge.call", return_value=None):
            DialogueHandler.talk(self.game, ["mit", "core"])
        self.assertTrue(self.game.dialogue_active)
        assert self.game.dialogue_partner is not None
        self.assertEqual(self.game.dialogue_partner["id"], "core_ai")

        ctx = build_world_context(self.game, self.game.dialogue_partner)
        self.assertIn("Hangar Bay 4", ctx)
        self.assertIn("Shuttle 'Charon'", ctx)

        with patch(
            "engine.systems.dialogue_system.LLMBridge.call",
            return_value="Sie befinden sich in Hangar Bay 4 beim Shuttle 'Charon'.",
        ):
            DialogueHandler.step(self.game, "Wo bin ich gerade?")
        self.assertIn("Hangar Bay 4", self.game.logs[-2]["text"])

    def test_core_ai_switches_to_glitch_on_low_stability_and_recovers(self) -> None:
        core = next(n for n in self.game.npcs if n["id"] == "core_ai")
        self.assertEqual(core["state"], "online")
        self.assertEqual(core["img"], "face_ai_calm")

        self.game.stability = 40
        self.game.tick(1)
        self.assertEqual(core["state"], "glitched")
        self.assertEqual(core["img"], "face_ai_glitch")
        self.assertIn("Overloaded", core["personality"])

        self.game.stability = 80
        self.game.tick(1)
        self.assertEqual(core["state"], "online")
        self.assertEqual(core["img"], "face_ai_calm")

    def test_quest_and_npc_state_updates_ground_ai_and_history(self) -> None:
        from engine.handlers.dialogue import DialogueHandler

        core = next(n for n in self.game.npcs if n["id"] == "core_ai")
        visible_before = [k for k, _ in self.game.dialogue_system.get_visible_topics(core)[0]]
        self.assertIn("status_ep1_noise", visible_before)
        self.assertNotIn("status_ep1_clear", visible_before)

        self.assertTrue(self.game.events.trigger_event_by_id("rusty_shutdown"))
        # Auch aus einem anderen Raum heraus sieht C.O.R.E. Quest-Fortschritt und NPC-Telemetrie
        self.game.location = "room_inner_corridor_north"
        ctx = build_world_context(
            self.game,
            core,
            known_facts=self.game.dialogue_system._known_facts_for_npc(core),
        )
        self.assertIn("Active quests:", ctx)
        self.assertIn("Lärmbelästigung: Der Bot ist abgeschaltet. Melde dich bei Sato.", ctx)
        self.assertIn("Rusty (MK-1 Bot) in Müllverarbeitung [state: disabled]", ctx)
        self.assertIn("Dr. Sato [state: grateful]", ctx)

        visible_after = [k for k, _ in self.game.dialogue_system.get_visible_topics(core)[0]]
        self.assertIn("status_ep1_clear", visible_after)
        self.assertNotIn("status_ep1_noise", visible_after)

        # Mehrstufiger Dialog übergibt Kurzzeit-Verlauf an LLMBridge.call und leert ihn beim Beenden
        captured_histories: list[list[dict[str, str]] | None] = []

        def fake_call(
            system_prompt: str,
            user_message: str,
            api_url: str | None = None,
            model: str | None = None,
            history: list[dict[str, str]] | None = None,
        ) -> str:
            captured_histories.append(history)
            return "Telemetrie bestätigt Abschaltung."

        with patch("engine.systems.dialogue_system.LLMBridge.call", side_effect=fake_call):
            DialogueHandler.talk(self.game, ["mit", "core"])
            DialogueHandler.step(self.game, "Wie geht es Rusty?")
            DialogueHandler.step(self.game, "Und was sagt Sato?")

        self.assertGreaterEqual(len(captured_histories), 3)
        self.assertIsNone(captured_histories[0])  # Greeting hat noch keinen Verlauf
        last_history = captured_histories[-1]
        assert last_history is not None
        self.assertTrue(any(turn["content"] == "wie geht es rusty?" for turn in last_history))
        self.assertTrue(any(turn["content"] == "Telemetrie bestätigt Abschaltung." for turn in last_history))

        self.game.dialogue_system.end_dialogue()
        self.assertEqual(self.game.dialogue_system._conversation_history, [])

    def test_two_stage_llm_fallback_chain_and_deterministic_fallback(self) -> None:
        from types import SimpleNamespace
        from engine.llm_bridge import LLMBridge

        class FakeConnectionError(OSError):
            pass

        class FakeTimeout(OSError):
            pass

        class FakeRequestException(OSError):
            pass

        LLMBridge.reset_cooldowns()
        try:
            self.game.config["llm_url"] = "http://127.0.0.1:11434/v1/chat/completions"
            self.game.config["llm_model"] = "gemma4:12b"
            self.game.config["llm_fallback_url"] = "https://free-llm.example/v1/chat/completions"
            self.game.config["llm_fallback_model"] = "free-model"
            self.game.config["llm_fallback_api_key"] = "demo-key"

            seen_calls: list[tuple[str, dict[str, str], str]] = []

            class DummyResponse:
                def __init__(self, text: str) -> None:
                    self._text = text

                def raise_for_status(self) -> None:
                    return None

                def json(self) -> dict[str, Any]:
                    return {"choices": [{"message": {"content": self._text}}]}

            fake_exceptions = SimpleNamespace(
                ConnectionError=FakeConnectionError,
                Timeout=FakeTimeout,
                RequestException=FakeRequestException,
            )

            def fake_post(
                url: str, headers: dict[str, str], json: dict[str, Any], timeout: Any
            ) -> DummyResponse:
                seen_calls.append((url, headers, str(json.get("model"))))
                if "127.0.0.1" in url:
                    raise FakeConnectionError("Ollama offline")
                return DummyResponse("Online-Fallback aktiv.")

            with patch(
                "engine.llm_bridge.requests",
                SimpleNamespace(exceptions=fake_exceptions, post=fake_post),
            ):
                self.game.dialogue_system.print_dialogue(
                    self.npc, "LLM_AUTO_REPLY", prompt_context="Status?"
                )
                self.assertIn("Online-Fallback aktiv.", self.game.logs[-1]["text"])
                # Zweiter Aufruf innerhalb des Cooldowns springt direkt zum Online-Fallback
                self.game.dialogue_system.print_dialogue(
                    self.npc, "LLM_AUTO_REPLY", prompt_context="Noch da?"
                )

            self.assertEqual(
                [c[0] for c in seen_calls],
                [
                    "http://127.0.0.1:11434/v1/chat/completions",
                    "https://free-llm.example/v1/chat/completions",
                    "https://free-llm.example/v1/chat/completions",
                ],
            )
            self.assertEqual(seen_calls[1][1].get("Authorization"), "Bearer demo-key")
            self.assertEqual(seen_calls[1][2], "free-model")

            # Wenn Stufe 1 (Ollama) unbrauchbaren Text liefert, greift Stufe 2 (Fallback)
            LLMBridge.reset_cooldowns()
            seen_calls.clear()

            def guardrail_fallback_post(
                url: str, headers: dict[str, str], json: dict[str, Any], timeout: Any
            ) -> DummyResponse:
                seen_calls.append((url, headers, str(json.get("model"))))
                if "127.0.0.1" in url:
                    return DummyResponse("Als KI kann ich das nicht.")
                return DummyResponse("Leitung ist unterbrochen.")

            with patch(
                "engine.llm_bridge.requests",
                SimpleNamespace(exceptions=fake_exceptions, post=guardrail_fallback_post),
            ):
                self.game.dialogue_system.print_dialogue(
                    self.npc, "LLM_AUTO_REPLY", prompt_context="Bericht?"
                )
            self.assertIn("Leitung ist unterbrochen.", self.game.logs[-1]["text"])
            self.assertEqual(len(seen_calls), 2)

            # Wenn beide Online/Lokal-Provider ausfallen, greift Stufe 3 (deterministisch)
            LLMBridge.reset_cooldowns()

            def all_offline_post(
                url: str, headers: dict[str, str], json: dict[str, Any], timeout: Any
            ) -> DummyResponse:
                raise FakeConnectionError("Offline")

            with patch(
                "engine.llm_bridge.requests",
                SimpleNamespace(exceptions=fake_exceptions, post=all_offline_post),
            ):
                self.game.dialogue_system.print_dialogue(
                    self.npc, "Code ist 4210.", prompt_context=None
                )
            self.assertIn("4210", self.game.logs[-1]["text"])
        finally:
            LLMBridge.reset_cooldowns()


class QuestBranchingAndStateTreeTests(unittest.TestCase):
    game_config: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert config is not None
        cls.game_config = config

    def setUp(self) -> None:
        cfg = copy.deepcopy(self.game_config)
        cfg["quests"]["branching_crisis"] = {
            "title": "Krise im Sektor",
            "start_stage": 0,
            "stages": {
                0: "Entscheide über das Vorgehen.",
                10: "Diplomatischer Pfad gewählt.",
                20: "Sabotage-Pfad gewählt.",
                30: "Abschlussphase.",
            },
            "transitions": {
                0: [10, 20],
                10: [30],
                20: [30],
                30: [],
            },
            "outcomes": {
                "peaceful": "Krise friedlich gelöst.",
                "sabotaged": "Sektor durch Sabotage gesichert.",
                "compromised": "Mission enttarnt.",
            },
            "exclusive_with": ["rival_protocol"],
        }
        cfg["quests"]["rival_protocol"] = {
            "title": "Konkurrenz-Protokoll",
            "start_stage": 0,
            "stages": {0: "Folge dem Sicherheitsprotokoll."},
            "exclusive_with": ["branching_crisis"],
        }
        self.game = GameState(cfg, silent=False)

    def test_branching_transitions_history_and_outcomes(self) -> None:
        self.assertTrue(self.game.quests.start_quest("branching_crisis"))
        # Direkter Sprung auf 30 ist laut transitions nicht erlaubt
        self.assertFalse(self.game.quests.update_quest("branching_crisis", 30))
        # Wahl von Pfad 10 ist erlaubt
        self.assertTrue(self.game.quests.update_quest("branching_crisis", 10))
        # Wechsel auf den exklusiven Nachbarzweig 20 ist von 10 aus gesperrt
        self.assertFalse(self.game.quests.update_quest("branching_crisis", 20))
        # Weiter zu 30 ist erlaubt
        self.assertTrue(self.game.quests.update_quest("branching_crisis", 30))
        self.assertEqual(
            self.game.quests.states["branching_crisis"]["history"], [0, 10, 30]
        )

        # Abschluss mit benanntem Outcome
        self.game.effects.process(
            {"type": "quest_complete", "id": "branching_crisis", "outcome": "peaceful"}
        )
        state = self.game.quests.states["branching_crisis"]
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["outcome"], "peaceful")

        # Komposite State-Tree-Bedingung prüft visited_stage + outcome + Negation
        tree_cond: dict[str, Any] = {
            "type": "all",
            "conditions": [
                {
                    "type": "quest_state",
                    "quest": "branching_crisis",
                    "status": "completed",
                    "outcome": "peaceful",
                    "visited_stage": 10,
                },
                {
                    "type": "quest_state",
                    "quest": "branching_crisis",
                    "visited_stage": 20,
                    "not": True,
                },
            ],
        }
        self.assertTrue(self.game.events.evaluate_condition(tree_cond))

    def test_mutually_exclusive_quests_auto_fail_and_block(self) -> None:
        self.assertTrue(self.game.quests.start_quest("rival_protocol"))
        self.assertEqual(self.game.quests.states["rival_protocol"]["status"], "active")
        # Start der exklusiven Gegen-Quest lässt rival_protocol fehlschlagen
        self.assertTrue(self.game.quests.start_quest("branching_crisis"))
        self.assertEqual(self.game.quests.states["rival_protocol"]["status"], "failed")
        self.game.quests.complete_quest("branching_crisis", outcome="sabotaged")

    def test_state_graph_validator_on_chapters_and_broken_graphs(self) -> None:
        self.assertEqual(validate_quest_state_graph(self.game.config), [])

        broken = copy.deepcopy(self.game.config)
        broken["quests"]["broken_quest"] = {
            "title": "Defekte Quest",
            "start_stage": 0,
            "stages": {0: "Start", 1: "Schleife A", 2: "Schleife B", 99: "Waisen-Stage"},
            "transitions": {0: [1], 1: [2], 2: [1]},
            "outcomes": {"ok": "Okay"},
            "exclusive_with": ["rival_protocol"],
        }
        broken["events"].append(
            {
                "id": "bad_cond_ev",
                "trigger": "condition",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "quest_state", "quest": "broken_quest", "stage": 99},
                        {"type": "quest_state", "quest": "broken_quest", "outcome": "missing"},
                    ],
                },
            }
        )
        issues = validate_quest_state_graph(broken)
        self.assertTrue(any("Nicht erreichbare Stages" in msg for msg in issues))
        self.assertTrue(any("Endlosschleife" in msg for msg in issues))
        self.assertTrue(any("Asymmetrische exclusive_with" in msg for msg in issues))
        self.assertTrue(any("unerreichbar" in msg for msg in issues))
        self.assertTrue(any("kein Outcome 'missing'" in msg for msg in issues))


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
        # Bei 5-Minuten-Aktion + 1-Min-Sub-Stepping reagiert die hörbare Wache und läuft ggf. schon in den Raum
        self.assertTrue(
            audible_guard["memory"].get("last_noise_loc") == self.game.location
            or audible_guard["location"] == self.game.location
        )
        self.assertIsNone(isolated_guard["memory"].get("last_noise_loc"))
        self.assertNotEqual(isolated_guard["location"], self.game.location)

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


class GUIModularityAndClipboardTests(unittest.TestCase):
    def tearDown(self) -> None:
        theme.set_active_theme("default")

    def test_theme_presets_and_customization(self) -> None:
        # 1. Preset "lab"
        lab_theme = theme.set_active_theme("lab")
        self.assertEqual(lab_theme["name"], "lab")
        self.assertEqual(theme.COLOR_ACCENT, (0, 215, 255))

        # 2. Preset "reactor" mit Farb-Override
        custom = theme.set_active_theme(
            {"preset": "reactor", "color_accent": [255, 140, 20]}
        )
        self.assertEqual(custom["name"], "reactor")
        self.assertEqual(theme.COLOR_ACCENT, (255, 140, 20))

        # 3. Hex-Farben Unterstützung
        hex_theme = theme.set_active_theme({"accent": "#00ff88"})
        self.assertEqual(hex_theme["color_accent"], (0, 255, 136))

    def test_clipboard_copy_mechanism(self) -> None:
        # Leerer String ist immer erfolgreich
        self.assertTrue(copy_to_clipboard(""))
        # Nicht-leerer String funktioniert über Plattform-Fallback
        result = copy_to_clipboard("Narratrix Modulares Testen")
        self.assertIsInstance(result, bool)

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


class Wave0BlockerTests(unittest.TestCase):
    def test_llm_dialogue_does_not_hold_game_lock(self) -> None:
        import threading

        cfg = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        assert cfg is not None
        cfg["use_llm_dialogue"] = True
        game = GameState(cfg)
        game.location = "room_inner_corridor_north"

        entered = threading.Event()
        release = threading.Event()

        def fake_call(*_args: Any, **_kwargs: Any) -> str:
            entered.set()
            release.wait(timeout=5.0)
            return "Alles klar, Thorne."

        with patch("engine.systems.dialogue_system.LLMBridge.call", side_effect=fake_call):
            worker = threading.Thread(
                target=ActionDispatcher.dispatch,
                args=(game, "talk", ["sato"]),
                daemon=True,
            )
            worker.start()
            self.assertTrue(entered.wait(timeout=2.0))

            acquired = game.lock.acquire(blocking=False)
            self.assertTrue(acquired, "game.lock must not be held during LLMBridge.call")
            if acquired:
                game.lock.release()
            snap = game.get_snapshot()
            self.assertEqual(snap["location"], "room_inner_corridor_north")

            release.set()
            worker.join(timeout=2.0)
            self.assertFalse(worker.is_alive())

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

    def test_listen_with_amplifying_glass_blocked_by_soundproof_door(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.location = "central_hub"
        game.objects["amplifying_glass"]["location"] = LOC_INVENTORY
        game.objects["soundproof_door"]["is_open"] = False

        vol = game.acoustics.get_audibility_through_neighbor(
            "secret_lab", "central_hub", "secret_lab", tool_bonus=0.45
        )
        self.assertEqual(vol, 0.0)

        ActionDispatcher.dispatch(
            game, "lausche", ["an", "schallschutztür", "mit", "glas"]
        )
        self.assertNotIn("sabotage_plan_uncovered", game.knowledge)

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


class Wave1HardeningTests(unittest.TestCase):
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

    def test_dialogue_option_effects_plural_executed(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        sato = next(n for n in game.npcs if n["id"] == "sato")
        game.dialogue_active = True
        game.dialogue_partner = sato
        entry: dict[str, Any] = {
            "label": "Plural Test",
            "text": "Notiert.",
            "effects": [{"type": "learn", "fact": "plural_effect_ok"}],
        }
        game.dialogue_system.handle_selection(entry, topic_key="plural")
        self.assertIn("plural_effect_ok", game.knowledge)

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

    def test_llm_bridge_null_content_and_single_provider_cooldown(self) -> None:
        from types import SimpleNamespace
        from engine.llm_bridge import LLMBridge

        LLMBridge.reset_cooldowns()
        null_resp = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": None}}]},
        )
        with patch("engine.llm_bridge.requests.post", return_value=null_resp):
            self.assertIsNone(
                LLMBridge.call("sys", "usr", api_url="http://127.0.0.1:11434/v1/chat/completions")
            )

        calls = 0

        def fail_conn(*_args: Any, **_kwargs: Any) -> Any:
            nonlocal calls
            calls += 1
            raise OSError("down")

        import requests

        with patch(
            "engine.llm_bridge.requests.post",
            side_effect=requests.exceptions.ConnectionError("down"),
        ):
            self.assertIsNone(
                LLMBridge.call("sys", "usr", api_url="http://127.0.0.1:11434/v1/chat/completions", model="m1")
            )
            # Second call with same (url, model) must fast-skip via cooldown
            with patch("engine.llm_bridge.requests.post", side_effect=fail_conn):
                self.assertIsNone(
                    LLMBridge.call("sys", "usr", api_url="http://127.0.0.1:11434/v1/chat/completions", model="m1")
                )
        self.assertEqual(calls, 0)
        LLMBridge.reset_cooldowns()

    def test_llm_grounding_regex_truncation_and_normalized_facts(self) -> None:
        self.assertIsNotNone(sanitize_reply("There was an air leak in sector 2."))
        self.assertIsNotNone(sanitize_reply("Das liegt als Kiste im Raum."))
        self.assertIsNone(sanitize_reply("Als KI kann ich das nicht tun."))
        self.assertIsNone(sanitize_reply("Hallo <end_of_turn>"))

        long_reply = "Dr. Thorne ist bereit. " + ("X" * 400)
        cleaned = sanitize_reply(long_reply, max_chars=60)
        assert cleaned is not None
        self.assertNotEqual(cleaned, "Dr.")

        prefixed = sanitize_reply("Dr. Sato: \"Alles ruhig.\"", npc_name="Dr. Sato")
        self.assertEqual(prefixed, "Alles ruhig.")

        self.assertTrue(preserves_core_facts("Gewicht: 1.50 kg, Quartier 4B", "Es sind 1,5 kg in Quartier 4B."))
        self.assertFalse(preserves_core_facts("Gewicht: 1.50 kg", "Es sind 150 kg."))
        self.assertFalse(preserves_core_facts("Quartier 4B", "Quartier 4A"))
        self.assertFalse(preserves_core_facts("Ebene 1", "Ebene 10"))

    def test_dialogue_history_strict_alternation_and_disabled_npc_skips_llm(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP1, raise_on_error=True))
        assert cfg is not None
        cfg["use_llm_dialogue"] = True
        game = GameState(cfg)
        game.location = "room_inner_corridor_north"
        sato = next(n for n in game.npcs if n["id"] == "sato")

        with patch("engine.systems.dialogue_system.LLMBridge.call", return_value="Hallo Thorne.") as mock_call:
            game.dialogue_system.start_dialogue(sato)
            self.assertEqual(game.dialogue_system._conversation_history, [])
            game.dialogue_system.handle_fallback("Wie ist die Lage?")
            hist = game.dialogue_system._conversation_history
            self.assertEqual([t["role"] for t in hist], ["user", "assistant"])
            self.assertEqual(mock_call.call_count, 2)

        rusty = next(n for n in game.npcs if n["id"] == "rusty")
        rusty["state"] = "disabled"
        with patch("engine.systems.dialogue_system.LLMBridge.call", return_value="Sollte nicht") as mock_call:
            game.dialogue_system.print_dialogue(rusty, "Der Bot ist abgeschaltet.", prompt_context="Hallo?")
            mock_call.assert_not_called()


class Wave2FidelityTests(unittest.TestCase):
    def test_acoustics_monotonic_tool_bonus_and_open_exit_override(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.rooms["test_chamber"]["acoustics"] = {"central_hub": 0.49}
        game.objects["amplifying_glass"]["location"] = "bag_open"
        game.objects["bag_open"] = {
            "id": "bag_open",
            "name": "Offene Tasche",
            "desc": "Tasche",
            "aliases": ["tasche"],
            "location": LOC_INVENTORY,
            "type": TYPE_CONTAINER,
            "is_open": True,
        }

        vol_49, _ = game.acoustics.get_audibility_info("test_chamber", "central_hub", use_player_tools=True)
        game.rooms["test_chamber"]["acoustics"] = {"central_hub": 0.50}
        vol_50, _ = game.acoustics.get_audibility_info("test_chamber", "central_hub", use_player_tools=True)
        self.assertGreaterEqual(vol_50, vol_49)
        self.assertAlmostEqual(vol_49, 0.94, places=2)
        self.assertAlmostEqual(vol_50, 0.95, places=2)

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

    def test_guard_ai_clears_unreachable_noise_and_flee_respects_closed_doors(self) -> None:
        from utils import rng

        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.objects["soundproof_door"]["is_open"] = False
        guard = {
            "id": "guard_1",
            "name": "Wachbot",
            "desc": "Bot",
            "aliases": ["wachbot"],
            "location": "central_hub",
            "state": "active",
            "behavior_id": "guard",
            "memory": {"last_noise_loc": "soundproof_office"},
        }
        game.npcs.append(guard)  # type: ignore[arg-type]
        game.ai.process_all_npcs(1)
        self.assertIsNone(guard["memory"]["last_noise_loc"])

        # Fearful NPC must not flee through closed soundproof door
        game.location = "central_hub"
        fearful = {
            "id": "fearful_1",
            "name": "Scheuer Bot",
            "desc": "Bot",
            "aliases": ["scheu"],
            "location": "soundproof_office",
            "state": "active",
            "behavior_id": "fearful",
        }
        game.npcs.append(fearful)  # type: ignore[arg-type]
        self.assertFalse(game.ai._act_flee(fearful, game.ai))  # type: ignore[arg-type]

        # rng.chance(0.5) must succeed occasionally (deterministic seed)
        seeded = __import__("random").Random(42)
        hits = sum(1 for _ in range(1000) if rng.chance(0.5, rng_instance=seeded))
        self.assertGreater(hits, 0)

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


class Wave3HardeningTests(unittest.TestCase):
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

    def test_sim_viewer_bfs_layout_separates_deep_zero_rooms(self) -> None:
        from tools.sim_viewer import compute_room_layout

        cfg = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert cfg is not None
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
            "theme": "deep_zero",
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
        self.assertEqual(exported["theme"], "deep_zero")
        self.assertEqual(exported["asset_dir"], sample_v6["asset_dir"])
        self.assertEqual(exported["common_module"], sample_v6["common_module"])
        self.assertEqual(exported["settings"], {"language": "de"})
        self.assertEqual(exported["vocabulary"], {"verbs": {"scan": ["scannen"]}})

    def test_theme_dataclass_snapshot_is_immutable(self) -> None:
        from dataclasses import FrozenInstanceError

        theme.set_active_theme("reactor")
        snap = theme.get_active_theme()
        self.assertEqual(snap.name, "reactor")
        self.assertEqual(snap.color_bg, theme.COLOR_BG)
        with self.assertRaises(FrozenInstanceError):
            snap.name = "mutated"  # type: ignore[misc]
        theme.set_active_theme("default")

    def test_llm_world_context_english_exits_hidden_player_and_connecting_doors(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.location = "briefing_anteroom"
        sato_like = {
            "id": "tester",
            "name": "Tester",
            "desc": "Tester",
            "location": "briefing_anteroom",
            "state": "idle",
        }
        ctx = build_world_context(game, sato_like)  # type: ignore[arg-type]
        self.assertIn("Exits: east, north", ctx)
        self.assertIn("Vorraum-Tür", ctx)
        self.assertIn("the player", ctx)

        game.hidden_in = "hazmat_locker"
        ctx_hidden = build_world_context(game, sato_like)  # type: ignore[arg-type]
        self.assertIn("Present characters: none", ctx_hidden)

    def test_deep_zero_assets_wired_and_core_scoped(self) -> None:
        from engine.ui import AssetLoader

        for ep in (
            EP1,
            "data.modules.deep_zero.chapters.ep2_habitat_sector.config",
            "data.modules.deep_zero.chapters.ep3_reactor_core.config",
        ):
            cfg = StoryLoader.load_chapter(ep, raise_on_error=True)
            assert cfg is not None
            loader = AssetLoader(cfg["asset_dir"])
            for room_id, room in cfg["rooms"].items():
                self.assertTrue(room.get("img"), f"{ep}:{room_id} missing img")
                self.assertIsNotNone(loader._find_image_path(str(room["img"])))

        ep1_cfg = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert ep1_cfg is not None
        game1 = GameState(ep1_cfg)
        core = next(n for n in game1.npcs if n["id"] == "core_ai")
        topics = game1.dialogue_system.get_visible_topics(core)[0]
        joined_text = " ".join(str(e.get("text", "")) for _, e in topics if isinstance(e, dict))
        self.assertNotIn("Elena Vance", joined_text)


class NPCOrderSystemTests(unittest.TestCase):
    def _build_order_test_config(self) -> dict[str, Any]:
        from engine.schema import validate_game_config

        cfg: dict[str, Any] = {
            "meta": {"start_room": "hub", "module": "order_test"},
            "vocabulary": StoryLoader._get_default_vocabulary(),
            "rooms": {
                "hub": {
                    "id": "hub",
                    "name": "Zentraler Hub",
                    "desc": "Ein zentraler Raum.",
                    "exits": {"north": "north_lab", "east": "east_bay"},
                },
                "north_lab": {
                    "id": "north_lab",
                    "name": "Nordlabor",
                    "desc": "Ein Labor im Norden.",
                    "exits": {"south": "hub"},
                },
                "east_bay": {
                    "id": "east_bay",
                    "name": "Ostbucht",
                    "desc": "Eine Bucht im Osten.",
                    "exits": {"west": "hub"},
                },
            },
            "objects": {
                "north_door": {
                    "id": "north_door",
                    "name": "Labortür",
                    "aliases": ["tür", "labortür"],
                    "location": "hub",
                    "linked_exit": "north",
                    "is_open": True,
                    "is_locked": False,
                },
            },
            "npcs": [
                {
                    "id": "rusty",
                    "name": "Rusty",
                    "desc": "Ein treuer Wartungsbot.",
                    "aliases": ["rusty", "bot"],
                    "location": "hub",
                    "speed": 1.0,
                    "initial_state": "malfunction",
                    "state": "malfunction",
                    "states": {
                        "malfunction": {
                            "behavior": {"behavior_id": "idle"},
                        },
                        "repaired": {
                            "behavior": {"behavior_id": "idle"},
                        },
                    },
                    "orders": {
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "npc_state", "npc": "rusty", "state": "repaired"},
                                "rusty_ai_linked",
                            ],
                        },
                        "refuse_msg": "{npc} piept nur unverständlich.",
                        "custom_orders": {
                            "scan": {
                                "aliases": ["scanne", "scannen", "scanbereich"],
                                "message": "{npc} fährt seine Sensoren aus und scannt den Sektor.",
                                "effects": {"type": "learn", "fact": "sector_scanned_by_rusty"},
                            }
                        },
                    },
                },
                {
                    "id": "patrol_bot",
                    "name": "Patrol-Bot",
                    "desc": "Ein patrouillierender Sicherheitsbot.",
                    "aliases": ["patrol", "patrol-bot"],
                    "location": "hub",
                    "speed": 1.0,
                    "behavior_id": "guard",
                    "waypoints": ["hub", "east_bay"],
                    "waypoint_index": 0,
                    "orders": {
                        "enabled": True,
                        "allowed": ["move", "stay", "dismiss"],
                    },
                },
                {
                    "id": "escort_npc",
                    "name": "Technikerin Mara",
                    "desc": "Eine Technikerin.",
                    "aliases": ["mara", "technikerin"],
                    "location": "hub",
                    "speed": 1.0,
                    "behavior_id": "idle",
                    "orders": {
                        "condition": {
                            "type": "quest_state",
                            "quest": "escort_quest",
                            "status": "active",
                        },
                    },
                },
            ],
            "quests": {
                "escort_quest": {
                    "title": "Eskorte",
                    "desc": "Bringe Mara ins Nordlabor.",
                    "stages": {1: "Folgen lassen", 2: "Angekommen"},
                    "start_stage": 1,
                    "completion_stage": 2,
                }
            },
            "events": [
                {
                    "id": "rusty_arrived_north",
                    "trigger": "condition",
                    "condition": {
                        "type": "npc_location",
                        "npc": "rusty",
                        "location": "north_lab",
                    },
                    "effects": {"type": "learn", "fact": "rusty_reached_north_lab"},
                }
            ],
            "combinations": [],
        }
        return validate_game_config(cfg)

    def test_default_npcs_refuse_orders_in_ep1(self) -> None:
        ep1_cfg = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert ep1_cfg is not None
        game = GameState(ep1_cfg, silent=False)
        parser = RuleBasedParser(game)

        sato = next(n for n in game.npcs if n["id"] == "sato")
        sato_start = sato["location"]
        game.location = sato_start
        player_start = game.location

        parser.parse("sato, go north!")
        self.assertEqual(sato["location"], sato_start)
        self.assertEqual(game.location, player_start)
        self.assertTrue(any("reagiert nicht" in log["text"] for log in game.logs))

        game.location = "room_outer_waste"
        rusty = next(n for n in game.npcs if n["id"] == "rusty")
        rusty_start = rusty["location"]
        parser.parse("rusty, follow me.")
        self.assertEqual(rusty["location"], rusty_start)
        self.assertIsNone(rusty.get("active_order"))

    def test_conditional_obedience_move_and_blocked_door(self) -> None:
        game = GameState(self._build_order_test_config(), silent=False)
        parser = RuleBasedParser(game)
        rusty = next(n for n in game.npcs if n["id"] == "rusty")

        # 1. Malfunctioning -> refuses
        parser.parse("rusty, go north!")
        self.assertEqual(rusty["location"], "hub")
        self.assertEqual(game.location, "hub")

        # 2. Repaired, but not AI-linked -> still refuses
        game.set_npc_state(rusty, "repaired")
        parser.parse("rusty, go north!")
        self.assertEqual(rusty["location"], "hub")

        # 3. AI-linked, but door is locked -> blocked (unlocked closed doors can be opened by NPCs)
        game.add_knowledge("rusty_ai_linked")
        game.objects["north_door"]["is_open"] = False
        game.objects["north_door"]["is_locked"] = True
        game.bump_topology_rev()
        parser.parse("rusty, go north!")
        self.assertEqual(rusty["location"], "hub")
        self.assertTrue(any("versperrt" in log["text"] for log in game.logs))

        # 4. Door open -> Rusty moves north (5 min edge), player stays in hub, event triggers on arrival
        game.objects["north_door"]["is_locked"] = False
        game.objects["north_door"]["is_open"] = True
        game.bump_topology_rev()
        parser.parse("rusty, go north!")
        self.assertEqual(game.location, "hub")
        game.tick(4)
        self.assertEqual(rusty["location"], "north_lab")
        self.assertIn("rusty_reached_north_lab", game.knowledge)

    def test_follow_stay_and_patrol_dismiss_lifecycle(self) -> None:
        game = GameState(self._build_order_test_config(), silent=False)
        parser = RuleBasedParser(game)
        rusty = next(n for n in game.npcs if n["id"] == "rusty")
        patrol = next(n for n in game.npcs if n["id"] == "patrol_bot")
        game.set_npc_state(rusty, "repaired")
        game.add_knowledge("rusty_ai_linked")

        # Rusty follows player across rooms
        parser.parse("rusty, follow me.")
        self.assertEqual(rusty.get("active_order"), {"type": "follow", "target": "player"})

        parser.parse("n")
        self.assertEqual(game.location, "north_lab")
        self.assertEqual(rusty["location"], "north_lab")

        parser.parse("s")
        parser.parse("e")
        self.assertEqual(game.location, "east_bay")
        self.assertEqual(rusty["location"], "east_bay")

        # Rusty stays behind when ordered
        parser.parse("rusty, bleib hier")
        self.assertEqual(rusty.get("active_order"), {"type": "stay"})
        parser.parse("w")
        self.assertEqual(game.location, "hub")
        self.assertEqual(rusty["location"], "east_bay")

        # Patrol-Bot respects stay/allowed and resumes patrol on dismiss
        parser.parse("patrol, follow me")
        self.assertIsNone(patrol.get("active_order"))
        parser.parse("patrol, stay")
        self.assertEqual(patrol.get("active_order"), {"type": "stay"})
        patrol_loc_before = patrol["location"]
        game.tick(3)
        self.assertEqual(patrol["location"], patrol_loc_before)

        parser.parse("patrol, dismiss")
        self.assertIsNone(patrol.get("active_order"))
        # Auf dem dismiss-Tick (1 Min.) wird der Pfad geplant, danach 5 Min. Kantenzeit bis east_bay
        game.tick(5)
        self.assertEqual(patrol["location"], "east_bay")

    def test_quest_gated_obedience_and_auto_stop_on_completion(self) -> None:
        game = GameState(self._build_order_test_config(), silent=False)
        parser = RuleBasedParser(game)
        mara = next(n for n in game.npcs if n["id"] == "escort_npc")

        # Before quest starts -> refuses
        parser.parse("mara, follow me.")
        self.assertIsNone(mara.get("active_order"))

        # During active quest -> follows
        game.quests.start_quest("escort_quest")
        parser.parse("mara, follow me.")
        self.assertEqual(mara.get("active_order"), {"type": "follow", "target": "player"})
        parser.parse("n")
        self.assertEqual(mara["location"], "north_lab")

        # Quest completes -> active_order clears automatically and Mara stops following
        game.quests.complete_quest("escort_quest")
        parser.parse("s")
        self.assertEqual(game.location, "hub")
        self.assertEqual(mara["location"], "north_lab")
        self.assertIsNone(mara.get("active_order"))

    def test_custom_orders_goto_remote_and_save_roundtrip(self) -> None:
        game = GameState(self._build_order_test_config(), silent=False)
        parser = RuleBasedParser(game)
        rusty = next(n for n in game.npcs if n["id"] == "rusty")
        game.set_npc_state(rusty, "repaired")
        game.add_knowledge("rusty_ai_linked")
        rusty["orders"]["remote"] = True

        # Custom order
        parser.parse("rusty, scan")
        self.assertIn("sector_scanned_by_rusty", game.knowledge)

        # Remote goto order from another room
        parser.parse("e")
        self.assertEqual(game.location, "east_bay")
        parser.parse("rusty, go to nordlabor")
        game.tick(4)
        self.assertEqual(rusty["location"], "north_lab")

        # Explicit verb syntax and unpunctuated syntax
        parser.parse("w")
        parser.parse("befiehl rusty geh nach süden")
        game.tick(4)
        self.assertEqual(rusty["location"], "hub")

        parser.parse("rusty follow me")
        self.assertEqual(rusty.get("active_order"), {"type": "follow", "target": "player"})

        # Save/load preserves active_order and follow behavior
        saved = game.serialize_state()
        reloaded = GameState(self._build_order_test_config(), silent=False)
        self.assertTrue(reloaded.deserialize_state(saved))
        reloaded_rusty = next(n for n in reloaded.npcs if n["id"] == "rusty")
        self.assertEqual(
            reloaded_rusty.get("active_order"), {"type": "follow", "target": "player"}
        )
        RuleBasedParser(reloaded).parse("n")
        self.assertEqual(reloaded_rusty["location"], "north_lab")

    def test_spacy_parser_routes_addressed_orders(self) -> None:
        from engine.parser.spacy_parser import SpacyParser

        game = GameState(self._build_order_test_config(), silent=False)
        rusty = next(n for n in game.npcs if n["id"] == "rusty")
        game.set_npc_state(rusty, "repaired")
        game.add_knowledge("rusty_ai_linked")

        spacy_parser = SpacyParser(game)
        spacy_parser.parse("rusty, go north!")
        game.tick(4)
        self.assertEqual(rusty["location"], "north_lab")
        self.assertEqual(game.location, "hub")

        spacy_parser.parse("n")
        spacy_parser.parse("rusty: follow me.")
        self.assertEqual(rusty.get("active_order"), {"type": "follow", "target": "player"})


class WorldClockAndTimeCoreTests(unittest.TestCase):
    @staticmethod
    def _build_clock_config(
        *,
        clock_cfg: dict[str, Any] | None = None,
        events: list[dict[str, Any]] | None = None,
        time_costs: dict[str, int] | None = None,
        player_cfg: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        cfg: dict[str, Any] = {
            "meta": {"title": "Clock Test", "start_room": "hub", "module": "clock_test"},
            "rooms": {
                "hub": {"id": "hub", "name": "Hub", "desc": "Zentrale.", "exits": {"north": "lab"}},
                "lab": {"id": "lab", "name": "Labor", "desc": "Labor.", "exits": {"south": "hub"}},
            },
            "objects": {},
            "npcs": [],
            "events": events or [],
            "narrative_matrix": [],
            "combinations": [],
            "quests": {},
        }
        if clock_cfg is not None:
            cfg["clock"] = clock_cfg
        if time_costs is not None:
            cfg["time_costs"] = time_costs
        if player_cfg is not None:
            cfg["player"] = player_cfg
        return validate_game_config(cfg)

    def test_world_clock_shifts_phases_and_shift_relative_times(self) -> None:
        cfg = self._build_clock_config(
            clock_cfg={
                "start": "Tag 1 08:00",
                "calendar": "shifts",
                "shifts": [
                    {"id": "early", "start": "08:00", "end": "16:00"},
                    {"id": "late", "start": "16:00", "end": "00:00"},
                    {"id": "night", "start": "00:00", "end": "08:00"},
                ],
            },
            player_cfg={"shift": "early"},
        )
        game = GameState(cfg, silent=True)
        self.assertEqual(game.time, 480)
        self.assertEqual(game.chapter_started_at, 480)
        self.assertEqual(game.clock.day, 1)
        self.assertEqual(game.clock.hhmm, "08:00")
        self.assertEqual(game.clock.shift, "early")
        self.assertEqual(game.clock.phase, "early")
        self.assertEqual(game.clock.resolve_shift_relative("shift_start-00:30", "early"), 450)
        self.assertEqual(game.clock.resolve_shift_relative("shift_end+02:00", "late"), 120)
        self.assertTrue(game.clock.is_between("08:00", "16:00"))
        self.assertFalse(game.clock.is_between("22:00", "06:00"))

        self.assertTrue(game.events.evaluate_condition({"type": "player_on_shift"}))
        self.assertTrue(game.events.evaluate_condition({"type": "shift", "value": "early"}))
        self.assertTrue(game.events.evaluate_condition({"type": "day", "op": "==", "value": 1}))

        # 8 Stunden weiter -> 16:00 (Spätschicht)
        game.tick(480)
        self.assertEqual(game.clock.hhmm, "16:00")
        self.assertEqual(game.clock.shift, "late")
        self.assertFalse(game.events.evaluate_condition({"type": "player_on_shift"}))
        self.assertTrue(game.events.evaluate_condition({"type": "shift", "value": ["late", "night"]}))

        # Weitere 8 Stunden -> Tag 2 00:00 (Nachtschicht, Wrap-around)
        game.tick(480)
        self.assertEqual(game.clock.day, 2)
        self.assertEqual(game.clock.hhmm, "00:00")
        self.assertEqual(game.clock.shift, "night")
        self.assertTrue(game.events.evaluate_condition({"type": "time_between", "from": "22:00", "to": "06:00"}))
        self.assertTrue(game.events.evaluate_condition({"type": "day", "op": ">=", "value": 2}))

    def test_substepping_clock_and_shift_change_triggers_in_order(self) -> None:
        cfg = self._build_clock_config(
            clock_cfg={
                "start": "Tag 1 15:50",
                "calendar": "shifts",
                "shifts": [
                    {"id": "early", "start": "08:00", "end": "16:00"},
                    {"id": "late", "start": "16:00", "end": "00:00"},
                    {"id": "night", "start": "00:00", "end": "08:00"},
                ],
            },
            events=[
                {
                    "id": "ev_1555",
                    "trigger": "clock",
                    "at": "15:55",
                    "effects": [{"type": "learn", "fact": "saw_1555"}],
                },
                {
                    "id": "ev_shift_late",
                    "trigger": "shift_change",
                    "shift": "late",
                    "repeat": True,
                    "effects": [{"type": "learn", "fact": "entered_late"}],
                },
                {
                    "id": "ev_rel_20",
                    "trigger": "time",
                    "trigger_time": 20,
                    "effects": [{"type": "learn", "fact": "rel_20_fired"}],
                },
            ],
        )
        game = GameState(cfg, silent=True)
        # Ein einzelner tick(30) muss alle drei Events auf ihren exakten Minuten auslösen
        game.tick(30)
        self.assertIn("saw_1555", game.knowledge)
        self.assertIn("entered_late", game.knowledge)
        self.assertIn("rel_20_fired", game.knowledge)

        ev_map = {ev["id"]: ev for ev in game.events.events}
        self.assertEqual(ev_map["ev_1555"]["last_triggered_at"], 15 * 60 + 55)
        self.assertEqual(ev_map["ev_shift_late"]["last_triggered_at"], 16 * 60)
        self.assertEqual(ev_map["ev_rel_20"]["last_triggered_at"], 15 * 60 + 50 + 20)

    def test_spend_time_uses_central_costs_and_module_overrides(self) -> None:
        from engine.handlers.movement import MovementHandler

        cfg = self._build_clock_config(time_costs={"move": 7, "action": 4})
        game = GameState(cfg, silent=True)
        MovementHandler.handle(game, ["north"])
        self.assertEqual(game.location, "lab")
        self.assertEqual(game.time, 7)
        self.assertEqual(game.spend_time("action"), 4)
        self.assertEqual(game.time, 11)
        self.assertEqual(game.spend_time("action", override=12), 12)
        self.assertEqual(game.time, 23)

    def test_rng_and_chapter_start_persist_across_save_load(self) -> None:
        cfg = self._build_clock_config(clock_cfg={"start": "Tag 1 08:00", "calendar": "solar"})
        game = GameState(cfg, silent=True)
        game.rng.seed(12345)
        _ = [game.rng.random() for _ in range(5)]
        game.tick(15)

        saved = game.serialize_state()
        expected_seq = [game.rng.random() for _ in range(5)]

        restored = GameState(cfg, silent=True)
        self.assertTrue(restored.deserialize_state(saved))
        self.assertEqual(restored.time, 495)
        self.assertEqual(restored.chapter_started_at, 480)
        actual_seq = [restored.rng.random() for _ in range(5)]
        self.assertEqual(actual_seq, expected_seq)

        # Ungültiger rng_state wird atomar abgewiesen
        bad_saved = copy.deepcopy(saved)
        bad_saved["rng_state"] = {"version": 3, "state": [1, 2, 3], "gauss": None}
        before_time = restored.time
        self.assertFalse(restored.deserialize_state(bad_saved))
        self.assertEqual(restored.time, before_time)

    def test_clock_schema_validation_rejects_invalid_configs(self) -> None:
        with self.assertRaises(ConfigurationError):
            self._build_clock_config(clock_cfg={"calendar": "lunar"})
        with self.assertRaises(ConfigurationError):
            self._build_clock_config(clock_cfg={"start": "25:99"})
        with self.assertRaises(ConfigurationError):
            self._build_clock_config(time_costs={"action": -1})
        with self.assertRaises(ConfigurationError):
            self._build_clock_config(
                clock_cfg={"calendar": "shifts", "shifts": [{"id": "early", "start": "08:00", "end": "16:00"}]},
                player_cfg={"shift": "unknown"},
            )
        with self.assertRaises(ConfigurationError):
            self._build_clock_config(
                events=[{"id": "bad_clock", "trigger": "clock", "at": "not-a-time"}]
            )
        with self.assertRaises(ConfigurationError):
            self._build_clock_config(
                events=[{"id": "bad_day", "trigger": "condition", "condition": {"type": "day", "value": 0}}]
            )


class MovementDoorsAndEncountersTests(unittest.TestCase):
    @staticmethod
    def _build_phase2_config() -> dict[str, Any]:
        cfg: dict[str, Any] = {
            "meta": {"title": "Phase 2 Test", "start_room": "hub", "module": "phase2_test"},
            "rooms": {
                "hub": {
                    "id": "hub",
                    "name": "Hub",
                    "desc": "Zentrale.",
                    "exits": {"north": "slow_corridor", "east": "fast_shortcut"},
                    "exit_times": {"north": 20, "east": 2},
                },
                "slow_corridor": {
                    "id": "slow_corridor",
                    "name": "Langer Gang",
                    "desc": "Sehr lang.",
                    "exits": {"south": "hub", "east": "lab"},
                    "exit_times": {"east": 2},
                },
                "fast_shortcut": {
                    "id": "fast_shortcut",
                    "name": "Wartungsgang",
                    "desc": "Kurz.",
                    "exits": {"west": "hub", "north": "mid_node"},
                    "exit_times": {"north": 2},
                },
                "mid_node": {
                    "id": "mid_node",
                    "name": "Knoten",
                    "desc": "Zwischenraum.",
                    "exits": {"south": "fast_shortcut", "north": "lab"},
                    "exit_times": {"north": 2},
                },
                "lab": {
                    "id": "lab",
                    "name": "Labor",
                    "desc": "Forschung.",
                    "exits": {"west": "slow_corridor", "south": "mid_node"},
                },
            },
            "objects": {
                "lab_door": {
                    "id": "lab_door",
                    "name": "Labortür",
                    "type": "container",
                    "location": "hub",
                    "linked_exit": "north",
                    "is_open": True,
                    "is_locked": False,
                    "key_id": "lab_key",
                    "access": ["chief_scientist"],
                },
                "lab_key": {
                    "id": "lab_key",
                    "name": "Laborschlüssel",
                    "type": "item",
                    "location": "void",
                    "weight": 0.1,
                },
            },
            "npcs": [
                {
                    "id": "mara",
                    "name": "Mara",
                    "desc": "Laborantin.",
                    "location": "lab",
                    "speed": 1.0,
                    "rank": "lab_tech",
                    "closes_doors": True,
                    "behavior_id": "idle",
                    "memory": {},
                }
            ],
            "events": [
                {
                    "id": "ev_cross_mara",
                    "trigger": "encounter",
                    "npc": "mara",
                    "kind": "cross",
                    "effects": [{"type": "learn", "fact": "crossed_mara"}],
                }
            ],
            "narrative_matrix": [],
            "combinations": [],
            "quests": {},
        }
        return validate_game_config(cfg)

    def test_weighted_dijkstra_exit_times_and_topology_cache(self) -> None:
        game = GameState(self._build_phase2_config(), silent=True)
        # hub -> lab: über slow_corridor (2 Hops) kostet 20+2=22 Min,
        # über fast_shortcut -> mid_node -> lab (3 Hops) nur 2+2+2=6 Min!
        res = game.pathfinder.find_path_with_eta("hub", "lab")
        self.assertEqual(res, (["fast_shortcut", "mid_node", "lab"], 6.0))
        self.assertEqual(game.pathfinder.estimate_travel_time("hub", "lab"), 6.0)
        # Symmetrische Rückwärts-Wegzeit: mid_node -> fast_shortcut nutzt exit_times["north"]=2
        self.assertEqual(game.pathfinder.get_edge_time("mid_node", "south"), 2)

        # Topologie-Cache invalidiert bei Türänderung über Handler/bump_topology_rev
        # Mit geschlossener lab_door (hub->slow_corridor) bleibt nur der Umweg über fast_shortcut (8 Min)
        door = game.objects["lab_door"]
        door["is_open"] = False
        game.bump_topology_rev()
        self.assertEqual(
            game.pathfinder.find_path("hub", "slow_corridor"),
            ["fast_shortcut", "mid_node", "lab", "slow_corridor"],
        )
        # Wenn lab_door offen ist und exit_times["north"] = 3 gilt, wird der direkte Weg gewählt
        game.rooms["hub"]["exit_times"]["north"] = 3
        door["is_open"] = True
        game.bump_topology_rev()
        self.assertEqual(game.pathfinder.find_path("hub", "slow_corridor"), ["slow_corridor"])

    def test_npc_door_opening_locking_access_and_closing(self) -> None:
        cfg = self._build_phase2_config()
        # Direkter Weg hub -> slow_corridor = 4 Min. (schneller als Umweg über fast_shortcut = 8 Min.)
        cfg["rooms"]["hub"]["exit_times"]["north"] = 4
        # Entferne Umweg-Rückverbindung für isolierten Tür-Test
        cfg["rooms"]["mid_node"]["exits"].pop("north", None)
        game = GameState(cfg, silent=False)
        mara = next(n for n in game.npcs if n["id"] == "mara")
        door = game.objects["lab_door"]

        # 1. Geschlossene, unverriegelte Tür: Mara öffnet sie (+1 Min.) und schließt sie hinter sich
        mara["location"] = "hub"
        door["is_open"] = False
        door["is_locked"] = False
        game.bump_topology_rev()
        self.assertTrue(game.ai.move_npc("mara", "slow_corridor"))
        # Kante hub->slow_corridor = 4 Min. + 1 Min. Tür öffnen = 5 Min.
        game.tick(4)
        self.assertEqual(mara["location"], "hub")
        self.assertTrue(door["is_open"])
        game.tick(1)
        self.assertEqual(mara["location"], "slow_corridor")
        self.assertFalse(door["is_open"])  # closes_doors=True

        # 2. Verriegelte Tür ohne Schlüssel/Access: blockiert
        mara["location"] = "hub"
        door["is_open"] = False
        door["is_locked"] = True
        game.bump_topology_rev()
        self.assertFalse(game.ai.move_npc("mara", "slow_corridor"))

        # 3. Mit Schlüssel im NPC-Inventar: passierbar & danach wieder verriegelt
        game.objects["lab_key"]["location"] = "mara"
        game.bump_topology_rev()
        self.assertTrue(game.ai.move_npc("mara", "slow_corridor"))
        game.tick(5)
        self.assertEqual(mara["location"], "slow_corridor")
        self.assertFalse(door["is_open"])
        self.assertTrue(door["is_locked"])

    def test_edge_encounter_cross_updates_both_memories_triggers_event_and_persists(self) -> None:
        from engine.handlers.movement import MovementHandler

        cfg = self._build_phase2_config()
        # Kurze 4-Minuten-Kante hub <-> slow_corridor
        cfg["rooms"]["hub"]["exit_times"]["north"] = 4
        cfg["rooms"]["slow_corridor"]["exit_times"]["south"] = 4
        game = GameState(cfg, silent=False)
        mara = next(n for n in game.npcs if n["id"] == "mara")
        mara["location"] = "slow_corridor"

        # Mara läuft nach Süden (slow_corridor -> hub), Spieler geht nach Norden (hub -> slow_corridor)
        self.assertTrue(game.ai.move_npc("mara", "hub"))
        MovementHandler.handle(game, ["north"])

        self.assertEqual(game.location, "slow_corridor")
        self.assertEqual(mara["location"], "hub")
        self.assertTrue(any("begegnest du Mara" in log["text"] for log in game.logs))
        self.assertIn("crossed_mara", game.knowledge)
        self.assertEqual(mara["memory"]["last_seen_player"]["kind"], "cross")
        self.assertEqual(game.sightings["mara"]["kind"], "cross")
        self.assertTrue(
            game.events.evaluate_condition({"type": "npc_saw_player", "npc": "mara", "within_minutes": 10})
        )
        self.assertTrue(
            game.events.evaluate_condition({"type": "player_saw_npc", "npc": "mara", "within_minutes": 10})
        )

        # Save/Load erhält sightings
        saved = game.serialize_state()
        restored = GameState(cfg, silent=True)
        self.assertTrue(restored.deserialize_state(saved))
        self.assertEqual(restored.sightings["mara"]["kind"], "cross")

        # Nach Ablauf von within_minutes wird Bedingung False
        restored.tick(15)
        self.assertFalse(
            restored.events.evaluate_condition({"type": "npc_saw_player", "npc": "mara", "within_minutes": 10})
        )

    def test_phase2_schema_validation_rejects_invalid_fields(self) -> None:
        base = self._build_phase2_config()

        bad_exit_time = copy.deepcopy(base)
        bad_exit_time["rooms"]["hub"]["exit_times"] = {"west": 5}
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_exit_time)

        bad_access = copy.deepcopy(base)
        bad_access["objects"]["lab_door"]["access"] = [123]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_access)

        bad_enc = copy.deepcopy(base)
        bad_enc["events"] = [{"id": "e1", "trigger": "encounter", "npc": "ghost"}]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_enc)

        bad_saw = copy.deepcopy(base)
        bad_saw["events"] = [
            {"id": "e2", "trigger": "condition", "condition": {"type": "npc_saw_player", "npc": "ghost"}}
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_saw)


class RoutinesActivitiesAndSleepTests(unittest.TestCase):
    @staticmethod
    def _build_phase3_config() -> dict[str, Any]:
        cfg: dict[str, Any] = {
            "meta": {"title": "Phase 3 Test", "start_room": "quartier", "module": "phase3_test"},
            "clock": {
                "start": "Tag 1 07:30",
                "calendar": "shifts",
                "shifts": [
                    {"id": "early", "start": "08:00", "end": "16:00"},
                    {"id": "late", "start": "16:00", "end": "00:00"},
                    {"id": "night", "start": "00:00", "end": "08:00"},
                ],
            },
            "routines": {
                "crew_shift": [
                    {
                        "id": "eat_slot",
                        "start_time": "shift_start-00:30",
                        "end_time": "shift_start",
                        "activity": "eat",
                        "rooms": {"messe": 0.5, "@quarters": 0.5},
                    },
                    {
                        "id": "work_slot",
                        "start_time": "shift_start",
                        "end_time": "shift_end",
                        "activity": "work",
                        "target": "@workplace",
                    },
                    {
                        "id": "sleep_slot",
                        "start_time": "shift_end",
                        "end_time": "shift_start-00:30",
                        "activity": "sleep",
                        "spot": "@bed",
                    },
                ]
            },
            "rooms": {
                "quartier": {
                    "id": "quartier",
                    "name": "Quartier",
                    "desc": "Schlafkabine.",
                    "exits": {"east": "messe"},
                    "exit_times": {"east": 2},
                },
                "messe": {
                    "id": "messe",
                    "name": "Messe",
                    "desc": "Speisesaal.",
                    "exits": {"west": "quartier", "north": "labor"},
                    "exit_times": {"west": 2, "north": 2},
                },
                "labor": {
                    "id": "labor",
                    "name": "Labor",
                    "desc": "Forschung.",
                    "exits": {"south": "messe"},
                    "exit_times": {"south": 2},
                },
            },
            "objects": {
                "koje_mara": {
                    "id": "koje_mara",
                    "name": "Obere Koje",
                    "type": "fixture",
                    "location": "quartier",
                    "level": 1,
                    "rest_spot": {"capacity": 1, "owner": "mara", "quality": 1.0, "posture": "liegt"},
                }
            },
            "npcs": [
                {
                    "id": "mara",
                    "name": "Mara",
                    "desc": "Laborantin.",
                    "location": "quartier",
                    "behavior_id": "routine",
                    "routine": "crew_shift",
                    "shift": "early",
                    "speed": 1.0,
                    "home": {"bed": "koje_mara", "quarters": "quartier", "workplace": "labor"},
                    "orders": {"enabled": True, "allowed": ["stay", "follow", "move"]},
                    "initial_state": "normal",
                    "states": {
                        "normal": {"dialogue": {"hallo": "Hallo."}},
                        "woken": {"dialogue": {"hallo": "Was ist denn los?!"}},
                    },
                }
            ],
            "events": [],
            "narrative_matrix": [],
            "combinations": [],
            "quests": {},
        }
        return validate_game_config(cfg)

    def test_reusable_routine_shift_relative_and_roll_once_stability(self) -> None:
        game = GameState(self._build_phase3_config(), silent=True)
        game.rng.seed(7)
        mara = next(n for n in game.npcs if n["id"] == "mara")

        # 07:30 -> eat_slot (roll_once=True: gewählter Raum bleibt für den Slot stabil)
        game.tick(1)
        chosen = mara.get("schedule_state", {}).get("chosen_room")
        self.assertIn(chosen, {"messe", "quartier"})
        game.tick(10)
        self.assertEqual(mara.get("schedule_state", {}).get("chosen_room"), chosen)
        self.assertEqual(mara.get("current_activity"), "eat")

        # Wechsel auf 08:00 (work_slot) -> geht ins Labor
        game.tick(25)
        self.assertEqual(mara["location"], "labor")
        self.assertEqual(mara.get("current_activity"), "work")
        self.assertTrue(
            game.events.evaluate_condition({"type": "npc_activity", "npc": "mara", "value": "work"})
        )

    def test_rest_spot_elevation_sleep_visibility_orders_noise_and_talk_wake(self) -> None:
        from engine.handlers.dialogue import DialogueHandler
        from engine.handlers.orders import OrderHandler

        cfg = self._build_phase3_config()
        # Start in Maras Schlafzeit (17:00, nach early shift_end 16:00)
        cfg["clock"]["start"] = "Tag 1 17:00"
        game = GameState(cfg, silent=False)
        mara = next(n for n in game.npcs if n["id"] == "mara")

        game.tick(1)
        self.assertTrue(game.schedule.is_npc_sleeping(mara))
        self.assertEqual(mara.get("resting_in"), "koje_mara")
        self.assertEqual(mara.get("level"), 1)
        self.assertEqual(game.schedule.get_spot_occupants("koje_mara"), ["mara"])

        # Sichtbarkeit & Snapshot-Tag [💤] + Ebene 1
        snap = game.get_snapshot()
        self.assertTrue(any("[💤]" in label for label in snap["present_npcs"]))
        visible = CommonHandler.format_visible_npcs(game, "quartier")
        self.assertTrue(any("schlafend: Obere Koje" in line and "Ebene 1" in line for line in visible))

        # Befehle werden im Schlaf verweigert
        obeys, msg = OrderHandler.is_npc_obedient(game, mara, "follow")
        self.assertFalse(obeys)
        self.assertIn("schläft", msg or "")

        # Lauter Lärm weckt auch non-guard NPCs
        game.ai.notify_noise("quartier", 0.9)
        self.assertFalse(game.schedule.is_npc_sleeping(mara))
        self.assertIsNone(mara.get("resting_in"))
        self.assertEqual(mara.get("level"), 0)

        # Nach Ablauf der Wachphase schläft sie wieder; Ansprechen weckt sie mit state='woken'
        game.tick(16)
        self.assertTrue(game.schedule.is_npc_sleeping(mara))
        game.elevation = 1  # auf Ebene der oberen Koje erreichbar
        DialogueHandler.talk(game, ["Mara"])
        self.assertFalse(game.schedule.is_npc_sleeping(mara))
        self.assertTrue(mara.get("memory", {}).get("woken_by_player"))
        self.assertEqual(mara.get("state"), "woken")

    def test_search_activity_and_save_load_roundtrip(self) -> None:
        cfg = self._build_phase3_config()
        cfg["clock"]["start"] = "Tag 1 08:00"
        game = GameState(cfg, silent=True)
        mara = next(n for n in game.npcs if n["id"] == "mara")
        mara["location"] = "labor"
        mara["routine"] = None
        mara["schedule"] = [
            {
                "id": "search_player",
                "start_time": "08:00",
                "end_time": "10:00",
                "activity": "search",
                "rooms": {"messe": 1.0, "quartier": 1.0},
            }
        ]
        mara.setdefault("memory", {})["last_seen_player"] = {"time": game.time, "room": "messe"}
        game.location = "labor"
        game.hidden_in = "koje_mara"  # Spieler nicht direkt im selben Raum sichtbar, Mara sucht messe
        game.location = "quartier"
        game.hidden_in = None

        game.tick(3)
        self.assertEqual(mara["location"], "messe")
        self.assertEqual(mara.get("current_activity"), "search")

        # Save/Load erhält schedule_state und current_activity
        saved = game.serialize_state()
        restored = GameState(cfg, silent=True)
        self.assertTrue(restored.deserialize_state(saved))
        r_mara = next(n for n in restored.npcs if n["id"] == "mara")
        self.assertEqual(r_mara.get("current_activity"), "search")

    def test_phase3_schema_validation_rejects_invalid_fields(self) -> None:
        base = self._build_phase3_config()

        bad_routine = copy.deepcopy(base)
        bad_routine["npcs"][0]["routine"] = "nonexistent"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_routine)

        bad_home = copy.deepcopy(base)
        bad_home["npcs"][0]["home"]["workplace"] = "missing_room"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_home)

        bad_spot = copy.deepcopy(base)
        bad_spot["objects"]["koje_mara"]["rest_spot"]["capacity"] = 0
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_spot)

        bad_act = copy.deepcopy(base)
        bad_act["events"] = [
            {"id": "bad_act", "trigger": "condition", "condition": {"type": "npc_activity", "npc": "ghost", "value": "sleep"}}
        ]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_act)


class AppointmentsAndRankTests(unittest.TestCase):
    @staticmethod
    def _build_phase4_config(
        *,
        clock_start: str = "Tag 1 13:40",
        appointments: list[dict[str, Any]] | None = None,
        events: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        cfg: dict[str, Any] = {
            "meta": {"title": "Phase 4 Test", "start_room": "quartier", "module": "phase4_test"},
            "clock": {"start": clock_start, "calendar": "solar"},
            "ranks": {"captain": 100, "chief_scientist": 80, "officer": 60, "lab_tech": 30},
            "player": {"rank": "chief_scientist"},
            "rooms": {
                "quartier": {
                    "id": "quartier",
                    "name": "Quartier",
                    "desc": "Schlafkabine.",
                    "exits": {"east": "korridor"},
                    "exit_times": {"east": 5},
                },
                "korridor": {
                    "id": "korridor",
                    "name": "Korridor",
                    "desc": "Hauptgang.",
                    "exits": {"west": "quartier", "east": "besprechung"},
                    "exit_times": {"west": 5, "east": 5},
                },
                "besprechung": {
                    "id": "besprechung",
                    "name": "Besprechungsraum",
                    "desc": "Konferenzraum.",
                    "exits": {"west": "korridor"},
                    "exit_times": {"west": 5},
                },
            },
            "objects": {
                "briefing_door": {
                    "id": "briefing_door",
                    "name": "Konferenztür",
                    "type": "container",
                    "location": "korridor",
                    "linked_exit": "east",
                    "is_open": True,
                    "is_locked": False,
                }
            },
            "npcs": [
                {
                    "id": "mara",
                    "name": "Mara",
                    "desc": "Laborantin.",
                    "location": "quartier",
                    "behavior_id": "idle",
                    "speed": 1.0,
                    "hurry_speed": 2.0,
                    "rank": "lab_tech",
                    "orders": {"enabled": True, "allowed": ["stay", "follow", "move"]},
                },
                {
                    "id": "captain",
                    "name": "Captain Vance",
                    "desc": "Stationskommandant.",
                    "location": "besprechung",
                    "behavior_id": "idle",
                    "speed": 1.0,
                    "rank": "captain",
                    "orders": {"enabled": True, "allowed": ["stay", "follow", "move"]},
                },
            ],
            "appointments": appointments
            if appointments is not None
            else [
                {
                    "id": "briefing_tag1",
                    "at": "Tag 1 14:00",
                    "until": "14:20",
                    "room": "besprechung",
                    "npcs": ["mara", "captain"],
                    "activity": "meeting",
                    "authority": "captain",
                    "buffer": 2,
                    "on_late": {"policy": "reroute_then_event", "event": "briefing_missed"},
                }
            ],
            "events": events
            if events is not None
            else [
                {
                    "id": "ev_start",
                    "trigger": "appointment",
                    "appointment_id": "briefing_tag1",
                    "phase": "start",
                    "effects": [{"type": "learn", "fact": "appt_started"}],
                },
                {
                    "id": "ev_present",
                    "trigger": "appointment",
                    "appointment_id": "briefing_tag1",
                    "phase": "all_present",
                    "effects": [{"type": "learn", "fact": "appt_all_present"}],
                },
                {
                    "id": "ev_end",
                    "trigger": "appointment",
                    "appointment_id": "briefing_tag1",
                    "phase": "end",
                    "effects": [{"type": "learn", "fact": "appt_ended"}],
                },
                {
                    "id": "briefing_missed",
                    "trigger": "manual",
                    "effects": [{"type": "learn", "fact": "appt_missed_fired"}],
                },
            ],
            "narrative_matrix": [],
            "combinations": [],
            "quests": {},
        }
        return validate_game_config(cfg)

    def test_backward_planning_departs_on_time_and_fires_lifecycle_events(self) -> None:
        game = GameState(self._build_phase4_config(clock_start="Tag 1 13:40"), silent=False)
        mara = next(n for n in game.npcs if n["id"] == "mara")

        # 13:40 -> ETA = 10 Min, Buffer = 2 Min -> Abfahrt erst um 13:48
        game.tick(7)  # 13:47
        self.assertEqual(mara["location"], "quartier")

        # 13:48 -> bricht auf
        game.tick(1)
        self.assertIsNotNone(mara.get("target_location"))

        # 13:58 -> pünktlich vor 14:00 angekommen
        game.tick(10)
        self.assertEqual(mara["location"], "besprechung")
        self.assertEqual(mara.get("current_activity"), "meeting")

        # 14:00 -> start & all_present feuern
        game.tick(2)
        self.assertIn("appt_started", game.knowledge)
        self.assertIn("appt_all_present", game.knowledge)

        # 14:20 -> end feuert
        game.tick(20)
        self.assertIn("appt_ended", game.knowledge)
        self.assertEqual(game.appointments_state["briefing_tag1"]["status"], "completed")

    def test_hurry_speed_and_on_late_missed_event_without_teleport(self) -> None:
        # Start erst um 13:53 (ETA 10 Min > 7 Min Restzeit) -> Mara muss mit hurry_speed=2.0 eilen (5 Min)
        game = GameState(self._build_phase4_config(clock_start="Tag 1 13:53"), silent=True)
        mara = next(n for n in game.npcs if n["id"] == "mara")
        game.tick(6)  # 13:59 -> mit hurry_speed=2.0 nach 5 Min angekommen
        self.assertEqual(mara["location"], "besprechung")

        # Verriegelte Tür blockiert Weg -> kein Teleport, stattdessen missed + on_late-Event
        game2 = GameState(self._build_phase4_config(clock_start="Tag 1 13:55"), silent=True)
        game2.objects["briefing_door"]["is_open"] = False
        game2.objects["briefing_door"]["is_locked"] = True
        game2.bump_topology_rev()
        mara2 = next(n for n in game2.npcs if n["id"] == "mara")
        game2.tick(6)  # 14:01
        self.assertNotEqual(mara2["location"], "besprechung")
        self.assertIn("appt_missed_fired", game2.knowledge)
        self.assertEqual(game2.appointments_state["briefing_tag1"]["status"], "missed")

    def test_rank_authority_conflicts_effects_and_persistence(self) -> None:
        from engine.handlers.orders import OrderHandler

        cfg = self._build_phase4_config(
            clock_start="Tag 1 13:50",
            appointments=[
                {
                    "id": "captain_briefing",
                    "at": "Tag 1 14:00",
                    "until": "14:20",
                    "room": "besprechung",
                    "npcs": ["mara"],
                    "authority": "captain",
                    "buffer": 2,
                },
                {
                    "id": "officer_check",
                    "at": "Tag 1 15:00",
                    "until": "15:20",
                    "room": "besprechung",
                    "npcs": ["mara"],
                    "authority": "officer",
                    "buffer": 2,
                },
            ],
            events=[],
        )
        game = GameState(cfg, silent=True)
        mara = next(n for n in game.npcs if n["id"] == "mara")
        captain = next(n for n in game.npcs if n["id"] == "captain")

        # 1. Rang-Prüfung: chief_scientist (80) kann captain (100) nicht befehlen
        obeys_cap, msg_cap = OrderHandler.is_npc_obedient(game, captain, "stay")
        self.assertFalse(obeys_cap)
        self.assertIn("keine Befehle", msg_cap or "")

        # 2. Während captain_briefing (authority=100) darf chief_scientist (80) Mara nicht abziehen
        obeys_mara, msg_mara = OrderHandler.is_npc_obedient(game, mara, "stay")
        self.assertFalse(obeys_mara)
        self.assertIn("Termin", msg_mara or "")

        # 3. Während officer_check (authority=60) darf chief_scientist (80) Mara befehlen
        game.tick(60)  # 14:50
        game.location = mara["location"]
        obeys_mara2, _ = OrderHandler.is_npc_obedient(game, mara, "stay")
        self.assertTrue(obeys_mara2)
        RuleBasedParser(game).parse("mara, stay")
        self.assertEqual(mara.get("active_order"), {"type": "stay"})

        # 4. Effekt set_player_rank + player_rank Bedingung + Save/Load + Transfer
        game.effects.process({"type": "set_player_rank", "value": "captain"})
        self.assertTrue(game.events.evaluate_condition({"type": "player_rank", "value": "captain"}))
        self.assertTrue(game.events.evaluate_condition({"type": "player_rank", "op": ">", "value": "officer"}))

        saved = game.serialize_state()
        restored = GameState(cfg, silent=True)
        self.assertTrue(restored.deserialize_state(saved))
        self.assertEqual(restored.player_rank, "captain")

        transfer = restored.export_transfer_state()
        self.assertEqual(transfer["player_rank"], "captain")

    def test_phase4_schema_validation_rejects_invalid_fields(self) -> None:
        base = self._build_phase4_config()

        bad_appt = copy.deepcopy(base)
        bad_appt["appointments"][0]["room"] = "nowhere"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_appt)

        bad_auth = copy.deepcopy(base)
        bad_auth["appointments"][0]["authority"] = "admiral"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_auth)

        bad_trig = copy.deepcopy(base)
        bad_trig["events"] = [{"id": "e_bad", "trigger": "appointment", "appointment_id": "missing"}]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_trig)


class PlayerRestAndInterruptTests(unittest.TestCase):
    @staticmethod
    def _build_phase5_config(
        *,
        clock_start: str = "Tag 1 14:00",
        events: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        cfg: dict[str, Any] = {
            "meta": {"title": "Phase 5 Test", "start_room": "quartier", "module": "phase5_test"},
            "clock": {
                "start": clock_start,
                "calendar": "shifts",
                "shifts": [
                    {"id": "early", "start": "08:00", "end": "16:00"},
                    {"id": "late", "start": "16:00", "end": "00:00"},
                    {"id": "night", "start": "00:00", "end": "08:00"},
                ],
            },
            "rooms": {
                "quartier": {
                    "id": "quartier",
                    "name": "Quartier",
                    "desc": "Schlafkabine.",
                    "exits": {"east": "korridor"},
                    "exit_times": {"east": 5},
                },
                "korridor": {
                    "id": "korridor",
                    "name": "Korridor",
                    "desc": "Hauptgang.",
                    "exits": {"west": "quartier"},
                    "exit_times": {"west": 5},
                },
            },
            "objects": {
                "bett": {
                    "id": "bett",
                    "name": "Bett",
                    "type": "fixture",
                    "location": "quartier",
                    "rest_spot": {"capacity": 1, "quality": 1.0, "posture": "liegt"},
                }
            },
            "npcs": [
                {
                    "id": "mara",
                    "name": "Mara",
                    "desc": "Laborantin.",
                    "location": "korridor",
                    "behavior_id": "idle",
                    "speed": 1.0,
                }
            ],
            "events": events or [],
            "narrative_matrix": [],
            "combinations": [],
            "quests": {},
        }
        return validate_game_config(cfg)

    def test_time_expression_parser_in_both_parsers(self) -> None:
        from engine.parser.spacy_parser import SpacyParser

        game = GameState(self._build_phase5_config(clock_start="Tag 1 14:00"), silent=False)
        rb = RuleBasedParser(game)
        sp = SpacyParser(game)

        rb.parse("warte 30 min")
        self.assertEqual(game.clock.hhmm, "14:30")

        sp.parse("ruhe dich aus 45 minuten")
        self.assertEqual(game.clock.hhmm, "15:15")

        rb.parse("warte bis schichtwechsel")
        self.assertEqual(game.clock.hhmm, "16:00")

        sp.parse("warte bis 22:00")
        self.assertEqual(game.clock.hhmm, "22:00")

        rb.parse("schlafe 8 stunden")
        self.assertEqual(game.clock.day, 2)
        self.assertEqual(game.clock.hhmm, "06:00")

    def test_sleep_uses_rest_spot_quality_and_calls_recovery_hook(self) -> None:
        game = GameState(self._build_phase5_config(clock_start="Tag 1 22:00"), silent=False)
        recorded: list[tuple[str, float]] = []
        game.register_recovery_hook(lambda _g, mode, qual: recorded.append((mode, qual)))

        RuleBasedParser(game).parse("schlafe 1 stunde")
        self.assertEqual(len(recorded), 60)
        self.assertTrue(all(mode == "sleep" and qual == 1.0 for mode, qual in recorded))

        # Ohne Bett im Raum -> Boden-Fallback quality = 0.3
        recorded.clear()
        game.location = "korridor"
        RuleBasedParser(game).parse("schlafe 30 min")
        self.assertEqual(len(recorded), 30)
        self.assertTrue(all(mode == "sleep" and abs(qual - 0.3) < 1e-6 for mode, qual in recorded))

    def test_missable_vs_waking_events_and_wait_for_npc(self) -> None:
        cfg = self._build_phase5_config(
            clock_start="Tag 1 22:00",
            events=[
                {
                    "id": "silent_night_event",
                    "trigger": "clock",
                    "at": "22:30",
                    "origin_id": "korridor",
                    "description": "Jemand schleicht durch den Korridor.",
                    "interrupt": "never",
                    "effects": [{"type": "learn", "fact": "missed_event_happened"}],
                },
                {
                    "id": "loud_alarm",
                    "trigger": "clock",
                    "at": "23:15",
                    "description": "ALARM! Hüllenbruch!",
                    "interrupt": "always",
                    "effects": [{"type": "learn", "fact": "alarm_woke_player"}],
                },
            ],
        )
        game = GameState(cfg, silent=False)
        RuleBasedParser(game).parse("schlafe 4 stunden")

        # Das 22:30-Event lief still ab (verpasst), das 23:15-Event weckte exakt um 23:15
        self.assertIn("missed_event_happened", game.knowledge)
        self.assertIn("alarm_woke_player", game.knowledge)
        self.assertEqual(game.clock.hhmm, "23:15")
        self.assertFalse(game.is_resting)

        # warte auf <npc> bricht exakt bei Ankunft ab
        game2 = GameState(self._build_phase5_config(clock_start="Tag 1 10:00"), silent=False)
        game2.ai.move_npc("mara", "quartier")  # 5 Min. Kantenzeit
        RuleBasedParser(game2).parse("warte auf mara")
        self.assertEqual(game2.clock.hhmm, "10:05")
        self.assertTrue(any("eingetroffen" in log["text"] for log in game2.logs))

    def test_save_blocked_while_resting_and_invalid_interrupt_rejected(self) -> None:
        from engine.handlers.system import SystemHandler

        cfg = self._build_phase5_config()
        game = GameState(cfg, silent=False)
        game.is_resting = True
        SystemHandler.save(game, ["blocked_test"])
        self.assertTrue(any("laufenden Rast" in log["text"] for log in game.logs))

        with self.assertRaises(ConfigurationError):
            validate_game_config(
                {
                    **self._build_phase5_config(),
                    "events": [{"id": "bad_int", "trigger": "manual", "interrupt": "sometimes"}],
                }
            )


class Phase6AnalysisGuiAndLlmTests(unittest.TestCase):
    def test_validate_schedules_detects_overlaps_and_overbooked_rest_spots(self) -> None:
        from engine.analysis import simulate_timeline, validate_schedules

        cfg = AppointmentsAndRankTests._build_phase4_config(clock_start="Tag 1 08:00")
        # Überlappender zweiter Termin für Mara
        cfg["appointments"].append(
            {
                "id": "overlap_appt",
                "at": "Tag 1 14:10",
                "until": "14:40",
                "room": "korridor",
                "npcs": ["mara"],
            }
        )
        # Überbuchter Schlafplatz (Kapazität 1, zwei NPCs mit activity='sleep')
        cfg["objects"]["shared_bed"] = {
            "id": "shared_bed",
            "name": "Einzelkoje",
            "type": "fixture",
            "location": "quartier",
            "rest_spot": {"capacity": 1, "quality": 1.0},
        }
        for npc in cfg["npcs"]:
            npc["schedule"] = [
                {
                    "id": "sleep_shared",
                    "start_time": "22:00",
                    "end_time": "06:00",
                    "activity": "sleep",
                    "spot": "shared_bed",
                }
            ]

        errors = validate_schedules(cfg)
        self.assertTrue(any("überlappen" in err for err in errors))
        self.assertTrue(any("überbucht" in err for err in errors))

        timeline = simulate_timeline(
            RoutinesActivitiesAndSleepTests._build_phase3_config(), seed=42, minutes=120, npc_id="mara"
        )
        self.assertGreaterEqual(len(timeline), 2)
        self.assertEqual(timeline[0]["hhmm"], "07:30")

    def test_llm_world_context_includes_clock_shift_and_activity(self) -> None:
        from engine.systems.llm_grounding import build_world_context

        cfg = RoutinesActivitiesAndSleepTests._build_phase3_config()
        cfg["clock"]["start"] = "Tag 1 08:15"
        game = GameState(cfg, silent=True)
        game.tick(5)
        mara = next(n for n in game.npcs if n["id"] == "mara")

        ctx = build_world_context(game, mara)
        self.assertIn("Current time: Day 1, 08:20 (shift: early)", ctx)
        self.assertIn("Your current activity: work", ctx)

    def test_deep_zero_shifts_and_headless_gui_clock_render(self) -> None:
        import pygame
        from main_gui import GameGUI

        ep0_cfg = StoryLoader.load_chapter(
            "data.modules.deep_zero.chapters.ep0_arrival.config", raise_on_error=True
        )
        assert ep0_cfg is not None
        game = GameState(ep0_cfg, silent=True)
        self.assertEqual(game.clock.hhmm, "08:00")
        self.assertEqual(game.clock.shift, "early")
        self.assertEqual(game.player_rank, "chief_scientist")
        self.assertEqual(game.player_shift, "early")

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            gui = GameGUI()
            try:
                gui.game = game
                gui.draw()
                snap = gui.game.get_snapshot()
                self.assertEqual(snap["clock"]["hhmm"], "08:00")
                self.assertEqual(snap["clock"]["shift"], "early")
            finally:
                pygame.quit()

    def test_direct_ask_about_topic_and_show_item_in_both_parsers(self) -> None:
        from engine.parser.spacy_parser import SpacyParser

        cfg = validate_game_config(
            {
                "meta": {"title": "Ask/Show Test", "start_room": "hub", "module": "ask_show_test"},
                "rooms": {"hub": {"id": "hub", "name": "Hub", "desc": "Zentrale.", "exits": {}}},
                "objects": {
                    "keycard": {
                        "id": "keycard",
                        "name": "Keycard",
                        "aliases": ["karte", "schlüsselkarte"],
                        "type": "item",
                        "location": "inventory",
                        "weight": 0.1,
                    }
                },
                "npcs": [
                    {
                        "id": "mara",
                        "name": "Mara",
                        "desc": "Laborantin.",
                        "location": "hub",
                        "initial_state": "normal",
                        "states": {
                            "normal": {
                                "dialogue": {
                                    "begruessung": "Hallo!",
                                    "key_hint": {
                                        "label": "Schlüssel",
                                        "hidden": True,
                                        "keywords": ["schlüssel", "key", "keycard"],
                                        "text": "Der Schlüssel liegt im Tresor.",
                                        "effects": [{"type": "learn", "fact": "asked_about_key"}],
                                    },
                                    "show_keycard": {
                                        "label": "Keycard",
                                        "hidden": True,
                                        "text": "Das ist die blaue Reaktorkarte!",
                                        "effects": [{"type": "learn", "fact": "showed_keycard"}],
                                    },
                                }
                            }
                        },
                    }
                ],
                "events": [],
                "narrative_matrix": [],
                "combinations": [],
                "quests": {},
            }
        )

        # 1. RuleBasedParser: "frage mara nach schlüssel"
        game1 = GameState(cfg, silent=False)
        rb = RuleBasedParser(game1)
        rb.parse("frage mara nach schlüssel")
        self.assertTrue(game1.dialogue_active)
        self.assertIn("asked_about_key", game1.knowledge)
        self.assertTrue(any("Tresor" in log["text"] for log in game1.logs))

        # 2. SpacyParser: "ask mara about schlüssel" + "zeige keycard an mara"
        game2 = GameState(cfg, silent=False)
        sp = SpacyParser(game2)
        sp.parse("ask mara about schlüssel")
        self.assertIn("asked_about_key", game2.knowledge)

        game2.dialogue_system.end_dialogue()
        sp.parse("zeige keycard an mara")
        self.assertIn("showed_keycard", game2.knowledge)
        self.assertEqual(game2.objects["keycard"]["location"], "inventory")


if __name__ == "__main__":
    unittest.main()
