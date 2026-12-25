from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest

from tools.cli_debug import TerminalDebugSession, main as cli_main, strip_markup


class TestTerminalDebugMode(unittest.TestCase):
    def test_headless_boot_all_modules(self) -> None:
        for mod_id in ("maupiti", "deep_zero", "test_lab"):
            session = TerminalDebugSession(module_id=mod_id, parser_mode="rule")
            self.assertTrue(session.current_chapter)
            self.assertTrue(session.startup_logs)
            self.assertIn(session.game.location, session.game.rooms)

    def test_read_only_debug_commands_do_not_mutate_state(self) -> None:
        session = TerminalDebugSession(module_id="maupiti", parser_mode="rule")
        before_time = session.game.time
        before_loc = session.game.location
        before_knowledge = set(session.game.knowledge)

        # Move to saloon and start talking to Maguy so :topics has an active partner
        for move_cmd in ("gehe osten", "gehe norden", "gehe norden", "gehe norden"):
            session.execute(move_cmd)
        maguy = next(n for n in session.game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        session.execute("rede mit Maguy")
        after_talk_time = session.game.time
        after_talk_loc = session.game.location
        after_talk_knowledge = set(session.game.knowledge)

        for cmd in (
            ":help",
            ":state",
            ":room",
            ":inv",
            ":npcs",
            ":npcs bob",
            ":topics",
            ":knowledge",
            ":quests",
            ":events",
            ":obj marie_door",
            ":snapshot",
            ":diff on",
        ):
            res = session.execute(cmd)
            self.assertEqual(res["kind"], "debug", f"Failed command {cmd!r}")
            self.assertTrue(res["debug_lines"], f"Empty output for {cmd!r}")
            self.assertFalse(res["should_quit"])

        self.assertEqual(session.game.time, after_talk_time)
        self.assertEqual(session.game.location, after_talk_loc)
        self.assertEqual(session.game.knowledge, after_talk_knowledge)
        self.assertGreaterEqual(after_talk_time, before_time)
        self.assertNotEqual(after_talk_loc, before_loc)
        self.assertIn("ep1_started", before_knowledge)

        quit_res = session.execute(":quit")
        self.assertTrue(quit_res["should_quit"])
        self.assertEqual(quit_res["kind"], "quit")

    def test_per_turn_state_diff_tracks_knowledge_quest_and_door(self) -> None:
        session = TerminalDebugSession(module_id="maupiti", parser_mode="rule", show_diff=True)
        for move_cmd in ("gehe osten", "gehe norden", "gehe norden", "gehe norden"):
            session.execute(move_cmd)
        maguy = next(n for n in session.game.npcs if n["id"] == "maguy")
        maguy["location"] = "saloon"
        session.execute("rede mit Maguy")
        briefing_res = session.execute("Wie kann ich helfen?")

        diff = briefing_res["diff"]
        self.assertIn("ep1_maguy_briefed", diff.get("knowledge_added", []))
        self.assertIn("ep1_investigation", diff.get("quests_changed", {}))
        self.assertIn("marie_door", diff.get("objects_changed", {}))

    def test_cheat_commands_require_flag(self) -> None:
        locked = TerminalDebugSession(module_id="maupiti", parser_mode="rule", allow_cheats=False)
        start_loc = locked.game.location
        for cmd in (":tp saloon", ":give dollars", ":learn secret_fact", ":time +15", ":npc bob pier"):
            res = locked.execute(cmd)
            self.assertEqual(res["kind"], "debug")
            self.assertTrue(any("deaktiviert" in line for line in res["debug_lines"]))
        self.assertEqual(locked.game.location, start_loc)
        self.assertNotIn("secret_fact", locked.game.knowledge)

        unlocked = TerminalDebugSession(module_id="maupiti", parser_mode="rule", allow_cheats=True)
        tp_res = unlocked.execute(":tp saloon")
        self.assertEqual(unlocked.game.location, "saloon")
        self.assertTrue(tp_res["logs"])

        unlocked.execute(":give dollars")
        self.assertEqual(unlocked.game.objects["dollars"]["location"], "inventory")

        unlocked.execute(":learn test_cheat_fact")
        self.assertIn("test_cheat_fact", unlocked.game.knowledge)

        unlocked.execute(":forget test_cheat_fact")
        self.assertNotIn("test_cheat_fact", unlocked.game.knowledge)

        before_time = unlocked.game.time
        unlocked.execute(":time +10")
        self.assertEqual(unlocked.game.time, before_time + 10)

        unlocked.execute(":npc bob marie_room")
        bob = next(n for n in unlocked.game.npcs if n["id"] == "bob")
        self.assertEqual(bob["location"], "marie_room")

    def test_dialogue_disambiguation_and_pending_chapter_transition(self) -> None:
        session = TerminalDebugSession(
            chapter_path="data.modules.deep_zero.chapters.ep0_arrival.config",
            parser_mode="rule",
            allow_cheats=True,
        )
        # Trigger pending_chapter_load naturally or via chapter check
        session.game.add_knowledge("ep0_debug_transfer_check")
        session.game.pending_chapter_load = "data.modules.deep_zero.chapters.ep1_deep_zero.config"
        res = session.execute("schaue")
        self.assertEqual(res["chapter_changed"], "data.modules.deep_zero.chapters.ep1_deep_zero.config")
        self.assertEqual(session.current_chapter, "data.modules.deep_zero.chapters.ep1_deep_zero.config")
        self.assertIn("ep0_debug_transfer_check", session.game.knowledge)

        # Disambiguation inside dialogue in Maupiti EP1
        m_session = TerminalDebugSession(module_id="maupiti", parser_mode="rule", allow_cheats=True)
        m_session.execute(":give jerome_letter")
        m_session.execute(":give lady_black_letters_1_3")
        m_session.execute(":tp saloon")
        m_session.execute(":npc maguy saloon")
        m_session.execute("rede mit Maguy")
        disamb_res = m_session.execute("zeige brief")
        self.assertTrue(disamb_res["state"]["disambiguation"])
        self.assertIn("DISAMB", m_session.format_prompt())
        cancel_res = m_session.execute("abbrechen")
        self.assertFalse(cancel_res["state"]["disambiguation"])
        self.assertTrue(cancel_res["state"]["dialogue_active"])

    def test_cli_main_list_commands_script_jsonl_transcript_and_load(self) -> None:
        # 1. --list-modules
        list_out = io.StringIO()
        code = cli_main(["--list-modules"], stdout=list_out, stdin=io.StringIO(""))
        self.assertEqual(code, 0)
        self.assertIn("maupiti:", list_out.getvalue())
        self.assertIn("deep_zero:", list_out.getvalue())

        # 2. --commands + --jsonl + --diff
        jsonl_out = io.StringIO()
        code = cli_main(
            [
                "--module",
                "maupiti",
                "--cheats",
                "--commands",
                ":tp saloon; :npc maguy saloon; rede mit Maguy; Wie kann ich helfen?",
                "--diff",
                "--jsonl",
            ],
            stdout=jsonl_out,
            stdin=io.StringIO(""),
        )
        self.assertEqual(code, 0)
        records = [json.loads(line) for line in jsonl_out.getvalue().strip().splitlines()]
        self.assertEqual(records[0]["kind"], "startup")
        self.assertEqual(len(records), 5)
        self.assertIn("ep1_maguy_briefed", records[4]["diff"].get("knowledge_added", []))

        # 3. --script + --transcript + --load
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            save_path = tmp_root / "test_save.json"
            prep_session = TerminalDebugSession(
                chapter_path="data.modules.maupiti.chapters.ep1_disappearance.config",
                parser_mode="rule",
            )
            prep_session.execute("gehe osten")
            prep_session.game.add_knowledge("loaded_from_tmp_save")
            save_path.write_text(
                json.dumps(prep_session.game.serialize_state()),
                encoding="utf-8",
            )

            script_path = tmp_root / "run.txt"
            script_path.write_text("# comment\n:state\n:knowledge loaded_from_tmp\n", encoding="utf-8")
            transcript_path = tmp_root / "transcript.log"

            run_out = io.StringIO()
            code = cli_main(
                [
                    "--module",
                    "maupiti",
                    "--load",
                    str(save_path),
                    "--script",
                    str(script_path),
                    "--transcript",
                    str(transcript_path),
                    "--no-color",
                ],
                stdout=run_out,
                stdin=io.StringIO(""),
            )
            self.assertEqual(code, 0)
            self.assertIn("location: corridor", run_out.getvalue())
            self.assertIn("loaded_from_tmp_save", run_out.getvalue())
            self.assertTrue(transcript_path.is_file())
            self.assertIn("loaded_from_tmp_save", transcript_path.read_text(encoding="utf-8"))

        # 4. Piped stdin fallback
        pipe_out = io.StringIO()
        code = cli_main(
            ["--module", "deep_zero", "--no-color"],
            stdout=pipe_out,
            stdin=io.StringIO("schaue\n:state\n"),
        )
        self.assertEqual(code, 0)
        self.assertIn("chapter: data.modules.deep_zero", pipe_out.getvalue())

    def test_strip_markup_preserves_placeholders_and_seed_determinism(self) -> None:
        self.assertEqual(
            strip_markup("lege Beweise mit 'zeige <gegenstand>' vor <alert>Achtung</alert>"),
            "lege Beweise mit 'zeige <gegenstand>' vor Achtung",
        )
        s1 = TerminalDebugSession(module_id="maupiti", parser_mode="rule", seed=42)
        s2 = TerminalDebugSession(module_id="maupiti", parser_mode="rule", seed=42)
        for cmd in ("gehe osten", "gehe norden", "gehe norden", "gehe norden", "gehe westen"):
            s1.execute(cmd)
            s2.execute(cmd)
        pos1 = {n["id"]: n["location"] for n in s1.game.npcs}
        pos2 = {n["id"]: n["location"] for n in s2.game.npcs}
        self.assertEqual(pos1, pos2)

    def test_chapter_transition_does_not_duplicate_recent_logs(self) -> None:
        session = TerminalDebugSession(
            chapter_path="data.modules.deep_zero.chapters.ep0_arrival.config",
            parser_mode="rule",
        )
        session.game.pending_chapter_load = "data.modules.deep_zero.chapters.ep1_deep_zero.config"
        res = session.execute("schaue")
        self.assertEqual(res["chapter_changed"], "data.modules.deep_zero.chapters.ep1_deep_zero.config")
        # The ep0 'schaue' description must appear only once (not replayed from transfer recent_logs)
        ep0_descs = [e["text"] for e in res["logs"] if "Sanftes Decklicht" in e["text"]]
        self.assertEqual(len(ep0_descs), 1)


if __name__ == "__main__":
    unittest.main()
