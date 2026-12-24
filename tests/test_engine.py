from __future__ import annotations

import ast
import copy
import os
from pathlib import Path
from typing import Any
import unittest
from unittest.mock import patch

from engine.action_dispatcher import ActionDispatcher
from engine.analysis import generate_future_matrix, validate_quest_state_graph
from engine.constants import LOC_VOID, TYPE_FIXTURE
from engine.game_state import GameState
from engine.handlers.dialogue import DialogueHandler
from engine.handlers.exploration import ExplorationHandler
from engine.handlers.inventory import InventoryHandler
from engine.handlers.mechanics import MechanicsHandler
from engine.handlers.movement import MovementHandler
from engine.handlers.system import SystemHandler
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader
from engine.strings import Texts
from engine.ui import AssetLoader, RichTextRenderer, load_system_config


EP0: str = "data.modules.test_lab.chapters.sandbox.config"
EP0_ARRIVAL: str = "data.modules.deep_zero.chapters.ep0_arrival.config"
EP1: str = "data.modules.deep_zero.chapters.ep1_deep_zero.config"
EP2: str = "data.modules.deep_zero.chapters.ep2_habitat_sector.config"
EP3: str = "data.modules.deep_zero.chapters.ep3_reactor_core.config"
MAUPITI_EP1: str = "data.modules.maupiti.chapters.ep1_disappearance.config"


class NarratrixEngineTests(unittest.TestCase):
    ep0: dict[str, Any]
    ep0_arrival: dict[str, Any]
    ep1: dict[str, Any]
    ep2: dict[str, Any]
    ep3: dict[str, Any]
    maupiti_ep1: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep0 = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep0_arrival = StoryLoader.load_chapter(EP0_ARRIVAL, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        ep2 = StoryLoader.load_chapter(EP2, raise_on_error=True)
        ep3 = StoryLoader.load_chapter(EP3, raise_on_error=True)
        maupiti_ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        assert (
            ep0 is not None
            and ep0_arrival is not None
            and ep1 is not None
            and ep2 is not None
            and ep3 is not None
            and maupiti_ep1 is not None
        )
        cls.ep0 = ep0
        cls.ep0_arrival = ep0_arrival
        cls.ep1 = ep1
        cls.ep2 = ep2
        cls.ep3 = ep3
        cls.maupiti_ep1 = maupiti_ep1

    def test_chapters_validate_and_intro_is_loaded(self) -> None:
        validate_game_config(copy.deepcopy(self.ep0))
        validate_game_config(copy.deepcopy(self.ep0_arrival))
        validate_game_config(copy.deepcopy(self.ep1))
        validate_game_config(copy.deepcopy(self.ep2))
        validate_game_config(copy.deepcopy(self.ep3))
        validate_game_config(copy.deepcopy(self.maupiti_ep1))
        self.assertEqual(validate_quest_state_graph(self.maupiti_ep1), [])
        maupiti_ep3 = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep3_finale.config",
            raise_on_error=True,
        )
        assert maupiti_ep3 is not None
        validate_game_config(copy.deepcopy(maupiti_ep3))
        self.assertEqual(validate_quest_state_graph(maupiti_ep3), [])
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

    def test_rusty_flow_respects_height_updates_quest_and_stops_noise(self) -> None:
        game = GameState(self.ep1)
        game.events.trigger_event_by_id("quest_start_rusty")
        game.location = "room_outer_waste"
        game.objects["tool_wrench"]["location"] = "inventory"
        rusty = next(npc for npc in game.npcs if npc["id"] == "rusty")

        MechanicsHandler.break_(game, ["Rusty", "mit", "Rohrzange"])
        self.assertEqual(rusty["state"], "malfunction")
        self.assertIn("Ebene 2", game.logs[-1]["text"])

        game.elevation = 2
        MechanicsHandler.break_(game, ["Rusty", "mit", "Rohrzange"])
        self.assertEqual(rusty["state"], "disabled")
        self.assertEqual(game.quests.states["noise_pollution"]["stage"], 1)
        state_logs = [
            entry
            for entry in game.logs
            if "Rusty" in entry["text"] and "wirkt verändert" in entry["text"]
        ]
        self.assertEqual(len(state_logs), 1)

        log_start = len(game.logs)
        game.tick(1)
        self.assertFalse(
            any("KRK-KLONG" in entry["text"] for entry in game.logs[log_start:])
        )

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

    def test_idle_npc_does_not_investigate_noise(self) -> None:
        game = GameState(self.ep1, silent=True)
        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        for _ in range(5):
            game.tick(1)
        self.assertEqual(sato["location"], "room_inner_corridor_north")

    def test_hidden_dialogue_topic_cannot_bypass_visibility(self) -> None:
        game = GameState(self.ep1)
        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        sato["dialogue"]["working"]["secret"] = {
            "hidden": True,
            "text": "Geheimnis",
            "effect": {"type": "learn", "fact": "secret_learned"},
        }
        game.dialogue_system.start_dialogue(sato)

        DialogueHandler.step(game, "secret")

        self.assertNotIn("secret_learned", game.knowledge)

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

    def test_ep0_resonance_puzzle_end_to_end(self) -> None:
        game = GameState(self.ep0)
        self.assertEqual(game.quests.states["core_calibration"]["status"], "active")
        self.assertEqual(game.quests.states["core_calibration"]["stage"], 0)

        # 1. Greifzange & Akustik-Stethoskop im central_hub nehmen
        InventoryHandler.take(game, ["Greifzange"])
        InventoryHandler.take(game, ["Akustik-Stethoskop"])
        self.assertEqual(game.objects["grabber"]["location"], "inventory")
        self.assertEqual(game.objects["acoustic_scanner"]["location"], "inventory")

        # 2. In die Testkammer gehen; Zugangskarte mit Greifzange von Ebene 2 holen
        MovementHandler.handle(game, ["north"])
        self.assertEqual(game.location, "test_chamber")
        InventoryHandler.take(game, ["Zugangskarte", "mit", "Greifzange"])
        self.assertEqual(game.objects["access_card"]["location"], "inventory")

        # 3. Flüssigkeit kann nicht genommen werden; Glasphiole ist zerbrechlich
        InventoryHandler.take(game, ["Kühlmittel-Pfütze"])
        self.assertNotEqual(game.objects["coolant_pool"]["location"], "inventory")
        MechanicsHandler.break_(game, ["Glasphiole"])
        self.assertEqual(game.objects["glass_vial"]["state"], "broken")

        # 4. Schlüssel nehmen, Gefahrgut-Spind öffnen, Verstecken testen
        InventoryHandler.take(game, ["roter", "Schlüssel"])
        InventoryHandler.take(game, ["blauer", "Schlüssel"])
        MechanicsHandler.open(game, ["Gefahrgut-Spind"])
        self.assertTrue(game.objects["hazard_locker"]["is_open"])

        ExplorationHandler.hide(game, ["Gefahrgut-Spind"])
        self.assertEqual(game.hidden_in, "hazard_locker")
        MovementHandler.handle(game, ["raus"])
        self.assertIsNone(game.hidden_in)

        # 5. Kryo-Kapsel & Energiezelle aus dem Spind nehmen; Kapsel im Schmelzofen auftauen
        InventoryHandler.take(game, ["Kryo-Kapsel"])
        InventoryHandler.take(game, ["Energiezelle"])
        MechanicsHandler.use(game, ["Kryo-Kapsel", "mit", "Schmelzofen"])
        self.assertEqual(game.objects["calibration_weight"]["location"], "inventory")
        self.assertEqual(game.quests.states["core_calibration"]["stage"], 1)

        # 6. Scheue Wartungsdrohne mit Energiezelle füttern -> Resonanz-Frequenz lernen
        shy_drone = next(npc for npc in game.npcs if npc["id"] == "shy_drone")
        game.location = shy_drone["location"]
        InventoryHandler.give(game, ["Energiezelle", "an", "Wartungsdrohne"])
        self.assertIn("knows_resonance_tuning", game.knowledge)
        self.assertEqual(shy_drone["state"], "friendly")
        self.assertEqual(game.quests.states["core_calibration"]["stage"], 2)

        # 7. Zurück in die Testkammer, Sicherheits-Schott öffnen und Tresorraum betreten
        game.location = "test_chamber"
        MechanicsHandler.open(game, ["Sicherheits-Schott"])
        self.assertTrue(game.objects["security_door"]["is_open"])
        MovementHandler.handle(game, ["east"])
        self.assertEqual(game.location, "vault_room")

        # 8. Präzisionswaage mit exakt 2.50 kg (1.50 kg Eichgewicht + 1.00 kg blauer Schlüssel) beladen
        MechanicsHandler.put(game, ["Eichgewicht", "auf", "Präzisionswaage"])
        self.assertFalse(game.objects["resonance_vault"]["is_open"])
        MechanicsHandler.put(game, ["blauer", "Schlüssel", "auf", "Präzisionswaage"])
        self.assertTrue(game.objects["resonance_vault"]["is_open"])
        self.assertEqual(game.objects["resonance_core"]["location"], "vault_room")
        self.assertEqual(game.quests.states["core_calibration"]["stage"], 3)

        # 9. Resonanz-Kern nehmen, reparieren und im Zentral-Terminal einsetzen
        InventoryHandler.take(game, ["Resonanz-Kern"])
        MechanicsHandler.fix(game, ["Resonanz-Kern", "mit", "Greifzange"])
        self.assertEqual(game.objects["resonance_core"]["state"], "normal")

        game.location = "central_hub"
        MechanicsHandler.use(game, ["Resonanz-Kern", "mit", "Zentral-Terminal"])
        self.assertEqual(
            game.quests.states["core_calibration"]["status"], "completed"
        )
        self.assertIn("lab_stabilized", game.knowledge)

    def test_ep0_sabotage_eavesdropping_puzzle_end_to_end(self) -> None:
        game = GameState(self.ep0)

        # 1. Akustik-Glas im central_hub nehmen
        InventoryHandler.take(game, ["Akustik-Glas"])
        self.assertEqual(game.objects["amplifying_glass"]["location"], "inventory")

        # 2. In den Maschinenraum (lower_deck) gehen und den schweren Türkeil holen
        MovementHandler.handle(game, ["down"])
        self.assertEqual(game.location, "lower_deck")
        InventoryHandler.take(game, ["Schwerer", "Türkeil"])
        self.assertEqual(game.objects["door_wedge"]["location"], "inventory")

        # 3. Zurück in den Hub und nach Westen in den Sicherheits-Vorraum gehen
        MovementHandler.handle(game, ["up"])
        self.assertEqual(game.location, "central_hub")
        MovementHandler.handle(game, ["west"])
        self.assertEqual(game.location, "briefing_anteroom")
        self.assertIn("investigate_sabotage", game.quests.states)
        self.assertEqual(game.quests.states["investigate_sabotage"]["stage"], 0)

        # 4. Versuch, an der geschlossenen Schallschutztür zu lauschen (Schallisolierung dämpft 100%)
        ExplorationHandler.listen(game, ["an", "Schallschutztür", "mit", "Akustik-Glas"])
        self.assertNotIn("sabotage_plan_uncovered", game.knowledge)

        # 5. Türkeil an der Schallschutztür anwenden -> Tür verkeilt sich offen, Alarm feuert, Rauswurf in den Hub!
        MechanicsHandler.use(game, ["Schwerer", "Türkeil", "an", "Schallschutztür"])
        self.assertTrue(game.objects["soundproof_door"]["is_open"])
        self.assertTrue(game.objects["soundproof_door"]["jammed"])
        self.assertEqual(game.location, "central_hub")
        self.assertFalse(game.objects["anteroom_door"]["is_open"])
        self.assertTrue(game.objects["anteroom_door"]["is_locked"])
        self.assertEqual(game.quests.states["investigate_sabotage"]["stage"], 1)

        # 6. Versuch, wieder in den Vorraum zu gehen: versperrt!
        MovementHandler.handle(game, ["west"])
        self.assertEqual(game.location, "central_hub")

        # 7. An der Vorraum-Tür lauschen mit dem Akustik-Glas -> Sabotagepläne aufgedeckt!
        ActionDispatcher.dispatch(game, "lausche", ["an", "Vorraum-Tür", "mit", "Akustik-Glas"])
        self.assertIn("sabotage_plan_uncovered", game.knowledge)
        self.assertEqual(
            game.quests.states["investigate_sabotage"]["status"], "completed"
        )
        axiom = next(n for n in game.npcs if n["id"] == "evaluator_droid")
        visible_axiom, _ = game.dialogue_system.get_visible_topics(axiom)
        self.assertIn("sabotage_report", [t[0] for t in visible_axiom])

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
        self.assertIn(Texts.MOVE_NO_WAY.format(target="north"), logs_after_parse)
        self.assertIsNone(maupiti_game.disambiguation)

        start_idx = len(maupiti_game.logs)
        ActionDispatcher.dispatch(maupiti_game, "n", [])
        logs_after_dispatch = [e["text"] for e in maupiti_game.logs[start_idx:]]
        self.assertIn(Texts.MOVE_NO_WAY.format(target="north"), logs_after_dispatch)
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
        self.assertIn(Texts.MOVE_NO_WAY.format(target="north"), logs_after_n)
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

    def test_ep1_npcs_and_maintenance_shaft_visible_and_interactive(self) -> None:
        game = GameState(self.ep1)
        parser = SpacyParser(game)

        parser.parse("e")
        self.assertEqual(game.location, "room_inner_corridor_north")
        self.assertIn("Dr. Sato", game.get_snapshot()["present_npcs"])
        self.assertTrue(any("Personen: Dr. Sato" in e["text"] for e in game.logs))

        parser.parse("nimm rohrzange")
        parser.parse("e")
        parser.parse("e")
        self.assertEqual(game.location, "room_outer_waste")
        self.assertIn(
            "Rusty (MK-1 Bot) (oben auf Ebene 2)",
            game.get_snapshot()["present_npcs"],
        )

        parser.parse("klettere wartungsleiter")
        self.assertEqual(game.elevation, 2)
        self.assertIn("Rusty (MK-1 Bot)", game.get_snapshot()["present_npcs"])
        parser.parse("untersuche wartungsschacht")
        self.assertTrue(
            any("Wartungsbot 'Rusty'" in e["text"] for e in game.logs[-3:])
        )
        parser.parse("betrete schacht")
        self.assertEqual(game.elevation, 2)

    def test_ep2_habitat_sector_end_to_end(self) -> None:
        game = GameState(self.ep2)
        parser = SpacyParser(game)

        # 1. Start in der Schleuse; Intro-Meldung empfangen
        self.assertEqual(game.location, "quarters_airlock")
        self.assertTrue(any("Habitat-Schleuse" in e["text"] for e in game.logs))

        # 2. In die Lounge gehen; Scrubber MK-2 sehen
        parser.parse("o")
        self.assertEqual(game.location, "living_commons")
        self.assertIn("Scrubber (MK-2)", game.get_snapshot()["present_npcs"])

        # 3. Quartiertür mit Quartierschlüssel öffnen, ins Quartier 4B gehen und Dichtungsband nehmen
        parser.parse("öffne quartiertür")
        self.assertTrue(game.objects["cabin_door"]["is_open"])
        parser.parse("s")
        self.assertEqual(game.location, "crew_cabin_thorne")
        parser.parse("nimm dichtungsband")
        self.assertEqual(game.objects["sealant_tape"]["location"], "inventory")

        # 4. In die Biosphäre gehen
        parser.parse("n")
        self.assertEqual(game.location, "living_commons")
        parser.parse("n")
        self.assertEqual(game.location, "hydroponics_bay")
        self.assertIn("Dr. Elena Vance", game.get_snapshot()["present_npcs"])

        # 5. Quest starten via Dialog & Lösungsthema in "waiting" prüfen
        parser.parse("rede mit vance")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "1")
        self.assertEqual(game.quests.states["biosphere_pressure"]["status"], "active")
        vance = next(npc for npc in game.npcs if npc["id"] == "dr_vance")
        visible_topics, _ = game.dialogue_system.get_visible_topics(vance)
        self.assertIn("solution", [t[0] for t in visible_topics])
        DialogueHandler.step(game, "ende")

        # 6. Negativtest: Vom Boden (Ebene 0) darf Ventil auf Ebene 2 nicht erreichbar sein
        parser.parse("benutze omni-tool mit ventil")
        self.assertNotIn("valve_calibrated", game.knowledge)

        # Auf Ebene 2 klettern
        parser.parse("klettere service-leiter")
        self.assertEqual(game.elevation, 2)

        # 7. Dampfleitung zuerst versiegeln -> Vance darf noch NICHT "relieved" sein
        parser.parse("benutze dichtungsband mit dampfleitung")
        self.assertIn("steam_fixed", game.knowledge)
        self.assertNotEqual(vance["state"], "relieved")

        # Ventil kalibrieren -> beide Bedingungen erfüllt, Vance wird "relieved", Stage 2
        parser.parse("benutze omni-tool mit ventil")
        self.assertIn("valve_calibrated", game.knowledge)
        self.assertEqual(vance["state"], "relieved")
        self.assertEqual(game.quests.states["biosphere_pressure"]["stage"], 2)

        # 8. Hinabsteigen und Belohnung über regulären Dialog erhalten (Übergang in Episode 3)
        parser.parse("klettere runter")
        self.assertEqual(game.elevation, 0)

        parser.parse("rede mit vance")
        DialogueHandler.step(game, "1")

        self.assertEqual(game.objects["core_access_chip"]["location"], "inventory")
        self.assertEqual(game.quests.states["biosphere_pressure"]["status"], "completed")
        self.assertEqual(game.pending_chapter_load, EP3)
        self.assertFalse(game.game_over)

    def test_ep3_reactor_core_end_to_end(self) -> None:
        game = GameState(self.ep3)
        parser = SpacyParser(game)

        # 1. Start auf der Zugangsbrücke; Intro-Log, Drohne Aegis und glitched C.O.R.E. während Reaktorkrise
        self.assertEqual(game.location, "reactor_bridge")
        self.assertIn("Aegis (MK-3)", game.get_snapshot()["present_npcs"])
        core = next(npc for npc in game.npcs if npc["id"] == "core_ai")
        self.assertEqual(core["state"], "glitched")
        self.assertEqual(core["img"], "face_ai_glitch")

        # 2. In den Leitstand gehen, mit Dr. Sato sprechen und Isolierhandschuhe nehmen
        parser.parse("o")
        self.assertEqual(game.location, "control_room")
        self.assertIn("Dr. Sato", game.get_snapshot()["present_npcs"])

        # Quest via regulärem Dialog starten & Lösungsthema in "waiting" prüfen
        parser.parse("rede mit sato")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "1")
        self.assertEqual(game.quests.states["reactor_overdrive"]["status"], "active")
        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        visible_topics, _ = game.dialogue_system.get_visible_topics(sato)
        self.assertIn("solution", [t[0] for t in visible_topics])
        DialogueHandler.step(game, "ende")

        # Negativtest: Steuerkonsole darf vor Kühlung des Kerns nicht stabilisiert werden können
        parser.parse("benutze omni-tool mit steuerkonsole")
        self.assertNotIn("core_stabilized", game.knowledge)

        parser.parse("nimm isolierhandschuhe")
        self.assertEqual(game.objects["insulating_gloves"]["location"], "inventory")

        # 3. Zurück zur Brücke, Sicherheitsgitter mit Chip öffnen und ins Kryo-Kühllager
        parser.parse("w")
        self.assertEqual(game.location, "reactor_bridge")
        parser.parse("öffne sicherheitsgitter")
        self.assertTrue(game.objects["security_gate"]["is_open"])
        parser.parse("n")
        self.assertEqual(game.location, "coolant_depot")

        # Kryo-Kühlkanister nehmen
        parser.parse("nimm kühlkanister")
        self.assertEqual(game.objects["cryo_canister"]["location"], "inventory")

        # 4. Nach Süden zur Brücke, dann nach Süden in die Reaktorkammer
        parser.parse("s")
        self.assertEqual(game.location, "reactor_bridge")
        parser.parse("s")
        self.assertEqual(game.location, "reactor_chamber")

        # 5. Auf Ebene 2 klettern
        parser.parse("klettere injektor-leiter")
        self.assertEqual(game.elevation, 2)

        # 6. Kühlkanister an den Injektor-Verteiler anschließen
        parser.parse("benutze kühlkanister mit verteiler")
        self.assertIn("core_cooled", game.knowledge)

        # 7. Hinabsteigen, zurück zur Brücke und in den Leitstand
        parser.parse("klettere runter")
        self.assertEqual(game.elevation, 0)
        parser.parse("n")
        self.assertEqual(game.location, "reactor_bridge")
        parser.parse("o")
        self.assertEqual(game.location, "control_room")

        # 8. Steuerkonsole mit dem Omni-Tool kalibrieren -> Kern stabilisiert, C.O.R.E. wieder calm
        parser.parse("benutze omni-tool mit steuerkonsole")
        self.assertIn("core_stabilized", game.knowledge)
        self.assertEqual(game.quests.states["reactor_overdrive"]["stage"], 3)
        self.assertEqual(core["state"], "online")
        self.assertEqual(core["img"], "face_ai_calm")

        # 9. Dr. Sato überreicht den Generalschlüssel per Dialog und das Spiel endet siegreich
        parser.parse("rede mit sato")
        DialogueHandler.step(game, "1")

        self.assertEqual(game.objects["master_station_key"]["location"], "inventory")
        self.assertEqual(game.quests.states["reactor_overdrive"]["status"], "completed")
        self.assertTrue(game.game_over)

    def test_module_discovery_isolation_and_assets(self) -> None:
        modules = StoryLoader.discover_modules()
        self.assertIn("test_lab", modules)
        self.assertIn("deep_zero", modules)
        self.assertEqual(StoryLoader.resolve_start_chapter("test_lab"), EP0)
        self.assertEqual(StoryLoader.resolve_start_chapter("deep_zero"), EP0_ARRIVAL)

        # Testlab darf keinen Sci-Fi-Common-Layer erben und trägt eigenes Theme/Assets
        self.assertEqual(self.ep0["theme"], "lab")
        self.assertIsNone(self.ep0["common_module"])
        self.assertFalse(
            any(ev.get("id") == "evt_global_ambience" for ev in self.ep0["narrative_matrix"])
        )

        # Deep Zero erhält seinen eigenen Common-Layer und kapitel-spezifische Themes
        self.assertEqual(self.ep1["theme"], "deep_zero")
        self.assertEqual(self.ep2["theme"], "habitat")
        self.assertEqual(self.ep3["theme"], "reactor")
        self.assertTrue(
            any(ev.get("id") == "evt_global_ambience" for ev in self.ep1["narrative_matrix"])
        )

        loader = AssetLoader(self.ep0["asset_dir"])
        self.assertIsNotNone(loader._find_image_path("hub_main"))
        self.assertIsNone(loader._find_image_path("scifi_bridge"))
        loader.set_base_dir(self.ep1["asset_dir"])
        self.assertIsNotNone(loader._find_image_path("scifi_bridge"))
        self.assertIsNone(loader._find_image_path("hub_main"))

    def test_deep_zero_ep1_to_ep3_chained_campaign(self) -> None:
        # Episode 1 starten, abschließen und Übergang nach Episode 2 auslösen
        game1 = GameState(self.ep1)
        parser1 = SpacyParser(game1)
        parser1.parse("o")
        game1.events.trigger_event_by_id("quest_start_rusty")
        sato1 = next(npc for npc in game1.npcs if npc["id"] == "sato")
        visible_sato1, _ = game1.dialogue_system.get_visible_topics(sato1)
        self.assertIn("solution", [t[0] for t in visible_sato1])
        parser1.parse("nimm rohrzange")
        parser1.parse("o")
        parser1.parse("o")
        parser1.parse("klettere wartungsleiter")
        parser1.parse("benutze rohrzange mit rusty")
        sato1 = next(npc for npc in game1.npcs if npc["id"] == "sato")
        reward1 = sato1["dialogue"]["grateful"]["reward"]
        assert isinstance(reward1, dict)
        game1.effects.process(reward1["effect"], context_npc=sato1)
        self.assertEqual(game1.pending_chapter_load, EP2)

        # Übergang in Episode 2 mit übertragenem Inventar und Zustand
        ep2_cfg = StoryLoader.load_chapter(game1.pending_chapter_load, raise_on_error=True)
        assert ep2_cfg is not None
        game2 = GameState(ep2_cfg, transfer_state=game1.export_transfer_state())
        self.assertNotIn("ep2_quest_started", game2.knowledge)
        self.assertEqual(game2.objects["keycard_quarters"]["location"], "inventory")
        self.assertEqual(game2.objects["tool_omni"]["location"], "inventory")
        self.assertEqual(game2.objects["parents_photo"]["location"], "inventory")
        self.assertIn("id-karte", game2.objects["keycard_quarters"]["aliases"])

        parser2 = SpacyParser(game2)
        parser2.parse("o")
        parser2.parse("öffne quartiertür")
        parser2.parse("s")
        parser2.parse("nimm dichtungsband")
        parser2.parse("n")
        parser2.parse("n")
        game2.events.trigger_event_by_id("event_quest_start")
        parser2.parse("klettere service-leiter")
        parser2.parse("benutze omni-tool mit ventil")
        parser2.parse("benutze dichtungsband mit dampfleitung")
        parser2.parse("klettere runter")
        vance = next(npc for npc in game2.npcs if npc["id"] == "dr_vance")
        reward2 = vance["dialogue"]["relieved"]["reward"]
        assert isinstance(reward2, dict)
        game2.effects.process(reward2["effect"], context_npc=vance)
        self.assertEqual(game2.pending_chapter_load, EP3)

        # Übergang in Episode 3 mit übertragenem Reaktorchip
        ep3_cfg = StoryLoader.load_chapter(game2.pending_chapter_load, raise_on_error=True)
        assert ep3_cfg is not None
        game3 = GameState(ep3_cfg, transfer_state=game2.export_transfer_state())
        self.assertNotIn("ep3_quest_started", game3.knowledge)
        self.assertEqual(game3.objects["core_access_chip"]["location"], "inventory")
        self.assertEqual(game3.objects["tool_omni"]["location"], "inventory")
        self.assertEqual(game3.objects["keycard_quarters"]["location"], "inventory")

        parser3 = SpacyParser(game3)
        parser3.parse("o")
        game3.events.trigger_event_by_id("event_quest_start")
        parser3.parse("nimm isolierhandschuhe")
        parser3.parse("w")
        parser3.parse("öffne sicherheitsgitter")
        parser3.parse("n")
        parser3.parse("nimm kühlkanister")
        parser3.parse("s")
        parser3.parse("s")
        parser3.parse("klettere injektor-leiter")
        parser3.parse("benutze kühlkanister mit verteiler")
        parser3.parse("klettere runter")
        parser3.parse("n")
        parser3.parse("o")
        parser3.parse("benutze omni-tool mit steuerkonsole")
        sato3 = next(npc for npc in game3.npcs if npc["id"] == "sato")
        reward3 = sato3["dialogue"]["celebrating"]["reward"]
        assert isinstance(reward3, dict)
        game3.effects.process(reward3["effect"], context_npc=sato3)

        self.assertEqual(game3.objects["master_station_key"]["location"], "inventory")
        self.assertEqual(game3.quests.states["reactor_overdrive"]["status"], "completed")
        self.assertTrue(game3.game_over)

    def test_hidden_dialogue_keyword_matching_respects_condition(self) -> None:
        game = GameState(self.ep1)
        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        sato["dialogue"]["working"]["secret_kw"] = {
            "hidden": True,
            "keywords": ["geheimwort"],
            "condition": "unlock_kw",
            "text": "Geheimnis gelüftet",
            "effect": {"type": "learn", "fact": "secret_kw_learned"},
        }
        game.dialogue_system.start_dialogue(sato)
        visible, _ = game.dialogue_system.get_visible_topics(sato)
        self.assertNotIn("secret_kw", [t[0] for t in visible])

        # Condition noch nicht erfüllt -> Keyword darf nicht auslösen
        DialogueHandler.step(game, "sag mir das geheimwort")
        self.assertNotIn("secret_kw_learned", game.knowledge)

        # Condition erfüllt -> Keyword löst versteckte Option aus
        game.add_knowledge("unlock_kw")
        DialogueHandler.step(game, "sag mir das geheimwort")
        self.assertIn("secret_kw_learned", game.knowledge)

    def test_ep3_rusty_absent_when_not_repaired_in_ep2(self) -> None:
        ep3_cfg = StoryLoader.load_chapter(EP3, raise_on_error=True)
        assert ep3_cfg is not None
        game3 = GameState(ep3_cfg)
        game3.tick(1)
        rusty = next(npc for npc in game3.npcs if npc["id"] == "rusty")
        self.assertEqual(rusty["location"], LOC_VOID)

    def test_deep_zero_rusty_core_easter_egg_ep2_to_ep3(self) -> None:
        ep2_cfg = StoryLoader.load_chapter(EP2, raise_on_error=True)
        assert ep2_cfg is not None
        game2 = GameState(ep2_cfg)
        parser2 = SpacyParser(game2)

        rusty2 = next(npc for npc in game2.npcs if npc["id"] == "rusty")
        self.assertEqual(rusty2["location"], "quarters_airlock")
        self.assertEqual(rusty2["state"], "disabled")

        # Vor Reparatur: Befehle werden verweigert
        parser2.parse("Rusty, folge mir")
        self.assertIsNone(rusty2.get("active_order"))

        # Ersatz-Servomotor in der Biosphäre holen und Rusty reparieren
        parser2.parse("o")
        parser2.parse("n")
        parser2.parse("nimm ersatz-servomotor")
        parser2.parse("s")
        parser2.parse("w")
        parser2.parse("benutze ersatz-servomotor mit rusty")
        self.assertIn("rusty_repaired", game2.knowledge)
        self.assertEqual(rusty2["state"], "repaired")

        # Nach Reparatur, aber vor C.O.R.E.-Übernahme: Befehle weiterhin verweigert
        parser2.parse("Rusty, folge mir")
        self.assertIsNone(rusty2.get("active_order"))

        # Geheime Gesprächsoption bei C.O.R.E. per Keyword auslösen
        core2 = next(npc for npc in game2.npcs if npc["id"] == "core_ai")
        parser2.parse("rede mit core")
        self.assertTrue(game2.dialogue_active)
        visible_core, _ = game2.dialogue_system.get_visible_topics(core2)
        self.assertNotIn("takeover_rusty", [t[0] for t in visible_core])

        DialogueHandler.step(game2, "Kannst du Rusty übernehmen?")
        self.assertIn("rusty_core_linked", game2.knowledge)
        self.assertEqual(rusty2["state"], "core_linked")
        DialogueHandler.step(game2, "tschüss")
        self.assertFalse(game2.dialogue_active)

        # Befehle funktionieren nun: folgen, kommentieren, scannen, bleiben
        parser2.parse("Rusty, folge mir")
        self.assertEqual(rusty2.get("active_order"), {"type": "follow", "target": "player"})
        parser2.parse("o")
        parser2.parse("warte")
        self.assertEqual(rusty2["location"], "living_commons")
        self.assertTrue(any("Scrubber MK-2" in entry["text"] for entry in game2.get_logs()))

        parser2.parse("Rusty, scanne")
        self.assertIn("rusty_ep2_scanned", game2.knowledge)

        parser2.parse("Rusty, bleib hier")
        self.assertEqual(rusty2.get("active_order"), {"type": "stay"})
        parser2.parse("n")
        self.assertEqual(rusty2["location"], "living_commons")

        # Übergang in Episode 3: Rusty erscheint auf der Brücke und erhält das NPU-Upgrade
        ep3_cfg = StoryLoader.load_chapter(EP3, raise_on_error=True)
        assert ep3_cfg is not None
        game3 = GameState(ep3_cfg, transfer_state=game2.export_transfer_state())
        parser3 = SpacyParser(game3)
        rusty3 = next(npc for npc in game3.npcs if npc["id"] == "rusty")
        core3 = next(npc for npc in game3.npcs if npc["id"] == "core_ai")

        game3.tick(1)
        self.assertEqual(rusty3["location"], "reactor_bridge")
        self.assertEqual(rusty3["state"], "core_linked")
        self.assertEqual(core3["state"], "glitched")

        parser3.parse("warte")
        self.assertTrue(any("Aegis MK-3" in entry["text"] for entry in game3.get_logs()))

        parser3.parse("Rusty, folge mir")
        parser3.parse("o")
        parser3.parse("nimm npu-platine")
        parser3.parse("warte")
        self.assertEqual(rusty3["location"], "control_room")

        parser3.parse("benutze npu-platine mit rusty")
        self.assertIn("rusty_npu_upgraded", game3.knowledge)
        self.assertEqual(rusty3["state"], "core_npu")
        self.assertEqual(core3["state"], "online")

        parser3.parse("Rusty, scanne")
        self.assertIn("rusty_ep3_npu_scanned", game3.knowledge)

    def test_ep0_arrival_two_day_calm_intro_end_to_end(self) -> None:
        game = GameState(self.ep0_arrival)
        parser = SpacyParser(game)

        # Tag 1: Ankunft in Hangar Bay 4 & Gespräch mit Dr. Sato
        self.assertEqual(game.location, "hangar_bay_4")
        parser.parse("rede mit sato")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "1")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep0_met_sato", game.knowledge)
        self.assertEqual(game.objects["station_datapad"]["location"], "inventory")

        # Kantine besuchen & Mira kennenlernen
        parser.parse("o")
        parser.parse("s")
        self.assertTrue(any("Mira" in entry["text"] for entry in game.get_logs()))

        # Labor: falsches Gewicht prüfen, dann exakt 2.00 kg auf die Waage legen
        parser.parse("n")
        parser.parse("o")
        parser.parse("nimm gewicht alpha")
        parser.parse("lege gewicht alpha auf waage")
        self.assertNotIn("ep0_lab_calibrated", game.knowledge)

        parser.parse("nimm gewicht beta")
        parser.parse("lege gewicht beta auf waage")
        self.assertIn("ep0_lab_calibrated", game.knowledge)
        parser.parse("nimm stethoskop")
        self.assertEqual(game.objects["acoustic_stethoscope"]["location"], "inventory")

        # Feierabend in der Kantine & Nachtruhe im Quartier
        parser.parse("w")
        parser.parse("s")
        self.assertIn("ep0_cantina_evening", game.knowledge)
        parser.parse("s")
        parser.parse("benutze datapad mit schlafkoje")
        self.assertIn("ep0_day2_started", game.knowledge)

        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        rusty = next(npc for npc in game.npcs if npc["id"] == "rusty")
        self.assertEqual(sato["location"], "core_gallery")
        self.assertEqual(rusty["location"], "outer_bulkhead")

        # Tag 2: Kantine -> Kern-Galerie -> Messkonsole prüfen
        parser.parse("n")
        self.assertTrue(any("klapperig" in entry["text"] for entry in game.get_logs()))
        parser.parse("n")
        parser.parse("n")
        parser.parse("benutze datapad mit messkonsole")
        self.assertIn("ep0_core_checked", game.knowledge)

        # Verdächtiges Geräusch über Akustik-System bis zum Wartungsschott verfolgen
        parser.parse("s")
        parser.parse("o")
        parser.parse("o")
        self.assertEqual(game.location, "service_corridor")
        parser.parse("lausche an wartungsschott mit akustik-stethoskop")
        self.assertIn("ep0_noise_traced", game.knowledge)
        self.assertEqual(sato["state"], "anomaly_report")

        # Bericht an Dr. Sato -> Übergang in Episode 1
        parser.parse("w")
        parser.parse("w")
        parser.parse("n")
        parser.parse("rede mit sato")
        DialogueHandler.step(game, "1")
        self.assertEqual(game.quests.states["station_onboarding"]["status"], "completed")
        self.assertEqual(game.pending_chapter_load, EP1)

        # Sauberer Transfer in Episode 1 ohne geleakte Ep1-Questflags
        ep1_cfg = StoryLoader.load_chapter(EP1, raise_on_error=True)
        assert ep1_cfg is not None
        game1 = GameState(ep1_cfg, transfer_state=game.export_transfer_state())
        self.assertNotIn("ep1_quest_started", game1.knowledge)
        self.assertEqual(game1.objects["parents_photo"]["location"], "inventory")

    def test_ui_helpers_work_headless(self) -> None:
        class _DummyFont:
            def size(self, text: str) -> tuple[int, int]:
                return (len(text) * 8, 16)

        renderer = RichTextRenderer(_DummyFont(), (200, 200, 200))  # type: ignore[arg-type]
        wrapped = renderer.parse_and_wrap("Hallo <alert>Welt!</alert>", max_width=200)
        self.assertEqual(len(wrapped), 1)
        self.assertEqual([seg["text"] for seg in wrapped[0]], ["Hallo", " ", "Welt!"])
        self.assertEqual(wrapped[0][2]["color"], renderer.color_map["alert"])

        sys_conf = load_system_config()
        self.assertIn("game", sys_conf)
        self.assertIn("system", sys_conf)

    def test_codebase_hygiene_and_type_annotations(self) -> None:
        root = Path(__file__).resolve().parent.parent
        issues: list[str] = []
        excluded_dirs = {".git", "__pycache__", ".venv", "venv", "env", "build", "dist"}
        py311_typing = {"Self", "NotRequired", "Required", "Never", "LiteralString"}

        for py_file in sorted(root.rglob("*.py")):
            if any(part in excluded_dirs for part in py_file.parts):
                continue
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

    def test_scene_composites_npc_portraits_over_room_background(self) -> None:
        import pygame
        from main_gui import GameGUI

        game = GameState(self.ep0_arrival)
        snap = game.get_snapshot()
        self.assertEqual(snap.get("present_npc_imgs"), ["face_aris_calm"])

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                screen = pygame.display.set_mode((1200, 800))
                assets = AssetLoader(self.ep0_arrival["asset_dir"])

                for img_name in (
                    "face_aris_calm",
                    "face_val_calm",
                    "face_mira_warm",
                    "bot_rusty_green",
                    "bot_rusty_npu",
                ):
                    surf = assets.get_image(img_name)
                    self.assertIsNotNone(surf, f"Portrait '{img_name}' fehlt.")
                    assert surf is not None
                    self.assertEqual(surf.get_at((0, 0))[3], 0, f"'{img_name}' hat keinen transparenten Hintergrund.")

                gui = GameGUI.__new__(GameGUI)
                gui.screen = screen
                gui.assets = assets
                gui.cursor_blink = 0
                gui.font_header = pygame.font.SysFont(None, 24)
                gui.font_badge = pygame.font.SysFont(None, 18)
                gui.font_small = pygame.font.SysFont(None, 18)
                gui.font_med = pygame.font.SysFont(None, 20)
                gui.font_sensor = pygame.font.SysFont(None, 18)

                rect = pygame.Rect(0, 0, 1200, 260)

                # 1) Nur Raumhintergrund
                bg_only_snap = dict(snap)
                bg_only_snap["present_npc_imgs"] = []
                bg_only_snap["dialogue_active"] = False
                gui.draw_scene_area(rect, bg_only_snap, True)  # type: ignore[arg-type]
                bg_bytes = pygame.image.tobytes(screen, "RGBA")

                # 2) Außerhalb eines Dialogs wird KEIN NPC-Portrait eingeblendet (nur Raumhintergrund)
                npc_snap = dict(snap)
                npc_snap["dialogue_active"] = False
                gui.draw_scene_area(rect, npc_snap, True)  # type: ignore[arg-type]
                npc_bytes = pygame.image.tobytes(screen, "RGBA")
                self.assertEqual(bg_bytes, npc_bytes)

                # 3) Raumhintergrund + aktives Dialog-Portrait davor
                dlg_snap = dict(snap)
                dlg_snap["dialogue_active"] = True
                dlg_snap["dialogue_header"] = "DIALOG MIT DR. SATO"
                dlg_snap["dialogue_img"] = "face_aris_calm"
                gui.draw_scene_area(rect, dlg_snap, True)  # type: ignore[arg-type]
                dlg_bytes = pygame.image.tobytes(screen, "RGBA")
                self.assertNotEqual(bg_bytes, dlg_bytes)
            finally:
                pygame.quit()

    def test_minimap_fog_of_war_levels_and_deep_zero_config(self) -> None:
        from engine.ui.minimap import build_minimap_layout

        # Deep Zero aktiviert Minimap links neben der Grafik; Testlabor bleibt deaktiviert
        game_dz = GameState(self.ep0_arrival)
        snap0 = game_dz.get_snapshot()
        self.assertTrue(snap0.get("minimap_enabled"))
        self.assertEqual(snap0.get("minimap_position"), "left_of_graphic")
        self.assertEqual(set(snap0["minimap_data"]["rooms"].keys()), {"hangar_bay_4"})

        game_lab = GameState(self.ep0)
        self.assertFalse(game_lab.get_snapshot().get("minimap_enabled"))

        # Beim Laufen wird die Karte dynamisch aufgedeckt
        MovementHandler.handle(game_dz, ["east"])
        snap1 = game_dz.get_snapshot()
        self.assertEqual(
            set(snap1["minimap_data"]["rooms"].keys()), {"hangar_bay_4", "central_hub"}
        )
        layout_dz = build_minimap_layout(snap1["minimap_data"])
        self.assertEqual(layout_dz["nodes"]["hangar_bay_4"]["x"], 0)
        self.assertEqual(layout_dz["nodes"]["central_hub"]["x"], 1)
        self.assertEqual(layout_dz["available_levels"], [0])

        # Kletterbare Ebenen (Ep1 Leiter level=2) & up/down Ebenen (Testlabor lower_deck/upper_deck)
        game_ep1 = GameState(self.ep1)
        MovementHandler.handle(game_ep1, ["east"])
        MovementHandler.handle(game_ep1, ["east"])
        MovementHandler.handle(game_ep1, ["east"])
        layout_ep1 = build_minimap_layout(game_ep1.get_snapshot()["minimap_data"])
        self.assertIn(0, layout_ep1["available_levels"])
        self.assertIn(2, layout_ep1["available_levels"])

        MovementHandler.handle(game_lab, ["down"])
        layout_lab = build_minimap_layout(game_lab.get_snapshot()["minimap_data"])
        self.assertIn(-1, layout_lab["available_levels"])
        self.assertEqual(layout_lab["player_level"], -1)

    def test_gui_minimap_rendering_and_input_wrapping_scrolling(self) -> None:
        import pygame
        from main_gui import GameGUI

        game = GameState(self.ep0_arrival)
        MovementHandler.handle(game, ["east"])
        snap = game.get_snapshot()

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                screen = pygame.display.set_mode((1200, 800))
                assets = AssetLoader(self.ep0_arrival["asset_dir"])

                gui = GameGUI.__new__(GameGUI)
                gui.screen = screen
                gui.assets = assets
                gui.cursor_blink = 0
                gui.font_header = pygame.font.SysFont(None, 24)
                gui.font_badge = pygame.font.SysFont(None, 18)
                gui.font_small = pygame.font.SysFont(None, 18)
                gui.font_med = pygame.font.SysFont(None, 20)
                gui.font_sensor = pygame.font.SysFont(None, 18)
                gui.font_log = pygame.font.SysFont(None, 20)
                gui.minimap_level = 0
                gui._last_minimap_player_key = None
                gui._last_minimap_levels = [0]
                gui.minimap_minus_rect = pygame.Rect(0, 0, 0, 0)
                gui.minimap_plus_rect = pygame.Rect(0, 0, 0, 0)
                gui.user_text = ""
                gui.cursor_pos = 0
                gui.input_scroll_line = 0
                gui._last_input_height = 50

                scene_rect = pygame.Rect(0, 0, 1200, 260)
                gui.draw_scene_area(scene_rect, snap, True)

                # Minimap-Buttons liegen links vom Grafikfenster (x < 1200 - 360)
                self.assertGreater(gui.minimap_minus_rect.width, 0)
                self.assertGreater(gui.minimap_plus_rect.width, 0)
                self.assertLess(gui.minimap_plus_rect.right, 1200 - 360)

                # +/- Level-Umschaltung
                self.assertEqual(gui.step_minimap_level(1), 1)
                self.assertEqual(gui.step_minimap_level(-1), 0)
                self.assertEqual(gui.step_minimap_level(-1), -1)

                # Langes Eingabe-Textfeld: Umbruch, dynamische Höhe und automatisches Scrollen
                gui.user_text = ("Das ist ein sehr langer Eingabetext fuer das Eingabefeld " * 6).strip()
                gui.cursor_pos = len(gui.user_text)
                lines, cursor_line, _, input_h, _ = gui._compute_input_layout(600)
                self.assertGreater(len(lines), 4)
                self.assertEqual(cursor_line, len(lines) - 1)
                self.assertGreater(input_h, 50)

                input_rect = pygame.Rect(0, 800 - input_h, 600, input_h)
                gui.draw_input_area(input_rect, snap)
                self.assertGreater(gui.input_scroll_line, 0)
            finally:
                pygame.quit()

    def test_maupiti_ep1_end_to_end_playthrough(self) -> None:
        game = GameState(self.maupiti_ep1, silent=False)
        parser = RuleBasedParser(game)

        self.assertEqual(game.location, "jerome_cabin")
        self.assertEqual(game.format_time_display(), "10:00")
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 0)

        # 1. Kabinen-Szenerie prüfen, Geld & Brief nehmen, dann am Pier mit Bob und im Salon mit Maguy sprechen
        start_idx = len(game.logs)
        parser.parse("schaue koje")
        look_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertTrue(
            any("Schiffskoje" in msg for msg in look_logs),
            f"Erwartete Koje-Beschreibung nicht gefunden: {look_logs}",
        )

        parser.parse("nimm dollarnoten")
        parser.parse("nimm brief")
        self.assertEqual(game.objects["dollars"]["location"], "inventory")
        self.assertEqual(game.objects["jerome_letter"]["location"], "inventory")

        parser.parse("o")
        parser.parse("n")
        self.assertEqual(game.location, "pier")

        bob = next(n for n in game.npcs if n["id"] == "bob")
        bob["location"] = "pier"
        parser.parse("rede mit bob")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "Wer ist Marie und was ist passiert?")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_bob_told_disappearance", game.knowledge)

        parser.parse("n")
        parser.parse("n")
        self.assertEqual(game.location, "saloon")

        # Negativer Vorbedingungstest: Maries Zimmer ist vor Maguys Briefing noch verschlossen
        parser.parse("no")
        self.assertEqual(game.location, "saloon")
        self.assertTrue(game.objects["marie_door"]["is_locked"])

        maguy = next(n for n in game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        parser.parse("rede mit maguy")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "Was ist hier geschehen?")
        DialogueHandler.step(game, "tschüss")
        game.tick(1)
        self.assertIn("ep1_maguy_briefed", game.knowledge)
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 1)
        self.assertFalse(game.objects["marie_door"]["is_locked"])
        self.assertTrue(game.objects["marie_door"]["is_open"])

        # 2. Trinkglas aus der Küche holen und an Anitas Tür lauschen
        parser.parse("w")
        self.assertEqual(game.location, "kitchen")
        parser.parse("nimm trinkglas")
        self.assertEqual(game.objects["listening_glass"]["location"], "inventory")
        parser.parse("o")

        start_idx = len(game.logs)
        parser.parse("lausche an anitas zimmertür mit trinkglas")
        listen_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertTrue(
            any("Klavierfach" in msg for msg in listen_logs),
            f"Erwartete Akustik-Meldung nicht gefunden: {listen_logs}",
        )
        self.assertIn("ep1_overheard_piano_hint", game.knowledge)

        # 3. Maries Zimmer untersuchen: Teetasse, Aquarium -> Schmuckkästchen, Diele -> Alte Münze
        parser.parse("no")
        self.assertEqual(game.location, "marie_room")
        parser.parse("nimm teetasse")
        parser.parse("öffne aquarium")
        parser.parse("nimm schmuckkaestchen")
        parser.parse("öffne bodenplanke")
        parser.parse("nimm alte muenze")
        self.assertIn("ep1_clue_drugged_tea", game.knowledge)
        self.assertIn("ep1_clue_jewel_box", game.knowledge)
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 2)

        # 4. Klavier im Salon mit der alten Münze öffnen
        parser.parse("sw")
        self.assertEqual(game.location, "saloon")
        parser.parse("benutze alte muenze mit klavier")
        self.assertTrue(game.objects["saloon_piano"]["is_open"])
        self.assertEqual(game.objects["code_sheet_1"]["location"], "saloon_piano")

        # 5. Sue befragen und Bob mit dem Widerspruch konfrontieren
        sue = next(n for n in game.npcs if n["id"] == "sue")
        sue["location"] = "saloon"
        parser.parse("rede mit sue")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "marie_yesterday")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_sue_bob_argument", game.knowledge)

        bob = next(n for n in game.npcs if n["id"] == "bob")
        bob["location"] = "saloon"
        bob["path"] = []
        bob["target_location"] = None
        parser.parse("rede mit bob")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "contradict_argument")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_bob_contradicted", game.knowledge)

        # Bobs freigeschaltetes Order-System prüfen
        parser.parse("bob, folge mir")
        self.assertEqual(bob.get("active_order"), {"type": "follow", "target": "player"})
        parser.parse("bob, bleib hier")

        # 6. In Maries Zimmer unter das Bett kriechen und warten, bis Roy eintrifft
        parser.parse("no")
        self.assertEqual(game.location, "marie_room")
        self.assertIn("ep1_roy_approaching", game.knowledge)
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 3)
        parser.parse("verstecke maries bett")
        self.assertEqual(game.hidden_in, "marie_bed")
        for _ in range(8):
            if "ep1_saw_roy_breakin" in game.knowledge:
                break
            parser.parse("warte")
        self.assertIn("ep1_saw_roy_breakin", game.knowledge)
        self.assertIn("ep1_saw_intruder_boots", game.knowledge)
        self.assertNotIn("ep1_roy_identified", game.knowledge)
        self.assertEqual(game.stability, 100)
        self.assertEqual(game.objects["marie_bookshelf"]["state"], "broken")

        parser.parse("raus")
        self.assertIsNone(game.hidden_in)
        parser.parse("nimm buch")
        self.assertEqual(game.objects["pirates_book"]["location"], "inventory")
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 4)
        self.assertEqual(game.trees.states["ep1_roy_breakin"]["outcome"], "stealth_book_only")

        # 7. Maguy im Salon berichten -> Quest abgeschlossen mit stealth_witness
        parser.parse("sw")
        maguy = next(n for n in game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        parser.parse("rede mit maguy")
        self.assertTrue(game.dialogue_active)
        DialogueHandler.step(game, "report_ep1_unknown")
        DialogueHandler.step(game, "tschüss")
        parser.parse("warte")
        self.assertEqual(game.quests.states["ep1_investigation"]["status"], "completed")
        self.assertEqual(game.quests.states["ep1_investigation"]["outcome"], "stealth_unidentified")

    def test_maupiti_ep1_p0_regressions(self) -> None:
        game = GameState(self.maupiti_ep1, silent=True)
        parser = RuleBasedParser(game)

        # Beide Schlüssel sind jetzt erreichbar und öffnen die zugehörigen Türen.
        game.location = "maguy_room"
        parser.parse("öffne gemälde")
        parser.parse("nimm schlüssel")
        self.assertEqual(game.objects["lucie_key"]["location"], "inventory")
        parser.parse("öffne lampe")
        parser.parse("nimm eisenschlüssel")
        self.assertEqual(game.objects["pirate_cave_key"]["location"], "inventory")
        game.objects["lucie_door"]["is_locked"] = True
        game.location = "saloon"
        parser.parse("öffne lucies zimmertür")
        self.assertFalse(game.objects["lucie_door"]["is_locked"])

        # Das Schmuckkästchen ist kein Dead End mehr und enthält die Blaupausen-Beute.
        game.location = "marie_room"
        parser.parse("öffne aquarium")
        parser.parse("nimm schmuckkästchen")
        parser.parse("öffne schmuckkästchen")
        self.assertTrue(game.objects["jewel_box"]["is_open"])
        self.assertEqual(game.objects["bob_letter_to_marie"]["location"], "jewel_box")
        self.assertEqual(game.objects["marie_song_list"]["location"], "jewel_box")

        # Bob anwesend: Roy wird erkannt, Schrank bleibt zu, Maguy öffnet ihn danach im Dialog.
        game.trees.jump_to_node("ep1_roy_breakin", "approaching")
        game.add_knowledge("ep1_roy_approaching")
        game.objects["marie_door"].update({"is_locked": False, "is_open": False})
        for npc_id in ("roy", "bob"):
            next(n for n in game.npcs if n["id"] == npc_id)["location"] = "marie_room"
        game.tick(1)
        roy = next(n for n in game.npcs if n["id"] == "roy")
        self.assertIn("ep1_roy_breakin_done", game.knowledge)
        self.assertIn("ep1_roy_identified", game.knowledge)
        self.assertEqual(game.trees.states["ep1_roy_breakin"]["active_node"], "roy_known_no_book")
        self.assertTrue(game.objects["marie_bookshelf"]["is_locked"])
        self.assertEqual(game.objects["pirates_book"]["location"], "marie_bookshelf")
        self.assertTrue(game.objects["marie_door"]["is_open"])
        self.assertEqual(roy.get("target_location"), "pier")
        for _ in range(30):
            game.tick(1)
            if roy["location"] == "pier":
                break
        self.assertEqual(roy["location"], "pier")

        # Folgepfad: Maguy schließt den Bücherschrank auf -> kein Softlock
        game.location = "saloon"
        maguy = next(n for n in game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        parser.parse("rede mit maguy")
        DialogueHandler.step(game, "roy_bookshelf_key")
        DialogueHandler.step(game, "tschüss")
        self.assertFalse(game.objects["marie_bookshelf"]["is_locked"])
        game.location = "marie_room"
        parser.parse("nimm buch")
        self.assertEqual(game.objects["pirates_book"]["location"], "inventory")
        self.assertEqual(game.trees.states["ep1_roy_breakin"]["outcome"], "bob_witness_key")

    def test_maupiti_ep1_roy_puzzle_organic_trigger_and_outcomes(self) -> None:
        # 1. Entkoppelter Trigger & keine Spoiler/Tutorial-Texte beim Verlassen von Maries Zimmer
        game = GameState(self.maupiti_ep1, silent=False)
        parser = RuleBasedParser(game)
        game.add_knowledge("ep1_started")
        game.add_knowledge("ep1_maguy_briefed")
        game.add_knowledge("ep1_bob_contradicted")
        game.quests.start_quest("ep1_investigation")
        game.quests.update_quest("ep1_investigation", 1)
        game.objects["marie_door"].update({"is_locked": False, "is_open": True})

        game.location = "marie_room"
        parser.parse("nimm teetasse")
        parser.parse("öffne aquarium")
        parser.parse("nimm schmuckkaestchen")
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 2)
        self.assertNotIn("ep1_roy_approaching", game.knowledge)

        start_idx = len(game.logs)
        parser.parse("sw")
        self.assertEqual(game.location, "saloon")
        self.assertIn("ep1_roy_approaching", game.knowledge)
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 3)
        approaching_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertFalse(any("Roy" in msg for msg in approaching_logs))
        self.assertFalse(any("verstecke dich" in msg.lower() for msg in approaching_logs))
        self.assertFalse(any("Maries Bett" in msg for msg in approaching_logs))

        # 2. Verpasster Einbruch (missed): kein ep1_roy_identified, Maguy nutzt report_ep1_unknown
        for _ in range(12):
            if "ep1_roy_breakin_done" in game.knowledge:
                break
            parser.parse("warte")
        self.assertIn("ep1_roy_breakin_done", game.knowledge)
        self.assertNotIn("ep1_roy_identified", game.knowledge)
        self.assertNotIn("ep1_saw_roy_breakin", game.knowledge)

        parser.parse("no")
        self.assertIn("eingeschlagene Glastüren", game.objects["marie_bookshelf"]["desc"])
        parser.parse("nimm buch")
        self.assertEqual(game.quests.states["ep1_investigation"]["stage"], 4)
        parser.parse("sw")
        maguy = next(n for n in game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        unlocked = game.dialogue_system.get_all_unlocked_topics(maguy)
        unlocked_ids = [topic for topic, _entry in unlocked]
        self.assertIn("report_ep1_unknown", unlocked_ids)
        self.assertNotIn("report_ep1", unlocked_ids)

        parser.parse("rede mit maguy")
        DialogueHandler.step(game, "report_ep1_unknown")
        DialogueHandler.step(game, "tschüss")
        parser.parse("warte")
        self.assertEqual(game.quests.states["ep1_investigation"]["status"], "completed")
        self.assertEqual(game.quests.states["ep1_investigation"]["outcome"], "evidence_only")

        # 3. Ertappter Einbruch (caught): kein ep1_roy_identified, -25 Stabilitaet, Buch in roy_drawer
        caught_game = GameState(self.maupiti_ep1, silent=True)
        caught_parser = RuleBasedParser(caught_game)
        caught_game.trees.jump_to_node("ep1_roy_breakin", "approaching")
        caught_game.add_knowledge("ep1_roy_approaching")
        caught_game.location = "marie_room"
        caught_game.objects["marie_door"].update({"is_locked": False, "is_open": True})
        roy = next(n for n in caught_game.npcs if n["id"] == "roy")
        roy["location"] = "marie_room"
        bob = next(n for n in caught_game.npcs if n["id"] == "bob")
        bob["location"] = "pier"
        caught_game.tick(1)
        self.assertIn("ep1_roy_breakin_done", caught_game.knowledge)
        self.assertNotIn("ep1_roy_identified", caught_game.knowledge)
        self.assertNotIn("ep1_saw_roy_breakin", caught_game.knowledge)
        self.assertEqual(caught_game.stability, 75)
        self.assertEqual(caught_game.objects["pirates_book"]["location"], "roy_drawer")
        self.assertEqual(caught_game.trees.states["ep1_roy_breakin"]["active_node"], "beaten_no_book_unknown")

        # Folgepfad: Buch aus Roys Schublade holen -> Roy nachtraeglich ueberfuehrt
        caught_game.location = "roy_cabin"
        caught_parser.parse("öffne schublade")
        caught_parser.parse("nimm buch")
        self.assertEqual(caught_game.objects["pirates_book"]["location"], "inventory")
        self.assertIn("ep1_roy_identified", caught_game.knowledge)
        self.assertEqual(caught_game.trees.states["ep1_roy_breakin"]["outcome"], "recovered_from_roy")

    def test_maupiti_ep1_time_window_schedules_and_chris_cabin_asset(self) -> None:
        import os
        import pygame

        # 1. chris_cabin Raum-Asset pruefen
        game = GameState(self.maupiti_ep1, silent=True)
        self.assertEqual(game.rooms["chris_cabin"].get("img"), "maupiti_chris_cabin")
        asset_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "data",
            "modules",
            "maupiti",
            "assets",
            "images",
            "maupiti_chris_cabin.png",
        )
        self.assertTrue(os.path.isfile(asset_path))
        surf = pygame.image.load(asset_path)
        self.assertEqual(surf.get_size(), (256, 192))

        def _npc_loc(g: GameState, npc_id: str) -> str | None:
            return next(n["location"] for n in g.npcs if n["id"] == npc_id)

        # 2. Mittagszeit (13:00-13:30 => time 180..210): Zusammenkunft im Salon
        lunch_game = GameState(self.maupiti_ep1, silent=True)
        lunch_game.time = 180
        for _ in range(15):
            lunch_game.tick(1)
        for npc_id in ("maguy", "sue", "anita", "bruce", "roy", "juste"):
            self.assertEqual(_npc_loc(lunch_game, npc_id), "saloon", f"{npc_id} fehlt um 13:00 im Salon")

        # 3. Abend (18:00-18:30 => time 480..510): north_beach / anita_room / in_front_of_maguys
        evening_game = GameState(self.maupiti_ep1, silent=True)
        evening_game.time = 480
        for _ in range(15):
            evening_game.tick(1)
        for npc_id in ("sue", "roy", "juste"):
            self.assertEqual(_npc_loc(evening_game, npc_id), "north_beach", f"{npc_id} fehlt am north_beach")
        for npc_id in ("bob", "anita"):
            self.assertEqual(_npc_loc(evening_game, npc_id), "anita_room", f"{npc_id} fehlt in anita_room")
        self.assertEqual(_npc_loc(evening_game, "chris"), "in_front_of_maguys")

        # 4. 18:30 (time 510..540): Roy bewegt sich nach marie_room (wenn Maries Tuer entriegelt ist)
        roy_game = GameState(self.maupiti_ep1, silent=True)
        roy_game.objects["marie_door"].update({"is_locked": False, "is_open": True})
        roy_game.time = 510
        for _ in range(15):
            roy_game.tick(1)
        self.assertEqual(_npc_loc(roy_game, "roy"), "marie_room")

        # 5. 19:00 (time 540..570): Juste in juste_hut -> Rauch vom Pier sichtbar
        smoke_game = GameState(self.maupiti_ep1, silent=False)
        smoke_game.location = "pier"
        smoke_game.time = 540
        for _ in range(15):
            smoke_game.tick(1)
        self.assertEqual(_npc_loc(smoke_game, "juste"), "juste_hut")
        self.assertTrue(
            any("Rauch" in entry["text"] for entry in smoke_game.logs),
            "Erwartete Rauch-Meldung am Pier nicht gefunden.",
        )

    def test_maupiti_bribe_transactions(self) -> None:
        game = GameState(self.maupiti_ep1, silent=False)
        game.add_knowledge("ep1_started")
        game.add_knowledge("ep1_maguy_briefed")
        game.location = "saloon"
        game.objects["dollars"]["location"] = "inventory"
        bob = next(n for n in game.npcs if n["id"] == "bob")
        bob["location"] = "saloon"

        # Ressourcen-Bedingung blendet das Bestechungs-Topic bei zu wenig Geld aus.
        game.objects["dollars"]["count"] = 5
        unlocked_low = game.dialogue_system.get_all_unlocked_topics(bob)
        self.assertNotIn("bribe", [topic for topic, _entry in unlocked_low])

        game.objects["dollars"]["count"] = 35
        visible, _ = game.dialogue_system.get_visible_topics(bob)
        self.assertEqual(visible, [])  # Maupiti dialogue_mode="freeform" hides numbered menu options
        unlocked_high = game.dialogue_system.get_all_unlocked_topics(bob)
        self.assertIn("bribe", [topic for topic, _entry in unlocked_high])
        # Bezahlte Transaktions-Hinweise dürfen vor Bezahlung nicht in die LLM-Fakten gelangen.
        known_facts = game.dialogue_system._known_facts_for_npc(bob)
        self.assertFalse(any("Nordstrand" in fact for fact in known_facts))

        # Bezahlen über den Give-Befehl: Rezept wird vor dem Schenkel-Fallback ausgeführt,
        # auch wenn mehrere Geldstapel im Inventar liegen.
        game.objects["dollars_bob_stash"]["location"] = "inventory"
        InventoryHandler.give(game, ["geld", "an", "bob"])
        self.assertEqual(game.objects["dollars"]["count"], 10)
        self.assertIn("ep1_bribed_bob", game.knowledge)
        game.objects["dollars_bob_stash"]["location"] = "bob_wardrobe"

        # Zu wenig Geld: Rezept schlägt mit Refusal fehl, Ressource bleibt unangetastet.
        game.objects["dollars"]["count"] = 5
        InventoryHandler.give(game, ["dollar", "an", "bob"])
        self.assertEqual(game.objects["dollars"]["count"], 5)
        refusal = [e["text"] for e in game.logs if "Behalten Sie Ihr Geld" in e["text"]]
        self.assertTrue(refusal, "Erwartete Refusal-Meldung fuer Bob.")

        # Dialog-Menue: Transaktion wird beim Auswaehlen der Option ausgefuehrt und triggert Events sofort.
        game.objects["dollars"]["count"] = 35
        game.knowledge.discard("ep1_bribed_bob")
        game.events.events.append(
            {
                "id": "test_bribe_followup_event",
                "trigger": "condition",
                "condition": {"type": "knowledge", "value": "ep1_bribed_bob"},
                "message": "Folgeevent ausgelöst.",
                "effects": [{"type": "learn", "fact": "test_bribe_followup_triggered"}],
            }
        )
        game.dialogue_partner = bob
        unlocked_menu = game.dialogue_system.get_all_unlocked_topics(bob)
        bribe_entry = next(entry for topic, entry in unlocked_menu if topic == "bribe")
        game.dialogue_system.handle_selection(bribe_entry, "bribe")
        self.assertEqual(game.objects["dollars"]["count"], 10)
        self.assertIn("ep1_bribed_bob", game.knowledge)
        self.assertIn("test_bribe_followup_triggered", game.knowledge)

    def test_maupiti_ep1_clues_contradictions_and_bribes_phase2(self) -> None:
        game = GameState(self.maupiti_ep1, silent=True)
        parser = RuleBasedParser(game)
        game.add_knowledge("ep1_maguy_briefed")

        # 1. Klavier-Alternative mit kitchen_ashtray
        game.add_knowledge("ep1_overheard_piano_hint")
        game.location = "kitchen"
        parser.parse("nimm aschenbecher")
        self.assertEqual(game.objects["kitchen_ashtray"]["location"], "inventory")
        game.location = "saloon"
        parser.parse("benutze aschenbecher mit klavier")
        self.assertIn("ep1_piano_opened", game.knowledge)
        self.assertEqual(game.objects["code_sheet_1"]["location"], "saloon_piano")

        # 2. Neue Ep.-1-Indizien einsammeln (in leeren Privaträumen sowie zeitgesteuerte Spawns)
        def _clear_room(g: GameState) -> None:
            for npc in g.npcs:
                if npc["location"] == g.location:
                    npc["location"] = "pier"

        game.location = "garden"
        _clear_room(game)
        parser.parse("öffne steinplatte")
        _clear_room(game)
        parser.parse("nimm zettel")
        self.assertEqual(game.objects["garden_paper"]["location"], "inventory")

        game.location = "bruce_cabin"
        _clear_room(game)
        parser.parse("nimm logbuch")
        _clear_room(game)
        parser.parse("nimm opiumpfeife")
        self.assertEqual(game.objects["bamboo_log"]["location"], "inventory")
        self.assertEqual(game.objects["opium_pipe"]["location"], "inventory")

        game.location = "bamboo_hold"
        parser.parse("nimm patronenhülse")
        self.assertEqual(game.objects["bullet"]["location"], "inventory")

        game.location = "anita_room"
        _clear_room(game)
        parser.parse("öffne kommode")
        _clear_room(game)
        parser.parse("nimm flugblatt")
        _clear_room(game)
        parser.parse("nimm zeitung")
        self.assertEqual(game.objects["pamphlet"]["location"], "inventory")
        self.assertEqual(game.objects["newspaper"]["location"], "inventory")

        game.location = "bob_cabin"
        _clear_room(game)
        parser.parse("öffne kommode")
        _clear_room(game)
        parser.parse("nimm briefe")
        self.assertEqual(game.objects["lady_black_letters_1_3"]["location"], "inventory")

        # 14:00 (time >= 240) -> cigarette_bud in lucie_room; 19:30 (time >= 570) -> burnt_wig in juste_hut
        game.time = 240
        game.tick(1)
        self.assertEqual(game.objects["cigarette_bud"]["location"], "lucie_room")
        game.time = 570
        game.tick(1)
        self.assertEqual(game.objects["burnt_wig"]["location"], "juste_hut")
        game.location = "juste_hut"
        _clear_room(game)
        parser.parse("nimm perücke")
        self.assertEqual(game.objects["burnt_wig"]["location"], "inventory")

        # 3. Maguy & marie_bookshelf: erst ausweichend, nach ep1_bob_contradicted offen
        maguy = next(n for n in game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        game.location = "saloon"
        parser.parse("rede mit maguy")
        DialogueHandler.step(game, "ask_bookshelf_early")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_maguy_bookshelf_refused", game.knowledge)
        game.add_knowledge("ep1_bob_contradicted")
        parser.parse("rede mit maguy")
        DialogueHandler.step(game, "ask_bookshelf_after_bob")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_maguy_bookshelf_hint", game.knowledge)

        # 4. Bob-Widerspruch #2 (Chris 18:00+ -> Bob) & Juste-Perücken-Widerspruch (Sue 18:00+ -> Juste)
        game.time = 480  # 18:00
        chris = next(n for n in game.npcs if n["id"] == "chris")
        chris["location"] = "saloon"
        parser.parse("rede mit chris")
        DialogueHandler.step(game, "evening_argument_overheard")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_chris_heard_bob_anita", game.knowledge)

        bob = next(n for n in game.npcs if n["id"] == "bob")
        bob["location"] = "saloon"
        bob["path"] = []
        bob["target_location"] = None
        parser.parse("rede mit bob")
        DialogueHandler.step(game, "contradict_anita_visit")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_bob_contradicted_anita", game.knowledge)

        sue = next(n for n in game.npcs if n["id"] == "sue")
        sue["location"] = "saloon"
        parser.parse("rede mit sue")
        DialogueHandler.step(game, "beach_wig_sighting")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_sue_saw_juste_wig", game.knowledge)

        juste = next(n for n in game.npcs if n["id"] == "juste")
        juste["location"] = "saloon"
        parser.parse("rede mit juste")
        DialogueHandler.step(game, "confront_wig")
        DialogueHandler.step(game, "confront_burnt_wig")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_juste_wig_contradicted", game.knowledge)
        self.assertIn("ep1_juste_confessed_wig", game.knowledge)

        # 5. Bestechung Phase 2 (Anton nachts, Sue abends, Anita mit garden_paper)
        game.add_knowledge("ep1_bribed_anton")
        game.add_knowledge("ep1_bribed_sue")
        game.add_knowledge("ep1_bribed_anita")
        game.time = 540  # 19:00 -> dark & 18:00..06:00
        anton = next(n for n in game.npcs if n["id"] == "anton")
        anton["location"] = "saloon"
        anita = next(n for n in game.npcs if n["id"] == "anita")
        anita["location"] = "saloon"

        parser.parse("rede mit anton")
        DialogueHandler.step(game, "bribe_night_bonus")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_anton_night_tip", game.knowledge)

        parser.parse("rede mit sue")
        DialogueHandler.step(game, "bribe_evening_bonus")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_sue_juste_smoke_tip", game.knowledge)

        parser.parse("rede mit anita")
        DialogueHandler.step(game, "bribe_smuggling_bonus")
        DialogueHandler.step(game, "tschüss")
        self.assertIn("ep1_anita_smuggling_tip", game.knowledge)

    def test_parse_cli_args_module_shorthand_flags(self) -> None:
        from main_gui import parse_cli_args

        self.assertEqual(parse_cli_args(["--maupiti"]).module, "maupiti")
        self.assertEqual(parse_cli_args(["--deepzero"]).module, "deep_zero")
        self.assertEqual(parse_cli_args(["--deep-zero"]).module, "deep_zero")
        self.assertEqual(parse_cli_args(["--testlab"]).module, "test_lab")
        self.assertEqual(parse_cli_args(["--module", "maupiti"]).module, "maupiti")

    def test_maupiti_room_graph_is_symmetric_and_collision_free(self) -> None:
        rooms = self.maupiti_ep1["rooms"]
        opposite = {
            "north": "south",
            "south": "north",
            "east": "west",
            "west": "east",
            "northeast": "southwest",
            "southwest": "northeast",
            "northwest": "southeast",
            "southeast": "northwest",
            "up": "down",
            "down": "up",
        }
        deltas = {
            "north": (0, -1, 0),
            "south": (0, 1, 0),
            "east": (1, 0, 0),
            "west": (-1, 0, 0),
            "northeast": (1, -1, 0),
            "southwest": (-1, 1, 0),
            "northwest": (-1, -1, 0),
            "southeast": (1, 1, 0),
            "up": (0, 0, 1),
            "down": (0, 0, -1),
        }

        for r_id, room in rooms.items():
            for direction, target_id in room.get("exits", {}).items():
                rev = opposite[direction]
                self.assertEqual(
                    rooms[target_id].get("exits", {}).get(rev),
                    r_id,
                    f"Asymmetrischer Ausgang: {r_id} --{direction}--> {target_id}",
                )

        coords: dict[str, tuple[int, int, int]] = {"pier": (0, 0, 0)}
        queue: list[str] = ["pier"]
        while queue:
            cur = queue.pop(0)
            cx, cy, cz = coords[cur]
            for direction, nxt in rooms[cur].get("exits", {}).items():
                dx, dy, dz = deltas[direction]
                cand = (cx + dx, cy + dy, cz + dz)
                if nxt not in coords:
                    coords[nxt] = cand
                    queue.append(nxt)
                else:
                    self.assertEqual(
                        coords[nxt],
                        cand,
                        f"Zyklus-Konflikt: {cur} --{direction}--> {nxt}",
                    )

        self.assertEqual(len(coords), len(rooms))
        self.assertEqual(len(set(coords.values())), len(rooms))

    def test_minimap_hover_tracks_node_rects_and_renders_tooltip(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=False)
                gui.game = GameState(self.maupiti_ep1, silent=True)
                snap = gui.game.get_snapshot()
                map_rect = pygame.Rect(10, 10, 180, 180)
                gui._draw_minimap(map_rect, snap)
                self.assertIn("jerome_cabin", gui._minimap_node_rects)

                target_rect = gui._minimap_node_rects["jerome_cabin"]
                with patch("pygame.mouse.get_pos", return_value=target_rect.center):
                    gui._draw_minimap(map_rect, snap)
            finally:
                pygame.quit()

    def test_scene_area_layout_respects_minimap_bounds_and_quest_hud_toggle(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from main_gui import GameGUI

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=False)
                gui.game = GameState(self.maupiti_ep1, silent=True)
                snap = gui.game.get_snapshot()

                self.assertFalse(gui.show_quest_hud)
                scene_rect = pygame.Rect(0, 0, 1024, 210)
                gui.draw_scene_area(scene_rect, snap, has_image=True)

                minimap_left = min(r.left for r in gui._minimap_node_rects.values())
                self.assertLessEqual(gui.copy_btn_rect.right, minimap_left)

                # Sehr schmaler Bereich + aktiviertes Quest-HUD darf nicht überlaufen
                gui.show_quest_hud = True
                gui.draw_scene_area(pygame.Rect(0, 0, 520, 180), snap, has_image=True)

                truncated = gui._truncate_to_width(
                    gui.font_sensor,
                    "Sehr langer Text über das Verschwinden von Marie und den geheimen Brunnen",
                    90,
                )
                self.assertTrue(truncated.endswith("…"))
                self.assertLessEqual(gui.font_sensor.size(truncated)[0], 90)
            finally:
                pygame.quit()

    def test_minimap_outdoor_line_of_sight_and_noise_indicator(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from engine.constants import STATE_BROKEN
        from engine.schema import ConfigurationError, validate_game_config
        from engine.ui.minimap import build_minimap_layout
        from main_gui import GameGUI

        base_cfg: dict = {
            "meta": {"id": "minimap_los_test", "title": "LOS", "start_room": "room_a"},
            "minimap": True,
            "rooms": {
                "room_a": {
                    "id": "room_a",
                    "name": "Halle",
                    "desc": "Innenraum.",
                    "exits": {"east": "room_b", "north": "room_d"},
                    "visited": True,
                },
                "room_b": {
                    "id": "room_b",
                    "name": "Hof",
                    "desc": "Außenbereich.",
                    "outdoor": True,
                    "exits": {"west": "room_a", "east": "room_c"},
                    "visited": True,
                },
                "room_c": {
                    "id": "room_c",
                    "name": "Garten",
                    "desc": "Entfernter Außenbereich.",
                    "tags": ["outdoor"],
                    "exits": {"west": "room_b"},
                    "visited": True,
                },
                "room_d": {
                    "id": "room_d",
                    "name": "Lager",
                    "desc": "Hinter der Tür.",
                    "exits": {"south": "room_a"},
                    "visited": True,
                },
            },
            "objects": {
                "door_ad": {
                    "id": "door_ad",
                    "name": "Stahltür",
                    "desc": "Eine schwere Tür.",
                    "type": "door",
                    "location": "room_a",
                    "linked_exit": "north",
                    "is_open": False,
                }
            },
            "npcs": [
                {"id": "npc_b", "name": "Bob", "location": "room_b", "desc": "Bob."},
                {"id": "npc_c", "name": "Carol", "location": "room_c", "desc": "Carol."},
                {"id": "npc_d", "name": "Dan", "location": "room_d", "desc": "Dan."},
            ],
            "events": [
                {
                    "id": "noise_d",
                    "origin_id": "room_d",
                    "sound_msg": "Dumpfes Klopfen.",
                    "volume": 1.0,
                },
                {
                    "id": "noise_b",
                    "origin_id": "room_b",
                    "sound_msg": "Windrauschen.",
                    "volume": 1.0,
                },
            ],
            "quests": {},
        }

        # Schema-Validierung für 'outdoor'
        validate_game_config(base_cfg)
        bad_cfg = copy.deepcopy(base_cfg)
        bad_cfg["rooms"]["room_b"]["outdoor"] = "yes"
        with self.assertRaises(ConfigurationError):
            validate_game_config(bad_cfg)

        game = GameState(base_cfg, silent=True)
        snap = game.get_snapshot()
        rooms_data = snap["minimap_data"]["rooms"]

        # Innen- vs. Außenraum
        self.assertFalse(rooms_data["room_a"]["outdoor"])
        self.assertTrue(rooms_data["room_b"]["outdoor"])
        self.assertTrue(rooms_data["room_c"]["outdoor"])
        self.assertFalse(rooms_data["room_d"]["outdoor"])

        # Sichtlinie: B (offen angrenzend) sichtbar, C (2 Räume weg) & D (geschlossene Tür) nicht sichtbar
        self.assertTrue(rooms_data["room_b"]["has_npc"])
        self.assertFalse(rooms_data["room_c"]["has_npc"])
        self.assertFalse(rooms_data["room_d"]["has_npc"])

        # Geräusch-Symbol: nur auf nicht einsehbarem Raum D, nicht auf einsehbarem Raum B
        self.assertTrue(rooms_data["room_d"]["has_noise"])
        self.assertFalse(rooms_data["room_b"]["has_noise"])

        # Tür öffnen -> D wird einsehbar: NPC sichtbar, Geräusch-Symbol entfällt
        game.objects["door_ad"]["is_open"] = True
        rooms_open = game.get_snapshot()["minimap_data"]["rooms"]
        self.assertTrue(rooms_open["room_d"]["has_npc"])
        self.assertFalse(rooms_open["room_d"]["has_noise"])

        # Tür wieder schließen & zerstören -> ebenfalls freier Blick
        game.objects["door_ad"]["is_open"] = False
        game.objects["door_ad"]["state"] = STATE_BROKEN
        rooms_broken = game.get_snapshot()["minimap_data"]["rooms"]
        self.assertTrue(rooms_broken["room_d"]["has_npc"])
        self.assertFalse(rooms_broken["room_d"]["has_noise"])

        # Geschlossene Tür + schalldichte Tür -> kein Geräusch-Symbol
        game.objects["door_ad"]["state"] = "intact"
        game.objects["door_ad"]["acoustic_damping"] = 0.0
        rooms_muted = game.get_snapshot()["minimap_data"]["rooms"]
        self.assertFalse(rooms_muted["room_d"]["has_noise"])

        # Layout & Headless-GUI-Rendering inkl. Outdoor-Farbunterschied & Geräuschsymbol
        game.objects["door_ad"].pop("acoustic_damping", None)
        snap_render = game.get_snapshot()
        layout = build_minimap_layout(snap_render["minimap_data"])
        self.assertTrue(layout["nodes"]["room_b"]["outdoor"])
        self.assertTrue(layout["nodes"]["room_d"]["has_noise"])

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            pygame.init()
            try:
                pygame.display.set_mode((800, 600))
                gui = GameGUI(show_start_menu=False)
                gui.game = game
                map_rect = pygame.Rect(10, 10, 220, 180)
                gui._draw_minimap(map_rect, snap_render)
                b_rect = gui._minimap_node_rects["room_b"]
                d_rect = gui._minimap_node_rects["room_d"]
                self.assertNotEqual(
                    gui.screen.get_at(b_rect.center)[:3],
                    gui.screen.get_at(d_rect.center)[:3],
                )
            finally:
                pygame.quit()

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

    def test_dialogue_post_step_and_end_trigger_events(self) -> None:
        cfg = {
            "meta": {"title": "Dialogue Trigger Test", "start_room": "salon"},
            "rooms": {
                "salon": {"id": "salon", "name": "Salon", "desc": "Ein Salon.", "exits": {"north": "room_b"}},
                "room_b": {"id": "room_b", "name": "Zimmer", "desc": "Ein Zimmer.", "exits": {"south": "salon"}},
            },
            "objects": {
                "door_b": {
                    "id": "door_b",
                    "name": "Zimmertür",
                    "aliases": ["tür"],
                    "location": "salon",
                    "linked_exit": "north",
                    "type": TYPE_FIXTURE,
                    "is_open": False,
                    "is_locked": True,
                    "desc": "Eine Tür.",
                }
            },
            "npcs": [
                {
                    "id": "guide",
                    "name": "Guide",
                    "location": "salon",
                    "state": "default",
                    "states": {
                        "default": {
                            "dialogue": {
                                "greeting": "Hallo.",
                                "erlaubnis": {
                                    "label": "Darf ich rein?",
                                    "text": "Ja, geh ruhig hinein.",
                                    "effects": [{"type": "learn", "fact": "allowed_in"}],
                                },
                            }
                        }
                    },
                }
            ],
            "events": [
                {
                    "id": "unlock_door_on_permission",
                    "trigger": "condition",
                    "condition": {"type": "knowledge", "value": "allowed_in"},
                    "effects": [
                        {
                            "type": "update_object",
                            "target": "door_b",
                            "updates": {"is_locked": False, "is_open": True},
                        }
                    ],
                },
                {
                    "id": "after_talk_event",
                    "trigger": "condition",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "allowed_in"},
                            {"type": "knowledge", "value": "allowed_in"},
                        ],
                    },
                    "effects": [{"type": "learn", "fact": "post_dialogue_checked"}],
                },
            ],
        }
        game = GameState(cfg, silent=False)
        DialogueHandler.talk(game, ["Guide"])
        self.assertTrue(game.dialogue_active)
        self.assertTrue(game.objects["door_b"]["is_locked"])

        DialogueHandler.step(game, "1")
        self.assertIn("allowed_in", game.knowledge)
        self.assertFalse(game.objects["door_b"]["is_locked"])
        self.assertTrue(game.objects["door_b"]["is_open"])

        # Auch ein Event mit eigener Bedingung, das erst beim Dialog-Ende geprüft wird
        game.events.events.append(
            {
                "id": "on_dialogue_end",
                "trigger": "condition",
                "condition": {"type": "knowledge", "value": "post_dialogue_checked"},
                "triggered": False,
                "effects": [{"type": "learn", "fact": "dialogue_end_fired"}],
            }
        )
        DialogueHandler.step(game, "ende")
        self.assertFalse(game.dialogue_active)
        self.assertIn("dialogue_end_fired", game.knowledge)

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

    def test_cinematic_mode_layout_split_and_rendering(self) -> None:
        import os
        import pygame
        from unittest.mock import patch
        from main_gui import GameGUI, parse_cli_args

        self.assertEqual(parse_cli_args(["--ui-mode", "cinematic"]).ui_mode, "cinematic")
        self.assertTrue(parse_cli_args(["--cinematic"]).cinematic)

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            try:
                gui = GameGUI(show_start_menu=False, ui_mode="cinematic")
                gui.game = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
                snap = gui.game.get_snapshot()

                rects = gui.compute_layout_rects(1024, 768, snap, has_image=True)
                self.assertIsNotNone(rects["media"])
                self.assertEqual(rects["scene"].width, 512)
                self.assertEqual(rects["log"].width, 512)
                self.assertEqual(rects["input"].width, 512)
                self.assertEqual(rects["media"].x, 512)
                self.assertEqual(rects["media"].width, 512)

                gui.draw()
                self.assertEqual(gui._last_input_rect, rects["input"])
                self.assertIsNone(
                    gui._get_row_index_at_y(rects["log"].centery, rects["media"].centerx)
                )
                gui.draw_loading_spinner(1024, 768, snap)

                # Auch mit deaktivierter Minimap im Cinematic Mode sauber rendern
                gui.game.config["minimap"] = {"enabled": False, "position": "left_of_graphic"}
                gui.draw()
            finally:
                pygame.quit()

    def test_jerome_letter_open_and_read(self) -> None:
        for parser_cls in (RuleBasedParser, SpacyParser):
            game = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
            parser = parser_cls(game)
            game.objects["jerome_letter"]["location"] = "inventory"

            # Geschlossener Brief: untersuche zeigt Geschlossen, lies verlangt vorheriges Öffnen
            start_idx = len(game.logs)
            parser.parse("untersuche brief")
            look_closed = [e["text"] for e in game.logs[start_idx:]]
            self.assertTrue(any("Geschlossen." in t for t in look_closed))

            start_idx = len(game.logs)
            parser.parse("lies jeromes brief")
            read_closed = [e["text"] for e in game.logs[start_idx:]]
            self.assertTrue(any("erst öffnen" in t for t in read_closed))

            # Öffnen, dann lesen und erneut untersuchen
            parser.parse("öffne jeromes brief")
            self.assertTrue(game.objects["jerome_letter"]["is_open"])

            start_idx = len(game.logs)
            parser.parse("lies jeromes brief")
            read_open = [e["text"] for e in game.logs[start_idx:]]
            self.assertTrue(any("Yokohama" in t for t in read_open))

            start_idx = len(game.logs)
            parser.parse("untersuche brief")
            look_open = [e["text"] for e in game.logs[start_idx:]]
            self.assertTrue(any("Briefpapiers" in t and "Offen." in t for t in look_open))

            # Schließen funktioniert ebenfalls
            parser.parse("schließe brief")
            self.assertFalse(game.objects["jerome_letter"]["is_open"])

            # Fallback: Objekt ohne read_text lässt sich weiter über 'lies' inspizieren
            game.objects["old_coin"]["location"] = "inventory"
            start_idx = len(game.logs)
            parser.parse("lies alte münze")
            fallback_logs = [e["text"] for e in game.logs[start_idx:]]
            self.assertTrue(any("Prägung" in t for t in fallback_logs))

    def test_maupiti_saloon_piano_play_alone_and_with_audience(self) -> None:
        config = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1_disappearance.config"
        )
        self.assertIsNotNone(config)
        assert config is not None
        game = GameState(config)
        game.location = "saloon"

        # 1. Allein im Salon -> nur schlechtes Spiel, kein Publikums-Schnauben
        for npc in game.npcs:
            if npc.get("location") == "saloon":
                npc["location"] = "pier"

        rule_parser = RuleBasedParser(game)
        start_idx = len(game.logs)
        rule_parser.parse("spiele auf klavier")
        alone_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertTrue(any("schiefer Akkord" in t for t in alone_logs))
        self.assertFalse(any("verächtliches Schnauben" in t for t in alone_logs))

        # 2. Mit anwesendem NPC im Salon -> zusätzliches verächtliches Geräusch
        game.npcs[0]["location"] = "saloon"
        spacy_parser = SpacyParser(game)
        active_parser = spacy_parser if spacy_parser.available else rule_parser
        start_idx = len(game.logs)
        active_parser.parse("spiele auf klavier")
        audience_logs = [e["text"] for e in game.logs[start_idx:]]
        self.assertTrue(any("schiefer Akkord" in t for t in audience_logs))
        self.assertTrue(any("verächtliches Schnauben" in t for t in audience_logs))

    def test_play_command_edge_cases_and_schema_validation(self) -> None:
        from engine.strings import Texts

        config = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1_disappearance.config"
        )
        self.assertIsNotNone(config)
        assert config is not None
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

    def test_maupiti_three_arcs_and_optional_ep1b_chapter_chain(self) -> None:
        from engine.handlers.dialogue import DialogueHandler

        ep1_cfg = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        ep1b_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1b_bamboo_heist.config",
            raise_on_error=True,
        )
        ep2_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep2_night.config",
            raise_on_error=True,
        )
        assert ep1_cfg is not None and ep1b_cfg is not None and ep2_cfg is not None

        # Arc 1: Roy escapes with book -> ep1b_bamboo_heist -> ep2_night
        g1 = GameState(copy.deepcopy(ep1_cfg), silent=True)
        g1.tick(1)
        g1.trees.jump_to_node("ep1_roy_breakin", "approaching")
        g1.add_knowledge("ep1_roy_approaching")
        g1.location = "marie_room"
        g1.objects["marie_door"].update({"is_locked": False, "is_open": True})
        next(n for n in g1.npcs if n["id"] == "roy")["location"] = "marie_room"
        next(n for n in g1.npcs if n["id"] == "bob")["location"] = "pier"
        g1.tick(1)
        self.assertEqual(g1.trees.states["ep1_roy_breakin"]["active_node"], "beaten_no_book_unknown")

        g1.location = "saloon"
        next(n for n in g1.npcs if n["id"] == "maguy")["location"] = "saloon"
        RuleBasedParser(g1).parse("rede mit maguy")
        DialogueHandler.step(g1, "report_ep1_ambushed")
        DialogueHandler.step(g1, "tschüss")
        g1.tick(1)
        self.assertEqual(
            g1.pending_chapter_load,
            "data.modules.maupiti.chapters.ep1b_bamboo_heist.config",
        )
        self.assertEqual(
            g1.quests.states["ep1_investigation"]["outcome"],
            "ambushed_book_stolen",
        )

        transfer_1b = g1.export_transfer_state()
        g1b = GameState(copy.deepcopy(ep1b_cfg), silent=True, transfer_state=transfer_1b)
        p1b = RuleBasedParser(g1b)
        g1b.location = "pier"
        next(n for n in g1b.npcs if n["id"] == "chris")["location"] = "pier"
        p1b.parse("rede mit chris")
        DialogueHandler.step(g1b, "ask_roy_return")
        DialogueHandler.step(g1b, "tschüss")
        self.assertEqual(g1b.objects["roy_drawer_key"]["location"], "inventory")

        g1b.location = "roy_cabin"
        p1b.parse("schließe schublade auf")
        p1b.parse("öffne schublade")
        p1b.parse("nimm buch")
        self.assertEqual(g1b.objects["pirates_book"]["location"], "inventory")
        self.assertEqual(
            g1b.trees.states["ep1b_bamboo_recovery"]["outcome"],
            "recovered_from_bamboo",
        )
        self.assertEqual(
            g1b.pending_chapter_load,
            "data.modules.maupiti.chapters.ep2_night.config",
        )

        transfer_2_from_1b = g1b.export_transfer_state()
        g2_arc1 = GameState(
            copy.deepcopy(ep2_cfg),
            silent=True,
            transfer_state=transfer_2_from_1b,
        )
        g2_arc1.tick(1)
        self.assertIn("from_bamboo_heist", g2_arc1.trees.states["ep2_night_arc"]["choices"])
        next(n for n in g2_arc1.npcs if n["id"] == "maguy")["location"] = "saloon"
        RuleBasedParser(g2_arc1).parse("rede mit maguy")
        DialogueHandler.step(g2_arc1, "arc_bamboo_heist")
        DialogueHandler.step(g2_arc1, "tschüss")
        self.assertIn("ep2_maguy_night_briefed", g2_arc1.knowledge)

        # Arc 2: Roy drops book (stealth_hidden) -> direct to ep2_night
        g2 = GameState(copy.deepcopy(ep1_cfg), silent=True)
        g2.tick(1)
        g2.trees.jump_to_node("ep1_roy_breakin", "approaching")
        g2.add_knowledge("ep1_roy_approaching")
        g2.quests.states["ep1_investigation"]["stage"] = 3
        g2.location = "marie_room"
        g2.objects["marie_door"].update({"is_locked": False, "is_open": True})
        g2.hidden_in = "marie_bed"
        next(n for n in g2.npcs if n["id"] == "roy")["location"] = "marie_room"
        next(n for n in g2.npcs if n["id"] == "bob")["location"] = "pier"
        g2.tick(1)
        g2.hidden_in = None
        RuleBasedParser(g2).parse("nimm buch")
        g2.location = "saloon"
        next(n for n in g2.npcs if n["id"] == "maguy")["location"] = "saloon"
        RuleBasedParser(g2).parse("rede mit maguy")
        DialogueHandler.step(g2, "report_ep1_unknown")
        DialogueHandler.step(g2, "tschüss")
        g2.tick(1)
        self.assertEqual(g2.pending_chapter_load, "data.modules.maupiti.chapters.ep2_night.config")
        g2_arc2 = GameState(
            copy.deepcopy(ep2_cfg),
            silent=True,
            transfer_state=g2.export_transfer_state(),
        )
        g2_arc2.tick(1)
        self.assertIn("from_stealth_unknown", g2_arc2.trees.states["ep2_night_arc"]["choices"])

        # Arc 3: Roy never breaks bookshelf (bob_blocks_roy) -> direct to ep2_night
        g3 = GameState(copy.deepcopy(ep1_cfg), silent=True)
        g3.tick(1)
        g3.trees.jump_to_node("ep1_roy_breakin", "approaching")
        g3.add_knowledge("ep1_roy_approaching")
        g3.quests.states["ep1_investigation"]["stage"] = 3
        g3.location = "marie_room"
        g3.objects["marie_door"].update({"is_locked": False, "is_open": True})
        next(n for n in g3.npcs if n["id"] == "roy")["location"] = "marie_room"
        next(n for n in g3.npcs if n["id"] == "bob")["location"] = "marie_room"
        g3.tick(1)
        self.assertNotEqual(g3.objects["marie_bookshelf"].get("state"), "broken")
        self.assertTrue(g3.objects["marie_bookshelf"].get("is_locked"))
        g3.location = "saloon"
        next(n for n in g3.npcs if n["id"] == "maguy")["location"] = "saloon"
        RuleBasedParser(g3).parse("rede mit maguy")
        DialogueHandler.step(g3, "roy_bookshelf_key")
        DialogueHandler.step(g3, "tschüss")
        g3.location = "marie_room"
        RuleBasedParser(g3).parse("nimm buch")
        g3.location = "saloon"
        RuleBasedParser(g3).parse("rede mit maguy")
        DialogueHandler.step(g3, "report_ep1")
        DialogueHandler.step(g3, "tschüss")
        g3.tick(1)
        self.assertEqual(g3.pending_chapter_load, "data.modules.maupiti.chapters.ep2_night.config")
        g2_arc3 = GameState(
            copy.deepcopy(ep2_cfg),
            silent=True,
            transfer_state=g3.export_transfer_state(),
        )
        g2_arc3.tick(1)
        self.assertIn("from_bob_witness", g2_arc3.trees.states["ep2_night_arc"]["choices"])

    def test_maupiti_ep2_midnight_events_and_tides(self) -> None:
        ep2_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep2_night.config",
            raise_on_error=True,
        )
        assert ep2_cfg is not None

        # Verify zero teleport_npc in ep2_night
        self.assertNotIn("teleport_npc", str(ep2_cfg))

        g = GameState(copy.deepcopy(ep2_cfg), silent=True)
        p = RuleBasedParser(g)
        roy = next(n for n in g.npcs if n["id"] == "roy")
        anita = next(n for n in g.npcs if n["id"] == "anita")
        anton = next(n for n in g.npcs if n["id"] == "anton")
        sue = next(n for n in g.npcs if n["id"] == "sue")

        # 1. 23:00 Roy steals code_sheet_1 from saloon_piano (19:30 start = 1170)
        g.time = (23 * 60 + 5) - 1170
        roy["location"] = "saloon"
        g.tick(1)
        self.assertIn("ep2_roy_stole_code1", g.knowledge)
        self.assertEqual(g.objects["code_sheet_1"]["location"], "roy_drawer")

        # Alternate branch: player already has code_sheet_1
        g_alt = GameState(copy.deepcopy(ep2_cfg), silent=True)
        g_alt.objects["code_sheet_1"]["location"] = "inventory"
        g_alt.time = (23 * 60 + 5) - 1170
        next(n for n in g_alt.npcs if n["id"] == "roy")["location"] = "saloon"
        g_alt.tick(1)
        self.assertIn("ep2_roy_missed_code1", g_alt.knowledge)

        # 2. 00:05 Anita at well
        g.time = (24 * 60 + 5) - 1170
        g.location = "well"
        anita["location"] = "well"
        g.tick(1)
        self.assertIn("ep2_witnessed_anita_well", g.knowledge)

        # 3. 01:35 Juste murder clues spawn
        g.time = (25 * 60 + 35) - 1170
        g.tick(1)
        self.assertIn("ep2_murder_clues_spawned", g.knowledge)
        self.assertEqual(g.objects["diamond"]["location"], "juste_hut")
        self.assertEqual(g.objects["medaillon"]["location"], "north_beach")
        self.assertEqual(g.objects["juste_key"]["location"], "pier")
        self.assertEqual(g.objects["chess_book"]["location"], "roy_cabin")
        self.assertIn("Seefunkfrequenz", g.objects["roy_radio"]["desc"])

        # 4. 02:35 Anton & Sue rendezvous + bribe transactions
        g.time = (26 * 60 + 35) - 1170
        anton["location"] = "sue_room"
        sue["location"] = "sue_room"
        g.tick(1)
        self.assertIn("ep2_overheard_anton_sue", g.knowledge)

        g.location = "sue_room"
        g.objects["dollars"]["location"] = "inventory"
        g.objects["dollars"]["count"] = 50
        p.parse("benutze dollars mit anton")
        self.assertIn("ep2_anton_bribed", g.knowledge)
        p.parse("benutze dollars mit sue")
        self.assertIn("ep2_sue_bribed", g.knowledge)

        # 5. 05:05 Low tide strongbox + 05:35 Roy takes strongbox + 07:05 Juste body discovered
        g.time = (29 * 60 + 5) - 1170
        g.tick(1)
        self.assertIn("ep2_low_tide_active", g.knowledge)
        self.assertEqual(g.objects["strongbox"]["location"], "pond")

        g.time = (29 * 60 + 35) - 1170
        roy["location"] = "pond"
        g.tick(1)
        self.assertIn("ep2_roy_took_strongbox", g.knowledge)
        self.assertEqual(g.objects["strongbox"]["location"], "roy_cabin")

        g.time = (31 * 60 + 5) - 1170
        g.tick(1)
        self.assertIn("ep2_juste_murdered", g.knowledge)
        self.assertEqual(g.objects["juste_body"]["location"], "juste_hut")
        juste = next(n for n in g.npcs if n["id"] == "juste")
        self.assertEqual(juste["location"], "void")
        self.assertEqual(juste["schedule"], [])
        self.assertEqual(
            g.trees.states["ep2_midnight_timeline"]["outcome"],
            "dawn_juste_murdered",
        )

        # 6. Regression: dialogue transactions reveal clues & 'schachbuch' hits hidden_chess_book
        g_dlg = GameState(copy.deepcopy(ep2_cfg), silent=False)
        p_dlg = RuleBasedParser(g_dlg)
        g_dlg.add_knowledge("ep2_overheard_anton_sue")
        g_dlg.objects["dollars"]["location"] = "inventory"
        g_dlg.objects["dollars"]["count"] = 50
        g_dlg.location = "sue_room"
        next(n for n in g_dlg.npcs if n["id"] == "anton")["location"] = "sue_room"
        next(n for n in g_dlg.npcs if n["id"] == "sue")["location"] = "sue_room"

        p_dlg.parse("rede mit anton")
        DialogueHandler.step(g_dlg, "bribe_anton_meeting")
        DialogueHandler.step(g_dlg, "tschüss")
        self.assertIn("ep2_anton_bribed", g_dlg.knowledge)
        self.assertTrue(any("Roy nahe Justes Hütte" in e["text"] for e in g_dlg.logs))

        p_dlg.parse("rede mit sue")
        DialogueHandler.step(g_dlg, "bribe_sue_meeting")
        DialogueHandler.step(g_dlg, "tschüss")
        self.assertIn("ep2_sue_bribed", g_dlg.knowledge)
        self.assertTrue(any("Laterne Richtung Nordstrand" in e["text"] for e in g_dlg.logs))

        g_dlg.objects["chess_book"]["location"] = "inventory"
        g_dlg.location = "saloon"
        next(n for n in g_dlg.npcs if n["id"] == "roy")["location"] = "saloon"
        p_dlg.parse("rede mit roy")
        DialogueHandler.step(g_dlg, "schachbuch")
        DialogueHandler.step(g_dlg, "tschüss")
        self.assertTrue(any("Zeitvertreib auf See" in e["text"] for e in g_dlg.logs))

    def test_maupiti_ep3_finale_full_e2e(self) -> None:
        ep3_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep3_finale.config",
            raise_on_error=True,
        )
        assert ep3_cfg is not None

        # Verify zero teleport_npc in ep3_finale
        self.assertNotIn("teleport_npc", str(ep3_cfg))

        g = GameState(copy.deepcopy(ep3_cfg), silent=True)
        p = RuleBasedParser(g)
        self.assertEqual(g.location, "saloon")
        self.assertNotIn("juste", {n["id"] for n in g.npcs})
        g.tick(1)
        self.assertIn("ep3_started", g.knowledge)

        # Evidence-gating: without evidence, closing-plea correct topics stay hidden
        g_no_ev = GameState(copy.deepcopy(ep3_cfg), silent=True)
        g_no_ev.add_knowledge("ep3_plea_started")
        maguy_no_ev = next(n for n in g_no_ev.npcs if n["id"] == "maguy")
        visible_no_ev, _ = g_no_ev.dialogue_system.get_visible_topics(maguy_no_ev)
        visible_keys_no_ev = {k for k, _ in visible_no_ev}
        self.assertNotIn("plea_q1_correct", visible_keys_no_ev)
        self.assertIn("plea_q1_wrong_roy", visible_keys_no_ev)

        # 0. At 07:00, hidden topics for future events (shots, body) must not spoil early
        g_spoiler = GameState(copy.deepcopy(ep3_cfg), silent=False)
        p_spoiler = RuleBasedParser(g_spoiler)
        g_spoiler.tick(1)
        p_spoiler.parse("rede mit maguy")
        DialogueHandler.step(g_spoiler, "leiche")
        DialogueHandler.step(g_spoiler, "schüsse")
        DialogueHandler.step(g_spoiler, "tschüss")
        self.assertFalse(any("Bruce hereinkam" in e["text"] for e in g_spoiler.logs))
        self.assertFalse(any("Schüssen am Südstrand herrschte" in e["text"] for e in g_spoiler.logs))

        # 1. Piano Code #2 + Chess Book decryption of Code #1 and Code #2
        g.objects["marie_song_list"]["location"] = "inventory"
        g.objects["chess_book"]["location"] = "inventory"
        g.objects["code_sheet_1"]["location"] = "inventory"
        p.parse("benutze liedzettel mit klavier")
        self.assertIn("ep3_code2_found", g.knowledge)
        self.assertEqual(g.objects["code_sheet_2"]["location"], "saloon_piano")

        g.objects["code_sheet_2"]["location"] = "inventory"
        p.parse("benutze schachbuch mit codezettel #1")
        self.assertIn("ep3_code1_decoded", g.knowledge)
        p.parse("benutze schachbuch mit codezettel #2")
        self.assertIn("ep3_code2_decoded", g.knowledge)

        # 2. 10:30 gunshots + Roy/Chris contradiction dialogue
        g.time = (10 * 60 + 35) - 420
        g.tick(1)
        self.assertIn("ep3_shots_fired", g.knowledge)

        g.location = "south_beach"
        chris = next(n for n in g.npcs if n["id"] == "chris")
        roy = next(n for n in g.npcs if n["id"] == "roy")
        chris["location"] = "south_beach"
        roy["location"] = "south_beach"

        p.parse("rede mit chris")
        DialogueHandler.step(g, "chris_shots_claim")
        DialogueHandler.step(g, "tschüss")
        self.assertIn("ep3_chris_shots_claim", g.knowledge)

        p.parse("rede mit roy")
        DialogueHandler.step(g, "roy_shots_claim")
        self.assertIn("ep3_roy_shots_claim", g.knowledge)
        DialogueHandler.step(g, "confront_roy_shots")
        DialogueHandler.step(g, "tschüss")
        self.assertIn("ep3_shots_contradiction_resolved", g.knowledge)

        # 3. Tide cycle: 13:00 medium -> 16:00 low (Walassou + strongbox) -> 17:00 medium -> 20:00 full
        g.time = (13 * 60 + 5) - 420
        g.tick(1)
        self.assertIn("ep3_tide_medium_midday", g.knowledge)
        g.time = (16 * 60 + 5) - 420
        g.tick(1)
        self.assertIn("ep3_low_tide_walassou", g.knowledge)
        self.assertIn("Walassou", g.objects["pond_water"]["desc"])
        self.assertEqual(g.objects["strongbox"]["location"], "pond")

        # 4. Pirate cave unlock + scale puzzle (3 skulls = 2.0 kg -> opens pirate_cache)
        g.objects["pirate_cave_key"]["location"] = "inventory"
        g.location = "in_the_well"
        p.parse("öffne steintor")
        self.assertFalse(g.objects["pirate_cave_door"].get("is_locked"))
        g.objects["pirate_skull_1"]["location"] = "inventory"
        g.objects["pirate_skull_2"]["location"] = "inventory"
        g.objects["pirate_skull_3"]["location"] = "inventory"
        g.location = "pirate_cave"
        p.parse("lege bronzeschädel auf waage")
        p.parse("lege zweiten schädel auf waage")
        self.assertTrue(g.objects["pirate_cache"].get("is_locked"))
        p.parse("lege eisenschädel auf waage")
        self.assertIn("ep3_pirate_cache_opened", g.knowledge)
        self.assertFalse(g.objects["pirate_cache"].get("is_locked"))
        self.assertTrue(g.objects["pirate_cache"].get("is_open"))
        p.parse("nimm hauptbuch")
        self.assertEqual(g.objects["smuggling_ledger"]["location"], "inventory")
        p.parse("lies hauptbuch")
        self.assertIn("ep3_read_smuggling_ledger", g.knowledge)

        # Collect and inspect Lucie photo + wig before examining body
        g.objects["lucie_photo"]["location"] = "inventory"
        g.objects["wig"]["location"] = "inventory"
        p.parse("schaue foto")
        p.parse("schaue perücke")
        self.assertIn("ep3_saw_lucie_photo", g.knowledge)
        self.assertIn("ep3_inspected_wig", g.knowledge)

        # 5. 18:30 Lucie body washed up at south_beach + explicit examination
        g.time = (18 * 60 + 35) - 420
        g.location = "south_beach"
        g.tick(1)
        self.assertIn("ep3_body_washed_up", g.knowledge)
        self.assertEqual(g.objects["lucie_body"]["location"], "south_beach")
        p.parse("schaue leiche")
        g.tick(1)
        self.assertIn("ep3_lucie_body_inspected", g.knowledge)
        self.assertIn("ep3_lucie_identified", g.knowledge)

        # 6. 19:30 storm gathering -> all 8 living NPCs converge on saloon via overrides
        g.time = (19 * 60 + 35) - 420
        g.location = "saloon"
        g.tick(1)
        self.assertIn("ep3_body_reported", g.knowledge)
        self.assertIn("ep3_storm_gathering_called", g.knowledge)

        living_ids = ["maguy", "roy", "chris", "bruce", "bob", "anton", "anita", "sue"]
        for _ in range(12):
            g.tick(2)
            if all(next(n for n in g.npcs if n["id"] == nid)["location"] == "saloon" for nid in living_ids):
                break
        for nid in living_ids:
            self.assertEqual(
                next(n for n in g.npcs if n["id"] == nid)["location"],
                "saloon",
                f"NPC '{nid}' failed to gather in saloon via override",
            )

        self.assertIn("ep3_parlor_assembled", g.knowledge)
        self.assertTrue(g.objects["saloon_front_door"].get("is_locked"))

        # Storm door blocks leaving saloon during the closing plea
        p.parse("gehe süden")
        self.assertEqual(g.location, "saloon")

        # 7. Agatha Christie closing plea (6/6 correct) with Maguy
        p.parse("rede mit maguy")
        DialogueHandler.step(g, "start_closing_plea")
        self.assertIn("ep3_plea_started", g.knowledge)
        DialogueHandler.step(g, "plea_q1_correct")
        DialogueHandler.step(g, "plea_q2_correct")
        DialogueHandler.step(g, "plea_q3_correct")
        DialogueHandler.step(g, "plea_q4_correct")
        DialogueHandler.step(g, "plea_q5_correct")
        DialogueHandler.step(g, "plea_q6_correct")
        DialogueHandler.step(g, "tschüss")

        g.tick(1)
        self.assertIn("ep3_case_solved_perfect", g.knowledge)
        self.assertEqual(
            g.trees.states["ep3_final_quiz"]["outcome"],
            "case_solved_perfect",
        )
        # Storm subsides via set_weather/forget, front door unlocks, Roy is arrested & incapacitated
        self.assertEqual(g.weather, "rain")
        self.assertNotIn("ep3_storm_gathering_called", g.knowledge)
        self.assertEqual(roy["state"], "arrested")
        self.assertTrue(roy.get("incapacitated"))
        self.assertFalse(g.objects["saloon_front_door"].get("is_locked"))

        # 8. Partial and unsolved verdict branches
        g_part = GameState(copy.deepcopy(ep3_cfg), silent=True)
        for fact in ("ep3_quiz_q6_answered", "ep3_quiz_q2_correct", "ep3_quiz_q3_correct", "ep3_quiz_q5_correct"):
            g_part.add_knowledge(fact)
        g_part.tick(1)
        self.assertEqual(g_part.trees.states["ep3_final_quiz"]["outcome"], "case_solved_partial")

        g_fail = GameState(copy.deepcopy(ep3_cfg), silent=True)
        g_fail.add_knowledge("ep3_quiz_q6_answered")
        g_fail.tick(1)
        self.assertEqual(g_fail.trees.states["ep3_final_quiz"]["outcome"], "case_unsolved")

    def test_maupiti_ep2_to_ep3_campaign_transfer(self) -> None:
        ep2_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep2_night.config",
            raise_on_error=True,
        )
        assert ep2_cfg is not None
        g2 = GameState(copy.deepcopy(ep2_cfg), silent=True)
        g2.time = (31 * 60 + 5) - 1170  # 07:05 at end of ep2_night (695 min elapsed)
        g2.objects["chess_book"]["location"] = "inventory"
        g2.add_knowledge("ep2_juste_murdered")
        g2.add_knowledge("ep2_reported_juste_murder")
        g2.add_knowledge("ep2_roy_took_strongbox")
        g2.tick(1)
        self.assertEqual(
            g2.pending_chapter_load,
            "data.modules.maupiti.chapters.ep3_finale.config",
        )

        ep3_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep3_finale.config",
            raise_on_error=True,
        )
        assert ep3_cfg is not None
        transfer = g2.export_transfer_state()
        g3 = GameState(copy.deepcopy(ep3_cfg), silent=True, transfer_state=transfer)
        self.assertEqual(g3.time, 0)
        self.assertEqual(g3.format_time_display(), "07:00")
        self.assertEqual(g3.objects["chess_book"]["location"], "inventory")
        self.assertIn("ep2_juste_murdered", g3.knowledge)
        self.assertIn("ep2_reported_juste_murder", g3.knowledge)
        g3.tick(1)
        self.assertEqual(g3.objects["strongbox"]["location"], "roy_cabin")
        # Jumping directly to 16:00 low tide works without spawning duplicate strongbox at pond
        g3.time = (16 * 60 + 5) - 420
        g3.tick(1)
        self.assertIn("ep3_low_tide_walassou", g3.knowledge)
        self.assertEqual(g3.objects["strongbox"]["location"], "roy_cabin")

    def test_maupiti_ep1_doors_piano_one_time_bribes_and_ladder(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
        p = RuleBasedParser(g)

        # 1. saloon_piano starts locked in Ep1
        self.assertTrue(g.objects["saloon_piano"].get("is_locked"))
        g.location = "saloon"
        p.parse("öffne klavier")
        self.assertFalse(g.objects["saloon_piano"].get("is_open"))

        # 2. Bob bribe is strictly one-time
        g.add_knowledge("ep1_maguy_briefed")
        g.objects["dollars"]["location"] = "inventory"
        g.objects["dollars"]["count"] = 25
        g.location = "pier"
        bob = next(n for n in g.npcs if n["id"] == "bob")
        bob["location"] = "pier"
        p.parse("rede mit bob")
        DialogueHandler.step(g, "bribe")
        self.assertIn("ep1_bribed_bob", g.knowledge)
        dollars_after_first = g.objects["dollars"]["count"]
        DialogueHandler.step(g, "bribe")
        DialogueHandler.step(g, "tschüss")
        self.assertEqual(g.objects["dollars"]["count"], dollars_after_first)

        # 3. bamboo_hold climbs up to bruce_cabin, and bruce_ladder climbs down to bamboo_hold
        g.location = "bamboo_hold"
        p.parse("klettere hoch")
        self.assertEqual(g.location, "bruce_cabin")
        p.parse("klettere leiter")
        self.assertEqual(g.location, "bamboo_hold")

    def test_maupiti_ep2_midnight_schedule_stepped_wait_and_murder(self) -> None:
        ep2_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep2_night.config",
            raise_on_error=True,
        )
        assert ep2_cfg is not None
        g = GameState(copy.deepcopy(ep2_cfg), silent=False)
        p = RuleBasedParser(g)

        # 19:30 -> Roy must not jump into future 00:30 saloon prowl yet
        roy = next(n for n in g.npcs if n["id"] == "roy")
        g.tick(5)
        self.assertNotEqual(roy["location"], "saloon")

        # Stepped wait in saloon interrupts cleanly when Roy arrives; quiet room finishes until 01:35
        g.location = "marie_room"
        p.parse("warte bis 01:35")
        while g.format_time_display() != "01:35":
            p.parse("warte bis 01:35")
        juste = next(n for n in g.npcs if n["id"] == "juste")
        self.assertIn("ep2_murder_clues_spawned", g.knowledge)
        self.assertFalse(juste.get("alive", True))
        self.assertEqual(juste["location"], "void")
        self.assertEqual(g.weather, "rain")
        self.assertTrue(g.objects["juste_hut_door"].get("is_locked"))

    def test_maupiti_ep3_show_verb_scale_three_skulls_and_closed_door_ai(self) -> None:
        ep3_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep3_finale.config",
            raise_on_error=True,
        )
        assert ep3_cfg is not None
        g = GameState(copy.deepcopy(ep3_cfg), silent=False)
        p = RuleBasedParser(g)

        # show / zeige outside dialogue triggers hidden topic response
        g.location = "pier"
        chris = next(n for n in g.npcs if n["id"] == "chris")
        chris["location"] = "pier"
        g.objects["smuggling_ledger"]["location"] = "inventory"
        p.parse("zeige hauptbuch an chris")
        self.assertTrue(any("Waffenlieferungen über Maupiti" in e["text"] for e in g.logs))

        # Pirate scale with only 2 skulls must NOT open pirate_cache
        g.objects["pirate_skull_1"]["location"] = "inventory"
        g.objects["pirate_skull_2"]["location"] = "inventory"
        g.location = "pirate_cave"
        p.parse("lege bronzeschädel auf waage")
        p.parse("lege zweiten schädel auf waage")
        self.assertTrue(g.objects["pirate_cache"].get("is_locked"))

        # Closed unlocked marie_door does not block NPC pathfinding (can_open_doors=True)
        roy = next(n for n in g.npcs if n["id"] == "roy")
        roy["location"] = "marie_room"
        g.objects["marie_door"].update({"is_locked": False, "is_open": False})
        path = g.pathfinder.find_path("marie_room", "saloon", can_open_unlocked_doors=bool(roy.get("can_open_doors")))
        self.assertEqual(path, ["saloon"])

    def test_maupiti_llm_grounding_and_hud_decoupling(self) -> None:
        from engine.systems.llm_grounding import build_prompts

        g = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p = RuleBasedParser(g)
        bob = next(n for n in g.npcs if n["id"] == "bob")
        snap = g.get_snapshot()
        self.assertFalse(snap["show_stability"])
        self.assertEqual(snap["weather"], "windy")
        p.parse("karte")
        self.assertTrue(any("INSELKARTE (Bekannte Orte auf Maupiti)" in e["text"] for e in g.logs))

        # oracle disabled in Maupiti
        p.parse("orakel")
        self.assertTrue(any("nicht zur Verfügung" in e["text"] for e in g.logs))

        prompt, _ = build_prompts(g, bob, player_text="Bonjour!")
        self.assertNotIn("science-fiction", prompt.lower())
        self.assertNotIn("Station stability", prompt)
        self.assertIn("Current time:", prompt)
        self.assertIn("Weather:", prompt)
        self.assertNotIn("Active quests:", prompt)

    def test_maupiti_freeform_dialogue_notes_and_closing_plea_options(self) -> None:
        from engine.strings import Texts

        # Ep1 Maguy: freeform hides numbered options, accepts free question & notizen in-dialogue
        g1 = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p1 = RuleBasedParser(g1)
        g1.location = "saloon"
        maguy1 = next(n for n in g1.npcs if n["id"] == "maguy")
        maguy1["location"] = "saloon"
        p1.parse("rede mit maguy")
        self.assertTrue(any(Texts.DIALOGUE_FREEFORM_PROMPT in e["text"] for e in g1.logs))
        self.assertFalse(any(e["text"].startswith("Optionen:") for e in g1.logs))

        DialogueHandler.step(g1, "Können Sie mir erzählen was mit Marie passiert ist?")
        self.assertIn("ep1_maguy_briefed", g1.knowledge)
        DialogueHandler.step(g1, "notizen")
        self.assertTrue(g1.dialogue_active)
        self.assertTrue(any("Diskretion" in e["text"] for e in g1.logs))
        DialogueHandler.step(g1, "tschüss")

        # Ep3 closing plea: structured interrogation STILL renders numbered [1]/[2]/[3] choices
        ep3_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep3_finale.config",
            raise_on_error=True,
        )
        assert ep3_cfg is not None
        g3 = GameState(copy.deepcopy(ep3_cfg), silent=False)
        g3.add_knowledge("ep3_parlor_assembled")
        g3.location = "saloon"
        maguy3 = next(n for n in g3.npcs if n["id"] == "maguy")
        maguy3["location"] = "saloon"
        DialogueHandler.talk(g3, ["maguy"])
        self.assertTrue(any(e["text"].startswith("Optionen:") for e in g3.logs))
        DialogueHandler.step(g3, "1")
        self.assertIn("ep3_plea_started", g3.knowledge)

    def test_maupiti_observed_theft_and_owner_confrontation(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p = RuleBasedParser(g)

        # 1. Owner Bob in bob_cabin stops Jérôme from opening wardrobe or stealing cash
        g.location = "bob_cabin"
        bob = next(n for n in g.npcs if n["id"] == "bob")
        bob["location"] = "bob_cabin"
        p.parse("öffne schrank")
        self.assertFalse(g.objects["bob_wardrobe"].get("is_open"))
        self.assertIn("maupiti_caught_by_bob", g.knowledge)
        self.assertTrue(any("schnüffelt" in e["text"] for e in g.logs))

        g.objects["bob_wardrobe"]["is_open"] = True
        p.parse("nimm notgroschen")
        self.assertEqual(g.objects["dollars_bob_stash"]["location"], "bob_wardrobe")
        self.assertTrue(any("Ersparnissen" in e["text"] for e in g.logs))

        # 2. Non-owner witness (Anton) also blocks stealing until room is clear
        bob["location"] = "pier"
        anton = next(n for n in g.npcs if n["id"] == "anton")
        anton["location"] = "bob_cabin"
        p.parse("nimm notgroschen")
        self.assertEqual(g.objects["dollars_bob_stash"]["location"], "bob_wardrobe")
        anton["location"] = "pier"
        p.parse("nimm notgroschen")
        self.assertNotEqual(g.objects["dollars_bob_stash"]["location"], "bob_wardrobe")

        # 3. Owner Roy throws player out of roy_cabin and slams drawer shut
        g.location = "roy_cabin"
        roy = next(n for n in g.npcs if n["id"] == "roy")
        roy["location"] = "roy_cabin"
        p.parse("öffne schublade")
        self.assertIn("maupiti_caught_by_roy", g.knowledge)
        self.assertFalse(g.objects["roy_drawer"].get("is_open"))
        self.assertEqual(g.location, "bruce_cabin")

        # 4. Private garden cache blocked when observed, reachable when alone
        g.location = "garden"
        bob["location"] = "garden"
        p.parse("öffne steinplatte")
        self.assertFalse(g.objects["garden_stone_slab"].get("is_open"))
        bob["location"] = "pier"
        p.parse("öffne steinplatte")
        self.assertTrue(g.objects["garden_stone_slab"].get("is_open"))

        # 5. Normal linked_exit doors stay usable even with NPC present; dead NPC does not block
        g.location = "anita_room"
        anita = next(n for n in g.npcs if n["id"] == "anita")
        anita["location"] = "anita_room"
        p.parse("öffne tür")
        self.assertTrue(g.objects["anita_door"].get("is_open"))

        g.location = "juste_hut"
        juste = next(n for n in g.npcs if n["id"] == "juste")
        juste["location"] = "juste_hut"
        juste["alive"] = False
        p.parse("öffne schrank")
        self.assertTrue(g.objects["juste_cupboard"].get("is_open"))


if __name__ == "__main__":
    unittest.main()
