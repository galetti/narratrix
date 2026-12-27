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

from engine.bridge import SessionManager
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

    def _start_test_server(self) -> tuple[NarratrixWebServer, str, threading.Thread]:
        server = build_server(
            host="127.0.0.1",
            port=0,
            module_id="maupiti",
            parser_mode="rule",
            llm_enabled=False,
        )
        host, port = server.server_address[:2]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, f"127.0.0.1:{port}", thread

    @staticmethod
    def _http_json(
        url: str, *, method: str = "GET", body: dict[str, Any] | None = None
    ) -> tuple[int, dict[str, Any]]:
        data = (
            json.dumps(body).encode("utf-8") if body is not None else None
        )
        headers = {"Content-Type": "application/json"} if body is not None else {}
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


if __name__ == "__main__":
    unittest.main()
