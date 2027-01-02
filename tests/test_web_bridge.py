from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import socket
import struct
import tempfile
import threading
from typing import Any
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from engine.bridge import NarratrixSession, SessionManager
from engine.handlers.system import SystemHandler
import engine.theme as theme
from tools.web_bridge import (
    NarratrixWebServer,
    build_server,
    compute_ws_accept_key,
    parse_args as parse_web_args,
)


def _encode_masked_ws_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    """Encode a masked client-to-server RFC 6455 frame for socket tests."""
    mask_key = os.urandom(4)
    header = bytearray([0x80 | (opcode & 0x0F)])
    length = len(payload)
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", length))
    header.extend(mask_key)
    masked_payload = bytes(b ^ mask_key[idx % 4] for idx, b in enumerate(payload))
    return bytes(header) + masked_payload


def _recv_exact_sock(sock: socket.socket, count: int) -> bytes:
    chunks: list[bytes] = []
    remaining = count
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise EOFError("Socket closed while reading frame.")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _read_server_ws_frame(sock: socket.socket) -> tuple[int, bytes]:
    b1, b2 = _recv_exact_sock(sock, 2)
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack("!H", _recv_exact_sock(sock, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", _recv_exact_sock(sock, 8))[0]
    mask_key = _recv_exact_sock(sock, 4) if masked else b""
    payload = _recv_exact_sock(sock, length) if length > 0 else b""
    if masked and payload:
        payload = bytes(b ^ mask_key[idx % 4] for idx, b in enumerate(payload))
    return opcode, payload


class WebBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        theme.set_active_theme("default")

    def tearDown(self) -> None:
        theme.set_active_theme("default")

    def _start_test_server(
        self, *, cors_origin: str | None = None
    ) -> tuple[NarratrixWebServer, str, threading.Thread]:
        server = build_server(
            host="127.0.0.1",
            port=0,
            module_id="maupiti",
            parser_mode="rule",
            llm_enabled=False,
            cors_origin=cors_origin,
        )
        host, port = server.server_address[:2]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, f"127.0.0.1:{port}", thread

    @staticmethod
    def _http_json(
        url: str,
        *,
        method: str = "GET",
        body: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        data = (
            json.dumps(body).encode("utf-8") if body is not None else None
        )
        headers = {"Content-Type": "application/json"} if body is not None else {}
        if extra_headers:
            headers.update(extra_headers)
        req = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_theme_to_web_palette_is_pure_and_hex_formatted(self) -> None:
        orig_bg = theme.COLOR_BG
        orig_accent = theme.COLOR_ACCENT
        orig_panel = theme.COLOR_PANEL_BG

        for spec in (
            "lab",
            "deep_zero",
            {"preset": "habitat", "accent": "#12ab34", "panel_bg": (24, 32, 48)},
        ):
            palette = theme.theme_to_web_palette(spec)
            for key, val in palette.items():
                if key.startswith("color_"):
                    self.assertRegex(str(val), r"^#[0-9a-f]{6}$")

        self.assertEqual(theme.COLOR_BG, orig_bg)
        self.assertEqual(theme.COLOR_ACCENT, orig_accent)
        self.assertEqual(theme.COLOR_PANEL_BG, orig_panel)

    def test_session_lifecycle_commands_dialogue_and_chapter_transfer(self) -> None:
        manager = SessionManager()
        with tempfile.TemporaryDirectory() as tmp_dir, patch.object(
            SystemHandler, "get_save_dir", return_value=tmp_dir
        ):
            sess = manager.create_session(
                target="maupiti",
                parser_mode="RULE",
                llm_enabled=False,
            )
            initial = sess.get_payload()
            self.assertEqual(initial["module_id"], "maupiti")
            self.assertGreater(initial["log_total"], 0)
            self.assertIsNotNone(initial["minimap_layout"])
            self.assertTrue(initial["snapshot"]["affordances"]["enabled"])

            # Incremental log slice
            sliced = sess.get_payload(since_log_index=initial["log_total"])
            self.assertEqual(sliced["snapshot"]["logs"], [])
            self.assertEqual(sliced["log_offset"], initial["log_total"])

            # Pick up storm_lantern in jerome_cabin, then inventory populates inventory_table
            sess.execute_command("nimm Sturmlaterne")
            inv_payload = sess.execute_command("inventar")
            inv_table = inv_payload["snapshot"]["inventory_table"]
            self.assertGreater(len(inv_table["rows"]), 0)
            self.assertGreaterEqual(len(inv_table["columns"]), 4)

            # Walk to bob_cabin and test dialogue step + exit (pin Bob to avoid schedule RNG flake)
            sess.execute_command("gehe osten")
            sess.execute_command("gehe osten")
            bob = next(n for n in sess.game.npcs if n["id"] == "bob")
            bob["location"] = sess.game.location
            talk_payload = sess.execute_command("rede mit Bob")
            self.assertTrue(talk_payload["snapshot"]["dialogue_active"])
            self.assertEqual(talk_payload["snapshot"]["affordances"]["mode"], "dialogue")
            sess.execute_command("1")
            end_payload = sess.execute_command("tschüss")
            self.assertFalse(end_payload["snapshot"]["dialogue_active"])

            # Save Ep1 state
            sess.save_game("slot_ep1")
            saves = manager.list_saves()
            self.assertEqual(len(saves), 1)
            self.assertEqual(saves[0]["stem"], "slot_ep1")

            # Pending chapter transfer automatically loads target chapter
            sess.game.pending_chapter_load = (
                "data.modules.maupiti.chapters.ep1b_bamboo_heist.config"
            )
            ep1b_payload = sess.execute_command("warte")
            self.assertEqual(
                ep1b_payload["chapter"],
                "data.modules.maupiti.chapters.ep1b_bamboo_heist.config",
            )

            # Loading Ep1 slot while in Ep1b automatically switches back cleanly
            loaded_payload = sess.load_game("slot_ep1")
            self.assertEqual(
                loaded_payload["chapter"],
                "data.modules.maupiti.chapters.ep1_disappearance.config",
            )

    def test_asset_path_traversal_protection(self) -> None:
        manager = SessionManager()
        sess = manager.create_session(target="maupiti", parser_mode="RULE", llm_enabled=False)
        room_img = sess.game.get_snapshot()["room_img"]
        resolved = sess.resolve_asset_file(room_img)
        if resolved is not None:
            self.assertTrue(resolved.is_file())
            self.assertTrue(Path(resolved).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})

        for bad in (
            "../config.py",
            "../../engine/game_state.py",
            "/etc/passwd",
            "..",
            ".hidden.png",
            "nonexistent_asset_xyz",
        ):
            self.assertIsNone(sess.resolve_asset_file(bad))

    def test_http_rest_and_static_endpoints(self) -> None:
        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            with urlopen(f"{base}/", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("NARRATRIX 6.0", html)

            with urlopen(f"{base}/static/app.js", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                js_body = resp.read().decode("utf-8")
                self.assertIn("renderRichText", js_body)

            status_trav, _ = self._http_json(f"{base}/static/../web_bridge.py")
            self.assertIn(status_trav, (403, 404))

            status_health, health = self._http_json(f"{base}/api/health")
            self.assertEqual(status_health, 200)
            self.assertTrue(health["ok"])

            status_mods, mods = self._http_json(f"{base}/api/modules")
            self.assertEqual(status_mods, 200)
            self.assertIn("maupiti", {m["id"] for m in mods["modules"]})

            status_create, sess_payload = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={"module": "maupiti", "parser": "rule", "llm_enabled": False},
            )
            self.assertEqual(status_create, 201)
            sid = sess_payload["session_id"]

            status_take, _ = self._http_json(
                f"{base}/api/sessions/{sid}/command",
                method="POST",
                body={"input": "nimm Sturmlaterne"},
            )
            self.assertEqual(status_take, 200)

            status_cmd, cmd_payload = self._http_json(
                f"{base}/api/sessions/{sid}/command",
                method="POST",
                body={"input": "inventar"},
            )
            self.assertEqual(status_cmd, 200)
            self.assertGreater(len(cmd_payload["snapshot"]["inventory_table"]["rows"]), 0)

            status_set, set_payload = self._http_json(
                f"{base}/api/sessions/{sid}/settings",
                method="POST",
                body={"ui_mode": "cinematic", "show_affordances": False},
            )
            self.assertEqual(status_set, 200)
            self.assertEqual(set_payload["ui_mode"], "cinematic")
            self.assertFalse(set_payload["snapshot"]["affordances"]["enabled"])

            room_img_url = cmd_payload["media"].get("room_img_url")
            if room_img_url:
                with urlopen(f"{base}{room_img_url}", timeout=5) as img_resp:
                    self.assertEqual(img_resp.status, 200)
                    self.assertTrue(img_resp.headers.get("Content-Type", "").startswith("image/"))
                    self.assertGreater(len(img_resp.read()), 0)

            status_del, del_res = self._http_json(
                f"{base}/api/sessions/{sid}",
                method="DELETE",
            )
            self.assertEqual(status_del, 200)
            self.assertTrue(del_res["deleted"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_websocket_rfc6455_roundtrip(self) -> None:
        server, host_port, thread = self._start_test_server()
        host, port_str = host_port.split(":")
        port = int(port_str)
        try:
            status_create, sess_payload = self._http_json(
                f"http://{host_port}/api/sessions",
                method="POST",
                body={"module": "maupiti", "parser": "rule", "llm_enabled": False},
            )
            self.assertEqual(status_create, 201)
            sid = sess_payload["session_id"]

            ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
            expected_accept = compute_ws_accept_key(ws_key)

            with socket.create_connection((host, port), timeout=5) as sock:
                sock.settimeout(5.0)
                handshake = (
                    f"GET /ws/{sid} HTTP/1.1\r\n"
                    f"Host: {host_port}\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Key: {ws_key}\r\n"
                    "Sec-WebSocket-Version: 13\r\n"
                    "\r\n"
                ).encode("ascii")
                sock.sendall(handshake)

                raw_resp = b""
                while b"\r\n\r\n" not in raw_resp:
                    chunk = sock.recv(1024)
                    self.assertTrue(chunk)
                    raw_resp += chunk
                header_text = raw_resp.split(b"\r\n\r\n", 1)[0].decode("ascii")
                self.assertIn("101 Switching Protocols", header_text)
                self.assertIn(f"Sec-WebSocket-Accept: {expected_accept}", header_text)

                # Initial snapshot event
                op0, payload0 = _read_server_ws_frame(sock)
                self.assertEqual(op0, 0x1)
                msg0 = json.loads(payload0.decode("utf-8"))
                self.assertEqual(msg0["type"], "snapshot")
                self.assertEqual(msg0["session_id"], sid)

                # Control Ping (0x9) -> Pong (0xA)
                sock.sendall(_encode_masked_ws_frame(b"hi", opcode=0x9))
                op_pong, data_pong = _read_server_ws_frame(sock)
                self.assertEqual(op_pong, 0xA)
                self.assertEqual(data_pong, b"hi")

                # JSON ping -> pong
                sock.sendall(
                    _encode_masked_ws_frame(
                        json.dumps({"type": "ping"}).encode("utf-8"), opcode=0x1
                    )
                )
                op_jp, data_jp = _read_server_ws_frame(sock)
                self.assertEqual(op_jp, 0x1)
                self.assertEqual(json.loads(data_jp.decode("utf-8"))["type"], "pong")

                # Take storm_lantern then run inventar over WebSocket
                sock.sendall(
                    _encode_masked_ws_frame(
                        json.dumps({"type": "command", "input": "nimm Sturmlaterne"}).encode("utf-8"),
                        opcode=0x1,
                    )
                )
                for _ in range(4):
                    op_ev, data_ev = _read_server_ws_frame(sock)
                    self.assertEqual(op_ev, 0x1)
                    if json.loads(data_ev.decode("utf-8"))["type"] == "snapshot":
                        break

                # Command execution yields busy + updated snapshot
                sock.sendall(
                    _encode_masked_ws_frame(
                        json.dumps({"type": "command", "input": "inventar"}).encode("utf-8"),
                        opcode=0x1,
                    )
                )
                seen_types: list[str] = []
                final_snap: dict[str, Any] | None = None
                for _ in range(4):
                    op_ev, data_ev = _read_server_ws_frame(sock)
                    self.assertEqual(op_ev, 0x1)
                    ev = json.loads(data_ev.decode("utf-8"))
                    seen_types.append(ev["type"])
                    if ev["type"] == "snapshot":
                        final_snap = ev["data"]
                        break
                self.assertIn("busy", seen_types)
                self.assertIsNotNone(final_snap)
                assert final_snap is not None
                self.assertGreater(
                    len(final_snap["snapshot"]["inventory_table"]["rows"]), 0
                )

                # Clean close
                sock.sendall(_encode_masked_ws_frame(b"", opcode=0x8))
                op_close, _ = _read_server_ws_frame(sock)
                self.assertEqual(op_close, 0x8)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_main_gui_parse_cli_args_web_flag(self) -> None:
        from main_gui import parse_cli_args

        args = parse_cli_args(["--web", "--module", "maupiti"])
        self.assertTrue(args.web)
        self.assertEqual(args.module, "maupiti")

        web_args = parse_web_args(["--maupiti", "--parser", "rule", "--no-llm"])
        self.assertEqual(web_args.module, "maupiti")
        self.assertEqual(web_args.parser, "rule")
        self.assertFalse(web_args.llm_enabled)

    def test_origin_validation_and_chapter_allowlist(self) -> None:
        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        host, port_str = host_port.split(":")
        port = int(port_str)
        try:
            # Disallowed Origin on POST /api/sessions -> 403
            st_bad_origin, _ = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={"module": "maupiti"},
                extra_headers={"Origin": "https://evil.example"},
            )
            self.assertEqual(st_bad_origin, 403)

            # Unknown / arbitrary chapter import targets -> 400
            for bad_target in ("os", "engine.game_state", "/etc/passwd", "data/config.json"):
                st_bad_ch, _ = self._http_json(
                    f"{base}/api/sessions",
                    method="POST",
                    body={"chapter": bad_target},
                    extra_headers={"Origin": f"http://localhost:{port}"},
                )
                self.assertEqual(st_bad_ch, 400)

            # Same-host / loopback Origin allowed
            st_ok, sess_payload = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={"module": "maupiti", "parser": "rule", "llm_enabled": False},
                extra_headers={"Origin": f"http://localhost:{port}"},
            )
            self.assertEqual(st_ok, 201)
            sid = sess_payload["session_id"]

            # Disallowed Origin on command & DELETE -> 403
            st_cmd_bad, _ = self._http_json(
                f"{base}/api/sessions/{sid}/command",
                method="POST",
                body={"input": "schaue"},
                extra_headers={"Origin": "https://evil.example"},
            )
            self.assertEqual(st_cmd_bad, 403)
            st_del_bad, _ = self._http_json(
                f"{base}/api/sessions/{sid}",
                method="DELETE",
                extra_headers={"Origin": "https://evil.example"},
            )
            self.assertEqual(st_del_bad, 403)

            # Disallowed Origin on WebSocket upgrade -> 403
            ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
            with socket.create_connection((host, port), timeout=5) as sock:
                sock.sendall(
                    (
                        f"GET /ws/{sid} HTTP/1.1\r\n"
                        f"Host: {host_port}\r\n"
                        "Origin: https://evil.example\r\n"
                        "Upgrade: websocket\r\n"
                        "Connection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {ws_key}\r\n"
                        "Sec-WebSocket-Version: 13\r\n"
                        "\r\n"
                    ).encode("ascii")
                )
                resp = sock.recv(1024).decode("ascii", errors="ignore")
                self.assertIn("403", resp.splitlines()[0])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

        # Explicit cors_origin allows configured origin
        server2, host_port2, thread2 = self._start_test_server(cors_origin="https://trusted.example")
        try:
            st_cors_ok, _ = self._http_json(
                f"http://{host_port2}/api/sessions",
                method="POST",
                body={"module": "maupiti", "parser": "rule", "llm_enabled": False},
                extra_headers={"Origin": "https://trusted.example"},
            )
            self.assertEqual(st_cors_ok, 201)
        finally:
            server2.shutdown()
            server2.server_close()
            thread2.join(timeout=3)

    def test_websocket_fragmentation_interleaved_ping_and_slow_header(self) -> None:
        import time

        def _encode_raw_frame(payload: bytes, *, fin: bool, opcode: int) -> bytes:
            mask_key = os.urandom(4)
            b1 = (0x80 if fin else 0x00) | (opcode & 0x0F)
            header = bytearray([b1, 0x80 | len(payload)])
            header.extend(mask_key)
            masked = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
            return bytes(header) + masked

        server, host_port, thread = self._start_test_server()
        host, port_str = host_port.split(":")
        port = int(port_str)
        try:
            st_create, sess_payload = self._http_json(
                f"http://{host_port}/api/sessions",
                method="POST",
                body={"module": "maupiti", "parser": "rule", "llm_enabled": False},
            )
            self.assertEqual(st_create, 201)
            sid = sess_payload["session_id"]

            ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
            with socket.create_connection((host, port), timeout=5) as sock:
                sock.settimeout(5.0)
                sock.sendall(
                    (
                        f"GET /ws/{sid} HTTP/1.1\r\n"
                        f"Host: {host_port}\r\n"
                        f"Origin: http://{host_port}\r\n"
                        "Upgrade: websocket\r\n"
                        "Connection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {ws_key}\r\n"
                        "Sec-WebSocket-Version: 13\r\n"
                        "\r\n"
                    ).encode("ascii")
                )
                raw_resp = b""
                while b"\r\n\r\n" not in raw_resp:
                    raw_resp += sock.recv(1024)
                _read_server_ws_frame(sock)  # initial snapshot

                # 1. Split a fragmented message across slow chunks (>0.55s) with an interleaved Ping
                msg_bytes = json.dumps({"type": "ping"}).encode("utf-8")
                mid = len(msg_bytes) // 2
                f1 = _encode_raw_frame(msg_bytes[:mid], fin=False, opcode=0x1)
                f_ping = _encode_raw_frame(b"mid", fin=True, opcode=0x9)
                f2 = _encode_raw_frame(msg_bytes[mid:], fin=True, opcode=0x0)

                sock.sendall(f1[:3])
                time.sleep(0.55)
                sock.sendall(f1[3:])
                sock.sendall(f_ping)
                sock.sendall(f2)

                op_pong, data_pong = _read_server_ws_frame(sock)
                self.assertEqual(op_pong, 0xA)
                self.assertEqual(data_pong, b"mid")

                op_jp, data_jp = _read_server_ws_frame(sock)
                self.assertEqual(op_jp, 0x1)
                self.assertEqual(json.loads(data_jp.decode("utf-8"))["type"], "pong")

                # 2. Invalid JSON over WebSocket yields error frame instead of crashing connection
                sock.sendall(_encode_masked_ws_frame(b"{broken json", opcode=0x1))
                op_jerr, data_jerr = _read_server_ws_frame(sock)
                self.assertEqual(op_jerr, 0x1)
                self.assertEqual(json.loads(data_jerr.decode("utf-8"))["type"], "error")

                # 3. Unexpected continuation frame cleanly yields WS error
                sock.sendall(_encode_raw_frame(b"bad", fin=True, opcode=0x0))
                op_err, data_err = _read_server_ws_frame(sock)
                self.assertEqual(op_err, 0x1)
                self.assertEqual(json.loads(data_err.decode("utf-8"))["type"], "error")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_wave2_bridge_inventory_raw_name_eviction_and_http_routes(self) -> None:
        # 1. --no-venv accepted by web_bridge
        web_args = parse_web_args(["--module", "maupiti", "--no-venv"])
        self.assertTrue(web_args.no_venv)

        # 2. SessionManager evicts oldest idle session first when over max_sessions
        mgr = SessionManager(max_sessions=2)
        s1 = mgr.create_session("maupiti", parser_mode="rule", llm_enabled=False)
        s2 = mgr.create_session("maupiti", parser_mode="rule", llm_enabled=False)
        s3 = mgr.create_session("maupiti", parser_mode="rule", llm_enabled=False)
        active_sids = {item["session_id"] for item in mgr.list_sessions()}
        self.assertNotIn(s1.session_id, active_sids)
        self.assertIn(s2.session_id, active_sids)
        self.assertIn(s3.session_id, active_sids)

        # 3. HTTP save/load/restart endpoints, inventory raw_name, and error codes
        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            st_create, created = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={"module": "maupiti", "parser": "rule", "llm_enabled": False},
            )
            self.assertEqual(st_create, 201)
            sid = created["session_id"]

            st_take, taken = self._http_json(
                f"{base}/api/sessions/{sid}/command",
                method="POST",
                body={"input": "nimm Sturmlaterne"},
            )
            self.assertEqual(st_take, 200)
            rows = taken["snapshot"]["inventory_table"]["rows"]
            self.assertGreater(len(rows), 0)
            self.assertTrue(any(r.get("raw_name") == "Sturmlaterne" for r in rows))

            save_slot = "wave2_slot"
            with patch(
                "engine.bridge.NarratrixSession.save_game",
                return_value={"slot": save_slot, "path": f"/tmp/{save_slot}.json"},
            ):
                st_save, save_res = self._http_json(
                    f"{base}/api/sessions/{sid}/save",
                    method="POST",
                    body={"slot": save_slot},
                )
                self.assertEqual(st_save, 200)
                self.assertEqual(save_res["payload"]["slot"], save_slot)

            with patch("engine.bridge.NarratrixSession.load_game", return_value=taken):
                st_load, _ = self._http_json(
                    f"{base}/api/sessions/{sid}/load",
                    method="POST",
                    body={"slot": save_slot},
                )
                self.assertEqual(st_load, 200)

            st_restart, restarted = self._http_json(
                f"{base}/api/sessions/{sid}/restart",
                method="POST",
                body={},
            )
            self.assertEqual(st_restart, 200)
            self.assertEqual(restarted["snapshot"]["inventory_table"]["rows"], [])

            st_404, _ = self._http_json(f"{base}/api/sessions/does_not_exist/restart", method="POST", body={})
            self.assertEqual(st_404, 404)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_phase1_notebook_autocomplete_and_static_hooks(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            st_create, payload = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={"module": "maupiti"},
            )
            self.assertEqual(st_create, 201)
            sid = payload["session_id"]
            sess = server.manager.get_session(sid)
            assert sess is not None

            # Notebook includes active quests and only learned knowledge_notes.
            nb = payload["notebook"]
            self.assertIn("notes", nb)
            self.assertIn("quests", nb)
            sess.game.config["knowledge_notes"] = {
                "learned_clue_test": "Geheime Notiz gelernt.",
                "hidden_clue_test": "Unbekanntes Geheimnis.",
            }
            sess.game.knowledge.add("learned_clue_test")
            nb_after = sess.get_payload()["notebook"]
            note_texts = [n["text"] for n in nb_after["notes"]]
            self.assertIn("Geheime Notiz gelernt.", note_texts)
            self.assertNotIn("Unbekanntes Geheimnis.", note_texts)

            # Autocomplete exposes German verbs and visible entities only.
            ac = payload["autocomplete"]
            self.assertIn("schaue", ac["verbs"])
            self.assertIn("rede mit", ac["verbs"])
            self.assertIsInstance(ac["entities"], list)
            self.assertGreater(len(ac["entities"]), 0)

            # Static assets serve Phase 1 hooks cleanly.
            for path, markers in (
                ("/static/index.html", ("notesDrawer", "inputModePill", "notesBtn")),
                ("/static/app.js", ("minimap-node-adjacent", "log-turn", "applyTabAutocomplete", "renderNotebook")),
                ("/static/style.css", (".input-mode-pill", ".minimap-node-adjacent", ".log-turn", ".quest-status-active")),
            ):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    for marker in markers:
                        self.assertIn(marker, body, f"Missing {marker!r} in {path}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_phase2_recovery_hints_cancel_and_static_hooks(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            st_create, payload = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={"module": "deep_zero"},
            )
            self.assertEqual(st_create, 201)
            sid = payload["session_id"]
            sess = server.manager.get_session(sid)
            assert sess is not None

            # Unrecognized verb triggers contextual recovery hints.
            st_typo, typo_res = self._http_json(
                f"{base}/api/sessions/{sid}/command",
                method="POST",
                body={"input": "xyzqwert"},
            )
            self.assertEqual(st_typo, 200)
            hints = typo_res["recovery_hints"]
            self.assertGreater(len(hints), 0)
            self.assertIn("schaue", [h["command"] for h in hints])
            self.assertIn("hilfe", [h["command"] for h in hints])

            # Close verb typo in _build_recovery_hints produces fuzzy suggestion.
            sess._last_command = "schaeu"
            fuzzy_hints = sess._build_recovery_hints(
                {
                    "game_over": False,
                    "dialogue_active": False,
                    "logs": [
                        {"type": "user", "text": "> schaeu"},
                        {"type": "error", "text": "Unbekanntes Verb."},
                    ],
                }
            )
            self.assertIn("schaue", [h["command"] for h in fuzzy_hints])

            # Valid command clears recovery hints.
            st_ok, ok_res = self._http_json(
                f"{base}/api/sessions/{sid}/command",
                method="POST",
                body={"input": "schaue"},
            )
            self.assertEqual(st_ok, 200)
            self.assertEqual(ok_res["recovery_hints"], [])

            # Cancel endpoint invalidates pending dialogue seq and clears busy flag.
            seq_before = sess.game.dialogue_system._session_seq
            sess.busy = True
            st_cancel, cancel_res = self._http_json(
                f"{base}/api/sessions/{sid}/cancel",
                method="POST",
                body={},
            )
            self.assertEqual(st_cancel, 200)
            self.assertTrue(cancel_res["cancelled"])
            self.assertFalse(cancel_res["busy"])
            self.assertFalse(sess.busy)
            self.assertGreater(sess.game.dialogue_system._session_seq, seq_before)

            # Static assets serve Phase 2 hooks cleanly.
            for path, markers in (
                ("/static/index.html", ("recoveryBar", "composerBar", "cancelBusyBtn")),
                ("/static/app.js", ("inline-entity", "fillComposerSlot", "renderRecoveryHints", "cancelPendingRequest")),
                ("/static/style.css", ("[hidden]", ".recovery-bar", ".composer-bar", ".inline-entity", ".btn-danger")),
            ):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    for marker in markers:
                        self.assertIn(marker, body, f"Missing {marker!r} in {path}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_shutdown_endpoint_loopback_and_forbidden_guard(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            # Non-local / disabled shutdown returns 403.
            server.allow_shutdown = False
            st_forbidden, _ = self._http_json(f"{base}/api/shutdown", method="POST", body={})
            self.assertEqual(st_forbidden, 403)

            # Static UI exposes quit button and shutdown overlay.
            for path, markers in (
                ("/static/index.html", ("quitBtn", "shutdownOverlay")),
                ("/static/app.js", ("quitBtn", "shutdownOverlay", "/api/shutdown")),
            ):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    for marker in markers:
                        self.assertIn(marker, body, f"Missing {marker!r} in {path}")

            # Loopback shutdown returns 200 and stops serve_forever thread cleanly.
            server.allow_shutdown = True
            st_ok, res = self._http_json(f"{base}/api/shutdown", method="POST", body={})
            self.assertEqual(st_ok, 200)
            self.assertTrue(res["shutting_down"])
            thread.join(timeout=3)
            self.assertFalse(thread.is_alive())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_cli_module_override_is_respected_by_api_modules_and_default_session(self) -> None:
        from tools.web_bridge import build_server

        server = build_server(
            host="127.0.0.1",
            port=0,
            module_id="maupiti",
            parser_mode="rule",
            llm_enabled=False,
        )
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            st_mod, mod_info = self._http_json(f"{base}/api/modules", method="GET")
            self.assertEqual(st_mod, 200)
            self.assertEqual(mod_info["default_target"], "maupiti")
            self.assertEqual(mod_info["default_module"], "maupiti")

            st_create, session_payload = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={},
            )
            self.assertEqual(st_create, 201)
            self.assertEqual(session_payload["module_id"], "maupiti")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_llm_models_endpoint_and_live_session_toggle(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            with patch(
                "engine.bridge.LLMBridge.list_available_models",
                return_value=(True, ["gemma4:12b", "llama3.1:8b"]),
            ):
                st_models, models_res = self._http_json(f"{base}/api/llm/models", method="GET")
            self.assertEqual(st_models, 200)
            self.assertTrue(models_res["active"])
            self.assertEqual(models_res["models"], ["gemma4:12b", "llama3.1:8b"])

            st_create, created = self._http_json(
                f"{base}/api/sessions",
                method="POST",
                body={"module": "maupiti", "llm_enabled": False},
            )
            self.assertEqual(st_create, 201)
            sid = created["session_id"]
            self.assertFalse(created["capabilities"]["llm_enabled"])

            st_on, on_res = self._http_json(
                f"{base}/api/sessions/{sid}/settings",
                method="POST",
                body={"llm_enabled": True, "llm_model": "llama3.1:8b"},
            )
            self.assertEqual(st_on, 200)
            self.assertTrue(on_res["capabilities"]["llm_enabled"])
            self.assertEqual(on_res["capabilities"]["llm_model"], "llama3.1:8b")

            st_off, off_res = self._http_json(
                f"{base}/api/sessions/{sid}/settings",
                method="POST",
                body={"llm_enabled": False},
            )
            self.assertEqual(st_off, 200)
            self.assertFalse(off_res["capabilities"]["llm_enabled"])

            for path, markers in (
                ("/static/index.html", ("llmToggleBtn", "llmModelSelect")),
                ("/static/app.js", ("llmToggleBtn", "llmModelSelect", "/api/llm/models")),
            ):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    for marker in markers:
                        self.assertIn(marker, body, f"Missing {marker!r} in {path}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_web_static_unified_pixel_stage_assets(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            for path, markers in (
                (
                    "/static/index.html",
                    ("sceneStage", "sceneCanvas", 'width="256"', 'height="192"'),
                ),
                (
                    "/static/style.css",
                    (".scene-stage", ".scene-canvas", "image-rendering: pixelated"),
                ),
                (
                    "/static/app.js",
                    (
                        "STAGE_WIDTH",
                        "STAGE_HEIGHT",
                        "PORTRAIT_SIZE",
                        "fitSceneStage",
                        "renderSceneCanvas",
                    ),
                ),
            ):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    for marker in markers:
                        self.assertIn(marker, body, f"Missing {marker!r} in {path}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


    def test_web_static_minimap_stubs_and_outdoor_colors(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            for path, markers in (
                (
                    "/static/style.css",
                    (
                        "--map-indoor-fill",
                        "--map-outdoor-fill",
                        "--map-indoor-stroke",
                        "--map-outdoor-stroke",
                        "--map-stub",
                    ),
                ),
                (
                    "/static/app.js",
                    (
                        "STUB_DELTAS",
                        "unvisited_dirs",
                        "minimap-stub",
                        "minimap-room-outdoor",
                        "minimap-room-indoor",
                    ),
                ),
            ):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    for marker in markers:
                        self.assertIn(marker, body, f"Missing {marker!r} in {path}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


    def test_web_static_inventory_table_layout(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            for path, markers in (
                (
                    "/static/style.css",
                    (
                        "table-layout: fixed",
                        "text-overflow: ellipsis",
                        ".log-table-wrap",
                        ".log-inv-table",
                    ),
                ),
                (
                    "/static/app.js",
                    (
                        "computeInventoryColWidths",
                        "log-inv-table",
                        "entry.table",
                    ),
                ),
            ):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = resp.read().decode("utf-8")
                    for marker in markers:
                        self.assertIn(marker, body, f"Missing {marker!r} in {path}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


    def test_web_static_autoscroll_and_persistent_input_focus(self) -> None:
        import urllib.request

        server, host_port, thread = self._start_test_server()
        base = f"http://{host_port}"
        try:
            with urllib.request.urlopen(f"{base}/static/app.js", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = resp.read().decode("utf-8")
                for marker in (
                    "scrollLogToBottom",
                    "forceScrollLogBottom",
                    "focusCommandInput",
                    "isEditableTarget",
                ):
                    self.assertIn(marker, body, f"Missing {marker!r} in /static/app.js")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_bridge_undo_travel_ui_and_autosave(self) -> None:
        import urllib.request

        with tempfile.TemporaryDirectory() as tmpdir:
            server, host_port, thread = self._start_test_server()
            base = f"http://{host_port}"
            try:
                for path, markers in (
                    ("/static/index.html", ("undoBtn", "gameOverUndoBtn")),
                    ("/static/style.css", (".minimap-node-travel", ".game-over-actions")),
                    ("/static/app.js", ("payload.can_undo", "minimap-node-travel", "gehe zu ")),
                ):
                    with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        body = resp.read().decode("utf-8")
                        for marker in markers:
                            self.assertIn(marker, body, f"Missing {marker!r} in {path}")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

            session = NarratrixSession(
                session_id="test_autosave",
                target="test_lab",
                parser_mode="RULE",
                autosave_enabled=True,
                autosave_dir=tmpdir,
                autosave_interval=2,
            )
            payload0 = session.get_payload()
            self.assertFalse(payload0["can_undo"])

            payload1 = session.execute_command("warte")
            self.assertTrue(payload1["can_undo"])
            autosave_path = Path(tmpdir) / "autosave.json"
            self.assertFalse(autosave_path.exists())

            session.execute_command("warte")
            self.assertTrue(autosave_path.exists())

            # Undo restores previous turn
            payload_undo = session.execute_command("rückgängig")
            self.assertTrue(payload_undo["can_undo"])

            # Pre-game-over autosave captures non-game-over state
            with session.game.lock:
                session.game.events.load_events(
                    [
                        {
                            "id": "kill_now",
                            "trigger": "time",
                            "trigger_time": session.game.time + 1,
                            "effects": [{"type": "game_over", "reason": "Test Ende"}],
                        }
                    ]
                )
            session.execute_command("warte")
            self.assertTrue(session.game.game_over)
            saved_data = json.loads(autosave_path.read_text(encoding="utf-8"))
            self.assertFalse(saved_data.get("game_over", False))


if __name__ == "__main__":
    unittest.main()
