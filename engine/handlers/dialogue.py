# narratrix_engine/engine/handlers/dialogue.py
from __future__ import annotations

from typing import TYPE_CHECKING

from engine.resolver import ResolutionError, Resolver
from engine.constants import ATTR_ID, ATTR_NAME, FILTER_INVENTORY, FILTER_ROOM
from engine.access import is_directly_reachable, reach_error
from engine.schema import DialogueEntry, NPCData, ObjectData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState

_ASK_SEPARATORS: set[str] = {"nach", "über", "ueber", "about", "wegen"}
_SHOW_SEPARATORS: set[str] = {"an", "to", "dem", "der", "den"}
_TALK_FILLERS: set[str] = {"mit", "zu", "an", "den", "die", "das", "dem", "der"}


class DialogueHandler:
    @staticmethod
    def talk(game: GameState, args_words: list[str]) -> None:
        topic_query = ""
        with game.lock:
            sep_idx = next(
                (i for i, w in enumerate(args_words) if w.lower() in _ASK_SEPARATORS),
                -1,
            )
            if sep_idx > 0 and sep_idx + 1 < len(args_words):
                clean_args = [w for w in args_words[:sep_idx] if w.lower() not in _TALK_FILLERS]
                topic_query = " ".join(args_words[sep_idx + 1 :]).strip()
            else:
                clean_args = [w for w in args_words if w.lower() not in {"mit", "zu", "an"}]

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
        if topic_query and game.dialogue_active and game.dialogue_partner is target_npc:
            DialogueHandler.step(game, topic_query)

    @staticmethod
    def _resolve_show_item(game: GameState, item_words: list[str]) -> ObjectData | None:
        if not item_words:
            return None
        for loc_filter in (FILTER_INVENTORY, FILTER_ROOM):
            try:
                found = Resolver.resolve_target(
                    game, item_words, location_filter=loc_filter, verb="show"
                )
                if found is not None:
                    return found
            except ResolutionError:
                continue
        return None

    @staticmethod
    def show(game: GameState, args_words: list[str]) -> None:
        target_npc: NPCData | None = None
        target_item: ObjectData | None = None
        show_entry: DialogueEntry | None = None
        show_topic_key: str | None = None

        with game.lock:
            if game.hidden_in:
                game.log("error", Texts.ERR_HIDDEN)
                return
            if not args_words:
                game.log("error", Texts.SHOW_MISSING_ARGS)
                return

            sep_indices = [i for i, w in enumerate(args_words) if w.lower() in _SHOW_SEPARATORS]
            if sep_indices:
                sep = sep_indices[-1]
                item_words = args_words[:sep]
                npc_words = args_words[sep + 1 :]
                target_npc = Resolver.find_mentioned_npc(game, npc_words)
                target_item = DialogueHandler._resolve_show_item(game, item_words)
            else:
                # Versuche "zeige <npc> <item>" (erstes Wort = NPC) oder "zeige <item> <npc>" (letztes Wort = NPC)
                npc_first = Resolver.find_mentioned_npc(game, [args_words[0]])
                if npc_first is not None and len(args_words) >= 2:
                    item_candidate = DialogueHandler._resolve_show_item(game, args_words[1:])
                    if item_candidate is not None:
                        target_npc = npc_first
                        target_item = item_candidate
                if target_npc is None and len(args_words) >= 2:
                    npc_last = Resolver.find_mentioned_npc(game, [args_words[-1]])
                    if npc_last is not None:
                        item_candidate = DialogueHandler._resolve_show_item(game, args_words[:-1])
                        if item_candidate is not None:
                            target_npc = npc_last
                            target_item = item_candidate

            if not target_npc:
                game.log("error", Texts.GIVE_NPC_NOT_HERE)
                return
            if not target_item:
                game.log("error", Texts.SHOW_MISSING_ARGS)
                return
            if not target_npc.get("remote_comms", False) and not is_directly_reachable(
                game, target_npc, upward_reach=0
            ):
                game.log("error", reach_error(game, target_npc))
                return
            if hasattr(game, "schedule") and game.schedule.is_npc_sleeping(target_npc):
                game.schedule.wake_npc(target_npc, by_player=True, reason="talk")
                if "woken" in target_npc.get("states", {}):
                    game.set_npc_state(target_npc, "woken")

            game.log(
                "info",
                Texts.SHOW_ITEM_ACTION.format(
                    npc=target_npc[ATTR_NAME], item=target_item[ATTR_NAME]
                ),
            )
            current_state = target_npc.get("state", "default")
            if target_npc.get("states") and current_state in target_npc["states"]:
                dialogue_db = target_npc["states"][current_state].get("dialogue", {})
            else:
                dialogue_db = target_npc.get("dialogue", {}).get(current_state, {})
            show_key = f"show_{target_item[ATTR_ID]}"
            if show_key in dialogue_db:
                show_topic_key = show_key
                show_entry = dialogue_db[show_key]

        if not (game.dialogue_active and game.dialogue_partner is target_npc):
            game.dialogue_system.start_dialogue(target_npc)

        if game.dialogue_active and game.dialogue_partner is target_npc:
            if show_entry is not None:
                game.dialogue_system.handle_selection(show_entry, show_topic_key)
            else:
                DialogueHandler.step(game, str(target_item[ATTR_NAME]))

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
