from __future__ import annotations

import difflib
import re
from typing import TYPE_CHECKING

from engine.action_dispatcher import ActionDispatcher
from engine.handlers.orders import OrderHandler
from engine.parser.command_runner import run_command_input

if TYPE_CHECKING:
    from engine.game_state import GameState


class RuleBasedParser:
    def __init__(self, game: GameState) -> None:
        self.game: GameState = game

    def parse(self, user_input: str) -> None:
        if run_command_input(self.game, user_input, self._parse_single):
            return
        self._parse_single(user_input)

    def _parse_single(self, user_input: str) -> None:
        text = user_input.lower().strip()
        if text == "?":
            ActionDispatcher.dispatch(self.game, "help", [])
            return
        # Einfache Bereinigung von Satzzeichen (Doppelpunkte zwischen Ziffern wie 13:00 erhalten)
        text = re.sub(r"(?<!\d):|:(?!\d)", "", text)
        for char in ".,!?;":
            text = text.replace(char, "")
        words = text.split()
        
        if not words:
            return

        # 1. KONTEXT-CHECK (Disambiguierung ODER Pending Interaction)
        # Wenn das Spiel auf eine Antwort wartet, leiten wir alles weiter.
        if self.game.disambiguation or self.game.pending_interaction:
            # Wir übergeben das erste Wort als "Verb" und den Rest als Args,
            # aber der Dispatcher weiß bei Pending/Disambiguation, dass er das anders behandeln muss.
            ActionDispatcher.dispatch(self.game, words[0], words[1:])
            return

        addressed = OrderHandler.extract_addressed_order(self.game, user_input)
        if addressed:
            npc_id, order_tokens = addressed
            ActionDispatcher.dispatch(self.game, "order", [npc_id, *order_tokens])
            return

        # 2. Normales Parsing
        verb_input = words[0]
        args = words[1:]

        if verb_input in {"mach", "mache", "machen"} and args:
            resolved_sep = RuleBasedParser._resolve_separable_make(args)
            if resolved_sep is not None:
                ActionDispatcher.dispatch(self.game, resolved_sep[0], resolved_sep[1])
                return

        if verb_input in {"schließe", "schliesse", "schließen", "schliessen", "schließ", "schliess"} and args:
            resolved_lock = RuleBasedParser._resolve_separable_lock(args)
            if resolved_lock is not None:
                ActionDispatcher.dispatch(self.game, resolved_lock[0], resolved_lock[1])
                return

        if verb_input in {"stehe", "steh", "stehen"} and (
            not args or args[0] == "auf" or args[-1] == "auf"
        ):
            ActionDispatcher.dispatch(self.game, "stand", [])
            return

        if verb_input == "nach" and len(args) == 1 and self._is_direction_word(args[0]):
            ActionDispatcher.dispatch(self.game, "move", [args[0]])
            return

        if (
            verb_input == "in"
            and len(args) == 2
            and args[0] == "richtung"
            and self._is_direction_word(args[1])
        ):
            ActionDispatcher.dispatch(self.game, "move", [args[1]])
            return

        # A. Exakter Match oder Synonym-Check
        canonical = self._get_canonical(verb_input)
        
        # B. Fuzzy Match (Falls kein exakter Treffer)
        if not canonical and verb_input not in {"mach", "mache", "machen"}:
            canonical = self._get_fuzzy_verb(verb_input)
            # Optional: Feedback geben, z.B.:
            # if canonical: self.game.log('info', f"(Ich nehme an, du meinst '{canonical}')")

        final_verb = canonical if canonical else verb_input
        
        ActionDispatcher.dispatch(self.game, final_verb, args)

    @staticmethod
    def _resolve_separable_make(args: list[str]) -> tuple[str, list[str]] | None:
        if not args:
            return None
        particle_map = {
            "aus": "turn_off",
            "ab": "turn_off",
            "an": "turn_on",
            "ein": "turn_on",
            "auf": "open",
            "zu": "close",
        }
        last = args[-1].lower()
        if last in particle_map:
            return particle_map[last], args[:-1]
        first = args[0].lower()
        if len(args) >= 2 and first in {"aus", "ab", "an", "auf", "zu"}:
            return particle_map[first], args[1:]
        return None

    @staticmethod
    def _resolve_separable_lock(args: list[str]) -> tuple[str, list[str]] | None:
        """Handle German separable 'schließe <obj> auf/zu/ab'."""
        if not args:
            return None
        particle_map = {
            "auf": "open",
            "zu": "close",
            "ab": "close",
        }
        last = args[-1].lower()
        if last in particle_map:
            return particle_map[last], args[:-1]
        first = args[0].lower()
        if len(args) >= 2 and first in particle_map:
            return particle_map[first], args[1:]
        return None

    def _is_direction_word(self, word: str) -> bool:
        vocab_dirs = self.game.config.get("vocabulary", {}).get("directions", {})
        for direction, synonyms in vocab_dirs.items():
            if word == direction or word in synonyms:
                return True
        return False

    def _get_canonical(self, word: str) -> str | None:
        """Prüft auf exakte Übereinstimmung mit einem Verb oder dessen Synonymen."""
        verbs = self.game.config.get('vocabulary', {}).get('verbs', {})
        
        # 1. Check Key (Canonical)
        if word in verbs:
            return word
        
        # 2. Check Synonyms
        for can, syns in verbs.items():
            if word == can or word in syns:
                return can
            
        # 3. Check Directions (werden oft als Verben genutzt -> "norden" = "move north")
        vocab_dirs = self.game.config.get('vocabulary', {}).get('directions', {})
        for direction, synonyms in vocab_dirs.items():
            if word == direction or word in synonyms:
                # Wir geben das Wort zurück; ActionDispatcher fängt Directions ab und routet zu 'move'
                return word
                
        return None

    def _get_fuzzy_verb(self, word: str) -> str | None:
        """Versucht, ein ähnliches Verb zu finden (Toleranz für Tippfehler)."""
        verbs = self.game.config.get('vocabulary', {}).get('verbs', {})
        all_verbs: list[str] = list(verbs.keys())
        for syns in verbs.values():
            all_verbs.extend(syns)
            
        # Auch Richtungen hinzufügen
        vocab_dirs = self.game.config.get('vocabulary', {}).get('directions', {})
        for d, syns in vocab_dirs.items():
            all_verbs.append(d)
            all_verbs.extend(syns)

        # Suche nach Ähnlichkeiten (Cutoff 0.8 bedeutet 80% Übereinstimmung nötig)
        matches = difflib.get_close_matches(word, all_verbs, n=1, cutoff=0.8)
        
        if matches:
            best_match = matches[0]
            # Jetzt müssen wir den Canonical dazu finden
            return self._get_canonical(best_match)
            
        return None
