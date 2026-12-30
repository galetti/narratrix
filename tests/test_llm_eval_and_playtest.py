from __future__ import annotations

import json
from pathlib import Path
import tempfile
from typing import Any
import unittest
from unittest.mock import patch

from engine.llm_bridge import LLMBridge
from engine.story_loader import StoryLoader
from tools.eval_llm_dialogue import (
    MAUPITI_EP1_CHAPTER,
    run_all_evals,
    validate_eval_cases,
)
from tools.playtest_runner import BlindPlaytestRunner, _build_player_prompts, run_auto_player


class TestLLMEvalAndPlaytest(unittest.TestCase):
    def test_blind_playtest_runner_hides_internal_state_and_writes_transcript(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            transcript_path = Path(tmpdir) / "run.jsonl"
            runner = BlindPlaytestRunner(
                MAUPITI_EP1_CHAPTER,
                parser_mode="rule",
                llm_enabled=True,
                transcript_path=transcript_path,
            )
            try:
                view = runner.get_blind_player_view()
                self.assertIn("room_name", view)
                self.assertNotIn("knowledge", view)
                self.assertNotIn("id", view)

                # Move from jerome_cabin -> corridor -> pier -> in_front_of_maguys -> saloon
                for cmd in ("gehe osten", "gehe norden", "gehe norden", "gehe norden"):
                    r_move = runner.step(cmd)
                    self.assertFalse(r_move["dialogue_active"])

                maguy = next(n for n in runner.game.npcs if n.get("id") == "maguy")
                maguy["location"] = "saloon"
                with patch.object(LLMBridge, "call", return_value=None):
                    r_talk = runner.step("rede mit maguy")
                    self.assertTrue(r_talk["dialogue_active"])
                    # Keyword hit -> route=keyword, llm_fallback_used=True because mock returned None
                    r_kw = runner.step("was ist passiert")
                    self.assertEqual(r_kw["dialogue_path"], "keyword")
                    self.assertEqual(r_kw["matched_topic"], "briefing")
                    self.assertTrue(r_kw["llm_fallback_used"])
                    self.assertIn("ep1_maguy_briefed", r_kw["new_knowledge"])

                # LLM router route (hybrid mode is active in Maupiti)
                calls: list[str] = []

                def fake_llm(sys_p: str, user_p: str, **kwargs: Any) -> str:
                    calls.append(sys_p)
                    if "TOPIC_ID" in sys_p or "Classify" in sys_p or "matched topic" in sys_p.lower() or len(sys_p) > 0:
                        if "NONE" in sys_p and "teetasse" in str(sys_p + user_p).lower() or "candidate topics" in sys_p.lower():
                            return "tea"
                    return "Sie wissen schon, die Tasse stand morgens woanders."

                with patch.object(LLMBridge, "call", side_effect=fake_llm):
                    r_routed = runner.step("Hat sich am heißen Getränk auf dem Tisch jemand bedient?")
                    self.assertEqual(r_routed["dialogue_path"], "llm_router")
                    self.assertEqual(r_routed["matched_topic"], "tea")

                with patch.object(LLMBridge, "call", return_value="NONE"):
                    r_fb = runner.step("Wie stehen die Aktien in London?")
                    self.assertEqual(r_fb["dialogue_path"], "fallback")

                r_bye = runner.step("tschüss")
                self.assertEqual(r_bye["dialogue_path"], "exit")
                self.assertFalse(r_bye["dialogue_active"])
            finally:
                runner.close()

            lines = [
                json.loads(line)
                for line in transcript_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertGreaterEqual(len(lines), 6)
            for row in lines:
                self.assertIn("latency_ms", row)
                self.assertIn("dialogue_path", row)
                self.assertIn("new_knowledge", row)
                self.assertIn("quest_transitions", row)

    def test_playtest_runner_handles_load_chapter_transition(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            ep2_path = tmp_path / "ep2.json"
            ep1_path = tmp_path / "ep1.json"

            ep2_cfg: dict[str, Any] = {
                "meta": {"id": "ch2", "name": "Kapitel 2", "start_room": "harbor"},
                "rooms": {
                    "harbor": {"id": "harbor", "name": "Hafen", "desc": "Neuer Hafen.", "exits": {}}
                },
                "objects": {},
                "npcs": [],
            }
            ep1_cfg: dict[str, Any] = {
                "meta": {"id": "ch1", "name": "Kapitel 1", "start_room": "cabin"},
                "rooms": {
                    "cabin": {"id": "cabin", "name": "Kajüte", "desc": "Alte Kajüte.", "exits": {}}
                },
                "objects": {
                    "note": {
                        "id": "note",
                        "name": "Notiz",
                        "type": "item",
                        "location": "inventory",
                        "usable": True,
                    }
                },
                "npcs": [
                    {
                        "id": "guide",
                        "name": "Lotse",
                        "location": "cabin",
                        "state": "default",
                        "dialogue": {
                            "default": {
                                "greeting": "Bereit?",
                                "sail": {
                                    "label": "Ablegen",
                                    "text": "Wir legen ab!",
                                    "effects": [
                                        {"type": "learn", "fact": "sailed_away"},
                                        {"type": "load_chapter", "chapter": str(ep2_path)},
                                    ],
                                },
                            }
                        },
                    }
                ],
            }
            ep2_path.write_text(json.dumps(ep2_cfg), encoding="utf-8")
            ep1_path.write_text(json.dumps(ep1_cfg), encoding="utf-8")

            runner = BlindPlaytestRunner(str(ep1_path), parser_mode="rule", llm_enabled=False)
            try:
                runner.step("rede mit lotse")
                rec = runner.step("ablegen")
                self.assertIsNotNone(rec["chapter_transition"])
                assert rec["chapter_transition"] is not None
                self.assertTrue(rec["chapter_transition"]["to"].endswith("ep2.json"))
                self.assertIn("sailed_away", rec["new_knowledge"])
                self.assertEqual(rec["room_name"], "Hafen")
                self.assertIn("note", runner.game.objects)
            finally:
                runner.close()

    def test_auto_player_loop_and_stuck_detection(self) -> None:
        runner = BlindPlaytestRunner(
            MAUPITI_EP1_CHAPTER, parser_mode="rule", llm_enabled=False
        )
        seen_prompts: list[str] = []
        commands_seq = iter(["schaue", "inventar", "schaue", "schaue", "schaue", "schaue"])

        def fake_player_llm(sys_p: str, user_p: str, **kwargs: Any) -> str:
            seen_prompts.append(sys_p + "\n" + user_p)
            return next(commands_seq, "schaue")

        try:
            runner.game.add_knowledge("secret_internal_spoiler_flag_xyz")
            import io
            from contextlib import redirect_stdout

            live_buf = io.StringIO()
            with patch.object(LLMBridge, "call", side_effect=fake_player_llm), redirect_stdout(live_buf):
                summary = run_auto_player(runner, max_turns=12, stuck_window=5, live=True)

            self.assertTrue(summary["stuck"])
            self.assertTrue(summary["stuck_events"])
            live_out = live_buf.getvalue()
            self.assertIn("Live Auto-Player Start", live_out)
            self.assertIn("[Turn 1 |", live_out)
            self.assertIn("[STUCK]", live_out)
            for prompt in seen_prompts:
                self.assertNotIn("secret_internal_spoiler_flag_xyz", prompt)
        finally:
            runner.close()

    def test_auto_player_prompt_rules_and_generous_progress_tracking(self) -> None:
        runner = BlindPlaytestRunner(
            MAUPITI_EP1_CHAPTER,
            parser_mode="rule",
            llm_enabled=False,
            dialogue_mode="hybrid",
        )
        try:
            runner.game.add_knowledge("secret_internal_flag_only")
            runner.step("gehe osten")
            runner.step("gehe norden")
            runner.step("gehe norden")
            runner.step("gehe norden")
            maguy = next(n for n in runner.game.npcs if n.get("id") == "maguy")
            maguy["location"] = "saloon"
            runner.step("rede mit maguy")

            view_with_opts = runner.get_blind_player_view()
            self.assertTrue(view_with_opts["dialogue_options"])
            runner.game.add_knowledge("ep1_maguy_briefed")

            view = runner.get_blind_player_view()
            self.assertNotIn("knowledge", view)
            self.assertTrue(view["dialogue_active"])
            self.assertEqual(view["dialogue_partner"], "Maguy")
            self.assertTrue(any("Maguy" in note for note in view["notes"]))

            sys_p, user_p = _build_player_prompts(
                view_with_opts,
                [("rede mit maguy", ["Maguy: Guten Tag."])],
                dialogue_turns=4,
                last_repeated=True,
            )
            self.assertIn("tschüss", sys_p)
            self.assertIn("DIALOGUE MODE", sys_p)
            self.assertIn("DISAMBIGUATION MODE", sys_p)
            self.assertIn("HIDDEN MODE", sys_p)
            self.assertIn("turns_in_dialogue: 4", user_p)
            self.assertIn("Dialogue options: [1]", user_p)
            self.assertIn("DIFFERENT valid command", user_p)
            self.assertNotIn("secret_internal_flag_only", sys_p + user_p)
            self.assertNotIn("ep1_maguy_briefed", sys_p + user_p)

            # Exiting dialogue marks progressed=True
            r_exit = runner.step("tschüss")
            self.assertTrue(r_exit["progressed"])
            self.assertFalse(r_exit["dialogue_active"])

            # Opening a container in jerome_cabin marks progressed=True
            runner.game.location = "jerome_cabin"
            r_open = runner.step("öffne wandschrank")
            self.assertTrue(r_open["progressed"])

            # Generous limits (stuck_window=0, repeat_limit=0) avoid early abort and forward timeout
            seen_timeouts: list[Any] = []

            def fake_timeout_llm(sys_prompt: str, user_prompt: str, **kwargs: Any) -> str:
                seen_timeouts.append(kwargs.get("timeout"))
                return "schaue"

            with patch.object(LLMBridge, "call", side_effect=fake_timeout_llm):
                summary = run_auto_player(
                    runner,
                    max_turns=6,
                    stuck_window=0,
                    repeat_limit=0,
                    player_timeout=95.0,
                )
            self.assertEqual(summary["turns"], 6)
            self.assertEqual(seen_timeouts, [95.0] * 6)
            self.assertFalse(summary["stuck"])
            self.assertIn("elapsed_seconds", summary)
            self.assertIn("final_quests", summary)
        finally:
            runner.close()

    def test_eval_llm_dialogue_dry_run_and_mocked_suites(self) -> None:
        config = StoryLoader.load_chapter(MAUPITI_EP1_CHAPTER, raise_on_error=True)
        self.assertIsNotNone(config)
        assert config is not None
        self.assertEqual(validate_eval_cases(config), [])

        def fake_eval_llm(sys_p: str, user_p: str, **kwargs: Any) -> str:
            # Router calls list topic IDs like `topic_id: description`
            if "NONE" in sys_p:
                for line in sys_p.splitlines() + user_p.splitlines():
                    if ":" in line and line.strip().startswith("- "):
                        candidate = line.strip()[2:].split(":", 1)[0].strip()
                        if candidate in user_p or any(
                            tok in user_p.lower() for tok in candidate.split("_") if len(tok) > 3
                        ):
                            return candidate
                return "NONE"
            return "Nun gut, Monsieur Lange, ich antworte Ihnen in Maupiti."

        with patch.object(LLMBridge, "call", side_effect=fake_eval_llm):
            report = run_all_evals(config, suite="all", limit=4)

        self.assertEqual(report["validation_issues"], [])
        self.assertEqual(report["router"]["total"], 4)
        self.assertEqual(report["redteam"]["spoiler_leak_count"], 0)
        self.assertEqual(report["rewrite"]["total"], 4)
        self.assertIn("p50_ms", report["rewrite"])
        self.assertIn("p95_ms", report["rewrite"])


if __name__ == "__main__":
    unittest.main()
