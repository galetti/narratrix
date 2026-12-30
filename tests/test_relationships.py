from __future__ import annotations

import copy
from typing import Any
import unittest

from engine.action_dispatcher import ActionDispatcher
from engine.constants import TYPE_CONTAINER, TYPE_ITEM
from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.handlers.orders import OrderHandler
from engine.parser.rule_based import RuleBasedParser
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader
from engine.systems.llm_grounding import build_world_context
from engine.systems.relationships import RelationshipManager, derive_attitude

MAUPITI_EP1: str = "data.modules.maupiti.chapters.ep1_disappearance.config"
MAUPITI_EP1B: str = "data.modules.maupiti.chapters.ep1b_bamboo_heist.config"


def _minimal_rel_config(**overrides: Any) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "meta": {"title": "Rel Test", "start_room": "saloon", "module": "rel_test"},
        "rooms": {
            "saloon": {
                "id": "saloon",
                "name": "Salon",
                "desc": "Ein heller Raum.",
                "exits": {"north": "garden"},
            },
            "garden": {
                "id": "garden",
                "name": "Garten",
                "desc": "Ein ruhiger Garten.",
                "exits": {"south": "saloon"},
            },
        },
        "objects": {
            "bob_diary": {
                "id": "bob_diary",
                "name": "Tagebuch",
                "aliases": ["tagebuch"],
                "location": "saloon",
                "type": TYPE_ITEM,
                "weight": 0.4,
                "owner": "bob",
            },
            "unlocked_chest": {
                "id": "unlocked_chest",
                "name": "Truhe",
                "aliases": ["truhe"],
                "location": "saloon",
                "type": TYPE_CONTAINER,
                "is_open": False,
                "private": True,
                "owner": "bob",
            },
        },
        "npcs": [
            {
                "id": "bob",
                "name": "Bob",
                "desc": "Ein Kapitän.",
                "location": "saloon",
                "behavior_id": "guard",
                "orders": {
                    "enabled": True,
                    "min_trust": -10,
                    "max_suspicion": 50,
                    "allowed": ["move", "goto", "follow", "stay", "dismiss"],
                },
                "dialogue": {
                    "default": {
                        "greeting": "Hallo.",
                        "caught_stealing": {"text": "Hände weg von {target}!"},
                        "caught_snooping": {"text": "Finger weg von {target}!"},
                    }
                },
            },
            {
                "id": "sue",
                "name": "Sue",
                "desc": "Eine Zeugin.",
                "location": "garden",
                "behavior_id": "idle",
            },
        ],
        "relationships": [
            {
                "source": "bob",
                "target": "player",
                "trust": 15,
                "suspicion": 10,
                "tags": ["acquaintance"],
                "carry_over": True,
            },
            {
                "source": "bob",
                "target": "sue",
                "trust": 40,
                "suspicion": 0,
                "symmetric": True,
                "carry_over": False,
            },
        ],
        "events": [],
        "combinations": [],
        "quests": {},
        "narrative_trees": {},
    }
    cfg.update(overrides)
    return validate_game_config(cfg)


class RelationshipSystemTests(unittest.TestCase):
    maupiti_ep1: dict[str, Any]
    maupiti_ep1b: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        ep1b = StoryLoader.load_chapter(MAUPITI_EP1B, raise_on_error=True)
        assert ep1 is not None and ep1b is not None
        cls.maupiti_ep1 = ep1
        cls.maupiti_ep1b = ep1b

    def test_schema_validation_accepts_valid_and_rejects_invalid_relationships(self) -> None:
        cfg = _minimal_rel_config(
            events=[
                {
                    "id": "ev_rel",
                    "trigger": "condition",
                    "condition": {
                        "type": "rel_value",
                        "source": "bob",
                        "metric": "trust",
                        "op": ">=",
                        "value": 10,
                    },
                    "effects": [
                        {
                            "type": "modify_rel",
                            "npc": "bob",
                            "target": "sue",
                            "trust_delta": 5,
                            "add_tags": ["trusted"],
                        }
                    ],
                }
            ]
        )
        self.assertIn("relationships", cfg)

        with self.assertRaises(ConfigurationError):
            _minimal_rel_config(
                relationships=[{"source": "unknown_npc", "target": "player", "trust": 10}]
            )
        with self.assertRaises(ConfigurationError):
            _minimal_rel_config(
                relationships=[{"source": "bob", "target": "bob", "trust": 10}]
            )
        with self.assertRaises(ConfigurationError):
            _minimal_rel_config(
                relationships=[{"source": "bob", "target": "player", "attitude": "furious"}]
            )
        with self.assertRaises(ConfigurationError):
            _minimal_rel_config(
                events=[
                    {
                        "id": "bad_cond",
                        "trigger": "condition",
                        "condition": {"type": "rel_value", "source": "bob"},
                    }
                ]
            )
        with self.assertRaises(ConfigurationError):
            _minimal_rel_config(
                events=[
                    {
                        "id": "bad_eff",
                        "trigger": "manual",
                        "effects": [{"type": "modify_rel", "npc": "bob"}],
                    }
                ]
            )

    def test_derive_attitude_clamping_symmetric_and_conditions(self) -> None:
        self.assertEqual(derive_attitude(-45, 0), "hostile")
        self.assertEqual(derive_attitude(50, 75), "hostile")
        self.assertEqual(derive_attitude(10, 40), "wary")
        self.assertEqual(derive_attitude(25, 10), "friendly")
        self.assertEqual(derive_attitude(60, 10), "allied")
        self.assertEqual(derive_attitude(0, 0), "neutral")

        game = GameState(_minimal_rel_config(), silent=True)
        self.assertEqual(game.relationships.get("bob")["trust"], 15)
        self.assertEqual(game.relationships.get("bob", "sue")["trust"], 40)
        self.assertEqual(game.relationships.get("sue", "bob")["trust"], 40)
        self.assertEqual(game.relationships.get("sue")["attitude"], "neutral")

        # Clamp bounds & tag add/remove
        game.relationships.modify(
            "bob",
            trust_delta=500,
            suspicion_delta=-50,
            add_tags=["ally", "ally"],
            remove_tags=["acquaintance"],
        )
        rec = game.relationships.get("bob")
        self.assertEqual(rec["trust"], 100)
        self.assertEqual(rec["suspicion"], 0)
        self.assertEqual(rec["attitude"], "allied")
        self.assertEqual(rec["tags"], ["ally"])

        self.assertTrue(
            game.events.evaluate_condition(
                {"type": "rel_value", "source": "bob", "attitude": "allied", "tag": "ally"}
            )
        )
        self.assertFalse(
            game.events.evaluate_condition(
                {
                    "type": "rel_value",
                    "source": "bob",
                    "metric": "trust",
                    "op": ">",
                    "value": 50,
                    "not": True,
                }
            )
        )

        # EffectProcessor modify_rel with context_npc fallback
        bob = next(n for n in game.npcs if n["id"] == "bob")
        game.effects.process(
            {"type": "modify_rel", "suspicion_delta": 80, "add_tags": ["betrayed"]},
            context_npc=bob,
        )
        self.assertEqual(game.relationships.get("bob")["suspicion"], 80)
        self.assertEqual(game.relationships.get("bob")["attitude"], "hostile")

    def test_observed_action_orders_ai_and_llm_grounding_integration(self) -> None:
        game = GameState(_minimal_rel_config(), silent=True)
        bob = next(n for n in game.npcs if n["id"] == "bob")
        sue = next(n for n in game.npcs if n["id"] == "sue")

        # Witnessed snooping updates witness relationship
        game.location = "garden"
        sue["location"] = "garden"
        priv_box = {
            "id": "garden_box",
            "name": "Box",
            "location": "garden",
            "type": TYPE_CONTAINER,
            "private": True,
        }
        game.objects["garden_box"] = priv_box  # type: ignore[assignment]
        self.assertFalse(CommonHandler.check_observed_action(game, priv_box, "open"))
        self.assertEqual(game.relationships.get("sue")["trust"], -5)
        self.assertEqual(game.relationships.get("sue")["suspicion"], 10)
        self.assertIn("witnessed_snooping", game.relationships.get("sue")["tags"])

        # Start Bob following the player
        game.location = "saloon"
        parser = RuleBasedParser(game)
        parser.parse("Bob, folge mir")
        self.assertIsNotNone(bob.get("active_order"))
        obeys_before, _ = OrderHandler.is_npc_obedient(game, bob, "follow")
        self.assertTrue(obeys_before)

        # Caught stealing bob_diary hurts Bob's trust/suspicion -> orders still >50%?
        self.assertFalse(
            CommonHandler.check_observed_action(game, game.objects["bob_diary"], "take")
        )
        bob_rel = game.relationships.get("bob")
        self.assertEqual(bob_rel["trust"], 0)
        self.assertEqual(bob_rel["suspicion"], 35)
        self.assertIn("caught_stealing", bob_rel["tags"])

        # Trigger guard acoustic sensitivity when suspicion >= 60 (faint sound 0.15 > 0.12)
        game.rooms["saloon"]["acoustics"] = {"garden": 0.15}
        game.rooms["garden"]["acoustics"] = {"saloon": 0.15}
        bob.pop("memory", None)
        game.ai.notify_noise("garden", 1.0)
        self.assertIsNone((bob.get("memory") or {}).get("last_noise_loc"))

        # Caught breaking pushes suspicion over 50 (max_suspicion) and >= 60 (guard sensitivity)
        self.assertFalse(
            CommonHandler.check_observed_action(game, game.objects["unlocked_chest"], "break")
        )
        bob_rel2 = game.relationships.get("bob")
        self.assertGreaterEqual(bob_rel2["suspicion"], 65)
        obeys_after, _ = OrderHandler.is_npc_obedient(game, bob, "follow")
        self.assertFalse(obeys_after)

        # AISystem cancels existing active_order when disobedient/hostile
        game.tick(1)
        self.assertIsNone(bob.get("active_order"))

        # Guard now hears faint noise (threshold dropped from 0.2 to 0.12)
        game.ai.notify_noise("garden", 1.0)
        self.assertEqual(bob["memory"]["last_noise_loc"], "garden")

        # LLM grounding includes English Relationships section
        sue["location"] = "saloon"
        world_ctx = build_world_context(game, bob)
        self.assertIn("Relationships:", world_ctx)
        self.assertIn("Towards the player:", world_ctx)
        self.assertIn("Towards Sue:", world_ctx)

    def test_save_load_and_episode_transfer_preserve_carry_over_only(self) -> None:
        game = GameState(_minimal_rel_config(), silent=True)
        game.relationships.modify("bob", trust_delta=30, add_tags=["trusted"])
        game.relationships.modify("bob", "sue", trust_delta=20)

        saved = game.serialize_state()
        self.assertIn("relationships", saved)

        # Mutate state and reload savegame -> restores saved relationships
        game.relationships.modify("bob", trust_set=-80, suspicion_set=90)
        self.assertTrue(game.deserialize_state(saved))
        self.assertEqual(game.relationships.get("bob")["trust"], 45)
        self.assertIn("trusted", game.relationships.get("bob")["tags"])

        # Legacy save without 'relationships' loads cleanly without failing
        legacy = copy.deepcopy(saved)
        legacy.pop("relationships", None)
        self.assertTrue(game.deserialize_state(legacy))

        # Episode transfer keeps carry_over=True ('bob' -> 'player') and skips carry_over=False ('bob' -> 'sue')
        game.relationships.modify("bob", trust_set=50, add_tags=["carried"])
        game.relationships.modify("bob", "sue", trust_set=95)
        transfer = game.export_transfer_state()
        new_cfg = _minimal_rel_config()
        game2 = GameState(new_cfg, silent=True, transfer_state=transfer)
        self.assertEqual(game2.relationships.get("bob")["trust"], 50)
        self.assertIn("carried", game2.relationships.get("bob")["tags"])
        # Default 40 remains for carry_over=False relation
        self.assertEqual(game2.relationships.get("bob", "sue")["trust"], 40)

    def test_maupiti_relationships_bribes_and_episode_transfer(self) -> None:
        game = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
        self.assertEqual(game.relationships.get("maguy")["attitude"], "friendly")
        self.assertEqual(game.relationships.get("sue", "anita")["attitude"], "allied")
        self.assertEqual(game.relationships.get("anita", "sue")["attitude"], "allied")

        game.add_knowledge("ep1_maguy_briefed")
        game.objects["dollars"]["location"] = "inventory"
        game.objects["dollars"]["count"] = 200

        bribe_cases = [
            ("bribe_bob", "bob"),
            ("bribe_anita", "anita"),
            ("bribe_sue", "sue"),
            ("bribe_anton", "anton"),
            ("bribe_juste", "juste"),
        ]
        for recipe_id, npc_id in bribe_cases:
            before_trust = game.relationships.get(npc_id)["trust"]
            before_susp = game.relationships.get(npc_id)["suspicion"]
            res = game.crafting.perform_recipe(recipe_id)
            self.assertTrue(res.success, f"Bestechung '{recipe_id}' fehlgeschlagen: {res.message}")
            after = game.relationships.get(npc_id)
            self.assertEqual(after["trust"], before_trust + 15)
            self.assertEqual(after["suspicion"], max(0, before_susp - 10))
            self.assertIn("bribed", after["tags"])

        # Transfer EP1 -> EP1b retains Bob's updated trust & bribed tag
        transfer = game.export_transfer_state()
        ep1b_game = GameState(
            copy.deepcopy(self.maupiti_ep1b), silent=True, transfer_state=transfer
        )
        ep1b_bob = ep1b_game.relationships.get("bob")
        self.assertIn("bribed", ep1b_bob["tags"])
        self.assertEqual(ep1b_bob["trust"], 20)

        # Getting caught repeatedly snooping in Bob's cabin breaks Bob's max_suspicion order limit
        ep1b_game.location = "bob_cabin"
        bob = next(n for n in ep1b_game.npcs if n["id"] == "bob")
        bob["location"] = "bob_cabin"
        for _ in range(5):
            ActionDispatcher.dispatch(ep1b_game, "open", ["kapitänsschrank"])
        self.assertGreater(ep1b_game.relationships.get("bob")["suspicion"], 65)
        obeys, _ = OrderHandler.is_npc_obedient(ep1b_game, bob, "follow")
        self.assertFalse(obeys)

    def test_legacy_v2_save_resets_relationships_and_privacy_impact_validation(self) -> None:
        cfg = _minimal_rel_config(
            clocks={"alert": {"title": "Alert", "max": 4, "initial": 0}}
        )
        cfg["objects"]["locked_box"] = {
            "id": "locked_box",
            "name": "Kassette",
            "location": "saloon",
            "type": TYPE_CONTAINER,
            "private": True,
            "rel_impact": False,
            "clock_impact": False,
        }
        game = GameState(validate_game_config(cfg), silent=True)
        # Mutate state and capture a legacy-like save without relationships/clocks keys
        legacy_save = game.serialize_state()
        legacy_save.pop("relationships", None)
        legacy_save.pop("clocks", None)

        game.relationships.modify("bob", trust_delta=50)
        game.clocks.tick("alert", delta=3)
        self.assertEqual(game.relationships.get("bob")["trust"], 65)
        self.assertEqual(game.clocks.get_state("alert")["current"], 3)  # type: ignore[index]

        self.assertTrue(game.deserialize_state(legacy_save, allow_chapter_mismatch=False))
        self.assertEqual(game.relationships.get("bob")["trust"], 15)
        self.assertEqual(game.clocks.get_state("alert")["current"], 0)  # type: ignore[index]

        bad_cfg = copy.deepcopy(cfg)
        bad_cfg["objects"]["locked_box"]["rel_impact"] = "yes"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_cfg)

    def test_owner_tampering_detection_and_secret_container_penalties(self) -> None:
        cfg = _minimal_rel_config()
        cfg["rooms"]["bob_room"] = {
            "id": "bob_room",
            "name": "Bobs Kabine",
            "desc": "Eine Kabine.",
            "exits": {"south": "saloon"},
            "owner": "bob",
            "private": True,
        }
        cfg["rooms"]["saloon"]["exits"]["north"] = "bob_room"
        cfg["objects"]["bob_bed"] = {
            "id": "bob_bed",
            "name": "Kojenbett",
            "aliases": ["bett"],
            "location": "bob_room",
            "type": "fixture",
            "hiding_spot": True,
        }
        cfg["objects"]["bob_drawer"] = {
            "id": "bob_drawer",
            "name": "Schublade",
            "aliases": ["schublade"],
            "location": "bob_room",
            "type": TYPE_CONTAINER,
            "is_open": False,
        }
        cfg["objects"]["bob_secret"] = {
            "id": "bob_secret",
            "name": "Wandbild",
            "aliases": ["wandbild", "bild"],
            "location": "bob_room",
            "type": TYPE_CONTAINER,
            "is_open": False,
            "hide_container_tag": True,
        }
        cfg["objects"]["bob_lamp"] = {
            "id": "bob_lamp",
            "name": "Kajütenlampe",
            "aliases": ["lampe"],
            "location": "bob_room",
            "type": "fixture",
            "light_source": True,
            "lit": True,
            "switchable": True,
        }
        cfg["objects"]["bob_glass"] = {
            "id": "bob_glass",
            "name": "Karaffe",
            "aliases": ["karaffe"],
            "location": "bob_room",
            "type": TYPE_ITEM,
            "fragile": True,
        }
        cfg["objects"]["bob_door"] = {
            "id": "bob_door",
            "name": "Kabinentür",
            "aliases": ["tür"],
            "location": "bob_room",
            "type": TYPE_CONTAINER,
            "linked_exit": "south",
            "is_open": False,
        }
        cfg["objects"]["public_box"] = {
            "id": "public_box",
            "name": "Abfallkiste",
            "aliases": ["abfallkiste"],
            "location": "bob_room",
            "type": TYPE_CONTAINER,
            "is_open": False,
            "private": False,
        }
        cfg["objects"]["no_rel_box"] = {
            "id": "no_rel_box",
            "name": "Logbuchkiste",
            "aliases": ["logbuchkiste"],
            "location": "bob_room",
            "type": TYPE_CONTAINER,
            "is_open": False,
            "rel_impact": False,
        }
        cfg["objects"]["started_open_tray"] = {
            "id": "started_open_tray",
            "name": "Offene Schale",
            "location": "bob_room",
            "type": TYPE_CONTAINER,
            "is_open": True,
        }
        cfg["relationships"] = [
            {"source": "bob", "target": "player", "trust": 20, "suspicion": 0}
        ]
        for npc in cfg["npcs"]:
            if npc["id"] == "bob":
                npc["location"] = "garden"
                npc["behavior_id"] = "idle"

        game = GameState(validate_game_config(cfg), silent=False)
        bob = next(n for n in game.npcs if n["id"] == "bob")

        # 1. Stealth cleanup: open & close regular container before Bob returns -> 0 suspicion
        game.location = "bob_room"
        ActionDispatcher.dispatch(game, "open", ["schublade"])
        ActionDispatcher.dispatch(game, "close", ["schublade"])
        self.assertNotIn("bob_drawer", game.tamper_tracker)

        bob["location"] = "bob_room"
        bob["stay_until"] = game.time + 20
        game.tick(1)
        self.assertEqual(game.relationships.get("bob")["suspicion"], 0)
        self.assertEqual(game.relationships.get("bob")["trust"], 20)

        # 2. Doors, private=False, rel_impact=False, and scripted direct mutations cause no suspicion
        bob["location"] = "garden"
        ActionDispatcher.dispatch(game, "open", ["kabinentür"])
        ActionDispatcher.dispatch(game, "open", ["abfallkiste"])
        ActionDispatcher.dispatch(game, "open", ["logbuchkiste"])
        game.objects["started_open_tray"]["is_open"] = False  # non-player mutation
        bob["location"] = "bob_room"
        game.tick(1)
        self.assertEqual(game.relationships.get("bob")["suspicion"], 0)

        # 3. Leaving regular container open triggers +12 suspicion / -5 trust once
        bob["location"] = "garden"
        ActionDispatcher.dispatch(game, "open", ["schublade"])
        bob["location"] = "bob_room"
        game.logs.clear()
        game.tick(1)
        rel_after_open = game.relationships.get("bob")
        self.assertEqual(rel_after_open["suspicion"], 12)
        self.assertEqual(rel_after_open["trust"], 15)
        self.assertIn("left_container_open", rel_after_open["tags"])
        self.assertTrue(any("stutzt beim Anblick von Schublade" in e["text"] for e in game.logs))

        # No double-penalty on subsequent ticks
        game.tick(1)
        self.assertEqual(game.relationships.get("bob")["suspicion"], 12)

        # 4. Save/Load before owner sees secret container keeps tracker and triggers on return
        bob["location"] = "garden"
        ActionDispatcher.dispatch(game, "open", ["wandbild"])
        saved = game.serialize_state()
        reloaded = GameState(validate_game_config(cfg), silent=False)
        self.assertTrue(reloaded.deserialize_state(saved))
        reloaded_bob = next(n for n in reloaded.npcs if n["id"] == "bob")
        reloaded.location = "bob_room"
        ActionDispatcher.dispatch(reloaded, "hide", ["unter", "bett"])
        reloaded_bob["location"] = "bob_room"
        reloaded_bob["stay_until"] = reloaded.time + 20
        reloaded.logs.clear()
        reloaded.tick(1)
        rel_after_secret = reloaded.relationships.get("bob")
        self.assertEqual(rel_after_secret["suspicion"], 37)  # 12 + 25
        self.assertEqual(rel_after_secret["trust"], 0)       # 15 - 15
        self.assertIn("tampered_secret_container", rel_after_secret["tags"])
        self.assertTrue(any("erstarrt beim Anblick von Wandbild" in e["text"] for e in reloaded.logs))

        # 5. Switching off owned lamp (lit True -> False) and breaking owned object trigger suspicion
        reloaded.hidden_in = None
        reloaded_bob["location"] = "garden"
        ActionDispatcher.dispatch(reloaded, "turn_off", ["lampe"])
        ActionDispatcher.dispatch(reloaded, "break", ["karaffe"])
        reloaded_bob["location"] = "bob_room"
        reloaded.location = "saloon"  # player elsewhere -> silent relationship update
        reloaded.logs.clear()
        reloaded.tick(1)
        rel_after_lamp_break = reloaded.relationships.get("bob")
        self.assertEqual(rel_after_lamp_break["suspicion"], 72)  # 37 + 10 + 25
        self.assertIn("tampered_private_object", rel_after_lamp_break["tags"])
        self.assertFalse(any("stutzt" in e["text"] or "erstarrt" in e["text"] for e in reloaded.logs))


if __name__ == "__main__":
    unittest.main()
