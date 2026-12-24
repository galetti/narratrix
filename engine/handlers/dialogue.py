# narratrix_engine/engine/handlers/dialogue.py
from __future__ import annotations

from typing import TYPE_CHECKING

from engine.resolver import Resolver
from engine.constants import ATTR_NAME
from engine.access import is_directly_reachable, reach_error
from engine.handlers.common import CommonHandler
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
            if not CommonHandler.is_npc_active(target_npc):
                game.log('error', Texts.TALK_NPC_INACTIVE.format(npc=target_npc[ATTR_NAME]))
                return
            if game.hidden_in and not target_npc.get("remote_comms", False):
                game.log('error', Texts.ERR_HIDDEN)
                return
            if not target_npc.get("remote_comms", False) and not is_directly_reachable(
                game, target_npc, upward_reach=0
            ):
                game.log('error', reach_error(game, target_npc))
                return

        # Delegiere Start an System außerhalb von game.lock (LLM-Aufruf blockiert nicht)
        game.dialogue_system.start_dialogue(target_npc)

    @staticmethod
    def step(game: GameState, user_input: str) -> None:
        text = user_input.strip().lower()
        handle_disambiguation = False
        give_args: list[str] | None = None
        show_args: list[str] | None = None
        show_notes = False
        chosen_entry: DialogueEntry | None = None
        chosen_topic_key: str | None = None
        try_llm_router = False

        with game.lock:
            npc = game.dialogue_partner
            if not npc:
                game.dialogue_active = False
                return

            if game.disambiguation:
                handle_disambiguation = True
            else:
                exit_words = ["bye", "ende", "tschüss", "weg", "stop", "exit", "leave", "q"]
                if any(w == text for w in exit_words):
                    game.dialogue_system.end_dialogue()
                    return

                if text in {"notizen", "notizbuch", "hinweise", "spuren", "notes", "clues"}:
                    show_notes = True
                else:
                    # "Gib/Zeige Item" Sonderfall im Dialog
                    args = text.split()
                    if args and args[0] in ["gib", "give", "geb", "geben", "reich"]:
                        give_args = args[1:]
                    elif args and args[0] in ["zeige", "zeig", "zeigen", "show"]:
                        show_args = args[1:]
                    else:
                        visible_topics, _ = game.dialogue_system.get_visible_topics(npc)
                        unlocked_topics = game.dialogue_system.get_all_unlocked_topics(npc)

                        if text.isdigit():
                            idx = int(text) - 1
                            if 0 <= idx < len(visible_topics):
                                chosen_topic_key, chosen_entry = visible_topics[idx]
                        else:
                            # 1. Exakter interner Topic-Key für nicht-versteckte Topics (Tests/Makros)
                            norm_text = Resolver.normalize_term(text)
                            for topic, entry in unlocked_topics:
                                if isinstance(entry, dict) and entry.get("hidden", False):
                                    continue
                                if text == topic.lower() or (
                                    norm_text and norm_text == Resolver.normalize_term(topic)
                                ):
                                    chosen_entry = entry
                                    chosen_topic_key = topic
                                    break

                            # 2. Textsuche über sichtbare Topics (Topic/Label/Keywords)
                            if not chosen_entry:
                                best_vis_score = 0
                                for topic, entry in visible_topics:
                                    score = game.dialogue_system.match_score(topic, entry, text)
                                    if score > best_vis_score:
                                        best_vis_score = score
                                        chosen_entry = entry
                                        chosen_topic_key = topic

                            # 3. Keyword-Suche über alle übrigen freigeschalteten Topics:
                            #    3a: Primäre (nicht-hidden) Topics zuerst (relevant im freeform-Modus)
                            #    3b: Versteckte Flavor-Topics (hidden: True) danach
                            if not chosen_entry:
                                hidden_topics = game.dialogue_system.get_hidden_topics(npc)
                                best_primary_score = 0
                                for topic, entry in hidden_topics:
                                    if isinstance(entry, dict) and entry.get("hidden", False):
                                        continue
                                    score = game.dialogue_system.match_score(
                                        topic, entry, text, include_topic_and_label=False
                                    )
                                    if score > best_primary_score:
                                        best_primary_score = score
                                        chosen_entry = entry
                                        chosen_topic_key = topic

                            if not chosen_entry:
                                hidden_topics = game.dialogue_system.get_hidden_topics(npc)
                                best_hid_score = 0
                                for topic, entry in hidden_topics:
                                    if not (isinstance(entry, dict) and entry.get("hidden", False)):
                                        continue
                                    score = game.dialogue_system.match_score(
                                        topic, entry, text, include_topic_and_label=False
                                    )
                                    if score > best_hid_score:
                                        best_hid_score = score
                                        chosen_entry = entry
                                        chosen_topic_key = topic

                            # 4. Bei aktivem LLM im Freeform/Hybrid-Modus semantischen Router versuchen
                            if (
                                not chosen_entry
                                and game.config.get("use_llm_dialogue", False)
                                and game.dialogue_system._dialogue_mode() in {"freeform", "hybrid"}
                            ):
                                try_llm_router = True

        if handle_disambiguation:
            from engine.action_dispatcher import ActionDispatcher

            ActionDispatcher.dispatch(game, "disambiguate", [user_input])
            with game.lock:
                if game.dialogue_active and not game.disambiguation:
                    game.dialogue_system.refresh_topics()
            return

        if show_notes:
            from engine.handlers.system import SystemHandler

            with game.lock:
                SystemHandler.notes(game, [])
            return

        if give_args is not None:
            from engine.action_dispatcher import ActionDispatcher

            ActionDispatcher.dispatch(game, "give", give_args)
            with game.lock:
                if game.dialogue_active and not game.disambiguation:
                    game.dialogue_system.refresh_topics()
            return

        if show_args is not None:
            from engine.action_dispatcher import ActionDispatcher

            ActionDispatcher.dispatch(game, "show", show_args)
            with game.lock:
                if game.dialogue_active and not game.disambiguation:
                    game.dialogue_system.refresh_topics()
            return

        if not chosen_entry and try_llm_router:
            routed = game.dialogue_system.route_topic_via_llm(npc, user_input.strip())
            if routed:
                chosen_topic_key, chosen_entry = routed

        if not chosen_entry and isinstance(npc.get("orders"), dict) and npc["orders"].get("enabled"):
            from engine.handlers.orders import (
                _DISMISS_VERBS,
                _FOLLOW_VERBS,
                _STAY_VERBS,
                OrderHandler,
            )

            order_tokens = [
                w.strip(".,!?;:") for w in text.split() if w.strip(".,!?;:")
            ]
            if any(tok in (_FOLLOW_VERBS | _STAY_VERBS | _DISMISS_VERBS) for tok in order_tokens):
                with game.lock:
                    if game.dialogue_active and game.dialogue_partner is npc:
                        OrderHandler.handle(game, [npc[ATTR_NAME]] + order_tokens)
                return

        if chosen_entry:
            game.dialogue_system.handle_selection(chosen_entry, chosen_topic_key)
        else:
            game.dialogue_system.handle_fallback(text)
