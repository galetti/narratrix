from __future__ import annotations

import argparse
import base64
import hashlib
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import mimetypes
from pathlib import Path
import queue
import select
import socket
import struct
import threading
import time
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
import uuid
import webbrowser

from engine.bridge import NarratrixSession, SessionManager
from engine.story_loader import StoryLoader
from engine.ui.config import PROJECT_ROOT, load_system_config

logger = logging.getLogger(__name__)

WS_GUID: str = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
DEFAULT_STATIC_DIR: Path = PROJECT_ROOT / "tools" / "web_static"
MAX_JSON_BODY_BYTES: int = 65536
MAX_WS_PAYLOAD_BYTES: int = 65536


def compute_ws_accept_key(sec_key: str) -> str:
    """Compute the RFC 6455 Sec-WebSocket-Accept header value."""
    digest = hashlib.sha1((sec_key.strip() + WS_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def encode_ws_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    """Encode an unmasked server-to-client RFC 6455 WebSocket frame."""
    header = bytearray([0x80 | (opcode & 0x0F)])
    length = len(payload)
    if length < 126:
        header.append(length)
    elif length < 65536:
        header.append(126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(127)
        header.extend(struct.pack("!Q", length))
    return bytes(header) + payload


def _recv_exact(
    sock: socket.socket,
    count: int,
    *,
    allow_empty_first: bool = False,
    stop_event: threading.Event | None = None,
    timeout_seconds: float = 10.0,
) -> bytes | None:
    chunks: list[bytes] = []
    remaining = count
    deadline = time.monotonic() + timeout_seconds
    while remaining > 0:
        if stop_event is not None and stop_event.is_set():
            return None
        try:
            chunk = sock.recv(remaining)
        except socket.timeout:
            if stop_event is not None and stop_event.is_set():
                return None
            if time.monotonic() >= deadline:
                raise
            continue
        if not chunk:
            if allow_empty_first and not chunks:
                return None
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_ws_frame(
    sock: socket.socket,
    *,
    max_payload: int = MAX_WS_PAYLOAD_BYTES,
    stop_event: threading.Event | None = None,
    on_control: Callable[[int, bytes], bool] | None = None,
) -> tuple[int, bytes] | None:
    """Read one RFC 6455 frame (handling fragmented data frames) from a socket."""
    assembled_opcode: int | None = None
    assembled_chunks: list[bytes] = []
    total_len = 0

    while True:
        if stop_event is not None and assembled_opcode is None:
            while True:
                if stop_event.is_set():
                    return None
                readable, _, _ = select.select([sock], [], [], 0.25)
                if readable:
                    break

        header = _recv_exact(
            sock,
            2,
            allow_empty_first=True,
            stop_event=stop_event,
        )
        if header is None:
            return None

        b1, b2 = header[0], header[1]
        fin = bool(b1 & 0x80)
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F

        if opcode >= 0x8 and (not fin or length > 125):
            raise ValueError("Ungültiger WebSocket-Kontrollframe.")

        if length == 126:
            ext = _recv_exact(sock, 2, stop_event=stop_event)
            if ext is None:
                return None
            length = struct.unpack("!H", ext)[0]
        elif length == 127:
            ext = _recv_exact(sock, 8, stop_event=stop_event)
            if ext is None:
                return None
            length = struct.unpack("!Q", ext)[0]

        if length > max_payload or total_len + length > max_payload:
            raise ValueError(f"WebSocket payload exceeds limit ({max_payload} bytes).")

        mask_key = b""
        if masked:
            mask_raw = _recv_exact(sock, 4, stop_event=stop_event)
            if mask_raw is None:
                return None
            mask_key = mask_raw

        payload = _recv_exact(sock, length, stop_event=stop_event) if length > 0 else b""
        if payload is None:
            return None

        if masked and payload:
            payload = bytes(b ^ mask_key[idx % 4] for idx, b in enumerate(payload))

        if opcode >= 0x8:
            if assembled_opcode is not None and on_control is not None:
                keep_going = on_control(opcode, payload)
                if opcode == 0x8 or not keep_going:
                    return opcode, payload
                continue
            return opcode, payload

        if opcode != 0x0:
            if assembled_opcode is not None:
                raise ValueError("Unexpected WebSocket non-continuation data frame.")
            assembled_opcode = opcode
        elif assembled_opcode is None:
            raise ValueError("Unexpected WebSocket continuation frame.")

        assembled_chunks.append(payload)
        total_len += len(payload)

        if fin:
            return (assembled_opcode if assembled_opcode is not None else opcode), b"".join(
                assembled_chunks
            )


def _allowed_web_targets(default_target: str) -> set[str]:
    allowed: set[str] = {default_target} if default_target else set()
    for mod_id, cfg in StoryLoader.discover_modules().items():
        allowed.add(mod_id)
        start_ch = cfg.get("start_chapter")
        if isinstance(start_ch, str) and start_ch:
            allowed.add(start_ch)
        for ch in cfg.get("chapters") or []:
            if isinstance(ch, str) and ch:
                allowed.add(ch)
    return allowed


class NarratrixWebServer(ThreadingHTTPServer):
    """Multi-threaded HTTP and RFC 6455 WebSocket server for Narratrix."""

    allow_reuse_address: bool = True
    daemon_threads: bool = True

    def __init__(
        self,
        server_address: tuple[str, int],
        manager: SessionManager,
        *,
        default_target: str,
        default_parser: str = "AUTO",
        default_llm: bool | None = None,
        default_llm_model: str | None = None,
        default_ui_mode: str | None = None,
        cors_origin: str | None = None,
        static_dir: Path | None = None,
        allow_shutdown: bool | None = None,
    ) -> None:
        self.manager: SessionManager = manager
        self.default_target: str = default_target
        self.default_parser: str = default_parser
        self.default_llm: bool | None = default_llm
        self.default_llm_model: str | None = default_llm_model
        self.default_ui_mode: str | None = default_ui_mode
        self.cors_origin: str | None = cors_origin
        self.static_dir: Path = (static_dir or DEFAULT_STATIC_DIR).resolve()
        self.allow_shutdown: bool = (
            bool(allow_shutdown)
            if allow_shutdown is not None
            else (str(server_address[0]) in {"127.0.0.1", "localhost", "::1"})
        )
        self.stop_event: threading.Event = threading.Event()
        super().__init__(server_address, NarratrixRequestHandler)

    def shutdown(self) -> None:
        """Signal active WebSocket loops to stop before shutting down the server."""
        self.stop_event.set()
        super().shutdown()


class NarratrixRequestHandler(BaseHTTPRequestHandler):
    """HTTP/1.1 REST, static asset, and RFC 6455 WebSocket handler."""

    protocol_version: str = "HTTP/1.1"
    server: NarratrixWebServer

    def log_message(self, format: str, *args: Any) -> None:
        logger.debug("HTTP %s - " + format, self.address_string(), *args)

    def _write_cors_headers(self) -> None:
        if self.server.cors_origin:
            self.send_header("Access-Control-Allow-Origin", self.server.cors_origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _is_origin_allowed(self) -> bool:
        raw_origin = self.headers.get("Origin")
        if raw_origin is None or not raw_origin.strip():
            return True
        origin = raw_origin.strip()
        if self.server.cors_origin:
            if self.server.cors_origin == "*" or origin == self.server.cors_origin:
                return True
        parsed_origin = urlparse(origin)
        scheme = parsed_origin.scheme.lower()
        if scheme not in {"http", "https"} or not parsed_origin.hostname:
            return False
        try:
            origin_port = parsed_origin.port
        except ValueError:
            return False
        if origin_port is None:
            origin_port = 443 if scheme == "https" else 80

        raw_host = self.headers.get("Host", "").strip()
        if not raw_host:
            return False
        parsed_host = urlparse(f"{scheme}://{raw_host}")
        if not parsed_host.hostname:
            return False
        try:
            host_port = parsed_host.port
        except ValueError:
            return False
        if host_port is None:
            host_port = 443 if scheme == "https" else 80

        o_host = parsed_origin.hostname.lower()
        h_host = parsed_host.hostname.lower()
        if o_host == h_host and origin_port == host_port:
            return True
        loopbacks = {"127.0.0.1", "localhost", "::1"}
        return o_host in loopbacks and h_host in loopbacks and origin_port == host_port

    def _send_bytes(
        self,
        status: int,
        content_type: str,
        body: bytes,
        *,
        cache_control: str = "no-store",
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Content-Type-Options", "nosniff")
        self._write_cors_headers()
        self.end_headers()
        if body:
            self.wfile.write(body)
        self.wfile.flush()

    def _send_json(self, status: int, data: Any) -> None:
        encoded = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", encoded)

    def _send_error_json(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message, "status": status})

    def _read_json_body(self) -> dict[str, Any] | None:
        raw_len = self.headers.get("Content-Length", "0").strip()
        try:
            content_length = int(raw_len)
        except ValueError:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Ungültige Content-Length.")
            return None
        if content_length < 0:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Negative Content-Length.")
            return None
        if content_length > MAX_JSON_BODY_BYTES:
            self._send_error_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                "Request-Body überschreitet das Limit.",
            )
            return None
        if content_length == 0:
            return {}
        raw_body = self.rfile.read(content_length)
        try:
            parsed = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, f"Ungültiges JSON: {exc}")
            return None
        if not isinstance(parsed, dict):
            self._send_error_json(HTTPStatus.BAD_REQUEST, "JSON-Body muss ein Objekt sein.")
            return None
        return parsed

    def _serve_static_file(self, relpath: str) -> None:
        cleaned = unquote(relpath).lstrip("/")
        if not cleaned or ".." in cleaned.split("/"):
            self._send_error_json(HTTPStatus.FORBIDDEN, "Ungültiger statischer Pfad.")
            return
        candidate = (self.server.static_dir / cleaned).resolve()
        if not candidate.is_relative_to(self.server.static_dir) or not candidate.is_file():
            self._send_error_json(HTTPStatus.NOT_FOUND, "Datei nicht gefunden.")
            return
        ctype, _ = mimetypes.guess_type(str(candidate))
        if not ctype:
            ctype = "application/octet-stream"
        elif ctype.startswith("text/") or ctype == "application/javascript":
            ctype = f"{ctype}; charset=utf-8"
        data = candidate.read_bytes()
        self._send_bytes(HTTPStatus.OK, ctype, data, cache_control="no-cache")

    def _serve_session_asset(self, session: NarratrixSession, raw_img_id: str) -> None:
        img_id = unquote(raw_img_id)
        asset_path = session.resolve_asset_file(img_id)
        if asset_path is None:
            self._send_error_json(HTTPStatus.NOT_FOUND, "Bild-Asset nicht gefunden.")
            return
        suffix = asset_path.suffix.lower()
        ctype = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
        }.get(suffix, "application/octet-stream")
        self._send_bytes(
            HTTPStatus.OK,
            ctype,
            asset_path.read_bytes(),
            cache_control="public, max-age=300",
        )

    def _handle_websocket(self, session_id: str) -> None:
        if not self._is_origin_allowed():
            self._send_error_json(HTTPStatus.FORBIDDEN, "Origin nicht erlaubt.")
            return

        session = self.server.manager.get_session(session_id)
        if session is None:
            self._send_error_json(HTTPStatus.NOT_FOUND, "Session nicht gefunden.")
            return

        upgrade = self.headers.get("Upgrade", "").lower()
        sec_key = self.headers.get("Sec-WebSocket-Key", "").strip()
        if upgrade != "websocket" or not sec_key:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Erwartet Upgrade: websocket und Sec-WebSocket-Key.",
            )
            return

        accept_key = compute_ws_accept_key(sec_key)
        response_headers = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept_key}\r\n"
            "\r\n"
        ).encode("ascii")

        self.close_connection = True
        sock = self.connection
        send_lock = threading.Lock()

        def safe_send_frame(payload: bytes, opcode: int = 0x1) -> bool:
            frame = encode_ws_frame(payload, opcode=opcode)
            with send_lock:
                try:
                    sock.sendall(frame)
                    return True
                except OSError:
                    return False

        def safe_send_json(message: dict[str, Any]) -> None:
            raw = json.dumps(message, ensure_ascii=False).encode("utf-8")
            safe_send_frame(raw, opcode=0x1)

        sock.sendall(response_headers)
        listener_id = f"ws_{uuid.uuid4().hex}"
        session.subscribe(listener_id, safe_send_json)

        def _handle_control(ctrl_opcode: int, ctrl_payload: bytes) -> bool:
            if ctrl_opcode == 0x8:
                safe_send_frame(ctrl_payload[:2], opcode=0x8)
                return False
            if ctrl_opcode == 0x9:
                safe_send_frame(ctrl_payload, opcode=0xA)
                return True
            return True

        action_queue: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue(maxsize=32)

        def _ws_action_worker() -> None:
            while True:
                item = action_queue.get()
                try:
                    if item is None:
                        return
                    action_kind, action_msg = item
                    if action_kind == "command":
                        cmd_text = str(action_msg.get("input", ""))
                        echo = bool(action_msg.get("echo", True))
                        session.execute_command(cmd_text, echo=echo)
                    elif action_kind == "settings":
                        session.update_settings(
                            ui_mode=(
                                str(action_msg["ui_mode"])
                                if action_msg.get("ui_mode") is not None
                                else None
                            ),
                            show_affordances=(
                                bool(action_msg["show_affordances"])
                                if "show_affordances" in action_msg
                                and action_msg["show_affordances"] is not None
                                else None
                            ),
                            show_quest_hud=(
                                bool(action_msg["show_quest_hud"])
                                if "show_quest_hud" in action_msg
                                and action_msg["show_quest_hud"] is not None
                                else None
                            ),
                            llm_enabled=(
                                bool(action_msg["llm_enabled"])
                                if "llm_enabled" in action_msg
                                and action_msg["llm_enabled"] is not None
                                else None
                            ),
                            llm_model=(
                                str(action_msg["llm_model"])
                                if action_msg.get("llm_model") is not None
                                else None
                            ),
                        )
                    elif action_kind == "save":
                        slot = str(action_msg.get("slot") or "savegame")
                        session.save_game(slot)
                    elif action_kind == "load":
                        slot = str(action_msg.get("slot") or "savegame")
                        session.load_game(slot)
                    elif action_kind == "restart":
                        session.restart()
                except Exception as exc:  # noqa: BLE001 - report error over WS
                    safe_send_json({"type": "error", "message": str(exc)})
                finally:
                    action_queue.task_done()

        worker_thread = threading.Thread(target=_ws_action_worker, daemon=True)
        worker_thread.start()

        try:
            safe_send_json(
                {
                    "type": "snapshot",
                    "session_id": session.session_id,
                    "data": session.get_payload(),
                }
            )
            sock.settimeout(0.5)
            while not self.server.stop_event.is_set():
                try:
                    frame = read_ws_frame(
                        sock,
                        stop_event=self.server.stop_event,
                        on_control=_handle_control,
                    )
                except socket.timeout:
                    continue
                except (OSError, ValueError) as exc:
                    safe_send_json({"type": "error", "message": str(exc)})
                    break

                if frame is None:
                    break

                opcode, payload = frame
                if opcode == 0x8:
                    safe_send_frame(payload[:2], opcode=0x8)
                    break
                if opcode == 0x9:
                    safe_send_frame(payload, opcode=0xA)
                    continue
                if opcode == 0xA:
                    continue
                if opcode != 0x1:
                    continue

                try:
                    msg = json.loads(payload.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    safe_send_json({"type": "error", "message": f"Ungültiges JSON: {exc}"})
                    continue

                if not isinstance(msg, dict):
                    safe_send_json({"type": "error", "message": "WS-Nachricht muss ein JSON-Objekt sein."})
                    continue

                msg_type = str(msg.get("type", "")).lower()
                if msg_type == "ping":
                    safe_send_json({"type": "pong"})
                elif msg_type == "snapshot":
                    raw_since = msg.get("since")
                    since_idx = int(raw_since) if isinstance(raw_since, int) else None
                    safe_send_json(
                        {
                            "type": "snapshot",
                            "session_id": session.session_id,
                            "data": session.get_payload(since_log_index=since_idx),
                        }
                    )
                elif msg_type == "cancel":
                    session.cancel_pending()
                elif msg_type in {"command", "settings", "save", "load", "restart"}:
                    try:
                        action_queue.put_nowait((msg_type, msg))
                    except queue.Full:
                        safe_send_json(
                            {"type": "error", "message": "Aktionswarteschlange voll; bitte warten."}
                        )
                else:
                    safe_send_json(
                        {"type": "error", "message": f"Unbekannter Nachrichtentyp '{msg_type}'."}
                    )
        finally:
            try:
                action_queue.put_nowait(None)
            except queue.Full:
                pass
            session.unsubscribe(listener_id)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Content-Length", "0")
        self._write_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        parts = [p for p in path.split("/") if p]

        if path == "/" or path == "/index.html":
            self._serve_static_file("index.html")
            return
        if len(parts) >= 2 and parts[0] == "static":
            self._serve_static_file("/".join(parts[1:]))
            return
        if len(parts) == 2 and parts[0] == "ws":
            self._handle_websocket(unquote(parts[1]))
            return
        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "engine": "narratrix",
                    "version": "6.0",
                    "default_target": self.server.default_target,
                },
            )
            return
        if path == "/api/modules":
            mod_payload = self.server.manager.list_modules()
            target = self.server.default_target
            mod_payload["default_target"] = target
            mod_ids = {
                str(m.get("id"))
                for m in mod_payload.get("modules", [])
                if isinstance(m, dict)
            }
            if target in mod_ids:
                mod_payload["default_module"] = target
            else:
                inferred = StoryLoader._infer_module_meta(target)
                if inferred and inferred.get("id"):
                    mod_payload["default_module"] = str(inferred["id"])
            self._send_json(HTTPStatus.OK, mod_payload)
            return
        if path == "/api/saves":
            self._send_json(HTTPStatus.OK, {"saves": self.server.manager.list_saves()})
            return
        if path == "/api/llm/models":
            self._send_json(HTTPStatus.OK, self.server.manager.list_llm_models())
            return
        if path == "/api/sessions":
            self._send_json(
                HTTPStatus.OK, {"sessions": self.server.manager.list_sessions()}
            )
            return
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "sessions" and parts[3] == "snapshot":
            session = self.server.manager.get_session(unquote(parts[2]))
            if session is None:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Session nicht gefunden.")
                return
            query = parse_qs(parsed.query)
            since_idx: int | None = None
            if "since" in query and query["since"]:
                try:
                    since_idx = int(query["since"][0])
                except ValueError:
                    self._send_error_json(HTTPStatus.BAD_REQUEST, "Ungültiger 'since'-Parameter.")
                    return
            self._send_json(HTTPStatus.OK, session.get_payload(since_log_index=since_idx))
            return
        if (
            len(parts) == 5
            and parts[0] == "api"
            and parts[1] == "sessions"
            and parts[3] == "assets"
        ):
            session = self.server.manager.get_session(unquote(parts[2]))
            if session is None:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Session nicht gefunden.")
                return
            self._serve_session_asset(session, parts[4])
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpunkt nicht gefunden.")

    def do_POST(self) -> None:
        if not self._is_origin_allowed():
            self._send_error_json(HTTPStatus.FORBIDDEN, "Origin nicht erlaubt.")
            return

        parsed = urlparse(self.path)
        path = parsed.path
        parts = [p for p in path.split("/") if p]
        body = self._read_json_body()
        if body is None:
            return

        if path == "/api/shutdown":
            if not self.server.allow_shutdown:
                self._send_error_json(
                    HTTPStatus.FORBIDDEN,
                    "Server-Shutdown ist nur im lokalen Modus erlaubt.",
                )
                return
            self._send_json(HTTPStatus.OK, {"shutting_down": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        if path == "/api/sessions":
            target = str(
                body.get("chapter")
                or body.get("module")
                or self.server.default_target
            ).strip()
            if target not in _allowed_web_targets(self.server.default_target):
                self._send_error_json(
                    HTTPStatus.BAD_REQUEST,
                    f"Unbekanntes Modul oder Kapitel '{target}'.",
                )
                return
            parser_mode = str(body.get("parser") or self.server.default_parser).upper()
            llm_enabled = (
                bool(body["llm_enabled"])
                if "llm_enabled" in body and body["llm_enabled"] is not None
                else self.server.default_llm
            )
            llm_model = (
                str(body["llm_model"])
                if body.get("llm_model")
                else self.server.default_llm_model
            )
            ui_mode = (
                str(body["ui_mode"])
                if body.get("ui_mode")
                else self.server.default_ui_mode
            )
            try:
                session = self.server.manager.create_session(
                    target=target,
                    parser_mode=parser_mode,
                    llm_enabled=llm_enabled,
                    llm_model=llm_model,
                    ui_mode=ui_mode,
                )
            except (ValueError, KeyError, OSError, ImportError) as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json(HTTPStatus.CREATED, session.get_payload())
            return

        if len(parts) == 4 and parts[0] == "api" and parts[1] == "sessions":
            session = self.server.manager.get_session(unquote(parts[2]))
            if session is None:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Session nicht gefunden.")
                return
            action = parts[3]
            if action == "command":
                cmd_text = str(body.get("input", ""))
                echo = bool(body.get("echo", True))
                self._send_json(HTTPStatus.OK, session.execute_command(cmd_text, echo=echo))
                return
            if action == "cancel":
                self._send_json(HTTPStatus.OK, session.cancel_pending())
                return
            if action == "settings":
                self._send_json(
                    HTTPStatus.OK,
                    session.update_settings(
                        ui_mode=(
                            str(body["ui_mode"])
                            if body.get("ui_mode") is not None
                            else None
                        ),
                        show_affordances=(
                            bool(body["show_affordances"])
                            if "show_affordances" in body
                            and body["show_affordances"] is not None
                            else None
                        ),
                        show_quest_hud=(
                            bool(body["show_quest_hud"])
                            if "show_quest_hud" in body
                            and body["show_quest_hud"] is not None
                            else None
                        ),
                        llm_enabled=(
                            bool(body["llm_enabled"])
                            if "llm_enabled" in body
                            and body["llm_enabled"] is not None
                            else None
                        ),
                        llm_model=(
                            str(body["llm_model"])
                            if body.get("llm_model") is not None
                            else None
                        ),
                    ),
                )
                return
            if action == "save":
                slot = str(body.get("slot") or "savegame")
                payload = session.save_game(slot)
                self._send_json(
                    HTTPStatus.OK,
                    {"payload": payload, "saves": self.server.manager.list_saves()},
                )
                return
            if action == "load":
                slot = str(body.get("slot") or "savegame")
                self._send_json(HTTPStatus.OK, session.load_game(slot))
                return
            if action == "restart":
                self._send_json(HTTPStatus.OK, session.restart())
                return

        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpunkt nicht gefunden.")

    def do_DELETE(self) -> None:
        if not self._is_origin_allowed():
            self._send_error_json(HTTPStatus.FORBIDDEN, "Origin nicht erlaubt.")
            return

        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "sessions":
            deleted = self.server.manager.delete_session(unquote(parts[2]))
            if not deleted:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Session nicht gefunden.")
                return
            self._send_json(HTTPStatus.OK, {"deleted": True})
            return
        self._send_error_json(HTTPStatus.NOT_FOUND, "Endpunkt nicht gefunden.")


def build_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    module_id: str | None = None,
    chapter_path: str | None = None,
    parser_mode: str = "AUTO",
    llm_enabled: bool | None = None,
    llm_model: str | None = None,
    ui_mode: str | None = None,
    cors_origin: str | None = None,
    static_dir: Path | None = None,
    autosave_enabled: bool = False,
    autosave_dir: str | None = None,
) -> NarratrixWebServer:
    """Create a configured NarratrixWebServer instance ready to serve."""
    sys_config = load_system_config()
    default_target = str(
        chapter_path
        or module_id
        or sys_config.get("game", {}).get("start_chapter")
        or sys_config.get("game", {}).get("default_module")
        or "deep_zero"
    )
    manager = SessionManager(
        sys_config=sys_config,
        autosave_enabled=autosave_enabled,
        autosave_dir=autosave_dir,
    )
    return NarratrixWebServer(
        (host, int(port)),
        manager,
        default_target=default_target,
        default_parser=str(parser_mode or "AUTO").upper(),
        default_llm=llm_enabled,
        default_llm_model=llm_model,
        default_ui_mode=ui_mode,
        cors_origin=cors_origin,
        static_dir=static_dir,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Narratrix Engine 6.0 — Headless JSON/WebSocket-Bridge & Web-Frontend"
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind-Adresse (Default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="HTTP/WS-Port (Default: 8765)")
    parser.add_argument("--module", help="Standard-Spielmodul (z. B. deep_zero, maupiti)")
    parser.add_argument("--chapter", help="Direkter Kapitel-Importpfad oder JSON-Datei")
    parser.add_argument(
        "--parser",
        choices=["auto", "spacy", "rule"],
        default="auto",
        help="Parser-Modus für neue Sessions",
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
    parser.add_argument("--llm-model", help="Optionales LLM-Modell-Override")
    parser.add_argument(
        "--ui-mode",
        choices=["classic", "cinematic"],
        default=None,
        help="Standard-Layout im Web-Client",
    )
    parser.add_argument(
        "--cors-origin",
        default=None,
        help="Optionaler Access-Control-Allow-Origin-Header für externe Clients",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Öffnet das Web-Frontend nach dem Start im Browser",
    )
    parser.add_argument(
        "--no-venv",
        action="store_true",
        help="Wird von main_gui/launch weitergeleitet und hier ignoriert",
    )
    reserved = {
        "--host",
        "--port",
        "--module",
        "--chapter",
        "--parser",
        "--llm",
        "--no-llm",
        "--llm-model",
        "--ui-mode",
        "--cors-origin",
        "--open",
        "--no-venv",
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
            if flag not in reserved and flag not in flags:
                flags.append(flag)
                reserved.add(flag)
        if flags:
            parser.add_argument(
                *flags,
                dest="module",
                action="store_const",
                const=mod_id,
                help=f"Modul '{cfg.get('title', mod_id)}' als Standard wählen",
            )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s"
    )
    args = parse_args(argv)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        logger.warning(
            "Web-Bridge bindet an '%s' (nicht-lokal). Spielstände/Commands sind unauthentifiziert erreichbar.",
            args.host,
        )

    server = build_server(
        host=args.host,
        port=args.port,
        module_id=args.module,
        chapter_path=args.chapter,
        parser_mode=args.parser,
        llm_enabled=args.llm_enabled,
        llm_model=args.llm_model,
        ui_mode=args.ui_mode,
        cors_origin=args.cors_origin,
        autosave_enabled=True,
    )
    actual_host, actual_port = server.server_address[:2]
    url = f"http://{actual_host}:{actual_port}/"
    logger.info("Narratrix Web-Bridge läuft unter %s (Target: %s)", url, server.default_target)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Beende Narratrix Web-Bridge ...")
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
