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


class MaupitiModuleTests(unittest.TestCase):
    maupiti_ep1: dict[str, Any]
    maupiti_ep1b: dict[str, Any]
    maupiti_ep2: dict[str, Any]
    maupiti_ep3: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        ep1 = StoryLoader.load_chapter(MAUPITI_EP1, raise_on_error=True)
        ep1b = StoryLoader.load_chapter(MAUPITI_EP1B, raise_on_error=True)
        ep2 = StoryLoader.load_chapter(MAUPITI_EP2, raise_on_error=True)
        ep3 = StoryLoader.load_chapter(MAUPITI_EP3, raise_on_error=True)
        assert ep1 is not None and ep1b is not None and ep2 is not None and ep3 is not None
        cls.maupiti_ep1 = ep1
        cls.maupiti_ep1b = ep1b
        cls.maupiti_ep2 = ep2
        cls.maupiti_ep3 = ep3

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

        anita = next(n for n in game.npcs if n["id"] == "anita")
        sue = next(n for n in game.npcs if n["id"] == "sue")
        anita["location"] = "anita_room"
        anita["path"] = []
        sue["location"] = "anita_room"
        sue["path"] = []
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

        # Beide Schlüssel sind jetzt erreichbar und öffnen die zugehörigen Türen (sofern Maguy nicht im Zimmer ist).
        maguy = next(n for n in game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        maguy["stay_until"] = game.time + 20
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

        game.objects["storm_lantern"]["location"] = "inventory"
        game.objects["storm_lantern"]["lit"] = True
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
        g.objects["storm_lantern"]["location"] = "inventory"
        g.objects["storm_lantern"]["lit"] = True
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

        # 6. 19:30 storm gathering -> all 8 living NPCs converge on saloon via overrides -> storm blackout
        g.objects["storm_lantern"]["lit"] = False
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
        self.assertTrue(g.is_room_dark("saloon"))
        self.assertFalse(g.objects["saloon_lamp"].get("lit"))

        # Storm door blocks leaving saloon; relight table lamp for closing plea
        p.parse("gehe süden")
        self.assertEqual(g.location, "saloon")
        p.parse("schalte petroleumlampe ein")
        self.assertFalse(g.is_room_dark("saloon"))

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
        g.objects["storm_lantern"]["location"] = "inventory"
        g.objects["storm_lantern"]["lit"] = True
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

    def test_maupiti_ep1_freeform_maguy_briefing_unlocks_marie_room(self) -> None:
        phrases = [
            "Wie kann ich Ihnen helfen?",
            "Können Sie mir das Zimmer aufschließen?",
            "Kapitän Bob schickt mich wegen Marie",
        ]
        for phrase in phrases:
            g = GameState(copy.deepcopy(self.maupiti_ep1))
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

    def test_maupiti_ep1_unshadowed_keywords_and_dative(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1))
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
        g = GameState(copy.deepcopy(self.maupiti_ep1))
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

        # Normal look and GUI snapshot also mask Roy and omit his portrait
        g.logs.clear()
        ExplorationHandler.look(g, [])
        self.assertTrue(any("Eine dunkle Gestalt" in e["text"] for e in g.logs))
        self.assertFalse(any("Roy" in e["text"] for e in g.logs))
        snap = g.get_snapshot()
        self.assertIn("Eine dunkle Gestalt", snap["present_npcs"])
        self.assertNotIn("Roy", snap["present_npcs"])
        if roy.get("img"):
            self.assertNotIn(roy["img"], snap["present_npc_imgs"])

        # Fleeing after break-in without identification -> still masked
        g.add_knowledge("ep1_roy_breakin_done")
        self.assertEqual(g.ai.get_display_name(roy), "Eine dunkle Gestalt")

        # Once arrived at pier -> normal name restored
        roy["location"] = "pier"
        self.assertEqual(g.ai.get_display_name(roy), "Roy")

        # Once identified -> normal name and portrait even in marie_room
        roy["location"] = "marie_room"
        g.add_knowledge("ep1_roy_identified")
        self.assertEqual(g.ai.get_display_name(roy), "Roy")
        snap_identified = g.get_snapshot()
        self.assertIn("Roy", snap_identified["present_npcs"])
        if roy.get("img"):
            self.assertIn(roy["img"], snap_identified["present_npc_imgs"])

        # Dead NPCs are excluded from hidden look and GUI snapshot
        roy["alive"] = False
        g.hidden_in = "marie_bed"
        g.logs.clear()
        ExplorationHandler.look(g, [])
        self.assertFalse(any("Roy" in e["text"] for e in g.logs))
        g.hidden_in = None
        snap_dead = g.get_snapshot()
        self.assertNotIn("Roy", snap_dead["present_npcs"])

    def test_maupiti_ep1_bob_accepts_follow_order_in_dialogue(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1))
        bob = next(n for n in g.npcs if n["id"] == "bob")
        bob["location"] = g.location
        g.add_knowledge("ep1_bob_contradicted")

        g.dialogue_system.start_dialogue(bob)
        ActionDispatcher.dialogue_step(g, "Komm mit, folge mir!")
        self.assertEqual(bob.get("active_order", {}).get("type"), "follow")

        # Imperative stay/dismiss/vocative variants also work
        ActionDispatcher.dialogue_step(g, "Bob, bleib hier")
        self.assertEqual(bob.get("active_order", {}).get("type"), "stay")
        ActionDispatcher.dialogue_step(g, "Bitte folge mir!")
        self.assertEqual(bob.get("active_order", {}).get("type"), "follow")
        ActionDispatcher.dialogue_step(g, "Weitermachen")
        self.assertIsNone(bob.get("active_order"))

        # Conversational sentences and questions must NOT hijack into orders
        for utterance in (
            "Ist das Zimmer frei?",
            "Warum warten wir?",
            "Komm schon, sag mir die Wahrheit!",
            "Halt, ich habe noch eine Frage.",
        ):
            bob.pop("active_order", None)
            g.logs.clear()
            ActionDispatcher.dialogue_step(g, utterance)
            self.assertIsNone(bob.get("active_order"), f"Hijacked utterance: {utterance!r}")

    def test_maupiti_dynamic_room_img_variants_and_assets(self) -> None:
        loader = AssetLoader(self.maupiti_ep1["asset_dir"])
        checked: set[str] = set()
        for cfg in (self.maupiti_ep1, self.maupiti_ep2, self.maupiti_ep3):
            for room in cfg["rooms"].values():
                for variant in room.get("img_variants", []):
                    img_key = variant["img"]
                    if img_key in checked:
                        continue
                    path = loader._find_image_path(img_key)
                    self.assertIsNotNone(path, f"Missing image asset for variant {img_key!r}")
                    assert path is not None
                    from PIL import Image

                    with Image.open(path) as im:
                        self.assertEqual(im.size, (256, 192), f"Bad size for {img_key}")
                        self.assertEqual(im.mode, "RGB", f"Bad mode for {img_key}")
                    checked.add(img_key)
        self.assertGreaterEqual(len(checked), 9)

        # Weather priority on in_front_of_maguys
        g1 = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
        g1.weather = "clear"
        self.assertEqual(g1.get_room_img("in_front_of_maguys"), "maupiti_in_front_of_maguys")
        g1.weather = "storm"
        self.assertEqual(g1.get_room_img("in_front_of_maguys"), "maupiti_in_front_of_maguys_storm")

        # Low tide beats night on pond
        g2 = GameState(copy.deepcopy(self.maupiti_ep2), silent=True)
        g2.config["meta"]["clock_start_minutes"] = 22 * 60
        self.assertEqual(g2.get_room_img("pond"), "maupiti_pond_night")
        self.assertEqual(g2.get_room_img("saloon"), "maupiti_saloon_night")
        g2.add_knowledge("ep2_low_tide_active")
        self.assertEqual(g2.get_room_img("pond"), "maupiti_pond_low_tide")

        # EP3 pirate cave open & parlor assembled
        g3 = GameState(copy.deepcopy(self.maupiti_ep3), silent=True)
        g3.config["meta"]["clock_start_minutes"] = 10 * 60
        self.assertEqual(g3.get_room_img("pirate_cave"), "maupiti_pirate_cave")
        g3.add_knowledge("ep3_pirate_cache_opened")
        self.assertEqual(g3.get_room_img("pirate_cave"), "maupiti_pirate_cave_open")
        self.assertEqual(g3.get_room_img("saloon"), "maupiti_saloon")
        g3.add_knowledge("ep3_parlor_assembled")
        self.assertEqual(g3.get_room_img("saloon"), "maupiti_saloon_night")

    def test_maupiti_ep1_playtest_regression_fixes(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1))
        p = RuleBasedParser(g)

        # 1. Generic "schlüssel" right after Maguy's briefing must NOT trigger locked-bookshelf refusal
        g.location = "saloon"
        maguy = next(n for n in g.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        g.add_knowledge("ep1_maguy_briefed")
        g.dialogue_system.start_dialogue(maguy)
        ActionDispatcher.dialogue_step(g, "schlüssel")
        self.assertNotIn("ep1_maguy_bookshelf_refused", g.knowledge)
        ActionDispatcher.dialogue_step(g, "tschüss")

        # 2. saloon_piano locked message must not spoil the hidden resonance compartment
        g.logs.clear()
        p.parse("öffne klavier")
        self.assertFalse(any("Resonanzfach" in e["text"] for e in g.logs))

        # 3. Unlocked closed container shows [GESCHLOSSEN], locked shows [VERSCHLOSSEN]
        g.location = "jerome_cabin"
        g.logs.clear()
        ExplorationHandler.look(g, [])
        look_text = " ".join(e["text"] for e in g.logs)
        self.assertIn("[GESCHLOSSEN]", look_text)
        g.objects["jerome_cupboard"]["is_locked"] = True
        g.logs.clear()
        ExplorationHandler.look(g, [])
        look_locked = " ".join(e["text"] for e in g.logs)
        self.assertIn("[VERSCHLOSSEN]", look_locked)

        # 4. Invalid known direction uses localized German name
        g.location = "anita_room"
        g.logs.clear()
        p.parse("südost")
        self.assertTrue(any("Südost" in e["text"] for e in g.logs))
        self.assertFalse(any("southeast" in e["text"] for e in g.logs))

        # 5. Examining jewel_box then taking it does NOT fire ep1_found_jewel_box redundantly
        g.location = "marie_room"
        g.objects["marie_aquarium"]["is_open"] = True
        p.parse("untersuche schmuckkästchen")
        self.assertIn("ep1_clue_jewel_box", g.knowledge)
        g.logs.clear()
        p.parse("nimm schmuckkästchen")
        self.assertFalse(any("Hinweis gesichert: Hinter dem Aquarium" in e["text"] for e in g.logs))

        # 6. Roy is NOT re-masked in bruce_cabin after break-in finishes
        roy = next(n for n in g.npcs if n["id"] == "roy")
        g.knowledge.add("ep1_roy_breakin_done")
        g.knowledge.discard("ep1_roy_identified")
        roy["location"] = "saloon"
        self.assertEqual(g.ai.get_display_name(roy), "Eine dunkle Gestalt")
        roy["location"] = "bruce_cabin"
        self.assertEqual(g.ai.get_display_name(roy), "Roy")

        # 7. Maguy report_ep1_unknown matches 'eindringling'
        g.location = "saloon"
        maguy["location"] = "saloon"
        g.knowledge.add("ep1_found_pirates_book")
        g.dialogue_system.start_dialogue(maguy)
        ActionDispatcher.dialogue_step(g, "Ich habe den Eindringling beobachtet")
        self.assertIn("ep1_reported_to_maguy", g.knowledge)

        # 8. EP2 examining juste_body learns ep2_juste_murdered immediately
        g2 = GameState(copy.deepcopy(self.maupiti_ep2), silent=True)
        g2.location = "juste_hut"
        g2.objects["juste_body"]["location"] = "juste_hut"
        RuleBasedParser(g2).parse("schaue leiche")
        self.assertIn("ep2_juste_murdered", g2.knowledge)

    def test_maupiti_paket1_lighting_darkness_lantern_and_blackout(self) -> None:
        # 1. EP1: Dark interior rooms, portable storm_lantern + fuel + kerosene refill, maguy_lamp dual use
        g1 = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p1 = RuleBasedParser(g1)
        self.assertTrue(g1.is_room_dark("bamboo_hold"))
        self.assertTrue(g1.is_room_dark("in_the_well"))
        self.assertTrue(g1.is_room_dark("pirate_cave"))

        g1.location = "bamboo_hold"
        p1.parse("nimm patronenhülse")
        self.assertEqual(g1.objects["bullet"]["location"], "bamboo_hold")

        g1.location = "jerome_cabin"
        p1.parse("nimm sturmlaterne")
        p1.parse("schalte sturmlaterne ein")
        self.assertEqual(g1.objects["storm_lantern"]["location"], "inventory")
        self.assertTrue(g1.objects["storm_lantern"]["lit"])
        g1.tick(10)
        self.assertEqual(g1.objects["storm_lantern"]["fuel"], 109)

        g1.location = "bamboo_hold"
        self.assertFalse(g1.is_room_dark("bamboo_hold"))
        p1.parse("nimm patronenhülse")
        self.assertEqual(g1.objects["bullet"]["location"], "inventory")

        # Refill storm lantern with kerosene can from kitchen cupboard
        g1.location = "kitchen"
        p1.parse("nimm petroleumkanne")
        p1.parse("benutze petroleumkanne mit sturmlaterne")
        self.assertEqual(g1.objects["storm_lantern"]["fuel"], 120)
        self.assertFalse(g1.objects["storm_lantern"]["lit"])

        # maguy_lamp works both as light source and container for pirate_cave_key (when Maguy is not watching)
        maguy = next(n for n in g1.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        maguy["stay_until"] = g1.time + 20
        g1.location = "maguy_room"
        self.assertTrue(g1.objects["maguy_lamp"]["lit"])
        p1.parse("schalte messinglampe aus")
        self.assertFalse(g1.objects["maguy_lamp"]["lit"])
        p1.parse("öffne messinglampe")
        p1.parse("nimm eisenschlüssel")
        self.assertEqual(g1.objects["pirate_cave_key"]["location"], "inventory")

        # 2. EP2: outdoor_dark_at_night darkens outdoor trails at 19:30, but pier & in_front_of_maguys stay lit
        transfer = g1.export_transfer_state()
        g2 = GameState(copy.deepcopy(self.maupiti_ep2), silent=True, transfer_state=transfer)
        self.assertEqual(g2.objects["storm_lantern"]["location"], "inventory")
        self.assertFalse(g2.is_room_dark("pier"))
        self.assertFalse(g2.is_room_dark("in_front_of_maguys"))
        for dark_outdoor in ("garden", "north_beach", "south_beach", "in_front_of_justes", "pond", "well"):
            self.assertTrue(g2.is_room_dark(dark_outdoor), f"{dark_outdoor} should be dark at night")

        # Carrying lit storm_lantern illuminates dark outdoor locations when player is there
        RuleBasedParser(g2).parse("schalte sturmlaterne ein")
        g2.location = "well"
        self.assertFalse(g2.is_room_dark("well"))

    def test_maupiti_paket2_portals_cabin_doors_and_owner_presence(self) -> None:
        # 1. marie_window (marie_room <-> garden): peek learns clue, pass_items works, impassable, garden stays dark at night
        g1 = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p1 = RuleBasedParser(g1)
        g1.location = "garden"
        start_logs = len(g1.logs)
        p1.parse("spähe durch maries fenster")
        peek_out = "\n".join(e["text"] for e in g1.logs[start_logs:])
        self.assertIn("Maries Zimmer", peek_out)
        self.assertIn("ep1_clue_window_inside", g1.knowledge)

        # Cannot walk through marie_window to bypass Maguy's locked marie_door
        self.assertTrue(g1.objects["marie_door"]["is_locked"])
        p1.parse("gehe durch maries fenster")
        self.assertEqual(g1.location, "garden")

        # pass_items passes small item from marie_room to garden
        g1.location = "marie_room"
        g1.objects["jerome_letter"]["location"] = "inventory"
        p1.parse("reiche brief durch maries fenster")
        self.assertEqual(g1.objects["jerome_letter"]["location"], "garden")

        g2 = GameState(copy.deepcopy(self.maupiti_ep2), silent=False)
        p2 = RuleBasedParser(g2)
        self.assertTrue(g2.is_room_dark("garden"))
        self.assertTrue(g2.connections.is_object_visible_in_dark(g2.objects["marie_window"], "garden"))

        # 2. kitchen_window (kitchen <-> in_front_of_maguys): clear sight sees NPC on veranda, opening boosts acoustics
        chris = next(n for n in g1.npcs if n["id"] == "chris")
        chris["location"] = "in_front_of_maguys"
        g1.location = "kitchen"
        closed_tx, _ = g1.acoustics.get_audibility_info("in_front_of_maguys", "kitchen", use_player_tools=False)
        self.assertAlmostEqual(closed_tx, 0.25, places=2)
        start_logs = len(g1.logs)
        p1.parse("schaue durch küchenfenster")
        self.assertIn("Chris", "\n".join(e["text"] for e in g1.logs[start_logs:]))
        p1.parse("öffne küchenfenster")
        open_tx, _ = g1.acoustics.get_audibility_info("in_front_of_maguys", "kitchen", use_player_tools=False)
        self.assertAlmostEqual(open_tx, 0.85, places=2)

        # 3. sue_window (sue_room <-> garden): in EP2 night at 02:35, peek from dark garden sees Anton & Sue and opening boosts acoustics
        anton2 = next(n for n in g2.npcs if n["id"] == "anton")
        sue2 = next(n for n in g2.npcs if n["id"] == "sue")
        anton2["location"] = "sue_room"
        sue2["location"] = "sue_room"
        g2.time = (24 + 2) * 60 + 35 - 1170
        g2.tick(1)
        self.assertIn("ep2_overheard_anton_sue", g2.knowledge)
        g2.location = "garden"
        self.assertTrue(g2.is_room_dark("garden"))
        start_logs = len(g2.logs)
        p2.parse("spähe durch sues fenster")
        sue_peek = "\n".join(e["text"] for e in g2.logs[start_logs:])
        self.assertIn("Anton", sue_peek)
        self.assertIn("Sue", sue_peek)
        sue_closed_tx = g2.acoustics.get_audibility_through_neighbor(
            "sue_room", "garden", "sue_room", tool_bonus=0.0
        )
        self.assertAlmostEqual(sue_closed_tx, 0.25, places=2)
        p2.parse("öffne sues fenster")
        sue_open_tx = g2.acoustics.get_audibility_through_neighbor(
            "sue_room", "garden", "sue_room", tool_bonus=0.0
        )
        self.assertAlmostEqual(sue_open_tx, 0.9, places=2)
        sue_best_tx, _ = g2.acoustics.get_audibility_info("sue_room", "garden", use_player_tools=False)
        self.assertAlmostEqual(sue_best_tx, 0.9, places=2)

        # 4. All 6 cabin linked_exit doors exist, closed doors damp & block player until opened, NPCs still pathfind
        cabin_doors = (
            "jerome_cabin_door",
            "bob_cabin_door",
            "anton_cabin_door",
            "bruce_cabin_door",
            "roy_cabin_door",
            "chris_cabin_door",
        )
        g1_doors = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
        p1_doors = RuleBasedParser(g1_doors)
        for door_id in cabin_doors:
            self.assertIn(door_id, g1_doors.objects)
            self.assertTrue(g1_doors.objects[door_id].get("linked_exit"))

        bob_doors = next(n for n in g1_doors.npcs if n["id"] == "bob")
        bob_doors["location"] = "pier"
        bob_doors["stay_until"] = g1_doors.time + 20
        g1_doors.location = "corridor"
        self.assertFalse(g1_doors.objects["bob_cabin_door"]["is_open"])
        p1_doors.parse("o")
        self.assertEqual(g1_doors.location, "corridor")
        p1_doors.parse("öffne bobs kabinentür")
        p1_doors.parse("o")
        self.assertEqual(g1_doors.location, "bob_cabin")
        self.assertEqual(
            g1_doors.pathfinder.find_path("anton_cabin", "corridor", can_open_unlocked_doors=bool(bob_doors.get("can_open_doors"))),
            ["corridor"],
        )

        # 5. roy_porthole (pier <-> roy_cabin): peek works both ways, sight="peek" (not clear_sight), impassable
        roy = next(n for n in g1.npcs if n["id"] == "roy")
        roy["location"] = "roy_cabin"
        g1.location = "pier"
        conn_pier = g1.connections.get_portal_connection("pier", g1.objects["roy_porthole"])
        self.assertIsNotNone(conn_pier)
        assert conn_pier is not None
        self.assertTrue(conn_pier.can_peek)
        self.assertFalse(conn_pier.clear_sight)
        self.assertFalse(conn_pier.passable)
        start_logs = len(g1.logs)
        p1.parse("spähe durch bullauge")
        porthole_out = "\n".join(e["text"] for e in g1.logs[start_logs:])
        self.assertIn("Roys Kabine", porthole_out)
        self.assertIn("Roy", porthole_out)
        p1.parse("gehe durch bullauge")
        self.assertEqual(g1.location, "pier")

        chris["location"] = "pier"
        g1.location = "roy_cabin"
        start_logs = len(g1.logs)
        p1.parse("spähe durch bullauge")
        self.assertIn("Chris", "\n".join(e["text"] for e in g1.logs[start_logs:]))

        # 6. EP1 private-room owner presence increased without locking doors/items
        g_ep1 = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p_ep1 = RuleBasedParser(g_ep1)
        self.assertEqual(next(n for n in g_ep1.npcs if n["id"] == "bob")["location"], "bob_cabin")
        self.assertEqual(next(n for n in g_ep1.npcs if n["id"] == "sue")["location"], "sue_room")
        self.assertEqual(next(n for n in g_ep1.npcs if n["id"] == "anita")["location"], "anita_room")
        for npc_id, own_room in (
            ("maguy", "maguy_room"),
            ("sue", "sue_room"),
            ("bob", "bob_cabin"),
            ("anita", "anita_room"),
        ):
            npc_obj = next(n for n in g_ep1.npcs if n["id"] == npc_id)
            routine = next(s for s in npc_obj["schedule"] if s.get("priority", 0) == 0)
            self.assertGreaterEqual(routine["rooms"][own_room], 50)

        # When Maguy is in maguy_room, opening painting / taking key is blocked; when she leaves, directly obtainable
        maguy_ep1 = next(n for n in g_ep1.npcs if n["id"] == "maguy")
        maguy_ep1["location"] = "maguy_room"
        g_ep1.location = "maguy_room"
        p_ep1.parse("öffne gemälde")
        self.assertFalse(g_ep1.objects["maguy_painting"]["is_open"])
        maguy_ep1["location"] = "saloon"
        p_ep1.parse("öffne gemälde")
        p_ep1.parse("nimm schlüssel")
        self.assertEqual(g_ep1.objects["lucie_key"]["location"], "inventory")

    def test_maupiti_paket3_ep2_concealed_ep1b_heist_and_orders(self) -> None:
        # 1. ep2_night concealed Roy overrides across crime windows and normal name outside them
        g2 = GameState(copy.deepcopy(self.maupiti_ep2), silent=True)
        roy2 = next(n for n in g2.npcs if n["id"] == "roy")

        # 20:00 (time 30 from 19:30) -> normal name
        g2.time = 30
        self.assertEqual(g2.ai.get_display_name(roy2), "Roy")

        # 23:05 (before code theft) -> concealed
        g2.time = (23 * 60 + 5) - 1170
        self.assertEqual(g2.ai.get_display_name(roy2), "Eine dunkle Gestalt")

        # 23:10 after stealing code while still in saloon -> stays concealed and targets pier; once at pier -> Roy
        g2.add_knowledge("ep2_roy_stole_code1")
        g2.time = (23 * 60 + 10) - 1170
        roy2["location"] = "saloon"
        self.assertEqual(g2.ai.get_display_name(roy2), "Eine dunkle Gestalt")
        g2.ai._apply_active_override(roy2)
        self.assertEqual(roy2.get("target_location"), "pier")
        roy2["location"] = "pier"
        self.assertEqual(g2.ai.get_display_name(roy2), "Roy")

        # 01:25 (murder window) & 01:55 (north beach cleanup) -> concealed
        g2.time = (25 * 60 + 25) - 1170
        self.assertEqual(g2.ai.get_display_name(roy2), "Eine dunkle Gestalt")
        g2.time = (25 * 60 + 55) - 1170
        self.assertEqual(g2.ai.get_display_name(roy2), "Eine dunkle Gestalt")

        # 03:00 -> normal name
        g2.time = (27 * 60) - 1170
        self.assertEqual(g2.ai.get_display_name(roy2), "Roy")

        # 05:35 (before taking strongbox) -> concealed
        g2.time = (29 * 60 + 35) - 1170
        self.assertEqual(g2.ai.get_display_name(roy2), "Eine dunkle Gestalt")

        # 2. ep1b_bamboo_heist: locked cabin door, porthole recon, ship bell noise, Bruce distraction, dark hold stealth route
        g1b = GameState(copy.deepcopy(self.maupiti_ep1b), silent=False)
        p1b = RuleBasedParser(g1b)
        bruce1b = next(n for n in g1b.npcs if n["id"] == "bruce")
        chris1b = next(n for n in g1b.npcs if n["id"] == "chris")
        bob1b = next(n for n in g1b.npcs if n["id"] == "bob")

        # Orders in ep1b: Bob obeys; Chris refuses before ep1b_chris_helped, obeys after
        p1b.parse("bob, folge mir")
        self.assertEqual(bob1b.get("active_order"), {"type": "follow", "target": "player"})
        p1b.parse("bob, bleib hier")
        p1b.parse("chris, folge mir")
        self.assertIsNone(chris1b.get("active_order"))

        # Porthole recon learns ep1b_recon_porthole
        g1b.location = "pier"
        p1b.parse("spähe durch bullauge")
        self.assertIn("ep1b_recon_porthole", g1b.knowledge)

        # Ship bell triggers noise investigation on guard Bruce from bruce_cabin
        bruce1b["location"] = "bruce_cabin"
        bruce1b["path"] = []
        bruce1b["target_location"] = None
        bruce1b["stay_until"] = g1b.time + 20
        p1b.parse("spiele schiffsglocke")
        self.assertIn("ep1b_rang_ship_bell", g1b.knowledge)
        self.assertEqual(bruce1b.get("memory", {}).get("last_noise_loc"), "pier")
        g1b.tick(1)
        self.assertEqual(bruce1b["location"], "pier")

        # Locked roy_cabin_door blocks entry from bruce_cabin
        g1b.location = "bruce_cabin"
        self.assertTrue(g1b.objects["roy_cabin_door"]["is_locked"])
        p1b.parse("w")
        self.assertEqual(g1b.location, "bruce_cabin")

        # Chris gives key & distracts Bruce away from Bamboo
        g1b.location = "pier"
        chris1b["location"] = "pier"
        p1b.parse("rede mit chris")
        DialogueHandler.step(g1b, "ask_roy_return")
        self.assertIn("ep1b_chris_helped", g1b.knowledge)
        self.assertEqual(g1b.objects["roy_drawer_key"]["location"], "inventory")
        DialogueHandler.step(g1b, "ask_chris_distract_bruce")
        DialogueHandler.step(g1b, "tschüss")
        self.assertIn("ep1b_bruce_distracted", g1b.knowledge)
        for _ in range(8):
            g1b.tick(1)
            if bruce1b["location"] == "in_front_of_maguys":
                break
        self.assertEqual(bruce1b["location"], "in_front_of_maguys")

        # Chris now obeys orders after helping (when in the same room)
        chris1b["location"] = "pier"
        chris1b["path"] = []
        chris1b["target_location"] = None
        p1b.parse("chris, folge mir")
        self.assertEqual(chris1b.get("active_order"), {"type": "follow", "target": "player"})
        p1b.parse("chris, bleib hier")

        # Alternative dark bamboo_hold stealth route: lantern + crowbar + maintenance hatch -> roy_cabin -> pry drawer
        g1b.objects["storm_lantern"]["location"] = "inventory"
        g1b.objects["storm_lantern"]["lit"] = True
        g1b.location = "bamboo_hold"
        self.assertFalse(g1b.is_room_dark("bamboo_hold"))
        p1b.parse("nimm brecheisen")
        self.assertEqual(g1b.objects["bamboo_crowbar"]["location"], "inventory")
        p1b.parse("öffne wartungsluke")
        self.assertIn("ep1b_found_hold_hatch", g1b.knowledge)
        p1b.parse("gehe durch wartungsluke")
        self.assertEqual(g1b.location, "roy_cabin")
        p1b.parse("benutze brecheisen mit schublade")
        self.assertIn("ep1b_pried_roy_drawer", g1b.knowledge)
        self.assertFalse(g1b.objects["roy_drawer"]["is_locked"])
        p1b.parse("nimm buch")
        self.assertEqual(g1b.objects["pirates_book"]["location"], "inventory")
        self.assertEqual(g1b.trees.states["ep1b_bamboo_recovery"]["outcome"], "recovered_from_bamboo")
        self.assertEqual(g1b.pending_chapter_load, "data.modules.maupiti.chapters.ep2_night.config")

        # 3. Transfer to ep2_night: roy_cabin_door must NOT leak locked, and Bob/Chris orders work
        g2_from_1b = GameState(
            copy.deepcopy(self.maupiti_ep2),
            silent=True,
            transfer_state=g1b.export_transfer_state(),
        )
        p2_from_1b = RuleBasedParser(g2_from_1b)
        self.assertFalse(g2_from_1b.objects["roy_cabin_door"]["is_locked"])
        bob2 = next(n for n in g2_from_1b.npcs if n["id"] == "bob")
        chris2 = next(n for n in g2_from_1b.npcs if n["id"] == "chris")
        bob2["location"] = g2_from_1b.location
        chris2["location"] = g2_from_1b.location
        p2_from_1b.parse("bob, folge mir")
        self.assertEqual(bob2.get("active_order"), {"type": "follow", "target": "player"})
        p2_from_1b.parse("chris, folge mir")
        self.assertEqual(chris2.get("active_order"), {"type": "follow", "target": "player"})

        # 4. EP3 orders: Bob obeys before ep3_body_reported, Chris obeys after ep3_chris_shots_claim, both clear on gathering
        g3 = GameState(copy.deepcopy(self.maupiti_ep3), silent=True)
        p3 = RuleBasedParser(g3)
        bob3 = next(n for n in g3.npcs if n["id"] == "bob")
        chris3 = next(n for n in g3.npcs if n["id"] == "chris")
        bob3["location"] = g3.location
        chris3["location"] = g3.location
        p3.parse("bob, folge mir")
        self.assertEqual(bob3.get("active_order"), {"type": "follow", "target": "player"})
        p3.parse("chris, folge mir")
        self.assertIsNone(chris3.get("active_order"))
        g3.add_knowledge("ep3_chris_shots_claim")
        p3.parse("chris, folge mir")
        self.assertEqual(chris3.get("active_order"), {"type": "follow", "target": "player"})

        # Once ep3_body_reported triggers gathering, active orders clear automatically on tick
        g3.add_knowledge("ep3_body_reported")
        g3.add_knowledge("ep3_storm_gathering_called")
        g3.tick(1)
        self.assertIsNone(bob3.get("active_order"))
        self.assertIsNone(chris3.get("active_order"))

    def test_maupiti_paket3_audit_regression_fixes(self) -> None:
        # 1. Separable "schließe ... auf" unlocks & opens in both RuleBasedParser and SpacyParser
        for parser_cls in (RuleBasedParser, SpacyParser):
            g1b = GameState(copy.deepcopy(self.maupiti_ep1b), silent=False)
            p = parser_cls(g1b)
            chris = next(n for n in g1b.npcs if n["id"] == "chris")
            chris["location"] = "pier"
            g1b.location = "pier"
            p.parse("rede mit chris")
            DialogueHandler.step(g1b, "ask_roy_return")
            DialogueHandler.step(g1b, "tschüss")
            self.assertEqual(g1b.objects["roy_drawer_key"]["location"], "inventory")

            g1b.location = "bruce_cabin"
            p.parse("schließe roys kabinentür auf")
            self.assertFalse(g1b.objects["roy_cabin_door"]["is_locked"])
            self.assertTrue(g1b.objects["roy_cabin_door"]["is_open"])

            g1b.location = "roy_cabin"
            p.parse("schließe schublade auf")
            self.assertFalse(g1b.objects["roy_drawer"]["is_locked"])
            self.assertTrue(g1b.objects["roy_drawer"]["is_open"])

        # 2. EP3 blueprint P1 fixes: medallion/diamond lore, premature body gating, strongbox no-respawn
        g3 = GameState(copy.deepcopy(self.maupiti_ep3), silent=False)
        p3 = RuleBasedParser(g3)
        g3.objects["medaillon"]["location"] = "inventory"
        g3.objects["diamond"]["location"] = "inventory"
        g3.location = "saloon"
        bob3 = next(n for n in g3.npcs if n["id"] == "bob")
        chris3 = next(n for n in g3.npcs if n["id"] == "chris")
        maguy3 = next(n for n in g3.npcs if n["id"] == "maguy")
        bob3["location"] = "saloon"
        chris3["location"] = "saloon"
        maguy3["location"] = "saloon"

        p3.parse("zeige medaillon an bob")
        med_out = "\n".join(e["text"] for e in g3.logs)
        self.assertIn("goldene Medaillon", med_out)
        self.assertNotIn("rote Medaillon", med_out)

        g3.logs.clear()
        p3.parse("zeige diamant an bob")
        self.assertIn("Bamboo", "\n".join(e["text"] for e in g3.logs))
        self.assertNotIn("Piratenschatz", "\n".join(e["text"] for e in g3.logs))

        g3.logs.clear()
        p3.parse("zeige diamant an chris")
        self.assertIn("Roys Ohrring", "\n".join(e["text"] for e in g3.logs))

        # maguy.hidden_body stays gated on ep3_body_reported; chris_identify_lucie requires ep3_lucie_body_inspected
        g3.add_knowledge("ep3_body_washed_up")
        g3.add_knowledge("ep3_lucie_body_inspected")
        maguy_topics = {k for k, _ in g3.dialogue_system.get_all_unlocked_topics(maguy3)}
        self.assertNotIn("hidden_body", maguy_topics)
        g3.add_knowledge("ep3_body_reported")
        maguy_topics_after = {k for k, _ in g3.dialogue_system.get_all_unlocked_topics(maguy3)}
        self.assertIn("hidden_body", maguy_topics_after)

        g3_early = GameState(copy.deepcopy(self.maupiti_ep3), silent=True)
        g3_early.add_knowledge("ep3_body_washed_up")
        chris_early = next(n for n in g3_early.npcs if n["id"] == "chris")
        self.assertNotIn(
            "chris_identify_lucie",
            {k for k, _ in g3_early.dialogue_system.get_all_unlocked_topics(chris_early)},
        )

        # strongbox brought from EP2 & dropped in saloon must NOT respawn at pond at 16:00
        g3_sb = GameState(copy.deepcopy(self.maupiti_ep3), silent=True)
        g3_sb.add_knowledge("ep2_player_took_strongbox")
        g3_sb.objects["strongbox"]["location"] = "saloon"
        g3_sb.time = (16 * 60 + 5) - 420
        g3_sb.tick(1)
        self.assertEqual(g3_sb.objects["strongbox"]["location"], "saloon")

        # 3. EP2 roy_radio_active requires inspecting roy_radio after 01:30
        g2 = GameState(copy.deepcopy(self.maupiti_ep2), silent=True)
        g2.time = (25 * 60 + 35) - 1170
        g2.tick(1)
        self.assertIn("ep2_murder_clues_spawned", g2.knowledge)
        self.assertNotIn("ep2_roy_radio_active", g2.knowledge)
        g2.location = "roy_cabin"
        RuleBasedParser(g2).parse("schaue radio")
        self.assertIn("ep2_roy_radio_active", g2.knowledge)

        # 4. Object audit fixes: jerome_cabin storm_lantern dynamic addon, saloon_table, pond_water read_text
        g1 = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p1 = RuleBasedParser(g1)
        self.assertIn("Sturmlaterne", g1.render_room_desc("jerome_cabin"))
        p1.parse("nimm sturmlaterne")
        self.assertNotIn("Sturmlaterne", g1.render_room_desc("jerome_cabin"))

        g1.location = "saloon"
        g1.logs.clear()
        p1.parse("schaue salontisch")
        self.assertIn("Tropenholztisch", "\n".join(e["text"] for e in g1.logs))

        g3_tide = GameState(copy.deepcopy(self.maupiti_ep3), silent=False)
        g3_tide.time = (16 * 60 + 5) - 420
        g3_tide.tick(1)
        g3_tide.location = "pond"
        g3_tide.logs.clear()
        RuleBasedParser(g3_tide).parse("lies walassou")
        self.assertIn("Walassou", "\n".join(e["text"] for e in g3_tide.logs))

    def test_maupiti_ep1_audit_polish_and_breakin_pacing(self) -> None:
        # 1. All EP1 NPCs have baseline knowledge, unique topic labels, and English intents on all hidden topics
        english_markers = ("ask ", "tell ", "report ", "confront ", "show ", "offer ", "press ")
        for npc in self.maupiti_ep1["npcs"]:
            self.assertTrue(npc.get("knowledge"), f"{npc['id']} fehlt knowledge")
            dlg = npc.get("dialogue", {}).get("default", {})
            seen_labels: set[str] = set()
            for t_key, entry in dlg.items():
                if (
                    t_key in ("greeting", "greetings", "default", "caught_stealing", "caught_snooping")
                    or not isinstance(entry, dict)
                ):
                    continue
                lbl = str(entry.get("label", ""))
                self.assertNotIn(
                    lbl,
                    seen_labels,
                    f"{npc['id']} hat doppeltes Topic-Label {lbl!r} ({t_key})",
                )
                seen_labels.add(lbl)
                if entry.get("hidden") or "intent" in entry:
                    intent = str(entry.get("intent", ""))
                    self.assertTrue(intent, f"{npc['id']}.{t_key} fehlt intent")
                    self.assertTrue(
                        any(intent.lower().startswith(m) for m in english_markers),
                        f"{npc['id']}.{t_key} intent nicht englisch: {intent!r}",
                    )

        # 2. Break-in does NOT trigger mid-dialogue with Bob; triggers on dialogue end with staging buffer
        g = GameState(copy.deepcopy(self.maupiti_ep1))
        p = RuleBasedParser(g)
        roy = next(n for n in g.npcs if n["id"] == "roy")
        roy["location"] = "saloon"
        bob = next(n for n in g.npcs if n["id"] == "bob")
        bob["location"] = "bob_cabin"
        g.location = "bob_cabin"
        g.add_knowledge("ep1_started")
        g.add_knowledge("ep1_maguy_briefed")
        g.add_knowledge("ep1_sue_bob_argument")
        g.quests.start_quest("ep1_investigation")
        g.quests.update_quest("ep1_investigation", 1)
        g.quests.update_quest("ep1_investigation", 2)

        p.parse("rede mit bob")
        ActionDispatcher.dialogue_step(g, "contradict_argument")
        self.assertTrue(g.dialogue_active)
        self.assertNotIn("ep1_roy_approaching", g.knowledge)
        ActionDispatcher.dialogue_step(g, "tschüss")
        self.assertFalse(g.dialogue_active)
        self.assertIn("ep1_roy_approaching", g.knowledge)
        self.assertEqual(g.trees.states["ep1_roy_breakin"]["active_node"], "approaching")

        # During the first 3 minutes, Roy stages at in_front_of_maguys (not jumping into marie_room prematurely)
        p.parse("öffne tür")
        p.parse("w")
        p.parse("n")
        p.parse("n")
        self.assertEqual(g.location, "in_front_of_maguys")
        self.assertNotIn("ep1_roy_breakin_done", g.knowledge)
        self.assertEqual(g.ai.get_display_name(roy), "Eine dunkle Gestalt")

        # 3. Dynamic greetings, fallbacks, keyword edges, stehe auf, and surface/show polish
        maguy = next(n for n in g.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        g.location = "saloon"
        g.logs.clear()
        p.parse("rede mit maguy")
        self.assertTrue(any("etwas herausgefunden" in e["text"] or "Veranda" in e["text"] for e in g.logs))
        g.logs.clear()
        ActionDispatcher.dialogue_step(g, "Was ist mit Marie passiert?")
        self.assertTrue(any("Scheibe zerbrochen" in e["text"] for e in g.logs))
        ActionDispatcher.dialogue_step(g, "tschüss")

        # Bob yesterday alibi fallback
        bob["location"] = "bob_cabin"
        g.location = "bob_cabin"
        p.parse("rede mit bob")
        g.logs.clear()
        ActionDispatcher.dialogue_step(g, "Wo warst du gestern Abend?")
        self.assertTrue(any("unseligen Streit" in e["text"] for e in g.logs))
        ActionDispatcher.dialogue_step(g, "tschüss")

        # Juste: plain Nordstrand / Netz does not falsely fire wig confrontation
        juste = next(n for n in g.npcs if n["id"] == "juste")
        g.add_knowledge("ep1_sue_saw_juste_wig")
        g.location = "north_beach"
        juste["location"] = "north_beach"
        p.parse("rede mit juste")
        ActionDispatcher.dialogue_step(g, "Wie ist der Nordstrand?")
        self.assertNotIn("ep1_juste_wig_contradicted", g.knowledge)
        ActionDispatcher.dialogue_step(g, "tschüss")

        # Grammar & stehe auf
        g.logs.clear()
        p.parse("stehe auf")
        self.assertEqual(g.logs[-1]["text"], Texts.MOVE_ALREADY_STANDING)
        g.location = "sue_room"
        g.logs.clear()
        p.parse("schaue")
        self.assertTrue(any("Auf der Fensterbank" in e["text"] for e in g.logs))
        g.location = "marie_room"
        g.logs.clear()
        p.parse("schaue")
        self.assertTrue(any("Auf Maries Kommode" in e["text"] for e in g.logs))

    def test_maupiti_ep1_listen_anti_spoiler_and_open_container_dative(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1))
        p = RuleBasedParser(g)
        g.add_knowledge("ep1_started")

        # Even with listening_glass in inventory and anita_door open, bare `lausche` in marie_room
        # must only emit muffled whispering and never leak the piano hint.
        anita = next(n for n in g.npcs if n["id"] == "anita")
        sue = next(n for n in g.npcs if n["id"] == "sue")
        anita["location"] = "anita_room"
        anita["path"] = []
        anita["stay_timer"] = 10
        sue["location"] = "anita_room"
        sue["path"] = []
        sue["stay_timer"] = 10
        g.objects["listening_glass"]["location"] = LOC_INVENTORY
        g.objects["anita_door"]["is_open"] = True
        g.location = "marie_room"
        g.logs.clear()
        p.parse("lausche")
        marie_logs = [e["text"] for e in g.logs]
        self.assertTrue(
            any("gedämpftes, erregtes Flüstern" in msg for msg in marie_logs),
            f"Erwartete gedämpftes Flüstern in Maries Zimmer, erhalten: {marie_logs}",
        )
        self.assertFalse(any("Klavierfach" in msg or "Münze" in msg for msg in marie_logs))
        self.assertNotIn("ep1_overheard_piano_hint", g.knowledge)

        # If Anita is alone in anita_room (Sue elsewhere), whispering does NOT occur
        sue["location"] = "saloon"
        sue["stay_timer"] = 10
        g.location = "saloon"
        g.objects["anita_door"]["is_open"] = False
        g.logs.clear()
        p.parse("lausche")
        self.assertFalse(any("Flüstern" in e["text"] or "Klavierfach" in e["text"] for e in g.logs))
        g.logs.clear()
        p.parse("lausche an anitas zimmertür mit trinkglas")
        self.assertFalse(any("Klavierfach" in e["text"] for e in g.logs))
        self.assertNotIn("ep1_overheard_piano_hint", g.knowledge)

        # If Sue is alone in anita_room (Anita elsewhere), whispering does NOT occur
        anita["location"] = "saloon"
        anita["stay_timer"] = 10
        sue["location"] = "anita_room"
        sue["stay_timer"] = 10
        g.logs.clear()
        p.parse("lausche")
        self.assertFalse(any("Flüstern" in e["text"] or "Klavierfach" in e["text"] for e in g.logs))

        # Targeted listening at anita_door with listening_glass while Anita AND Sue are in anita_room works
        anita["location"] = "anita_room"
        anita["stay_timer"] = 10
        sue["location"] = "anita_room"
        sue["stay_timer"] = 10
        g.objects["anita_door"]["is_open"] = False
        g.location = "saloon"
        g.logs.clear()
        p.parse("lausche an anitas zimmertür mit trinkglas")
        self.assertTrue(any("Klavierfach" in e["text"] for e in g.logs))
        self.assertIn("ep1_overheard_piano_hint", g.knowledge)

        # Natural schedule convergence brings both Anita and Sue into anita_room in morning & afternoon windows
        for check_time in (5, 330):
            sched_game = GameState(copy.deepcopy(self.maupiti_ep1), silent=True)
            sched_game.time = check_time
            for _ in range(15):
                sched_game.tick(1)
            self.assertEqual(
                next(n for n in sched_game.npcs if n["id"] == "anita")["location"],
                "anita_room",
            )
            self.assertEqual(
                next(n for n in sched_game.npcs if n["id"] == "sue")["location"],
                "anita_room",
            )

        # Open empty feminine containers use proper German dative grammar
        g.location = "marie_room"
        g.objects["marie_floorboard"]["is_open"] = True
        g.objects["old_coin"]["location"] = LOC_INVENTORY
        g.logs.clear()
        p.parse("schaue")
        self.assertTrue(
            any("In der offenen Bodenplanke ist nichts." in e["text"] for e in g.logs)
        )

        g.location = "garden"
        g.objects["garden_stone_slab"]["is_open"] = True
        for obj in g.objects.values():
            if obj.get("location") == "garden_stone_slab":
                obj["location"] = LOC_VOID
        g.logs.clear()
        p.parse("schaue")
        self.assertTrue(
            any("In der offenen losen Steinplatte ist nichts." in e["text"] for e in g.logs)
        )

    def test_maupiti_secret_containers_hide_closed_status_until_opened(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p = RuleBasedParser(g)

        # Enter Maguy's room from Saloon without spoilers on Ölgemälde or Messinglampe
        g.location = "saloon"
        g.objects["maguy_door"]["is_open"] = True
        g.logs.clear()
        p.parse("n")
        self.assertEqual(g.location, "maguy_room")
        enter_text = "\n".join(e["text"] for e in g.logs)
        self.assertIn("Ölgemälde", enter_text)
        self.assertIn("Messinglampe", enter_text)
        self.assertNotIn("Ölgemälde (geschlossen)", enter_text)
        self.assertNotIn("Messinglampe (geschlossen)", enter_text)
        # Regular container Kommode still shows its closed indicator
        self.assertIn("Kommode (geschlossen)", enter_text)

        g.logs.clear()
        p.parse("schaue")
        look_text = "\n".join(e["text"] for e in g.logs)
        self.assertNotIn("Ölgemälde [GESCHLOSSEN]", look_text)
        self.assertNotIn("Messinglampe [GESCHLOSSEN]", look_text)
        self.assertIn("Kommode [GESCHLOSSEN]", look_text)

        g.logs.clear()
        p.parse("untersuche ölgemälde")
        self.assertNotIn("Geschlossen.", "\n".join(e["text"] for e in g.logs))

        g.logs.clear()
        p.parse("untersuche messinglampe")
        self.assertNotIn("Geschlossen.", "\n".join(e["text"] for e in g.logs))

        # Once opened (while Maguy is absent), room entry and look reveal open state & key
        maguy = next(n for n in g.npcs if n["id"] == "maguy")
        maguy["location"] = "kitchen"
        p.parse("öffne ölgemälde")
        self.assertTrue(g.objects["maguy_painting"]["is_open"])
        g.location = "saloon"
        g.logs.clear()
        p.parse("n")
        self.assertIn("Ölgemälde (offen)", "\n".join(e["text"] for e in g.logs))
        g.logs.clear()
        p.parse("schaue")
        self.assertIn("Im offenen Ölgemälde", "\n".join(e["text"] for e in g.logs))

        # Saloon piano also hides closed/locked tags until opened
        g.location = "saloon"
        g.logs.clear()
        p.parse("schaue")
        saloon_look = "\n".join(e["text"] for e in g.logs)
        self.assertNotIn("Klavier [VERSCHLOSSEN]", saloon_look)
        self.assertNotIn("Klavier [GESCHLOSSEN]", saloon_look)
        g.logs.clear()
        p.parse("untersuche klavier")
        piano_exam = "\n".join(e["text"] for e in g.logs)
        self.assertNotIn("Verschlossen.", piano_exam)
        self.assertNotIn("Geschlossen.", piano_exam)

    def test_maupiti_maguy_notices_tampered_and_secret_containers_in_her_room(self) -> None:
        # 1. Stealth cleanup: open painting, take key, close painting before Maguy returns -> 0 suspicion
        g = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p = RuleBasedParser(g)
        maguy = next(n for n in g.npcs if n["id"] == "maguy")
        maguy["location"] = "kitchen"
        maguy["stay_until"] = g.time + 20
        g.location = "maguy_room"

        p.parse("öffne ölgemälde")
        p.parse("nimm eisenschlüssel")
        p.parse("schließe ölgemälde")
        maguy["location"] = "maguy_room"
        g.tick(1)
        self.assertEqual(g.relationships.get("maguy")["suspicion"], 0)

        # 2. Leaving regular Kommode open raises Maguy's suspicion by +12
        maguy["location"] = "kitchen"
        p.parse("öffne kommode")
        maguy["location"] = "maguy_room"
        g.tick(1)
        rel_dresser = g.relationships.get("maguy")
        self.assertEqual(rel_dresser["suspicion"], 12)
        self.assertIn("left_container_open", rel_dresser["tags"])

        # 3. Leaving secret Ölgemälde open raises Maguy's suspicion strongly (+25)
        maguy["location"] = "kitchen"
        p.parse("öffne ölgemälde")
        maguy["location"] = "maguy_room"
        g.logs.clear()
        g.tick(1)
        rel_secret = g.relationships.get("maguy")
        self.assertEqual(rel_secret["suspicion"], 37)
        self.assertIn("tampered_secret_container", rel_secret["tags"])
        self.assertTrue(any("erstarrt beim Anblick von Ölgemälde" in e["text"] for e in g.logs))

    def test_maupiti_closed_door_prewarning_lets_player_hide_secret_container(self) -> None:
        g = GameState(copy.deepcopy(self.maupiti_ep1), silent=False)
        p = RuleBasedParser(g)
        maguy = next(n for n in g.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        maguy["stay_until"] = g.time + 20

        # Player enters Maguy's room, closes the door behind them, and opens the secret painting
        g.location = "maguy_room"
        g.objects["maguy_door"]["is_open"] = True
        p.parse("schließe tür")
        self.assertFalse(g.objects["maguy_door"]["is_open"])
        p.parse("öffne ölgemälde")
        p.parse("nimm schlüssel")
        self.assertEqual(g.objects["lucie_key"]["location"], "inventory")

        # Maguy heads into her room -> 1-tick door-handle pre-warning gives player time to close painting
        g.ai.move_npc("maguy", "maguy_room")
        g.logs.clear()
        g.tick(1)
        self.assertEqual(maguy["location"], "saloon")
        self.assertFalse(g.objects["maguy_door"]["is_open"])
        self.assertTrue(any("Klinke gedrückt" in e["text"] for e in g.logs))

        # Player uses the 1-turn grace period to close the painting -> Maguy enters and notices nothing!
        p.parse("schließe ölgemälde")
        self.assertEqual(maguy["location"], "maguy_room")
        self.assertTrue(g.objects["maguy_door"]["is_open"])
        self.assertEqual(g.relationships.get("maguy")["suspicion"], 0)


if __name__ == "__main__":
    unittest.main()
