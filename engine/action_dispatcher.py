# narratrix_engine/engine/action_dispatcher.py
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Callable

from engine.handlers.movement import MovementHandler
from engine.handlers.dialogue import DialogueHandler
from engine.handlers.system import SystemHandler
from engine.handlers.exploration import ExplorationHandler
from engine.handlers.inventory import InventoryHandler
from engine.handlers.mechanics import MechanicsHandler
from engine.handlers.orders import OrderHandler

# NEU: Wir müssen AmbiguityError importieren
from engine.resolver import AmbiguityError, Resolver
from engine.constants import ATTR_NAME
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
        'oracle': SystemHandler.oracle, 'orakel': SystemHandler.oracle, 'hack': SystemHandler.oracle,
        'map': SystemHandler.map, 'karte': SystemHandler.map,
        'help': SystemHandler.help,
        'journal': SystemHandler.journal, 'logbuch': SystemHandler.journal, 'aufgaben': SystemHandler.journal,
        'notes': SystemHandler.notes, 'notizen': SystemHandler.notes, 'notizbuch': SystemHandler.notes,
        'hinweise': SystemHandler.notes, 'spuren': SystemHandler.notes, 'clues': SystemHandler.notes,
    }

    @staticmethod
    def _set_disambiguation(game: GameState, verb: str, args: list[str], err: AmbiguityError) -> None:
        names = [m[ATTR_NAME] for m in err.candidates]
        game.log('info', Texts.DISAMBIGUATION_PROMPT.format(', '.join(names)))
        game.disambiguation = {
            'verb': verb,
            'full_args': args,
            'ambiguous_words': err.query_words,
            'candidates': err.candidates,
        }

    @staticmethod
    def dispatch(game: GameState, verb: str, args: list[str]) -> None:
        redispatch: tuple[str, list[str]] | None = None
        lock_free_handler: HandlerFunc | None = None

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
                    if handler_func in ActionDispatcher.LOCK_FREE_HANDLERS:
                        lock_free_handler = handler_func
                    else:
                        try:
                            handler_func(game, args)
                        except AmbiguityError as e:
                            ActionDispatcher._set_disambiguation(game, verb, args, e)
                        return
                else:
                    # 4. Fallback: Richtung?
                    vocab_dirs = game.config.get('vocabulary', {}).get('directions', {})
                    for canonical, synonyms in vocab_dirs.items():
                        if verb == canonical or verb in synonyms:
                            try:
                                MovementHandler.handle(game, [verb])
                            except AmbiguityError as e:
                                ActionDispatcher._set_disambiguation(game, 'move', [verb], e)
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

        item2_name = raw_second
        item1_name = " ".join(item1_args)

        if original_verb == 'use':
            was_dark = game.is_room_dark(game.location)
            try:
                result = game.perform_combine(item1_name, item2_name)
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
                game.log('success', result.message)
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
                c_name = cand['name'].lower()
                c_aliases = [a.lower() for a in cand.get('aliases', [])]
                norm_name = Resolver.normalize_term(cand['name'])
                norm_aliases = [Resolver.normalize_term(a) for a in cand.get('aliases', [])]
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
                        haystack = " ".join(
                            [Resolver.normalize_term(cand['name'])]
                            + [Resolver.normalize_term(a) for a in cand.get('aliases', [])]
                        )
                        if all(tok in haystack for tok in norm_tokens):
                            token_matches.append(cand)
                    matches = token_matches
        
        if len(matches) == 1:
            target = matches[0]
            game.log('user', Texts.DISAMBIGUATION_SELECTED.format(name=target['name']))
            
            # --- REKONSTRUKTION DES BEFEHLS ---
            original_verb = state['verb']
            full_args = state['full_args'] # Liste von Strings
            ambiguous_part = state['ambiguous_words'] # Liste von Strings (z.B. ["key"])
            
            # Wir müssen die ambiguous_part Sequenz in full_args finden und durch den vollen Namen ersetzen
            new_args = list(full_args)
            
            # Einfacher Ansatz: Wir suchen das erste Vorkommen des ersten Worts der Ambiguität
            # und ersetzen die Länge der Ambiguität.
            if ambiguous_part:
                start_word = ambiguous_part[0]
                try:
                    # Finde Startindex
                    idx = -1
                    # Wir suchen manuell, um sicher zu sein (case sensitive check in args)
                    for i, w in enumerate(new_args):
                        if w == start_word: # Strenger Match, da Resolver clean_args nutzt, könnte unscharf sein
                            idx = i
                            break
                    
                    if idx == -1:
                        # Fallback: Versuche case-insensitive
                        for i, w in enumerate(new_args):
                            if w.lower() == start_word.lower():
                                idx = i
                                break

                    if idx != -1:
                        # Wir entfernen die mehrdeutigen Worte
                        # Wir ersetzen sie durch den präzisen Namen des Ziels (als Token-Liste)
                        target_tokens = target['name'].split()
                        
                        # Slice replacement
                        end_idx = idx + len(ambiguous_part)
                        new_args[idx:end_idx] = target_tokens
                        
                except (KeyError, IndexError, ValueError, TypeError) as e:
                    logger.warning("Disambiguierung Rekonstruktion fehlgeschlagen: %s", e)
                    # Fallback: Einfach Namen anhängen (funktioniert nur bei simplen Verben)
                    new_args = [target['name']]

            # Reset State
            game.disambiguation = None 
            
            # Erneuter Dispatch mit präzisiertem Befehl außerhalb von game.lock
            return (original_verb, new_args)

        elif len(matches) > 1:
            names = [m['name'] for m in matches]
            game.log('info', Texts.DISAMBIGUATION_STILL_AMBIGUOUS.format(names=', '.join(names)))
        else:
            game.log('info', Texts.DISAMBIGUATION_INVALID)
        return None
