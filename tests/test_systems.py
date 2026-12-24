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

        # Tick 2: Bewegung wird ausgeführt -> Drohne hat Raum verlassen
        self.ai.process_all_npcs(minutes=1)
        self.assertNotEqual(drone["location"], "test_chamber")

    def test_pathfinder_respects_connecting_door_from_adjacent_room(self) -> None:
        # Pfad von briefing_anteroom nach central_hub
        # Die Vorraum-Tür befindet sich physikalisch in central_hub mit linked_exit west
        self.game.objects["anteroom_door"]["is_open"] = False
        path_blocked = self.game.pathfinder.find_path("briefing_anteroom", "central_hub")
        self.assertIsNone(path_blocked)

        self.game.objects["anteroom_door"]["is_open"] = True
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
        self.game.tick(1)  # Ankunft in dialogue_lab -> stay_until = game.time + 5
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

        # 1. t=0..2: shift_work -> dialogue_lab
        self.game.tick(1)
        self.game.tick(1)
        self.assertEqual(guard["location"], "dialogue_lab")

        # 2. t=5..11: mandatory briefing überstimmt auch Lärm (reaktive KI)
        self.game.time = 5
        guard.setdefault("memory", {})["last_noise_loc"] = "lower_deck"
        self.game.tick(1)
        self.game.tick(2)
        self.assertEqual(guard["location"], "briefing_anteroom")

        # 3. Während mandatory: Override (Alarm) hat höhere Priorität als mandatory
        self.game.add_knowledge("alarm_vault")
        self.game.tick(1)
        self.game.tick(2)
        self.assertEqual(guard["location"], "test_chamber")

        # 4. Spieler-Order (active_order) schlägt auch aktiven Override
        guard["active_order"] = {"type": "move", "target": "central_hub"}
        self.ai.move_npc(guard["id"], "central_hub")
        self.game.tick(1)
        self.assertEqual(guard["location"], "central_hub")

        # 5. Order & Alarm & Briefing beendet, night_shift aktiv -> automatische Rückkehr zu night_rest
        guard["active_order"] = None
        self.game.knowledge.discard("alarm_vault")
        self.game.time = 15
        self.game.add_knowledge("night_shift")
        self.game.tick(1)
        self.game.tick(1)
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

        # 3. AI-linked, but door is closed -> blocked
        game.add_knowledge("rusty_ai_linked")
        game.objects["north_door"]["is_open"] = False
        parser.parse("rusty, go north!")
        self.assertEqual(rusty["location"], "hub")
        self.assertTrue(any("versperrt" in log["text"] for log in game.logs))

        # 4. Door open -> Rusty moves north, player stays in hub, event triggers on update
        game.objects["north_door"]["is_open"] = True
        parser.parse("rusty, go north!")
        self.assertEqual(rusty["location"], "north_lab")
        self.assertEqual(game.location, "hub")
        game.tick(1)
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
        game.tick(2)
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
        self.assertEqual(rusty["location"], "north_lab")

        # Explicit verb syntax and unpunctuated syntax
        parser.parse("w")
        parser.parse("befiehl rusty geh nach süden")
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
        self.assertEqual(rusty["location"], "north_lab")
        self.assertEqual(game.location, "hub")

        spacy_parser.parse("n")
        spacy_parser.parse("rusty: follow me.")
        self.assertEqual(rusty.get("active_order"), {"type": "follow", "target": "player"})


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


class TestNarrativeTrees(unittest.TestCase):
    def _build_tree_config(self, **overrides: Any) -> dict[str, Any]:
        cfg: dict[str, Any] = {
            "meta": {"title": "Tree Test", "start_room": "room_a", "clock_start_minutes": 1110},
            "rooms": {
                "room_a": {"id": "room_a", "name": "Raum A", "desc": "A", "exits": {"ost": "room_b"}},
                "room_b": {"id": "room_b", "name": "Raum B", "desc": "B", "exits": {"west": "room_a"}},
            },
            "objects": {},
            "npcs": [
                {"id": "npc_1", "name": "Eins", "location": "room_b", "desc": "NPC 1"},
                {"id": "npc_2", "name": "Zwei", "location": "room_a", "desc": "NPC 2"},
            ],
            "combinations": [],
            "narrative_matrix": [],
            "events": [],
            "quests": {},
            "narrative_trees": {},
        }
        cfg.update(overrides)
        return validate_game_config(cfg)

    def test_exclusive_branches_priority_on_enter_and_terminal(self) -> None:
        cfg = self._build_tree_config(
            narrative_trees={
                "main_tree": {
                    "title": "Hauptbaum",
                    "start_node": "start",
                    "auto_start": True,
                    "nodes": {
                        "start": {
                            "branches": [
                                {
                                    "id": "high_prio",
                                    "priority": 100,
                                    "to": "win_node",
                                    "condition": {"type": "knowledge", "value": "go"},
                                    "effects": [{"type": "learn", "fact": "chose_high"}],
                                },
                                {
                                    "id": "low_prio",
                                    "priority": 10,
                                    "to": "lose_node",
                                    "condition": {"type": "knowledge", "value": "go"},
                                    "effects": [{"type": "learn", "fact": "chose_low"}],
                                },
                            ],
                        },
                        "win_node": {
                            "terminal": True,
                            "outcome": "high_win",
                            "on_enter": {"effects": [{"type": "learn", "fact": "entered_win"}]},
                        },
                        "lose_node": {"terminal": True, "outcome": "low_lose"},
                    },
                }
            }
        )
        game = GameState(cfg, silent=True)
        self.assertEqual(game.trees.states["main_tree"]["active_node"], "start")
        game.knowledge.add("go")
        game.tick(1)
        state = game.trees.states["main_tree"]
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["active_node"], "win_node")
        self.assertEqual(state["outcome"], "high_win")
        self.assertEqual(state["choices"], ["high_prio"])
        self.assertIn("chose_high", game.knowledge)
        self.assertIn("entered_win", game.knowledge)
        self.assertNotIn("chose_low", game.knowledge)

    def test_dependency_ordered_fixpoint_evaluation_in_same_tick(self) -> None:
        cfg = self._build_tree_config(
            narrative_trees={
                # Intentionally listed before base_tree to verify topological sorting
                "dependent_tree": {
                    "start_node": "wait",
                    "depends_on": ["base_tree"],
                    "nodes": {
                        "wait": {
                            "branches": [
                                {
                                    "id": "react",
                                    "to": "done",
                                    "condition": {
                                        "type": "tree_state",
                                        "tree": "base_tree",
                                        "visited_branch": "advance",
                                    },
                                    "effects": [{"type": "learn", "fact": "dependent_reacted"}],
                                }
                            ]
                        },
                        "done": {"terminal": True, "outcome": "reacted"},
                    },
                },
                "base_tree": {
                    "start_node": "init",
                    "nodes": {
                        "init": {
                            "branches": [
                                {
                                    "id": "advance",
                                    "to": "finished",
                                    "condition": {"type": "knowledge", "value": "trigger_base"},
                                }
                            ]
                        },
                        "finished": {"terminal": True, "outcome": "base_done"},
                    },
                },
            }
        )
        game = GameState(cfg, silent=True)
        game.knowledge.add("trigger_base")
        game.tick(1)
        self.assertEqual(game.trees.states["base_tree"]["status"], "completed")
        self.assertEqual(game.trees.states["dependent_tree"]["status"], "completed")
        self.assertIn("dependent_reacted", game.knowledge)

    def test_exclusive_with_and_tree_effects(self) -> None:
        cfg = self._build_tree_config(
            narrative_trees={
                "tree_a": {
                    "start_node": "a1",
                    "auto_start": True,
                    "exclusive_with": ["tree_b"],
                    "nodes": {
                        "a1": {
                            "branches": [
                                {
                                    "id": "jump_b",
                                    "to": "a2",
                                    "condition": {"type": "knowledge", "value": "start_b"},
                                    "effects": [{"type": "tree_start", "tree": "tree_b"}],
                                }
                            ]
                        },
                        "a2": {"branches": []},
                    },
                },
                "tree_b": {
                    "start_node": "b1",
                    "auto_start": False,
                    "nodes": {
                        "b1": {
                            "branches": [
                                {
                                    "id": "to_b2",
                                    "to": "b2",
                                    "condition": {"type": "knowledge", "value": "never"},
                                }
                            ]
                        },
                        "b2": {"terminal": True},
                    },
                },
            }
        )
        game = GameState(cfg, silent=True)
        self.assertEqual(game.trees.states["tree_a"]["status"], "active")
        self.assertEqual(game.trees.states["tree_b"]["status"], "inactive")
        game.knowledge.add("start_b")
        game.tick(1)
        self.assertEqual(game.trees.states["tree_a"]["status"], "cancelled")
        self.assertEqual(game.trees.states["tree_b"]["status"], "active")

        game.effects.process({"type": "tree_jump", "tree": "tree_b", "node": "b2"})
        self.assertEqual(game.trees.states["tree_b"]["status"], "completed")

        game.effects.process({"type": "tree_start", "tree": "tree_b"})  # already completed -> no-op
        game.effects.process({"type": "tree_cancel", "tree": "tree_b"})  # already completed -> no-op

    def test_new_conditions_time_of_day_time_in_node_and_npc_proximity(self) -> None:
        cfg = self._build_tree_config(
            narrative_trees={
                "timer_tree": {
                    "start_node": "waiting",
                    "nodes": {
                        "waiting": {
                            "branches": [
                                {
                                    "id": "timeout",
                                    "to": "timed_out",
                                    "condition": {"type": "time_in_node", "op": ">=", "value": 5},
                                }
                            ]
                        },
                        "timed_out": {"terminal": True, "outcome": "expired"},
                    },
                }
            }
        )
        # clock_start_minutes = 1110 -> 18:30 (dark/evening)
        game = GameState(cfg, silent=True)
        ev = game.events
        self.assertTrue(ev.evaluate_condition({"type": "time_of_day", "phase": "dark"}))
        self.assertTrue(ev.evaluate_condition({"type": "time_of_day", "phase": "evening"}))
        self.assertFalse(ev.evaluate_condition({"type": "time_of_day", "phase": "morning"}))
        # Midnight wrap-around: 23:00 to 02:00
        self.assertFalse(ev.evaluate_condition({"type": "time_of_day", "from": "23:00", "to": "02:00"}))
        game.tick(300)  # 18:30 + 5h = 23:30
        self.assertTrue(ev.evaluate_condition({"type": "time_of_day", "from": "23:00", "to": "02:00"}))
        self.assertTrue(ev.evaluate_condition({"type": "time_of_day", "phase": "night"}))

        # time_in_node triggered during ticks
        self.assertEqual(game.trees.states["timer_tree"]["status"], "completed")
        self.assertEqual(game.trees.states["timer_tree"]["outcome"], "expired")

        # npc_with_player & npcs_together
        game.location = "room_a"
        game.npcs[0]["location"] = "room_b"
        game.npcs[1]["location"] = "room_a"
        self.assertTrue(ev.evaluate_condition({"type": "npc_with_player", "npc": "npc_2"}))
        self.assertFalse(ev.evaluate_condition({"type": "npc_with_player", "npc": "npc_1"}))
        self.assertFalse(ev.evaluate_condition({"type": "npcs_together", "npcs": ["npc_1", "npc_2"]}))
        game.npcs[0]["location"] = "room_a"
        self.assertTrue(ev.evaluate_condition({"type": "npcs_together", "npcs": ["npc_1", "npc_2"]}))

    def test_static_narrative_tree_validator_and_mermaid_export(self) -> None:
        from engine.analysis import (
            export_narrative_trees_mermaid,
            validate_narrative_trees,
        )

        # 1. Unreachable node + non-terminal dead-end
        cfg_dead = self._build_tree_config(
            narrative_trees={
                "t_dead": {
                    "title": "Dead End Tree",
                    "start_node": "n0",
                    "nodes": {
                        "n0": {"branches": []},  # non-terminal dead-end
                        "orphan": {"terminal": True},  # unreachable
                    },
                }
            }
        )
        issues_dead = validate_narrative_trees(cfg_dead)
        self.assertTrue(any("Sackgasse" in msg for msg in issues_dead))
        self.assertTrue(any("Unerreichbare Knoten" in msg for msg in issues_dead))

        # 2. Circular dependency between trees
        cfg_cycle = self._build_tree_config(
            narrative_trees={
                "t1": {
                    "start_node": "s1",
                    "depends_on": ["t2"],
                    "nodes": {"s1": {"terminal": True}},
                },
                "t2": {
                    "start_node": "s2",
                    "depends_on": ["t1"],
                    "nodes": {"s2": {"terminal": True}},
                },
            }
        )
        issues_cycle = validate_narrative_trees(cfg_cycle)
        self.assertTrue(any("Zirkuläre Baum-Abhängigkeit" in msg for msg in issues_cycle))

        # 3. Invalid tree_state reference in another section
        cfg_bad_ref = self._build_tree_config(
            narrative_trees={
                "t_ref": {
                    "start_node": "s",
                    "nodes": {
                        "s": {"branches": [{"id": "b_ok", "to": "e"}]},
                        "e": {"terminal": True, "outcome": "ok"},
                    },
                }
            },
            events=[
                {
                    "id": "ev_bad",
                    "trigger": "condition",
                    "condition": {
                        "type": "tree_state",
                        "tree": "t_ref",
                        "node": "nonexistent_node",
                    },
                }
            ],
        )
        issues_ref = validate_narrative_trees(cfg_bad_ref)
        self.assertTrue(any("unbekannten Knoten 'nonexistent_node'" in msg for msg in issues_ref))

        # 4. Producer/Consumer exclusivity deadlock across sibling branches
        cfg_excl = self._build_tree_config(
            narrative_trees={
                "t_excl": {
                    "start_node": "root",
                    "nodes": {
                        "root": {
                            "branches": [
                                {
                                    "id": "path_a",
                                    "to": "node_a",
                                    "effects": [{"type": "learn", "fact": "only_in_a"}],
                                },
                                {"id": "path_b", "to": "node_b"},
                            ]
                        },
                        "node_a": {"terminal": True},
                        "node_b": {
                            "branches": [
                                {
                                    "id": "impossible",
                                    "to": "node_a",
                                    "condition": {"type": "knowledge", "value": "only_in_a"},
                                }
                            ]
                        },
                    },
                }
            }
        )
        issues_excl = validate_narrative_trees(cfg_excl)
        self.assertTrue(any("exklusiven Alternativzweig" in msg for msg in issues_excl))

        # 5. Mermaid export on clean tree
        mermaid = export_narrative_trees_mermaid(cfg_cycle)
        self.assertIn("flowchart TD", mermaid)
        self.assertIn("depends_on", mermaid)


class TestModuleChapterGraphValidation(unittest.TestCase):
    @staticmethod
    def _chapter(
        name: str,
        *,
        events: list[dict[str, Any]] | None = None,
        narrative_trees: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "meta": {"name": name},
            "events": events or [],
            "narrative_matrix": [],
            "combinations": [],
            "npcs": [],
            "narrative_trees": narrative_trees or {},
        }

    def test_linear_and_branching_optional_chapters_pass(self) -> None:
        from engine.analysis import validate_module_chapter_graph

        # 1. Linear campaign: ep1 -> ep2 -> ep3
        linear = {
            "ep1": self._chapter(
                "Ep1",
                events=[{"id": "go_2", "effects": [{"type": "load_chapter", "chapter": "ep2"}]}],
            ),
            "ep2": self._chapter(
                "Ep2",
                events=[{"id": "go_3", "effects": [{"type": "load_chapter", "chapter": "ep3"}]}],
            ),
            "ep3": self._chapter("Ep3"),
        }
        self.assertEqual(validate_module_chapter_graph("ep1", linear), [])

        # 2. Branching campaign with optional side chapter & multiple endings
        branching = {
            "ep1": self._chapter(
                "Ep1",
                narrative_trees={
                    "arc": {
                        "start_node": "start",
                        "nodes": {
                            "start": {
                                "branches": [
                                    {
                                        "id": "take_side",
                                        "to": "done",
                                        "effects": [{"type": "load_chapter", "chapter": "ep1_side"}],
                                    },
                                    {
                                        "id": "skip_side",
                                        "to": "done",
                                        "effects": [{"type": "load_chapter", "chapter": "ep2"}],
                                    },
                                ]
                            },
                            "done": {"terminal": True},
                        },
                    }
                },
            ),
            "ep1_side": self._chapter(
                "Ep1 Side",
                events=[{"id": "side_to_2", "effects": [{"type": "load_chapter", "chapter": "ep2"}]}],
            ),
            "ep2": self._chapter(
                "Ep2",
                events=[
                    {"id": "good", "effects": [{"type": "load_chapter", "chapter": "ep3_good"}]},
                    {"id": "bad", "effects": [{"type": "load_chapter", "chapter": "ep3_bad"}]},
                ],
            ),
            "ep3_good": self._chapter("Good Ending"),
            "ep3_bad": self._chapter("Bad Ending"),
        }
        self.assertEqual(validate_module_chapter_graph("ep1", branching), [])

    def test_unregistered_target_and_unreachable_chapter_fail(self) -> None:
        from engine.analysis import validate_module_chapter_graph

        chapters = {
            "ep1": self._chapter(
                "Ep1",
                events=[{"id": "bad_jump", "effects": [{"type": "load_chapter", "chapter": "missing_ep"}]}],
            ),
            "ep_orphan": self._chapter("Orphan"),
        }
        issues = validate_module_chapter_graph("ep1", chapters)
        self.assertTrue(any("missing_ep" in msg for msg in issues))
        self.assertTrue(any("ep_orphan" in msg and "nicht über load_chapter erreichbar" in msg for msg in issues))

    def test_cross_chapter_tree_state_validation(self) -> None:
        from engine.analysis import validate_module_chapter_graph

        ep1_tree = {
            "start_node": "s",
            "carry_over": True,
            "nodes": {
                "s": {"branches": [{"id": "b_save", "to": "saved"}]},
                "saved": {"terminal": True, "outcome": "ally_saved"},
            },
        }
        valid_chapters = {
            "ep1": self._chapter(
                "Ep1",
                narrative_trees={"ep1_arc": ep1_tree},
                events=[{"id": "next", "effects": [{"type": "load_chapter", "chapter": "ep2"}]}],
            ),
            "ep2": self._chapter(
                "Ep2",
                events=[
                    {
                        "id": "check_ep1",
                        "condition": {
                            "type": "tree_state",
                            "tree": "ep1_arc",
                            "visited_node": "saved",
                            "visited_branch": "b_save",
                            "outcome": "ally_saved",
                        },
                    }
                ],
            ),
        }
        self.assertEqual(validate_module_chapter_graph("ep1", valid_chapters), [])

        # Missing carry_over: True
        no_carry = {
            "ep1": self._chapter(
                "Ep1",
                narrative_trees={
                    "ep1_arc": {
                        "start_node": "s",
                        "carry_over": False,
                        "nodes": {
                            "s": {"branches": [{"id": "b_save", "to": "saved"}]},
                            "saved": {"terminal": True, "outcome": "ally_saved"},
                        },
                    }
                },
                events=[{"id": "next", "effects": [{"type": "load_chapter", "chapter": "ep2"}]}],
            ),
            "ep2": valid_chapters["ep2"],
        }
        issues_no_carry = validate_module_chapter_graph("ep1", no_carry)
        self.assertTrue(any("carry_over" in msg for msg in issues_no_carry))

        # Unknown tree and invalid outcome/branch/node
        bad_refs = {
            "ep1": valid_chapters["ep1"],
            "ep2": self._chapter(
                "Ep2",
                events=[
                    {"id": "c1", "condition": {"type": "tree_state", "tree": "unknown_tree"}},
                    {
                        "id": "c2",
                        "condition": {
                            "type": "tree_state",
                            "tree": "ep1_arc",
                            "node": "nope",
                            "visited_branch": "bad_br",
                            "outcome": "bad_out",
                        },
                    },
                ],
            ),
        }
        issues_bad_refs = validate_module_chapter_graph("ep1", bad_refs)
        self.assertTrue(any("unknown_tree" in msg for msg in issues_bad_refs))
        self.assertTrue(any("nope" in msg for msg in issues_bad_refs))
        self.assertTrue(any("bad_br" in msg for msg in issues_bad_refs))
        self.assertTrue(any("bad_out" in msg for msg in issues_bad_refs))

    def test_export_module_chapter_graph_mermaid(self) -> None:
        from engine.analysis import export_module_chapter_graph_mermaid

        chapters = {
            "ep1": self._chapter(
                "Arrival",
                events=[{"id": "go", "effects": [{"type": "load_chapter", "chapter": "ep2"}]}],
            ),
            "ep2": self._chapter("Finale"),
        }
        mermaid = export_module_chapter_graph_mermaid("ep1", chapters)
        self.assertIn("flowchart TD", mermaid)
        self.assertIn("Arrival (START)", mermaid)
        self.assertIn("Finale (END)", mermaid)
        self.assertIn("load_chapter", mermaid)


class AuditBugFixRegressionTests(unittest.TestCase):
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

    def test_deep_zero_ep2_to_ep3_does_not_collide_chapter_local_event_id(self) -> None:
        ep2 = StoryLoader.load_chapter(
            "data.modules.deep_zero.chapters.ep2_habitat_sector.config", raise_on_error=True
        )
        ep3 = StoryLoader.load_chapter(
            "data.modules.deep_zero.chapters.ep3_reactor_core.config", raise_on_error=True
        )
        assert ep2 is not None and ep3 is not None
        g2 = GameState(ep2, silent=True)
        g2.events.trigger_event_by_id("event_quest_start")
        g2.time = 105
        g2.events.update()
        xfer = g2.export_transfer_state()
        self.assertNotIn("event_quest_start", xfer["fired_common_event_ids"])
        self.assertIn("evt_global_ambience", xfer["fired_common_event_ids"])

        g3 = GameState(ep3, silent=True, transfer_state=xfer)
        ep3_qs = next(e for e in g3.events.events if e["id"] == "event_quest_start")
        ep3_amb = next(e for e in g3.events.events if e["id"] == "evt_global_ambience")
        self.assertFalse(ep3_qs.get("triggered"))
        self.assertTrue(ep3_amb.get("triggered"))
        self.assertTrue(g3.events.trigger_event_by_id("event_quest_start"))
        self.assertIn("ep3_quest_started", g3.knowledge)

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

    def test_quest_graph_validator_checks_trees_and_bad_stage(self) -> None:
        from engine.analysis import validate_quest_state_graph

        cfg = self._base_config()
        cfg["narrative_trees"] = {
            "t1": {
                "start_node": "n0",
                "nodes": {
                    "n0": {
                        "branches": [
                            {"to": "n1", "condition": {"type": "quest_state", "quest": "q1", "stage": 99}}
                        ]
                    },
                    "n1": {"terminal": True},
                },
            }
        }
        issues = validate_quest_state_graph(cfg)
        self.assertTrue(any("99" in msg for msg in issues))

        cfg_bad = self._base_config()
        cfg_bad["events"][0]["condition"] = {"type": "quest_state", "quest": "q1", "stage": "bad"}
        issues_bad = validate_quest_state_graph(cfg_bad)
        self.assertTrue(any("ungültige Stage" in msg for msg in issues_bad))

    def test_narrative_tree_jump_preserved_and_save_validation(self) -> None:
        cfg = self._base_config()
        cfg["narrative_trees"] = {
            "t1": {
                "start_node": "n0",
                "nodes": {
                    "n0": {
                        "branches": [
                            {
                                "id": "b0",
                                "to": "n1",
                                "effects": [{"type": "tree_jump", "tree": "t1", "node": "n2"}],
                            }
                        ]
                    },
                    "n1": {"terminal": True, "outcome": "wrong"},
                    "n2": {"terminal": True, "outcome": "jumped"},
                },
            }
        }
        game = GameState(cfg, silent=True)
        game.trees.update()
        self.assertEqual(game.trees.states["t1"]["active_node"], "n2")
        self.assertEqual(game.trees.states["t1"]["outcome"], "jumped")

        with self.assertRaises(ValueError):
            game.trees.validate_serialized(
                {"t1": {"status": "active", "active_node": "n0", "entered_at": True, "history": [], "choices": []}}
            )
        with self.assertRaises(ValueError):
            game.trees.validate_serialized(
                {"t1": {"status": "active", "active_node": "n0", "entered_at": 0, "history": ["ghost"], "choices": []}}
            )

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

    def test_test_lab_expanded_sandbox_end_to_end(self) -> None:
        from engine.parser.rule_based import RuleBasedParser
        from engine.ui.minimap import build_minimap_layout

        cfg = StoryLoader.load_chapter(
            "data.modules.test_lab.chapters.sandbox.config", raise_on_error=True
        )
        assert cfg is not None
        self.assertEqual(cfg["meta"].get("clock_start_minutes"), 600)

        # Symmetric exits and collision-free 3D minimap grid
        rooms = cfg["rooms"]
        opp = {
            "north": "south", "south": "north", "east": "west", "west": "east",
            "up": "down", "down": "up",
        }
        for rid, room in rooms.items():
            for direction, target in room.get("exits", {}).items():
                self.assertEqual(rooms[target]["exits"].get(opp[direction]), rid)
        layout = build_minimap_layout(
            {
                "rooms": {rid: {"name": r["name"], "exits": r.get("exits", {})} for rid, r in rooms.items()},
                "current_location": "central_hub",
                "start_room": "central_hub",
            }
        )
        coords = [(n["x"], n["y"], n["z"]) for n in layout["nodes"].values()]
        self.assertEqual(len(coords), len(set(coords)))

        game = GameState(cfg)
        parser = RuleBasedParser(game)
        self.assertEqual(game.trees.states["sandbox_diagnostic_tree"]["status"], "active")
        self.assertEqual(game.format_time_display(), "10:00")

        # Enter Zero-G bay, inspect crowbar weight_hint, break crate -> hidden_token drops
        parser.parse("gehe süden")
        self.assertEqual(game.location, "zero_g_bay")
        parser.parse("nimm auffangflasche")
        parser.parse("nimm brecheisen")
        parser.parse("wiege brecheisen")
        self.assertTrue(any("kopflastig" in e["text"] for e in game.logs))
        parser.parse("zerstöre versuchskiste mit brecheisen")
        self.assertEqual(game.objects["hidden_token"]["location"], "zero_g_bay")

        # Toggle Zero-G on, recapture floating liquid, take high_sensor without ladder, restore gravity
        parser.parse("benutze gravitationskonsole")
        self.assertEqual(game.get_room_gravity("zero_g_bay"), 0.0)
        self.assertTrue(game.objects["float_sample"].get("floating"))
        parser.parse("fange indikatorflüssigkeit mit auffangflasche")
        self.assertEqual(game.objects["float_sample"]["location"], "seal_flask")
        parser.parse("nimm deckensensor")
        self.assertEqual(game.objects["high_sensor"]["location"], "inventory")
        parser.parse("benutze gravitationskonsole")
        self.assertEqual(game.get_room_gravity("zero_g_bay"), 1.0)
        self.assertEqual(game.objects["float_sample"]["location"], "seal_flask")

        # Move to outdoor courtyard_deck, open+read sealed_dossier, play piano, take credits, hide -> tree completes
        parser.parse("gehe osten")
        self.assertEqual(game.location, "courtyard_deck")
        parser.parse("lies akte")
        self.assertTrue(any("verschlossen" in e["text"].lower() or "öffne" in e["text"].lower() for e in game.logs[-3:]))
        parser.parse("öffne akte")
        parser.parse("lies akte")
        self.assertTrue(any("omega" in e["text"].lower() for e in game.logs[-3:]))
        parser.parse("spiele feldklavier")
        self.assertTrue(any("Testmelodie" in e["text"] for e in game.logs[-3:]))
        parser.parse("nimm credits")
        parser.parse("verstecke hinter beobachtungsbank")
        self.assertEqual(game.hidden_in, "observation_bench")
        game.tick(1)
        self.assertEqual(game.trees.states["sandbox_diagnostic_tree"]["status"], "completed")
        self.assertEqual(game.trees.states["sandbox_diagnostic_tree"]["outcome"], "diagnostics_verified")
        parser.parse("raus")

        # Remote custom order & dialogue transaction + hidden keyword on Axiom
        parser.parse("axiom, bericht")
        self.assertIn("axiom_reported", game.knowledge)
        parser.parse("gehe westen")
        parser.parse("gehe norden")
        parser.parse("gehe osten")
        self.assertEqual(game.location, "dialogue_lab")
        axiom = next(n for n in game.npcs if n["id"] == "evaluator_droid")
        axiom["location"] = "dialogue_lab"
        from engine.handlers.dialogue import DialogueHandler

        DialogueHandler.talk(game, ["axiom"])
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "omega")
        self.assertIn("omega_unlocked", game.knowledge)
        DialogueHandler.step(game, "2")
        self.assertIn("axiom_paid_hint", game.knowledge)
        self.assertEqual(game.objects["test_credits"]["count"], 15)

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
        g = GameState(cfg, silent=True)
        # hide_container_tag omits [VERSCHLOSSEN] from room description
        initial_desc = g.render_room_desc("dock")
        self.assertIn("Ein ruhiger Pier mit Spind.", initial_desc)
        self.assertNotIn("[VERSCHLOSSEN]", initial_desc)
        self.assertEqual(g.get_room_img("dock"), "dock_clear")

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

    def test_acoustics_storm_damping_and_listen_tree_sounds(self) -> None:
        from engine.handlers.exploration import ExplorationHandler

        cfg = validate_game_config(
            {
                "meta": {"title": "AcoustTest", "start_room": "beach"},
                "rooms": {
                    "beach": {"id": "beach", "name": "Strand", "desc": "Sand.", "outdoor": True, "exits": {"north": "cliff"}},
                    "cliff": {"id": "cliff", "name": "Klippe", "desc": "Fels.", "outdoor": True, "exits": {"south": "beach"}},
                },
                "objects": {},
                "npcs": [],
                "narrative_trees": {
                    "noise_tree": {
                        "start_node": "active",
                        "auto_start": True,
                        "nodes": {
                            "active": {
                                "branches": [
                                    {
                                        "id": "cliff_clink",
                                        "to": "done",
                                        "origin_id": "cliff",
                                        "volume": 0.9,
                                        "sound_msg": "Metallisches Klirren dringt herüber.",
                                        "condition": {"type": "knowledge", "value": "stop_clink", "not": True},
                                    }
                                ],
                            },
                            "done": {"terminal": True},
                        },
                    }
                },
                "narrative_matrix": [],
                "events": [],
                "combinations": [],
                "quests": {},
            }
        )
        g = GameState(cfg, silent=False)
        clear_vol = g.acoustics._max_transmission("cliff", "beach")
        g.effects.process({"type": "set_weather", "value": "cyclone"})
        storm_vol = g.acoustics._max_transmission("cliff", "beach")
        self.assertLess(storm_vol, clear_vol)

        g.effects.process({"type": "set_weather", "value": "clear"})
        ExplorationHandler.listen(g, [])
        self.assertTrue(any("Metallisches Klirren" in e["text"] for e in g.logs))

    def test_ai_from_to_schedules_can_open_doors_and_incapacitated_guards(self) -> None:
        from engine.handlers.dialogue import DialogueHandler
        from engine.handlers.orders import OrderHandler

        cfg = validate_game_config(
            {
                "meta": {"title": "AITest", "start_room": "hall", "clock_start_minutes": 480},
                "rooms": {
                    "hall": {"id": "hall", "name": "Halle", "desc": "Halle {door_ab}.", "exits": {"east": "office"}},
                    "office": {"id": "office", "name": "Büro", "desc": "Büro.", "exits": {"west": "hall"}},
                },
                "objects": {
                    "door_ab": {
                        "id": "door_ab",
                        "name": "Bürotür",
                        "location": "hall",
                        "linked_exit": "east",
                        "type": "fixture",
                        "is_open": False,
                        "is_locked": False,
                        "desc": "Tür.",
                    }
                },
                "npcs": [
                    {
                        "id": "helper",
                        "name": "Helfer",
                        "location": "hall",
                        "behavior_id": "routine",
                        "can_open_doors": True,
                        "orders": {"enabled": True},
                        "schedule": [
                            {
                                "id": "late_shift",
                                "from": "09:00",
                                "to": "09:30",
                                "target": "office",
                                "mandatory": True,
                                "priority": 50,
                            }
                        ],
                        "dialogue": {"default": {"greeting": "Hallo.", "default": "Ja."}},
                    }
                ],
                "narrative_matrix": [],
                "events": [],
                "combinations": [],
                "quests": {},
            }
        )
        g = GameState(cfg, silent=True)
        helper = g.npcs[0]
        # Before 09:00, schedule stays inactive
        g.tick(10)
        self.assertEqual(helper["location"], "hall")
        # Jump to 09:05 -> tick 1 computes path, tick 2 opens unlocked door_ab and moves NPC
        g.time = 65
        g.tick(1)
        g.tick(1)
        self.assertTrue(g.objects["door_ab"].get("is_open"))
        self.assertEqual(helper["location"], "office")

        # Incapacitated NPC refuses talk and order
        g.location = "office"
        helper["incapacitated"] = True
        DialogueHandler.talk(g, ["helfer"])
        self.assertFalse(g.dialogue_active)
        OrderHandler.handle(g, ["helfer", "folge", "mir"])
        self.assertIsNone(helper.get("active_order"))

    def test_hooks_show_stepped_wait_umlauts_and_longest_keyword(self) -> None:
        from engine.handlers.dialogue import DialogueHandler

        cfg = validate_game_config(
            {
                "meta": {"title": "HookTest", "start_room": "study", "clock_start_minutes": 600},
                "vocabulary": StoryLoader._get_default_vocabulary(),
                "rooms": {"study": {"id": "study", "name": "Studio", "desc": "Ein Raum."}},
                "objects": {
                    "note": {
                        "id": "note",
                        "name": "Notiz",
                        "aliases": ["notiz", "zettel"],
                        "location": "inventory",
                        "weight": 0.1,
                        "desc": "Eine Notiz.",
                        "openable": True,
                        "is_open": False,
                        "read_text": "Geheimtext.",
                        "on_examine": {"type": "learn", "fact": "examined_note"},
                        "on_open": {"type": "learn", "fact": "opened_note"},
                        "on_read": {"type": "learn", "fact": "read_note"},
                    }
                },
                "npcs": [
                    {
                        "id": "claire",
                        "name": "Claire",
                        "aliases": ["claire"],
                        "location": "study",
                        "behavior_id": "idle",
                        "dialogue": {
                            "default": {
                                "greeting": "Hallo.",
                                "default": "Hm.",
                                "short_kw": {
                                    "label": "Kurz",
                                    "hidden": True,
                                    "keywords": ["straße", "perücke"],
                                    "text": "Kurze Antwort.",
                                    "effect": {"type": "learn", "fact": "hit_short"},
                                },
                                "long_kw": {
                                    "label": "Lang",
                                    "hidden": True,
                                    "keywords": ["hauptstraße"],
                                    "text": "Spezifische Antwort.",
                                    "effect": {"type": "learn", "fact": "hit_long"},
                                },
                                "show_note": {
                                    "label": "Notiz zeigen",
                                    "hidden": True,
                                    "show_item": "note",
                                    "keywords": ["notiz"],
                                    "text": "Claire liest deine Notiz aufmerksam.",
                                    "effect": {"type": "learn", "fact": "showed_note"},
                                },
                            }
                        },
                    }
                ],
                "narrative_matrix": [
                    {
                        "id": "midday_ping",
                        "trigger": "time",
                        "trigger_time": 12,
                        "title": "Mittagschlag",
                        "description": "Die Standuhr schlägt zwölf.",
                        "effects": {"type": "learn", "fact": "clock_struck"},
                    }
                ],
                "events": [],
                "combinations": [],
                "quests": {},
            }
        )
        g = GameState(cfg, silent=False)
        p = RuleBasedParser(g)

        p.parse("schaue notiz")
        p.parse("öffne notiz")
        p.parse("lies notiz")
        self.assertTrue({"examined_note", "opened_note", "read_note"}.issubset(g.knowledge))

        # zeige works via parser outside and inside dialogue
        p.parse("zeige notiz an claire")
        self.assertIn("showed_note", g.knowledge)

        # Umlaut normalization (ue/ss) + longest keyword match wins
        DialogueHandler.talk(g, ["claire"])
        DialogueHandler.step(g, "Hauptstrasse")
        self.assertIn("hit_long", g.knowledge)
        self.assertNotIn("hit_short", g.knowledge)
        DialogueHandler.step(g, "peruecke")
        self.assertIn("hit_short", g.knowledge)
        DialogueHandler.step(g, "tschüss")

        # Stepped warte bis HH:MM interrupts at 10:12 event
        p.parse("warte bis 10:30")
        self.assertIn("clock_struck", g.knowledge)
        self.assertEqual(g.time, 12)

    def test_freeform_dialogue_effect_leak_guard_llm_topic_router_and_notes(self) -> None:
        from engine.handlers.dialogue import DialogueHandler

        cfg = validate_game_config(
            {
                "meta": {"title": "FreeformTest", "start_room": "salon"},
                "settings": {"dialogue_mode": "freeform"},
                "use_llm_dialogue": True,
                "knowledge_notes": {
                    "claire_secret": "Claire hat ein Versteck unter dem Dielenbrett erwähnt.",
                },
                "rooms": {"salon": {"id": "salon", "name": "Salon", "desc": "Ein Salon."}},
                "objects": {
                    "coin": {
                        "id": "coin",
                        "name": "Münze",
                        "location": "inventory",
                        "weight": 0.1,
                        "desc": "Silbermünze.",
                    },
                    "clue_note": {
                        "id": "clue_note",
                        "name": "Geheimzettel",
                        "location": "void",
                        "weight": 0.1,
                        "desc": "Ein Zettel.",
                    },
                },
                "combinations": [
                    {
                        "id": "pay_claire",
                        "verb": "use",
                        "items": ["coin", "claire"],
                        "ingredients": {"coin": 1},
                        "message": "Du reichst Claire die Münze.",
                    }
                ],
                "npcs": [
                    {
                        "id": "claire",
                        "name": "Claire",
                        "aliases": ["claire"],
                        "location": "salon",
                        "behavior_id": "idle",
                        "dialogue": {
                            "default": {
                                "greeting": "Guten Tag.",
                                "default": "Dazu sage ich nichts weiter.",
                                "secret_clue": {
                                    "label": "Geheimnis unter den Dielen",
                                    "intent": "Ask Claire about anything hidden under the floorboards.",
                                    "keywords": ["dielenbrett"],
                                    "text": "Unter dem losen Brett liegt ein Zettel!",
                                    "effects": [
                                        {"type": "learn", "fact": "claire_secret"},
                                        {"type": "spawn_item", "item": "clue_note", "location": "inventory"},
                                    ],
                                },
                                "quiz_choice": {
                                    "label": "Strukturierte Verhörfrage",
                                    "always_visible": True,
                                    "text": "Du wählst die strukturierte Antwort.",
                                    "effect": {"type": "learn", "fact": "quiz_picked"},
                                },
                                "paid_favor": {
                                    "label": "Bestechen",
                                    "transaction": "pay_claire",
                                    "text": "Danke für die Münze.",
                                },
                            }
                        },
                    }
                ],
                "narrative_matrix": [],
                "events": [],
                "quests": {},
            }
        )
        g = GameState(cfg, silent=False)
        p = RuleBasedParser(g)
        claire = g.npcs[0]

        # 1. Effect-leak guard: untriggered secret_clue text MUST NOT leak into _known_facts_for_npc
        facts_before = g.dialogue_system._known_facts_for_npc(claire)
        self.assertFalse(any("Unter dem losen Brett" in f for f in facts_before))

        # 2. freeform hides normal options, keeps always_visible visible
        with patch("engine.systems.dialogue_system.LLMBridge.call", return_value="Guten Tag!"):
            DialogueHandler.talk(g, ["claire"])
        visible, _ = g.dialogue_system.get_visible_topics(claire)
        self.assertEqual([k for k, _ in visible], ["quiz_choice"])

        # 3. LLM topic router maps natural phrasing (no keyword match) -> fires effects!
        with patch("engine.systems.dialogue_system.LLMBridge.call", side_effect=["secret_clue", "Unter dem losen Brett liegt der Zettel!"]):
            DialogueHandler.step(g, "Haben Sie etwas unter dem Boden versteckt?")
        self.assertIn("claire_secret", g.knowledge)
        self.assertEqual(g.objects["clue_note"]["location"], "inventory")

        # 4. Transaction topics are NEVER triggered by the LLM router even if LLM outputs them
        with patch("engine.systems.dialogue_system.LLMBridge.call", side_effect=["paid_favor", "Dazu sage ich nichts."]):
            DialogueHandler.step(g, "Wollen wir über Geld reden?")
        self.assertEqual(g.objects["coin"]["location"], "inventory")

        # 5. notizen inside and outside dialogue
        DialogueHandler.step(g, "notizen")
        self.assertTrue(g.dialogue_active)
        self.assertTrue(any("Dielenbrett" in e["text"] for e in g.logs))
        with patch("engine.systems.dialogue_system.LLMBridge.call", return_value=None):
            DialogueHandler.step(g, "1")
            DialogueHandler.step(g, "tschüss")
        self.assertIn("quiz_picked", g.knowledge)
        p.parse("notizen")
        self.assertTrue(any("Geheimzettel" in e["text"] for e in g.logs))

    def test_observation_privacy_owner_caught_and_allow_condition(self) -> None:
        cfg = validate_game_config(
            {
                "meta": {"title": "PrivacyTest", "start_room": "office"},
                "vocabulary": StoryLoader._get_default_vocabulary(),
                "rooms": {
                    "office": {
                        "id": "office",
                        "name": "Büro",
                        "desc": "Ein Büro mit {door} und {safe}.",
                        "owner": "boss",
                        "private": True,
                        "on_owner_caught": {"type": "learn", "fact": "boss_angry"},
                        "on_witness_caught": {"type": "learn", "fact": "clerk_saw"},
                        "allow_when_observed_if": {"type": "knowledge", "value": "search_warrant"},
                        "exits": {"south": "hall"},
                    },
                    "hall": {"id": "hall", "name": "Flur", "desc": "Ein Flur.", "exits": {"north": "office"}},
                },
                "objects": {
                    "door": {
                        "id": "door",
                        "name": "Bürotür",
                        "aliases": ["tür", "tuer"],
                        "location": "office",
                        "linked_exit": "south",
                        "type": "fixture",
                        "is_open": False,
                        "is_locked": False,
                        "desc": "Tür.",
                    },
                    "safe": {
                        "id": "safe",
                        "name": "Tresor",
                        "aliases": ["tresor"],
                        "location": "office",
                        "type": "container",
                        "is_open": False,
                        "is_locked": False,
                        "desc": "Tresor.",
                    },
                    "cash": {
                        "id": "cash",
                        "name": "Geldschein",
                        "aliases": ["geldschein", "geld"],
                        "location": "safe",
                        "weight": 0.1,
                        "desc": "Bargeld.",
                    },
                    "apple": {
                        "id": "apple",
                        "name": "Apfel",
                        "aliases": ["apfel"],
                        "location": "office",
                        "private": False,
                        "weight": 0.2,
                        "desc": "Ein öffentlicher Apfel.",
                    },
                },
                "npcs": [
                    {
                        "id": "boss",
                        "name": "Boss",
                        "aliases": ["boss"],
                        "location": "office",
                        "behavior_id": "idle",
                        "dialogue": {
                            "default": {
                                "greeting": "Ja?",
                                "default": "Hm.",
                                "caught_stealing": {
                                    "text": "Hände weg von {target}!",
                                    "effect": {"type": "learn", "fact": "boss_confronted"},
                                },
                                "caught_snooping": {
                                    "text": "{target} bleibt geschlossen!",
                                },
                            }
                        },
                    },
                    {
                        "id": "clerk",
                        "name": "Bote",
                        "aliases": ["bote"],
                        "location": "hall",
                        "behavior_id": "idle",
                        "dialogue": {"default": {"greeting": "Tag.", "default": "..."}},
                    },
                ],
                "narrative_matrix": [],
                "events": [],
                "combinations": [],
                "quests": {},
            }
        )
        g = GameState(cfg, silent=False)
        p = RuleBasedParser(g)
        boss = next(n for n in g.npcs if n["id"] == "boss")
        clerk = next(n for n in g.npcs if n["id"] == "clerk")

        # Reserved keys never show up in regular unlocked topics
        self.assertEqual(g.dialogue_system.get_all_unlocked_topics(boss), [])

        # Door remains openable even when observed
        p.parse("öffne tür")
        self.assertTrue(g.objects["door"].get("is_open"))

        # Owner blocks open & triggers on_owner_caught + caught_snooping
        p.parse("öffne tresor")
        self.assertFalse(g.objects["safe"].get("is_open"))
        self.assertIn("boss_angry", g.knowledge)
        self.assertTrue(any("bleibt geschlossen" in e["text"] for e in g.logs))

        # take all grabs public apple while skipping private cash when observed
        g.objects["safe"]["is_open"] = True
        p.parse("nimm alles")
        self.assertEqual(g.objects["apple"]["location"], "inventory")
        self.assertEqual(g.objects["cash"]["location"], "safe")

        # Non-owner witness blocks & triggers on_witness_caught
        boss["location"] = "hall"
        clerk["location"] = "office"
        p.parse("nimm geldschein")
        self.assertEqual(g.objects["cash"]["location"], "safe")
        self.assertIn("clerk_saw", g.knowledge)

        # allow_when_observed_if overrides observation block cleanly
        g.add_knowledge("search_warrant")
        p.parse("nimm geldschein")
        self.assertEqual(g.objects["cash"]["location"], "inventory")

    def _make_letter_disambiguation_game(self) -> GameState:
        cfg = {
            "meta": {"title": "Letter Disambiguation Test", "start_room": "deck"},
            "settings": {"dialogue_mode": "freeform"},
            "rooms": {
                "deck": {
                    "id": "deck",
                    "name": "Deck",
                    "desc": "Das Deck.",
                    "exits": {},
                }
            },
            "objects": {
                "jerome_letter": {
                    "id": "jerome_letter",
                    "name": "Brief an Jérôme",
                    "aliases": ["brief", "empfehlungsschreiben", "umschlag"],
                    "location": "inventory",
                    "type": "item",
                    "desc": "Ein Brief.",
                },
                "lady_black_letters_1_3": {
                    "id": "lady_black_letters_1_3",
                    "name": "Briefe der 'Lady in Black'",
                    "aliases": ["briefe", "brief", "liebesbriefe"],
                    "location": "inventory",
                    "type": "item",
                    "desc": "Drei Briefe.",
                },
            },
            "npcs": [
                {
                    "id": "bob",
                    "name": "Bob",
                    "aliases": ["bob", "kapitän bob"],
                    "location": "deck",
                    "behavior_id": "idle",
                    "dialogue": {
                        "default": {
                            "greeting": "Hallo!",
                            "default": "Hm.",
                            "show_jerome_letter": {
                                "show_item": "jerome_letter",
                                "text": "Bob liest das Empfehlungsschreiben.",
                                "effect": {"type": "learn", "fact": "showed_jerome_letter"},
                            },
                            "show_lady_letters": {
                                "show_item": "lady_black_letters_1_3",
                                "text": "Bob wird blass beim Anblick der Briefe.",
                                "effect": {"type": "learn", "fact": "showed_lady_letters"},
                            },
                            "give_jerome_letter": {
                                "condition": {"type": "knowledge", "value": "received_jerome_letter"},
                                "text": "Bob nimmt das Empfehlungsschreiben.",
                                "effect": {"type": "learn", "fact": "gave_jerome_letter"},
                            },
                        }
                    },
                }
            ],
            "events": [],
            "quests": {},
            "combinations": [],
        }
        return GameState(cfg)

    def test_dialogue_show_and_give_disambiguation_with_separator_words(self) -> None:
        # 1. Exact & accent-insensitive disambiguation for "zeige brief" in dialogue
        for choice in ("Brief an Jérôme", "brief an jerome"):
            g = self._make_letter_disambiguation_game()
            bob = g.npcs[0]
            g.dialogue_system.start_dialogue(bob)
            self.assertTrue(g.dialogue_active)

            ActionDispatcher.dialogue_step(g, "zeige brief")
            self.assertIsNotNone(g.disambiguation)
            self.assertTrue(any("Meinst du:" in e["text"] for e in g.logs))
            self.assertFalse(any("Systemfehler" in e["text"] for e in g.logs))

            ActionDispatcher.dialogue_step(g, choice)
            self.assertIsNone(g.disambiguation)
            self.assertTrue(g.dialogue_active)
            self.assertIn("showed_jerome_letter", g.knowledge)

        # 2. Cancel disambiguation inside dialogue without leaving dialogue
        g_cancel = self._make_letter_disambiguation_game()
        g_cancel.dialogue_system.start_dialogue(g_cancel.npcs[0])
        ActionDispatcher.dialogue_step(g_cancel, "zeige brief")
        self.assertIsNotNone(g_cancel.disambiguation)
        ActionDispatcher.dialogue_step(g_cancel, "stop")
        self.assertIsNone(g_cancel.disambiguation)
        self.assertTrue(g_cancel.dialogue_active)

        # 3. Direct show commands with "an" / "der" inside item names
        g_direct = self._make_letter_disambiguation_game()
        g_direct.dialogue_system.start_dialogue(g_direct.npcs[0])
        ActionDispatcher.dialogue_step(g_direct, "zeige Brief an Jérôme")
        self.assertIsNone(g_direct.disambiguation)
        self.assertIn("showed_jerome_letter", g_direct.knowledge)
        ActionDispatcher.dialogue_step(g_direct, "zeige Briefe der 'Lady in Black'")
        self.assertIsNone(g_direct.disambiguation)
        self.assertIn("showed_lady_letters", g_direct.knowledge)

        # 4. Disambiguation for "gib brief" inside dialogue
        g_give = self._make_letter_disambiguation_game()
        g_give.dialogue_system.start_dialogue(g_give.npcs[0])
        ActionDispatcher.dialogue_step(g_give, "gib brief")
        self.assertIsNotNone(g_give.disambiguation)
        ActionDispatcher.dialogue_step(g_give, "brief an jerome")
        self.assertIsNone(g_give.disambiguation)
        self.assertTrue(g_give.dialogue_active)
        self.assertIn("gave_jerome_letter", g_give.knowledge)

        # 5. Outside dialogue: "zeige brief an bob" -> disambiguate to "Brief an Jérôme"
        g_out = self._make_letter_disambiguation_game()
        ActionDispatcher.dispatch(g_out, "show", ["brief", "an", "bob"])
        self.assertIsNotNone(g_out.disambiguation)
        ActionDispatcher.dispatch(g_out, "disambiguate", ["Brief an Jérôme"])
        self.assertIsNone(g_out.disambiguation)
        self.assertIn("showed_jerome_letter", g_out.knowledge)

    def test_maupiti_ep1_freeform_maguy_briefing_unlocks_marie_room(self) -> None:
        from engine.story_loader import StoryLoader

        phrases = [
            "Wie kann ich Ihnen helfen?",
            "Können Sie mir das Zimmer aufschließen?",
            "Kapitän Bob schickt mich wegen Marie",
        ]
        for phrase in phrases:
            cfg = StoryLoader.load_chapter(
                "data.modules.maupiti.chapters.ep1_disappearance.config",
                raise_on_error=True,
            )
            g = GameState(cfg)
            g.location = "saloon"
            maguy = next(n for n in g.npcs if n["id"] == "maguy")
            maguy["location"] = "saloon"
            g.quests.start_quest("ep1_investigation")
            self.assertTrue(g.objects["marie_door"]["is_locked"])

            g.dialogue_system.start_dialogue(maguy)
            ActionDispatcher.dialogue_step(g, phrase)
            self.assertIn("ep1_maguy_briefed", g.knowledge, f"Failed for phrase: {phrase!r}")
            self.assertEqual(g.quests.states["ep1_investigation"]["stage"], 1)
            self.assertFalse(g.objects["marie_door"]["is_locked"])
            self.assertTrue(g.objects["marie_door"]["is_open"])

            ActionDispatcher.dialogue_step(g, "tschüss")
            p = RuleBasedParser(g)
            p.parse("gehe no")
            self.assertEqual(g.location, "marie_room")

    def test_disambiguation_strips_repeated_verb(self) -> None:
        g = self._make_letter_disambiguation_game()
        g.dialogue_system.start_dialogue(g.npcs[0])
        ActionDispatcher.dialogue_step(g, "zeige brief")
        self.assertIsNotNone(g.disambiguation)

        ActionDispatcher.dialogue_step(g, "zeige Brief an Jérôme")
        self.assertIsNone(g.disambiguation)
        self.assertTrue(g.dialogue_active)
        self.assertIn("showed_jerome_letter", g.knowledge)

    def test_maupiti_ep1_unshadowed_keywords_and_dative(self) -> None:
        from engine.story_loader import StoryLoader

        cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1_disappearance.config",
            raise_on_error=True,
        )
        g = GameState(cfg)
        g.add_knowledge("ep1_maguy_briefed")
        g.add_knowledge("ep1_bob_told_disappearance")
        g.add_knowledge("ep1_chris_heard_bob_anita")
        # Give enough dollars so bob.bribe condition is active
        g.objects["dollars"]["location"] = "inventory"
        g.objects["dollars"]["count"] = 50

        bob = next(n for n in g.npcs if n["id"] == "bob")
        sue = next(n for n in g.npcs if n["id"] == "sue")
        chris = next(n for n in g.npcs if n["id"] == "chris")
        maguy = next(n for n in g.npcs if n["id"] == "maguy")

        # bob + "lösegeld" -> hidden_extortion_letter, NOT bribe
        bob["location"] = g.location
        g.dialogue_system.start_dialogue(bob)
        ActionDispatcher.dialogue_step(g, "Was stand beim Lösegeld?")
        self.assertNotIn("ep1_bribed_bob", g.knowledge)
        self.assertTrue(any("stillhalten und zahlen" in e["text"] for e in g.logs))
        ActionDispatcher.dialogue_step(g, "tschüss")

        # bob + "anita" -> hidden_anita (not shadowed by contradict_anita_visit)
        g.logs.clear()
        g.dialogue_system.start_dialogue(bob)
        ActionDispatcher.dialogue_step(g, "Was wissen Sie über Anita?")
        self.assertNotIn("ep1_bob_contradicted_anita", g.knowledge)
        self.assertTrue(any("eigensinnig" in e["text"] or "Anita" in e["text"] for e in g.logs))
        ActionDispatcher.dialogue_step(g, "tschüss")

        # sue + "kapitän bob" -> hidden_bob (not shadowed by marie_yesterday)
        sue["location"] = g.location
        g.logs.clear()
        g.dialogue_system.start_dialogue(sue)
        ActionDispatcher.dialogue_step(g, "Was halten Sie von Kapitän Bob?")
        self.assertNotIn("ep1_sue_bob_argument", g.knowledge)
        self.assertTrue(any("besitzergreifend" in e["text"] for e in g.logs))
        ActionDispatcher.dialogue_step(g, "tschüss")

        # chris + "laderaum" -> hidden_bamboo (not shadowed by bruce_behavior)
        chris["location"] = g.location
        g.logs.clear()
        g.dialogue_system.start_dialogue(chris)
        ActionDispatcher.dialogue_step(g, "Was ist mit dem Laderaum?")
        self.assertNotIn("ep1_chris_bruce_nervous", g.knowledge)
        self.assertTrue(any("Luke" in e["text"] for e in g.logs))
        ActionDispatcher.dialogue_step(g, "tschüss")

        # maguy + "verschlossenen zimmer" (dative) -> lucie
        maguy["location"] = g.location
        g.dialogue_system.start_dialogue(maguy)
        ActionDispatcher.dialogue_step(g, "Wer wohnt in dem verschlossenen Zimmer?")
        self.assertIn("ep1_knows_lucie_left", g.knowledge)
        ActionDispatcher.dialogue_step(g, "tschüss")

    def test_maupiti_ep1_roy_concealed_name_during_breakin(self) -> None:
        from engine.story_loader import StoryLoader

        cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1_disappearance.config",
            raise_on_error=True,
        )
        g = GameState(cfg)
        roy = next(n for n in g.npcs if n["id"] == "roy")
        g.location = "marie_room"
        roy["location"] = "saloon"

        # Approaching without being identified -> masked name
        g.add_knowledge("ep1_roy_approaching")
        self.assertEqual(g.ai.get_display_name(roy), "Eine dunkle Gestalt")
        g.logs.clear()
        g.ai._broadcast_movement(roy, "saloon", "marie_room")
        self.assertTrue(any("Eine dunkle Gestalt betritt den Bereich" in e["text"] for e in g.logs))
        self.assertFalse(any("Roy betritt den Bereich" in e["text"] for e in g.logs))

        # Hidden-spot look also masks Roy
        g.hidden_in = "marie_bed"
        roy["location"] = "marie_room"
        g.logs.clear()
        ExplorationHandler.look(g, [])
        self.assertTrue(any("Eine dunkle Gestalt" in e["text"] for e in g.logs))
        self.assertFalse(any("Roy" in e["text"] for e in g.logs))
        g.hidden_in = None

        # Fleeing after break-in without identification -> still masked
        g.add_knowledge("ep1_roy_breakin_done")
        self.assertEqual(g.ai.get_display_name(roy), "Eine dunkle Gestalt")

        # Once arrived at pier -> normal name restored
        roy["location"] = "pier"
        self.assertEqual(g.ai.get_display_name(roy), "Roy")

        # Once identified -> normal name even in marie_room
        roy["location"] = "marie_room"
        g.add_knowledge("ep1_roy_identified")
        self.assertEqual(g.ai.get_display_name(roy), "Roy")

    def test_hide_reflexive_pronoun_and_exit_synonyms(self) -> None:
        from engine.story_loader import StoryLoader

        cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1_disappearance.config",
            raise_on_error=True,
        )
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

    def test_maupiti_ep1_bob_accepts_follow_order_in_dialogue(self) -> None:
        from engine.story_loader import StoryLoader

        cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1_disappearance.config",
            raise_on_error=True,
        )
        g = GameState(cfg)
        bob = next(n for n in g.npcs if n["id"] == "bob")
        bob["location"] = g.location
        g.add_knowledge("ep1_bob_contradicted")

        g.dialogue_system.start_dialogue(bob)
        ActionDispatcher.dialogue_step(g, "Komm mit, folge mir!")
        self.assertEqual(bob.get("active_order", {}).get("type"), "follow")


if __name__ == "__main__":
    unittest.main()
