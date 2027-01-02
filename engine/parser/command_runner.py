from __future__ import annotations

import re
from collections.abc import Callable
from typing import TYPE_CHECKING

from engine.action_dispatcher import ActionDispatcher
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState

MAX_CHAIN_LENGTH: int = 10

AGAIN_WORDS: frozenset[str] = frozenset(
    {"g", "again", "nochmal", "wiederhole", "wiederholen", "repeat"}
)
UNDO_WORDS: frozenset[str] = frozenset({"undo", "rückgängig", "rueckgaengig"})

_CHAIN_SPLIT_RE: re.Pattern[str] = re.compile(
    r"\s*;\s*"
    r"|\s*,\s*(?:und\s+)?dann\b\s*"
    r"|\s+\bund\s+dann\b\s*"
    r"|\s*,\s*danach\b\s*"
    r"|\s*,\s*(?:and\s+)?then\b\s*"
    r"|\s+\band\s+then\b\s*",
    re.IGNORECASE,
)

_NON_REPEATABLE_PREFIXES: tuple[str, ...] = (
    "save ",
    "save",
    "load ",
    "load",
    "speicher",
    "lade",
    "help",
    "hilfe",
    "?",
)


def split_command_chain(raw_input: str) -> list[str]:
    """Split a player command line into sequential sub-commands, capped at MAX_CHAIN_LENGTH."""
    cleaned = raw_input.strip()
    if not cleaned:
        return []
    parts = [seg.strip() for seg in _CHAIN_SPLIT_RE.split(cleaned) if seg.strip()]
    return parts[:MAX_CHAIN_LENGTH]


def _should_record_last_command(low_clean: str) -> bool:
    if low_clean in {"save", "load", "help", "hilfe", "?"}:
        return False
    return not any(
        low_clean.startswith(prefix)
        for prefix in ("save ", "load ", "speicher", "lade", "help ", "hilfe ")
    )


def run_command_input(
    game: GameState,
    raw_input: str,
    single_parse_fn: Callable[[str], None],
) -> bool:
    """Handle undo, repeat ('nochmal'/'g'), and multi-command chaining before single-command parsing.

    Returns True when the input has been fully executed; False to proceed with single-command parsing.
    """
    if (
        game._in_chain_execution
        or game.disambiguation
        or game.pending_interaction
        or game.dialogue_active
    ):
        return False

    cleaned = raw_input.strip()
    if not cleaned:
        return False

    low_clean = cleaned.lower().rstrip(".,!?;:")
    if low_clean in UNDO_WORDS:
        ActionDispatcher.dispatch(game, "undo", [])
        return True

    if low_clean in AGAIN_WORDS:
        if game._in_again_execution or not game.last_command:
            game.log("info", Texts.AGAIN_EMPTY)
            return True
        prev_cmd = game.last_command
        game._in_again_execution = True
        try:
            if not run_command_input(game, prev_cmd, single_parse_fn):
                single_parse_fn(prev_cmd)
        finally:
            game._in_again_execution = False
        return True

    parts = split_command_chain(cleaned)
    if _should_record_last_command(low_clean):
        game.last_command = cleaned

    if len(parts) <= 1:
        return False

    undo_entry: dict[str, object] | None = None
    fp_before: tuple[object, ...] | None = None
    if not game._suppress_undo_record:
        fp_before = game.state_fingerprint()
        undo_entry = game.push_undo_snapshot()

    prev_chain = game._in_chain_execution
    prev_suppress = game._suppress_undo_record
    game._in_chain_execution = True
    game._suppress_undo_record = True
    try:
        for idx, part in enumerate(parts):
            log_start = len(game.logs)
            single_parse_fn(part)
            if idx < len(parts) - 1:
                new_logs = game.logs[log_start:]
                if (
                    game.game_over
                    or game.pending_chapter_load
                    or game.dialogue_active
                    or game.disambiguation
                    or game.pending_interaction
                    or any(entry.get("type") in {"error", "alarm"} for entry in new_logs)
                ):
                    break
    finally:
        game._in_chain_execution = prev_chain
        game._suppress_undo_record = prev_suppress
        if (
            undo_entry is not None
            and fp_before is not None
            and game.state_fingerprint() == fp_before
            and game.undo_stack
            and game.undo_stack[-1] is undo_entry
        ):
            game.undo_stack.pop()
    return True
