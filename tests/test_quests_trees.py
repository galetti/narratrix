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

    def test_narrative_tree_save_load_rollback_and_chapter_transfer(self) -> None:
        ep1_cfg = validate_game_config(
            {
                "meta": {"title": "Ep1", "module": "tree_mod", "start_room": "r1"},
                "rooms": {"r1": {"id": "r1", "name": "R1", "desc": "R1"}},
                "objects": {},
                "npcs": [],
                "combinations": [],
                "narrative_matrix": [],
                "events": [],
                "quests": {},
                "narrative_trees": {
                    "ep1_choice": {
                        "start_node": "start",
                        "carry_over": True,
                        "nodes": {
                            "start": {
                                "branches": [
                                    {
                                        "id": "branch_a",
                                        "to": "end_a",
                                        "condition": {"type": "knowledge", "value": "pick_a"},
                                    }
                                ]
                            },
                            "end_a": {"terminal": True, "outcome": "a_chosen"},
                        },
                    }
                },
            }
        )
        game = GameState(ep1_cfg, silent=True)
        game.knowledge.add("pick_a")
        game.tick(1)
        saved = game.serialize_state()
        self.assertIn("trees", saved)
        self.assertEqual(saved["trees"]["ep1_choice"]["outcome"], "a_chosen")

        # Backward compatibility: save without 'trees' loads cleanly
        legacy_saved = copy.deepcopy(saved)
        legacy_saved.pop("trees", None)
        self.assertTrue(game.deserialize_state(legacy_saved))
        self.assertEqual(game.trees.states["ep1_choice"]["status"], "inactive")

        # Reload full save
        self.assertTrue(game.deserialize_state(saved))
        self.assertEqual(game.trees.states["ep1_choice"]["status"], "completed")

        # Rollback on invalid 'trees' payload
        broken_saved = copy.deepcopy(saved)
        broken_saved["trees"]["ep1_choice"]["active_node"] = "missing_node"
        self.assertFalse(game.deserialize_state(broken_saved))
        self.assertEqual(game.trees.states["ep1_choice"]["status"], "completed")

        # Chapter transfer preserves carry_over tree for tree_state checks in Ep2
        transfer = game.export_transfer_state()
        ep2_cfg = validate_game_config(
            {
                "meta": {"title": "Ep2", "module": "tree_mod", "start_room": "r2"},
                "rooms": {"r2": {"id": "r2", "name": "R2", "desc": "R2"}},
                "objects": {},
                "npcs": [],
                "combinations": [],
                "narrative_matrix": [],
                "events": [],
                "quests": {},
                "narrative_trees": {
                    "ep2_followup": {
                        "start_node": "init",
                        "nodes": {
                            "init": {
                                "branches": [
                                    {
                                        "id": "from_ep1",
                                        "to": "done",
                                        "condition": {
                                            "type": "tree_state",
                                            "tree": "ep1_choice",
                                            "visited_branch": "branch_a",
                                        },
                                    }
                                ]
                            },
                            "done": {"terminal": True, "outcome": "carried"},
                        },
                    }
                },
            }
        )
        game2 = GameState(ep2_cfg, silent=True, transfer_state=transfer)
        game2.tick(1)
        self.assertEqual(game2.trees.states["ep2_followup"]["outcome"], "carried")

    def test_narrative_tree_negative_schema_validation(self) -> None:
        base: dict[str, Any] = {
            "meta": {"title": "Bad Tree", "start_room": "r1"},
            "rooms": {"r1": {"id": "r1", "name": "R1", "desc": "R1"}},
            "objects": {},
            "npcs": [],
            "combinations": [],
            "narrative_matrix": [],
            "events": [],
            "quests": {},
            "narrative_trees": {
                "t1": {
                    "start_node": "n1",
                    "nodes": {"n1": {"branches": [{"id": "b1", "to": "n2"}]}, "n2": {"terminal": True}},
                }
            },
        }
        bad_start = copy.deepcopy(base)
        bad_start["narrative_trees"]["t1"]["start_node"] = "missing"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_start)

        bad_target = copy.deepcopy(base)
        bad_target["narrative_trees"]["t1"]["nodes"]["n1"]["branches"][0]["to"] = "nowhere"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_target)

        bad_dep = copy.deepcopy(base)
        bad_dep["narrative_trees"]["t1"]["depends_on"] = ["t1"]
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_dep)

        bad_phase = copy.deepcopy(base)
        bad_phase["narrative_trees"]["t1"]["nodes"]["n1"]["branches"][0]["condition"] = {
            "type": "time_of_day",
            "phase": "midnight_snack",
        }
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_phase)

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

    def test_auto_start_tree_on_enter_can_touch_clocks_and_passive_effects(self) -> None:
        cfg = self._chapter(
            "Start",
            narrative_trees={
                "intro_arc": {
                    "start_node": "entry",
                    "auto_start": True,
                    "nodes": {
                        "entry": {
                            "on_enter": {
                                "effects": [
                                    {"type": "clock_tick", "clock": "alert_clock", "delta": 1}
                                ]
                            },
                            "branches": [
                                {
                                    "id": "go_alert",
                                    "to": "done",
                                    "condition": {"type": "has_trait", "trait": "watchful"},
                                }
                            ],
                        },
                        "done": {"terminal": True, "outcome": "ok"},
                    },
                }
            },
        )
        cfg["meta"]["start_room"] = "start"
        cfg["rooms"] = {
            "start": {"id": "start", "name": "Start", "desc": "Start.", "exits": {}}
        }
        cfg["objects"] = {}
        cfg["clocks"] = {
            "alert_clock": {
                "id": "alert_clock",
                "name": "Alarm",
                "max": 4,
                "initial": 0,
                "active": True,
            }
        }
        cfg["passive_effects"] = [
            {
                "id": "watchful_trait",
                "trait": "watchful",
                "condition": {"type": "location", "value": "start"},
            }
        ]
        game = GameState(validate_game_config(cfg), silent=False)
        clock_state = game.clocks.get_state("alert_clock")
        assert clock_state is not None
        self.assertEqual(clock_state["current"], 1)
        self.assertEqual(game.trees.states["intro_arc"]["status"], "completed")

    def test_wave2_terminal_order_analysis_walkers_and_room_passive_effects(self) -> None:
        from engine.analysis import _extract_load_chapter_targets, build_world_inspection

        cfg = validate_game_config(
            {
                "meta": {"title": "W2 Trees", "start_room": "hall", "module": "w2trees"},
                "rooms": {
                    "hall": {
                        "id": "hall",
                        "name": "Halle",
                        "desc": "Halle.",
                        "passive_effects": [{"id": "hall_buff", "trait": "alert"}],
                    }
                },
                "objects": {},
                "npcs": [{"id": "bob", "name": "Bob", "location": "hall", "schedule": [{"target": "hall", "start_time": 10}]}],
                "clocks": {
                    "c1": {
                        "id": "c1",
                        "name": "Uhr",
                        "max": 2,
                        "thresholds": {2: {"effects": [{"type": "load_chapter", "chapter": "ep2_next"}]}},
                    }
                },
                "narrative_trees": {
                    "t_done": {
                        "start_node": "end",
                        "auto_start": False,
                        "nodes": {
                            "end": {
                                "terminal": True,
                                "outcome": "win",
                                "on_enter": {"effects": [{"type": "learn", "fact": "saw_win"}]},
                            }
                        },
                    }
                },
                "events": [
                    {
                        "id": "watch_win",
                        "trigger": "condition",
                        "condition": {"type": "tree_state", "tree": "t_done", "status": "completed", "outcome": "win"},
                        "effects": [{"type": "learn", "fact": "tree_completed_before_on_enter"}],
                    }
                ],
            }
        )
        cfg_before = copy.deepcopy(cfg)
        g = GameState(cfg, silent=True)
        seen_during_enter: list[tuple[Any, Any]] = []
        orig_emit = g.events.emit_narrative_payload

        def _spy_emit(payload: dict[str, Any]) -> None:
            st = g.trees.states["t_done"]
            seen_during_enter.append((st.get("status"), st.get("outcome")))
            orig_emit(payload)

        with patch.object(g.events, "emit_narrative_payload", side_effect=_spy_emit):
            g.trees.start_tree("t_done")
        self.assertEqual(seen_during_enter, [("completed", "win")])
        g.events.update()
        # validate_game_config deep-copied internally; passive_effects on room works; terminal status/outcome set before on_enter
        self.assertEqual(cfg, cfg_before)
        self.assertTrue(g.passive_effects.has_trait("alert"))
        self.assertEqual(g.trees.states["t_done"]["outcome"], "win")
        self.assertIn("saw_win", g.knowledge)
        self.assertIn("tree_completed_before_on_enter", g.knowledge)

        # analysis walkers detect clocks & auto_start=True & open-ended schedule end_min=None
        targets = _extract_load_chapter_targets(cfg)
        self.assertTrue(any("clocks" in ctx and tgt == "ep2_next" for ctx, tgt in targets))
        insp = build_world_inspection(cfg)
        tree_entry = next(t for t in insp["narrative_trees"] if t["id"] == "t_done")
        self.assertFalse(tree_entry["auto_start"])
        self.assertIsNone(insp["npc_timelines"][0]["schedule"][0]["end_min"])


if __name__ == "__main__":
    unittest.main()
