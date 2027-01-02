from __future__ import annotations

import difflib
import logging
from typing import TYPE_CHECKING, Any

try:
    import spacy
except ImportError:  # Spacy support is optional.
    spacy = None  # type: ignore[assignment]

from engine.action_dispatcher import ActionDispatcher
from engine.handlers.orders import OrderHandler
from engine.parser.command_runner import run_command_input

if TYPE_CHECKING:
    from engine.game_state import GameState

logger = logging.getLogger(__name__)


class SpacyParser:
    """
    Fortschrittlicher Parser, der natürliche Sprache (NLP) nutzt, um Befehle zu verstehen.
    Verwendet bevorzugt das Spacy Modell 'de_core_news_md' und fällt auf
    'de_core_news_sm' oder den regelbasierten Parser zurück.
    """
    
    # Mapping von deutschen Lemmata (Grundformen) auf Engine-Befehle
    VERB_MAP: dict[str, str] = {
        # Bewegung
        "gehen": "move", "laufen": "move", "rennen": "move", "betreten": "move",
        "klettern": "climb", "erklimmen": "climb",
        "steigen": "climb", "kriechen": "climb", "wandern": "move",
        "aufstehen": "stand", "stehen": "stand",
        "zurück": "back", "zurueck": "back", "back": "back", "retreat": "back", "umkehren": "back",
        
        # Exploration
        "schauen": "look", "ansehen": "look", "betrachten": "look", "untersuchen": "look",
        "lesen": "read", "prüfen": "look", "gucken": "look", "blicken": "look",
        "spähen": "peek", "lugen": "peek", "peek": "peek",
        "verstecken": "hide", "ducken": "hide",
        "lauschen": "listen", "horchen": "listen", "hören": "listen", "belauschen": "listen",
        
        # Inventory
        "nehmen": "take", "aufheben": "take", "greifen": "take", "einstecken": "take", "schnappen": "take",
        "tragen": "take", "behalten": "take", "fangen": "take", "auffangen": "take", "einfangen": "take", "catch": "take", "capture": "take",
        "ablegen": "drop", "fallenlassen": "drop", "hinlegen": "drop", "wegwerfen": "drop", "lassen": "drop",
        "geben": "give", "reichen": "give", "schenken": "give", "überreichen": "give", "händigen": "give",
        "zeigen": "show", "zeig": "show", "zeige": "show", "präsentieren": "show",
        
        # Mechanics
        "benutzen": "use", "verwenden": "use", "kombinieren": "use", "anwenden": "use", "nutzen": "use",
        "spielen": "play", "spiele": "play", "spiel": "play", "play": "play", "klimpern": "play", "musizieren": "play",
        "öffnen": "open", "aufmachen": "open", "aufschließen": "open", "aufschliessen": "open", "entsperren": "open", "unlock": "open",
        "schließen": "close", "zumachen": "close", 
        "einschalten": "turn_on", "anschalten": "turn_on", "anmachen": "turn_on",
        "anzünden": "turn_on", "entzünden": "turn_on", "zünden": "turn_on",
        "aktivieren": "turn_on", "light": "turn_on", "ignite": "turn_on",
        "ausschalten": "turn_off", "abschalten": "turn_off", "ausmachen": "turn_off",
        "auspusten": "turn_off", "pusten": "turn_off", "löschen": "turn_off",
        "deaktivieren": "turn_off", "extinguish": "turn_off", "douse": "turn_off",
        "schalten": "switch", "knipsen": "switch", "umschalten": "switch",
        "switch": "switch", "turn": "switch", "toggle": "switch",
        "legen": "put", "stecken": "put", "tun": "put", "platzieren": "put", "stellen": "put", "packen": "put",
        "werfen": "throw", "schieben": "throw", "schubsen": "throw", "throw": "throw", "push": "throw", "pass": "throw",
        "wiegen": "weigh", "wiege": "weigh", "abwiegen": "weigh", "abwägen": "weigh", "weigh": "weigh", "heft": "weigh",
        "brechen": "break", "zerstören": "break", "zerschlagen": "break", "einschlagen": "break", "aufbrechen": "break", "treten": "break",
        "reparieren": "fix", "flicken": "fix", "heilen": "fix", "montieren": "fix",
        "warten": "wait", "ruhen": "wait", "schlafen": "wait",
        
        # Talk
        "reden": "talk", "sprechen": "talk", "sagen": "talk", "fragen": "talk", "antworten": "talk",

        # Orders
        "befehlen": "order", "kommandieren": "order", "anweisen": "order", "order": "order",
        
        # System
        "speichern": "save", "sichern": "save",
        "laden": "load",
        "undo": "undo", "rückgängig": "undo", "rueckgaengig": "undo",
        "nochmal": "again", "wiederholen": "again", "wiederhole": "again",
        "again": "again", "g": "again", "repeat": "again",
        "goto": "goto",
        "hilfe": "help", "helfen": "help",
        "inventar": "inv", "tasche": "inv", "rucksack": "inv",
        "journal": "journal", "logbuch": "journal", "aufgaben": "journal",
        "notizen": "notes", "notizbuch": "notes", "hinweise": "notes", "spuren": "notes", "notes": "notes",
        "karte": "map", "plan": "map", "radar": "map",
    }

    @staticmethod
    def _safe_lemma(token: Any) -> str:
        lemma = str(getattr(token, "lemma_", "")).strip().lower()
        if not lemma or lemma == "--":
            return str(token.text).strip().lower()
        return lemma

    def _match_vocab_verb(self, word: str) -> str | None:
        if word in self.VERB_MAP:
            return self.VERB_MAP[word]
        verbs = self.game.config.get("vocabulary", {}).get("verbs", {})
        if word in verbs:
            return str(word)
        for canonical, synonyms in verbs.items():
            if word == canonical or word in synonyms:
                return str(canonical)
        if word in ActionDispatcher.COMMAND_MAP:
            return word
        return None

    def _match_direction(self, word: str) -> str | None:
        vocab_dirs = self.game.config.get("vocabulary", {}).get("directions", {})
        for direction, synonyms in vocab_dirs.items():
            if word == direction or word in synonyms:
                return str(direction)
        return None

    _NLP_CACHE: dict[str, Any] = {}

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.available: bool = False
        self.nlp: Any = None
        
        if spacy is None:
            logger.info("Spacy ist nicht installiert; nutze Regelparser.")
            return

        try:
            for model_name in ("de_core_news_md", "de_core_news_sm"):
                if model_name in SpacyParser._NLP_CACHE:
                    self.nlp = SpacyParser._NLP_CACHE[model_name]
                    self.available = True
                    break
                try:
                    loaded = spacy.load(model_name)
                    SpacyParser._NLP_CACHE[model_name] = loaded
                    self.nlp = loaded
                    self.available = True
                    logger.info("Spacy NLP Engine geladen: %s", model_name)
                    break
                except OSError:
                    continue
            if not self.available:
                logger.info("Kein deutsches Spacy-Modell gefunden; nutze Regelparser.")
        except (OSError, ImportError, ValueError, RuntimeError) as e:
            logger.warning("Fehler beim Laden von Spacy: %s", e)
            self.available = False

    def parse(self, user_input: str) -> None:
        if run_command_input(self.game, user_input, self._parse_single):
            return
        self._parse_single(user_input)

    def _parse_single(self, user_input: str) -> None:
        if not self.available or not self.nlp or not user_input.strip():
            from engine.parser.rule_based import RuleBasedParser
            fallback = RuleBasedParser(self.game)
            fallback.parse(user_input)
            return

        if self.game.disambiguation or self.game.pending_interaction:
            words = [
                w.strip(".,!?;:")
                for w in user_input.lower().strip().split()
                if w.strip(".,!?;:")
            ]
            if words:
                ActionDispatcher.dispatch(self.game, words[0], words[1:])
            return

        addressed = OrderHandler.extract_addressed_order(self.game, user_input)
        if addressed:
            npc_id, order_tokens = addressed
            ActionDispatcher.dispatch(self.game, "order", [npc_id, *order_tokens])
            return

        cleaned_input = user_input.strip()
        if cleaned_input == "?":
            ActionDispatcher.dispatch(self.game, "help", [])
            return
        single_words = cleaned_input.lower().rstrip(".,!?;:").split()
        if len(single_words) == 1:
            direction_cmd = self._match_direction(single_words[0])
            if direction_cmd:
                ActionDispatcher.dispatch(self.game, direction_cmd, [])
                return
            direct_verb = self._match_vocab_verb(single_words[0])
            if direct_verb:
                ActionDispatcher.dispatch(self.game, direct_verb, [])
                return

        doc = self.nlp(cleaned_input)

        # 1. Hauptverb finden: Zuerst VERB/AUX/ROOT-Tokens prüfen, damit Nomen-Aliase
        # wie "karte" in "die karte nehmen" nicht das eigentliche Verb verdrängen.
        main_verb_token: Any = None
        engine_cmd: str | None = None

        for token in doc:
            if token.is_punct:
                continue
            if token.pos_ in {"VERB", "AUX"} or token.dep_ == "ROOT":
                lemma = self._safe_lemma(token)
                raw_text = token.text.lower()
                matched = self._match_vocab_verb(lemma) or self._match_vocab_verb(raw_text)
                if matched:
                    main_verb_token = token
                    engine_cmd = matched
                    break

        if not main_verb_token:
            for token in doc:
                if token.is_punct:
                    continue
                lemma = self._safe_lemma(token)
                raw_text = token.text.lower()
                matched = self._match_vocab_verb(lemma) or self._match_vocab_verb(raw_text)
                if matched:
                    main_verb_token = token
                    engine_cmd = matched
                    break

        if not main_verb_token:
            for token in doc:
                if token.pos_ == "VERB" or token.dep_ == "ROOT":
                    main_verb_token = token
                    break

        interrogatives = {
            "wer",
            "was",
            "wie",
            "wo",
            "wohin",
            "woher",
            "warum",
            "wieso",
            "wann",
            "welcher",
            "welche",
            "welches",
        }

        # Verb Analyse (falls noch kein direkter Treffer)
        if main_verb_token and not engine_cmd:
            lemma = self._safe_lemma(main_verb_token)
            raw_text = main_verb_token.text.lower()

            # Sonderfall: trennbares "mach ... an/aus/auf/zu"
            if lemma in {"mach", "mache", "machen"} or raw_text in {"mach", "mache", "machen"}:
                from engine.parser.rule_based import RuleBasedParser

                raw_tokens = [
                    w.strip(".,!?;:")
                    for w in cleaned_input.split()
                    if w.strip(".,!?;:") and w.strip(".,!?;:").lower() != raw_text
                ]
                resolved_sep = RuleBasedParser._resolve_separable_make(raw_tokens)
                if resolved_sep is not None:
                    ActionDispatcher.dispatch(self.game, resolved_sep[0], resolved_sep[1])
                    return

            # Sonderfall: Richtung als Haupttoken ("Norden", "s", "runter")
            direction_cmd = self._match_direction(raw_text) or self._match_direction(lemma)
            if direction_cmd:
                ActionDispatcher.dispatch(self.game, direction_cmd, [])
                return

            # Fuzzy Matching für das Verb, falls Mapping fehlschlägt
            if (
                raw_text not in interrogatives
                and lemma not in interrogatives
                and lemma not in {"mach", "mache", "machen"}
                and raw_text not in {"mach", "mache", "machen"}
            ):
                matches = difflib.get_close_matches(lemma, self.VERB_MAP.keys(), n=1, cutoff=0.8)
                if matches:
                    engine_cmd = self.VERB_MAP[matches[0]]
                else:
                    matches_raw = difflib.get_close_matches(
                        raw_text, self.VERB_MAP.keys(), n=1, cutoff=0.8
                    )
                    if matches_raw:
                        engine_cmd = self.VERB_MAP[matches_raw[0]]

        # Fallback auf erstes Wort, wenn kein Verb-Token gefunden wurde
        if not engine_cmd and doc:
            first_word = doc[0].text.lower()
            if first_word not in interrogatives:
                matches = difflib.get_close_matches(
                    first_word, self.VERB_MAP.keys(), n=1, cutoff=0.8
                )
                if matches:
                    engine_cmd = self.VERB_MAP[matches[0]]
                    main_verb_token = doc[0]

        if not engine_cmd:
            from engine.parser.rule_based import RuleBasedParser

            fallback = RuleBasedParser(self.game)
            fallback.parse(user_input)
            return

        # 2. Argumente extrahieren (Bindestrich-Komposita wie "Resonanz-Kern" zusammenhalten)
        args: list[str] = []
        if main_verb_token:
            filler = {
                "bitte",
                "schnell",
                "mal",
                "doch",
                "ich",
                "mir",
                "mich",
                "du",
                "dir",
                "kannst",
                "machst",
                "möchte",
                "moechte",
                "will",
                "würde",
                "wuerde",
                "kann",
                "könnte",
                "koennte",
                "gerne",
                "gern",
            }
            verb_raw = main_verb_token.text.lower()
            removed_verb = False
            for raw_word in cleaned_input.split():
                stripped = raw_word.strip(".,!?;:")
                if not stripped:
                    continue
                low = stripped.lower()
                if not removed_verb and low == verb_raw:
                    removed_verb = True
                    continue
                if low in filler:
                    continue
                args.append(stripped)
        else:
            args = user_input.split()[1:]

        if engine_cmd == "close" and main_verb_token is not None and args:
            verb_lemma = self._safe_lemma(main_verb_token)
            verb_raw = main_verb_token.text.lower()
            if verb_lemma in {"schließen", "schliessen", "schließ", "schliess"} or verb_raw in {
                "schließe",
                "schliesse",
                "schließen",
                "schliessen",
                "schließ",
                "schliess",
            }:
                from engine.parser.rule_based import RuleBasedParser

                resolved_lock = RuleBasedParser._resolve_separable_lock(args)
                if resolved_lock is not None:
                    engine_cmd, args = resolved_lock

        ActionDispatcher.dispatch(self.game, engine_cmd, args)
