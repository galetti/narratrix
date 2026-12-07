from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from engine.constants import MINUTES_PER_DAY

if TYPE_CHECKING:
    from engine.game_state import GameState

_HHMM_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
_DAY_TIME_RE = re.compile(r"^(?:tag|day)\s+(\d+)\s+(\d{1,2}):(\d{2})$", re.IGNORECASE)
_SHIFT_REL_RE = re.compile(
    r"^(shift_start|shift_end)(?:\s*([+-])\s*(\d{1,2}):(\d{2}))?$", re.IGNORECASE
)

DEFAULT_SOLAR_PHASES: list[dict[str, str]] = [
    {"id": "dawn", "start": "05:00", "end": "07:00"},
    {"id": "morning", "start": "07:00", "end": "12:00"},
    {"id": "afternoon", "start": "12:00", "end": "18:00"},
    {"id": "dusk", "start": "18:00", "end": "21:00"},
    {"id": "night", "start": "21:00", "end": "05:00"},
]


def parse_hhmm(spec: str, *, allow_24: bool = False) -> int:
    """Parse 'HH:MM' into minute of day [0, 1439] (or 1440 if allow_24=True)."""
    if not isinstance(spec, str):
        raise ValueError(f"Ungültige Uhrzeit: {spec!r}")
    match = _HHMM_RE.match(spec.strip())
    if not match:
        raise ValueError(f"Ungültiges Uhrzeitformat '{spec}' (erwartet HH:MM).")
    hour = int(match.group(1))
    minute = int(match.group(2))
    if allow_24 and hour == 24 and minute == 0:
        return MINUTES_PER_DAY
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Uhrzeit außerhalb des gültigen Bereichs: '{spec}'.")
    return hour * 60 + minute


def parse_absolute_time(spec: str | int, *, default_day: int = 1) -> int:
    """Parse int minutes, 'HH:MM' (on default_day), or 'Tag N HH:MM' / 'Day N HH:MM'."""
    if isinstance(spec, int) and not isinstance(spec, bool):
        if spec < 0:
            raise ValueError(f"Absolute Zeit muss >= 0 sein: {spec}")
        return spec
    if not isinstance(spec, str):
        raise ValueError(f"Ungültige Zeitangabe: {spec!r}")
    text = spec.strip()
    day_match = _DAY_TIME_RE.match(text)
    if day_match:
        day = int(day_match.group(1))
        hour = int(day_match.group(2))
        minute = int(day_match.group(3))
        if day < 1:
            raise ValueError(f"Tag muss >= 1 sein: '{spec}'.")
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(f"Uhrzeit außerhalb des gültigen Bereichs: '{spec}'.")
        return (day - 1) * MINUTES_PER_DAY + hour * 60 + minute
    mod = parse_hhmm(text, allow_24=False)
    return max(0, (default_day - 1)) * MINUTES_PER_DAY + mod


def is_minute_in_range(minute_of_day: int, start_mod: int, end_mod: int) -> bool:
    """Return True if minute_of_day lies in [start_mod, end_mod), supporting wrap-around."""
    mod = minute_of_day % MINUTES_PER_DAY
    s = start_mod % MINUTES_PER_DAY
    e = end_mod % MINUTES_PER_DAY
    if s == e:
        return True
    if s < e:
        return s <= mod < e
    return mod >= s or mod < e


class WorldClock:
    """Pure derived view of 24h time, day, solar phase, and shift over game.time."""

    def __init__(self, game: GameState, config: dict[str, Any] | None = None) -> None:
        self.game: GameState = game
        cfg = config if isinstance(config, dict) else {}
        self.calendar: str = str(cfg.get("calendar", "solar"))
        self.start_spec: str | int | None = cfg.get("start")

        self.shifts: list[dict[str, Any]] = []
        for entry in cfg.get("shifts", []):
            if isinstance(entry, dict) and entry.get("id"):
                self.shifts.append(
                    {
                        "id": str(entry["id"]),
                        "name": str(entry.get("name") or entry["id"]),
                        "start": parse_hhmm(str(entry["start"]), allow_24=False),
                        "end": parse_hhmm(str(entry["end"]), allow_24=True) % MINUTES_PER_DAY,
                    }
                )

        raw_phases = cfg.get("phases")
        phase_source = raw_phases if isinstance(raw_phases, list) and raw_phases else DEFAULT_SOLAR_PHASES
        self.phases: list[dict[str, Any]] = []
        for entry in phase_source:
            if isinstance(entry, dict) and entry.get("id"):
                self.phases.append(
                    {
                        "id": str(entry["id"]),
                        "name": str(entry.get("name") or entry["id"]),
                        "start": parse_hhmm(str(entry["start"]), allow_24=False),
                        "end": parse_hhmm(str(entry["end"]), allow_24=True) % MINUTES_PER_DAY,
                    }
                )

    @property
    def total_minutes(self) -> int:
        return max(0, int(self.game.time))

    @property
    def day(self) -> int:
        return (self.total_minutes // MINUTES_PER_DAY) + 1

    @property
    def minute_of_day(self) -> int:
        return self.total_minutes % MINUTES_PER_DAY

    @property
    def hour(self) -> int:
        return self.minute_of_day // 60

    @property
    def minute(self) -> int:
        return self.minute_of_day % 60

    @property
    def hhmm(self) -> str:
        return f"{self.hour:02d}:{self.minute:02d}"

    def shift_at(self, at_time: int | None = None) -> str | None:
        if not self.shifts:
            return None
        mod = (self.total_minutes if at_time is None else max(0, int(at_time))) % MINUTES_PER_DAY
        for shift in self.shifts:
            if is_minute_in_range(mod, shift["start"], shift["end"]):
                return str(shift["id"])
        return None

    @property
    def shift(self) -> str | None:
        return self.shift_at(self.total_minutes)

    def get_shift_bounds(self, shift_id: str) -> tuple[int, int] | None:
        for shift in self.shifts:
            if shift["id"] == shift_id:
                return int(shift["start"]), int(shift["end"])
        return None

    def phase_at(self, at_time: int | None = None) -> str:
        t = self.total_minutes if at_time is None else max(0, int(at_time))
        if self.calendar == "shifts":
            current_shift = self.shift_at(t)
            if current_shift is not None:
                return current_shift
        mod = t % MINUTES_PER_DAY
        for phase in self.phases:
            if is_minute_in_range(mod, phase["start"], phase["end"]):
                return str(phase["id"])
        return "day"

    @property
    def phase(self) -> str:
        return self.phase_at(self.total_minutes)

    def resolve_shift_relative(self, expr: str, shift_id: str | None = None) -> int:
        """Resolve 'shift_start±HH:MM' or 'shift_end±HH:MM' to minute_of_day [0, 1439]."""
        match = _SHIFT_REL_RE.match(expr.strip())
        if not match:
            return parse_hhmm(expr, allow_24=False)
        anchor = match.group(1).lower()
        sign = match.group(2)
        off_h = int(match.group(3)) if match.group(3) else 0
        off_m = int(match.group(4)) if match.group(4) else 0
        target_shift = shift_id or self.shift
        if not target_shift:
            raise ValueError(f"Schicht-relative Zeit '{expr}' ohne gültige Schicht.")
        bounds = self.get_shift_bounds(target_shift)
        if bounds is None:
            raise ValueError(f"Unbekannte Schicht '{target_shift}' für '{expr}'.")
        base = bounds[0] if anchor == "shift_start" else bounds[1]
        offset = off_h * 60 + off_m
        if sign == "-":
            offset = -offset
        return (base + offset) % MINUTES_PER_DAY

    def parse(self, spec: str | int, *, default_day: int | None = None) -> int:
        day = self.day if default_day is None else default_day
        return parse_absolute_time(spec, default_day=day)

    def is_between(
        self,
        start_spec: str | int,
        end_spec: str | int,
        at_time: int | None = None,
        *,
        shift_id: str | None = None,
    ) -> bool:
        t = self.total_minutes if at_time is None else max(0, int(at_time))
        s = (
            start_spec % MINUTES_PER_DAY
            if isinstance(start_spec, int) and not isinstance(start_spec, bool)
            else self.resolve_shift_relative(str(start_spec), shift_id=shift_id)
        )
        e = (
            end_spec % MINUTES_PER_DAY
            if isinstance(end_spec, int) and not isinstance(end_spec, bool)
            else self.resolve_shift_relative(str(end_spec), shift_id=shift_id)
        )
        return is_minute_in_range(t % MINUTES_PER_DAY, s, e)

    def next_occurrence(self, spec: str, after_time: int | None = None) -> int:
        base = self.total_minutes if after_time is None else max(0, int(after_time))
        text = spec.strip()
        if _DAY_TIME_RE.match(text):
            return parse_absolute_time(text)
        target_mod = parse_hhmm(text, allow_24=False)
        day_start = (base // MINUTES_PER_DAY) * MINUTES_PER_DAY
        candidate = day_start + target_mod
        if candidate <= base:
            candidate += MINUTES_PER_DAY
        return candidate

    def matches_clock_trigger(
        self,
        at_spec: str,
        at_time: int | None = None,
        *,
        repeat: str | bool = False,
    ) -> bool:
        t = self.total_minutes if at_time is None else max(0, int(at_time))
        text = at_spec.strip()
        if _DAY_TIME_RE.match(text):
            target = parse_absolute_time(text)
            return t >= target if not repeat else t == target
        target_mod = parse_hhmm(text, allow_24=False)
        if repeat == "daily" or repeat is True:
            return (t % MINUTES_PER_DAY) == target_mod
        # Einmaliges "HH:MM" ohne Tag: prüfe gegen aktuellen Tag ab chapter_started_at
        start_day = (self.game.chapter_started_at // MINUTES_PER_DAY) + 1
        target_abs = (start_day - 1) * MINUTES_PER_DAY + target_mod
        if target_abs < self.game.chapter_started_at:
            target_abs += MINUTES_PER_DAY
        return t >= target_abs

    def get_snapshot_data(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "hour": self.hour,
            "minute": self.minute,
            "hhmm": self.hhmm,
            "phase": self.phase,
            "shift": self.shift,
            "calendar": self.calendar,
        }
