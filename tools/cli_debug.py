from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import shlex
import sys
from typing import Any, TextIO

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.access import get_connecting_doors, get_connecting_portals
from engine.action_dispatcher import ActionDispatcher
from engine.constants import ATTR_ID, ATTR_NAME, LOC_INVENTORY
from engine.game_state import GameState
from engine.handlers.common import CommonHandler
from engine.handlers.system import SystemHandler
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.resolver import Resolver
from engine.schema import LogEntry, NPCData
from engine.story_loader import StoryLoader
from engine.ui.config import load_system_config

_MARKUP_RE = re.compile(
    r"</?(?:alert|alarm|success|accent|info|cmd|user|char|story|yellow|red|blue|header)>",
    re.IGNORECASE,
)

_ANSI_RESET = "\033[0m"
_ANSI_DIM = "\033[2m"
_ANSI_BOLD = "\033[1m"
_LOG_ANSI: dict[str, str] = {
    "location": "\033[1;36m",
    "story": "\033[0m",
    "info": "\033[37m",
    "character": "\033[33m",
    "success": "\033[32m",
    "event": "\033[35m",
    "alarm": "\033[1;31m",
    "error": "\033[31m",
    "user": "\033[1;34m",
    "debug": "\033[36m",
}

_READ_ONLY_HELP: tuple[tuple[str, str], ...] = (
    (":help / :?", "Zeigt diese Befehlsübersicht"),
    (":state", "Aktueller Spielzustand (Kapitel, Raum, Zeit, Wetter, Dialog)"),
    (":room [room_id]", "Ausgänge (inkl. Türstatus), Objekte und NPCs im Raum"),
    (":inv", "Inventar, Behälterinhalte, Ressourcen und Tragegewicht"),
    (":npcs [npc_id]", "Position, State, concealed_name und active_order aller NPCs"),
    (":topics [npc_id]", "Dialogthemen (VISIBLE / HIDDEN / LOCKED) inkl. Keywords/Intent"),
    (":knowledge [filter]", "Gesetzte Wissensfakten (optional nach Teilstring filtern)"),
    (":quests", "Status, Stage und Outcome aller Quests"),
    (":events", "Ausgelöste/offene Events und narrative_trees"),
    (":obj <id|suchtext>", "Detaillierter JSON-Dump eines Objekts"),
    (":diff [on|off]", "Automatische Zustands-Diffs pro Zug umschalten"),
    (":snapshot", "Aktuellen GameSnapshot als JSON ausgeben"),
    (":quit / :q", "Terminal-Debug-Modus beenden"),
)

_CHEAT_HELP: tuple[tuple[str, str], ...] = (
    (":tp <room_id>", "[CHEAT] Spieler direkt nach <room_id> versetzen + look"),
    (":give <obj_id>", "[CHEAT] Objekt direkt ins Inventar legen"),
    (":learn <fact>", "[CHEAT] Wissensfakt setzen + Events/Trees aktualisieren"),
    (":forget <fact>", "[CHEAT] Wissensfakt entfernen + Events/Trees aktualisieren"),
    (":time <+N|HH:MM>", "[CHEAT] Spielzeit um N Minuten oder bis HH:MM vorstellen"),
    (":npc <npc_id> <room_id>", "[CHEAT] NPC direkt in einen Raum versetzen"),
    (":save [name]", "[CHEAT] Spielstand speichern"),
    (":load <name_or_path>", "[CHEAT] Spielstand laden"),
    (":chapter <path> [--no-transfer]", "[CHEAT] Kapitel direkt laden"),
)


def strip_markup(text: str) -> str:
    """Remove inline rich-text markup tags like <c:...> or <b>."""
    return _MARKUP_RE.sub("", text)


def _display_name_for_npc(game: GameState, npc: NPCData) -> str:
    if hasattr(game, "ai"):
        return game.ai.get_display_name(npc)
    return str(npc.get(ATTR_NAME, npc.get(ATTR_ID, "?")))


def capture_debug_state(game: GameState, chapter_path: str = "") -> dict[str, Any]:
    """Capture a deterministic snapshot of mutable engine state for per-turn diffing."""
    with game.lock:
        held_inventory: dict[str, dict[str, Any]] = {}
        object_states: dict[str, tuple[Any, Any, Any, Any, Any, Any]] = {}
        for obj_id, obj in sorted(game.objects.items()):
            object_states[obj_id] = (
                obj.get("location"),
                obj.get("state"),
                obj.get("is_open"),
                obj.get("is_locked"),
                obj.get("lit"),
                obj.get("fuel"),
            )
            if CommonHandler.is_held_by_player(game, obj):
                held_inventory[obj_id] = {
                    "name": obj.get(ATTR_NAME, obj_id),
                    "location": obj.get("location"),
                    "count": int(obj.get("count", 1)) if obj.get("is_resource") else 1,
                }

        npcs_state: dict[str, dict[str, Any]] = {}
        for npc in game.npcs:
            npc_id = str(npc.get(ATTR_ID) or npc.get(ATTR_NAME) or "")
            if not npc_id:
                continue
            active_order = npc.get("active_order")
            npcs_state[npc_id] = {
                "name": str(npc.get(ATTR_NAME, npc_id)),
                "display_name": _display_name_for_npc(game, npc),
                "location": npc.get("location"),
                "state": npc.get("state", "default"),
                "alive": npc.get("alive", True) is not False,
                "incapacitated": bool(npc.get("incapacitated", False)),
                "active_order": dict(active_order) if isinstance(active_order, dict) else None,
            }

        quests_state: dict[str, dict[str, Any]] = {}
        if hasattr(game, "quests") and hasattr(game.quests, "states"):
            for q_id, q_state in sorted(game.quests.states.items()):
                quests_state[q_id] = {
                    "status": q_state.get("status"),
                    "stage": q_state.get("stage"),
                    "outcome": q_state.get("outcome"),
                }

        triggered_events: list[str] = []
        if hasattr(game, "events") and hasattr(game.events, "events"):
            triggered_events = sorted(
                str(ev.get("id"))
                for ev in game.events.events
                if ev.get("triggered") and ev.get("id")
            )

        trees_state: dict[str, dict[str, Any]] = {}
        if hasattr(game, "trees") and hasattr(game.trees, "states"):
            for t_id, t_state in sorted(game.trees.states.items()):
                trees_state[t_id] = {
                    "status": t_state.get("status"),
                    "node": t_state.get("active_node"),
                    "outcome": t_state.get("outcome"),
                }

        clocks_state: dict[str, dict[str, Any]] = {}
        if hasattr(game, "clocks") and hasattr(game.clocks, "states"):
            for cid, cstate in sorted(game.clocks.states.items()):
                clocks_state[cid] = {
                    "current": cstate.get("current"),
                    "active": cstate.get("active"),
                    "completed": cstate.get("completed"),
                }

        rels_state: dict[str, dict[str, Any]] = {}
        if hasattr(game, "relationships") and hasattr(game.relationships, "relations"):
            for (src, tgt), rec in sorted(game.relationships.relations.items()):
                rels_state[f"{src}->{tgt}"] = {
                    "trust": rec.get("trust"),
                    "suspicion": rec.get("suspicion"),
                    "attitude": rec.get("attitude"),
                }

        partner = game.dialogue_partner
        partner_id = str(partner.get(ATTR_ID)) if isinstance(partner, dict) else None

        return {
            "chapter": chapter_path,
            "location": game.location,
            "room_is_dark": game.is_room_dark(game.location),
            "time": game.time,
            "clock": game.format_time_display(),
            "weather": game.weather,
            "elevation": game.elevation,
            "hidden_in": game.hidden_in,
            "stability": game.stability,
            "dialogue_active": game.dialogue_active,
            "dialogue_partner": partner_id,
            "disambiguation": bool(game.disambiguation),
            "game_over": game.game_over,
            "knowledge": sorted(game.knowledge),
            "inventory": held_inventory,
            "npcs": npcs_state,
            "quests": quests_state,
            "triggered_events": triggered_events,
            "trees": trees_state,
            "clocks": clocks_state,
            "relationships": rels_state,
            "object_states": object_states,
        }


def compute_state_diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compute a concise diff dictionary between two captured debug states."""
    diff: dict[str, Any] = {}

    if before.get("chapter") != after.get("chapter"):
        diff["chapter"] = {"from": before.get("chapter"), "to": after.get("chapter")}
    if before.get("location") != after.get("location"):
        diff["location"] = {"from": before.get("location"), "to": after.get("location")}
    if before.get("room_is_dark") != after.get("room_is_dark"):
        diff["room_is_dark"] = {"from": before.get("room_is_dark"), "to": after.get("room_is_dark")}
    time_delta = int(after.get("time", 0)) - int(before.get("time", 0))
    if time_delta != 0:
        diff["time_delta"] = time_delta
    if before.get("weather") != after.get("weather"):
        diff["weather"] = {"from": before.get("weather"), "to": after.get("weather")}
    if before.get("elevation") != after.get("elevation"):
        diff["elevation"] = {"from": before.get("elevation"), "to": after.get("elevation")}
    if before.get("stability") != after.get("stability"):
        diff["stability"] = {"from": before.get("stability"), "to": after.get("stability")}
    if before.get("hidden_in") != after.get("hidden_in"):
        diff["hidden_in"] = {"from": before.get("hidden_in"), "to": after.get("hidden_in")}
    if (
        before.get("dialogue_active") != after.get("dialogue_active")
        or before.get("dialogue_partner") != after.get("dialogue_partner")
    ):
        diff["dialogue"] = {
            "from": before.get("dialogue_partner") if before.get("dialogue_active") else None,
            "to": after.get("dialogue_partner") if after.get("dialogue_active") else None,
        }
    if before.get("game_over") != after.get("game_over"):
        diff["game_over"] = after.get("game_over")

    k_before = set(before.get("knowledge", []))
    k_after = set(after.get("knowledge", []))
    if k_after - k_before:
        diff["knowledge_added"] = sorted(k_after - k_before)
    if k_before - k_after:
        diff["knowledge_removed"] = sorted(k_before - k_after)

    inv_before = before.get("inventory", {})
    inv_after = after.get("inventory", {})
    inv_added = [
        f"{oid} ({inv_after[oid]['count']})" if inv_after[oid]["count"] > 1 else oid
        for oid in sorted(inv_after)
        if oid not in inv_before or inv_after[oid]["count"] > inv_before[oid]["count"]
    ]
    inv_removed = [
        oid
        for oid in sorted(inv_before)
        if oid not in inv_after or inv_after[oid]["count"] < inv_before[oid]["count"]
    ]
    if inv_added:
        diff["inventory_added"] = inv_added
    if inv_removed:
        diff["inventory_removed"] = inv_removed

    npcs_before = before.get("npcs", {})
    npcs_after = after.get("npcs", {})
    npcs_moved: dict[str, dict[str, Any]] = {}
    npcs_state_changed: dict[str, dict[str, Any]] = {}
    for npc_id in sorted(set(npcs_before) | set(npcs_after)):
        b_npc = npcs_before.get(npc_id, {})
        a_npc = npcs_after.get(npc_id, {})
        if b_npc.get("location") != a_npc.get("location"):
            npcs_moved[npc_id] = {"from": b_npc.get("location"), "to": a_npc.get("location")}
        if (
            b_npc.get("state") != a_npc.get("state")
            or b_npc.get("display_name") != a_npc.get("display_name")
            or b_npc.get("active_order") != a_npc.get("active_order")
            or b_npc.get("alive") != a_npc.get("alive")
            or b_npc.get("incapacitated") != a_npc.get("incapacitated")
        ):
            npcs_state_changed[npc_id] = {
                "from_state": b_npc.get("state"),
                "to_state": a_npc.get("state"),
                "display_name": a_npc.get("display_name"),
                "active_order": a_npc.get("active_order"),
                "alive": a_npc.get("alive"),
                "incapacitated": a_npc.get("incapacitated"),
            }
    if npcs_moved:
        diff["npcs_moved"] = npcs_moved
    if npcs_state_changed:
        diff["npcs_state_changed"] = npcs_state_changed

    q_before = before.get("quests", {})
    q_after = after.get("quests", {})
    quests_changed: dict[str, dict[str, Any]] = {}
    for q_id in sorted(set(q_before) | set(q_after)):
        if q_before.get(q_id) != q_after.get(q_id):
            quests_changed[q_id] = {"from": q_before.get(q_id), "to": q_after.get(q_id)}
    if quests_changed:
        diff["quests_changed"] = quests_changed

    ev_before = set(before.get("triggered_events", []))
    ev_after = set(after.get("triggered_events", []))
    if ev_after - ev_before:
        diff["events_triggered"] = sorted(ev_after - ev_before)

    t_before = before.get("trees", {})
    t_after = after.get("trees", {})
    trees_changed: dict[str, dict[str, Any]] = {}
    for t_id in sorted(set(t_before) | set(t_after)):
        if t_before.get(t_id) != t_after.get(t_id):
            trees_changed[t_id] = {"from": t_before.get(t_id), "to": t_after.get(t_id)}
    if trees_changed:
        diff["trees_changed"] = trees_changed

    obj_before = before.get("object_states", {})
    obj_after = after.get("object_states", {})
    objects_changed: dict[str, dict[str, Any]] = {}
    for obj_id in sorted(set(obj_before) | set(obj_after)):
        if obj_before.get(obj_id) != obj_after.get(obj_id):
            objects_changed[obj_id] = {"from": obj_before.get(obj_id), "to": obj_after.get(obj_id)}
    if objects_changed:
        diff["objects_changed"] = objects_changed

    c_before = before.get("clocks", {})
    c_after = after.get("clocks", {})
    clocks_changed: dict[str, dict[str, Any]] = {}
    for cid in sorted(set(c_before) | set(c_after)):
        if c_before.get(cid) != c_after.get(cid):
            clocks_changed[cid] = {"from": c_before.get(cid), "to": c_after.get(cid)}
    if clocks_changed:
        diff["clocks_changed"] = clocks_changed

    r_before = before.get("relationships", {})
    r_after = after.get("relationships", {})
    rels_changed: dict[str, dict[str, Any]] = {}
    for rkey in sorted(set(r_before) | set(r_after)):
        if r_before.get(rkey) != r_after.get(rkey):
            rels_changed[rkey] = {"from": r_before.get(rkey), "to": r_after.get(rkey)}
    if rels_changed:
        diff["relationships_changed"] = rels_changed

    return diff


def format_diff_lines(diff: dict[str, Any]) -> list[str]:
    """Render a computed state diff into human-readable summary lines."""
    if not diff:
        return []
    lines: list[str] = []
    if "chapter" in diff:
        lines.append(f"  chapter: {diff['chapter']['from']} -> {diff['chapter']['to']}")
    if "location" in diff:
        lines.append(f"  location: {diff['location']['from']} -> {diff['location']['to']}")
    if "room_is_dark" in diff:
        lines.append(f"  room_is_dark: {diff['room_is_dark']['from']} -> {diff['room_is_dark']['to']}")
    if "time_delta" in diff:
        delta = int(diff["time_delta"])
        sign = "+" if delta > 0 else ""
        lines.append(f"  time: {sign}{delta}m")
    if "weather" in diff:
        lines.append(f"  weather: {diff['weather']['from']} -> {diff['weather']['to']}")
    if "elevation" in diff:
        lines.append(f"  elevation: {diff['elevation']['from']} -> {diff['elevation']['to']}")
    if "stability" in diff:
        lines.append(f"  stability: {diff['stability']['from']} -> {diff['stability']['to']}")
    if "hidden_in" in diff:
        lines.append(f"  hidden_in: {diff['hidden_in']['from']} -> {diff['hidden_in']['to']}")
    if "dialogue" in diff:
        lines.append(f"  dialogue: {diff['dialogue']['from']} -> {diff['dialogue']['to']}")
    if "game_over" in diff:
        lines.append(f"  game_over: {diff['game_over']}")
    for fact in diff.get("knowledge_added", []):
        lines.append(f"  +knowledge: {fact}")
    for fact in diff.get("knowledge_removed", []):
        lines.append(f"  -knowledge: {fact}")
    for item_str in diff.get("inventory_added", []):
        lines.append(f"  +inventory: {item_str}")
    for item_str in diff.get("inventory_removed", []):
        lines.append(f"  -inventory: {item_str}")
    for npc_id, move in diff.get("npcs_moved", {}).items():
        lines.append(f"  npc_move[{npc_id}]: {move['from']} -> {move['to']}")
    for npc_id, ch in diff.get("npcs_state_changed", {}).items():
        lines.append(
            f"  npc_state[{npc_id}]: {ch['from_state']} -> {ch['to_state']} "
            f"(name={ch['display_name']}, order={ch['active_order']})"
        )
    for q_id, qch in diff.get("quests_changed", {}).items():
        to_q = qch.get("to") or {}
        lines.append(
            f"  quest[{q_id}]: status={to_q.get('status')}, "
            f"stage={to_q.get('stage')}, outcome={to_q.get('outcome')}"
        )
    for ev_id in diff.get("events_triggered", []):
        lines.append(f"  +event: {ev_id}")
    for t_id, tch in diff.get("trees_changed", {}).items():
        to_t = tch.get("to") or {}
        lines.append(
            f"  tree[{t_id}]: status={to_t.get('status')}, "
            f"node={to_t.get('node')}, outcome={to_t.get('outcome')}"
        )
    for obj_id, och in diff.get("objects_changed", {}).items():
        lines.append(f"  obj[{obj_id}]: {och['from']} -> {och['to']}")
    for cid, cch in diff.get("clocks_changed", {}).items():
        lines.append(f"  clock[{cid}]: {cch['from']} -> {cch['to']}")
    for rkey, rch in diff.get("relationships_changed", {}).items():
        lines.append(f"  rel[{rkey}]: {rch['from']} -> {rch['to']}")
    return lines


def _json_ready_state(state: dict[str, Any]) -> dict[str, Any]:
    """Convert tuple values in captured state into JSON-friendly lists."""
    out = dict(state)
    obj_states = state.get("object_states")
    if isinstance(obj_states, dict):
        out["object_states"] = {k: list(v) for k, v in obj_states.items()}
    return out


class TerminalDebugSession:
    """Headless Narratrix debug and playtesting session without Pygame."""

    def __init__(
        self,
        *,
        module_id: str | None = None,
        chapter_path: str | None = None,
        parser_mode: str = "rule",
        use_llm: bool = False,
        llm_url: str | None = None,
        llm_model: str | None = None,
        show_diff: bool = False,
        allow_cheats: bool = False,
        load_path: str | None = None,
        initial_look: bool = True,
        seed: int | None = None,
    ) -> None:
        self.sys_config: dict[str, dict[str, Any]] = load_system_config()
        self.parser_mode_pref: str = parser_mode.lower()
        self.use_llm: bool = use_llm
        self.llm_url_override: str | None = llm_url
        self.llm_model_override: str | None = llm_model
        self.show_diff: bool = show_diff
        self.allow_cheats: bool = allow_cheats
        self.seed: int | None = seed
        self.turn_counter: int = 0
        self.startup_notices: list[str] = []
        self.parser_label: str = "rule"
        self.current_chapter: str = ""
        self.game: GameState
        self.parser: RuleBasedParser | SpacyParser
        self._log_cursor: int = 0

        resolved_chapter = self._resolve_initial_chapter(module_id, chapter_path)
        self.startup_logs: list[LogEntry] = self.load_chapter(
            resolved_chapter,
            run_initial_look=(initial_look and not load_path),
        )
        if load_path:
            ok, msg = self.load_save_file(load_path, run_look=initial_look)
            if ok:
                self.startup_notices.append(msg)
                self.startup_logs = list(self.game.logs)
                self._log_cursor = len(self.game.logs)
            else:
                raise RuntimeError(msg)

    def _resolve_initial_chapter(
        self, module_id: str | None, chapter_path: str | None
    ) -> str:
        if chapter_path:
            return StoryLoader.resolve_start_chapter(chapter_path)

        target_mod = module_id or str(
            self.sys_config.get("game", {}).get("default_module") or "deep_zero"
        )
        modules = StoryLoader.discover_modules()
        mod_cfg = modules.get(target_mod)
        if mod_cfg and mod_cfg.get("start_chapter"):
            return StoryLoader.resolve_start_chapter(str(mod_cfg["start_chapter"]))
        return StoryLoader.resolve_start_chapter(target_mod)

    def _build_parser(self, game: GameState) -> RuleBasedParser | SpacyParser:
        pref = self.parser_mode_pref
        if pref == "auto":
            pref = str(self.sys_config.get("system", {}).get("parser_mode", "RULE")).lower()
        if pref == "spacy":
            spacy_parser = SpacyParser(game)
            if spacy_parser.available:
                self.parser_label = "spacy"
                return spacy_parser
            self.startup_notices.append(
                "[DEBUG] Spacy-Modell nicht verfügbar; Fallback auf RuleBasedParser."
            )
        self.parser_label = "rule"
        return RuleBasedParser(game)

    def load_chapter(
        self,
        chapter_path: str,
        transfer_state: dict[str, Any] | None = None,
        *,
        run_initial_look: bool = True,
    ) -> list[LogEntry]:
        resolved = StoryLoader.resolve_start_chapter(chapter_path)
        new_config = StoryLoader.load_chapter(resolved, raise_on_error=True)
        if not new_config:
            raise RuntimeError(f"Kapitel '{resolved}' konnte nicht geladen werden.")

        sys_section = self.sys_config.get("system", {})
        game_section = self.sys_config.get("game", {})
        new_config["use_llm_dialogue"] = bool(self.use_llm)
        new_config["language"] = str(game_section.get("language", "de"))
        new_config["show_knowledge_notifications"] = bool(
            sys_section.get(
                "show_knowledge_notifications",
                game_section.get("show_knowledge_notifications", False),
            )
        )
        new_config["llm_url"] = self.llm_url_override or sys_section.get("llm_url")
        new_config["llm_model"] = self.llm_model_override or sys_section.get("llm_model")
        new_config["llm_api_key"] = sys_section.get("llm_api_key")
        new_config["llm_fallback_url"] = sys_section.get("llm_fallback_url")
        new_config["llm_fallback_model"] = sys_section.get("llm_fallback_model")
        new_config["llm_fallback_api_key"] = sys_section.get("llm_fallback_api_key")
        new_config["llm_providers"] = sys_section.get("llm_providers")

        self.game = GameState(new_config, transfer_state=transfer_state)
        if self.seed is not None:
            self.game.rng.seed(self.seed)
        self.current_chapter = resolved
        self.parser = self._build_parser(self.game)
        self._log_cursor = (
            len(transfer_state.get("recent_logs", []))
            if transfer_state and isinstance(transfer_state.get("recent_logs"), list)
            else 0
        )

        if run_initial_look:
            self.parser.parse("look")

        logs = list(self.game.logs[self._log_cursor :])
        self._log_cursor = len(self.game.logs)
        return logs

    def _resolve_save_filepath(self, path_or_name: str) -> Path | None:
        raw = Path(path_or_name)
        if raw.is_file():
            return raw
        save_dir = Path(SystemHandler.get_save_dir())
        candidates = [save_dir / path_or_name]
        if not path_or_name.lower().endswith(".json"):
            candidates.append(save_dir / f"{path_or_name}.json")
        for cand in candidates:
            if cand.is_file():
                return cand
        return None

    def load_save_file(self, path_or_name: str, *, run_look: bool = True) -> tuple[bool, str]:
        filepath = self._resolve_save_filepath(path_or_name)
        if filepath is None:
            return False, f"Spielstand '{path_or_name}' nicht gefunden."
        try:
            data = json.loads(filepath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            return False, f"Konnte Spielstand nicht lesen: {exc}"
        if not isinstance(data, dict):
            return False, "Ungültiges Spielstand-Format."

        saved_chapter = (
            data.get("meta", {}).get("chapter")
            if isinstance(data.get("meta"), dict)
            else None
        )
        if isinstance(saved_chapter, str) and saved_chapter:
            target_chapter = StoryLoader.resolve_start_chapter(saved_chapter)
            try:
                self.load_chapter(target_chapter, run_initial_look=False)
            except (ImportError, OSError, RuntimeError, ValueError):
                pass

        if not self.game.deserialize_state(data):
            return False, "Spielstand konnte nicht deserialisiert werden."

        self._log_cursor = len(self.game.logs)
        if run_look:
            self.parser.parse("look")
        return True, f"Spielstand geladen: {filepath}"

    def format_prompt(self) -> str:
        with self.game.lock:
            parts = [self.game.format_time_display(), self.game.location]
            if self.game.hidden_in:
                parts.append(f"HIDDEN:{self.game.hidden_in}")
            if self.game.dialogue_active and self.game.dialogue_partner:
                parts.append(f"DIALOG:{_display_name_for_npc(self.game, self.game.dialogue_partner)}")
            if self.game.disambiguation:
                parts.append("DISAMB")
            if self.game.game_over:
                parts.append("GAME_OVER")
        return f"[{' | '.join(parts)}] > "

    def _find_npc(self, query: str) -> NPCData | None:
        norm = Resolver.normalize_term(query)
        if not norm:
            return None
        for npc in self.game.npcs:
            if Resolver.normalize_term(str(npc.get(ATTR_ID, ""))) == norm:
                return npc
            if Resolver.normalize_term(str(npc.get(ATTR_NAME, ""))) == norm:
                return npc
            if any(Resolver.normalize_term(str(a)) == norm for a in npc.get("aliases", [])):
                return npc
        matches = [
            npc
            for npc in self.game.npcs
            if norm in Resolver.normalize_term(str(npc.get(ATTR_NAME, "")))
            or norm in Resolver.normalize_term(str(npc.get(ATTR_ID, "")))
        ]
        return matches[0] if len(matches) == 1 else None

    def _find_object(self, query: str) -> tuple[str, dict[str, Any]] | None:
        if query in self.game.objects:
            return query, self.game.objects[query]
        norm = Resolver.normalize_term(query)
        if not norm:
            return None
        for obj_id, obj in self.game.objects.items():
            if Resolver.normalize_term(obj_id) == norm:
                return obj_id, obj
            if Resolver.normalize_term(str(obj.get(ATTR_NAME, ""))) == norm:
                return obj_id, obj
        matches = [
            (obj_id, obj)
            for obj_id, obj in self.game.objects.items()
            if norm in Resolver.normalize_term(obj_id)
            or norm in Resolver.normalize_term(str(obj.get(ATTR_NAME, "")))
        ]
        return matches[0] if len(matches) == 1 else None

    def _cmd_help(self) -> list[str]:
        lines = ["Verfügbare Debug-Befehle (Read-Only):"]
        for cmd, desc in _READ_ONLY_HELP:
            lines.append(f"  {cmd:<22} {desc}")
        cheat_status = "AKTIV" if self.allow_cheats else "deaktiviert (--cheats)"
        lines.append(f"Cheat-/Manipulationsbefehle ({cheat_status}):")
        for cmd, desc in _CHEAT_HELP:
            lines.append(f"  {cmd:<28} {desc}")
        return lines

    def _cmd_state(self) -> list[str]:
        with self.game.lock:
            room = self.game.get_room(self.game.location)
            room_name = room.get(ATTR_NAME, self.game.location) if room else self.game.location
            partner = (
                f"{_display_name_for_npc(self.game, self.game.dialogue_partner)} "
                f"({self.game.dialogue_partner.get(ATTR_ID)})"
                if self.game.dialogue_active and self.game.dialogue_partner
                else "none"
            )
            return [
                f"chapter: {self.current_chapter}",
                f"location: {self.game.location} ({room_name}), elevation={self.game.elevation}",
                f"time: {self.game.format_time_display()} (raw={self.game.time}m), weather={self.game.weather}",
                f"stability: {self.game.stability}, hidden_in={self.game.hidden_in}",
                f"dialogue: {partner}, disambiguation={bool(self.game.disambiguation)}, game_over={self.game.game_over}",
                f"parser: {self.parser_label}, llm={bool(self.game.config.get('use_llm_dialogue', False))}",
                f"knowledge_count: {len(self.game.knowledge)}",
            ]

    def _cmd_room(self, args: list[str]) -> list[str]:
        with self.game.lock:
            room_id = args[0] if args else self.game.location
            room = self.game.get_room(room_id)
            if not room:
                return [f"Unbekannter Raum: {room_id}"]
            lines = [
                f"Raum: {room_id} ({room.get(ATTR_NAME, room_id)}) "
                f"[outdoor={bool(room.get('outdoor', False))}, dark={self.game.is_room_dark(room_id)}, gravity={self.game.get_room_gravity(room_id)}]"
            ]
            exits = room.get("exits", {})
            doors = {d.get("linked_exit"): d for d in get_connecting_doors(self.game, room_id)}
            if exits:
                exit_parts: list[str] = []
                for direction, target in exits.items():
                    door = doors.get(direction)
                    if door:
                        d_state = "locked" if door.get("is_locked") else ("open" if door.get("is_open", True) else "closed")
                        exit_parts.append(f"{direction}->{target} [door:{door.get(ATTR_ID)}:{d_state}]")
                    else:
                        exit_parts.append(f"{direction}->{target}")
                lines.append("Exits: " + ", ".join(exit_parts))
            else:
                lines.append("Exits: (keine)")

            portals = get_connecting_portals(self.game, room_id)
            if portals:
                portal_parts: list[str] = []
                for portal in portals:
                    p_conn = self.game.connections.build_portal_connection(room_id, portal)
                    if p_conn is None:
                        continue
                    portal_parts.append(
                        f"{portal.get(ATTR_ID)}->{p_conn.target_room} "
                        f"[passable={p_conn.passable}, peek={p_conn.can_peek}, light={p_conn.light_mode}]"
                    )
                if portal_parts:
                    lines.append("Portale: " + ", ".join(portal_parts))

            objs = [
                f"{oid} ({obj.get(ATTR_NAME, oid)}, {obj.get('type', '?')})"
                for oid, obj in sorted(self.game.objects.items())
                if obj.get("location") == room_id
            ]
            lines.append("Objekte: " + (", ".join(objs) if objs else "(keine)"))

            npcs_here: list[str] = []
            for npc in self.game.npcs:
                if npc.get("location") != room_id:
                    continue
                disp = _display_name_for_npc(self.game, npc)
                real = str(npc.get(ATTR_NAME, npc.get(ATTR_ID)))
                alias_note = f" [real={real}]" if disp != real else ""
                alive_note = " [DEAD]" if npc.get("alive") is False else ""
                npcs_here.append(f"{npc.get(ATTR_ID)} ({disp}{alias_note}{alive_note})")
            lines.append("NPCs: " + (", ".join(npcs_here) if npcs_here else "(keine)"))
            return lines

    def _cmd_inv(self) -> list[str]:
        with self.game.lock:
            top_items = [
                (oid, obj)
                for oid, obj in sorted(self.game.objects.items())
                if obj.get("location") == LOC_INVENTORY
            ]
            if not top_items:
                return ["Inventar ist leer."]
            lines: list[str] = []
            for oid, obj in top_items:
                count_str = f" x{obj.get('count', 1)}" if obj.get("is_resource") else ""
                nested = [
                    sub_id
                    for sub_id, sub in sorted(self.game.objects.items())
                    if sub.get("location") == oid
                ]
                nested_str = f" [contains: {', '.join(nested)}]" if nested else ""
                lines.append(f"  - {oid}: {obj.get(ATTR_NAME, oid)}{count_str}{nested_str}")
            carried_weight = CommonHandler.get_contained_weight(self.game, LOC_INVENTORY)
            max_weight = self.game.config.get("settings", {}).get("max_carry_weight")
            lines.append(f"Gesamtgewicht: {carried_weight:.2f} (Limit: {max_weight})")
            return lines

    def _cmd_npcs(self, args: list[str]) -> list[str]:
        with self.game.lock:
            if args:
                npc = self._find_npc(" ".join(args))
                if not npc:
                    return [f"NPC nicht gefunden: {' '.join(args)}"]
                disp = _display_name_for_npc(self.game, npc)
                return [
                    json.dumps(
                        {
                            "id": npc.get(ATTR_ID),
                            "name": npc.get(ATTR_NAME),
                            "display_name": disp,
                            "location": npc.get("location"),
                            "state": npc.get("state", "default"),
                            "alive": npc.get("alive", True),
                            "incapacitated": npc.get("incapacitated", False),
                            "active_order": npc.get("active_order"),
                            "schedule_count": len(npc.get("schedule", [])),
                            "override_count": len(npc.get("overrides", [])),
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                ]
            lines: list[str] = []
            for npc in self.game.npcs:
                disp = _display_name_for_npc(self.game, npc)
                real = str(npc.get(ATTR_NAME, npc.get(ATTR_ID)))
                mask = f" (masked as '{disp}')" if disp != real else ""
                order = npc.get("active_order")
                order_str = f", order={order.get('type')}" if isinstance(order, dict) else ""
                lines.append(
                    f"  - {npc.get(ATTR_ID)} ({real}{mask}): loc={npc.get('location')}, "
                    f"state={npc.get('state', 'default')}, alive={npc.get('alive', True)}{order_str}"
                )
            return lines

    def _cmd_topics(self, args: list[str]) -> list[str]:
        with self.game.lock:
            npc: NPCData | None = None
            if args:
                npc = self._find_npc(" ".join(args))
            elif self.game.dialogue_partner is not None:
                npc = self.game.dialogue_partner
            if npc is None:
                return ["Kein aktiver Gesprächspartner und kein NPC angegeben (:topics <npc_id>)."]

            current_state = str(npc.get("state", "default"))
            db = self.game.dialogue_system._get_dialogue_db(npc, current_state)
            visible_keys = {k for k, _ in self.game.dialogue_system.get_visible_topics(npc)[0]}
            unlocked_keys = {k for k, _ in self.game.dialogue_system.get_all_unlocked_topics(npc)}

            lines = [
                f"Topics für {npc.get(ATTR_NAME)} ({npc.get(ATTR_ID)}, state={current_state}, "
                f"mode={self.game.dialogue_system._dialogue_mode()}):"
            ]
            for topic, entry in db.items():
                if topic in ("greeting", "default", "caught_stealing", "caught_snooping"):
                    continue
                if topic in visible_keys:
                    status = "VISIBLE"
                elif topic in unlocked_keys:
                    status = "HIDDEN-UNLOCKED"
                else:
                    status = "LOCKED"
                if not isinstance(entry, dict):
                    lines.append(f"  [{status}] {topic}")
                    continue
                extras: list[str] = []
                if entry.get("hidden"):
                    extras.append("hidden=True")
                if entry.get("always_visible"):
                    extras.append("always_visible=True")
                if "show_item" in entry:
                    extras.append(f"show_item={entry['show_item']}")
                if entry.get("keywords"):
                    extras.append(f"kw={entry['keywords'][:4]}")
                if entry.get("intent"):
                    extras.append(f"intent={entry['intent']!r}")
                extra_str = f" ({', '.join(extras)})" if extras else ""
                lines.append(f"  [{status}] {topic}: {entry.get('label', '')}{extra_str}")
            return lines

    def _cmd_knowledge(self, args: list[str]) -> list[str]:
        with self.game.lock:
            facts = sorted(self.game.knowledge)
        if args:
            needle = " ".join(args).lower()
            facts = [f for f in facts if needle in f.lower()]
        if not facts:
            return ["Keine passenden Wissensfakten."]
        return [f"Wissen ({len(facts)}):"] + [f"  - {f}" for f in facts]

    def _cmd_quests(self) -> list[str]:
        with self.game.lock:
            if not self.game.quests.states:
                return ["Keine Quests definiert."]
            lines: list[str] = []
            for q_id, q_state in sorted(self.game.quests.states.items()):
                q_def = self.game.quests.definitions.get(q_id, {})
                title = q_def.get("title", q_id)
                stage = q_state.get("stage")
                stage_desc = q_def.get("stages", {}).get(stage, "") if stage is not None else ""
                outcome = q_state.get("outcome")
                lines.append(
                    f"  - {q_id} ({title}): status={q_state.get('status')}, "
                    f"stage={stage}"
                    + (f" ({stage_desc})" if stage_desc else "")
                    + (f", outcome={outcome}" if outcome else "")
                )
            return lines

    def _cmd_events(self) -> list[str]:
        with self.game.lock:
            lines: list[str] = ["Events:"]
            for ev in self.game.events.events:
                mark = "DONE" if ev.get("triggered") else "OPEN"
                lines.append(f"  [{mark}] {ev.get('id')} (trigger={ev.get('trigger')})")
            if self.game.trees.states:
                lines.append("Narrative Trees:")
                for t_id, t_state in sorted(self.game.trees.states.items()):
                    lines.append(
                        f"  - {t_id}: status={t_state.get('status')}, "
                        f"node={t_state.get('active_node')}, outcome={t_state.get('outcome')}"
                    )
            return lines

    def _cmd_obj(self, args: list[str]) -> list[str]:
        if not args:
            return ["Verwendung: :obj <id|suchtext>"]
        with self.game.lock:
            found = self._find_object(" ".join(args))
            if not found:
                return [f"Kein eindeutiges Objekt gefunden für: {' '.join(args)}"]
            obj_id, obj = found
            contents = [
                cid for cid, child in sorted(self.game.objects.items()) if child.get("location") == obj_id
            ]
            payload = dict(obj)
            if contents:
                payload["_contents"] = contents
            return [json.dumps(payload, ensure_ascii=False, indent=2, default=str)]

    def _handle_debug_command(self, raw_input: str) -> tuple[list[str], bool, list[LogEntry], str | None]:
        try:
            parts = shlex.split(raw_input[1:].strip())
        except ValueError:
            parts = raw_input[1:].strip().split()
        if not parts:
            return self._cmd_help(), False, [], None

        cmd = parts[0].lower()
        args = parts[1:]

        if cmd in {"quit", "q", "exit"}:
            return [], True, [], None
        if cmd in {"help", "?"}:
            return self._cmd_help(), False, [], None
        if cmd == "state":
            return self._cmd_state(), False, [], None
        if cmd == "room":
            return self._cmd_room(args), False, [], None
        if cmd in {"inv", "inventory"}:
            return self._cmd_inv(), False, [], None
        if cmd in {"npcs", "npc_list"}:
            return self._cmd_npcs(args), False, [], None
        if cmd == "topics":
            return self._cmd_topics(args), False, [], None
        if cmd in {"knowledge", "facts", "k"}:
            return self._cmd_knowledge(args), False, [], None
        if cmd == "quests":
            return self._cmd_quests(), False, [], None
        if cmd == "events":
            return self._cmd_events(), False, [], None
        if cmd == "obj":
            return self._cmd_obj(args), False, [], None
        if cmd == "snapshot":
            return [json.dumps(self.game.get_snapshot(), ensure_ascii=False, indent=2, default=str)], False, [], None
        if cmd == "diff":
            if args and args[0].lower() in {"on", "1", "true", "an"}:
                self.show_diff = True
            elif args and args[0].lower() in {"off", "0", "false", "aus"}:
                self.show_diff = False
            else:
                self.show_diff = not self.show_diff
            return [f"Automatischer Diff pro Zug: {'AN' if self.show_diff else 'AUS'}"], False, [], None

        cheat_cmds = {"tp", "give", "learn", "forget", "time", "npc", "save", "load", "chapter"}
        if cmd in cheat_cmds and not self.allow_cheats:
            return [f"Cheat-Befehle sind deaktiviert. Starte mit --cheats, um ':{cmd}' zu nutzen."], False, [], None

        start_idx = len(self.game.logs)
        if cmd == "tp":
            if not args or args[0] not in self.game.rooms:
                return [f"[CHEAT] Ungültige Raum-ID: {args[0] if args else '(fehlt)'}"], False, [], None
            with self.game.lock:
                self.game.location = args[0]
                self.game.elevation = 0
                self.game.hidden_in = None
                if self.game.dialogue_active:
                    self.game.dialogue_system.end_dialogue()
                self.game.visit_room(args[0])
            self.parser.parse("look")
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return [f"[CHEAT] Teleportiert nach {args[0]}"], False, new_logs, None

        if cmd == "give":
            if not args:
                return ["[CHEAT] Verwendung: :give <obj_id>"], False, [], None
            found = self._find_object(" ".join(args))
            if not found:
                return [f"[CHEAT] Objekt nicht gefunden: {' '.join(args)}"], False, [], None
            obj_id, obj = found
            with self.game.lock:
                obj["location"] = LOC_INVENTORY
                self.game.events.update()
                self.game.trees.update()
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return [f"[CHEAT] {obj_id} ins Inventar gelegt."], False, new_logs, None

        if cmd == "learn":
            if not args:
                return ["[CHEAT] Verwendung: :learn <fact>"], False, [], None
            fact = args[0]
            with self.game.lock:
                self.game.add_knowledge(fact)
                self.game.events.update()
                self.game.trees.update()
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return [f"[CHEAT] Fakt gelernt: {fact}"], False, new_logs, None

        if cmd == "forget":
            if not args:
                return ["[CHEAT] Verwendung: :forget <fact>"], False, [], None
            fact = args[0]
            with self.game.lock:
                self.game.knowledge.discard(fact)
                self.game.events.update()
                self.game.trees.update()
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return [f"[CHEAT] Fakt vergessen: {fact}"], False, new_logs, None

        if cmd == "time":
            if not args:
                return ["[CHEAT] Verwendung: :time <+N|N|HH:MM>"], False, [], None
            arg = args[0].lstrip("+")
            minutes = 0
            if ":" in arg:
                parts_t = arg.split(":", 1)
                try:
                    hh, mm = int(parts_t[0]), int(parts_t[1])
                except ValueError:
                    return [f"[CHEAT] Ungültige Uhrzeit: {args[0]}"], False, [], None
                start_min = self.game.config.get("meta", {}).get("clock_start_minutes")
                if not isinstance(start_min, int):
                    return ["[CHEAT] Kapitel hat keine clock_start_minutes; nutze Minuten (+N)."], False, [], None
                cur_mod = (start_min + self.game.time) % 1440
                target_mod = (hh * 60 + mm) % 1440
                minutes = (target_mod - cur_mod) % 1440
            else:
                try:
                    minutes = max(0, int(arg))
                except ValueError:
                    return [f"[CHEAT] Ungültige Minutenanzahl: {args[0]}"], False, [], None
            self.game.tick(minutes)
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return [f"[CHEAT] Zeit vorgespult (+{minutes}m -> {self.game.format_time_display()})"], False, new_logs, None

        if cmd == "npc":
            if len(args) < 2:
                return ["[CHEAT] Verwendung: :npc <npc_id> <room_id>"], False, [], None
            npc = self._find_npc(args[0])
            if not npc or args[1] not in self.game.rooms:
                return [f"[CHEAT] Ungültiger NPC oder Raum: {args[0]} -> {args[1]}"], False, [], None
            with self.game.lock:
                npc["location"] = args[1]
                self.game.events.update()
                self.game.trees.update()
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return [f"[CHEAT] {npc.get(ATTR_ID)} nach {args[1]} versetzt."], False, new_logs, None

        if cmd == "save":
            SystemHandler.save(self.game, args[:1])
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return ["[CHEAT] Speichern ausgeführt."], False, new_logs, None

        if cmd == "load":
            if not args:
                return ["[CHEAT] Verwendung: :load <name_or_path>"], False, [], None
            ok, msg = self.load_save_file(args[0], run_look=True)
            new_logs = list(self.game.logs[start_idx:])
            self._log_cursor = len(self.game.logs)
            return [f"[CHEAT] {msg}" if ok else f"[CHEAT-ERR] {msg}"], False, new_logs, None

        if cmd == "chapter":
            if not args:
                return ["[CHEAT] Verwendung: :chapter <chapter_path> [--no-transfer]"], False, [], None
            no_transfer = "--no-transfer" in args[1:]
            transfer = None if no_transfer else self.game.export_transfer_state()
            try:
                new_logs = self.load_chapter(args[0], transfer_state=transfer, run_initial_look=True)
            except (ImportError, OSError, ValueError, RuntimeError) as exc:
                return [f"[CHEAT-ERR] Kapitel '{args[0]}' konnte nicht geladen werden: {exc}"], False, [], None
            return [f"[CHEAT] Kapitel gewechselt zu {self.current_chapter}"], False, new_logs, self.current_chapter

        return [f"Unbekannter Debug-Befehl: ':{cmd}'. Tippe :help."], False, [], None

    def execute(self, raw_input: str) -> dict[str, Any]:
        """Execute either a ':' debug meta-command or one regular player turn."""
        stripped = raw_input.strip()
        if not stripped:
            return {
                "turn": self.turn_counter,
                "input": raw_input,
                "kind": "empty",
                "chapter": self.current_chapter,
                "logs": [],
                "debug_lines": [],
                "diff": {},
                "state": _json_ready_state(capture_debug_state(self.game, self.current_chapter)),
                "chapter_changed": None,
                "had_exception": False,
                "had_error_log": False,
                "should_quit": False,
            }

        if stripped.startswith(":"):
            debug_lines, should_quit, logs, chapter_changed = self._handle_debug_command(stripped)
            return {
                "turn": self.turn_counter,
                "input": stripped,
                "kind": "quit" if should_quit else "debug",
                "chapter": self.current_chapter,
                "logs": logs,
                "debug_lines": debug_lines,
                "diff": {},
                "state": _json_ready_state(capture_debug_state(self.game, self.current_chapter)),
                "chapter_changed": chapter_changed,
                "had_exception": False,
                "had_error_log": any(entry.get("type") == "error" for entry in logs),
                "should_quit": should_quit,
            }

        self.turn_counter += 1
        before = capture_debug_state(self.game, self.current_chapter)
        start_idx = len(self.game.logs)
        had_exception = False

        try:
            with self.game.lock:
                in_dialogue = self.game.dialogue_active
                in_disambiguation = bool(self.game.disambiguation)
            if in_dialogue:
                ActionDispatcher.dialogue_step(self.game, stripped)
            elif in_disambiguation:
                ActionDispatcher.dispatch(self.game, "disambiguate", [stripped])
            else:
                self.parser.parse(stripped)
        except Exception as exc:  # noqa: BLE001 - Keep interactive/batch runner alive on handler exceptions
            had_exception = True
            self.game.log("error", f"Systemfehler: {exc}")

        new_logs = list(self.game.logs[start_idx:])
        self._log_cursor = len(self.game.logs)

        chapter_changed: str | None = None
        try:
            with self.game.lock:
                pending_chapter = self.game.pending_chapter_load
            if pending_chapter:
                transfer_state = self.game.export_transfer_state()
                chapter_logs = self.load_chapter(
                    pending_chapter,
                    transfer_state=transfer_state,
                    run_initial_look=True,
                )
                new_logs.extend(chapter_logs)
                chapter_changed = self.current_chapter
        except Exception as exc:  # noqa: BLE001 - Keep runner alive on invalid chapter transition
            had_exception = True
            self.game.log("error", f"Kapitelwechsel fehlgeschlagen: {exc}")
            new_logs.append(self.game.logs[-1])

        after = capture_debug_state(self.game, self.current_chapter)
        diff = compute_state_diff(before, after)

        return {
            "turn": self.turn_counter,
            "input": stripped,
            "kind": "game",
            "chapter": self.current_chapter,
            "logs": new_logs,
            "debug_lines": [],
            "diff": diff,
            "state": _json_ready_state(after),
            "chapter_changed": chapter_changed,
            "had_exception": had_exception,
            "had_error_log": any(entry.get("type") == "error" for entry in new_logs),
            "should_quit": False,
        }


def _colorize(text: str, log_type: str, use_color: bool) -> str:
    if not use_color:
        return text
    prefix = _LOG_ANSI.get(log_type, "")
    if not prefix:
        return text
    return f"{prefix}{text}{_ANSI_RESET}"


def _format_log_line(entry: LogEntry, use_color: bool) -> str:
    log_type = str(entry.get("type", "info"))
    clean_text = strip_markup(str(entry.get("text", "")))
    if log_type == "location":
        return _colorize(f"== {clean_text} ==", log_type, use_color)
    if log_type in ("event", "alarm", "error", "debug"):
        return _colorize(f"[{log_type.upper()}] {clean_text}", log_type, use_color)
    return _colorize(clean_text, log_type, use_color)


def _load_script_lines(script_path: Path) -> list[str]:
    lines: list[str] = []
    for raw in script_path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lines.append(stripped)
    return lines


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m tools.cli_debug",
        description="Narratrix Engine 6.0 - Headless Terminal Debug Mode",
    )
    parser.add_argument("--module", help="Spielmodul-ID aus data/modules/<id>/module.py")
    parser.add_argument("--chapter", help="Direkter Kapitel-Importpfad oder JSON-Datei")
    parser.add_argument(
        "--list-modules",
        action="store_true",
        help="Alle verfügbaren Spielmodule auflisten und beenden",
    )
    parser.add_argument(
        "--parser",
        choices=["rule", "spacy", "auto"],
        default="rule",
        help="Parser-Modus (Standard: rule)",
    )
    parser.add_argument("--llm", action="store_true", help="LLM-Dialogmodus aktivieren")
    parser.add_argument("--no-llm", action="store_true", help="LLM-Dialogmodus deaktivieren")
    parser.add_argument("--llm-url", help="LLM-Endpunkt-URL überschreiben")
    parser.add_argument("--llm-model", help="LLM-Modellname überschreiben")
    parser.add_argument(
        "--commands",
        help="Semikolon-getrennte Kommandofolge im Batch-Modus (z. B. 'schaue; gehe osten')",
    )
    parser.add_argument(
        "--script",
        help="Pfad zu einer Textdatei mit Befehlen (eine Zeile pro Befehl, # für Kommentare)",
    )
    parser.add_argument("--load", help="Spielstand aus saves/ oder Pfad direkt beim Start laden")
    parser.add_argument(
        "--diff",
        action="store_true",
        help="Automatische Zustands-Diffs nach jedem Spielzug ausgeben",
    )
    parser.add_argument(
        "--json",
        "--jsonl",
        dest="jsonl",
        action="store_true",
        help="Strukturierte JSONL-Ausgabe (eine JSON-Zeile pro Zug)",
    )
    parser.add_argument("--transcript", help="Vollständiges Sitzungs-Transkript in Datei schreiben")
    parser.add_argument(
        "--cheats",
        action="store_true",
        help="Zustandsverändernde Cheat-Debugbefehle (:tp, :give, :learn, :time, ...) aktivieren",
    )
    parser.add_argument("--no-color", action="store_true", help="ANSI-Farben deaktivieren")
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Batch-/Skriptlauf bei unbehandelten Exceptions mit Exit-Code 1 abbrechen",
    )
    parser.add_argument(
        "--fail-on-error-log",
        action="store_true",
        help="Batch-/Skriptlauf auch bei regulären Error-Logs mit Exit-Code 1 beenden",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="RNG-Seed für deterministische NPC-Routen/Läufe",
    )
    parser.add_argument(
        "--no-venv",
        action="store_true",
        help="Überspringt automatische .venv-Prüfung bei Weiterleitung aus main_gui.py",
    )

    reserved_flags = {
        "--module",
        "--chapter",
        "--list-modules",
        "--parser",
        "--llm",
        "--no-llm",
        "--llm-url",
        "--llm-model",
        "--commands",
        "--script",
        "--load",
        "--diff",
        "--json",
        "--jsonl",
        "--transcript",
        "--cheats",
        "--no-color",
        "--stop-on-error",
        "--fail-on-error-log",
        "--seed",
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


def main(
    argv: list[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stdin: TextIO | None = None,
) -> int:
    args = parse_cli_args(argv)
    out = stdout or sys.stdout
    inp = stdin or sys.stdin

    if args.list_modules:
        modules = StoryLoader.discover_modules()
        if args.jsonl:
            out.write(json.dumps({"modules": modules}, ensure_ascii=False) + "\n")
        else:
            for mod_id, cfg in modules.items():
                out.write(f"{mod_id}: {cfg.get('title', mod_id)} ({cfg.get('start_chapter')})\n")
        return 0

    use_color = (not args.no_color) and (not args.jsonl) and hasattr(out, "isatty") and out.isatty()
    use_llm = bool(args.llm) and not bool(args.no_llm)

    try:
        session = TerminalDebugSession(
            module_id=args.module,
            chapter_path=args.chapter,
            parser_mode=args.parser,
            use_llm=use_llm,
            llm_url=args.llm_url,
            llm_model=args.llm_model,
            show_diff=bool(args.diff),
            allow_cheats=bool(args.cheats),
            load_path=args.load,
            initial_look=True,
            seed=args.seed,
        )
    except Exception as exc:  # noqa: BLE001 - Clean CLI failure exit
        err_msg = f"Startfehler: {exc}"
        if args.jsonl:
            out.write(json.dumps({"error": err_msg}, ensure_ascii=False) + "\n")
        else:
            out.write(err_msg + "\n")
        return 1

    transcript_lines: list[str] = []

    _ansi_re = re.compile(r"\033\[[0-9;]*m")

    def _emit(line: str) -> None:
        out.write(line + "\n")
        transcript_lines.append(_ansi_re.sub("", strip_markup(line)))

    if args.jsonl:
        startup_payload = {
            "turn": 0,
            "kind": "startup",
            "chapter": session.current_chapter,
            "notices": session.startup_notices,
            "logs": session.startup_logs,
            "state": _json_ready_state(capture_debug_state(session.game, session.current_chapter)),
        }
        _emit(json.dumps(startup_payload, ensure_ascii=False))
    else:
        _emit(
            f"Narratrix Terminal Debug | Kapitel: {session.current_chapter} | "
            f"Parser: {session.parser_label} | LLM: {'ON' if use_llm else 'OFF'} | "
            f"Cheats: {'ON' if args.cheats else 'OFF'} (:help für Befehle)"
        )
        for notice in session.startup_notices:
            _emit(notice)
        for entry in session.startup_logs:
            _emit(_format_log_line(entry, use_color))

    batch_commands: list[str] | None = None
    if args.commands is not None or args.script is not None:
        batch_commands = []
        if args.script is not None:
            script_path = Path(args.script)
            if not script_path.is_file():
                err_msg = f"Skriptdatei nicht gefunden: {script_path}"
                if args.jsonl:
                    _emit(json.dumps({"error": err_msg}, ensure_ascii=False))
                else:
                    _emit(err_msg)
                return 1
            batch_commands.extend(_load_script_lines(script_path))
        if args.commands is not None:
            for part in args.commands.split(";"):
                cleaned = part.strip()
                if cleaned:
                    batch_commands.append(cleaned)
    elif hasattr(inp, "isatty") and not inp.isatty():
        batch_commands = [
            line.strip()
            for line in inp.read().splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    exit_code = 0

    def _process_command(cmd_line: str, echo_input: bool) -> bool:
        nonlocal exit_code
        if echo_input and not args.jsonl and cmd_line.strip():
            prompt_prefix = session.format_prompt()
            _emit(_colorize(f"{prompt_prefix}{cmd_line.strip()}", "user", use_color))
        elif not args.jsonl and cmd_line.strip():
            transcript_lines.append(f"{session.format_prompt()}{cmd_line.strip()}")

        result = session.execute(cmd_line)
        if result["had_exception"] and args.stop_on_error:
            exit_code = 1
        if result["had_error_log"] and args.fail_on_error_log:
            exit_code = 1

        if args.jsonl:
            _emit(json.dumps(result, ensure_ascii=False))
        else:
            for dline in result["debug_lines"]:
                _emit(_colorize(dline, "debug", use_color))
            for entry in result["logs"]:
                _emit(_format_log_line(entry, use_color))
            if session.show_diff and result["diff"]:
                _emit(_colorize("--- DIFF ---", "debug", use_color))
                for diff_line in format_diff_lines(result["diff"]):
                    _emit(_colorize(diff_line, "debug", use_color))

        if result["should_quit"]:
            return False
        if (result["had_exception"] and args.stop_on_error) or (
            result["had_error_log"] and args.fail_on_error_log
        ):
            return False
        return True

    if batch_commands is not None:
        for cmd_line in batch_commands:
            if not _process_command(cmd_line, echo_input=True):
                break
    else:
        try:
            import readline  # noqa: F401 - Enables arrow-key history in interactive TTYs
        except ImportError:
            pass
        while True:
            try:
                out.write(session.format_prompt())
                out.flush()
                raw_line = inp.readline()
                if raw_line == "":
                    break
            except (EOFError, KeyboardInterrupt):
                out.write("\n")
                break
            if not _process_command(raw_line, echo_input=False):
                break

    if args.transcript:
        transcript_path = Path(args.transcript)
        transcript_path.parent.mkdir(parents=True, exist_ok=True)
        header = f"# Narratrix Transcript ({datetime.now().isoformat(timespec='seconds')})\n"
        transcript_path.write_text(header + "\n".join(transcript_lines) + "\n", encoding="utf-8")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
