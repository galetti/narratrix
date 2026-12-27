from __future__ import annotations

import copy
from typing import Any
import unittest

from engine.constants import TYPE_FIXTURE, TYPE_ITEM
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader

MAUPITI_EP1: str = "data.modules.maupiti.chapters.ep1_disappearance.config"


def _base_archetype_cfg(**overrides: Any) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "meta": {"title": "Archetype Test", "start_room": "dock", "module": "arch_test"},
        "rooms": {
            "dock": {
                "id": "dock",
                "name": "Dock",
                "desc": "Ein Steg.",
                "extends": "outdoor_room",
                "exits": {},
            }
        },
        "objects": {
            "lantern": {
                "id": "lantern",
                "name": "Laterne",
                "location": "dock",
                "extends": "oil_lantern",
                "fuel": 45,
                "desc": "Eine robuste Öllampe.",
            },
            "window": {
                "id": "window",
                "name": "Fenster",
                "location": "dock",
                "extends": "glass_window",
                "desc": "Ein klares Fenster.",
            },
        },
        "npcs": [
            {
                "id": "watchman",
                "name": "Wächter",
                "location": "dock",
                "extends": "guard_npc",
                "desc": "Ein wachsamer Mann.",
                "dialogue": {"default": {"greeting": "Halt!"}},
            }
        ],
        "events": [],
        "combinations": [],
        "quests": {},
        "narrative_trees": {},
    }
    cfg.update(overrides)
    return cfg


class ArchetypeSystemTests(unittest.TestCase):
    def test_builtin_object_room_and_npc_archetypes_expand_cleanly(self) -> None:
        raw = _base_archetype_cfg()
        validated = validate_game_config(raw)

        dock = validated["rooms"]["dock"]
        self.assertTrue(dock["outdoor"])
        self.assertNotIn("extends", dock)

        lantern = validated["objects"]["lantern"]
        self.assertEqual(lantern["type"], TYPE_ITEM)
        self.assertTrue(lantern["light_source"])
        self.assertEqual(lantern["max_fuel"], 120)
        self.assertEqual(lantern["fuel"], 45)
        self.assertNotIn("extends", lantern)

        window = validated["objects"]["window"]
        self.assertEqual(window["type"], TYPE_FIXTURE)
        self.assertEqual(window["sight"], "clear")
        self.assertTrue(window["transparent"])

        npc = validated["npcs"][0]
        self.assertEqual(npc["behavior_id"], "guard")
        self.assertTrue(npc["can_open_doors"])
        self.assertNotIn("extends", npc)

    def test_chained_and_multiple_inheritance_with_templates(self) -> None:
        cfg = _base_archetype_cfg(
            archetypes={
                "objects": {
                    "base_brass": {"desc": "Messing", "tags": ["metal"], "toughness": 8},
                    "marine_lantern": {"extends": ["oil_lantern", "base_brass"], "weight": 1.1},
                },
                "flat_tag": {"visible_in_dark": True},
            },
            rooms={
                "dock": {
                    "id": "dock",
                    "name": "Dock",
                    "desc": "Dock.",
                    "exits": {"north": "dark_cave"},
                },
                "cave_template": {
                    "template": True,
                    "extends": "dark_interior",
                    "dark_desc": "Stockfinster.",
                },
                "dark_cave": {
                    "id": "dark_cave",
                    "name": "Höhle",
                    "desc": "Eine Höhle.",
                    "extends": "cave_template",
                    "exits": {"south": "dock"},
                },
            },
            objects={
                "tmpl_item": {
                    "template": True,
                    "extends": "marine_lantern",
                    "fuel": 77,
                },
                "captain_lamp": {
                    "id": "captain_lamp",
                    "name": "Kapitänslampe",
                    "location": "dock",
                    "extends": ["tmpl_item", "flat_tag"],
                },
            },
            npcs=[
                {
                    "id": "npc_base",
                    "template": True,
                    "extends": "routine_npc",
                    "orders": {"enabled": True, "allowed": ["move", "follow"]},
                },
                {
                    "id": "sailor",
                    "name": "Matrose",
                    "location": "dock",
                    "extends": "npc_base",
                    "orders": {"max_suspicion": 60},
                    "desc": "Ein Seemann.",
                    "dialogue": {"default": {"greeting": "Ahoi!"}},
                },
            ],
        )
        validated = validate_game_config(cfg)

        # template: True entries are stripped from materialized rooms/objects/npcs
        self.assertNotIn("cave_template", validated["rooms"])
        self.assertNotIn("tmpl_item", validated["objects"])
        self.assertEqual([n["id"] for n in validated["npcs"]], ["sailor"])

        # Deep dict merge preserves parent orders + overrides
        sailor = validated["npcs"][0]
        self.assertEqual(sailor["behavior_id"], "routine")
        self.assertEqual(sailor["orders"], {"enabled": True, "allowed": ["move", "follow"], "max_suspicion": 60})

        lamp = validated["objects"]["captain_lamp"]
        self.assertEqual(lamp["fuel"], 77)
        self.assertEqual(lamp["max_fuel"], 120)
        self.assertEqual(lamp["weight"], 1.1)
        self.assertTrue(lamp["visible_in_dark"])
        self.assertEqual(lamp["toughness"], 8)
        self.assertNotIn("template", lamp)
        self.assertNotIn("extends", lamp)

        dark_cave = validated["rooms"]["dark_cave"]
        self.assertTrue(dark_cave["dark"])
        self.assertEqual(dark_cave["dark_desc"], "Stockfinster.")

    def test_unknown_archetype_invalid_extends_and_cycles_raise_configuration_error(self) -> None:
        with self.assertRaises(ConfigurationError):
            validate_game_config(
                _base_archetype_cfg(
                    objects={
                        "bad_obj": {
                            "id": "bad_obj",
                            "name": "Bad",
                            "location": "dock",
                            "extends": "does_not_exist",
                        }
                    }
                )
            )

        with self.assertRaises(ConfigurationError):
            validate_game_config(
                _base_archetype_cfg(
                    archetypes={
                        "objects": {
                            "a": {"extends": "b"},
                            "b": {"extends": "a"},
                        }
                    },
                    objects={
                        "cyc": {"id": "cyc", "name": "Cyc", "location": "dock", "extends": "a"}
                    },
                )
            )

        with self.assertRaises(ConfigurationError):
            validate_game_config(
                _base_archetype_cfg(
                    archetypes={"objects": {"self_ref": {"extends": "self_ref"}}},
                    objects={
                        "self_obj": {
                            "id": "self_obj",
                            "name": "Self",
                            "location": "dock",
                            "extends": "self_ref",
                        }
                    },
                )
            )

        with self.assertRaises(ConfigurationError):
            validate_game_config(
                _base_archetype_cfg(
                    objects={
                        "wrong_type": {
                            "id": "wrong_type",
                            "name": "Wrong",
                            "location": "dock",
                            "extends": 123,
                        }
                    }
                )
            )

    def test_story_loader_merges_common_and_chapter_archetypes(self) -> None:
        ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        assert ep1 is not None
        bob_door = copy.deepcopy(ep1["objects"]["bob_cabin_door"])
        anton_door = copy.deepcopy(ep1["objects"]["anton_cabin_door"])
        roy_porthole = copy.deepcopy(ep1["objects"]["roy_porthole"])

        for door in (bob_door, anton_door):
            self.assertEqual(door["type"], TYPE_FIXTURE)
            self.assertFalse(door["is_open"])
            self.assertFalse(door["is_locked"])
            self.assertTrue(door["persist_across_chapters"])
            self.assertEqual(door["acoustic_damping"], 0.25)
            self.assertNotIn("extends", door)

        self.assertEqual(roy_porthole["type"], TYPE_FIXTURE)
        self.assertEqual(roy_porthole["sight"], "peek")
        self.assertEqual(roy_porthole["acoustic_closed"], 0.25)
        self.assertEqual(roy_porthole["acoustic_open"], 0.25)
        self.assertNotIn("extends", roy_porthole)


if __name__ == "__main__":
    unittest.main()
