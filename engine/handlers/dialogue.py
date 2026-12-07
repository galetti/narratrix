# narratrix_engine/engine/handlers/dialogue.py
from __future__ import annotations

from typing import TYPE_CHECKING

from engine.resolver import Resolver
from engine.constants import ATTR_NAME
from engine.access import is_directly_reachable, reach_error
from engine.schema import DialogueEntry
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class DialogueHandler:
    @staticmethod
    def talk(game: GameState, args_words: list[str]) -> None:
        with game.lock:
            clean_args = [w for w in args_words if w.lower() not in ["mit", "zu", "an"]]
            target_npc = Resolver.find_mentioned_npc(game, clean_args)

            if not target_npc:
                local = [n for n in game.npcs if n['location'] == game.location]
                if not clean_args and len(local) == 1:
                    target_npc = local[0]
                else:
                    game.log('error', Texts.TALK_WHO)
                    return
            if game.hidden_in and not target_npc.get("remote_comms", False):
                game.log('error', Texts.ERR_HIDDEN)
                return
            if not target_npc.get("remote_comms", False) and not is_directly_reachable(
                game, target_npc, upward_reach=0
            ):
                game.log('error', reach_error(game, target_npc))
                return
            if hasattr(game, "schedule") and game.schedule.is_npc_sleeping(target_npc):
                game.schedule.wake_npc(target_npc, by_player=True, reason="talk")
                if "woken" in target_npc.get("states", {}):
                    game.set_npc_state(target_npc, "woken")

        # Delegiere Start an System außerhalb von game.lock (LLM-Aufruf blockiert nicht)
        game.dialogue_system.start_dialogue(target_npc)

    @staticmethod
    def step(game: GameState, user_input: str) -> None:
        text = user_input.strip().lower()
        give_args: list[str] | None = None
        chosen_entry: DialogueEntry | None = None
        chosen_topic_key: str | None = None

        with game.lock:
            npc = game.dialogue_partner
            if not npc:
                game.dialogue_active = False
                return

            exit_words = ["bye", "ende", "tschüss", "weg", "stop", "exit", "leave", "q"]
            if any(w == text for w in exit_words):
                game.dialogue_system.end_dialogue()
                return

            # "Gib Item" Sonderfall im Dialog
            args = text.split()
            if args and args[0] in ["gib", "give", "geb", "geben", "reich"]:
                if "an" not in args and "to" not in args:
                    give_args = args[1:] + ["an", npc[ATTR_NAME]]
                else:
                    give_args = args[1:]
            else:
                # Auswahl-Logik
                visible_topics, _ = game.dialogue_system.get_visible_topics(npc)

                if text.isdigit():
                    idx = int(text) - 1
                    if 0 <= idx < len(visible_topics):
                        chosen_topic_key, chosen_entry = visible_topics[idx]
                else:
                    # Textsuche (erst sichtbare Topics, danach versteckte Keyword-Topics)
                    for topic, entry in visible_topics:
                        if game.dialogue_system.matches_topic_input(topic, entry, text):
                            chosen_entry = entry
                            chosen_topic_key = topic
                            break
                    if not chosen_entry:
                        for topic, entry in game.dialogue_system.get_hidden_topics(npc):
                            if game.dialogue_system.matches_topic_input(
                                topic, entry, text, include_topic_and_label=False
                            ):
                                chosen_entry = entry
                                chosen_topic_key = topic
                                break

        if give_args is not None:
            from engine.handlers.inventory import InventoryHandler
            InventoryHandler.give(game, give_args)
            with game.lock:
                game.dialogue_system.refresh_topics()
            return

        if chosen_entry:
            game.dialogue_system.handle_selection(chosen_entry, chosen_topic_key)
        else:
            game.dialogue_system.handle_fallback(text)
