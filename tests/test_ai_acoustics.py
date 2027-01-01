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


class AcousticsSystemTests(unittest.TestCase):
    game_config: dict[str, Any]
    ep0: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP1, raise_on_error=True)
        ep0 = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert config is not None and ep0 is not None
        cls.game_config = config
        cls.ep0 = ep0

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config))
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

    def test_listen_bare_and_with_glass(self) -> None:
        self.game = GameState(copy.deepcopy(self.ep0))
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

    def test_bare_listen_uses_muffled_msg_and_does_not_leak_listen_effects(self) -> None:
        cfg = copy.deepcopy(StoryLoader.load_chapter(EP0, raise_on_error=True))
        assert cfg is not None
        game = GameState(cfg)
        game.location = "central_hub"
        game.objects["soundproof_door"]["is_open"] = True
        game.objects["amplifying_glass"]["location"] = LOC_INVENTORY

        game.logs.clear()
        ExplorationHandler.listen(game, [])
        listen_msgs = [e["text"] for e in game.logs]
        self.assertTrue(
            any("Gedämpfte Stimmen" in msg for msg in listen_msgs),
            f"Erwartete gedämpfte Meldung, erhalten: {listen_msgs}",
        )
        self.assertFalse(any("Sabotage ist beschlossene Sache" in msg for msg in listen_msgs))
        self.assertNotIn("sabotage_plan_uncovered", game.knowledge)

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



class AISystemTests(unittest.TestCase):
    game_config: dict[str, Any]
    ep1: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        config = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert config is not None and ep1 is not None
        cls.game_config = config
        cls.ep1 = ep1

    def setUp(self) -> None:
        self.game = GameState(copy.deepcopy(self.game_config))
        self.parser = RuleBasedParser(self.game)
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

    def test_idle_npc_does_not_investigate_noise(self) -> None:
        game = GameState(self.ep1, silent=True)
        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        for _ in range(5):
            game.tick(1)
        self.assertEqual(sato["location"], "room_inner_corridor_north")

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

    def test_listen_does_not_duplicate_active_sound_event_lines(self) -> None:
        cfg = StoryLoader.load_chapter(EP0, raise_on_error=True)
        assert cfg is not None
        game = GameState(cfg, silent=False)
        game.logs.clear()
        RuleBasedParser(game).parse("lausche")
        matching = [
            entry["text"]
            for entry in game.get_logs()
            if "Aus Norden hörst du:" in entry["text"]
            and "Pulsieren hinter dem Tresor-Schott" in entry["text"]
        ]
        self.assertEqual(len(matching), 1)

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

    def test_stay_and_dismiss_do_not_reuse_follow_accept_msg(self) -> None:
        game = GameState(self._build_order_test_config(), silent=False)
        rusty = next(n for n in game.npcs if n["id"] == "rusty")
        game.set_npc_state(rusty, "repaired")
        game.add_knowledge("rusty_ai_linked")
        rusty["orders"]["accept_msg"] = "Ich folge dir auf Schritt und Tritt."
        parser = RuleBasedParser(game)

        game.logs.clear()
        parser.parse("rusty, bleib hier")
        self.assertEqual(rusty.get("active_order"), {"type": "stay"})
        self.assertFalse(any("Schritt und Tritt" in e["text"] for e in game.logs))

        game.logs.clear()
        parser.parse("rusty, weitermachen")
        self.assertIsNone(rusty.get("active_order"))
        self.assertFalse(any("Schritt und Tritt" in e["text"] for e in game.logs))

    def test_npc_door_prewarning_footsteps_portal_sight_and_save_hygiene(self) -> None:
        cfg = validate_game_config(
            {
                "meta": {"title": "StealthWarn", "start_room": "study"},
                "rooms": {
                    "study": {
                        "id": "study",
                        "name": "Arbeitszimmer",
                        "desc": "Ein Zimmer mit {study_door} und {study_window}.",
                        "exits": {"south": "hall"},
                        "acoustics": {"hall": 0.4},
                    },
                    "hall": {
                        "id": "hall",
                        "name": "Flur",
                        "desc": "Ein Flur.",
                        "exits": {"north": "study", "east": "garden", "west": "bunker"},
                        "acoustics": {"study": 0.4, "bunker": 0.0},
                    },
                    "garden": {
                        "id": "garden",
                        "name": "Garten",
                        "desc": "Ein heller Garten.",
                        "exits": {"west": "hall"},
                        "outdoor": True,
                    },
                    "bunker": {
                        "id": "bunker",
                        "name": "Schallbunker",
                        "desc": "Isoliert.",
                        "exits": {"east": "hall"},
                        "acoustics": {"hall": 0.0},
                    },
                },
                "objects": {
                    "study_door": {
                        "id": "study_door",
                        "name": "Zimmertür",
                        "location": "study",
                        "linked_exit": "south",
                        "type": "fixture",
                        "is_open": False,
                        "is_locked": False,
                        "desc": "Tür.",
                    },
                    "study_window": {
                        "id": "study_window",
                        "name": "Gartenfenster",
                        "location": "study",
                        "connects_to": "garden",
                        "two_way": True,
                        "type": "fixture",
                        "transparent": True,
                        "sight": "clear",
                        "passable": False,
                        "desc": "Klares Fenster.",
                    },
                    "study_bed": {
                        "id": "study_bed",
                        "name": "Bett",
                        "location": "study",
                        "type": "fixture",
                        "hiding_spot": True,
                        "desc": "Bett.",
                    },
                },
                "npcs": [
                    {
                        "id": "guard",
                        "name": "Wächter",
                        "location": "hall",
                        "behavior_id": "idle",
                        "can_open_doors": True,
                        "overrides": [
                            {
                                "id": "masked",
                                "condition": {"type": "knowledge", "value": "mask_guard"},
                                "target": "study",
                                "concealed_name": "Eine schattenhafte Gestalt",
                                "priority": 10,
                            }
                        ],
                        "dialogue": {"default": {"greeting": "Hm.", "default": "Hm."}},
                    }
                ],
                "narrative_matrix": [],
                "events": [],
                "combinations": [],
                "quests": {},
            }
        )
        g = GameState(cfg, silent=False)
        guard = g.npcs[0]

        # 1. 1-tick door-handle pre-warning when NPC enters player's room through closed unlocked door
        g.ai.move_npc("guard", "study")
        g.logs.clear()
        g.tick(1)
        self.assertEqual(guard["location"], "hall")
        self.assertFalse(g.objects["study_door"]["is_open"])
        self.assertEqual(guard.get("_door_prewarn_id"), "study_door")
        self.assertTrue(any("Klinke gedrückt" in e["text"] for e in g.logs))
        # Ephemeral prewarn keys are stripped from savegames
        saved = g.serialize_state()
        saved_guard = saved["npcs"][0]
        self.assertNotIn("_door_prewarn_id", saved_guard)
        self.assertNotIn("_approach_warn_sig", saved_guard)

        # Next tick: door opens and guard enters
        g.logs.clear()
        g.tick(1)
        self.assertTrue(g.objects["study_door"]["is_open"])
        self.assertEqual(guard["location"], "study")
        self.assertIsNone(guard.get("_door_prewarn_id"))

        # 2. Non-player destination rooms are NOT delayed by door pre-warning
        g.location = "bunker"
        g.objects["study_door"]["is_open"] = False
        guard["location"] = "hall"
        g.ai.move_npc("guard", "study")
        g.tick(1)
        self.assertTrue(g.objects["study_door"]["is_open"])
        self.assertEqual(guard["location"], "study")

        # 3. Proposal A: Footsteps when open door / adjacent audible room (path[0] == player_loc)
        g.location = "study"
        g.objects["study_door"]["is_open"] = True
        guard["location"] = "garden"
        g.hidden_in = "study_bed"  # hidden so sight doesn't suppress footsteps
        g.ai.move_npc("guard", "study")  # path: ["hall", "study"]
        g.logs.clear()
        g.tick(1)  # guard steps garden -> hall (now path == ["study"])
        self.assertEqual(guard["location"], "hall")
        self.assertTrue(any("näherkommende Schritte" in e["text"] for e in g.logs))
        # No footsteps when soundproofed
        g.hidden_in = None
        g.location = "bunker"
        guard["location"] = "garden"
        g.ai.move_npc("guard", "bunker")
        g.logs.clear()
        g.tick(1)  # garden -> hall
        self.assertEqual(guard["location"], "hall")
        self.assertFalse(any("näherkommende Schritte" in e["text"] for e in g.logs))

        # 4. Proposal B: Sight through clear_sight portal respects concealed_name & darkness
        g.location = "study"
        g.add_knowledge("mask_guard")
        guard["location"] = "garden"
        guard["path"] = ["hall", "study"]
        guard["target_location"] = "study"
        guard.pop("_approach_warn_sig", None)
        g.logs.clear()
        g.ai._warn_imminent_approach(guard)
        self.assertTrue(
            any("Durch Gartenfenster siehst du, wie sich Eine schattenhafte Gestalt nähert." in e["text"] for e in g.logs)
        )
        # Suppressed when adjacent room is dark
        g.rooms["garden"]["dark"] = True
        guard.pop("_approach_warn_sig", None)
        g.logs.clear()
        g.ai._warn_imminent_approach(guard)
        self.assertFalse(any("Gartenfenster" in e["text"] for e in g.logs))

    def test_wave1_concealed_name_resolution_npc_ambiguity_and_ai_recovery(self) -> None:
        from engine.action_dispatcher import ActionDispatcher
        from engine.handlers.orders import OrderHandler
        from engine.parser.rule_based import RuleBasedParser
        from engine.resolver import AmbiguityError, Resolver
        from engine.schema import validate_game_config
        from engine.story_loader import StoryLoader

        cfg = validate_game_config(
            {
                "meta": {"title": "Wave1 AI", "start_room": "hall", "module": "w1_ai"},
                "rooms": {
                    "hall": {
                        "id": "hall",
                        "name": "Halle",
                        "desc": "Halle.",
                        "exits": {"north": "locked_vault", "east": "study"},
                    },
                    "locked_vault": {
                        "id": "locked_vault",
                        "name": "Tresor",
                        "desc": "Tresor.",
                        "exits": {"south": "hall"},
                    },
                    "study": {
                        "id": "study",
                        "name": "Büro",
                        "desc": "Büro.",
                        "exits": {"west": "hall"},
                    },
                },
                "objects": {
                    "vault_door": {
                        "id": "vault_door",
                        "name": "Tresortür",
                        "desc": "Verschlossen.",
                        "location": "hall",
                        "linked_exit": "north",
                        "type": "fixture",
                        "is_open": False,
                        "is_locked": True,
                    }
                },
                "npcs": [
                    {
                        "id": "roy",
                        "name": "Roy",
                        "desc": "Matrose.",
                        "location": "hall",
                        "behavior_id": "idle",
                        "orders": {"enabled": True, "allowed": ["follow", "stay", "goto"]},
                        "overrides": [
                            {
                                "id": "mask_roy",
                                "condition": {"type": "knowledge", "value": "roy_masked"},
                                "target": "hall",
                                "priority": 50,
                                "concealed_name": "Eine dunkle Gestalt",
                            }
                        ],
                        "dialogue": {"default": {"greeting": "Wer da?"}},
                    },
                    {
                        "id": "bob_dead",
                        "name": "Bob",
                        "desc": "Bewusstlos.",
                        "location": "hall",
                        "alive": False,
                        "behavior_id": "idle",
                    },
                    {
                        "id": "bob_live",
                        "name": "Bob",
                        "desc": "Wach.",
                        "location": "hall",
                        "behavior_id": "idle",
                        "dialogue": {"default": {"greeting": "Hallo!"}},
                    },
                    {
                        "id": "guard_patrol",
                        "name": "Wache",
                        "desc": "Patrouille.",
                        "location": "hall",
                        "behavior_id": "guard",
                        "has_greeted": True,
                        "waypoints": ["hall", "locked_vault", "study"],
                    },
                ],
                "vocabulary": StoryLoader._get_default_vocabulary(),
            }
        )
        g = GameState(cfg, silent=False)
        p = RuleBasedParser(g)

        # 1. Concealed NPC matches concealed_name and refuses raw ATTR_NAME
        g.add_knowledge("roy_masked")
        p.parse("schaue Eine dunkle Gestalt")
        self.assertTrue(any("Matrose" in e["text"] for e in g.logs))
        g.logs.clear()
        from engine.strings import Texts

        p.parse("schaue Roy")
        self.assertTrue(
            any(Texts.RESOLVE_UNKNOWN.format(query="roy") in e["text"] for e in g.logs)
        )
        self.assertIsNotNone(OrderHandler._find_npc_globally(g, "Eine dunkle Gestalt"))
        self.assertIsNone(OrderHandler._find_npc_globally(g, "Roy"))
        p.parse("rede mit Eine dunkle Gestalt")
        self.assertTrue(g.dialogue_active)
        self.assertEqual(g.dialogue_partner["id"], "roy")  # type: ignore[index]
        g.dialogue_system.end_dialogue()

        # 2. find_mentioned_npc prefers active over dead NPC and raises AmbiguityError on two active NPCs
        picked_bob = Resolver.find_mentioned_npc(g, ["Bob"])
        self.assertIsNotNone(picked_bob)
        assert picked_bob is not None
        self.assertEqual(picked_bob["id"], "bob_live")
        g.npcs[1]["alive"] = True
        with self.assertRaises(AmbiguityError):
            Resolver.find_mentioned_npc(g, ["Bob"])

        # Darkness hides local non-remote NPCs in talk
        g.rooms["hall"]["dark"] = True
        g.logs.clear()
        ActionDispatcher.dispatch(g, "talk", ["Eine", "dunkle", "Gestalt"])
        self.assertFalse(g.dialogue_active)
        g.rooms["hall"]["dark"] = False

        # 3. Patrol skips unreachable locked_vault and reaches study
        guard = next(n for n in g.npcs if n["id"] == "guard_patrol")
        g.tick(1)
        self.assertEqual(guard.get("target_location"), "study")
        g.tick(1)
        self.assertEqual(guard["location"], "study")

        # 4. Blocked move order clears instead of turning into stay mid-route
        roy = next(n for n in g.npcs if n["id"] == "roy")
        roy["active_order"] = {"type": "move", "target": "locked_vault"}
        roy["path"] = []
        g.tick(1)
        self.assertIsNone(roy.get("active_order"))

        # 5. Unreachable override clears stale path; process_all_npcs halts on game_over
        roy["path"] = ["study"]
        roy["target_location"] = "study"
        roy["overrides"] = [
            {
                "id": "go_locked",
                "condition": {"type": "knowledge", "value": "roy_masked"},
                "target": "locked_vault",
                "priority": 90,
            }
        ]
        g.ai._apply_active_override(roy)
        self.assertEqual(roy["path"], [])
        self.assertIsNone(roy["target_location"])

        g.game_over = True
        guard["location"] = "hall"
        guard["path"] = ["study"]
        g.ai.process_all_npcs(1)
        self.assertEqual(guard["location"], "hall")


if __name__ == "__main__":
    unittest.main()
