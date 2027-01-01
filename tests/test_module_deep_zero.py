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


class DeepZeroModuleTests(unittest.TestCase):
    ep0: dict[str, Any]
    ep0_arrival: dict[str, Any]
    ep1: dict[str, Any]
    ep2: dict[str, Any]
    ep3: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep0 = StoryLoader.load_chapter(EP0, raise_on_error=True)
        ep0_arrival = StoryLoader.load_chapter(EP0_ARRIVAL, raise_on_error=True)
        ep1 = StoryLoader.load_chapter(EP1, raise_on_error=True)
        ep2 = StoryLoader.load_chapter(EP2, raise_on_error=True)
        ep3 = StoryLoader.load_chapter(EP3, raise_on_error=True)
        assert (
            ep0 is not None
            and ep0_arrival is not None
            and ep1 is not None
            and ep2 is not None
            and ep3 is not None
        )
        cls.ep0 = ep0
        cls.ep0_arrival = ep0_arrival
        cls.ep1 = ep1
        cls.ep2 = ep2
        cls.ep3 = ep3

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
        self.assertEqual(game1.pending_chapter_load, EP2)
        ep2_cfg = copy.deepcopy(self.ep2)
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
        self.assertEqual(game2.pending_chapter_load, EP3)
        ep3_cfg = copy.deepcopy(self.ep3)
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

    def test_ep3_rusty_absent_when_not_repaired_in_ep2(self) -> None:
        ep3_cfg = copy.deepcopy(self.ep3)
        game3 = GameState(ep3_cfg)
        game3.tick(1)
        rusty = next(npc for npc in game3.npcs if npc["id"] == "rusty")
        self.assertEqual(rusty["location"], LOC_VOID)

    def test_deep_zero_rusty_core_easter_egg_ep2_to_ep3(self) -> None:
        ep2_cfg = copy.deepcopy(self.ep2)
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
        ep3_cfg = copy.deepcopy(self.ep3)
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
        sato = next(npc for npc in game.npcs if npc["id"] == "sato")
        visible_after_briefing, _ = game.dialogue_system.get_visible_topics(sato)
        self.assertNotIn("welcome", [topic for topic, _ in visible_after_briefing])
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
        time_before_sleep = game.time
        logs_before_sleep = len(game.get_logs())
        parser.parse("benutze datapad mit schlafkoje")
        self.assertIn("ep0_day2_started", game.knowledge)
        self.assertGreaterEqual(game.time, time_before_sleep + 480)
        sleep_logs = [entry["text"] for entry in game.get_logs()[logs_before_sleep:]]
        sleep_action_idx = next(i for i, txt in enumerate(sleep_logs) if "meldest deine erste Schicht" in txt)
        day2_banner_idx = next(i for i, txt in enumerate(sleep_logs) if "TAG 2 AUF DEEP ZERO" in txt)
        self.assertLess(sleep_action_idx, day2_banner_idx)

        rusty = next(npc for npc in game.npcs if npc["id"] == "rusty")
        self.assertEqual(sato["location"], "core_gallery")
        self.assertEqual(rusty["location"], "outer_bulkhead")

        # Tag 2: Kantine -> Kern-Galerie -> Messkonsole prüfen
        parser.parse("n")
        self.assertTrue(any("klapperig" in entry["text"] for entry in game.get_logs()))
        parser.parse("n")
        parser.parse("n")
        logs_before_console = len(game.get_logs())
        parser.parse("benutze datapad mit messkonsole")
        self.assertIn("ep0_core_checked", game.knowledge)
        console_logs = [entry["text"] for entry in game.get_logs()[logs_before_console:]]
        couple_idx = next(i for i, txt in enumerate(console_logs) if "koppelst dein Stations-Datapad" in txt)
        reaction_idx = next(i for i, txt in enumerate(console_logs) if "Kern-Telemetrie ist sauber" in txt)
        self.assertLess(couple_idx, reaction_idx)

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
        ep1_cfg = copy.deepcopy(self.ep1)
        game1 = GameState(ep1_cfg, transfer_state=game.export_transfer_state())
        self.assertNotIn("ep1_quest_started", game1.knowledge)
        self.assertEqual(game1.objects["parents_photo"]["location"], "inventory")

    def test_deep_zero_assets_wired_and_core_scoped(self) -> None:
        from engine.ui import AssetLoader

        for ep, cfg in (
            (EP1, self.ep1),
            (EP2, self.ep2),
            (EP3, self.ep3),
        ):
            loader = AssetLoader(cfg["asset_dir"])
            for room_id, room in cfg["rooms"].items():
                self.assertTrue(room.get("img"), f"{ep}:{room_id} missing img")
                self.assertIsNotNone(loader._find_image_path(str(room["img"])))

        ep1_cfg = copy.deepcopy(self.ep1)
        game1 = GameState(ep1_cfg)
        core = next(n for n in game1.npcs if n["id"] == "core_ai")
        topics = game1.dialogue_system.get_visible_topics(core)[0]
        joined_text = " ".join(str(e.get("text", "")) for _, e in topics if isinstance(e, dict))
        self.assertNotIn("Elena Vance", joined_text)

    def test_deep_zero_ep2_to_ep3_does_not_collide_chapter_local_event_id(self) -> None:
        ep2 = copy.deepcopy(self.ep2)
        ep3 = copy.deepcopy(self.ep3)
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

    def test_test_lab_expanded_sandbox_end_to_end(self) -> None:
        from engine.parser.rule_based import RuleBasedParser
        from engine.ui.minimap import build_minimap_layout

        cfg = copy.deepcopy(self.ep0)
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

    def test_ep0_arrival_cantina_table_and_take_coffee(self) -> None:
        ep0_cfg = StoryLoader.load_chapter("data.modules.deep_zero.chapters.ep0_arrival.config")
        self.assertIsNotNone(ep0_cfg)
        assert ep0_cfg is not None
        game = GameState(ep0_cfg, silent=True)
        self.assertEqual(game.objects["cantina_table"]["name"], "Kantinentisch")

        game.location = "cantina_mess"
        parser = SpacyParser(game)
        parser.parse("nimm kaffee")
        self.assertEqual(game.objects["coffee_mug"]["location"], "inventory")
        self.assertNotEqual(game.objects["coffee_machine"]["location"], "inventory")


if __name__ == "__main__":
    unittest.main()
