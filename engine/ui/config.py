from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from engine.strings import Texts

try:
    import pygame
    import pygame.scrap
except ImportError:  # Allow headless imports without pygame installed.
    pygame = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent


def load_system_config(config_path: Path | None = None) -> dict[str, dict[str, Any]]:
    default_conf: dict[str, dict[str, Any]] = {
        "game": {
            "default_module": "deep_zero",
            "title": "Narratrix",
            "language": "de",
        },
        "system": {
            "resolution_width": 1024,
            "resolution_height": 768,
            "parser_mode": "SPACY",
            "show_knowledge_notifications": False,
            "show_quest_hud": False,
            "show_affordances": True,
            "ui_mode": "classic",
            "llm_enabled": False,
            "llm_url": "http://127.0.0.1:11434/v1/chat/completions",
            "llm_model": "gemma4:12b",
            "llm_api_key": "",
            "llm_fallback_url": "",
            "llm_fallback_model": "",
            "llm_fallback_api_key": "",
        },
    }

    target_path = config_path or (PROJECT_ROOT / "data" / "config.json")
    if target_path.exists():
        try:
            with target_path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data.get("game"), dict):
                default_conf["game"].update(data["game"])
            if isinstance(data.get("system"), dict):
                default_conf["system"].update(data["system"])
            logger.info("Config geladen von: %s", target_path)
            return default_conf
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.warning(Texts.LOG_CONFIG_READ_ERROR, target_path, exc)
    else:
        logger.info("Keine Config gefunden unter %s, nutze Defaults.", target_path)

    return default_conf


def copy_to_clipboard(text_dump: str) -> bool:
    """Kopiert Text zuverlässig in die Zwischenablage (Windows clip.exe, macOS pbcopy, Linux Wayland/X11, Pygame)."""
    if not text_dump:
        return True

    # 1. Native Windows-Methode über clip.exe (UTF-16-LE für Umlaute & Unicode)
    if sys.platform == "win32":
        try:
            payload = text_dump.encode("utf-16")
            proc = subprocess.run(
                ["clip"],
                input=payload,
                timeout=2,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if proc.returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

    # 2. Native macOS-Methode über pbcopy
    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["pbcopy"],
                input=text_dump.encode("utf-8"),
                timeout=2,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if proc.returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            pass

    # 3. Native Linux-Tools (Wayland wl-copy, X11 xclip, xsel ohne Pipe-Hang)
    if sys.platform.startswith("linux"):
        payload = text_dump.encode("utf-8")
        commands: list[list[str]] = []
        if os.environ.get("WAYLAND_DISPLAY"):
            commands.append(["wl-copy"])
        commands.extend(
            [["xclip", "-selection", "clipboard"], ["xsel", "-b", "-i"]]
        )
        for cmd in commands:
            try:
                proc = subprocess.run(
                    cmd,
                    input=payload,
                    timeout=1,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
                if proc.returncode == 0:
                    return True
            except (OSError, subprocess.SubprocessError):
                continue

    # 4. Pygame Scrap Fallback
    if pygame is not None:
        try:
            if not pygame.scrap.get_init():
                pygame.scrap.init()
            pygame.scrap.put(pygame.SCRAP_TEXT, text_dump.encode("utf-8"))
            return True
        except pygame.error:
            pass

    logger.warning(Texts.LOG_CLIPBOARD_WRITE_FAILED)
    return False
