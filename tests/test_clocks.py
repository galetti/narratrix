from __future__ import annotations

import copy
from typing import Any
import unittest

from engine.action_dispatcher import ActionDispatcher
from engine.constants import TYPE_CONTAINER
from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader

MAUPITI_EP1: str = "data.modules.maupiti.chapters.ep1_disappearance.config"
MAUPITI_EP1B: str = "data.modules.maupiti.chapters.ep1b_bamboo_heist.config"


def _minimal_clock_config(**overrides: Any) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "meta": {"title": "Clock Test", "start_room": "saloon", "module": "clock_test"},
        "rooms": {
            "saloon": {
                "id": "saloon",
                "name": "Salon",
                "desc": "Ein Raum.",
                "exits": {"north": "garden"},
            },
            "garden": {
                "id": "garden",
                "name": "Garten",
                "desc": "Ein Garten.",
                "exits": {"south": "saloon"},
            },
        },
        "objects": {
            "private_box": {
                "id": "private_box",
                "name": "Kassette",
                "aliases": ["kassette"],
                "location": "saloon",
                "type": TYPE_CONTAINER,
                "is_open": False,
                "private": True,
                "owner": "bob",
            }
        },
        "npcs": [
            {
                "id": "bob",
                "name": "Bob",
                "desc": "Ein Wächter.",
                "location": "saloon",
                "behavior_id": "guard",
                "dialogue": {"default": {"greeting": "Hallo."}},
            }
        ],
        "clocks": {
            "alarm_clock": {
                "title": "Alarm-Uhr",
                "max": 4,
                "initial": 0,
                "active": True,
                "carry_over": True,
                "on_threshold": [
                    {
                        "at": 2,
                        "message": "Warnstufe 2 erreicht.",
                        "effects": [{"type": "learn", "fact": "alarm_warn_2"}],
                    },
                    {
                        "at": 3,
                        "message": "Wiederholbare Schwelle 3.",
                        "once": False,
                    },
                ],
                "complete_message": "Vollalarm!",
                "on_complete": [{"type": "learn", "fact": "alarm_full"}],
            },
            "time_clock": {
                "title": "Zeit-Uhr",
                "max": 5,
                "tick_on_time": 3,
                "carry_over": False,
            },
            "noise_clock": {
                "title": "Lärm-Uhr",
                "max": 3,
                "tick_on_noise": 1,
                "noise_min_volume": 0.4,
                "noise_rooms": ["garden"],
                "condition": {"type": "knowledge", "value": "noise_watch"},
            },
            "witness_clock": {
                "title": "Zeugen-Uhr",
                "max": 3,
                "tick_on_witness": 1,
            },
        },
        "events": [],
        "combinations": [],
        "quests": {},
        "narrative_trees": {},
    }
    cfg.update(overrides)
    return validate_game_config(cfg)


class ClockSystemTests(unittest.TestCase):
    maupiti_ep1: dict[str, Any]
    maupiti_ep1b: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        ep1b = StoryLoader.load_chapter(MAUPITI_EP1B, raise_on_error=True)
        assert ep1 is not None and ep1b is not None
        cls.maupiti_ep1 = ep1
        cls.maupiti_ep1b = ep1b

    def test_schema_validation_accepts_valid_and_rejects_invalid_clocks(self) -> None:
        cfg = _minimal_clock_config(
            events=[
                {
                    "id": "ev_clock_test",
                    "trigger": "condition",
                    "condition": {"type": "clock_state", "clock": "alarm_clock", "value": 2, "op": ">="},
                    "effects": [{"type": "clock_tick", "clock": "witness_clock", "delta": 1}],
                }
            ]
        )
        self.assertIn("alarm_clock", cfg["clocks"])

        with self.assertRaises(ConfigurationError):
            _minimal_clock_config(clocks={"bad_max": {"max": 0}})
        with self.assertRaises(ConfigurationError):
            _minimal_clock_config(clocks={"bad_init": {"max": 4, "initial": 5}})
        with self.assertRaises(ConfigurationError):
            _minimal_clock_config(
                clocks={
                    "bad_thr": {
                        "max": 3,
                        "on_threshold": [{"at": 4, "message": "zu hoch"}],
                    }
                }
            )
        with self.assertRaises(ConfigurationError):
            _minimal_clock_config(
                events=[
                    {
                        "id": "bad_clock_cond",
                        "trigger": "condition",
                        "condition": {"type": "clock_state", "clock": "missing_clock", "value": 1},
                    }
                ]
            )
        with self.assertRaises(ConfigurationError):
            _minimal_clock_config(
                events=[
                    {
                        "id": "bad_clock_eff",
                        "trigger": "manual",
                        "effects": [{"type": "clock_set", "clock": "alarm_clock", "value": -1}],
                    }
                ]
            )

    def test_tick_set_start_stop_thresholds_completion_and_rewind(self) -> None:
        game = GameState(_minimal_clock_config())
        self.assertTrue(
            game.events.evaluate_condition(
                {"type": "clock_state", "clock": "alarm_clock", "value": 0, "op": "==", "active": True, "completed": False}
            )
        )

        # Tick to 3 crosses threshold 2 and 3 (once=False)
        game.effects.process({"type": "clock_tick", "clock": "alarm_clock", "delta": 3})
        self.assertIn("alarm_warn_2", game.knowledge)
        self.assertEqual(game.clocks.get_state("alarm_clock")["current"], 3)  # type: ignore[index]
        self.assertTrue(
            game.events.evaluate_condition(
                {"type": "clock_state", "clock": "alarm_clock", "ratio": 0.75, "op": "=="}
            )
        )

        # Rewind to 2 and tick back to 3 -> threshold 3 (once=False) fires again!
        game.logs.clear()
        game.effects.process({"type": "clock_tick", "clock": "alarm_clock", "delta": -1})
        game.effects.process({"type": "clock_tick", "clock": "alarm_clock", "delta": 1})
        self.assertEqual(
            sum(1 for entry in game.logs if "Wiederholbare Schwelle 3." in entry["text"]),
            1,
        )

        # Completing at max triggers on_complete and complete_message
        game.logs.clear()
        game.effects.process({"type": "clock_tick", "clock": "alarm_clock", "delta": 5})
        st = game.clocks.get_state("alarm_clock")
        assert st is not None
        self.assertEqual(st["current"], 4)
        self.assertTrue(st["completed"])
        self.assertIn("alarm_full", game.knowledge)
        self.assertTrue(any("Vollalarm!" in e["text"] for e in game.logs))

        # Rewind clears completed; clock_set with reset_thresholds resets fired thresholds
        game.effects.process({"type": "clock_tick", "clock": "alarm_clock", "delta": -2})
        self.assertFalse(game.clocks.get_state("alarm_clock")["completed"])  # type: ignore[index]
        game.effects.process(
            {"type": "clock_set", "clock": "alarm_clock", "value": 0, "reset_thresholds": True}
        )
        self.assertEqual(game.clocks.get_state("alarm_clock")["fired_thresholds"], [])  # type: ignore[index]

        # Stop / Start
        game.effects.process({"type": "clock_stop", "clock": "alarm_clock"})
        self.assertFalse(game.clocks.get_state("alarm_clock")["active"])  # type: ignore[index]
        game.effects.process({"type": "clock_start", "clock": "alarm_clock"})
        self.assertTrue(game.clocks.get_state("alarm_clock")["active"])  # type: ignore[index]

    def test_time_noise_and_witness_tick_coupling(self) -> None:
        game = GameState(_minimal_clock_config(), silent=True)

        # Time accumulator: interval 3 minutes -> tick(2) stores 2, next tick(2) advances +1 with remainder 1
        game.tick(2)
        self.assertEqual(game.clocks.get_state("time_clock")["current"], 0)  # type: ignore[index]
        self.assertEqual(game.clocks.get_state("time_clock")["time_acc"], 2)  # type: ignore[index]
        game.tick(2)
        self.assertEqual(game.clocks.get_state("time_clock")["current"], 1)  # type: ignore[index]
        self.assertEqual(game.clocks.get_state("time_clock")["time_acc"], 1)  # type: ignore[index]

        # Noise clock requires condition ('noise_watch'), noise_rooms ('garden'), and volume >= 0.4
        game.ai.notify_noise("garden", 0.8)
        self.assertEqual(game.clocks.get_state("noise_clock")["current"], 0)  # type: ignore[index]
        game.add_knowledge("noise_watch")
        game.ai.notify_noise("saloon", 0.8)
        self.assertEqual(game.clocks.get_state("noise_clock")["current"], 0)  # type: ignore[index]
        game.ai.notify_noise("garden", 0.2)
        self.assertEqual(game.clocks.get_state("noise_clock")["current"], 0)  # type: ignore[index]
        game.ai.notify_noise("garden", 0.8)
        self.assertEqual(game.clocks.get_state("noise_clock")["current"], 1)  # type: ignore[index]

        # Witness clock advances automatically when caught in check_observed_action
        self.assertFalse(
            CommonHandler.check_observed_action(game, game.objects["private_box"], "open")
        )
        self.assertEqual(game.clocks.get_state("witness_clock")["current"], 1)  # type: ignore[index]

    def test_save_load_and_episode_transfer_for_clocks(self) -> None:
        game = GameState(_minimal_clock_config(), silent=True)
        game.clocks.tick("alarm_clock", 2)
        game.clocks.tick("time_clock", 2)

        saved = game.serialize_state()
        self.assertIn("clocks", saved)
        self.assertEqual(saved["clocks"]["alarm_clock"]["current"], 2)

        # Corrupt rollback test + reload
        game.clocks.set_value("alarm_clock", 0, reset_thresholds=True)
        self.assertTrue(game.deserialize_state(saved))
        self.assertEqual(game.clocks.get_state("alarm_clock")["current"], 2)  # type: ignore[index]

        # Legacy save without 'clocks' loads cleanly (resets clocks to initial defaults)
        legacy = copy.deepcopy(saved)
        legacy.pop("clocks", None)
        self.assertTrue(game.deserialize_state(legacy))
        self.assertEqual(game.clocks.get_state("alarm_clock")["current"], 0)  # type: ignore[index]
        self.assertTrue(game.deserialize_state(saved))

        # Episode transfer keeps carry_over=True ('alarm_clock') and drops carry_over=False ('time_clock')
        transfer = game.export_transfer_state()
        game2 = GameState(_minimal_clock_config(), silent=True, transfer_state=transfer)
        self.assertEqual(game2.clocks.get_state("alarm_clock")["current"], 2)  # type: ignore[index]
        self.assertEqual(game2.clocks.get_state("time_clock")["current"], 0)  # type: ignore[index]

    def test_maupiti_island_suspicion_clock_escalation_and_transfer(self) -> None:
        game = GameState(copy.deepcopy(self.maupiti_ep1))
        self.assertIn("island_suspicion", game.clocks.definitions)
        self.assertEqual(game.clocks.get_state("island_suspicion")["current"], 0)  # type: ignore[index]

        # Get caught 3 times in Bob's cabin -> clock reaches 3 and emits threshold message
        game.location = "bob_cabin"
        bob = next(n for n in game.npcs if n["id"] == "bob")
        bob["location"] = "bob_cabin"
        game.logs.clear()
        for _ in range(3):
            ActionDispatcher.dispatch(game, "open", ["kapitänsschrank"])
        self.assertEqual(game.clocks.get_state("island_suspicion")["current"], 3)  # type: ignore[index]
        self.assertTrue(any("misstrauische Blicke" in e["text"] for e in game.logs))

        # Transfer EP1 -> EP1b preserves island_suspicion=3
        transfer = game.export_transfer_state()
        ep1b_game = GameState(copy.deepcopy(self.maupiti_ep1b), silent=True, transfer_state=transfer)
        self.assertEqual(ep1b_game.clocks.get_state("island_suspicion")["current"], 3)  # type: ignore[index]

        # 3 more catches in EP1b reach max=6 -> increases Bruce & Roy suspicion by +15 each
        bruce_susp_before = ep1b_game.relationships.get("bruce")["suspicion"]
        roy_susp_before = ep1b_game.relationships.get("roy")["suspicion"]
        ep1b_game.location = "bob_cabin"
        bob1b = next(n for n in ep1b_game.npcs if n["id"] == "bob")
        bob1b["location"] = "bob_cabin"
        for _ in range(3):
            ActionDispatcher.dispatch(ep1b_game, "open", ["kapitänsschrank"])
        st = ep1b_game.clocks.get_state("island_suspicion")
        assert st is not None
        self.assertEqual(st["current"], 6)
        self.assertTrue(st["completed"])
        self.assertEqual(
            ep1b_game.relationships.get("bruce")["suspicion"],
            bruce_susp_before + 15,
        )
        self.assertEqual(
            ep1b_game.relationships.get("roy")["suspicion"],
            roy_susp_before + 15,
        )

    def test_wave1_clock_reentrancy_same_at_no_retroactive_and_game_over_halt(self) -> None:
        cfg = _minimal_clock_config()
        cfg["clocks"]["reentrant_clock"] = {
            "title": "Reentrancy",
            "max": 4,
            "initial": 2,
            "active": True,
            "tick_on_time": 1,
            "on_threshold": [
                {"at": 1, "message": "Alt 1", "once": True},
                {"at": 2, "message": "Alt 2", "once": True},
                {
                    "at": 3,
                    "message": "Schub A",
                    "once": True,
                    "effects": [
                        {
                            "type": "clock_set",
                            "clock": "reentrant_clock",
                            "value": 1,
                            "reset_thresholds": True,
                        }
                    ],
                },
                {"at": 3, "message": "Schub B", "once": True},
                {"at": 4, "message": "Ende", "once": True},
            ],
        }
        cfg["clocks"]["same_at_clock"] = {
            "title": "Same At",
            "max": 3,
            "initial": 0,
            "active": True,
            "on_threshold": [
                {"at": 2, "message": "Erste Nachricht", "once": True},
                {"at": 2, "message": "Zweite Nachricht", "once": True},
            ],
        }
        game = GameState(validate_game_config(cfg), silent=False)

        # 1. initial=2 ticking 2->3 does NOT fire at=1 or at=2, and reset_thresholds inside at=3 is preserved
        game.logs.clear()
        game.clocks.tick("reentrant_clock", 1)
        texts = "\n".join(e["text"] for e in game.logs)
        self.assertNotIn("Alt 1", texts)
        self.assertNotIn("Alt 2", texts)
        self.assertIn("Schub A", texts)
        self.assertNotIn("Schub B", texts)  # Aborted cleanly after reset_thresholds
        st_r = game.clocks.get_state("reentrant_clock")
        assert st_r is not None
        self.assertEqual(st_r["current"], 1)
        self.assertEqual(st_r["fired_thresholds"], [])

        # 2. Two thresholds at the same 'at' both fire on crossing
        game.logs.clear()
        game.clocks.tick("same_at_clock", 2)
        same_texts = "\n".join(e["text"] for e in game.logs)
        self.assertIn("Erste Nachricht", same_texts)
        self.assertIn("Zweite Nachricht", same_texts)

        # 3. on_time_elapsed halts when game_over is set
        game.game_over = True
        before_val = game.clocks.get_state("reentrant_clock")["current"]  # type: ignore[index]
        game.clocks.on_time_elapsed(5)
        self.assertEqual(game.clocks.get_state("reentrant_clock")["current"], before_val)  # type: ignore[index]


if __name__ == "__main__":
    unittest.main()
