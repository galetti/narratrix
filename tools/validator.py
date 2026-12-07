from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.analysis import (
    simulate_timeline,
    validate_quest_state_graph,
    validate_schedules,
)
from engine.schema import ConfigurationError, validate_game_config
from engine.story_loader import StoryLoader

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
    except (ConfigurationError, ImportError, OSError, ValueError) as exc:
        print(f"❌ DATENFEHLER: {exc}")
        return 1

    graph_errors = validate_quest_state_graph(config)
    if graph_errors:
        for err in graph_errors:
            print(f"❌ QUEST-GRAPH: {err}")
        return 1

    schedule_errors = validate_schedules(config)
    if schedule_errors:
        for err in schedule_errors:
            print(f"❌ ZEITPLAN: {err}")
        return 1

    valid_placeholders = set(config["objects"]) | set(config["rooms"])
    for room_id, room in config["rooms"].items():
        for placeholder in re.findall(r"\{(\w+)\}", room.get("desc", "")):
            if placeholder not in valid_placeholders:
                print(
                    f"❌ DATENFEHLER: Raum '{room_id}': Unbekannter Platzhalter '{{{placeholder}}}'."
                )
                return 1

    warnings: list[str] = []
    asset_dir = _resolve_asset_dir(config)
    for room_id, room in config["rooms"].items():
        image_id = room.get("img")
        if image_id and not any(
            (asset_dir / f"{image_id}{extension}").exists()
            for extension in (".png", ".jpg", ".jpeg")
        ):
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
            if not any(
                (asset_dir / f"{image_id}{extension}").exists()
                for extension in (".png", ".jpg", ".jpeg")
            ):
                warnings.append(f"NPC '{npc['id']}': Bild '{image_id}' fehlt.")

    meta = config["meta"]
    print(
        f"✅ {meta.get('name', chapter_source)}: "
        f"{len(config['rooms'])} Räume, {len(config['objects'])} Objekte, "
        f"{len(config['npcs'])} NPCs, "
        f"{len(config['narrative_matrix']) + len(config['events'])} Events, "
        f"{len(config['combinations'])} Rezepte."
    )
    for warning in warnings:
        print(f"⚠️  {warning}")
    return 0


def validate_all_modules() -> int:
    modules = StoryLoader.discover_modules()
    if not modules:
        print("❌ Keine Spielmodule unter data/modules/ gefunden.")
        return 1

    exit_code = 0
    for mod_id, mod_cfg in modules.items():
        chapters = list(mod_cfg.get("chapters") or [mod_cfg["start_chapter"]])
        print(f"=== Modul '{mod_id}' ({mod_cfg.get('title', mod_id)}) ===")
        for chapter in chapters:
            if validate_integrity(chapter) != 0:
                exit_code = 1
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Narratrix Kapitel- und Modul-Validator")
    parser.add_argument("source", nargs="?", help="Kapitel-Importpfad oder JSON-Datei")
    parser.add_argument("--module", help="Alle Kapitel eines bestimmten Moduls validieren")
    parser.add_argument("--all", action="store_true", help="Alle entdeckten Module validieren")
    parser.add_argument("--timeline", help="24h-Timeline für einen NPC (ID) simulieren")
    parser.add_argument("--minutes", type=int, default=1440, help="Simulationsdauer für --timeline")
    args = parser.parse_args(argv)

    if args.timeline:
        source = args.source or DEFAULT_CHAPTER
        config = StoryLoader.load_chapter(source, raise_on_error=True)
        if config is None:
            return 1
        entries = simulate_timeline(config, minutes=args.minutes, npc_id=args.timeline)
        for row in entries:
            print(
                f"Tag {row['day']} {row['hhmm']} | {row['npc_id']}: {row['location']}"
                f" ({row['activity'] or 'idle'})"
            )
        return 0

    if args.all:
        return validate_all_modules()
    if args.module:
        mod_cfg = StoryLoader.get_module(args.module)
        if not mod_cfg:
            print(f"❌ Unbekanntes Modul: {args.module}")
            return 1
        exit_code = 0
        for chapter in list(mod_cfg.get("chapters") or [mod_cfg["start_chapter"]]):
            if validate_integrity(chapter) != 0:
                exit_code = 1
        return exit_code
    return validate_integrity(args.source or DEFAULT_CHAPTER)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
