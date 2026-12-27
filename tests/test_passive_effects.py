from __future__ import annotations

import copy
from typing import Any
import unittest

from engine.constants import LOC_INVENTORY, STATE_BROKEN, TYPE_ITEM
from engine.game_state import GameState
from engine.handlers.exploration import ExplorationHandler
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader
from engine.systems.llm_grounding import build_world_context

MAUPITI_EP1: str = "data.modules.maupiti.chapters.ep1_disappearance.config"


def _minimal_passive_cfg(**overrides: Any) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "meta": {"title": "Passive Test", "start_room": "hub", "module": "passive_test"},
        "rooms": {
            "hub": {
                "id": "hub",
                "name": "Zentrum",
                "desc": "Ein heller Raum.",
                "exits": {"north": "dark_vault"},
                "acoustics": {"dark_vault": 0.4},
            },
            "dark_vault": {
                "id": "dark_vault",
                "name": "Tresor",
                "desc": "Dunkel.",
                "dark": True,
                "exits": {"south": "hub"},
                "acoustics": {"hub": 0.4},
            },
        },
        "objects": {
            "sneak_boots": {
                "id": "sneak_boots",
                "name": "Filzpantoffeln",
                "location": LOC_INVENTORY,
                "type": TYPE_ITEM,
                "weight": 0.3,
                "passive_effects": [
                    {
                        "trait": "silent_steps",
                        "noise_multiplier": 0.25,
                    }
                ],
            },
            "thermal_coat": {
                "id": "thermal_coat",
                "name": "Schutzanzug",
                "location": "hub",
                "type": TYPE_ITEM,
                "weight": 2.0,
                "passive_effects": [
                    {
                        "trait": "cold_shield",
                        "stability_damage_multiplier": 0.2,
                    }
                ],
            },
            "wig": {
                "id": "wig",
                "name": "Perücke",
                "location": "hub",
                "type": TYPE_ITEM,
                "weight": 0.15,
                "passive_effects": [
                    {
                        "trait": "disguised",
                        "disguise_as": "a ship crew member",
                        "scent": "cheap sea salt and hairspray",
                        "llm_note": "The visitor wears a slightly crooked wig.",
                    }
                ],
            },
            "earpiece": {
                "id": "earpiece",
                "name": "Hörverstärker",
                "location": "hub",
                "type": TYPE_ITEM,
                "weight": 0.1,
                "passive_effects": [
                    {
                        "trait": "keen_hearing",
                        "acoustic_boost": 0.45,
                    }
                ],
            },
            "glow_charm": {
                "id": "glow_charm",
                "name": "Leuchtamulett",
                "location": "hub",
                "type": TYPE_ITEM,
                "light_source": True,
                "lit": False,
                "fuel": 30,
                "passive_effects": [
                    {
                        "trait": "astral_aura",
                        "require_lit": True,
                        "provides_light": True,
                    }
                ],
            },
            "bed": {
                "id": "bed",
                "name": "Koje",
                "location": "hub",
                "type": "fixture",
                "hiding_spot": True,
            },
        },
        "npcs": [
            {
                "id": "guard",
                "name": "Wache",
                "location": "dark_vault",
                "behavior_id": "guard",
                "desc": "Eine aufmerksame Wache.",
                "dialogue": {"default": {"greeting": "Wer da?"}},
            }
        ],
        "clocks": {
            "noise_alert": {
                "title": "Lärm-Alarm",
                "max": 4,
                "tick_on_noise": 1,
                "noise_min_volume": 0.5,
            }
        },
        "passive_effects": [
            {
                "id": "adrenaline_surge",
                "trait": "adrenaline",
                "condition": {"type": "knowledge", "value": "alarm_raised"},
                "noise_multiplier": 1.2,
            }
        ],
        "events": [],
        "combinations": [],
        "quests": {},
        "narrative_trees": {},
    }
    cfg.update(overrides)
    return validate_game_config(cfg)


class PassiveEffectSystemTests(unittest.TestCase):
    def test_schema_validation_accepts_valid_and_rejects_invalid_passive_effects(self) -> None:
        cfg = _minimal_passive_cfg(
            events=[
                {
                    "id": "ev_trait",
                    "trigger": "condition",
                    "condition": {"type": "has_trait", "trait": "silent_steps"},
                }
            ]
        )
        self.assertIn("passive_effects", cfg)

        with self.assertRaises(ConfigurationError):
            _minimal_passive_cfg(passive_effects=[{"trait": "no_id"}])
        with self.assertRaises(ConfigurationError):
            _minimal_passive_cfg(
                passive_effects=[
                    {"id": "dup", "trait": "a"},
                    {"id": "dup", "trait": "b"},
                ]
            )
        with self.assertRaises(ConfigurationError):
            _minimal_passive_cfg(
                objects={
                    "bad_item": {
                        "id": "bad_item",
                        "name": "Kaputt",
                        "location": "hub",
                        "passive_effects": [{"noise_multiplier": -0.5}],
                    }
                }
            )
        with self.assertRaises(ConfigurationError):
            _minimal_passive_cfg(
                objects={
                    "bad_item2": {
                        "id": "bad_item2",
                        "name": "Leer",
                        "location": "hub",
                        "passive_effects": [{"require_lit": True}],
                    }
                }
            )
        with self.assertRaises(ConfigurationError):
            _minimal_passive_cfg(
                events=[
                    {
                        "id": "bad_trait_cond",
                        "trigger": "condition",
                        "condition": {"type": "has_trait", "trait": ""},
                    }
                ]
            )

    def test_item_ownership_broken_require_lit_conditions_and_reentrancy(self) -> None:
        cfg = _minimal_passive_cfg()
        # Self-referential has_trait condition must safely return False instead of infinite recursion
        cfg["passive_effects"].append(
            {
                "id": "self_ref_trait",
                "trait": "loop_trait",
                "condition": {"type": "has_trait", "trait": "loop_trait"},
            }
        )
        game = GameState(validate_game_config(cfg), silent=True)

        self.assertTrue(game.passive_effects.has_trait("silent_steps"))
        self.assertTrue(game.events.evaluate_condition({"type": "has_trait", "trait": "silent_steps"}))
        self.assertFalse(game.passive_effects.has_trait("loop_trait"))
        self.assertFalse(game.passive_effects.has_trait("cold_shield"))

        # Broken item disables passive traits
        game.objects["sneak_boots"]["state"] = STATE_BROKEN
        self.assertFalse(game.passive_effects.has_trait("silent_steps"))

        # Top-level condition-bound passive effect activates with knowledge
        self.assertFalse(game.passive_effects.has_trait("adrenaline"))
        game.add_knowledge("alarm_raised")
        self.assertTrue(game.passive_effects.has_trait("adrenaline"))

        # require_lit and provides_light illuminate dark_vault when carried and lit
        game.location = "dark_vault"
        self.assertTrue(game.is_room_dark("dark_vault"))
        game.objects["glow_charm"]["location"] = LOC_INVENTORY
        self.assertTrue(game.is_room_dark("dark_vault"))
        game.objects["glow_charm"]["lit"] = True
        self.assertTrue(game.passive_effects.has_trait("astral_aura"))
        self.assertFalse(game.is_room_dark("dark_vault"))

    def test_noise_stability_acoustics_and_llm_grounding_integration(self) -> None:
        game = GameState(_minimal_passive_cfg(), silent=True)
        guard = next(n for n in game.npcs if n["id"] == "guard")

        # 0.8 * 0.25 (silent_steps) = 0.20 < noise_min_volume 0.5 -> clock stays 0 & guard unaffected
        game.ai.notify_noise("hub", 0.8)
        self.assertEqual(game.clocks.get_state("noise_alert")["current"], 0)  # type: ignore[index]
        self.assertIsNone((guard.get("memory") or {}).get("last_noise_loc"))

        # Without sneak_boots, noise 0.8 ticks noise_alert clock and alerts guard
        game.objects["sneak_boots"]["location"] = "hub"
        game.ai.notify_noise("hub", 0.8)
        self.assertEqual(game.clocks.get_state("noise_alert")["current"], 1)  # type: ignore[index]
        self.assertEqual(guard["memory"]["last_noise_loc"], "hub")

        # stability_damage_multiplier scales damage_stability (20 * 0.2 = 4)
        game.objects["thermal_coat"]["location"] = LOC_INVENTORY
        game.effects.process({"type": "damage_stability", "value": 20})
        self.assertAlmostEqual(game.stability, 96.0, places=2)

        # acoustic_boost from passive_effects increases AcousticsSystem player tool bonus
        vol_base, _ = game.acoustics.get_audibility_info("dark_vault", "hub", use_player_tools=True)
        game.objects["earpiece"]["location"] = LOC_INVENTORY
        vol_boosted, _ = game.acoustics.get_audibility_info("dark_vault", "hub", use_player_tools=True)
        self.assertGreater(vol_boosted, vol_base)

        # disguise_as, scent, and llm_note appear in English LLM grounding unless player is hidden
        game.objects["wig"]["location"] = LOC_INVENTORY
        guard["location"] = "hub"
        ctx = build_world_context(game, guard)
        self.assertIn("Observable player traits:", ctx)
        self.assertIn("Disguised as: a ship crew member", ctx)
        self.assertIn("Noticeable scent: cheap sea salt and hairspray", ctx)
        self.assertIn("The visitor wears a slightly crooked wig.", ctx)

        game.hidden_in = "bed"
        ctx_hidden = build_world_context(game, guard)
        self.assertNotIn("Observable player traits:", ctx_hidden)

    def test_maupiti_kerosene_can_exposes_scent_trait(self) -> None:
        ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        assert ep1 is not None
        game = GameState(copy.deepcopy(ep1), silent=True)
        self.assertFalse(game.passive_effects.has_trait("smells_of_kerosene"))

        game.objects["kerosene_can"]["location"] = LOC_INVENTORY
        self.assertTrue(game.passive_effects.has_trait("smells_of_kerosene"))
        maguy = next(n for n in game.npcs if n["id"] == "maguy")
        game.location = str(maguy["location"])
        ctx = build_world_context(game, maguy)
        self.assertIn("Observable player traits:", ctx)
        self.assertIn("sharp lamp kerosene", ctx)

    def test_passive_effect_acoustic_boost_works_with_listen_door(self) -> None:
        cfg = _minimal_passive_cfg()
        cfg["rooms"]["hub"]["acoustics"] = {}
        cfg["objects"]["oak_door"] = {
            "id": "oak_door",
            "name": "Eichentür",
            "type": "fixture",
            "location": "hub",
            "linked_exit": "north",
            "openable": True,
            "is_open": False,
            "acoustic_damping": 0.15,
        }
        cfg["objects"]["earpiece"]["location"] = LOC_INVENTORY
        cfg["events"] = [
            {
                "id": "vault_whisper",
                "trigger": "condition",
                "condition": {"type": "location", "value": "hub"},
                "origin_id": "dark_vault",
                "volume": 0.8,
                "sound_msg": "Geheimes Flüstern hinter der Tür.",
            }
        ]
        game = GameState(validate_game_config(cfg), silent=False)
        start_idx = len(game.get_logs())
        ExplorationHandler.listen(game, ["an", "Eichentür", "mit", "Hörverstärker"])
        logs = [entry["text"] for entry in game.get_logs()[start_idx:]]
        self.assertTrue(any("Geheimes Flüstern hinter der Tür." in line for line in logs))


if __name__ == "__main__":
    unittest.main()
