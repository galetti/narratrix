from __future__ import annotations

import argparse
import sys

from engine.story_loader import StoryLoader


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Narratrix Engine 6.0")
    parser.add_argument(
        "--module",
        help="Spielmodul-ID aus data/modules/<id>/module.py",
    )
    parser.add_argument(
        "--chapter",
        help="Direkter Kapitel-Importpfad oder JSON-Datei",
    )
    parser.add_argument(
        "--list-modules",
        action="store_true",
        help="Alle verfügbaren Spielmodule auflisten und beenden",
    )
    parser.add_argument(
        "--ui-mode",
        choices=["classic", "cinematic"],
        default=None,
        help="UI-Layout-Modus ('classic' oder 'cinematic')",
    )
    parser.add_argument(
        "--cinematic",
        action="store_true",
        help="Startet im Cinematic-UI-Modus (50%% Text links, 50%% Grafik rechts)",
    )
    parser.add_argument(
        "--no-venv",
        action="store_true",
        help="Überspringt die automatische .venv-Aktivierung/-Erstellung",
    )
    parser.add_argument(
        "--cli",
        "--debug-cli",
        dest="cli",
        action="store_true",
        help="Startet den headless Terminal-Debug-Modus (tools.cli_debug)",
    )
    parser.add_argument(
        "--web",
        dest="web",
        action="store_true",
        help="Startet das Web-Frontend (Standard-Modus; Kompatibilitäts-Flag)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind-Adresse für den Web-Server (Default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="HTTP/WS-Port für den Web-Server (Default: 8765)",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Browser beim Start des Web-Frontends nicht automatisch öffnen",
    )
    parser.add_argument(
        "--llm",
        dest="llm_enabled",
        action="store_true",
        default=None,
        help="LLM-Dialoge für neue Sessions aktivieren",
    )
    parser.add_argument(
        "--no-llm",
        dest="llm_enabled",
        action="store_false",
        help="LLM-Dialoge für neue Sessions deaktivieren",
    )
    parser.add_argument(
        "--llm-model",
        default=None,
        help="Optionales LLM-Modell-Override",
    )
    reserved_flags = {
        "--module",
        "--chapter",
        "--list-modules",
        "--ui-mode",
        "--cinematic",
        "--no-venv",
        "--cli",
        "--debug-cli",
        "--web",
        "--host",
        "--port",
        "--no-open",
        "--llm",
        "--no-llm",
        "--llm-model",
        "--help",
        "-h",
    }
    for mod_id, cfg in StoryLoader.discover_modules().items():
        candidates = [
            f"--{mod_id}",
            f"--{mod_id.replace('_', '-')}",
            f"--{mod_id.replace('_', '')}",
        ]
        flags: list[str] = []
        for flag in candidates:
            if flag not in reserved_flags and flag not in flags:
                flags.append(flag)
                reserved_flags.add(flag)
        if flags:
            parser.add_argument(
                *flags,
                dest="module",
                action="store_const",
                const=mod_id,
                help=f"Modul '{cfg.get('title', mod_id)}' starten",
            )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_cli_args(argv)

    if args.list_modules:
        modules = StoryLoader.discover_modules()
        for mod_id, cfg in modules.items():
            title = str(cfg.get("title") or mod_id)
            start_chapter = str(cfg.get("start_chapter") or "")
            sys.stdout.write(f"{mod_id}: {title} ({start_chapter})\n")
        return

    if args.cli:
        from tools.cli_debug import main as cli_main

        cli_args: list[str] = []
        if args.module:
            cli_args.extend(["--module", str(args.module)])
        if args.chapter:
            cli_args.extend(["--chapter", str(args.chapter)])
        if args.no_venv:
            cli_args.append("--no-venv")
        raise SystemExit(cli_main(cli_args))

    from tools.web_bridge import main as web_main

    ui_mode = "cinematic" if args.cinematic else args.ui_mode
    web_args: list[str] = ["--host", str(args.host), "--port", str(args.port)]
    if args.module:
        web_args.extend(["--module", str(args.module)])
    if args.chapter:
        web_args.extend(["--chapter", str(args.chapter)])
    if ui_mode:
        web_args.extend(["--ui-mode", str(ui_mode)])
    if args.llm_enabled is True:
        web_args.append("--llm")
    elif args.llm_enabled is False:
        web_args.append("--no-llm")
    if args.llm_model:
        web_args.extend(["--llm-model", str(args.llm_model)])
    if args.no_venv:
        web_args.append("--no-venv")
    if not args.no_open:
        web_args.append("--open")
    raise SystemExit(web_main(web_args))


if __name__ == "__main__":
    import launch

    launch.ensure_venv_and_reexec()
    main()
