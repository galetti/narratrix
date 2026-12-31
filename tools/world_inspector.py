from __future__ import annotations

import argparse
import hashlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib
import json
import logging
import mimetypes
from pathlib import Path
import sys
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
import webbrowser

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.analysis import build_world_inspection
from engine.narrative_dsl import DSLCompileError
from engine.schema import ConfigurationError
from engine.story_loader import StoryLoader

logger = logging.getLogger(__name__)
DEFAULT_INSPECTOR_STATIC_DIR: Path = PROJECT_ROOT / "tools" / "inspector_static"
DEFAULT_CHAPTER: str = "data.modules.deep_zero.chapters.ep1_deep_zero.config"
_WATCH_EXTENSIONS: frozenset[str] = frozenset({".py", ".json", ".ndsl"})


def list_available_chapters() -> list[dict[str, Any]]:
    """Discover all registered modules and their chapters via StoryLoader."""
    modules = StoryLoader.discover_modules()
    entries: list[dict[str, Any]] = []
    for mod_id, mod_cfg in sorted(modules.items()):
        chapters = list(mod_cfg.get("chapters") or [mod_cfg["start_chapter"]])
        chapter_items: list[dict[str, str]] = []
        for ch_source in chapters:
            short_name = ch_source.rsplit(".", 2)[-2] if "." in ch_source else ch_source
            chapter_items.append({"source": ch_source, "label": short_name})
        entries.append(
            {
                "module_id": mod_id,
                "title": str(mod_cfg.get("title") or mod_id),
                "start_chapter": str(mod_cfg["start_chapter"]),
                "chapters": chapter_items,
            }
        )
    return entries


def _resolve_chapter_target(chapter_or_module: str | None) -> str:
    if not chapter_or_module:
        modules = StoryLoader.discover_modules()
        if "maupiti" in modules:
            return str(modules["maupiti"]["start_chapter"])
        if modules:
            first = sorted(modules)[0]
            return str(modules[first]["start_chapter"])
        return DEFAULT_CHAPTER
    return StoryLoader.resolve_start_chapter(chapter_or_module)


def _is_allowed_inspector_target(raw_target: str, default_chapter: str) -> bool:
    cleaned = raw_target.strip()
    if not cleaned:
        return False
    allowed: set[str] = {default_chapter} if default_chapter else set()
    for mod_id, mod_cfg in StoryLoader.discover_modules().items():
        allowed.add(mod_id)
        start_ch = mod_cfg.get("start_chapter")
        if isinstance(start_ch, str) and start_ch:
            allowed.add(start_ch)
        for ch in mod_cfg.get("chapters") or []:
            if isinstance(ch, str) and ch:
                allowed.add(ch)
    return cleaned in allowed


def collect_watch_files(chapter_source: str) -> list[Path]:
    """Return all relevant `.py`, `.json`, and `.ndsl` files backing ``chapter_source``."""
    watched: set[Path] = set()
    as_path = Path(chapter_source)
    if as_path.is_file():
        resolved = as_path.resolve()
        watched.add(resolved)
        parent = resolved.parent
        for ext in _WATCH_EXTENSIONS:
            for item in parent.rglob(f"*{ext}"):
                if "__pycache__" not in item.parts and item.is_file():
                    watched.add(item.resolve())
        return sorted(watched)

    if chapter_source.startswith("data.modules."):
        parts = chapter_source.split(".")
        if len(parts) >= 3:
            mod_dir = (PROJECT_ROOT / "data" / "modules" / parts[2]).resolve()
            if mod_dir.is_dir():
                for ext in _WATCH_EXTENSIONS:
                    for item in mod_dir.rglob(f"*{ext}"):
                        if "__pycache__" not in item.parts and item.is_file():
                            watched.add(item.resolve())

    # Always watch core engine analysis/DSL compilers in dev mode
    for extra in (
        PROJECT_ROOT / "engine" / "analysis.py",
        PROJECT_ROOT / "engine" / "narrative_dsl.py",
        PROJECT_ROOT / "engine" / "text_template.py",
    ):
        if extra.is_file():
            watched.add(extra.resolve())
    return sorted(watched)


def compute_watch_fingerprint(chapter_source: str) -> tuple[str, int]:
    """Compute a deterministic fingerprint `(sha1, file_count)` for live-reload detection."""
    files = collect_watch_files(chapter_source)
    hasher = hashlib.sha1()
    for path in files:
        try:
            st = path.stat()
            hasher.update(f"{path}:{st.st_mtime_ns}:{st.st_size}\n".encode("utf-8"))
        except OSError:
            hasher.update(f"{path}:missing\n".encode("utf-8"))
    return hasher.hexdigest(), len(files)


def _reload_module_tree(chapter_source: str) -> None:
    """Reload Python module tree leaf-first so edits to rooms/npcs/items/events take effect."""
    importlib.invalidate_caches()
    if not chapter_source.startswith("data.modules."):
        return
    parts = chapter_source.split(".")
    if len(parts) < 3:
        return
    mod_prefix = ".".join(parts[:3])
    candidates = [
        name
        for name, mod in list(sys.modules.items())
        if mod is not None and (name == mod_prefix or name.startswith(f"{mod_prefix}."))
    ]

    def _sort_key(name: str) -> tuple[int, int, str]:
        is_aggregator = 1 if name.endswith((".config", ".common.config", ".module")) else 0
        return (is_aggregator, -name.count("."), name)

    for name in sorted(candidates, key=_sort_key):
        mod = sys.modules.get(name)
        if mod is None:
            continue
        try:
            importlib.reload(mod)
        except (ImportError, OSError, SyntaxError, RuntimeError):
            # Surface actual import/syntax failure cleanly via StoryLoader below
            pass


def reload_and_inspect(
    chapter_source: str, *, simulate_minutes: int = 0, step_size: int = 10
) -> dict[str, Any]:
    """Reload chapter sources from disk and return the full inspection payload (or structured error)."""
    resolved = _resolve_chapter_target(chapter_source)
    version, files_watched = compute_watch_fingerprint(resolved)
    try:
        _reload_module_tree(resolved)
        config = StoryLoader.load_chapter(resolved, raise_on_error=True)
        if config is None:
            raise ConfigurationError(f"Kapitel '{resolved}' konnte nicht geladen werden.")
        payload = build_world_inspection(
            config,
            chapter_source=resolved,
            simulate_minutes=simulate_minutes,
            step_size=step_size,
        )
        payload["version"] = version
        payload["files_watched"] = files_watched
        return payload
    except (
        ConfigurationError,
        DSLCompileError,
        ImportError,
        OSError,
        SyntaxError,
        ValueError,
        TypeError,
        json.JSONDecodeError,
    ) as exc:
        return {
            "ok": False,
            "error": str(exc),
            "chapter": resolved,
            "version": version,
            "files_watched": files_watched,
        }


class InspectorServer(ThreadingHTTPServer):
    """Stdlib multi-threaded HTTP server for the Narratrix Live-Welt- & Graph-Inspektor."""

    allow_reuse_address: bool = True
    daemon_threads: bool = True

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        default_chapter: str,
        static_dir: Path | None = None,
        default_sim_minutes: int = 0,
    ) -> None:
        self.default_chapter: str = _resolve_chapter_target(default_chapter)
        self.static_dir: Path = (static_dir or DEFAULT_INSPECTOR_STATIC_DIR).resolve()
        self.default_sim_minutes: int = max(0, int(default_sim_minutes))
        super().__init__(server_address, InspectorHTTPHandler)


class InspectorHTTPHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving the inspector SPA and JSON inspection endpoints."""

    server: InspectorServer

    def log_message(self, format: str, *args: Any) -> None:
        logger.debug("Inspector HTTP: " + format, *args)

    def _send_bytes(self, status: HTTPStatus, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", raw)

    def _serve_static(self, rel_path: str) -> None:
        clean = unquote(rel_path.lstrip("/")) or "index.html"
        target = (self.server.static_dir / clean).resolve()
        try:
            target.relative_to(self.server.static_dir)
        except ValueError:
            self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Zugriff verweigert."})
            return
        if not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Datei nicht gefunden."})
            return
        mime, _ = mimetypes.guess_type(str(target))
        content_type = f"{mime}; charset=utf-8" if mime and mime.startswith("text/") else (mime or "application/octet-stream")
        if target.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        self._send_bytes(HTTPStatus.OK, content_type, target.read_bytes())

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/" or not path.startswith("/api/"):
            self._serve_static("index.html" if path == "/" else path)
            return

        if path == "/api/modules":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "modules": list_available_chapters(),
                    "default_chapter": self.server.default_chapter,
                    "default_sim_minutes": self.server.default_sim_minutes,
                },
            )
            return

        chapter_arg = query.get("chapter", [self.server.default_chapter])[0]
        if path in {"/api/watch", "/api/inspect"} and not _is_allowed_inspector_target(
            chapter_arg, self.server.default_chapter
        ):
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": "Ungültiges Kapitel oder Modul."},
            )
            return
        target = _resolve_chapter_target(chapter_arg)

        if path == "/api/watch":
            version, files_watched = compute_watch_fingerprint(target)
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "chapter": target,
                    "version": version,
                    "files_watched": files_watched,
                },
            )
            return

        if path == "/api/inspect":
            raw_sim = query.get("sim_minutes", [str(self.server.default_sim_minutes)])[0]
            try:
                sim_minutes = max(0, min(240, int(raw_sim)))
            except ValueError:
                sim_minutes = 0
            payload = reload_and_inspect(target, simulate_minutes=sim_minutes)
            self._send_json(HTTPStatus.OK, payload)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Unbekannter API-Endpunkt."})


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Narratrix Engine 6.0 — Live-Welt- & Graph-Inspektor"
    )
    parser.add_argument("--module", help="Start-Modul (z. B. maupiti, deep_zero, test_lab)")
    parser.add_argument("--chapter", help="Kapitel-Importpfad oder JSON-Dateipfad")
    parser.add_argument("--host", default="127.0.0.1", help="Bind-Adresse (Default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8780, help="HTTP-Port (Default: 8780)")
    parser.add_argument(
        "--sim-minutes",
        type=int,
        default=0,
        help="Optionale Voraus-Simulation in Minuten für NPC-Timelines (0..240)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Dashboard nicht automatisch im Browser öffnen",
    )
    parser.add_argument(
        "--export-json",
        help="Headless: Schreibt die komplette Welt-Inspektion als JSON-Datei und beendet.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
    args = parse_args(argv)
    target = _resolve_chapter_target(args.chapter or args.module)

    if args.export_json:
        payload = reload_and_inspect(target, simulate_minutes=args.sim_minutes)
        out_path = Path(args.export_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Welt-Inspektion exportiert nach: {out_path}")
        return 0 if payload.get("ok") else 1

    server = InspectorServer(
        (args.host, int(args.port)),
        default_chapter=target,
        default_sim_minutes=args.sim_minutes,
    )
    actual_host, actual_port = server.server_address[:2]
    url = f"http://{actual_host}:{actual_port}/"
    print(f"🔍 Narratrix World Inspector läuft unter {url} (Kapitel: {server.default_chapter})")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBeende Narratrix World Inspector ...")
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
