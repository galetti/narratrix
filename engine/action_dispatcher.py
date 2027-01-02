# narratrix_engine/engine/action_dispatcher.py
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from engine.handlers.dialogue import DialogueHandler
from engine.handlers.exploration import ExplorationHandler
from engine.handlers.inventory import InventoryHandler
from engine.handlers.mechanics import MechanicsHandler
from engine.handlers.movement import MovementHandler
from engine.handlers.orders import OrderHandler
from engine.handlers.system import SystemHandler

# NEU: Wir müssen AmbiguityError importieren
from engine.resolver import AmbiguityError, Resolver
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState

logger = logging.getLogger(__name__)

HandlerFunc = Callable[["GameState", list[str]], None]


class ActionDispatcher:
    LOCK_FREE_HANDLERS: frozenset[HandlerFunc] = frozenset({
        DialogueHandler.talk,
        InventoryHandler.give,
        InventoryHandler.show,
    })

    COMMAND_MAP: dict[str, HandlerFunc] = {
        # Exploration
        'look': ExplorationHandler.look, 'l': ExplorationHandler.look, 'x': ExplorationHandler.look,
        'peek': ExplorationHandler.peek, 'spähe': ExplorationHandler.peek, 'spaehe': ExplorationHandler.peek,
        'spähen': ExplorationHandler.peek, 'spaehen': ExplorationHandler.peek,
        'luge': ExplorationHandler.peek, 'lugen': ExplorationHandler.peek,
        'read': ExplorationHandler.read, 'lies': ExplorationHandler.read, 'lese': ExplorationHandler.read,
        'hide': ExplorationHandler.hide, 'verstecke': ExplorationHandler.hide,
        'listen': ExplorationHandler.listen, 'lausche': ExplorationHandler.listen, 'horche': ExplorationHandler.listen, 'hear': ExplorationHandler.listen,
        
        # Inventory
        'take': InventoryHandler.take, 'get': InventoryHandler.take, 'nimm': InventoryHandler.take, 'fange': InventoryHandler.take, 'catch': InventoryHandler.take,
        'drop': InventoryHandler.drop,
        'give': InventoryHandler.give, 'gib': InventoryHandler.give,
        'show': InventoryHandler.show, 'zeige': InventoryHandler.show, 'zeig': InventoryHandler.show,
        'inv': InventoryHandler.inventory, 'i': InventoryHandler.inventory, 'inventory': InventoryHandler.inventory,
        
        # Mechanics
        'put': MechanicsHandler.put,
        'throw': MechanicsHandler.pass_through, 'wirf': MechanicsHandler.pass_through,
        'werfe': MechanicsHandler.pass_through, 'werfen': MechanicsHandler.pass_through,
        'schiebe': MechanicsHandler.pass_through, 'schieben': MechanicsHandler.pass_through,
        'push': MechanicsHandler.pass_through, 'pass': MechanicsHandler.pass_through,
        'weigh': MechanicsHandler.weigh, 'wiege': MechanicsHandler.weigh, 'wiegen': MechanicsHandler.weigh, 'abwägen': MechanicsHandler.weigh,
        'use': MechanicsHandler.use, 'combine': MechanicsHandler.use,
        'play': MechanicsHandler.play, 'spiel': MechanicsHandler.play, 'spiele': MechanicsHandler.play, 'spielen': MechanicsHandler.play,
        'open': MechanicsHandler.open,
        'close': MechanicsHandler.close,
        'turn_on': MechanicsHandler.turn_on, 'einschalten': MechanicsHandler.turn_on,
        'anschalten': MechanicsHandler.turn_on, 'anmachen': MechanicsHandler.turn_on,
        'anzünden': MechanicsHandler.turn_on, 'entzünden': MechanicsHandler.turn_on,
        'zünde': MechanicsHandler.turn_on, 'light': MechanicsHandler.turn_on,
        'ignite': MechanicsHandler.turn_on, 'activate': MechanicsHandler.turn_on,
        'aktiviere': MechanicsHandler.turn_on,
        'turn_off': MechanicsHandler.turn_off, 'ausschalten': MechanicsHandler.turn_off,
        'abschalten': MechanicsHandler.turn_off, 'ausmachen': MechanicsHandler.turn_off,
        'lösche': MechanicsHandler.turn_off, 'löschen': MechanicsHandler.turn_off,
        'puste': MechanicsHandler.turn_off, 'extinguish': MechanicsHandler.turn_off,
        'douse': MechanicsHandler.turn_off, 'deactivate': MechanicsHandler.turn_off,
        'deaktiviere': MechanicsHandler.turn_off,
        'switch': MechanicsHandler.switch, 'schalte': MechanicsHandler.switch,
        'schalten': MechanicsHandler.switch, 'knipse': MechanicsHandler.switch,
        'toggle': MechanicsHandler.switch, 'turn': MechanicsHandler.switch,
        'break': MechanicsHandler.break_,
        'fix': MechanicsHandler.fix,
        'wait': MechanicsHandler.wait, 'warte': MechanicsHandler.wait,

        # Movement
        'move': MovementHandler.handle, 'gehe': MovementHandler.handle, 'lauf': MovementHandler.handle,
        'goto': MovementHandler.goto,
        'back': MovementHandler.retreat, 'zurück': MovementHandler.retreat,
        'zurueck': MovementHandler.retreat, 'retreat': MovementHandler.retreat,
        # NEU: Klettern & Aufstehen
        'climb': MovementHandler.climb, 'klettere': MovementHandler.climb,
        'stand': MovementHandler.stand_up, 'stand_up': MovementHandler.stand_up,
        'aufstehen': MovementHandler.stand_up,

        # Dialogue
        'talk': DialogueHandler.talk, 'rede': DialogueHandler.talk, 'sprich': DialogueHandler.talk,

        # Orders
        'order': OrderHandler.handle, 'befiehl': OrderHandler.handle, 'kommandiere': OrderHandler.handle,

        # System
        'save': SystemHandler.save,
        'load': SystemHandler.load,
        'undo': SystemHandler.undo, 'rückgängig': SystemHandler.undo, 'rueckgaengig': SystemHandler.undo,
        'again': SystemHandler.again, 'g': SystemHandler.again, 'nochmal': SystemHandler.again,
        'wiederhole': SystemHandler.again, 'repeat': SystemHandler.again,
        'oracle': SystemHandler.oracle, 'orakel': SystemHandler.oracle, 'hack': SystemHandler.oracle,
        'map': SystemHandler.map, 'karte': SystemHandler.map,
        'help': SystemHandler.help,
        'journal': SystemHandler.journal, 'logbuch': SystemHandler.journal, 'aufgaben': SystemHandler.journal,
        'notes': SystemHandler.notes, 'notizen': SystemHandler.notes, 'notizbuch': SystemHandler.notes,
        'hinweise': SystemHandler.notes, 'spuren': SystemHandler.notes, 'clues': SystemHandler.notes,
    }

    NO_UNDO_VERBS: frozenset[str] = frozenset({
        'look', 'l', 'x',
        'inv', 'i', 'inventory',
        'help', 'map', 'karte',
        'journal', 'logbuch', 'aufgaben',
        'notes', 'notizen', 'notizbuch', 'hinweise', 'spuren', 'clues',
        'oracle', 'orakel', 'hack',
        'save', 'load',
        'undo', 'rückgängig', 'rueckgaengig',
        'again', 'g', 'nochmal', 'wiederhole', 'repeat',
        'disambiguate',
    })

    @staticmethod
    def _set_disambiguation(game: GameState, verb: str, args: list[str], err: AmbiguityError) -> None:
        names = [Resolver.get_entity_display_name(game, m) for m in err.candidates]
        game.log('info', Texts.DISAMBIGUATION_PROMPT.format(', '.join(names)))
        game.disambiguation = {
            'verb': verb,
            'full_args': args,
            'ambiguous_words': err.query_words,
            'candidates': err.candidates,
        }

    @staticmethod
    def _discard_noop_undo(
        game: GameState,
        undo_entry: dict[str, Any] | None,
        fp_before: tuple[Any, ...] | None,
    ) -> None:
        if (
            undo_entry is not None
            and fp_before is not None
            and game.state_fingerprint() == fp_before
            and game.undo_stack
            and game.undo_stack[-1] is undo_entry
        ):
            game.undo_stack.pop()

    @staticmethod
    def dispatch(game: GameState, verb: str, args: list[str]) -> None:
        redispatch: tuple[str, list[str]] | None = None
        lock_free_handler: HandlerFunc | None = None
        undo_entry: dict[str, Any] | None = None
        fp_before: tuple[Any, ...] | None = None

        with game.lock:
            # 1. Check auf ausstehende Interaktionen
            if game.pending_interaction:
                ActionDispatcher._handle_pending(game, verb, args)
                return

            # 2. Check auf Disambiguierung
            if game.disambiguation:
                redispatch = ActionDispatcher._handle_disambiguation(game, verb, args)
                if redispatch is None:
                    return

            if redispatch is None:
                # 3. Normales Dispatching mit Ambiguity Handling
                handler_func = ActionDispatcher.COMMAND_MAP.get(verb)
                if handler_func:
                    if (
                        not game._suppress_undo_record
                        and verb not in ActionDispatcher.NO_UNDO_VERBS
                    ):
                        fp_before = game.state_fingerprint()
                        undo_entry = game.push_undo_snapshot()
                    if handler_func in ActionDispatcher.LOCK_FREE_HANDLERS:
                        lock_free_handler = handler_func
                    else:
                        try:
                            handler_func(game, args)
                        except AmbiguityError as e:
                            ActionDispatcher._set_disambiguation(game, verb, args, e)
                        finally:
                            ActionDispatcher._discard_noop_undo(game, undo_entry, fp_before)
                        return
                else:
                    # 4. Fallback: Richtung?
                    vocab_dirs = game.config.get('vocabulary', {}).get('directions', {})
                    for canonical, synonyms in vocab_dirs.items():
                        if verb == canonical or verb in synonyms:
                            if not game._suppress_undo_record:
                                fp_before = game.state_fingerprint()
                                undo_entry = game.push_undo_snapshot()
                            try:
                                MovementHandler.handle(game, [verb])
                            except AmbiguityError as e:
                                ActionDispatcher._set_disambiguation(game, 'move', [verb], e)
                            finally:
                                ActionDispatcher._discard_noop_undo(game, undo_entry, fp_before)
                            return

                    game.log('error', Texts.UNKNOWN_VERB.format(verb))
                    return

        if redispatch is not None:
            re_verb, re_args = redispatch
            ActionDispatcher.dispatch(game, re_verb, re_args)
            return

        if lock_free_handler is not None:
            try:
                lock_free_handler(game, args)
            except AmbiguityError as e:
                with game.lock:
                    ActionDispatcher._set_disambiguation(game, verb, args, e)
            finally:
                with game.lock:
                    ActionDispatcher._discard_noop_undo(game, undo_entry, fp_before)

    @staticmethod
    def dialogue_step(game: GameState, user_input: str) -> None:
        DialogueHandler.step(game, user_input)

    @staticmethod
    def _handle_pending(game: GameState, verb: str, args: list[str]) -> None:
        state = game.pending_interaction
        if not state:
            return
        original_verb = state['verb']
        item1_args = state['args']

        raw_second = f"{verb} {' '.join(args)}".strip()
        cancel_words_raw = (
            game.config.get('vocabulary', {})
            .get('system_commands', {})
            .get('cancel', ["stop", "stopp", "abbrechen", "abbruch", "cancel"])
        )
        cancel_words = {
            str(w).strip().lower()
            for w in cancel_words_raw
            if isinstance(w, str) and w.strip()
        }
        if raw_second.lower() in cancel_words:
            game.pending_interaction = None
            game.log('info', Texts.DISAMBIGUATION_CANCELLED)
            return

        verb_low = verb.strip().lower()
        verbs_cfg = game.config.get("vocabulary", {}).get("verbs", {})
        meta_cmds = {"look", "inventory", "help", "status", "notes", "save", "load", "quit"}
        matched_meta: str | None = None
        if verb_low in meta_cmds:
            matched_meta = verb_low
        else:
            for can_cmd in meta_cmds:
                syns = verbs_cfg.get(can_cmd, [])
                if verb_low in syns:
                    matched_meta = can_cmd
                    break
        if matched_meta and (not args or matched_meta in {"save", "load"}):
            game.pending_interaction = None
            ActionDispatcher.dispatch(game, matched_meta, args)
            return

        item2_name = raw_second
        item1_name = " ".join(item1_args)

        if original_verb == 'use':
            was_dark = game.is_room_dark(game.location)
            try:
                result = game.perform_combine(
                    item1_name, item2_name, log_success_before_effects=True
                )
            except AmbiguityError as err:
                game.pending_interaction = None
                second_tokens = [verb, *args] if args else [verb]
                ActionDispatcher._set_disambiguation(
                    game, 'use', [*item1_args, 'mit', *second_tokens], err
                )
                return
            if not result.success:
                game.log('error', result.message)
            else:
                game.tick(2)
                if was_dark and not game.is_room_dark(game.location):
                    ExplorationHandler.look(game, [])
        game.pending_interaction = None

    @staticmethod
    def _handle_disambiguation(
        game: GameState, verb: str, args: list[str]
    ) -> tuple[str, list[str]] | None:
        state = game.disambiguation
        if not state:
            return None
        candidates = state['candidates']
        
        # User Input verarbeiten
        filter_text = ""
        if verb == "disambiguate":
            filter_text = args[0].strip().lower() if args else ""
        else:
            filter_text = f"{verb} {' '.join(args)}".strip().lower()
        
        # NEU: Hole Abbruch-Wörter aus Config
        cancel_words_raw = (
            game.config.get('vocabulary', {})
            .get('system_commands', {})
            .get('cancel', ["stop", "stopp", "abbrechen", "abbruch", "cancel"])
        )
        cancel_words = {
            str(w).strip().lower()
            for w in cancel_words_raw
            if isinstance(w, str) and w.strip()
        }

        if filter_text in cancel_words:
            game.log('info', Texts.DISAMBIGUATION_CANCELLED)
            game.disambiguation = None
            return None

        # Falls der Spieler das Verb wiederholt (z. B. "schaue Petroleumlampe"), Verb-Präfix entfernen
        original_verb = state['verb']
        original_handler = ActionDispatcher.COMMAND_MAP.get(original_verb)
        verb_aliases: set[str] = {original_verb.lower()}
        if original_handler is not None:
            for key, func in ActionDispatcher.COMMAND_MAP.items():
                if func is original_handler:
                    verb_aliases.add(key.lower())
        vocab_verbs = game.config.get('vocabulary', {}).get('verbs', {})
        for syn in vocab_verbs.get(original_verb, []):
            if isinstance(syn, str) and syn.strip():
                verb_aliases.add(syn.strip().lower())

        from engine.parser.spacy_parser import SpacyParser

        for lemma_key, mapped_cmd in SpacyParser.VERB_MAP.items():
            if mapped_cmd == original_verb:
                lk = lemma_key.lower()
                verb_aliases.add(lk)
                if lk.endswith("en") and len(lk) > 3:
                    stem = lk[:-2]
                    verb_aliases.add(stem)
                    verb_aliases.add(stem + "e")
                elif lk.endswith("n") and len(lk) > 2:
                    verb_aliases.add(lk[:-1])

        filter_parts = filter_text.split()
        if len(filter_parts) >= 2:
            first_word = filter_parts[0]
            strip_first = first_word in verb_aliases
            if not strip_first and SpacyParser._NLP_CACHE:
                cached_nlp = next(iter(SpacyParser._NLP_CACHE.values()))
                doc = cached_nlp(first_word)
                if doc:
                    lemma = SpacyParser._safe_lemma(doc[0])
                    if SpacyParser.VERB_MAP.get(lemma) == original_verb:
                        strip_first = True
            if strip_first:
                filter_text = " ".join(filter_parts[1:]).strip()

        # Filtern der Kandidaten (1-basierte Nummernauswahl, sonst exakte Treffer vor Substrings/Tokens)
        if filter_text.isdigit():
            choice_idx = int(filter_text)
            matches = [candidates[choice_idx - 1]] if 1 <= choice_idx <= len(candidates) else []
        else:
            cleaned_tokens = Resolver.clean_args(filter_text.split())
            cleaned_filter = " ".join(cleaned_tokens).strip().lower()
            query_variants = [q for q in (filter_text, cleaned_filter) if q]
            norm_variants = [Resolver.normalize_term(q) for q in query_variants]
            norm_variants = [nv for nv in norm_variants if nv]

            exact_matches = []
            substring_matches = []
            for cand in candidates:
                norm_name, norm_aliases = Resolver._candidate_terms(game, cand)
                c_name = Resolver.get_entity_display_name(game, cand).lower()
                c_aliases = norm_aliases if Resolver._is_npc_concealed(game, cand) else [a.lower() for a in cand.get('aliases', [])]
                if any(
                    q == c_name or q in c_aliases for q in query_variants
                ) or any(
                    nv == norm_name or nv in norm_aliases for nv in norm_variants
                ):
                    exact_matches.append(cand)
                elif any(
                    len(q) >= 3 and (q in c_name or any(q in a for a in c_aliases))
                    for q in query_variants
                ) or any(
                    len(nv) >= 3 and (nv in norm_name or any(nv in a for a in norm_aliases))
                    for nv in norm_variants
                ):
                    substring_matches.append(cand)

            matches = exact_matches or substring_matches
            if not matches and len(cleaned_tokens) >= 2:
                norm_tokens = [
                    Resolver.normalize_term(t)
                    for t in cleaned_tokens
                    if len(Resolver.normalize_term(t)) >= 2
                ]
                if len(norm_tokens) >= 2:
                    token_matches = []
                    for cand in candidates:
                        norm_name, norm_aliases = Resolver._candidate_terms(game, cand)
                        haystack = " ".join([norm_name] + norm_aliases)
                        if all(tok in haystack for tok in norm_tokens):
                            token_matches.append(cand)
                    matches = token_matches
        
        if len(matches) == 1:
            target = matches[0]
            display_target_name = Resolver.get_entity_display_name(game, target)
            game.log('user', Texts.DISAMBIGUATION_SELECTED.format(name=display_target_name))
            
            # --- REKONSTRUKTION DES BEFEHLS ---
            original_verb = state['verb']
            full_args = state['full_args'] # Liste von Strings
            ambiguous_part = state['ambiguous_words'] # Liste von Strings (z.B. ["key"])
            
            new_args = list(full_args)
            if ambiguous_part:
                target_tokens = display_target_name.split()
                q_len = len(ambiguous_part)
                matched_span: tuple[int, int] | None = None

                # 1. Exakte zusammenhängende Subsequenz (case-insensitive)
                low_new = [w.lower() for w in new_args]
                low_amb = [w.lower() for w in ambiguous_part]
                for i in range(len(low_new) - q_len + 1):
                    if low_new[i : i + q_len] == low_amb:
                        matched_span = (i, i + q_len)
                        break

                # 2. Stoppwort-toleranter Span-Match (falls Handler clean_args() vorab aufgerufen hat)
                if matched_span is None:
                    for i in range(len(low_new)):
                        if low_new[i] != low_amb[0]:
                            continue
                        k = 1
                        j = i + 1
                        valid = True
                        while k < q_len and j < len(low_new):
                            if low_new[j] == low_amb[k]:
                                k += 1
                                j += 1
                            elif low_new[j] in Resolver._IGNORE_WORDS:
                                j += 1
                            else:
                                valid = False
                                break
                        if valid and k == q_len:
                            matched_span = (i, j)
                            break

                # 3. Fallback: erstes Vorkommen des ersten Tokens
                if matched_span is None:
                    first_low = low_amb[0]
                    for i, w in enumerate(low_new):
                        if w == first_low:
                            matched_span = (i, min(len(new_args), i + q_len))
                            break

                if matched_span is not None:
                    start_i, end_i = matched_span
                    new_args[start_i:end_i] = target_tokens

            # Reset State
            game.disambiguation = None 
            
            # Erneuter Dispatch mit präzisiertem Befehl außerhalb von game.lock
            return (original_verb, new_args)

        elif len(matches) > 1:
            names = [Resolver.get_entity_display_name(game, m) for m in matches]
            game.log('info', Texts.DISAMBIGUATION_STILL_AMBIGUOUS.format(names=', '.join(names)))
        else:
            game.log('info', Texts.DISAMBIGUATION_INVALID)
        return None
