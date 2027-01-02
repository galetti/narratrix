# narratrix_engine/engine/handlers/dialogue.py
from __future__ import annotations

from typing import TYPE_CHECKING

from engine.access import is_directly_reachable, reach_error
from engine.constants import ATTR_ALIASES, ATTR_ID, ATTR_NAME, FILTER_INVENTORY
from engine.handlers.common import CommonHandler
from engine.resolver import AmbiguityError, ResolutionError, Resolver
from engine.schema import DialogueEntry, NPCData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class DialogueHandler:
    @staticmethod
    def talk(game: GameState, args_words: list[str]) -> None:
        with game.lock:
            clean_args = [w for w in args_words if w.lower() not in ["mit", "zu", "an"]]
            target_npc = Resolver.find_mentioned_npc(
                game, clean_args, respect_darkness=True
            )

            if not target_npc:
                local = [
                    n
                    for n in game.npcs
                    if n['location'] == game.location and CommonHandler.is_npc_active(n)
                ]
                if (
                    not clean_args
                    and len(local) == 1
                    and not game.is_room_dark(game.location)
                ):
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
    def _extract_dialogue_order_tokens(npc: NPCData, user_input: str) -> list[str] | None:
        """Extrahiert gültige NPC-Befehlstokens aus direkter Dialog-Eingabe oder None."""
        from engine.handlers.orders import (
            _DISMISS_VERBS,
            _FOLLOW_VERBS,
            _ORDER_FILLERS,
            _STAY_VERBS,
        )

        raw = user_input.strip()
        if not raw or raw.endswith("?"):
            return None

        tokens = [w.strip(".,!?;:") for w in raw.lower().split() if w.strip(".,!?;:")]
        if not tokens:
            return None

        npc_terms = {Resolver.normalize_term(str(npc.get(ATTR_NAME, "")))}
        if npc.get(ATTR_ID):
            npc_terms.add(Resolver.normalize_term(str(npc[ATTR_ID])))
        for alias in npc.get(ATTR_ALIASES, []):
            if isinstance(alias, str) and alias.strip():
                npc_terms.add(Resolver.normalize_term(alias))
        npc_terms.discard("")

        remaining = list(tokens)
        max_prefix = min(3, len(remaining))
        for length in range(max_prefix, 0, -1):
            prefix = Resolver.normalize_term(" ".join(remaining[:length]))
            if prefix in npc_terms:
                remaining = remaining[length:]
                break

        while remaining and remaining[0] in _ORDER_FILLERS:
            remaining.pop(0)
        if not remaining:
            return None

        first = remaining[0]
        if first not in (_FOLLOW_VERBS | _STAY_VERBS | _DISMISS_VERBS):
            return None

        interrogatives = {
            "wer",
            "was",
            "wie",
            "wo",
            "wohin",
            "woher",
            "warum",
            "wieso",
            "weshalb",
            "wann",
            "welcher",
            "welche",
            "welches",
            "ob",
            "who",
            "what",
            "why",
            "where",
            "when",
        }
        if any(tok in interrogatives for tok in remaining):
            return None

        if first in {"komm", "komme", "come"} and len(remaining) >= 2:
            if remaining[1] == "schon":
                return None
            follow_markers = {
                "mit",
                "mir",
                "folge",
                "folgen",
                "follow",
                "begleite",
                "begleiten",
                "me",
                "with",
            }
            if len(remaining) > 4 and not any(tok in follow_markers for tok in remaining[1:]):
                return None

        if first in {"halt", "warte", "wait", "stop", "stopp"} and len(remaining) > 3:
            return None

        return remaining

    @staticmethod
    def step(game: GameState, user_input: str) -> None:
        text = user_input.strip().lower()
        from engine.parser.command_runner import UNDO_WORDS

        if text.strip(".,!?;: \t") in UNDO_WORDS:
            from engine.handlers.system import SystemHandler

            SystemHandler.undo(game, [])
            return
        handle_disambiguation = False
        give_args: list[str] | None = None
        show_args: list[str] | None = None
        show_notes = False
        chosen_entry: DialogueEntry | None = None
        chosen_topic_key: str | None = None
        route_path = "fallback"
        try_llm_router = False
        npc_id_str = ""

        with game.lock:
            npc = game.dialogue_partner
            if not npc:
                game.dialogue_active = False
                return
            npc_id_str = str(npc.get("id", ""))

            exit_words = {
                "bye",
                "ende",
                "tschüss",
                "tschuess",
                "weg",
                "stop",
                "exit",
                "leave",
                "q",
            }
            clean_ctrl = text.strip(".,!?;: \t")
            if game.disambiguation:
                cancel_words_raw = (
                    game.config.get("vocabulary", {})
                    .get("system_commands", {})
                    .get("cancel", ["stop", "stopp", "abbrechen", "abbruch", "cancel"])
                )
                cancel_words = {
                    str(w).strip().lower()
                    for w in cancel_words_raw
                    if isinstance(w, str) and w.strip()
                }
                if clean_ctrl in exit_words and clean_ctrl not in cancel_words:
                    game.dialogue_system.end_dialogue()
                    game.dialogue_system.record_route("exit", npc_id=npc_id_str)
                    return
                handle_disambiguation = True
            else:
                if clean_ctrl in exit_words:
                    game.dialogue_system.end_dialogue()
                    game.dialogue_system.record_route("exit", npc_id=npc_id_str)
                    return

                if clean_ctrl in {"notizen", "notizbuch", "hinweise", "spuren", "notes", "clues"}:
                    show_notes = True
                else:
                    # "Gib/Zeige Item" Sonderfall im Dialog (nur wenn gehaltenes Item passt)
                    args = text.split()
                    candidate_args = [tok for w in args[1:] if (tok := w.strip(".,!?;:"))]
                    intercepted_item_action = False
                    if args and args[0] in ["gib", "give", "geb", "geben", "reich"] and candidate_args:
                        from engine.handlers.inventory import InventoryHandler

                        item_words, _ = InventoryHandler._split_item_and_npc_args(
                            game, candidate_args
                        )
                        if not item_words:
                            item_words = candidate_args
                        cleaned_item = Resolver.clean_args(item_words)
                        if cleaned_item:
                            try:
                                if Resolver.resolve_target(
                                    game,
                                    cleaned_item,
                                    location_filter=FILTER_INVENTORY,
                                    verb="give_item",
                                ):
                                    give_args = candidate_args
                                    intercepted_item_action = True
                            except AmbiguityError:
                                give_args = candidate_args
                                intercepted_item_action = True
                            except ResolutionError:
                                pass
                    elif args and args[0] in ["zeige", "zeig", "zeigen", "show"] and candidate_args:
                        from engine.handlers.inventory import InventoryHandler

                        item_words, _ = InventoryHandler._split_item_and_npc_args(
                            game, candidate_args
                        )
                        if not item_words:
                            item_words = candidate_args
                        cleaned_item = Resolver.clean_args(item_words)
                        if cleaned_item:
                            try:
                                if Resolver.resolve_target(
                                    game,
                                    cleaned_item,
                                    location_filter=FILTER_INVENTORY,
                                    verb="show_item",
                                ):
                                    show_args = candidate_args
                                    intercepted_item_action = True
                            except AmbiguityError:
                                show_args = candidate_args
                                intercepted_item_action = True
                            except ResolutionError:
                                pass

                    if not intercepted_item_action:
                        visible_topics, _ = game.dialogue_system.get_visible_topics(npc)
                        unlocked_topics = game.dialogue_system.get_all_unlocked_topics(npc)

                        if clean_ctrl.isdigit():
                            idx = int(clean_ctrl) - 1
                            if 0 <= idx < len(visible_topics):
                                chosen_topic_key, chosen_entry = visible_topics[idx]
                                route_path = "menu_index"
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
                                    route_path = "keyword"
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
                                        route_path = "keyword"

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
                                        route_path = "keyword"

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
                                        route_path = "keyword"

                            # 4. Bei aktivem LLM im Freeform/Hybrid-Modus semantischen Router versuchen
                            if (
                                not chosen_entry
                                and game.config.get("use_llm_dialogue", False)
                                and game.dialogue_system._dialogue_mode() in {"freeform", "hybrid"}
                            ):
                                try_llm_router = True

        if handle_disambiguation:
            from engine.action_dispatcher import ActionDispatcher

            game.dialogue_system.record_route("disambiguation", npc_id=npc_id_str)
            ActionDispatcher.dispatch(game, "disambiguate", [user_input])
            with game.lock:
                if game.dialogue_active and not game.disambiguation:
                    game.dialogue_system.refresh_topics()
            return

        if show_notes:
            from engine.handlers.system import SystemHandler

            game.dialogue_system.record_route("notes", npc_id=npc_id_str)
            with game.lock:
                SystemHandler.notes(game, [])
            return

        if give_args is not None:
            from engine.action_dispatcher import ActionDispatcher

            game.dialogue_system.record_route("give", npc_id=npc_id_str)
            ActionDispatcher.dispatch(game, "give", give_args)
            with game.lock:
                if game.dialogue_active and not game.disambiguation:
                    game.dialogue_system.refresh_topics()
            return

        if show_args is not None:
            from engine.action_dispatcher import ActionDispatcher

            game.dialogue_system.record_route("show", npc_id=npc_id_str)
            ActionDispatcher.dispatch(game, "show", show_args)
            with game.lock:
                if game.dialogue_active and not game.disambiguation:
                    game.dialogue_system.refresh_topics()
            return

        if not chosen_entry:
            with game.lock:
                if (
                    game.dialogue_active
                    and game.dialogue_partner is npc
                    and isinstance(npc.get("orders"), dict)
                ):
                    from engine.handlers.orders import OrderHandler

                    orders_cfg = npc["orders"]
                    orders_active = (
                        bool(orders_cfg["enabled"])
                        if "enabled" in orders_cfg
                        else bool("condition" in orders_cfg or "custom_orders" in orders_cfg)
                    )
                    if orders_active:
                        order_tokens = DialogueHandler._extract_dialogue_order_tokens(
                            npc, user_input
                        )
                        if order_tokens:
                            game.dialogue_system.record_route("order", npc_id=npc_id_str)
                            OrderHandler.handle(game, [npc["id"], *order_tokens])
                            return

        if not chosen_entry and try_llm_router:
            routed = game.dialogue_system.route_topic_via_llm(npc, user_input.strip())
            if routed:
                chosen_topic_key, chosen_entry = routed
                route_path = "llm_router"

        if chosen_entry:
            game.dialogue_system.record_route(
                route_path, topic=chosen_topic_key, npc_id=npc_id_str
            )
            game.dialogue_system.handle_selection(chosen_entry, chosen_topic_key)
        else:
            game.dialogue_system.record_route("fallback", npc_id=npc_id_str)
            game.dialogue_system.handle_fallback(text)
