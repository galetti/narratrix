from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from engine.constants import ATTR_NAME, STATE_BROKEN, STATE_SABOTAGED
from engine.handlers.common import CommonHandler
from engine.schema import (
    ACTOR_PLAYER,
    VALID_ATTITUDES,
    VALID_TIME_PHASES,
    NPCData,
)
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState

MAX_SNIPPET_DEPTH: int = 8
MAX_CONDITION_DEPTH: int = 32
MAX_IF_NESTING_DEPTH: int = 24
MAX_SNIPPET_EXPANSIONS: int = 256
MAX_RENDERED_CHARS: int = 100_000


@dataclass
class _RenderBudget:
    expansions: int = 0
    chars: int = 0

BUILTIN_TEMPLATE_VARS: frozenset[str] = frozenset(
    {"time", "turn", "weather", "room", "room_name", "stability", "npc"}
)
FORBIDDEN_DIRECTIVES: frozenset[str] = frozenset(
    {"py", "endpy", "python", "exec", "eval", "code", "script"}
)
ALLOWED_DIRECTIVES: frozenset[str] = frozenset(
    {"if", "elif", "else", "endif", "include"}
)

_COMPARISON_OPS: frozenset[str] = frozenset({"==", "!=", ">=", "<=", ">", "<"})
_NON_EQ_OPS: frozenset[str] = frozenset({"==", ">=", "<=", ">", "<"})

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BARE_PLACEHOLDER_RE = re.compile(r"\{(\w+)\}")
_DIRECTIVE_AT_RE = re.compile(r"@([A-Za-z_][A-Za-z0-9_]*)")
_SNIPPET_CALL_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(?:\((.*)\))?$")
_EXPR_VALID_NAMESPACE_PREFIXES: tuple[str, ...] = (
    "rel:",
    "clock:",
    "obj:",
    "obj_name:",
    "item:",
    "room:",
    "npc_name:",
    "resource:",
    "snippet:",
)


class TemplateSyntaxError(ValueError):
    """Raised when an inline narrative template or snippet violates declarative rules."""


@dataclass(frozen=True)
class _TextNode:
    text: str


@dataclass(frozen=True)
class _IncludeNode:
    name: str
    args: dict[str, str]


@dataclass(frozen=True)
class _IfBranch:
    condition: dict[str, Any]
    body: list[Any]


@dataclass(frozen=True)
class _IfNode:
    branches: list[_IfBranch]
    else_body: list[Any] | None


def _parse_scalar_token(raw: str) -> bool | int | float | str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        return text[1:-1]
    lower = text.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    try:
        if "." in text:
            return float(text)
        return int(text)
    except ValueError:
        return text


def _tokenize_condition(expr: str) -> list[tuple[str, str]]:
    """Tokenize a declarative boolean condition expression."""
    tokens: list[tuple[str, str]] = []
    idx = 0
    length = len(expr)
    while idx < length:
        ch = expr[idx]
        if ch.isspace():
            idx += 1
            continue
        if ch == "(":
            tokens.append(("LPAREN", "("))
            idx += 1
            continue
        if ch == ")":
            tokens.append(("RPAREN", ")"))
            idx += 1
            continue
        if ch == "!":
            if idx + 1 < length and expr[idx + 1] == "=":
                tokens.append(("OP", "!="))
                idx += 2
            else:
                tokens.append(("NOT", "!"))
                idx += 1
            continue
        if expr.startswith(("==", ">=", "<="), idx):
            tokens.append(("OP", expr[idx : idx + 2]))
            idx += 2
            continue
        if ch in {">", "<"}:
            tokens.append(("OP", ch))
            idx += 1
            continue
        if ch in {'"', "'"}:
            quote = ch
            end = idx + 1
            buf: list[str] = [quote]
            closed = False
            while end < length:
                c = expr[end]
                if c == "\\" and end + 1 < length:
                    buf.append(expr[end + 1])
                    end += 2
                    continue
                if c == quote:
                    buf.append(quote)
                    end += 1
                    closed = True
                    break
                buf.append(c)
                end += 1
            if not closed:
                raise TemplateSyntaxError(f"Nicht geschlossener String in Bedingung: {expr!r}")
            tokens.append(("ATOM", "".join(buf)))
            idx = end
            continue

        # Read atom (supporting prefixes like rel:alice->bob.trust or knows:"fact")
        end = idx
        while end < length:
            c = expr[end]
            if c.isspace() or c in {"(", ")", "<", ">", "!"}:
                break
            if expr.startswith("==", end):
                break
            if c in {'"', "'"}:
                quote = c
                end += 1
                while end < length and expr[end] != quote:
                    if expr[end] == "\\" and end + 1 < length:
                        end += 2
                    else:
                        end += 1
                if end >= length:
                    raise TemplateSyntaxError(
                        f"Nicht geschlossener String in Bedingung: {expr!r}"
                    )
                end += 1
                continue
            end += 1
        atom = expr[idx:end]
        low = atom.lower()
        if low == "and":
            tokens.append(("AND", atom))
        elif low == "or":
            tokens.append(("OR", atom))
        elif low == "not":
            tokens.append(("NOT", atom))
        else:
            tokens.append(("ATOM", atom))
        idx = end
    return tokens


def _strip_outer_quotes(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        return text[1:-1]
    return text


def _split_actor_pair(raw: str, *, context: str) -> tuple[str, str]:
    if "->" in raw:
        src, tgt = raw.split("->", 1)
        src_clean = src.strip()
        tgt_clean = tgt.strip()
        if not src_clean or not tgt_clean or src_clean == tgt_clean:
            raise TemplateSyntaxError(f"Ungültiges Akteurspaar '{raw}' in {context}.")
        return src_clean, tgt_clean
    src_clean = raw.strip()
    if not src_clean or src_clean == ACTOR_PLAYER:
        raise TemplateSyntaxError(f"Ungültiger Akteur '{raw}' in {context}.")
    return src_clean, ACTOR_PLAYER


def _compile_comparison_condition(
    base: dict[str, Any], op: str, *, supports_neq: bool = False
) -> dict[str, Any]:
    if op == "!=" and not supports_neq:
        out = dict(base)
        out["op"] = "=="
        out["not"] = True
        return out
    out = dict(base)
    out["op"] = op
    return out


def _compile_predicate(
    atom: str, op: str | None = None, rhs: str | None = None
) -> dict[str, Any]:
    """Compile a single declarative inline predicate into a Narratrix ConditionSpec dict."""
    if ":" not in atom:
        low = atom.lower()
        if low == "dark" and op is None:
            return {"type": "room_dark", "value": True}
        if low == "hidden" and op is None:
            return {"type": "hidden", "value": True}
        if low == "dialogue_active" and op is None:
            return {"type": "dialogue_active", "value": True}
        if low == "stability":
            if op is None or rhs is None or op not in _COMPARISON_OPS:
                raise TemplateSyntaxError(
                    "Bedingung 'stability' benötigt Operator und Zahl (z. B. 'stability < 50')."
                )
            num_val = _parse_scalar_token(rhs)
            if isinstance(num_val, bool) or not isinstance(num_val, (int, float)):
                raise TemplateSyntaxError(
                    f"'stability' erwartet eine Zahl, erhalten: {rhs!r}"
                )
            return {"type": "stability", "op": op, "value": float(num_val)}
        if low == "gravity":
            if op is None or rhs is None or op not in _COMPARISON_OPS:
                raise TemplateSyntaxError(
                    "Bedingung 'gravity' benötigt Operator und Zahl (z. B. 'gravity == 0')."
                )
            num_val = _parse_scalar_token(rhs)
            if isinstance(num_val, bool) or not isinstance(num_val, (int, float)) or float(num_val) < 0:
                raise TemplateSyntaxError(
                    f"'gravity' erwartet eine Zahl >= 0, erhalten: {rhs!r}"
                )
            return _compile_comparison_condition(
                {"type": "gravity", "value": float(num_val)}, op
            )
        if low == "time_in_node":
            if op is None or rhs is None or op not in _COMPARISON_OPS:
                raise TemplateSyntaxError(
                    "Bedingung 'time_in_node' benötigt Operator und Zahl (z. B. 'time_in_node >= 5')."
                )
            num_val = _parse_scalar_token(rhs)
            if isinstance(num_val, bool) or not isinstance(num_val, (int, float)) or float(num_val) < 0:
                raise TemplateSyntaxError(
                    f"'time_in_node' erwartet eine Zahl >= 0, erhalten: {rhs!r}"
                )
            return _compile_comparison_condition(
                {"type": "time_in_node", "value": float(num_val)}, op
            )
        raise TemplateSyntaxError(
            f"Unbekanntes Bedingungs-Prädikat '{atom}' (erwartet Prefix wie knows:, has:, dark, rel:, clock:, ...)."
        )

    prefix, rest = atom.split(":", 1)
    prefix_low = prefix.lower()
    if not rest:
        raise TemplateSyntaxError(f"Bedingung '{atom}' hat einen leeren Wert.")

    if prefix_low == "knows":
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        return {"type": "knowledge", "value": _strip_outer_quotes(rest)}

    if prefix_low == "dark":
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        return {"type": "room_dark", "room": rest.strip(), "value": True}

    if prefix_low == "hidden":
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        return {"type": "hidden", "value": rest.strip()}

    if prefix_low == "weather":
        if op is not None and op not in {"==", "!="}:
            raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
        cond: dict[str, Any] = {"type": "weather", "value": _strip_outer_quotes(rhs or rest)}
        if op == "!=":
            cond["not"] = True
        return cond

    if prefix_low in {"location", "in"}:
        if op is not None and op not in {"==", "!="}:
            raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
        cond = {"type": "location", "value": _strip_outer_quotes(rhs or rest)}
        if op == "!=":
            cond["not"] = True
        return cond

    if prefix_low == "room_state":
        if op is not None and op not in {"==", "!="}:
            raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
        if "." in rest and op is None:
            room_id, state_val = rest.split(".", 1)
            if not room_id.strip() or not state_val.strip():
                raise TemplateSyntaxError(f"Ungültige Bedingung '{atom}'.")
            return {"type": "room_state", "room": room_id.strip(), "value": state_val.strip()}
        if op is not None and rhs is not None:
            cond = {"type": "room_state", "room": rest.strip(), "value": _strip_outer_quotes(rhs)}
            if op == "!=":
                cond["not"] = True
            return cond
        return {"type": "room_state", "value": _strip_outer_quotes(rest)}

    if prefix_low in {"has", "inventory"}:
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        return {"type": "inventory", "item": rest.strip()}

    if prefix_low == "trait":
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        return {"type": "has_trait", "trait": _strip_outer_quotes(rest)}

    if prefix_low == "event":
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        return {"type": "event_triggered", "event": rest.strip()}

    if prefix_low == "phase":
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        phase = rest.strip()
        if phase not in VALID_TIME_PHASES:
            raise TemplateSyntaxError(
                f"Unbekannte Tageszeit-Phase '{phase}' (erlaubt: {sorted(VALID_TIME_PHASES)})."
            )
        return {"type": "time_of_day", "phase": phase}

    if prefix_low == "item_at":
        if op is not None or "@" not in rest:
            raise TemplateSyntaxError(
                f"'{atom}' erwartet Format 'item_at:<item_id>@<location>'."
            )
        item_id, loc = rest.split("@", 1)
        if not item_id.strip() or not loc.strip():
            raise TemplateSyntaxError(f"Ungültige Bedingung '{atom}'.")
        return {"type": "item_location", "item": item_id.strip(), "location": loc.strip()}

    if prefix_low == "npc_at":
        if op is not None or "@" not in rest:
            raise TemplateSyntaxError(
                f"'{atom}' erwartet Format 'npc_at:<npc_id>@<room_id>'."
            )
        npc_id, room_id = rest.split("@", 1)
        if not npc_id.strip() or not room_id.strip():
            raise TemplateSyntaxError(f"Ungültige Bedingung '{atom}'.")
        return {"type": "npc_location", "npc": npc_id.strip(), "location": room_id.strip()}

    if prefix_low == "npc_here":
        if op is not None:
            raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
        return {"type": "npc_with_player", "npc": rest.strip()}

    if prefix_low == "npc_state":
        if op is not None:
            if op not in {"==", "!="} or rhs is None:
                raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
            cond = {"type": "npc_state", "npc": rest.strip(), "state": _strip_outer_quotes(rhs)}
            if op == "!=":
                cond["not"] = True
            return cond
        if "." not in rest:
            raise TemplateSyntaxError(
                f"'{atom}' erwartet 'npc_state:<npc>.<state>' oder 'npc_state:<npc> == <state>'."
            )
        npc_id, st = rest.split(".", 1)
        if not npc_id.strip() or not st.strip():
            raise TemplateSyntaxError(f"Ungültige Bedingung '{atom}'.")
        return {"type": "npc_state", "npc": npc_id.strip(), "state": st.strip()}

    if prefix_low == "obj":
        if "." in rest:
            obj_id, attr = rest.split(".", 1)
        else:
            obj_id, attr = rest, "state"
        obj_id = obj_id.strip()
        attr = attr.strip()
        if not obj_id or not attr:
            raise TemplateSyntaxError(f"Ungültige Bedingung '{atom}'.")
        if attr in {"is_open", "open"}:
            field_name = "is_open"
        elif attr in {"is_locked", "locked"}:
            field_name = "is_locked"
        elif attr == "lit":
            field_name = "lit"
        elif attr == "state":
            field_name = "state"
        else:
            raise TemplateSyntaxError(
                f"Unbekanntes Objekt-Attribut '{attr}' in '{atom}' (erlaubt: is_open, is_locked, lit, state)."
            )

        if op is None:
            if field_name == "state":
                raise TemplateSyntaxError(
                    f"'{atom}' benötigt für 'state' einen Vergleich wie '== broken'."
                )
            return {"type": "object_state", "item": obj_id, field_name: True}

        if op not in {"==", "!="} or rhs is None:
            raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
        parsed = _parse_scalar_token(rhs)
        if field_name in {"is_open", "is_locked", "lit"}:
            if not isinstance(parsed, bool):
                raise TemplateSyntaxError(
                    f"Objekt-Flag '{field_name}' erwartet true/false, erhalten: {rhs!r}."
                )
            cond = {"type": "object_state", "item": obj_id, field_name: parsed}
        else:
            cond = {"type": "object_state", "item": obj_id, "state": str(parsed)}
        if op == "!=":
            cond["not"] = True
        return cond

    if prefix_low == "quest":
        if "." not in rest:
            raise TemplateSyntaxError(
                f"'{atom}' erwartet Format 'quest:<quest_id>.<status|stage>'."
            )
        quest_id, tail = rest.split(".", 1)
        quest_id = quest_id.strip()
        tail = tail.strip()
        if not quest_id or not tail:
            raise TemplateSyntaxError(f"Ungültige Bedingung '{atom}'.")
        if op is not None:
            if op not in {"==", "!="} or rhs is None:
                raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
            if tail in {"stage", "visited_stage"}:
                val = _parse_scalar_token(rhs)
                if isinstance(val, bool) or not isinstance(val, int):
                    raise TemplateSyntaxError(f"Quest-Stage erwartet Ganzzahl, erhalten: {rhs!r}")
                cond = {"type": "quest_state", "quest": quest_id, tail: val}
            elif tail in {"status", "outcome"}:
                cond = {"type": "quest_state", "quest": quest_id, tail: _strip_outer_quotes(rhs)}
            else:
                raise TemplateSyntaxError(f"Unbekanntes Quest-Feld '{tail}' in '{atom}'.")
            if op == "!=":
                cond["not"] = True
            return cond
        if tail.isdigit():
            return {"type": "quest_state", "quest": quest_id, "stage": int(tail)}
        return {"type": "quest_state", "quest": quest_id, "status": tail}

    if prefix_low == "tree":
        if "." not in rest:
            raise TemplateSyntaxError(
                f"'{atom}' erwartet Format 'tree:<tree_id>.<node>' oder 'tree:<tree_id>.status == ...'."
            )
        tree_id, tail = rest.split(".", 1)
        tree_id = tree_id.strip()
        tail = tail.strip()
        if not tree_id or not tail:
            raise TemplateSyntaxError(f"Ungültige Bedingung '{atom}'.")
        if op is not None:
            if op not in {"==", "!="} or rhs is None:
                raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
            if tail not in {"status", "node", "outcome", "visited_node", "visited_branch"}:
                raise TemplateSyntaxError(f"Unbekanntes Tree-Feld '{tail}' in '{atom}'.")
            cond = {"type": "tree_state", "tree": tree_id, tail: _strip_outer_quotes(rhs)}
            if op == "!=":
                cond["not"] = True
            return cond
        return {"type": "tree_state", "tree": tree_id, "node": tail}

    if prefix_low == "gravity":
        if op is None or rhs is None or op not in _COMPARISON_OPS:
            raise TemplateSyntaxError(
                f"'{atom}' benötigt Operator und Zahl (z. B. 'gravity:{rest} == 0')."
            )
        num_val = _parse_scalar_token(rhs)
        if isinstance(num_val, bool) or not isinstance(num_val, (int, float)) or float(num_val) < 0:
            raise TemplateSyntaxError(f"'gravity' erwartet Zahl >= 0, erhalten: {rhs!r}")
        return _compile_comparison_condition(
            {"type": "gravity", "room": rest.strip(), "value": float(num_val)}, op
        )

    if prefix_low == "time_in_node":
        if op is None or rhs is None or op not in _COMPARISON_OPS:
            raise TemplateSyntaxError(
                f"'{atom}' benötigt Operator und Zahl (z. B. 'time_in_node:{rest} >= 5')."
            )
        num_val = _parse_scalar_token(rhs)
        if isinstance(num_val, bool) or not isinstance(num_val, (int, float)) or float(num_val) < 0:
            raise TemplateSyntaxError(f"'time_in_node' erwartet Zahl >= 0, erhalten: {rhs!r}")
        return _compile_comparison_condition(
            {"type": "time_in_node", "tree": rest.strip(), "value": float(num_val)}, op
        )

    if prefix_low == "resource":
        item_id = rest.strip()
        if op is None:
            return {"type": "resource", "item": item_id, "op": ">=", "amount": 1}
        if rhs is None or op not in _COMPARISON_OPS:
            raise TemplateSyntaxError(f"'{atom}' benötigt gültigen Operator und Menge.")
        num_val = _parse_scalar_token(rhs)
        if isinstance(num_val, bool) or not isinstance(num_val, (int, float)) or float(num_val) < 0:
            raise TemplateSyntaxError(f"'resource' erwartet Menge >= 0, erhalten: {rhs!r}")
        return _compile_comparison_condition(
            {"type": "resource", "item": item_id, "amount": float(num_val)}, op
        )

    if prefix_low == "rel":
        if "." not in rest:
            raise TemplateSyntaxError(
                f"'{atom}' erwartet Format 'rel:<npc>[->tgt].<trust|suspicion|attitude|tag:<tag>>'."
            )
        actor_part, aspect = rest.split(".", 1)
        src, tgt = _split_actor_pair(actor_part, context=atom)
        aspect = aspect.strip()
        if aspect.startswith("tag:"):
            if op is not None:
                raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
            tag_val = _strip_outer_quotes(aspect[4:])
            if not tag_val:
                raise TemplateSyntaxError(f"Leeres Relationship-Tag in '{atom}'.")
            return {"type": "rel_value", "source": src, "target": tgt, "tag": tag_val}
        if aspect.startswith("attitude:"):
            if op is not None:
                raise TemplateSyntaxError(f"'{atom}' akzeptiert keinen Vergleichsoperator '{op}'.")
            att = _strip_outer_quotes(aspect.split(":", 1)[1])
            if att not in VALID_ATTITUDES:
                raise TemplateSyntaxError(
                    f"Ungültige Attitude '{att}' (erlaubt: {sorted(VALID_ATTITUDES)})."
                )
            return {"type": "rel_value", "source": src, "target": tgt, "attitude": att}
        if aspect == "attitude":
            if op not in {"==", "!="} or rhs is None:
                raise TemplateSyntaxError(
                    f"'{atom}' erwartet '== <attitude>' oder '!= <attitude>'."
                )
            att = _strip_outer_quotes(rhs)
            if att not in VALID_ATTITUDES:
                raise TemplateSyntaxError(
                    f"Ungültige Attitude '{att}' (erlaubt: {sorted(VALID_ATTITUDES)})."
                )
            cond = {"type": "rel_value", "source": src, "target": tgt, "attitude": att}
            if op == "!=":
                cond["not"] = True
            return cond
        if aspect in {"trust", "suspicion"}:
            if op is None or rhs is None or op not in _COMPARISON_OPS:
                raise TemplateSyntaxError(
                    f"'{atom}' benötigt Vergleichsoperator und Zahl (z. B. '{atom} >= 20')."
                )
            num_val = _parse_scalar_token(rhs)
            if isinstance(num_val, bool) or not isinstance(num_val, (int, float)):
                raise TemplateSyntaxError(
                    f"Metrik '{aspect}' erwartet eine Zahl, erhalten: {rhs!r}"
                )
            return _compile_comparison_condition(
                {
                    "type": "rel_value",
                    "source": src,
                    "target": tgt,
                    "metric": aspect,
                    "value": float(num_val),
                },
                op,
            )
        raise TemplateSyntaxError(
            f"Unbekannter Relationship-Aspekt '{aspect}' in '{atom}'."
        )

    if prefix_low == "clock":
        if "." in rest:
            clock_id, field = rest.split(".", 1)
            clock_id = clock_id.strip()
            field = field.strip()
            if not clock_id or not field:
                raise TemplateSyntaxError(f"Ungültige Clock-Bedingung '{atom}'.")
            if field in {"completed", "active"}:
                if op is None:
                    return {"type": "clock_state", "clock": clock_id, field: True}
                if op not in {"==", "!="} or rhs is None:
                    raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
                bool_val = _parse_scalar_token(rhs)
                if not isinstance(bool_val, bool):
                    raise TemplateSyntaxError(
                        f"'{atom}' erwartet true/false, erhalten: {rhs!r}"
                    )
                cond = {"type": "clock_state", "clock": clock_id, field: bool_val}
                if op == "!=":
                    cond["not"] = True
                return cond
            if field == "ratio":
                if op is None or rhs is None or op not in _COMPARISON_OPS:
                    raise TemplateSyntaxError(f"'{atom}' benötigt Operator und Wert 0..1.")
                num_val = _parse_scalar_token(rhs)
                if (
                    isinstance(num_val, bool)
                    or not isinstance(num_val, (int, float))
                    or not (0.0 <= float(num_val) <= 1.0)
                ):
                    raise TemplateSyntaxError(
                        f"Clock-Ratio erwartet Zahl zwischen 0.0 und 1.0, erhalten: {rhs!r}"
                    )
                return _compile_comparison_condition(
                    {"type": "clock_state", "clock": clock_id, "ratio": float(num_val)},
                    op,
                )
            raise TemplateSyntaxError(
                f"Unbekanntes Clock-Feld '{field}' in '{atom}'."
            )
        clock_id = rest.strip()
        if op is None or rhs is None or op not in _COMPARISON_OPS:
            raise TemplateSyntaxError(
                f"'{atom}' benötigt Vergleich oder .completed/.active (z. B. 'clock:{clock_id} >= 3')."
            )
        num_val = _parse_scalar_token(rhs)
        if isinstance(num_val, bool) or not isinstance(num_val, (int, float)) or float(num_val) < 0:
            raise TemplateSyntaxError(f"Clock-Wert erwartet Zahl >= 0, erhalten: {rhs!r}")
        return _compile_comparison_condition(
            {"type": "clock_state", "clock": clock_id, "value": float(num_val)}, op
        )

    if prefix_low == "param":
        param_name = rest.strip()
        if not param_name:
            raise TemplateSyntaxError(f"Leerer Parametername in '{atom}'.")
        if op is None:
            return {"type": "__param__", "name": param_name, "op": "truthy", "value": True}
        if op not in {"==", "!="} or rhs is None:
            raise TemplateSyntaxError(f"'{atom}' unterstützt nur == oder !=.")
        return {
            "type": "__param__",
            "name": param_name,
            "op": op,
            "value": _strip_outer_quotes(rhs),
        }

    raise TemplateSyntaxError(f"Unbekanntes Bedingungs-Präfix '{prefix}:' in '{atom}'.")


def parse_inline_condition(expr: str) -> dict[str, Any]:
    """Compile a declarative inline boolean expression into a ConditionSpec dict."""
    tokens = _tokenize_condition(expr)
    if not tokens:
        raise TemplateSyntaxError("Leere Bedingung in @if/@elif.")

    pos = 0

    def peek() -> tuple[str, str] | None:
        return tokens[pos] if pos < len(tokens) else None

    def consume() -> tuple[str, str]:
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        return tok

    def parse_or(depth: int = 0) -> dict[str, Any]:
        if depth > MAX_CONDITION_DEPTH:
            raise TemplateSyntaxError(
                f"Bedingung überschreitet maximale Verschachtelungstiefe ({MAX_CONDITION_DEPTH})."
            )
        node = parse_and(depth)
        items = [node]
        while (tok := peek()) is not None and tok[0] == "OR":
            consume()
            items.append(parse_and(depth))
        return items[0] if len(items) == 1 else {"type": "any", "conditions": items}

    def parse_and(depth: int = 0) -> dict[str, Any]:
        node = parse_not(depth)
        items = [node]
        while (tok := peek()) is not None and tok[0] == "AND":
            consume()
            items.append(parse_not(depth))
        return items[0] if len(items) == 1 else {"type": "all", "conditions": items}

    def parse_not(depth: int = 0) -> dict[str, Any]:
        if depth > MAX_CONDITION_DEPTH:
            raise TemplateSyntaxError(
                f"Bedingung überschreitet maximale Verschachtelungstiefe ({MAX_CONDITION_DEPTH})."
            )
        if (tok := peek()) is not None and tok[0] == "NOT":
            consume()
            inner = parse_not(depth + 1)
            if inner.get("type") in {"all", "any"}:
                neg = dict(inner)
                neg["not"] = not bool(neg.get("not", False))
                return neg
            neg = dict(inner)
            neg["not"] = not bool(neg.get("not", False))
            return neg
        return parse_primary(depth)

    def parse_primary(depth: int = 0) -> dict[str, Any]:
        tok = peek()
        if tok is None:
            raise TemplateSyntaxError(f"Unerwartetes Ende der Bedingung: {expr!r}")
        if tok[0] == "LPAREN":
            if depth + 1 > MAX_CONDITION_DEPTH:
                raise TemplateSyntaxError(
                    f"Bedingung überschreitet maximale Verschachtelungstiefe ({MAX_CONDITION_DEPTH})."
                )
            consume()
            inner = parse_or(depth + 1)
            closing = peek()
            if closing is None or closing[0] != "RPAREN":
                raise TemplateSyntaxError(f"Schließende Klammer ')' fehlt in: {expr!r}")
            consume()
            return inner
        if tok[0] != "ATOM":
            raise TemplateSyntaxError(
                f"Unerwartetes Token '{tok[1]}' in Bedingung: {expr!r}"
            )
        atom = consume()[1]
        next_tok = peek()
        if next_tok is not None and next_tok[0] == "OP":
            op = consume()[1]
            rhs_tok = peek()
            if rhs_tok is None or rhs_tok[0] != "ATOM":
                raise TemplateSyntaxError(
                    f"Rechter Operand nach '{op}' fehlt in Bedingung: {expr!r}"
                )
            rhs = consume()[1]
            return _compile_predicate(atom, op, rhs)
        return _compile_predicate(atom)

    result = parse_or()
    if pos < len(tokens):
        raise TemplateSyntaxError(
            f"Unerwartetes Token '{tokens[pos][1]}' in Bedingung: {expr!r}"
        )
    return result


def _parse_call_args(raw_args: str, context: str) -> dict[str, str]:
    args: dict[str, str] = {}
    cleaned = raw_args.strip()
    if not cleaned:
        return args
    idx = 0
    length = len(cleaned)
    while idx < length:
        while idx < length and (cleaned[idx].isspace() or cleaned[idx] == ","):
            idx += 1
        if idx >= length:
            break
        key_start = idx
        while idx < length and (cleaned[idx].isalnum() or cleaned[idx] == "_"):
            idx += 1
        key = cleaned[key_start:idx]
        if not key or not _IDENT_RE.fullmatch(key):
            raise TemplateSyntaxError(f"Ungültiger Parametername in {context}: {raw_args!r}")
        while idx < length and cleaned[idx].isspace():
            idx += 1
        if idx >= length or cleaned[idx] != "=":
            raise TemplateSyntaxError(
                f"Erwartet 'key=value' in {context}, erhalten: {raw_args!r}"
            )
        idx += 1
        while idx < length and cleaned[idx].isspace():
            idx += 1
        if idx >= length:
            raise TemplateSyntaxError(f"Fehlender Wert für '{key}' in {context}.")
        if cleaned[idx] in {'"', "'"}:
            quote = cleaned[idx]
            idx += 1
            val_buf: list[str] = []
            closed = False
            while idx < length:
                c = cleaned[idx]
                if c == "\\" and idx + 1 < length:
                    val_buf.append(cleaned[idx + 1])
                    idx += 2
                    continue
                if c == quote:
                    idx += 1
                    closed = True
                    break
                val_buf.append(c)
                idx += 1
            if not closed:
                raise TemplateSyntaxError(f"Nicht geschlossener String für '{key}' in {context}.")
            args[key] = "".join(val_buf)
        else:
            val_start = idx
            while idx < length and cleaned[idx] != ",":
                idx += 1
            args[key] = cleaned[val_start:idx].strip()
    return args


def _parse_snippet_call(call_spec: str, context: str) -> tuple[str, dict[str, str]]:
    match = _SNIPPET_CALL_RE.fullmatch(call_spec.strip())
    if not match:
        raise TemplateSyntaxError(f"Ungültiger Snippet-Aufruf '{call_spec}' in {context}.")
    name = match.group(1)
    raw_args = match.group(2)
    args = _parse_call_args(raw_args, context) if raw_args is not None else {}
    return name, args


def _is_directive_at(text: str, at_idx: int) -> tuple[bool, str | None]:
    match = _DIRECTIVE_AT_RE.match(text, at_idx)
    if not match:
        return False, None
    name = match.group(1)
    name_low = name.lower()
    # Preceded by start-of-string or whitespace -> always treat as directive attempt
    if at_idx == 0 or text[at_idx - 1].isspace():
        return True, name_low
    # Adjacent to text (e.g. "dunkel@else:" or "text@endif"): only known/forbidden directives
    if name_low in ALLOWED_DIRECTIVES or name_low in FORBIDDEN_DIRECTIVES:
        after = match.end()
        if after < len(text) and text[after] == "." and after + 1 < len(text) and text[after + 1].isalpha():
            return False, None
        return True, name_low
    return False, None


def _is_at_line_start(text: str, pos: int) -> tuple[bool, int]:
    """Return (at_line_start, line_start_idx) if only spaces/tabs precede ``pos`` on this line."""
    line_start = text.rfind("\n", 0, pos)
    start_idx = 0 if line_start == -1 else line_start + 1
    prefix = text[start_idx:pos]
    return (prefix.strip(" \t") == ""), start_idx


def _scan_condition_header(text: str, start: int) -> tuple[str, int, bool]:
    """Scan header after ``@if `` or ``@elif `` returning (cond_expr, next_pos, is_block)."""
    length = len(text)
    idx = start
    paren_depth = 0
    quote: str | None = None
    while idx < length:
        ch = text[idx]
        if quote is not None:
            if ch == "\\" and idx + 1 < length:
                idx += 2
                continue
            if ch == quote:
                quote = None
            idx += 1
            continue
        if ch in {'"', "'"}:
            quote = ch
            idx += 1
            continue
        if ch == "(":
            paren_depth += 1
            idx += 1
            continue
        if ch == ")":
            if paren_depth > 0:
                paren_depth -= 1
            idx += 1
            continue
        if paren_depth == 0:
            if ch == "\n":
                raw = text[start:idx].rstrip(" \t")
                if raw.endswith(":"):
                    raw = raw[:-1].rstrip(" \t")
                return raw, idx + 1, True
            if ch == ":":
                next_ch = text[idx + 1] if idx + 1 < length else ""
                # Only treat ':' as the inline/block body delimiter when followed by whitespace,
                # EOF, or '@'; internal colons like 'weather:storm' keep scanning.
                if next_ch == "" or next_ch in {" ", "\t", "\n", "\r", "@"}:
                    raw = text[start:idx].strip()
                    if next_ch in {"\n", "\r"}:
                        if next_ch == "\r" and idx + 2 < length and text[idx + 2] == "\n":
                            pos_after = idx + 3
                        else:
                            pos_after = idx + 2
                        return raw, pos_after, True
                    # If only horizontal spaces remain until newline/EOF, treat as block header
                    scan = idx + 1
                    while scan < length and text[scan] in {" ", "\t"}:
                        scan += 1
                    if scan < length and text[scan] == "\n":
                        return raw, scan + 1, True
                    if scan >= length:
                        return raw, scan, True
                    pos_after = idx + 1
                    if pos_after < length and text[pos_after] == " ":
                        pos_after += 1
                    return raw, pos_after, False
        idx += 1
    raw = text[start:length].rstrip(" \t")
    if raw.endswith(":"):
        raw = raw[:-1].rstrip(" \t")
    return raw, length, True


def _scan_simple_directive_tail(text: str, after_kw: int, at_line_start: bool) -> tuple[int, bool]:
    """Consume optional ':' and line ending after @else or @endif."""
    length = len(text)
    idx = after_kw
    has_colon = False
    if idx < length and text[idx] == ":":
        has_colon = True
        idx += 1

    # Check if only horizontal whitespace remains up to newline or EOF
    scan = idx
    while scan < length and text[scan] in {" ", "\t"}:
        scan += 1
    if at_line_start and (scan == length or text[scan] == "\n"):
        return (scan + 1 if scan < length and text[scan] == "\n" else scan), True

    if has_colon and idx < length and text[idx] == " ":
        idx += 1
    return idx, False


def _scan_include_spec(text: str, start: int) -> tuple[str, int]:
    """Read `name` or `name(k=v, ...)` after `@include `."""
    length = len(text)
    idx = start
    while idx < length and text[idx] in {" ", "\t"}:
        idx += 1
    spec_start = idx
    while idx < length and (text[idx].isalnum() or text[idx] == "_"):
        idx += 1
    if idx < length and text[idx] == "(":
        quote: str | None = None
        depth = 1
        idx += 1
        while idx < length and depth > 0:
            ch = text[idx]
            if quote is not None:
                if ch == "\\" and idx + 1 < length:
                    idx += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in {'"', "'"}:
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            idx += 1
        if depth != 0:
            raise TemplateSyntaxError(f"Nicht geschlossener @include-Aufruf ab {text[spec_start:idx]!r}")
    return text[spec_start:idx].strip(), idx


def _parse_template(text: str) -> list[Any]:
    """Parse template text into an AST of text, include, and conditional nodes."""
    pos = 0
    length = len(text)

    def parse_block(
        stop_directives: frozenset[str], *, block_depth: int = 0
    ) -> tuple[list[Any], str | None, int]:
        if block_depth > MAX_IF_NESTING_DEPTH:
            raise TemplateSyntaxError(
                f"Template überschreitet maximale @if-Verschachtelungstiefe ({MAX_IF_NESTING_DEPTH})."
            )
        nonlocal pos
        nodes: list[Any] = []
        literal_start = pos

        def flush_literal(end_idx: int) -> None:
            if end_idx > literal_start:
                nodes.append(_TextNode(text[literal_start:end_idx]))

        while pos < length:
            at_pos = text.find("@", pos)
            if at_pos == -1:
                flush_literal(length)
                pos = length
                return nodes, None, pos

            is_dir, dir_name = _is_directive_at(text, at_pos)
            if not is_dir or dir_name is None:
                pos = at_pos + 1
                continue

            if dir_name in FORBIDDEN_DIRECTIVES:
                raise TemplateSyntaxError(
                    f"Direktive '@{dir_name}' ist verboten: Narratrix-Templates sind rein deklarativ (kein Python-Code)."
                )
            if dir_name not in ALLOWED_DIRECTIVES:
                raise TemplateSyntaxError(
                    f"Unbekannte Template-Direktive '@{dir_name}'."
                )

            at_line_start, line_start_idx = _is_at_line_start(text, at_pos)
            after_kw = at_pos + 1 + len(dir_name)

            if dir_name in stop_directives:
                # For line-start block directives, strip trailing line indent from previous literal
                if at_line_start:
                    # Peek if simple directive is block-formatted
                    if dir_name in {"else", "endif"}:
                        next_pos, consumed_line = _scan_simple_directive_tail(
                            text, after_kw, at_line_start
                        )
                        if consumed_line:
                            flush_literal(line_start_idx)
                        else:
                            flush_literal(at_pos)
                        pos = next_pos
                        return nodes, dir_name, pos
                    # elif on its own line: check condition tail
                    cond_start = after_kw
                    if cond_start < length and text[cond_start] in {" ", "\t"}:
                        while cond_start < length and text[cond_start] in {" ", "\t"}:
                            cond_start += 1
                    cond_expr, next_pos, is_block = _scan_condition_header(text, cond_start)
                    flush_literal(line_start_idx if is_block else at_pos)
                    pos = next_pos
                    return nodes, f"elif:{cond_expr}", pos

                flush_literal(at_pos)
                if dir_name in {"else", "endif"}:
                    next_pos, _ = _scan_simple_directive_tail(text, after_kw, False)
                    pos = next_pos
                    return nodes, dir_name, pos
                cond_start = after_kw
                while cond_start < length and text[cond_start] in {" ", "\t"}:
                    cond_start += 1
                cond_expr, next_pos, _ = _scan_condition_header(text, cond_start)
                pos = next_pos
                return nodes, f"elif:{cond_expr}", pos

            if dir_name in {"elif", "else", "endif"}:
                raise TemplateSyntaxError(
                    f"Unerwartete Direktive '@{dir_name}' ohne passendes '@if'."
                )

            if dir_name == "include":
                flush_literal(at_pos)
                spec, end_pos = _scan_include_spec(text, after_kw)
                if not spec:
                    raise TemplateSyntaxError("Direktive '@include' benötigt einen Snippet-Namen.")
                inc_name, inc_args = _parse_snippet_call(spec, "@include")
                nodes.append(_IncludeNode(name=inc_name, args=inc_args))
                pos = end_pos
                literal_start = pos
                continue

            # dir_name == "if"
            if after_kw < length and text[after_kw] not in {" ", "\t", "("}:
                raise TemplateSyntaxError("Direktive '@if' benötigt eine Bedingung.")
            cond_start = after_kw
            while cond_start < length and text[cond_start] in {" ", "\t"}:
                cond_start += 1
            cond_expr, next_pos, is_block = _scan_condition_header(text, cond_start)
            flush_literal(line_start_idx if (at_line_start and is_block) else at_pos)
            pos = next_pos
            branches: list[_IfBranch] = []
            else_body: list[Any] | None = None

            current_cond = parse_inline_condition(cond_expr)
            while True:
                body, stop_tok, pos = parse_block(
                    frozenset({"elif", "else", "endif"}), block_depth=block_depth + 1
                )
                branches.append(_IfBranch(condition=current_cond, body=body))
                if stop_tok is None:
                    raise TemplateSyntaxError("Unbeendeter '@if'-Block: '@endif' fehlt.")
                if stop_tok == "endif":
                    break
                if stop_tok == "else":
                    else_body, end_tok, pos = parse_block(
                        frozenset({"endif"}), block_depth=block_depth + 1
                    )
                    if end_tok != "endif":
                        raise TemplateSyntaxError("Unbeendeter '@else'-Block: '@endif' fehlt.")
                    break
                # stop_tok == "elif:<expr>"
                current_cond = parse_inline_condition(stop_tok[5:])

            nodes.append(_IfNode(branches=branches, else_body=else_body))
            literal_start = pos

        return nodes, None, pos

    ast, stray, _ = parse_block(frozenset())
    if stray is not None:
        raise TemplateSyntaxError(f"Unerwartete Direktive '@{stray}'.")
    return ast


def _validate_brace_expressions(
    text: str,
    *,
    snippets: Mapping[str, Any] | None,
    param_names: frozenset[str],
    context: str,
    refs_out: list[str],
) -> None:
    idx = 0
    length = len(text)
    while idx < length:
        open_idx = text.find("{", idx)
        if open_idx == -1:
            break
        # Find matching '}' respecting quotes
        scan = open_idx + 1
        quote: str | None = None
        close_idx = -1
        while scan < length:
            c = text[scan]
            if quote is not None:
                if c == "\\" and scan + 1 < length:
                    scan += 2
                    continue
                if c == quote:
                    quote = None
            elif c in {'"', "'"}:
                quote = c
            elif c == "}":
                close_idx = scan
                break
            elif c == "{":
                raise TemplateSyntaxError(f"Verschachtelte '{{' in Ausdruck in {context}.")
            scan += 1
        if close_idx == -1:
            raise TemplateSyntaxError(f"Nicht geschlossener '{{'-Ausdruck in {context}.")
        expr = text[open_idx + 1 : close_idx].strip()
        if not expr:
            raise TemplateSyntaxError(f"Leerer '{{}}'-Ausdruck in {context}.")
        idx = close_idx + 1

        if expr in BUILTIN_TEMPLATE_VARS or expr in param_names:
            continue
        if ":" in expr:
            prefix, rest = expr.split(":", 1)
            p_low = prefix.lower()
            if f"{p_low}:" not in _EXPR_VALID_NAMESPACE_PREFIXES:
                raise TemplateSyntaxError(
                    f"Unbekannter Ausdrucks-Prefix '{prefix}:' in '{{{expr}}}' ({context})."
                )
            if not rest.strip():
                raise TemplateSyntaxError(f"Leerer Ausdruck '{{{expr}}}' in {context}.")
            if p_low == "snippet":
                s_name, s_args = _parse_snippet_call(rest, f"{{{expr}}} ({context})")
                if snippets is not None:
                    if s_name not in snippets:
                        raise TemplateSyntaxError(
                            f"Unbekanntes Snippet '{s_name}' in '{{{expr}}}' ({context})."
                        )
                    _, s_defaults = _normalize_snippet_entry(s_name, snippets[s_name])
                    if s_defaults:
                        unknown_args = set(s_args) - set(s_defaults)
                        if unknown_args:
                            raise TemplateSyntaxError(
                                f"Unbekannte Snippet-Parameter {sorted(unknown_args)} für '{s_name}' in {context}."
                            )
                refs_out.append(s_name)
            elif p_low == "rel":
                if "." not in rest:
                    raise TemplateSyntaxError(
                        f"Ungültiger Relationship-Ausdruck '{{{expr}}}' in {context}."
                    )
                actor_part, metric = rest.split(".", 1)
                _split_actor_pair(actor_part, context=context or expr)
                if metric.strip() not in {"trust", "suspicion", "attitude"}:
                    raise TemplateSyntaxError(
                        f"Ungültige Relationship-Eigenschaft '{metric}' in '{{{expr}}}' ({context})."
                    )
            elif p_low == "clock":
                if "." in rest:
                    cid, field = rest.split(".", 1)
                    if not cid.strip() or field.strip() not in {"current", "max", "ratio"}:
                        raise TemplateSyntaxError(
                            f"Ungültiger Clock-Ausdruck '{{{expr}}}' in {context}."
                        )
            continue

        # Bare {word} expression must be a clean identifier (room/object/legacy placeholder)
        if not _IDENT_RE.fullmatch(expr):
            raise TemplateSyntaxError(
                f"Ungültiger Template-Ausdruck '{{{expr}}}' in {context}."
            )


def _walk_ast_validate(
    nodes: list[Any],
    *,
    snippets: Mapping[str, Any] | None,
    param_names: frozenset[str],
    context: str,
    condition_validator: Callable[[dict[str, Any], str], None] | None,
    refs_out: list[str],
) -> None:
    for node in nodes:
        if isinstance(node, _TextNode):
            _validate_brace_expressions(
                node.text,
                snippets=snippets,
                param_names=param_names,
                context=context,
                refs_out=refs_out,
            )
        elif isinstance(node, _IncludeNode):
            if snippets is not None:
                if node.name not in snippets:
                    raise TemplateSyntaxError(
                        f"Unbekanntes Snippet '{node.name}' in '@include {node.name}' ({context})."
                    )
                _, s_defaults = _normalize_snippet_entry(node.name, snippets[node.name])
                if s_defaults:
                    unknown_args = set(node.args) - set(s_defaults)
                    if unknown_args:
                        raise TemplateSyntaxError(
                            f"Unbekannte Snippet-Parameter {sorted(unknown_args)} für '@include {node.name}' ({context})."
                        )
            refs_out.append(node.name)
        elif isinstance(node, _IfNode):
            for branch in node.branches:
                if condition_validator is not None:
                    _validate_compiled_condition(
                        branch.condition, context=context, validator=condition_validator
                    )
                _walk_ast_validate(
                    branch.body,
                    snippets=snippets,
                    param_names=param_names,
                    context=context,
                    condition_validator=condition_validator,
                    refs_out=refs_out,
                )
            if node.else_body is not None:
                _walk_ast_validate(
                    node.else_body,
                    snippets=snippets,
                    param_names=param_names,
                    context=context,
                    condition_validator=condition_validator,
                    refs_out=refs_out,
                )


def _validate_compiled_condition(
    condition: dict[str, Any],
    *,
    context: str,
    validator: Callable[[dict[str, Any], str], None],
) -> None:
    ctype = condition.get("type")
    if ctype == "__param__":
        return
    if ctype in {"all", "any", "complex"}:
        for sub in condition.get("conditions", []):
            if isinstance(sub, dict):
                _validate_compiled_condition(sub, context=context, validator=validator)
        return
    validator(condition, context)


def validate_text_template(
    text: str,
    *,
    snippets: Mapping[str, Any] | None = None,
    context: str = "Template",
    param_names: frozenset[str] = frozenset(),
    condition_validator: Callable[[dict[str, Any], str], None] | None = None,
) -> list[str]:
    """Validate declarative template syntax, forbid @py:, and return referenced snippet IDs."""
    if not isinstance(text, str):
        raise TemplateSyntaxError(f"{context}: Template muss ein String sein.")
    if "@" not in text and "{" not in text:
        return []
    ast = _parse_template(text)
    refs_out: list[str] = []
    _walk_ast_validate(
        ast,
        snippets=snippets,
        param_names=param_names,
        context=context,
        condition_validator=condition_validator,
        refs_out=refs_out,
    )
    return refs_out


def _normalize_snippet_entry(
    name: str, entry: Any
) -> tuple[str, dict[str, str]]:
    if isinstance(entry, str):
        return entry, {}
    if isinstance(entry, dict) and isinstance(entry.get("text"), str):
        raw_defaults = entry.get("defaults") or {}
        if not isinstance(raw_defaults, dict):
            raise TemplateSyntaxError(
                f"Snippet '{name}': 'defaults' muss ein Dict sein."
            )
        defaults: dict[str, str] = {}
        for k, v in raw_defaults.items():
            if not isinstance(k, str) or not _IDENT_RE.fullmatch(k):
                raise TemplateSyntaxError(
                    f"Snippet '{name}': Ungültiger Default-Parametername '{k}'."
                )
            defaults[k] = str(v)
        return entry["text"], defaults
    raise TemplateSyntaxError(
        f"Snippet '{name}' muss ein String oder ein Dict mit 'text' sein."
    )


def validate_snippet_registry(
    snippets: Mapping[str, Any],
    *,
    condition_validator: Callable[[dict[str, Any], str], None] | None = None,
) -> None:
    """Validate all snippet definitions and reject cyclic @include / {snippet:...} graphs."""
    deps: dict[str, list[str]] = {}
    for name, raw_entry in snippets.items():
        if not isinstance(name, str) or not _IDENT_RE.fullmatch(name):
            raise TemplateSyntaxError(
                f"Ungültige Snippet-ID '{name}' (nur Buchstaben, Ziffern, '_' erlaubt)."
            )
        body, defaults = _normalize_snippet_entry(name, raw_entry)
        deps[name] = validate_text_template(
            body,
            snippets=snippets,
            context=f"Snippet '{name}'",
            param_names=frozenset(defaults.keys()),
            condition_validator=condition_validator,
        )

    visiting: set[str] = set()
    visited: set[str] = set()
    expansion_costs: dict[str, int] = {}

    def dfs(node: str, trail: list[str]) -> int:
        if node in visiting:
            cycle = " -> ".join(trail + [node])
            raise TemplateSyntaxError(f"Zyklischer Snippet-Aufruf erkannt: {cycle}.")
        if node in visited:
            return expansion_costs[node]
        visiting.add(node)
        total_expansions = 1
        for target in deps.get(node, []):
            if target in snippets:
                total_expansions += dfs(target, trail + [node])
                if total_expansions > MAX_SNIPPET_EXPANSIONS:
                    raise TemplateSyntaxError(
                        f"Snippet '{node}' überschreitet Expansionslimit ({MAX_SNIPPET_EXPANSIONS})."
                    )
        visiting.remove(node)
        visited.add(node)
        expansion_costs[node] = total_expansions
        return total_expansions

    for snippet_name in snippets:
        dfs(snippet_name, [])


def extract_bare_room_placeholders(text: str) -> list[str]:
    """Return bare `{word}` placeholders in room text, excluding built-in template variables."""
    if "{" not in text:
        return []
    return [
        token
        for token in _BARE_PLACEHOLDER_RE.findall(text)
        if token not in BUILTIN_TEMPLATE_VARS
    ]


def _evaluate_condition_node(
    game: GameState, condition: dict[str, Any], params: Mapping[str, str] | None
) -> bool:
    ctype = condition.get("type")
    if ctype == "__param__":
        p_name = str(condition.get("name", ""))
        p_op = str(condition.get("op", "truthy"))
        p_expected = condition.get("value")
        actual = params.get(p_name, "") if params else ""
        if p_op == "truthy":
            res = bool(actual) and actual.lower() not in {"false", "0", "none"}
        elif p_op == "==":
            res = actual == str(p_expected)
        elif p_op == "!=":
            res = actual != str(p_expected)
        else:
            res = False
        return (not res) if condition.get("not") else res

    if ctype in {"all", "any", "complex"}:
        subs = condition.get("conditions", [])
        if not isinstance(subs, list) or not subs:
            return False
        results = [_evaluate_condition_node(game, sub, params) for sub in subs]
        if ctype == "all":
            res = all(results)
        elif ctype == "any":
            res = any(results)
        else:
            op_str = str(condition.get("operator", "AND")).upper()
            res = all(results) if op_str == "AND" else any(results)
        return (not res) if condition.get("not") else res

    if not hasattr(game, "events"):
        return False
    return game.events.evaluate_condition(condition)


def _format_num(value: float | int) -> str:
    num = float(value)
    if num.is_integer():
        return str(int(round(num)))
    return f"{num:.1f}"


def _format_room_entity_placeholder(game: GameState, key: str) -> str:
    obj = game.objects.get(key)
    if obj:
        display = str(obj[ATTR_NAME])
        if obj.get("state") == STATE_SABOTAGED:
            display += Texts.STATE_TAG_SABOTAGED
        elif obj.get("state") == STATE_BROKEN:
            display += Texts.STATE_TAG_BROKEN
        elif obj.get("type") == "container" and not obj.get("hide_container_tag"):
            if obj.get("is_open"):
                display += Texts.STATE_TAG_OPEN
            else:
                display += (
                    Texts.STATE_TAG_LOCKED
                    if obj.get("is_locked")
                    else Texts.STATE_TAG_CLOSED
                )
        return display
    target_room = game.rooms.get(key)
    return str(target_room[ATTR_NAME]) if target_room else f"ERROR:{key}"


def _resolve_expression(
    game: GameState,
    expr: str,
    *,
    context_npc: NPCData | None,
    params: Mapping[str, str] | None,
    allow_room_placeholders: bool,
    depth: int,
    stack: frozenset[str],
    budget: _RenderBudget | None = None,
) -> str:
    if params is not None and expr in params:
        return str(params[expr])

    if expr == "time":
        return game.format_time_display()
    if expr == "turn":
        return str(game.time)
    if expr == "weather":
        return str(getattr(game, "weather", "clear"))
    if expr in {"room", "room_name"}:
        room = game.rooms.get(game.location, {})
        return str(room.get(ATTR_NAME, game.location))
    if expr == "stability":
        return _format_num(getattr(game, "stability", 100.0))
    if expr == "npc":
        if context_npc is not None:
            return str(context_npc.get(ATTR_NAME, context_npc.get("id", "")))
        return "{npc}"

    if ":" in expr:
        prefix, rest = expr.split(":", 1)
        p_low = prefix.lower()
        rest_clean = rest.strip()

        if p_low == "snippet":
            name, call_args = _parse_snippet_call(rest_clean, expr)
            return _render_snippet(
                game,
                name,
                call_args,
                context_npc=context_npc,
                allow_room_placeholders=allow_room_placeholders,
                depth=depth,
                stack=stack,
                budget=budget,
            )

        if p_low == "npc_name":
            npc = next(
                (
                    n
                    for n in game.npcs
                    if n.get("id") == rest_clean or n.get(ATTR_NAME) == rest_clean
                ),
                None,
            )
            return str(npc.get(ATTR_NAME, rest_clean)) if npc else rest_clean

        if p_low == "obj":
            return _format_room_entity_placeholder(game, rest_clean)

        if p_low in {"obj_name", "item"}:
            obj = game.objects.get(rest_clean)
            return str(obj.get(ATTR_NAME, rest_clean)) if obj else rest_clean

        if p_low == "room":
            room = game.rooms.get(rest_clean)
            return str(room.get(ATTR_NAME, rest_clean)) if room else rest_clean

        if p_low == "resource":
            return _format_num(CommonHandler.count_resource_in_inventory(game, rest_clean))

        if p_low == "rel":
            if "." not in rest_clean:
                return f"{{{expr}}}"
            actor_part, metric = rest_clean.split(".", 1)
            src, tgt = _split_actor_pair(actor_part, context=expr)
            if not hasattr(game, "relationships"):
                return "0"
            rec = game.relationships.get(src, tgt)
            m_clean = metric.strip()
            if m_clean == "attitude":
                return str(rec.get("attitude", "neutral"))
            if m_clean in {"trust", "suspicion"}:
                return _format_num(rec.get(m_clean, 0))
            return f"{{{expr}}}"

        if p_low == "clock":
            if "." in rest_clean:
                cid, field = rest_clean.split(".", 1)
                cid = cid.strip()
                field = field.strip()
            else:
                cid, field = rest_clean, "current"
            if not hasattr(game, "clocks") or cid not in game.clocks.definitions:
                return "0"
            c_def = game.clocks.definitions[cid]
            c_state = game.clocks.states.get(cid, {})
            cur_val = int(c_state.get("current", 0))
            max_val = max(1, int(c_def.get("max", 4)))
            if field == "max":
                return str(max_val)
            if field == "ratio":
                return f"{cur_val}/{max_val}"
            return str(cur_val)

        return f"{{{expr}}}"

    if allow_room_placeholders:
        return _format_room_entity_placeholder(game, expr)

    return f"{{{expr}}}"


def _interpolate_expressions(
    game: GameState,
    text: str,
    *,
    context_npc: NPCData | None,
    params: Mapping[str, str] | None,
    allow_room_placeholders: bool,
    depth: int,
    stack: frozenset[str],
    budget: _RenderBudget | None = None,
) -> str:
    if "{" not in text:
        return text
    out: list[str] = []
    idx = 0
    length = len(text)
    while idx < length:
        open_idx = text.find("{", idx)
        if open_idx == -1:
            out.append(text[idx:])
            break
        out.append(text[idx:open_idx])
        scan = open_idx + 1
        quote: str | None = None
        close_idx = -1
        while scan < length:
            c = text[scan]
            if quote is not None:
                if c == "\\" and scan + 1 < length:
                    scan += 2
                    continue
                if c == quote:
                    quote = None
            elif c in {'"', "'"}:
                quote = c
            elif c == "}":
                close_idx = scan
                break
            scan += 1
        if close_idx == -1:
            out.append(text[open_idx:])
            break
        expr = text[open_idx + 1 : close_idx].strip()
        out.append(
            _resolve_expression(
                game,
                expr,
                context_npc=context_npc,
                params=params,
                allow_room_placeholders=allow_room_placeholders,
                depth=depth,
                stack=stack,
                budget=budget,
            )
        )
        idx = close_idx + 1
    return "".join(out)


def _strip_tail_chars(chunks: list[str], chars: str) -> None:
    while chunks:
        trimmed = chunks[-1].rstrip(chars)
        if trimmed:
            chunks[-1] = trimmed
            return
        chunks.pop()


def _apply_glue(text: str) -> str:
    """Apply `<>` glue operator across line breaks while preserving intentional single space."""
    if "<>" not in text:
        return text
    segments = text.split("<>")
    out_chunks: list[str] = []
    if segments[0]:
        out_chunks.append(segments[0])

    total_segs = len(segments)
    for idx in range(1, total_segs):
        seg = segments[idx]
        left_had_space = False
        if out_chunks:
            tail = out_chunks[-1]
            if tail.endswith((" ", "\t")):
                _strip_tail_chars(out_chunks, " \t")
                if out_chunks and not out_chunks[-1].endswith("\n"):
                    left_had_space = True
            if out_chunks and out_chunks[-1].endswith("\n"):
                _strip_tail_chars(out_chunks, "\n \t")

        right_had_space = seg.startswith((" ", "\t"))
        seg_stripped = seg.lstrip(" \t\r\n")
        has_more = idx < total_segs - 1

        if out_chunks and (seg_stripped or has_more) and (left_had_space or right_had_space):
            out_chunks.append(" ")
        if seg_stripped:
            out_chunks.append(seg_stripped)

    return "".join(out_chunks)


def _render_snippet(
    game: GameState,
    name: str,
    call_args: Mapping[str, str],
    *,
    context_npc: NPCData | None,
    allow_room_placeholders: bool,
    depth: int,
    stack: frozenset[str],
    budget: _RenderBudget | None = None,
) -> str:
    if depth >= MAX_SNIPPET_DEPTH or name in stack:
        return ""
    if budget is not None:
        if budget.expansions >= MAX_SNIPPET_EXPANSIONS or budget.chars >= MAX_RENDERED_CHARS:
            return ""
        budget.expansions += 1
    snippets = game.config.get("snippets") if isinstance(game.config, dict) else None
    if not isinstance(snippets, Mapping) or name not in snippets:
        return ""
    raw_entry = snippets[name]
    body, defaults = _normalize_snippet_entry(name, raw_entry)
    merged_params: dict[str, str] = dict(defaults)
    for k, v in call_args.items():
        merged_params[k] = v
    return render_text_template(
        game,
        body,
        context_npc=context_npc,
        params=merged_params,
        allow_room_placeholders=allow_room_placeholders,
        _depth=depth + 1,
        _stack=stack | {name},
        _budget=budget,
    )


def _eval_ast(
    game: GameState,
    nodes: list[Any],
    *,
    context_npc: NPCData | None,
    params: Mapping[str, str] | None,
    allow_room_placeholders: bool,
    depth: int,
    stack: frozenset[str],
    budget: _RenderBudget | None = None,
) -> str:
    parts: list[str] = []

    def append_part(chunk: str) -> bool:
        if not chunk:
            return True
        if budget is None:
            parts.append(chunk)
            return True
        remaining = MAX_RENDERED_CHARS - budget.chars
        if remaining <= 0:
            return False
        if len(chunk) > remaining:
            chunk = chunk[:remaining]
        parts.append(chunk)
        budget.chars += len(chunk)
        return budget.chars < MAX_RENDERED_CHARS

    for node in nodes:
        if budget is not None and budget.chars >= MAX_RENDERED_CHARS:
            break
        if isinstance(node, _TextNode):
            rendered_text = _interpolate_expressions(
                game,
                node.text,
                context_npc=context_npc,
                params=params,
                allow_room_placeholders=allow_room_placeholders,
                depth=depth,
                stack=stack,
                budget=budget,
            )
            if not append_part(rendered_text):
                break
        elif isinstance(node, _IncludeNode):
            rendered_inc = _render_snippet(
                game,
                node.name,
                node.args,
                context_npc=context_npc,
                allow_room_placeholders=allow_room_placeholders,
                depth=depth,
                stack=stack,
                budget=budget,
            )
            if not append_part(rendered_inc):
                break
        elif isinstance(node, _IfNode):
            matched = False
            for branch in node.branches:
                if _evaluate_condition_node(game, branch.condition, params):
                    branch_text = _eval_ast(
                        game,
                        branch.body,
                        context_npc=context_npc,
                        params=params,
                        allow_room_placeholders=allow_room_placeholders,
                        depth=depth,
                        stack=stack,
                        budget=budget,
                    )
                    append_part(branch_text)
                    matched = True
                    break
            if not matched and node.else_body is not None:
                else_text = _eval_ast(
                    game,
                    node.else_body,
                    context_npc=context_npc,
                    params=params,
                    allow_room_placeholders=allow_room_placeholders,
                    depth=depth,
                    stack=stack,
                    budget=budget,
                )
                append_part(else_text)
    return "".join(parts)


def render_text_template(
    game: GameState,
    text: str,
    *,
    context_npc: NPCData | None = None,
    params: Mapping[str, str] | None = None,
    allow_room_placeholders: bool = False,
    _depth: int = 0,
    _stack: frozenset[str] = frozenset(),
    _budget: _RenderBudget | None = None,
) -> str:
    """Render declarative inline directives, {expr} interpolations, snippets, and <> glue."""
    if not text:
        return ""
    if "@" not in text and "<>" not in text and "{" not in text:
        return text
    budget = _budget if _budget is not None else _RenderBudget()
    ast = _parse_template(text)
    rendered = _eval_ast(
        game,
        ast,
        context_npc=context_npc,
        params=params,
        allow_room_placeholders=allow_room_placeholders,
        depth=_depth,
        stack=_stack,
        budget=budget,
    )
    return _apply_glue(rendered) if _depth == 0 else rendered
