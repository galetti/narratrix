# narratrix_engine/engine/resolver.py
from __future__ import annotations

import difflib
from typing import TYPE_CHECKING, Any

from engine.access import get_connecting_doors, get_connecting_portals
from engine.constants import (
    ATTR_ALIASES,
    ATTR_ID,
    ATTR_NAME,
    FILTER_INVENTORY,
    FILTER_RECURSIVE,
    FILTER_ROOM,
    LOC_INVENTORY,
    TYPE_CONTAINER,
    TYPE_SURFACE,
)
from engine.schema import NPCData, ObjectData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class ResolutionError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class AmbiguityError(Exception):
    """
    Wird geworfen, wenn ein Begriff nicht eindeutig ist.
    Bubbles up zum ActionDispatcher, um den Kontext zu erhalten.
    """
    def __init__(self, candidates: list[dict[str, Any]], query_words: list[str]) -> None:
        self.candidates: list[dict[str, Any]] = candidates
        self.query_words: list[str] = query_words 


class Resolver:
    """
    Hilfsklasse zum Auflösen von Text zu Spielobjekten.
    Zentralisiert die Suchlogik und Disambiguierung.
    Includes Performance-Optimizations (Lazy Loading).
    """

    @staticmethod
    def clean_args(args: list[str]) -> list[str]:
        ignore = [
            "in", "im", "ins", "an", "am", "ans", "auf", "aufs",
            "unter", "unters", "unterm", "hinter", "hinters", "hinterm",
            "neben", "über", "ueber", "vor", "vorm", "durch",
            "mit", "bei", "zu", "zum", "zur", "nach", "von", "vom",
            "den", "die", "das", "dem", "der", "einen", "eine", "ein",
        ]
        return [w for w in args if w.lower() not in ignore]

    @staticmethod
    def normalize_term(text: str) -> str:
        cleaned = text.lower().replace(".", "").replace("-", " ").replace("_", " ")
        for src, dst in (
            ("ä", "ae"),
            ("ö", "oe"),
            ("ü", "ue"),
            ("ß", "ss"),
            ("é", "e"),
            ("è", "e"),
            ("ê", "e"),
            ("à", "a"),
            ("ô", "o"),
        ):
            cleaned = cleaned.replace(src, dst)
        return " ".join(cleaned.split())

    @staticmethod
    def _collect_candidates(
        game: GameState,
        location_filter: str | None,
        *,
        respect_darkness: bool = True,
    ) -> list[dict[str, Any]]:
        """Sammelt Kandidaten basierend auf dem Filter."""
        candidates: list[dict[str, Any]] = []
        is_dark = respect_darkness and game.is_room_dark(game.location)
        
        # Hilfsfunktion für Container-Inhalt
        visited_containers: set[str | None] = set()

        def add_contents_of(
            container_list: list[ObjectData],
            check_open: bool = True,
            only_visible_in_dark: bool = False,
        ) -> None:
            for obj in container_list:
                if obj.get('linked_exit'):
                    continue
                if obj.get('type') in [TYPE_CONTAINER, TYPE_SURFACE]:
                    obj_id = obj.get(ATTR_ID)
                    if obj_id in visited_containers:
                        continue
                    visited_containers.add(obj_id)
                    if not check_open or obj.get('type') == TYPE_SURFACE or obj.get('is_open', True):
                        contents = [o for o in game.objects.values() if o['location'] == obj[ATTR_ID]]
                        if only_visible_in_dark:
                            candidates.extend(o for o in contents if o.get('visible_in_dark'))
                        else:
                            candidates.extend(contents)
                        add_contents_of(contents, check_open, only_visible_in_dark=only_visible_in_dark)

        # Basis-Listen (Listen-Comprehensions sind in Python sehr schnell)
        room_objs = [o for o in game.objects.values() if o['location'] == game.location]
        for door in get_connecting_doors(game, game.location):
            if door not in room_objs:
                room_objs.append(door)
        for portal in get_connecting_portals(game, game.location):
            if portal not in room_objs:
                room_objs.append(portal)
        visible_room_objs = (
            [
                o
                for o in room_objs
                if game.connections.is_object_visible_in_dark(o, game.location)
            ]
            if is_dark
            else room_objs
        )
        inv_objs = [o for o in game.objects.values() if o['location'] == LOC_INVENTORY]
        room_npcs = [] if is_dark else [n for n in game.npcs if n['location'] == game.location]

        if location_filter == FILTER_ROOM:
            candidates.extend(visible_room_objs)
            candidates.extend(room_npcs)
            add_contents_of(room_objs, check_open=True, only_visible_in_dark=is_dark)
            
        elif location_filter == FILTER_INVENTORY:
            candidates.extend(inv_objs)
            add_contents_of(inv_objs, check_open=True)
            
        elif location_filter == FILTER_RECURSIVE:
            candidates.extend(visible_room_objs)
            candidates.extend(room_npcs)
            add_contents_of(room_objs, check_open=True, only_visible_in_dark=is_dark)
            candidates.extend(inv_objs)
            add_contents_of(inv_objs, check_open=True)
            
        else:
            candidates.extend(visible_room_objs)
            candidates.extend(inv_objs)
            candidates.extend(room_npcs)
            
        return candidates

    @staticmethod
    def resolve_target(
        game: GameState,
        search_words: list[str],
        location_filter: str | None = None,
        verb: str = 'unknown',
        *,
        respect_darkness: bool = True,
    ) -> dict[str, Any] | None:
        if not search_words:
            return None

        effective_words = Resolver.clean_args(search_words) or search_words

        # 1. Schneller Pfad: Lokale Suche OHNE Autokorrektur
        raw_query = Resolver.normalize_term(" ".join(search_words))
        search_query = Resolver.normalize_term(" ".join(effective_words))
        candidates = Resolver._collect_candidates(
            game, location_filter, respect_darkness=respect_darkness
        )
        
        exact_matches: list[dict[str, Any]] = []
        substring_matches: list[dict[str, Any]] = []
        
        # 1a. Exakter Match oder Substring Match (Lokal)
        for cand in candidates:
            cand_name = Resolver.normalize_term(cand[ATTR_NAME])
            cand_aliases = [Resolver.normalize_term(a) for a in cand.get(ATTR_ALIASES, [])]
            
            # Priorität: Exakter Match (mit oder ohne Stoppwörter wie 'an'/'der')
            if (
                raw_query == cand_name
                or raw_query in cand_aliases
                or search_query == cand_name
                or search_query in cand_aliases
            ):
                if cand not in exact_matches: exact_matches.append(cand)
            # Sekundär: Substring Match (erst ab 3 Zeichen, damit Partikeln wie 'um' nicht falsch matchen)
            elif len(search_query) >= 3 and (
                search_query in cand_name or any(search_query in a for a in cand_aliases)
            ):
                if cand not in substring_matches: substring_matches.append(cand)
        
        matches = exact_matches or substring_matches
        if matches:
            if len(matches) == 1: return matches[0]
            raise AmbiguityError(matches, search_words)

        # 2. Langsamer Pfad: Autokorrektur & lokale Begriffe zuerst, dann globale Suche
        local_terms: set[str] = set()
        for cand in candidates:
            local_terms.add(Resolver.normalize_term(cand[ATTR_NAME]))
            for a in cand.get(ATTR_ALIASES, []):
                local_terms.add(Resolver.normalize_term(a))

        known_terms: set[str] = set(local_terms)
        for obj in game.objects.values():
            known_terms.add(Resolver.normalize_term(obj[ATTR_NAME]))
            for a in obj.get(ATTR_ALIASES, []):
                known_terms.add(Resolver.normalize_term(a))
        for npc in game.npcs:
            known_terms.add(Resolver.normalize_term(npc[ATTR_NAME]))
            for a in npc.get(ATTR_ALIASES, []):
                known_terms.add(Resolver.normalize_term(a))

        corrected_query: str | None = None
        fuzzy_matches = difflib.get_close_matches(
            search_query, sorted(local_terms), n=1, cutoff=0.7
        )

        if fuzzy_matches:
            corrected_query = fuzzy_matches[0]
            fuzzy_exact: list[dict[str, Any]] = []
            fuzzy_sub: list[dict[str, Any]] = []
            for cand in candidates:
                cand_name = Resolver.normalize_term(cand[ATTR_NAME])
                cand_aliases = [Resolver.normalize_term(a) for a in cand.get(ATTR_ALIASES, [])]
                if corrected_query == cand_name or corrected_query in cand_aliases:
                    if cand not in fuzzy_exact:
                        fuzzy_exact.append(cand)
                elif corrected_query in cand_name or any(corrected_query in a for a in cand_aliases):
                    if cand not in fuzzy_sub:
                        fuzzy_sub.append(cand)
            matches = fuzzy_exact or fuzzy_sub
        elif search_query in known_terms:
            corrected_query = search_query
        
        # 3. Ergebnis Auswertung
        if len(matches) == 0:
            if (
                respect_darkness
                and location_filter != FILTER_INVENTORY
                and game.is_room_dark(game.location)
            ):
                raise ResolutionError(Texts.ACTION_TOO_DARK)
            error_msg = Texts.RESOLVE_NOT_HERE.format(query=search_query)
            if not corrected_query:
                # Es gab nicht mal einen ähnlichen Begriff im ganzen Spiel
                error_msg = Texts.RESOLVE_UNKNOWN.format(query=search_query)
            elif location_filter == FILTER_INVENTORY:
                error_msg = Texts.RESOLVE_NOT_IN_INV.format(query=corrected_query)
            else:
                # Begriff existiert im Spiel, ist aber nicht hier
                error_msg = Texts.RESOLVE_NOT_HERE.format(query=corrected_query)

            raise ResolutionError(error_msg)
        
        if len(matches) == 1: 
            return matches[0]
        
        raise AmbiguityError(matches, search_words)


    @staticmethod
    def find_mentioned_npc(game: GameState, words: list[str]) -> NPCData | None:
        """Spezifische NPC Suche für Dialoge."""
        cleaned = Resolver.clean_args(words) or words
        query = Resolver.normalize_term(" ".join(cleaned))
        if not query:
            return None
        local_npcs = [n for n in game.npcs if n["location"] == game.location]
        remote_npcs = [
            n for n in game.npcs if n.get("remote_comms", False) and n not in local_npcs
        ]
        searchable_npcs = local_npcs + remote_npcs

        # 1. Exakter Name/Alias zuerst, dann Substring
        for npc in searchable_npcs:
            n_name = Resolver.normalize_term(npc[ATTR_NAME])
            n_aliases = [Resolver.normalize_term(a) for a in npc.get(ATTR_ALIASES, [])]
            if query == n_name or query in n_aliases:
                return npc

        for npc in searchable_npcs:
            n_name = Resolver.normalize_term(npc[ATTR_NAME])
            n_aliases = [Resolver.normalize_term(a) for a in npc.get(ATTR_ALIASES, [])]
            if query in n_name or any(query in alias for alias in n_aliases):
                return npc

        # 2. Fuzzy Suche
        npc_map: dict[str, NPCData] = {}
        for npc in searchable_npcs:
            npc_map[Resolver.normalize_term(npc[ATTR_NAME])] = npc
            for a in npc.get(ATTR_ALIASES, []):
                npc_map[Resolver.normalize_term(a)] = npc
            
        matches = difflib.get_close_matches(query, list(npc_map.keys()), n=1, cutoff=0.7)
        if matches:
            return npc_map[matches[0]]
            
        return None
