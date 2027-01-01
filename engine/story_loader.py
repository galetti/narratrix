from __future__ import annotations

import copy
import importlib
import importlib.util
import json
import logging
import os
from pathlib import Path
from typing import Any

from engine.archetypes import merge_archetype_registries
from engine.schema import (
    ConfigurationError,
    ModuleConfigData,
    VocabularyData,
    validate_game_config,
)
from engine.strings import Texts

logger = logging.getLogger(__name__)
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
DEFAULT_MODULES_DIR: Path = PROJECT_ROOT / "data" / "modules"


def _empty_common_config() -> dict[str, Any]:
    return {
        "archetypes": {},
        "rooms": {},
        "objects": {},
        "npcs": [],
        "matrix": [],
        "events": [],
        "combinations": [],
        "relationships": [],
        "passive_effects": [],
        "clocks": {},
        "quests": {},
        "narrative_trees": {},
        "snippets": {},
        "dsl": [],
        "dsl_files": [],
        "narrative_trees_dsl": [],
    }


class StoryLoader:
    """Load and merge module-scoped common and chapter content into one validated config."""

    @staticmethod
    def discover_modules(modules_dir: Path | None = None) -> dict[str, ModuleConfigData]:
        """Discover all game modules under data/modules/<id>/module.py."""

        target_dir = modules_dir or DEFAULT_MODULES_DIR
        if not target_dir.is_dir():
            return {}

        discovered: dict[str, ModuleConfigData] = {}
        is_default_dir = target_dir.resolve() == DEFAULT_MODULES_DIR.resolve()
        for entry in sorted(target_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_dir() or entry.name.startswith((".", "_")):
                continue
            manifest_path = entry / "module.py"
            if not manifest_path.is_file():
                continue
            try:
                if is_default_dir:
                    mod = importlib.import_module(f"data.modules.{entry.name}.module")
                    mod = importlib.reload(mod)
                else:
                    spec = importlib.util.spec_from_file_location(
                        f"_narratrix_module_{entry.name}", manifest_path
                    )
                    if spec is None or spec.loader is None:
                        continue
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                raw_cfg = getattr(mod, "MODULE_CONFIG", getattr(mod, "MODULE_META", None))
                if not isinstance(raw_cfg, dict):
                    continue
                cfg: ModuleConfigData = copy.deepcopy(raw_cfg)  # type: ignore[assignment]
                mod_id = str(cfg.get("id") or entry.name)
                cfg["id"] = mod_id
                if isinstance(cfg.get("start_chapter"), str) and cfg["start_chapter"]:
                    discovered[mod_id] = cfg
            except (ImportError, OSError, AttributeError, TypeError, ValueError) as exc:
                logger.warning(Texts.LOG_LOADER_MODULE_FAILED, entry.name, exc)
        return discovered

    @staticmethod
    def get_module(
        module_id: str, modules_dir: Path | None = None
    ) -> ModuleConfigData | None:
        return StoryLoader.discover_modules(modules_dir).get(module_id)

    @staticmethod
    def get_default_module_id(
        preferred: str | None = None, modules_dir: Path | None = None
    ) -> str:
        modules = StoryLoader.discover_modules(modules_dir)
        if isinstance(preferred, str) and preferred.strip():
            pref = preferred.strip()
            if not modules or pref in modules:
                return pref
        return next(iter(modules), "")

    @staticmethod
    def resolve_start_chapter(
        module_or_chapter: str, modules_dir: Path | None = None
    ) -> str:
        modules = StoryLoader.discover_modules(modules_dir)
        if module_or_chapter in modules:
            return str(modules[module_or_chapter]["start_chapter"])
        return module_or_chapter

    @staticmethod
    def _infer_module_meta(chapter_source: str) -> ModuleConfigData | None:
        if chapter_source.startswith("data.modules."):
            parts = chapter_source.split(".")
            if len(parts) >= 3:
                return StoryLoader.get_module(parts[2])
        try:
            resolved = Path(chapter_source).resolve()
            parts = resolved.parts
            for idx, part in enumerate(parts):
                if part == "modules" and idx > 0 and parts[idx - 1] == "data" and idx + 1 < len(parts):
                    return StoryLoader.get_module(parts[idx + 1])
        except OSError:
            pass
        return None

    @staticmethod
    def _load_common_config(
        common_source: str | None = None, *, raise_on_error: bool = False
    ) -> dict[str, Any]:
        if not common_source:
            return _empty_common_config()
        try:
            module = importlib.import_module(common_source)
            module = importlib.reload(module)
            data = copy.deepcopy(module.COMMON_CONFIG)
            mod_file = getattr(module, "__file__", None)
            if mod_file:
                StoryLoader._resolve_dsl_files(data, Path(mod_file).resolve().parent)
            return data
        except ImportError as exc:
            if raise_on_error:
                raise
            logger.warning(Texts.LOG_LOADER_COMMON_MISSING, common_source, exc)
            return _empty_common_config()

    @staticmethod
    def _resolve_dsl_files(data: dict[str, Any], base_dir: Path) -> None:
        raw_files = data.get("dsl_files")
        if not isinstance(raw_files, list):
            return
        resolved: list[str] = []
        for entry in raw_files:
            if isinstance(entry, str) and entry.strip():
                cand = Path(entry)
                if not cand.is_absolute() and (base_dir / cand).is_file():
                    resolved.append(str((base_dir / cand).resolve()))
                else:
                    resolved.append(entry)
            else:
                resolved.append(entry)
        data["dsl_files"] = resolved

    @staticmethod
    def _load_chapter_data(chapter_source: str) -> tuple[dict[str, Any], str]:
        if chapter_source.lower().endswith(".json") or (
            os.path.isfile(chapter_source) and not chapter_source.lower().endswith(".py")
        ):
            with open(chapter_source, encoding="utf-8") as handle:
                data = json.load(handle)
            module_id = os.path.abspath(chapter_source)
            StoryLoader._resolve_dsl_files(data, Path(module_id).resolve().parent)
            return data, module_id

        module = importlib.import_module(chapter_source)
        module = importlib.reload(module)
        data = copy.deepcopy(module.CHAPTER_CONFIG)
        mod_file = getattr(module, "__file__", None)
        if mod_file:
            StoryLoader._resolve_dsl_files(data, Path(mod_file).resolve().parent)
        return data, chapter_source

    @staticmethod
    def _merge_by_id(base: list[dict[str, Any]], overlay: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Merge entity lists; chapter entries replace common entries by ID."""

        merged: list[dict[str, Any]] = []
        positions: dict[str, int] = {}
        base_seen: set[str] = set()
        for entry in copy.deepcopy(base):
            if not isinstance(entry, dict):
                raise ConfigurationError(
                    Texts.ERR_LOADER_ENTRY_NOT_DICT.format(layer="Common")
                )
            entry_id = entry.get("id")
            if isinstance(entry_id, str) and entry_id:
                if entry_id in base_seen:
                    raise ConfigurationError(
                        Texts.ERR_LOADER_DUPLICATE_ID.format(
                            entry_id=entry_id, layer="Common"
                        )
                    )
                base_seen.add(entry_id)
                positions[entry_id] = len(merged)
            merged.append(entry)

        overlay_seen: set[str] = set()
        for entry in copy.deepcopy(overlay):
            if not isinstance(entry, dict):
                raise ConfigurationError(
                    Texts.ERR_LOADER_ENTRY_NOT_DICT.format(layer="Kapitel")
                )
            entry_id = entry.get("id")
            if isinstance(entry_id, str) and entry_id:
                if entry_id in overlay_seen:
                    raise ConfigurationError(
                        Texts.ERR_LOADER_DUPLICATE_ID.format(
                            entry_id=entry_id, layer="Kapitel"
                        )
                    )
                overlay_seen.add(entry_id)
                if entry_id in positions:
                    merged[positions[entry_id]] = entry
                    continue
                positions[entry_id] = len(merged)
            merged.append(entry)
        return merged

    @staticmethod
    def _merge_relationships(
        base: list[dict[str, Any]], overlay: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Merge relationship declarations by (source, target); chapter replaces common."""
        merged: list[dict[str, Any]] = []
        positions: dict[tuple[str, str], int] = {}
        base_seen: set[tuple[str, str]] = set()
        for entry in copy.deepcopy(base):
            if not isinstance(entry, dict):
                merged.append(entry)
                continue
            src = entry.get("source")
            tgt = entry.get("target", "player")
            key = (str(src), str(tgt)) if isinstance(src, str) and isinstance(tgt, str) else None
            if key:
                if key in base_seen:
                    raise ConfigurationError(
                        Texts.ERR_LOADER_DUPLICATE_REL.format(
                            source=key[0], target=key[1], layer="Common"
                        )
                    )
                base_seen.add(key)
                positions[key] = len(merged)
            merged.append(entry)

        overlay_seen: set[tuple[str, str]] = set()
        for entry in copy.deepcopy(overlay):
            if not isinstance(entry, dict):
                merged.append(entry)
                continue
            src = entry.get("source")
            tgt = entry.get("target", "player")
            key = (str(src), str(tgt)) if isinstance(src, str) and isinstance(tgt, str) else None
            if key:
                if key in overlay_seen:
                    raise ConfigurationError(
                        Texts.ERR_LOADER_DUPLICATE_REL.format(
                            source=key[0], target=key[1], layer="Kapitel"
                        )
                    )
                overlay_seen.add(key)
                if key in positions:
                    merged[positions[key]] = entry
                    continue
                positions[key] = len(merged)
            merged.append(entry)
        return merged

    @staticmethod
    def load_chapter(
        chapter_source: str, raise_on_error: bool = False
    ) -> dict[str, Any] | None:
        try:
            chapter_data, module_id = StoryLoader._load_chapter_data(chapter_source)
            parent_module = StoryLoader._infer_module_meta(chapter_source)

            if "common_module" in chapter_data:
                common_source = chapter_data.get("common_module")
            elif parent_module is not None:
                common_source = parent_module.get("common_module")
            else:
                common_source = None

            common_data = StoryLoader._load_common_config(
                common_source, raise_on_error=raise_on_error
            )

            rooms = copy.deepcopy(common_data.get("rooms", {}))
            rooms.update(copy.deepcopy(chapter_data.get("rooms", {})))

            objects = copy.deepcopy(common_data.get("objects", {}))
            objects.update(copy.deepcopy(chapter_data.get("objects", {})))

            combinations = copy.deepcopy(common_data.get("combinations", []))
            combinations.extend(copy.deepcopy(chapter_data.get("combinations", [])))

            common_matrix = common_data.get("narrative_matrix", common_data.get("matrix", []))
            chapter_matrix = chapter_data.get("narrative_matrix", chapter_data.get("matrix", []))
            common_events = common_data.get("events", [])
            common_event_ids = sorted(
                {
                    str(ev["id"])
                    for ev in list(common_matrix) + list(common_events)
                    if isinstance(ev, dict) and isinstance(ev.get("id"), str) and ev["id"]
                }
            )
            matrix = StoryLoader._merge_by_id(common_matrix, chapter_matrix)
            events = StoryLoader._merge_by_id(
                common_events, chapter_data.get("events", [])
            )
            event_ids_in_events = {ev.get("id") for ev in events if ev.get("id")}
            matrix = [ev for ev in matrix if ev.get("id") not in event_ids_in_events]
            npcs = StoryLoader._merge_by_id(
                common_data.get("npcs", []), chapter_data.get("npcs", [])
            )
            relationships = StoryLoader._merge_relationships(
                common_data.get("relationships", []),
                chapter_data.get("relationships", []),
            )
            passive_effects = StoryLoader._merge_by_id(
                common_data.get("passive_effects", []),
                chapter_data.get("passive_effects", []),
            )
            excluded_npc_ids = {
                str(nid)
                for nid in list(common_data.get("exclude_npcs", []))
                + list(chapter_data.get("exclude_npcs", []))
                if isinstance(nid, str) and nid
            }
            if excluded_npc_ids:
                npcs = [npc for npc in npcs if npc.get("id") not in excluded_npc_ids]

            quests = copy.deepcopy(common_data.get("quests", {}))
            quests.update(copy.deepcopy(chapter_data.get("quests", {})))

            archetypes = merge_archetype_registries(
                common_data.get("archetypes"),
                chapter_data.get("archetypes"),
            )

            clocks = copy.deepcopy(common_data.get("clocks", {}))
            clocks.update(copy.deepcopy(chapter_data.get("clocks", {})))

            narrative_trees = copy.deepcopy(common_data.get("narrative_trees", {}))
            narrative_trees.update(copy.deepcopy(chapter_data.get("narrative_trees", {})))

            snippets = copy.deepcopy(common_data.get("snippets", {}))
            if isinstance(chapter_data.get("snippets"), dict):
                snippets.update(copy.deepcopy(chapter_data["snippets"]))

            def _collect_str_list(val: Any) -> list[str]:
                if isinstance(val, str):
                    return [val]
                if isinstance(val, list):
                    return list(val)
                return []

            dsl_blocks = _collect_str_list(common_data.get("dsl")) + _collect_str_list(
                chapter_data.get("dsl")
            )
            dsl_files = _collect_str_list(common_data.get("dsl_files")) + _collect_str_list(
                chapter_data.get("dsl_files")
            )
            trees_dsl_blocks = _collect_str_list(
                common_data.get("narrative_trees_dsl")
            ) + _collect_str_list(chapter_data.get("narrative_trees_dsl"))

            meta = copy.deepcopy(chapter_data.get("meta", {}))
            meta["module"] = module_id
            StoryLoader._process_links(chapter_data.get("links", []), rooms)

            theme_spec = (
                chapter_data.get("theme")
                or meta.get("theme")
                or (parent_module.get("theme") if parent_module else None)
                or "default"
            )
            asset_dir = (
                chapter_data.get("asset_dir")
                or (parent_module.get("asset_dir") if parent_module else None)
            )
            raw_minimap = (
                chapter_data.get("minimap")
                if "minimap" in chapter_data
                else (parent_module.get("minimap") if parent_module else False)
            )
            if isinstance(raw_minimap, dict):
                minimap_cfg: dict[str, Any] = {
                    "enabled": bool(raw_minimap.get("enabled", True)),
                    "position": str(raw_minimap.get("position", "left_of_graphic")),
                }
            else:
                minimap_cfg = {
                    "enabled": bool(raw_minimap),
                    "position": "left_of_graphic",
                }

            raw_ui_mode = (
                chapter_data.get("ui_mode")
                if "ui_mode" in chapter_data
                else (parent_module.get("ui_mode") if parent_module else None)
            )

            vocabulary = StoryLoader._get_default_vocabulary()
            chapter_vocab = chapter_data.get("vocabulary")
            if isinstance(chapter_vocab, dict):
                for section, entries in chapter_vocab.items():
                    if isinstance(entries, dict) and isinstance(vocabulary.get(section), dict):
                        vocabulary[section].update(copy.deepcopy(entries))  # type: ignore[literal-required]
                    elif isinstance(entries, list) and isinstance(vocabulary.get(section), list):
                        existing = set(vocabulary[section])  # type: ignore[literal-required]
                        vocabulary[section] = list(vocabulary[section]) + [  # type: ignore[literal-required]
                            item for item in entries if item not in existing
                        ]

            merged_settings: dict[str, Any] = {}
            if parent_module and isinstance(parent_module.get("settings"), dict):
                merged_settings.update(copy.deepcopy(parent_module["settings"]))
            if isinstance(common_data.get("settings"), dict):
                merged_settings.update(copy.deepcopy(common_data["settings"]))
            if isinstance(chapter_data.get("settings"), dict):
                merged_settings.update(copy.deepcopy(chapter_data["settings"]))

            merged_notes: dict[str, str] = {}
            if parent_module and isinstance(parent_module.get("knowledge_notes"), dict):
                merged_notes.update(copy.deepcopy(parent_module["knowledge_notes"]))
            if isinstance(common_data.get("knowledge_notes"), dict):
                merged_notes.update(copy.deepcopy(common_data["knowledge_notes"]))
            if isinstance(chapter_data.get("knowledge_notes"), dict):
                merged_notes.update(copy.deepcopy(chapter_data["knowledge_notes"]))

            full_config = {
                "meta": meta,
                "settings": merged_settings,
                "knowledge_notes": merged_notes,
                "theme": copy.deepcopy(theme_spec),
                "common_module": common_source,
                "asset_dir": asset_dir,
                "module_id": parent_module.get("id") if parent_module else None,
                "minimap": minimap_cfg,
                "language": str(
                    chapter_data.get("language")
                    or chapter_data.get("settings", {}).get("language")
                    or meta.get("language")
                    or "de"
                ),
                "vocabulary": vocabulary,
                "archetypes": archetypes,
                "rooms": rooms,
                "objects": objects,
                "combinations": combinations,
                "narrative_matrix": matrix,
                "events": events,
                "common_event_ids": common_event_ids,
                "npcs": npcs,
                "relationships": relationships,
                "passive_effects": passive_effects,
                "clocks": clocks,
                "quests": quests,
                "narrative_trees": narrative_trees,
                "snippets": snippets,
            }
            if dsl_blocks:
                full_config["dsl"] = dsl_blocks
            if dsl_files:
                full_config["dsl_files"] = dsl_files
            if trees_dsl_blocks:
                full_config["narrative_trees_dsl"] = trees_dsl_blocks
            if raw_ui_mode is not None:
                full_config["ui_mode"] = raw_ui_mode
            return validate_game_config(full_config)

        except (
            ImportError,
            OSError,
            json.JSONDecodeError,
            AttributeError,
            TypeError,
            ValueError,
            ConfigurationError,
        ) as exc:
            logger.error(Texts.LOG_LOADER_CHAPTER_INVALID, chapter_source, exc)
            if raise_on_error:
                raise
            return None

    @staticmethod
    def _process_links(links: list[dict[str, Any]], rooms: dict[str, dict[str, Any]]) -> None:
        for link in links:
            from_id = link.get("from_common")
            direction = link.get("dir")
            to_tag = link.get("to_chapter_tag")
            if not (from_id and direction and to_tag):
                continue

            target_room_id = next(
                (room_id for room_id, room in rooms.items() if to_tag in room.get("tags", [])),
                None,
            )
            if not target_room_id or from_id not in rooms:
                raise ConfigurationError(
                    Texts.ERR_LOADER_LINK_UNRESOLVED.format(
                        room_id=from_id, direction=direction, tag=to_tag
                    )
                )

            rooms[from_id].setdefault("exits", {})[direction] = target_room_id
            reverse_direction = link.get("reverse_dir")
            if reverse_direction:
                rooms[target_room_id].setdefault("exits", {})[reverse_direction] = from_id

    @staticmethod
    def _get_default_vocabulary() -> VocabularyData:
        return {
            "verbs": {
                "inventory": ["i", "inv", "tasche", "rucksack", "ausrüstung", "inventar"],
                "look": ["schau", "l", "x", "untersuche", "betrachte", "scan", "status", "ansehen", "blicke"],
                "peek": ["spähe", "spaehe", "spähen", "spaehen", "luge", "lugen", "peek"],
                "read": ["lies", "lese", "lesen", "read"],
                "move": ["gehe", "go", "lauf", "schwebe", "wandere", "steig", "bewege", "betrete", "betreten", "verlasse", "verlassen"],
                "take": ["nimm", "greif", "einstecken", "sammle", "aufheben", "nehmen", "fange", "fangen", "auffangen", "einfangen", "catch", "capture", "ziehe", "ziehen", "pull", "hebe", "heben"],
                "drop": ["drop", "fallenlassen", "abwerfen", "hinlegen", "ablegen", "entferne", "lass"],
                "put": ["put", "legen", "lege", "stecken", "tun", "platziere", "stell", "packe", "stellen", "stelle"],
                "throw": ["wirf", "werfe", "werfen", "schiebe", "schieben", "throw", "push", "pass"],
                "weigh": ["wiege", "wiegen", "abwiegen", "abwägen", "wiegt", "weigh", "heft"],
                "give": ["gib", "geben", "reich", "reiche", "schenke", "give", "versorge"],
                "show": ["zeige", "zeig", "zeigen", "show", "präsentiere", "praesentiere"],
                "use": ["benutze", "opfere", "anwenden", "kombiniere", "fülle", "injiziere", "nutze"],
                "play": ["spiel", "spiele", "spielen", "play", "klimpere", "klimpern", "musiziere", "musizieren"],
                "talk": ["rede", "sprich", "frag", "befrage", "kommuniziere", "funk", "sagen"],
                "order": ["befiehl", "befehlen", "order", "kommandiere", "kommandieren", "anweisen"],
                "open": ["öffne", "oeffne", "öffnen", "aufmachen", "aufschließen", "aufschliessen", "entsperren", "unlock", "open"],
                "close": ["schließe", "zumachen", "schliess", "close"],
                "turn_on": [
                    "einschalten", "anschalten", "anmachen", "anzünden", "anzuenden",
                    "entzünden", "entzuenden", "zünde", "zuende", "aktiviere", "aktivieren",
                    "light", "ignite", "activate",
                ],
                "turn_off": [
                    "ausschalten", "abschalten", "ausmachen", "lösche", "loesche",
                    "löschen", "loeschen", "puste", "pusten", "auspusten",
                    "deaktiviere", "deaktivieren", "extinguish", "douse", "deactivate",
                ],
                "switch": [
                    "schalte", "schalten", "knipse", "knipsen", "umschalten",
                    "toggle", "turn",
                ],
                "back": ["zurück", "zurueck", "retreat", "umkehren"],
                "break": ["brich", "zerstöre", "eintreten", "force", "zerschlage"],
                "fix": ["repariere", "reinige", "patch", "löte", "fix", "flicken", "verbinde"],
                "wait": ["warte", "bete", "z", "ruhen"],
                "save": ["speichern", "sichern", "save"],
                "load": ["laden", "load"],
                "oracle": ["orakel", "vorhersage", "vision", "prognose", "sehe", "log"],
                "map": ["map", "karte", "plan", "radar"],
                "hack": ["hack", "hacken", "system", "override"],
                "help": ["hilfe", "help", "h", "?", "commands", "befehle"],
                "hide": ["verstecke", "hide", "krieche", "duck"],
                "listen": ["lausche", "lauschen", "horche", "horchen", "listen", "höre", "hören", "belausche", "belauschen"],
                "journal": ["journal", "logbuch", "aufgaben", "quests", "ziele", "j"],
                "notes": ["notizen", "notizbuch", "hinweise", "spuren", "notes", "clues"],
                "climb": ["klettere", "climb", "steige", "erklimme"],
                "stand": ["aufstehen", "stehe", "steh", "stand"],
            },
            "directions": {
                "north": ["n", "nord", "norden"],
                "south": ["s", "süd", "süden"],
                "east": ["e", "o", "ost", "osten"],
                "west": ["w", "west", "westen"],
                "up": ["u", "up", "oben", "rauf", "hoch"],
                "down": ["d", "down", "unten", "runter"],
                "northeast": ["ne", "no", "nordost", "nordosten"],
                "northwest": ["nw", "nordwest", "nordwesten"],
                "southeast": ["se", "so", "südost", "südosten"],
                "southwest": ["sw", "südwest", "südwesten"],
                "out": ["raus", "draußen", "hinaus", "heraus", "herauskommen", "rauskommen", "ausgang", "out"],
            },
            "skip_words": [
                "der",
                "die",
                "das",
                "dem",
                "den",
                "ein",
                "eine",
                "einen",
                "mit",
                "zum",
                "zur",
                "im",
                "am",
                "auf",
                "in",
                "aus",
            ],
            "system_commands": {
                "cancel": ["stop", "stopp", "abbrechen", "abbruch", "cancel", "vergiss es", "nein"],
            },
        }
