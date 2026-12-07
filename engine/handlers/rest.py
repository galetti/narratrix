from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from engine.access import is_directly_reachable
from engine.constants import ATTR_ALIASES, ATTR_NAME, MINUTES_PER_DAY
from engine.resolver import Resolver
from engine.strings import Texts
from engine.systems.clock import parse_hhmm

if TYPE_CHECKING:
    from engine.game_state import GameState
    from engine.schema import ObjectData

MAX_REST_MINUTES: int = MINUTES_PER_DAY
REST_CHUNK_MINUTES: int = 15

_FILLER_WORDS: set[str] = {
    "dich",
    "mich",
    "aus",
    "ein",
    "eine",
    "einen",
    "etwas",
    "mal",
    "für",
    "noch",
    "lang",
    "lange",
    "for",
    "a",
    "bit",
}
_HOUR_UNITS: set[str] = {"h", "std", "stunde", "stunden", "hour", "hours", "hr", "hrs"}
_MIN_UNITS: set[str] = {"m", "min", "minute", "minuten", "mins", "minute(n)"}
_COMPACT_DUR_RE = re.compile(r"^(\d+)(h|std|m|min)$", re.IGNORECASE)
_HHMM_COMPACT_RE = re.compile(r"^(\d{2})(\d{2})$")


def _format_duration_label(minutes: int) -> str:
    if minutes >= 60 and minutes % 60 == 0:
        hours = minutes // 60
        return f"{hours} Std."
    return f"{minutes} Min."


class TimeExpressionParser:
    """Parse duration, clock target, or NPC-wait expressions for wait/rest/sleep."""

    @staticmethod
    def _next_shift_change_delta(game: GameState) -> int | None:
        if not game.clock.shifts:
            return None
        now_mod = game.clock.minute_of_day
        best_delta: int | None = None
        for shift in game.clock.shifts:
            boundary = int(shift["start"]) % MINUTES_PER_DAY
            delta = (boundary - now_mod) % MINUTES_PER_DAY
            if delta == 0:
                delta = MINUTES_PER_DAY
            if best_delta is None or delta < best_delta:
                best_delta = delta
        return best_delta

    @staticmethod
    def _find_npc_any_location(game: GameState, npc_tokens: list[str]) -> dict[str, Any] | None:
        if not npc_tokens:
            return None
        query = Resolver.normalize_term(" ".join(npc_tokens))
        if not query:
            return None
        for npc in game.npcs:
            n_id = Resolver.normalize_term(str(npc.get("id", "")))
            n_name = Resolver.normalize_term(str(npc.get(ATTR_NAME, "")))
            aliases = [Resolver.normalize_term(str(a)) for a in npc.get(ATTR_ALIASES, [])]
            if query in {n_id, n_name, *aliases}:
                return npc  # type: ignore[return-value]
        for npc in game.npcs:
            n_name = Resolver.normalize_term(str(npc.get(ATTR_NAME, "")))
            aliases = [Resolver.normalize_term(str(a)) for a in npc.get(ATTR_ALIASES, [])]
            if query in n_name or any(query in a for a in aliases):
                return npc  # type: ignore[return-value]
        return None

    @staticmethod
    def parse(
        game: GameState, args: list[str], *, mode: str = "wait"
    ) -> dict[str, Any] | None:
        tokens = [t.strip().lower() for t in args if t and t.strip().lower() not in _FILLER_WORDS]
        if not tokens:
            default_mins = 480 if mode == "sleep" else (30 if mode == "rest" else 10)
            return {"kind": "duration", "minutes": default_mins, "label": _format_duration_label(default_mins)}

        # 1. "warte auf <npc>" / "warte bis <npc> kommt"
        if mode == "wait":
            if tokens[0] in {"auf", "on"}:
                npc_tokens = tokens[1:]
                npc = TimeExpressionParser._find_npc_any_location(game, npc_tokens)
                if npc is None:
                    return {"kind": "error", "message": Texts.REST_UNKNOWN_NPC}
                return {"kind": "wait_npc", "npc_id": npc["id"], "max_minutes": MAX_REST_MINUTES}
            if tokens[0] in {"bis", "until"} and len(tokens) >= 2 and tokens[-1] in {"kommt", "ankommt", "erscheint", "arrives"}:
                npc_tokens = tokens[1:-1]
                npc = TimeExpressionParser._find_npc_any_location(game, npc_tokens)
                if npc is None:
                    return {"kind": "error", "message": Texts.REST_UNKNOWN_NPC}
                return {"kind": "wait_npc", "npc_id": npc["id"], "max_minutes": MAX_REST_MINUTES}

        # 2. "bis <ziel>"
        if tokens[0] in {"bis", "until", "till"} and len(tokens) >= 2:
            rest = [t for t in tokens[1:] if t not in {"um", "zu", "zur", "zum", "uhr", "at"}]
            if not rest:
                return None
            joined = " ".join(rest)
            delta: int | None = None

            if rest[0] in {"mitternacht", "midnight"}:
                delta = game.clock.next_occurrence("00:00") - game.time
            elif rest[0] in {"mittag", "noon"}:
                delta = game.clock.next_occurrence("12:00") - game.time
            elif rest[0] in {"morgen", "morning"} or joined in {"morgen früh", "morgen frueh"}:
                candidate = game.clock.next_occurrence("07:00") - game.time
                if candidate < 30:
                    candidate = game.clock.next_occurrence("08:00") - game.time
                delta = candidate
            elif rest[0] in {"schichtwechsel", "schicht", "shift"}:
                if len(rest) >= 2:
                    bounds = game.clock.get_shift_bounds(rest[1])
                    if bounds is not None:
                        target_hhmm = f"{bounds[0] // 60:02d}:{bounds[0] % 60:02d}"
                        delta = game.clock.next_occurrence(target_hhmm) - game.time
                else:
                    delta = TimeExpressionParser._next_shift_change_delta(game)
            else:
                target_tok = rest[0]
                if ":" in target_tok:
                    try:
                        mod = parse_hhmm(target_tok, allow_24=False)
                        hhmm = f"{mod // 60:02d}:{mod % 60:02d}"
                        delta = game.clock.next_occurrence(hhmm) - game.time
                    except ValueError:
                        return None
                elif _HHMM_COMPACT_RE.match(target_tok):
                    m = _HHMM_COMPACT_RE.match(target_tok)
                    assert m is not None
                    hh, mm = int(m.group(1)), int(m.group(2))
                    if 0 <= hh <= 23 and 0 <= mm <= 59:
                        delta = game.clock.next_occurrence(f"{hh:02d}:{mm:02d}") - game.time
                elif target_tok.isdigit():
                    hour = int(target_tok)
                    if 0 <= hour <= 23:
                        delta = game.clock.next_occurrence(f"{hour:02d}:00") - game.time

            if delta is None or delta <= 0:
                return None
            clamped = max(1, min(MAX_REST_MINUTES, int(delta)))
            return {"kind": "duration", "minutes": clamped, "label": _format_duration_label(clamped)}

        # 3. Dauer: "30 min", "2 stunden", "2h", "30"
        compact = _COMPACT_DUR_RE.match(tokens[0])
        if compact:
            qty = int(compact.group(1))
            unit = compact.group(2).lower()
            mins = qty * 60 if unit in _HOUR_UNITS else qty
            clamped = max(1, min(MAX_REST_MINUTES, mins))
            return {"kind": "duration", "minutes": clamped, "label": _format_duration_label(clamped)}

        if tokens[0].isdigit():
            qty = int(tokens[0])
            unit = tokens[1] if len(tokens) >= 2 else ""
            if unit in _HOUR_UNITS:
                mins = qty * 60
            elif unit in _MIN_UNITS:
                mins = qty
            elif mode == "sleep" and qty <= 24:
                mins = qty * 60
            else:
                mins = qty
            clamped = max(1, min(MAX_REST_MINUTES, mins))
            return {"kind": "duration", "minutes": clamped, "label": _format_duration_label(clamped)}

        return None


class RestHandler:
    """Handle lock-free chunked waiting, resting, and sleeping."""

    @staticmethod
    def _find_best_rest_spot(game: GameState) -> tuple[ObjectData | None, float]:
        best_obj: ObjectData | None = None
        best_quality = 0.3  # Boden-Fallback
        for obj in game.objects.values():
            if obj.get("location") != game.location:
                continue
            rest_cfg = obj.get("rest_spot")
            if not isinstance(rest_cfg, dict):
                continue
            owner = rest_cfg.get("owner")
            if isinstance(owner, str) and owner and owner != "player":
                continue
            if not is_directly_reachable(game, obj, upward_reach=1, allow_below=True):
                continue
            quality = float(rest_cfg.get("quality", 1.0))
            if best_obj is None or quality > best_quality:
                best_obj = obj
                best_quality = quality
        return best_obj, best_quality

    @staticmethod
    def _execute_rest(game: GameState, args: list[str], *, mode: str) -> None:
        with game.lock:
            if game.hidden_in:
                game.log("error", Texts.ERR_HIDDEN)
                return

            parsed = TimeExpressionParser.parse(game, args, mode=mode)
            if parsed is None:
                game.log("error", Texts.REST_INVALID_TIME)
                return
            if parsed["kind"] == "error":
                game.log("error", parsed["message"])
                return

            wait_npc_id: str | None = None
            wait_npc_name: str = ""
            if parsed["kind"] == "wait_npc":
                wait_npc_id = str(parsed["npc_id"])
                target_npc = next((n for n in game.npcs if n.get("id") == wait_npc_id), None)
                if not target_npc:
                    game.log("error", Texts.REST_UNKNOWN_NPC)
                    return
                wait_npc_name = str(target_npc.get(ATTR_NAME, wait_npc_id))
                if target_npc.get("location") == game.location:
                    game.log("info", Texts.REST_ALREADY_HERE.format(npc=wait_npc_name))
                    return
                remaining = int(parsed["max_minutes"])
                game.log("info", Texts.REST_WAIT_FOR_NPC.format(npc=wait_npc_name))
            else:
                remaining = int(parsed["minutes"])
                label = str(parsed["label"])
                spot_obj: ObjectData | None = None
                quality = 1.0
                if mode in {"rest", "sleep"}:
                    spot_obj, quality = RestHandler._find_best_rest_spot(game)
                if mode == "wait":
                    game.log("info", Texts.REST_START_WAIT.format(duration_text=label))
                elif mode == "rest":
                    game.log("info", Texts.REST_START_REST.format(duration_text=label))
                else:
                    if spot_obj is not None:
                        game.log(
                            "info",
                            Texts.REST_START_SLEEP_SPOT.format(
                                spot=spot_obj[ATTR_NAME], duration_text=label
                            ),
                        )
                    else:
                        game.log("info", Texts.REST_START_SLEEP.format(duration_text=label))

            if mode == "wait":
                quality = 1.0

            game.is_resting = True
            game.rest_mode = mode
            game.rest_spot_quality = quality
            game._rest_interrupt_reason = None
            start_log_idx = len(game.logs)
            start_time = game.time

        try:
            while remaining > 0:
                chunk = min(REST_CHUNK_MINUTES, remaining)
                with game.lock:
                    if game.game_over or game.pending_chapter_load or game._rest_interrupt_reason:
                        break
                    for _ in range(chunk):
                        if game.game_over or game.pending_chapter_load:
                            break
                        game._tick_one_minute()
                        remaining -= 1

                        if game._rest_interrupt_reason is not None:
                            break
                        if wait_npc_id is not None:
                            target_npc = next(
                                (n for n in game.npcs if n.get("id") == wait_npc_id), None
                            )
                            if target_npc and target_npc.get("location") == game.location:
                                game._rest_interrupt_reason = ("npc_arrived", wait_npc_name)
                                break
                        elif mode in {"wait", "rest"}:
                            arrived = next(
                                (
                                    n
                                    for n in game.npcs
                                    if n.get("_last_step")
                                    and len(n["_last_step"]) == 3  # type: ignore[typeddict-item]
                                    and n["_last_step"][0] == game.time  # type: ignore[typeddict-item]
                                    and n["_last_step"][2] == game.location  # type: ignore[typeddict-item]
                                ),
                                None,
                            )
                            if arrived is not None:
                                game._rest_interrupt_reason = (
                                    "npc_arrived",
                                    str(arrived.get(ATTR_NAME, arrived.get("id", "NPC"))),
                                )
                                break
                    if game._rest_interrupt_reason is not None:
                        break
        finally:
            with game.lock:
                elapsed = game.time - start_time
                interrupt = game._rest_interrupt_reason
                game.is_resting = False
                game.rest_mode = "awake"
                game.rest_spot_quality = 1.0
                game._rest_interrupt_reason = None

                if mode == "sleep":
                    during_logs = game.logs[start_log_idx:]
                    kept: list[Any] = []
                    noticed_msgs: list[str] = []
                    for entry in during_logs:
                        ltype = entry.get("type", "")
                        if ltype in {"alarm", "event", "story"} and interrupt is not None:
                            kept.append(entry)
                        elif ltype == "character" and ("schreckt" in entry.get("text", "") or "öffnet" in entry.get("text", "")):
                            noticed_msgs.append(entry["text"])
                    game.logs[start_log_idx:] = kept
                    if noticed_msgs:
                        game.log(
                            "info",
                            Texts.REST_SUMMARY_NOTICED.format(summary=" / ".join(noticed_msgs[:3])),
                        )
                    elif not kept and interrupt is None:
                        game.log("info", Texts.REST_SUMMARY_QUIET)

                if interrupt is not None:
                    kind, detail = interrupt
                    if kind == "npc_arrived":
                        game.log("character", Texts.REST_INTERRUPTED_NPC_ARRIVED.format(npc=detail))
                    elif kind == "event":
                        msg = Texts.REST_INTERRUPTED_WAKE if mode == "sleep" else Texts.REST_INTERRUPTED_EVENT
                        game.log("alarm", msg)

                game.log(
                    "info",
                    Texts.REST_DONE.format(
                        day=game.clock.day, hhmm=game.clock.hhmm, elapsed=elapsed
                    ),
                )

    @staticmethod
    def wait(game: GameState, args: list[str]) -> None:
        RestHandler._execute_rest(game, args, mode="wait")

    @staticmethod
    def rest(game: GameState, args: list[str]) -> None:
        RestHandler._execute_rest(game, args, mode="rest")

    @staticmethod
    def sleep(game: GameState, args: list[str]) -> None:
        RestHandler._execute_rest(game, args, mode="sleep")
