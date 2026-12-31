from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.analysis import (
    export_module_chapter_graph_mermaid,
    export_narrative_trees_mermaid,
    validate_module_chapter_graph,
    validate_narrative_trees,
    validate_quest_state_graph,
)
from engine.narrative_dsl import DSLCompileError
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader
from engine.text_template import extract_bare_room_placeholders

DEFAULT_CHAPTER: str = "data.modules.deep_zero.chapters.ep1_deep_zero.config"


def _resolve_asset_dir(config: dict[str, object]) -> Path:
    configured = config.get("asset_dir")
    if isinstance(configured, str) and configured:
        candidate = Path(configured)
        return candidate if candidate.is_absolute() else (PROJECT_ROOT / candidate)
    return PROJECT_ROOT / "data" / "assets" / "images"


def validate_integrity(chapter_source: str = DEFAULT_CHAPTER) -> int:
    print(f"--- Narratrix-Validierung: {chapter_source} ---")
    try:
        config = StoryLoader.load_chapter(chapter_source, raise_on_error=True)
        if config is None:
            raise ConfigurationError("Kapitel konnte nicht geladen werden.")
        validate_game_config(config)
    except (
        ConfigurationError,
        DSLCompileError,
        ImportError,
        OSError,
        ValueError,
        SyntaxError,
        AttributeError,
        TypeError,
    ) as exc:
        print(f"❌ DATENFEHLER: {exc}")
        return 1

    graph_errors = validate_quest_state_graph(config)
    if graph_errors:
        for err in graph_errors:
            print(f"❌ QUEST-GRAPH: {err}")
        return 1

    tree_errors = validate_narrative_trees(config)
    if tree_errors:
        for err in tree_errors:
            print(f"❌ NARRATIVE-TREE: {err}")
        return 1

    valid_placeholders = set(config["objects"]) | set(config["rooms"])
    for room_id, room in config["rooms"].items():
        texts_to_check = [room.get("desc", "")]
        if isinstance(room.get("dark_desc"), str):
            texts_to_check.append(room["dark_desc"])
        for key in ("desc_variants", "desc_addons"):
            for entry in room.get(key, []):
                if isinstance(entry, dict) and isinstance(entry.get("text"), str):
                    texts_to_check.append(entry["text"])
        for text_block in texts_to_check:
            for placeholder in extract_bare_room_placeholders(text_block):
                if placeholder not in valid_placeholders:
                    print(
                        f"❌ DATENFEHLER: Raum '{room_id}': Unbekannter Platzhalter '{{{placeholder}}}'."
                    )
                    return 1

    def _asset_exists(image_id: str) -> bool:
        direct = asset_dir / image_id
        if direct.suffix.lower() in {".png", ".jpg", ".jpeg"} and direct.exists():
            return True
        return any(
            (asset_dir / f"{image_id}{extension}").exists()
            for extension in (".png", ".jpg", ".jpeg")
        )

    warnings: list[str] = []
    asset_dir = _resolve_asset_dir(config)
    for room_id, room in config["rooms"].items():
        room_images: list[str] = []
        if room.get("img"):
            room_images.append(str(room["img"]))
        if room.get("dark_img"):
            room_images.append(str(room["dark_img"]))
        for variant in room.get("img_variants", []):
            if isinstance(variant, dict) and variant.get("img"):
                room_images.append(str(variant["img"]))
        for image_id in room_images:
            if not _asset_exists(image_id):
                warnings.append(f"Raum '{room_id}': Bild '{image_id}' fehlt.")
    for npc in config["npcs"]:
        image_ids: list[str] = []
        if npc.get("img"):
            image_ids.append(npc["img"])
        for state in npc.get("states", {}).values():
            image_id = state.get("visuals", {}).get("img")
            if image_id:
                image_ids.append(image_id)
        for image_id in image_ids:
            if not _asset_exists(image_id):
                warnings.append(f"NPC '{npc['id']}': Bild '{image_id}' fehlt.")

    meta = config["meta"]
    tree_count = len(config.get("narrative_trees", {}))
    tree_suffix = f", {tree_count} Bäume" if tree_count else ""
    print(
        f"✅ {meta.get('name', chapter_source)}: "
        f"{len(config['rooms'])} Räume, {len(config['objects'])} Objekte, "
        f"{len(config['npcs'])} NPCs, "
        f"{len(config['narrative_matrix']) + len(config['events'])} Events, "
        f"{len(config['combinations'])} Rezepte{tree_suffix}."
    )
    for warning in warnings:
        print(f"⚠️  {warning}")
    return 0


def _load_module_chapters(mod_cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    chapters = list(mod_cfg.get("chapters") or [mod_cfg["start_chapter"]])
    loaded: dict[str, dict[str, Any]] = {}
    for chapter in chapters:
        cfg = StoryLoader.load_chapter(chapter, raise_on_error=True)
        if cfg is None:
            raise ConfigurationError(f"Kapitel '{chapter}' konnte nicht geladen werden.")
        loaded[chapter] = cfg
    return loaded


def validate_module(mod_id: str, mod_cfg: dict[str, Any]) -> int:
    chapters = list(mod_cfg.get("chapters") or [mod_cfg["start_chapter"]])
    exit_code = 0
    for chapter in chapters:
        if validate_integrity(chapter) != 0:
            exit_code = 1

    if exit_code == 0:
        try:
            loaded_chapters = _load_module_chapters(mod_cfg)
        except (
            ConfigurationError,
            DSLCompileError,
            ImportError,
            OSError,
            ValueError,
            SyntaxError,
            AttributeError,
            TypeError,
        ) as exc:
            print(f"❌ KAPITEL-GRAPH: {exc}")
            return 1
        graph_errors = validate_module_chapter_graph(mod_cfg["start_chapter"], loaded_chapters)
        if graph_errors:
            for err in graph_errors:
                print(f"❌ KAPITEL-GRAPH: {err}")
            return 1
        print(f"✅ Modul-Kapitelgraph '{mod_id}': {len(loaded_chapters)} Kapitel erreichbar.")
    return exit_code


def validate_all_modules() -> int:
    modules = StoryLoader.discover_modules()
    if not modules:
        print("❌ Keine Spielmodule unter data/modules/ gefunden.")
        return 1

    exit_code = 0
    for mod_id, mod_cfg in modules.items():
        print(f"=== Modul '{mod_id}' ({mod_cfg.get('title', mod_id)}) ===")
        if validate_module(mod_id, mod_cfg) != 0:
            exit_code = 1
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Narratrix Kapitel- und Modul-Validator")
    parser.add_argument("source", nargs="?", help="Kapitel-Importpfad oder JSON-Datei")
    parser.add_argument("--module", help="Alle Kapitel eines bestimmten Moduls validieren")
    parser.add_argument("--all", action="store_true", help="Alle entdeckten Module validieren")
    parser.add_argument(
        "--export-trees",
        action="store_true",
        help="Ereignisbäume des Kapitels als Mermaid-Diagramm ausgeben",
    )
    parser.add_argument(
        "--export-chapters",
        action="store_true",
        help="Kapitelgraph eines Moduls (--module) als Mermaid-Diagramm ausgeben",
    )
    args = parser.parse_args(argv)

    if args.export_chapters:
        if not args.module:
            print("❌ --export-chapters benötigt --module <modul_id>.")
            return 1
        mod_cfg = StoryLoader.get_module(args.module)
        if not mod_cfg:
            print(f"❌ Unbekanntes Modul: {args.module}")
            return 1
        try:
            loaded_chapters = _load_module_chapters(mod_cfg)
        except (
            ConfigurationError,
            DSLCompileError,
            ImportError,
            OSError,
            ValueError,
            SyntaxError,
            AttributeError,
            TypeError,
        ) as exc:
            print(f"❌ Kapitel konnten nicht geladen werden: {exc}")
            return 1
        print(export_module_chapter_graph_mermaid(mod_cfg["start_chapter"], loaded_chapters))
        return 0

    if args.export_trees:
        target = args.source or (
            StoryLoader.resolve_start_chapter(args.module) if args.module else DEFAULT_CHAPTER
        )
        config = StoryLoader.load_chapter(target, raise_on_error=True)
        if config is None:
            print(f"❌ Kapitel '{target}' konnte nicht geladen werden.")
            return 1
        print(export_narrative_trees_mermaid(config))
        return 0

    if args.all:
        return validate_all_modules()
    if args.module:
        mod_cfg = StoryLoader.get_module(args.module)
        if not mod_cfg:
            print(f"❌ Unbekanntes Modul: {args.module}")
            return 1
        return validate_module(args.module, mod_cfg)
    return validate_integrity(args.source or DEFAULT_CHAPTER)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
