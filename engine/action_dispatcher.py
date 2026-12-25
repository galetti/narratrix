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
        'weigh': MechanicsHandler.weigh, 'wiege': MechanicsHandler.weigh, 'wiegen': MechanicsHandler.weigh, 'abwägen': MechanicsHandler.weigh,
        'use': MechanicsHandler.use, 'combine': MechanicsHandler.use,
        'play': MechanicsHandler.play, 'spiel': MechanicsHandler.play, 'spiele': MechanicsHandler.play, 'spielen': MechanicsHandler.play,
        'open': MechanicsHandler.open,
        'close': MechanicsHandler.close,
        'break': MechanicsHandler.break_,
        'fix': MechanicsHandler.fix,
        'wait': MechanicsHandler.wait, 'warte': MechanicsHandler.wait,

        # Movement
        'move': MovementHandler.handle, 'gehe': MovementHandler.handle, 'lauf': MovementHandler.handle,
        # NEU: Klettern
        'climb': MovementHandler.climb, 'klettere': MovementHandler.climb,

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
        
        item2_name = f"{verb} {' '.join(args)}".strip()
        item1_name = " ".join(item1_args)
        
        if original_verb == 'use':
            result = game.perform_combine(item1_name, item2_name)
            if not result.success:
                game.log('error', result.message)
            else: 
                game.log('success', result.message)
                game.tick(2)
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

        # Falls der Spieler das Verb wiederholt (z. B. "zeige Brief an Jérôme"), Verb-Präfix entfernen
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
        filter_parts = filter_text.split()
        if len(filter_parts) >= 2 and filter_parts[0] in verb_aliases:
            filter_text = " ".join(filter_parts[1:]).strip()

        # Filtern der Kandidaten (exakte Treffer haben Vorrang vor Substrings; akzent-unempfindlich)
        norm_filter = Resolver.normalize_term(filter_text)
        exact_matches = []
        substring_matches = []
        for cand in candidates:
            c_name = cand['name'].lower()
            c_aliases = [a.lower() for a in cand.get('aliases', [])]
            norm_name = Resolver.normalize_term(cand['name'])
            norm_aliases = [Resolver.normalize_term(a) for a in cand.get('aliases', [])]
            if (
                filter_text == c_name
                or filter_text in c_aliases
                or (norm_filter and (norm_filter == norm_name or norm_filter in norm_aliases))
            ):
                exact_matches.append(cand)
            elif (
                (filter_text and (filter_text in c_name or any(filter_text in a for a in c_aliases)))
                or (
                    norm_filter
                    and (norm_filter in norm_name or any(norm_filter in a for a in norm_aliases))
                )
            ):
                substring_matches.append(cand)
        matches = exact_matches or substring_matches
        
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
