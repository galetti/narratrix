from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import re
import sys
import time
from typing import Any, TextIO

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.action_dispatcher import ActionDispatcher
from engine.constants import ATTR_NAME
from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.llm_bridge import LLMBridge
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.story_loader import StoryLoader
from engine.strings import Texts
from engine.ui.config import load_system_config

_COMMAND_SPLIT_RE = re.compile(r"[;\n]+")
_CMD_WS_RE = re.compile(r"\s+")
_MAX_PROMPT_HISTORY: int = 8


def _normalize_cmd(text: str) -> str:
    return _CMD_WS_RE.sub(" ", text.strip().lower())


def _extract_player_command(raw_reply: str | None) -> str | None:
    if not raw_reply:
        return None
    cleaned = raw_reply.strip().strip("`").strip()
    if not cleaned:
        return None
    first_line = cleaned.splitlines()[0].strip()
    if first_line.startswith(">"):
        first_line = first_line[1:].strip()
    for prefix in ("Befehl:", "Kommando:", "Command:", "Eingabe:"):
        if first_line.lower().startswith(prefix.lower()):
            first_line = first_line[len(prefix) :].strip()
    return first_line.strip("\"' ") or None


class BlindPlaytestRunner:
    """Headless playtest runner exposing strictly blind player-visible state."""

    def __init__(
        self,
        target: str,
        *,
        parser_mode: str = "AUTO",
        llm_enabled: bool | None = None,
        llm_model: str | None = None,
        llm_url: str | None = None,
        dialogue_mode: str | None = None,
        transcript_path: Path | None = None,
    ) -> None:
        self.sys_config: dict[str, dict[str, Any]] = load_system_config()
        self.parser_mode: str = str(parser_mode or "AUTO").upper()
        self.llm_enabled_override: bool | None = llm_enabled
        self.llm_model_override: str | None = llm_model
        self.llm_url_override: str | None = llm_url
        self.dialogue_mode_override: str | None = (
            str(dialogue_mode).strip().lower() if dialogue_mode else None
        )
        self.transcript_path: Path | None = transcript_path
        self._transcript_file: TextIO | None = None
        if self.transcript_path is not None:
            self.transcript_path.parent.mkdir(parents=True, exist_ok=True)
            self._transcript_file = self.transcript_path.open("w", encoding="utf-8")

        self.chapter_source: str = StoryLoader.resolve_start_chapter(target)
        self.chapters_visited: list[str] = []
        self.turn_counter: int = 0
        self.game: GameState
        self.parser: RuleBasedParser | SpacyParser
        self._load_chapter(self.chapter_source, transfer_state=None, run_initial_look=True)

    def close(self) -> None:
        """Close open transcript handles cleanly."""
        if self._transcript_file is not None:
            self._transcript_file.flush()
            self._transcript_file.close()
            self._transcript_file = None

    def _build_parser(self, game: GameState) -> RuleBasedParser | SpacyParser:
        mode = self.parser_mode
        if mode == "AUTO":
            mode = str(self.sys_config.get("system", {}).get("parser_mode", "SPACY")).upper()
        if mode == "SPACY":
            spacy_parser = SpacyParser(game)
            if spacy_parser.available:
                return spacy_parser
        return RuleBasedParser(game)

    def _load_chapter(
        self,
        chapter_source: str,
        *,
        transfer_state: dict[str, Any] | None,
        run_initial_look: bool,
    ) -> list[dict[str, Any]]:
        resolved = StoryLoader.resolve_start_chapter(chapter_source)
        cfg = StoryLoader.load_chapter(resolved, raise_on_error=True)
        if cfg is None:
            raise ValueError(f"Kapitel '{resolved}' konnte nicht geladen werden.")

        cfg = copy.deepcopy(cfg)
        sys_sec = self.sys_config.get("system", {})
        game_sec = self.sys_config.get("game", {})
        cfg["use_llm_dialogue"] = (
            self.llm_enabled_override
            if self.llm_enabled_override is not None
            else bool(sys_sec.get("llm_enabled", False))
        )
        if self.dialogue_mode_override in {"freeform", "hybrid", "menu"}:
            cfg.setdefault("settings", {})["dialogue_mode"] = self.dialogue_mode_override
        cfg["language"] = str(game_sec.get("language", cfg.get("language", "de")))
        cfg["show_knowledge_notifications"] = bool(
            sys_sec.get(
                "show_knowledge_notifications",
                game_sec.get("show_knowledge_notifications", False),
            )
        )
        cfg["llm_url"] = self.llm_url_override or sys_sec.get("llm_url")
        cfg["llm_model"] = self.llm_model_override or sys_sec.get("llm_model")
        for key in (
            "llm_api_key",
            "llm_fallback_url",
            "llm_fallback_model",
            "llm_fallback_api_key",
            "llm_providers",
        ):
            if sys_sec.get(key):
                cfg[key] = sys_sec.get(key)

        self.game = GameState(cfg, transfer_state=transfer_state)
        self.chapter_source = resolved
        if resolved not in self.chapters_visited:
            self.chapters_visited.append(resolved)
        self.parser = self._build_parser(self.game)
        if run_initial_look:
            start_idx = len(self.game.logs)
            ActionDispatcher.dispatch(self.game, "look", [])
            return [dict(entry) for entry in self.game.logs[start_idx:]]
        return []

    def get_blind_player_view(
        self, recent_logs: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """Return strictly player-visible state without internal IDs or knowledge flags."""
        with self.game.lock:
            room = self.game.rooms.get(self.game.location, {})
            is_dark = self.game.is_room_dark(self.game.location)
            present_npcs: list[str] = []
            if not is_dark:
                for npc in self.game.npcs:
                    if npc.get("location") != self.game.location:
                        continue
                    if npc.get("alive") is False or npc.get("incapacitated"):
                        continue
                    present_npcs.append(
                        self.game.ai.get_display_name(npc)
                        if hasattr(self.game, "ai")
                        else str(npc.get(ATTR_NAME, ""))
                    )
            partner_name: str | None = None
            dialogue_options: list[str] = []
            if self.game.dialogue_active and self.game.dialogue_partner:
                partner_name = str(self.game.dialogue_partner.get(ATTR_NAME, ""))
                if hasattr(self.game, "dialogue_system"):
                    visible_topics, _ = self.game.dialogue_system.get_visible_topics(
                        self.game.dialogue_partner
                    )
                    for idx, (topic_key, entry) in enumerate(visible_topics, start=1):
                        label = (
                            str(entry.get("label", topic_key))
                            if isinstance(entry, dict)
                            else topic_key.capitalize()
                        )
                        dialogue_options.append(f"[{idx}] {label}")

            if recent_logs is None:
                logs_src = list(self.game.logs[-6:])
            else:
                logs_src = list(recent_logs)

            disambiguation_options: list[str] = []
            if self.game.disambiguation:
                disambiguation_options = [
                    str(c.get(ATTR_NAME, ""))
                    for c in self.game.disambiguation.get("candidates", [])
                ]

            hidden_in_name: str | None = None
            if self.game.hidden_in:
                hide_obj = self.game.objects.get(self.game.hidden_in)
                hidden_in_name = (
                    str(hide_obj.get(ATTR_NAME, self.game.hidden_in))
                    if hide_obj
                    else str(self.game.hidden_in)
                )

            inv_table = self.game.build_inventory_table()
            inventory_items = (
                [str(row.get("item", "")) for row in inv_table.get("rows", [])]
                if not inv_table.get("empty", True)
                else []
            )

            knowledge_notes = self.game.config.get("knowledge_notes", {})
            notes: list[str] = []
            if isinstance(knowledge_notes, dict):
                for fact_key in sorted(self.game.knowledge):
                    note_txt = knowledge_notes.get(fact_key)
                    if isinstance(note_txt, str) and note_txt.strip():
                        notes.append(note_txt.strip())

            exits = [
                Texts.direction_name(d)
                for d in self.game.get_visible_exits(self.game.location)
            ]

            return {
                "room_name": str(room.get(ATTR_NAME, self.game.location)),
                "time_display": self.game.format_time_display(),
                "weather": str(self.game.weather),
                "dialogue_active": bool(self.game.dialogue_active),
                "dialogue_partner": partner_name,
                "dialogue_options": dialogue_options,
                "disambiguation_active": bool(self.game.disambiguation),
                "disambiguation_options": disambiguation_options,
                "hidden_in": hidden_in_name,
                "exits": exits,
                "present_npcs": present_npcs,
                "inventory_items": inventory_items,
                "notes": notes,
                "game_over": bool(self.game.game_over),
                "recent_logs": [
                    {"type": str(entry.get("type", "info")), "text": str(entry.get("text", ""))}
                    for entry in logs_src
                ],
            }

    def _quest_summary_snapshot(self) -> dict[str, tuple[Any, Any, Any]]:
        if not hasattr(self.game, "quests") or not hasattr(self.game.quests, "states"):
            return {}
        return {
            qid: (st.get("status"), st.get("stage"), st.get("outcome"))
            for qid, st in self.game.quests.states.items()
        }

    def _held_item_ids(self) -> set[str]:
        return {
            oid
            for oid, obj in self.game.objects.items()
            if CommonHandler.is_held_by_player(self.game, obj)
        }

    def step(self, raw_command: str) -> dict[str, Any]:
        """Execute one player command and return structured transcript + telemetry."""
        command = raw_command.strip()
        if not command:
            return {
                "turn": self.turn_counter,
                "chapter": self.chapter_source,
                "input": raw_command,
                "responses": [],
                "latency_ms": 0.0,
                "dialogue_active": bool(self.game.dialogue_active),
                "dialogue_path": None,
                "matched_topic": None,
                "llm_fallback_used": False,
                "new_knowledge": [],
                "quest_transitions": [],
                "chapter_transition": None,
                "room_name": self.get_blind_player_view([])["room_name"],
                "time_display": self.game.format_time_display(),
                "game_over": bool(self.game.game_over),
            }

        self.turn_counter += 1
        pre_log_idx = len(self.game.logs)
        pre_knowledge = set(self.game.knowledge)
        pre_quests = self._quest_summary_snapshot()
        pre_chapter = self.chapter_source
        pre_room = self.game.location
        pre_inventory = self._held_item_ids()
        pre_dialogue = bool(self.game.dialogue_active)
        pre_hidden = self.game.hidden_in
        pre_obj_states = {
            oid: (
                bool(o.get("is_open", False)),
                bool(o.get("is_locked", False)),
                str(o.get("state", "normal")),
                bool(o.get("lit", False)),
            )
            for oid, o in self.game.objects.items()
        }
        if hasattr(self.game, "dialogue_system"):
            self.game.dialogue_system.last_route_info = None

        t0 = time.perf_counter()
        with self.game.lock:
            in_dialogue = bool(self.game.dialogue_active)
            in_disambig = bool(self.game.disambiguation)

        if in_dialogue:
            ActionDispatcher.dialogue_step(self.game, command)
        elif in_disambig:
            ActionDispatcher.dispatch(self.game, "disambiguate", [command])
        else:
            self.parser.parse(command)

        if len(self.game.logs) < pre_log_idx:
            new_logs = [dict(self.game.logs[-1])] if self.game.logs else []
        else:
            new_logs = [dict(entry) for entry in self.game.logs[pre_log_idx:]]
            if not new_logs and self.game.logs and self.game.logs[-1].get("text") == Texts.UNDO_SUCCESS:
                new_logs = [dict(self.game.logs[-1])]
        route_info = (
            dict(self.game.dialogue_system.last_route_info)
            if hasattr(self.game, "dialogue_system")
            and isinstance(self.game.dialogue_system.last_route_info, dict)
            else None
        )
        post_knowledge = set(self.game.knowledge)
        post_quests = self._quest_summary_snapshot()
        post_room = self.game.location
        post_inventory = self._held_item_ids()
        post_dialogue = bool(self.game.dialogue_active)
        post_hidden = self.game.hidden_in
        post_obj_states = {
            oid: (
                bool(o.get("is_open", False)),
                bool(o.get("is_locked", False)),
                str(o.get("state", "normal")),
                bool(o.get("lit", False)),
            )
            for oid, o in self.game.objects.items()
        }

        chapter_transition: dict[str, str] | None = None
        with self.game.lock:
            pending_chapter = self.game.pending_chapter_load
        if pending_chapter:
            transfer = self.game.export_transfer_state()
            trans_logs = self._load_chapter(
                pending_chapter,
                transfer_state=transfer,
                run_initial_look=True,
            )
            new_logs.extend(trans_logs)
            chapter_transition = {"from": pre_chapter, "to": self.chapter_source}
            post_knowledge = post_knowledge | set(self.game.knowledge)
            post_quests = self._quest_summary_snapshot()

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        quest_transitions: list[dict[str, Any]] = []
        for qid in sorted(set(pre_quests) | set(post_quests)):
            before_q = pre_quests.get(qid)
            after_q = post_quests.get(qid)
            if before_q != after_q:
                quest_transitions.append(
                    {
                        "quest": qid,
                        "from": list(before_q) if before_q else None,
                        "to": list(after_q) if after_q else None,
                    }
                )

        blind_view = self.get_blind_player_view(new_logs)
        progressed = bool(
            (post_knowledge - pre_knowledge)
            or quest_transitions
            or chapter_transition
            or (post_room != pre_room)
            or (post_inventory != pre_inventory)
            or (post_dialogue != pre_dialogue)
            or (post_hidden != pre_hidden)
            or (post_obj_states != pre_obj_states)
            or (route_info and route_info.get("path") in {"keyword", "llm_router", "menu_index"})
        )

        record: dict[str, Any] = {
            "turn": self.turn_counter,
            "chapter": self.chapter_source,
            "input": command,
            "responses": [entry["text"] for entry in blind_view["recent_logs"]],
            "latency_ms": latency_ms,
            "dialogue_active": blind_view["dialogue_active"],
            "dialogue_path": route_info.get("path") if route_info else None,
            "matched_topic": route_info.get("topic") if route_info else None,
            "llm_fallback_used": bool(route_info.get("llm_fallback_used", False))
            if route_info
            else False,
            "new_knowledge": sorted(post_knowledge - pre_knowledge),
            "quest_transitions": quest_transitions,
            "chapter_transition": chapter_transition,
            "room_name": blind_view["room_name"],
            "time_display": blind_view["time_display"],
            "game_over": blind_view["game_over"],
            "progressed": progressed,
            "blind_view": blind_view,
        }
        if self._transcript_file is not None:
            self._transcript_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._transcript_file.flush()
        return record


def _build_player_prompts(
    blind_view: dict[str, Any],
    history: list[tuple[str, list[str]]],
    *,
    dialogue_turns: int = 0,
    last_repeated: bool = False,
) -> tuple[str, str]:
    system_prompt = (
        "You are an autonomous playtester solving a German text adventure blindly. "
        "You have NO access to internal IDs or walkthroughs — rely strictly on rooms, "
        "objects, exits, notes, and NPC dialogue. "
        "Output ONLY ONE short German command or dialogue line (no explanations, no markdown, no quotes).\n\n"
        "GAMEPLAY RULES BY MODE:\n"
        "1. DIALOGUE MODE (when 'Dialogue active: True'):\n"
        "   - Movement/world commands ('gehe', 'norden', 'schaue', 'nimm', 'öffne') DO NOT WORK in dialogue.\n"
        "   - If numbered 'Dialogue options' are shown, you can reply with the option number ('1', '2', ...), "
        "ask a short German question, use 'zeige <gegenstand>', 'notizen', OR end the conversation.\n"
        "   - HOW TO EXIT DIALOGUE: Type exactly 'tschüss' (or 'bye') to leave the conversation and explore again!\n"
        "   - Never stay stuck in dialogue: after 2-4 questions or if an NPC repeats themselves, output 'tschüss'.\n"
        "2. DISAMBIGUATION MODE (when 'Disambiguation active: True'):\n"
        "   - Reply ONLY with the choice number ('1', '2', ...), the exact object name, or 'stop' to cancel.\n"
        "3. HIDDEN MODE (when 'Hidden in' is not none):\n"
        "   - Most actions are blocked while hiding. Use 'schaue', 'lausche', 'warte', or type 'raus' to come out.\n"
        "4. EXPLORATION MODE:\n"
        "   - Move using visible exit directions (e.g. 'norden', 'süden', 'osten', 'westen', "
        "'nordosten', 'südosten', 'nordwesten', 'südwesten', 'hoch', 'runter').\n"
        "   - Inspect & interact: 'schaue', 'untersuche <objekt>', 'lies <objekt>', 'nimm <objekt>', "
        "'öffne <objekt>', 'schließe <objekt>', 'benutze <gegenstand> mit <objekt>', "
        "'gib <gegenstand> an <person>', 'schalte <objekt> ein', 'schalte <objekt> aus'.\n"
        "   - Investigation & stealth: 'rede mit <person>', 'spähe durch <fenster>', 'lausche', "
        "'lausche an <tür> mit <glas>', 'verstecke unter <objekt>', 'warte <minuten>', "
        "'warte bis HH:MM', 'inventar', 'notizen'.\n"
        "   - Closed doors: If movement says 'versperrt durch: <tür>', open it first with 'öffne <tür>'.\n"
        "   - Tip: In private rooms, close containers/doors ('schließe <objekt>') before the owner returns."
    )
    hist_lines: list[str] = []
    for cmd, resps in history[-_MAX_PROMPT_HISTORY:]:
        summary = " | ".join(r.strip() for r in resps[:3] if r.strip())
        hist_lines.append(f"> {cmd}\n{summary[:160]}")

    recent_text = "\n".join(
        f"[{entry['type']}] {entry['text']}" for entry in blind_view.get("recent_logs", [])
    )
    inv_items = blind_view.get("inventory_items") or []
    notes = blind_view.get("notes") or []
    dialogue_opts = blind_view.get("dialogue_options") or []
    disambig_opts = blind_view.get("disambiguation_options") or []
    coaching_hints: list[str] = []
    if blind_view.get("dialogue_active") and dialogue_turns >= 4:
        coaching_hints.append(
            "You have been in this conversation for several turns — output 'tschüss' now unless you have a brand-new question or item to show ('zeige <objekt>')."
        )
    if last_repeated:
        coaching_hints.append(
            "Your previous command repeated or made no progress — choose a DIFFERENT valid command (or 'tschüss' if in dialogue)."
        )

    user_prompt = (
        f"Current room: {blind_view.get('room_name')}\n"
        f"Time: {blind_view.get('time_display')} | Weather: {blind_view.get('weather')}\n"
        f"Visible exits: {', '.join(blind_view.get('exits') or []) or 'none'}\n"
        f"Visible NPCs: {', '.join(blind_view.get('present_npcs') or []) or 'none'}\n"
        f"Inventory: {', '.join(inv_items) or 'empty'}\n"
        f"Known notes (latest): {' | '.join(notes[-8:]) or 'none'}\n"
        f"Dialogue active: {blind_view.get('dialogue_active')} "
        f"(partner: {blind_view.get('dialogue_partner') or 'none'}, turns_in_dialogue: {dialogue_turns})\n"
        f"Dialogue options: {', '.join(dialogue_opts) or 'none'}\n"
        f"Disambiguation active: {blind_view.get('disambiguation_active')} "
        f"(options: {', '.join(f'{i}:{o}' for i, o in enumerate(disambig_opts, 1)) or 'none'})\n"
        f"Hidden in: {blind_view.get('hidden_in') or 'none'}\n\n"
        f"Recent output:\n{recent_text or '(none)'}\n\n"
        f"Recent turn history:\n" + ("\n".join(hist_lines) if hist_lines else "(start of game)") + "\n\n"
        + ("Hints: " + " ".join(coaching_hints) + "\n\n" if coaching_hints else "")
        + "Next command:"
    )
    return system_prompt, user_prompt


def _format_live_turn(rec: dict[str, Any]) -> str:
    """Format a single turn record for real-time terminal observation."""
    header = (
        f"\n[Turn {rec.get('turn', 0)} | {rec.get('time_display', '--:--')} | "
        f"{rec.get('room_name', '?')}] > {rec.get('input', '')}"
    )
    route_tag = ""
    dpath = rec.get("dialogue_path")
    if dpath:
        topic = rec.get("matched_topic")
        route_tag = f"  [{dpath} -> {topic}]" if topic else f"  [{dpath}]"
    lines = [header + route_tag]
    for line in rec.get("responses") or []:
        lines.append(f"  {line}")
    new_knowledge = rec.get("new_knowledge") or []
    if new_knowledge:
        lines.append(f"  [+Wissen: {', '.join(new_knowledge)}]")
    for qtr in rec.get("quest_transitions") or []:
        lines.append(f"  [Quest {qtr.get('quest')}: {qtr.get('from')} -> {qtr.get('to')}]")
    chap_tr = rec.get("chapter_transition")
    if isinstance(chap_tr, dict):
        lines.append(f"  [Kapitelwechsel: {chap_tr.get('from')} -> {chap_tr.get('to')}]")
    return "\n".join(lines)


def run_auto_player(
    runner: BlindPlaytestRunner,
    *,
    max_turns: int = 80,
    stuck_window: int = 10,
    repeat_limit: int = 4,
    player_url: str | None = None,
    player_model: str | None = None,
    player_api_key: str | None = None,
    player_timeout: float = 120.0,
    live: bool = False,
) -> dict[str, Any]:
    """Run an autonomous LLM player over ``BlindPlaytestRunner`` with stuck detection."""
    run_start = time.perf_counter()
    initial_view = runner.get_blind_player_view(runner.game.logs[-6:])
    history: list[tuple[str, list[str]]] = []
    stuck_events: list[dict[str, Any]] = []
    stagnant_turns = 0
    dialogue_turns = 0
    last_repeated = False
    recent_norm_cmds: list[str] = []
    records: list[dict[str, Any]] = []

    current_view = initial_view
    if live:
        print(
            f"=== Live Auto-Player Start | {current_view.get('room_name', '?')} "
            f"({current_view.get('time_display', '--:--')}) ===",
            flush=True,
        )
        for entry in current_view.get("recent_logs", []):
            print(f"  {entry.get('text', '')}", flush=True)
    for _ in range(max(1, int(max_turns))):
        if runner.game.game_over:
            break
        if current_view.get("dialogue_active"):
            dialogue_turns += 1
        else:
            dialogue_turns = 0

        sys_prompt, user_prompt = _build_player_prompts(
            current_view,
            history,
            dialogue_turns=dialogue_turns,
            last_repeated=last_repeated,
        )
        cmd: str | None = None
        for attempt in range(3):
            if attempt > 0:
                LLMBridge.reset_cooldowns()
            raw_cmd = LLMBridge.call(
                sys_prompt,
                user_prompt,
                api_url=player_url or runner.game.config.get("llm_url"),
                model=player_model or runner.game.config.get("llm_model"),
                api_key=player_api_key or runner.game.config.get("llm_api_key"),
                temperature=0.3,
                max_tokens=64,
                timeout=player_timeout,
            )
            cmd = _extract_player_command(raw_cmd)
            if cmd:
                break
        if not cmd:
            stuck_events.append(
                {
                    "turn": runner.turn_counter + 1,
                    "room_name": current_view["room_name"],
                    "reason": "Spieler-LLM lieferte keinen gültigen Befehl.",
                    "recent_commands": [c for c, _ in history[-5:]],
                }
            )
            break

        rec = runner.step(cmd)
        records.append(rec)
        if live:
            print(_format_live_turn(rec), flush=True)
        history.append((cmd, rec["responses"]))
        current_view = rec["blind_view"]

        norm = _normalize_cmd(cmd)
        last_repeated = bool(recent_norm_cmds and recent_norm_cmds[-1] == norm) or not rec["progressed"]
        recent_norm_cmds.append(norm)
        if rec["progressed"]:
            stagnant_turns = 0
        else:
            stagnant_turns += 1

        if (
            repeat_limit > 0
            and len(recent_norm_cmds) >= repeat_limit
            and len(set(recent_norm_cmds[-repeat_limit:])) == 1
        ):
            stuck_events.append(
                {
                    "turn": rec["turn"],
                    "room_name": rec["room_name"],
                    "reason": f"Befehl '{cmd}' {repeat_limit}x hintereinander wiederholt.",
                    "recent_commands": [c for c, _ in history[-5:]],
                }
            )
            break

        if stuck_window > 0 and stagnant_turns >= max(2, int(stuck_window)):
            stuck_events.append(
                {
                    "turn": rec["turn"],
                    "room_name": rec["room_name"],
                    "reason": f"Kein Fortschritt über {stagnant_turns} Züge.",
                    "recent_commands": [c for c, _ in history[-5:]],
                }
            )
            break

    if live and stuck_events:
        print(f"\n[STUCK] {stuck_events[-1].get('reason', '')}", flush=True)
    elapsed_seconds = round(time.perf_counter() - run_start, 2)
    return _summarize_run(
        runner,
        records,
        stuck_events=stuck_events,
        elapsed_seconds=elapsed_seconds,
    )


def _summarize_run(
    runner: BlindPlaytestRunner,
    records: list[dict[str, Any]],
    *,
    stuck_events: list[dict[str, Any]] | None = None,
    elapsed_seconds: float | None = None,
) -> dict[str, Any]:
    path_counts: dict[str, int] = {}
    fallback_count = 0
    for rec in records:
        dpath = rec.get("dialogue_path")
        if isinstance(dpath, str) and dpath:
            path_counts[dpath] = path_counts.get(dpath, 0) + 1
        if rec.get("llm_fallback_used"):
            fallback_count += 1
    blind_end = runner.get_blind_player_view([])
    final_quests = {
        qid: {"status": st[0], "stage": st[1], "outcome": st[2]}
        for qid, st in runner._quest_summary_snapshot().items()
    }
    return {
        "ok": True,
        "turns": len(records),
        "elapsed_seconds": elapsed_seconds,
        "chapters_visited": list(runner.chapters_visited),
        "final_room": blind_end["room_name"],
        "final_time": runner.game.format_time_display(),
        "game_over": bool(runner.game.game_over),
        "knowledge_count": len(blind_end.get("notes") or []),
        "final_quests": final_quests,
        "dialogue_path_counts": path_counts,
        "llm_fallback_count": fallback_count,
        "stuck": bool(stuck_events),
        "stuck_events": list(stuck_events or []),
        "transcript_path": str(runner.transcript_path) if runner.transcript_path else None,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Narratrix 6.0 — Headless Blind Playtest Runner & Auto-Player"
    )
    parser.add_argument("--module", help="Spielmodul-ID (z. B. maupiti, deep_zero)")
    parser.add_argument("--chapter", help="Kapitel-Importpfad oder JSON-Datei")
    parser.add_argument(
        "--parser",
        choices=["auto", "spacy", "rule"],
        default="auto",
        help="Parser-Modus (Default: auto)",
    )
    parser.add_argument("--llm", dest="llm_enabled", action="store_true", default=None)
    parser.add_argument("--no-llm", dest="llm_enabled", action="store_false")
    parser.add_argument("--llm-model", help="Modell-Override für NPC-Dialoge")
    parser.add_argument("--llm-url", help="URL-Override für NPC-Dialoge")
    parser.add_argument(
        "--dialogue-mode",
        choices=["freeform", "hybrid", "menu"],
        default=None,
        help="Optionaler Dialogmodus-Override (z. B. hybrid für --no-llm Läufe)",
    )
    parser.add_argument("--commands", help="Semikolon-getrennte Befehlsfolge")
    parser.add_argument("--script", help="Pfad zu Textdatei mit Befehlen (eine Zeile pro Zug)")
    parser.add_argument("--transcript", help="Optionaler JSONL-Ausgabepfad pro Zug")
    parser.add_argument("--auto-player", action="store_true", help="Autonomer blinder LLM-Spieler")
    parser.add_argument("--max-turns", type=int, default=80, help="Max Züge im Auto-Player-Modus")
    parser.add_argument("--stuck-window", type=int, default=10, help="Stagnations-Fenster für Stuck-Abbruch (<=0 deaktiviert)")
    parser.add_argument("--repeat-limit", type=int, default=4, help="Wiederholungslimit für Stuck-Abbruch (<=0 deaktiviert)")
    parser.add_argument("--player-model", help="Optionales LLM-Modell für --auto-player")
    parser.add_argument("--player-url", help="Optionale LLM-URL für --auto-player")
    parser.add_argument(
        "--player-timeout",
        type=float,
        default=120.0,
        help="Read-Timeout (Sekunden) pro Auto-Player-LLM-Aufruf (Default: 120.0)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Gibt jeden Zug im Auto-Player-Modus sofort live im Terminal aus",
    )
    parser.add_argument("--json", action="store_true", help="Zusammenfassung als JSON ausgeben")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    target = args.chapter or args.module or "maupiti"
    transcript_path = Path(args.transcript) if args.transcript else None
    runner = BlindPlaytestRunner(
        target,
        parser_mode=args.parser,
        llm_enabled=args.llm_enabled,
        llm_model=args.llm_model,
        llm_url=args.llm_url,
        dialogue_mode=args.dialogue_mode,
        transcript_path=transcript_path,
    )
    try:
        if args.auto_player:
            summary = run_auto_player(
                runner,
                max_turns=args.max_turns,
                stuck_window=args.stuck_window,
                repeat_limit=args.repeat_limit,
                player_url=args.player_url,
                player_model=args.player_model,
                player_timeout=args.player_timeout,
                live=bool(args.live),
            )
        else:
            commands: list[str] = []
            if args.script:
                for raw in Path(args.script).read_text(encoding="utf-8").splitlines():
                    cleaned = raw.strip()
                    if cleaned and not cleaned.startswith("#"):
                        commands.append(cleaned)
            if args.commands:
                for chunk in _COMMAND_SPLIT_RE.split(args.commands):
                    cleaned = chunk.strip()
                    if cleaned:
                        commands.append(cleaned)
            records = [runner.step(cmd) for cmd in commands]
            summary = _summarize_run(runner, records)
            if not args.json:
                for rec in records:
                    print(f"[{rec['turn']}] > {rec['input']}")
                    for line in rec["responses"]:
                        print(f"    {line}")
        if args.json:
            print(json.dumps(summary, indent=2, ensure_ascii=False))
        else:
            print(
                f"✅ Playtest beendet: {summary['turns']} Züge, "
                f"Raum={summary['final_room']} ({summary['final_time']}), "
                f"Pfade={summary['dialogue_path_counts']}, Stuck={summary['stuck']}"
            )
    finally:
        runner.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
