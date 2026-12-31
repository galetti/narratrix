from __future__ import annotations

import json
from pathlib import Path
import tempfile
import threading
from typing import Any
import unittest
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

from engine.analysis import build_world_inspection
from engine.story_loader import StoryLoader
from tools.world_inspector import (
    InspectorServer,
    compute_watch_fingerprint,
    main as inspector_main,
    reload_and_inspect,
)


class TestWorldInspector(unittest.TestCase):
    def test_build_world_inspection_maupiti_and_test_lab(self) -> None:
        maupiti_cfg = StoryLoader.load_chapter(
            "data.modules.maupiti.chapters.ep1_disappearance.config", raise_on_error=True
        )
        self.assertIsNotNone(maupiti_cfg)
        assert maupiti_cfg is not None

        payload = build_world_inspection(
            maupiti_cfg,
            chapter_source="data.modules.maupiti.chapters.ep1_disappearance.config",
            simulate_minutes=30,
            step_size=10,
        )
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["diagnostics"]["error_count"], 0)
        self.assertGreaterEqual(payload["summary"]["rooms"], 20)
        self.assertGreaterEqual(payload["summary"]["edges"], 20)
        self.assertTrue(payload["narrative_trees"])
        self.assertTrue(payload["quests"])
        self.assertTrue(payload["npc_timelines"])
        self.assertTrue(payload["systemics"]["relationships"])
        self.assertTrue(payload["systemics"]["clocks"])
        self.assertEqual(len(payload["simulation"]), 3)

        maupiti_edge_kinds = {edge["kind"] for edge in payload["room_graph"]["edges"]}
        self.assertEqual(maupiti_edge_kinds, {"exit", "acoustic", "portal"})

        # Ensure strict JSON serializability (no Infinity/NaN)
        raw_json = json.dumps(payload, allow_nan=False)
        self.assertIn("ep1_roy_breakin", raw_json)

        lab_cfg = StoryLoader.load_chapter(
            "data.modules.test_lab.chapters.sandbox.config", raise_on_error=True
        )
        self.assertIsNotNone(lab_cfg)
        assert lab_cfg is not None
        lab_payload = build_world_inspection(lab_cfg)
        edge_kinds = {edge["kind"] for edge in lab_payload["room_graph"]["edges"]}
        self.assertIn("exit", edge_kinds)
        self.assertIn("acoustic", edge_kinds)

    def test_live_reload_fingerprint_and_graceful_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            chapter_path = tmp_path / "chapter.json"
            base: dict[str, Any] = {
                "meta": {"id": "watch_test", "name": "Version 1", "start_room": "start"},
                "rooms": {
                    "start": {"id": "start", "name": "Start", "desc": "Raum eins.", "exits": {}}
                },
                "objects": {},
                "npcs": [],
            }
            chapter_path.write_text(json.dumps(base), encoding="utf-8")

            fp1, count1 = compute_watch_fingerprint(str(chapter_path))
            self.assertGreaterEqual(count1, 1)
            res1 = reload_and_inspect(str(chapter_path))
            self.assertTrue(res1["ok"])
            self.assertEqual(res1["meta"]["name"], "Version 1")

            # Mutate file on disk -> fingerprint and payload must reflect change
            base["meta"]["name"] = "Version 2"
            base["rooms"]["start"]["desc"] = "Geänderte Beschreibung."
            chapter_path.write_text(json.dumps(base), encoding="utf-8")
            fp2, _ = compute_watch_fingerprint(str(chapter_path))
            self.assertNotEqual(fp1, fp2)
            res2 = reload_and_inspect(str(chapter_path))
            self.assertTrue(res2["ok"])
            self.assertEqual(res2["meta"]["name"], "Version 2")

            # Broken config surfaces cleanly as {"ok": False, "error": ...}
            chapter_path.write_text("{invalid json", encoding="utf-8")
            res_err = reload_and_inspect(str(chapter_path))
            self.assertFalse(res_err["ok"])
            self.assertIn("error", res_err)

    def test_http_server_endpoints_and_export_json(self) -> None:
        server = InspectorServer(
            ("127.0.0.1", 0),
            default_chapter="data.modules.test_lab.chapters.sandbox.config",
            default_sim_minutes=15,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address[:2]
        base_url = f"http://{host}:{port}"

        try:
            with urlopen(f"{base_url}/") as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("World &amp; Graph Inspector", html)

            with urlopen(f"{base_url}/api/modules") as resp:
                mods = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(mods["ok"])
                mod_ids = {m["module_id"] for m in mods["modules"]}
                self.assertIn("maupiti", mod_ids)
                self.assertIn("deep_zero", mod_ids)

            with urlopen(
                f"{base_url}/api/watch?chapter={quote('data.modules.test_lab.chapters.sandbox.config')}"
            ) as resp:
                watch = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(watch["ok"])
                self.assertTrue(watch["version"])

            with urlopen(
                f"{base_url}/api/inspect?chapter={quote('data.modules.test_lab.chapters.sandbox.config')}&sim_minutes=10"
            ) as resp:
                insp = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(insp["ok"])
                self.assertEqual(len(insp["simulation"]), 1)

            with self.assertRaises(HTTPError) as ctx:
                urlopen(f"{base_url}/../../etc/passwd")
            self.assertIn(ctx.exception.code, (403, 404))

            for bad_ep in (
                "/api/inspect?chapter=os",
                "/api/inspect?chapter=%2Fetc%2Fpasswd",
                "/api/watch?chapter=data%2Fconfig.json",
            ):
                with self.assertRaises(HTTPError) as bad_ctx:
                    urlopen(f"{base_url}{bad_ep}")
                self.assertEqual(bad_ctx.exception.code, 400)
                err_payload = json.loads(bad_ctx.exception.read().decode("utf-8"))
                self.assertFalse(err_payload["ok"])
        finally:
            server.shutdown()
            server.server_close()

        with tempfile.TemporaryDirectory() as tmpdir:
            export_path = Path(tmpdir) / "inspection.json"
            rc = inspector_main(
                ["--module", "test_lab", "--export-json", str(export_path)]
            )
            self.assertEqual(rc, 0)
            exported = json.loads(export_path.read_text(encoding="utf-8"))
            self.assertTrue(exported["ok"])
            self.assertGreaterEqual(exported["summary"]["rooms"], 5)


if __name__ == "__main__":
    unittest.main()
