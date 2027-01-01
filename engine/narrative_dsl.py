from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from engine.text_template import FORBIDDEN_DIRECTIVES, parse_inline_condition

MAX_MACRO_DEPTH: int = 8
MAX_MACRO_EXPANSIONS: int = 512
MAX_EXPANDED_LINES: int = 20_000

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_FORBIDDEN_AT_RE = re.compile(r"(?:^|(?<=\s))@([A-Za-z_][A-Za-z0-9_]*)")
_MACRO_HEADER_RE = re.compile(r"^::\s*macro\s+([A-Za-z_][A-Za-z0-9_]*)(?:\((.*)\))?\s*$")
_INCLUDE_LINE_RE = re.compile(
    r"^([ \t]*)@include\s+([A-Za-z_][A-Za-z0-9_]*)(?:\((.*)\))?\s*$"
)
_DIALOGUE_HEADER_RE = re.compile(
    r"^::\s*dialogue\s+([A-Za-z_][A-Za-z0-9_]*)(?:\.([A-Za-z_][A-Za-z0-9_]*))?\s*$"
)
_STATE_HEADER_RE = re.compile(r"^::\s*state\s+([A-Za-z_][A-Za-z0-9_]*)\s*$")
_TREE_HEADER_RE = re.compile(r"^::\s*tree\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+(.*))?$")
_NODE_HEADER_RE = re.compile(r"^::\s*node\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+(.*))?$")
_BRANCH_HEADER_RE = re.compile(r"^->\s*([A-Za-z_][A-Za-z0-9_]*)(?:\s+(.*))?$")
_TOPIC_HEADER_RE = re.compile(r"^([+*])\s+([A-Za-z_][A-Za-z0-9_]*)(.*)$")
_GREETING_KEYWORD_RE = re.compile(r"^greeting(?:\s+(.*))?$")
_HEADER_KEY_BOUNDARY_RE = re.compile(
    r"\b(?:label|keywords|intent|transaction|show_item|priority|id|outcome|title|desc|start|start_node|depends_on|exclusive_with)="
)

_TRUE_WORDS: frozenset[str] = frozenset({"true", "yes", "ja", "1"})
_FALSE_WORDS: frozenset[str] = frozenset({"false", "no", "nein", "0"})
_BOOL_TOPIC_FLAGS: frozenset[str] = frozenset({"hidden", "always_visible", "llm_secret"})
_BOOL_TREE_FLAGS: frozenset[str] = frozenset({"auto_start", "carry_over"})
_PAYLOAD_TEXT_KEYS: frozenset[str] = frozenset(
    {
        "title",
        "description",
        "message",
        "sound_msg",
        "muffled_msg",
        "origin_id",
        "quest_start",
        "quest_complete",
    }
)


class DSLCompileError(ValueError):
    """Raised when Narrative DSL syntax, macro expansion, or shorthands are invalid."""


@dataclass(frozen=True)
class _MacroDef:
    name: str
    params: tuple[str, ...]
    defaults: dict[str, str]
    body_lines: tuple[str, ...]
    source_name: str
    line_no: int


@dataclass(frozen=True)
class _SourceLine:
    line_no: int
    indent: int
    text: str
    raw: str


def _err(source_name: str, line_no: int, message: str) -> DSLCompileError:
    return DSLCompileError(f"{source_name}:{line_no}: {message}")


def _check_no_forbidden_directives(source: str, source_name: str) -> None:
    for idx, line in enumerate(source.splitlines(), start=1):
        for match in _FORBIDDEN_AT_RE.finditer(line):
            directive = match.group(1).lower()
            if directive in FORBIDDEN_DIRECTIVES:
                raise _err(
                    source_name,
                    idx,
                    f"Direktive '@{directive}' ist verboten: Die Narratrix-DSL ist rein deklarativ (kein Python-Code).",
                )


def _strip_quotes(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        return text[1:-1]
    return text


def _parse_bool(raw: str, *, source_name: str, line_no: int, field: str) -> bool:
    low = raw.strip().lower()
    if low in _TRUE_WORDS:
        return True
    if low in _FALSE_WORDS:
        return False
    raise _err(
        source_name,
        line_no,
        f"Ungültiger Boolean '{raw}' für '{field}' (erwartet true/false).",
    )


def _parse_scalar(raw: str) -> bool | int | float | str:
    cleaned = raw.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        return cleaned[1:-1]
    low = cleaned.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        if "." in cleaned:
            return float(cleaned)
        return int(cleaned)
    except ValueError:
        return cleaned


def _parse_macro_signature(
    raw_params: str | None, *, source_name: str, line_no: int
) -> tuple[tuple[str, ...], dict[str, str]]:
    if not raw_params or not raw_params.strip():
        return (), {}
    params: list[str] = []
    defaults: dict[str, str] = {}
    parts = _split_top_level_commas(raw_params)
    for part in parts:
        item = part.strip()
        if not item:
            continue
        if "=" in item:
            key_raw, val_raw = item.split("=", 1)
            key = key_raw.strip()
            if not _IDENT_RE.fullmatch(key):
                raise _err(source_name, line_no, f"Ungültiger Makro-Parameter '{key}'.")
            if key in params:
                raise _err(source_name, line_no, f"Doppelter Makro-Parameter '{key}'.")
            params.append(key)
            defaults[key] = _strip_quotes(val_raw)
        else:
            if not _IDENT_RE.fullmatch(item):
                raise _err(source_name, line_no, f"Ungültiger Makro-Parameter '{item}'.")
            if item in params:
                raise _err(source_name, line_no, f"Doppelter Makro-Parameter '{item}'.")
            params.append(item)
    return tuple(params), defaults


def _split_top_level_commas(raw: str) -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    quote: str | None = None
    depth = 0
    idx = 0
    while idx < len(raw):
        ch = raw[idx]
        if quote is not None:
            cur.append(ch)
            if ch == "\\" and idx + 1 < len(raw):
                idx += 1
                cur.append(raw[idx])
            elif ch == quote:
                quote = None
            idx += 1
            continue
        if ch in {'"', "'"}:
            quote = ch
            cur.append(ch)
        elif ch in {"(", "["}:
            depth += 1
            cur.append(ch)
        elif ch in {")", "]"}:
            if depth > 0:
                depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        idx += 1
    if cur:
        parts.append("".join(cur))
    return parts


def _parse_call_args(raw_args: str | None, *, source_name: str, line_no: int) -> dict[str, str]:
    if not raw_args or not raw_args.strip():
        return {}
    parsed: dict[str, str] = {}
    for entry in _split_top_level_commas(raw_args):
        cleaned = entry.strip()
        if not cleaned:
            continue
        if "=" not in cleaned:
            raise _err(
                source_name,
                line_no,
                f"Makro-Argument '{cleaned}' benötigt Format key=value.",
            )
        k_raw, v_raw = cleaned.split("=", 1)
        key = k_raw.strip()
        if not _IDENT_RE.fullmatch(key):
            raise _err(source_name, line_no, f"Ungültiger Argumentname '{key}'.")
        parsed[key] = _strip_quotes(v_raw)
    return parsed


def _split_inline_colon(text: str) -> tuple[str, str | None]:
    """Split ``header: inline_body`` on first unquoted, depth-0 ':' followed by whitespace or EOF."""
    quote: str | None = None
    depth = 0
    idx = 0
    length = len(text)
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
        if ch in {"(", "["}:
            depth += 1
            idx += 1
            continue
        if ch in {")", "]"}:
            if depth > 0:
                depth -= 1
            idx += 1
            continue
        if ch == ":" and depth == 0:
            next_ch = text[idx + 1] if idx + 1 < length else ""
            if next_ch == "" or next_ch in {" ", "\t"}:
                return text[:idx].strip(), text[idx + 1 :].strip()
        idx += 1
    return text.strip(), None


def _read_quoted_value(text: str, start: int, *, source_name: str, line_no: int) -> tuple[str, int]:
    quote = text[start]
    idx = start + 1
    buf: list[str] = []
    while idx < len(text):
        ch = text[idx]
        if ch == "\\" and idx + 1 < len(text):
            buf.append(text[idx + 1])
            idx += 2
            continue
        if ch == quote:
            return "".join(buf), idx + 1
        buf.append(ch)
        idx += 1
    raise _err(source_name, line_no, "Nicht geschlossener String in Attributliste.")


def _parse_attrs_and_condition(
    raw: str,
    *,
    allowed_flags: frozenset[str],
    source_name: str,
    line_no: int,
) -> tuple[dict[str, str], set[str], str | None, str | None]:
    """Parse ``key=val``, flags, optional bare quoted label, and `[if cond]` / `if cond`."""
    attrs: dict[str, str] = {}
    flags: set[str] = set()
    bare_label: str | None = None
    cond_expr: str | None = None

    idx = 0
    length = len(raw)
    while idx < length:
        while idx < length and raw[idx].isspace():
            idx += 1
        if idx >= length:
            break

        # Bracketed `[if <cond>]`
        if raw[idx] == "[":
            end_bracket = idx + 1
            quote: str | None = None
            depth = 1
            while end_bracket < length and depth > 0:
                c = raw[end_bracket]
                if quote is not None:
                    if c == "\\" and end_bracket + 1 < length:
                        end_bracket += 2
                        continue
                    if c == quote:
                        quote = None
                elif c in {'"', "'"}:
                    quote = c
                elif c == "[":
                    depth += 1
                elif c == "]":
                    depth -= 1
                end_bracket += 1
            if depth != 0:
                raise _err(source_name, line_no, "Nicht geschlossene '['-Klammer im Header.")
            inside = raw[idx + 1 : end_bracket - 1].strip()
            if inside.startswith("if "):
                cond_expr = inside[3:].strip()
            else:
                raise _err(
                    source_name,
                    line_no,
                    f"Unbekannter Klammerausdruck '[{inside}]' (erwartet '[if <Bedingung>]').",
                )
            idx = end_bracket
            continue

        # Optional shorthand bare string for label
        if raw[idx] in {'"', "'"}:
            val, idx = _read_quoted_value(raw, idx, source_name=source_name, line_no=line_no)
            if bare_label is None and "label" not in attrs:
                bare_label = val
            else:
                raise _err(source_name, line_no, f"Unerwartetes String-Literal {val!r}.")
            continue

        # Trailing `if <cond>` up to next key= boundary or end of string
        if raw.startswith("if ", idx) or raw.startswith("if(", idx):
            cond_start = idx + (2 if raw.startswith("if(", idx) else 3)
            scan = cond_start
            quote = None
            p_depth = 0
            cond_end = length
            while scan < length:
                c = raw[scan]
                if quote is not None:
                    if c == "\\" and scan + 1 < length:
                        scan += 2
                        continue
                    if c == quote:
                        quote = None
                elif c in {'"', "'"}:
                    quote = c
                elif c == "(":
                    p_depth += 1
                elif c == ")":
                    if p_depth > 0:
                        p_depth -= 1
                elif p_depth == 0:
                    if c == "[":
                        cond_end = scan
                        break
                    if _HEADER_KEY_BOUNDARY_RE.match(raw, scan):
                        cond_end = scan
                        break
                    for fl in allowed_flags:
                        if re.match(rf"\b{re.escape(fl)}(?=\s|$)", raw[scan:]):
                            cond_end = scan
                            break
                    if cond_end != length:
                        break
                scan += 1
            cond_expr = raw[cond_start:cond_end].strip()
            idx = cond_end
            continue

        tok_start = idx
        while idx < length and (raw[idx].isalnum() or raw[idx] in {"_", "-"}):
            idx += 1
        key = raw[tok_start:idx]
        if not key:
            raise _err(source_name, line_no, f"Unerwartetes Zeichen in Header: {raw[idx:]!r}")

        if idx < length and raw[idx] == "=":
            idx += 1
            if idx >= length:
                raise _err(source_name, line_no, f"Fehlender Wert nach '{key}='.")
            if raw[idx] in {'"', "'"}:
                val, idx = _read_quoted_value(raw, idx, source_name=source_name, line_no=line_no)
            else:
                v_start = idx
                while idx < length and not raw[idx].isspace() and raw[idx] != "[":
                    idx += 1
                val = raw[v_start:idx]
            attrs[key] = val
            continue

        if key in allowed_flags:
            flags.add(key)
            continue

        raise _err(
            source_name,
            line_no,
            f"Unbekanntes Header-Attribut '{key}' (erlaubte Flags: {sorted(allowed_flags)}).",
        )

    return attrs, flags, bare_label, cond_expr


def _compile_dsl_condition(expr: str, *, source_name: str, line_no: int) -> dict[str, Any]:
    try:
        cond = parse_inline_condition(expr)
    except ValueError as exc:
        raise _err(source_name, line_no, f"Ungültige Bedingung '{expr}': {exc}") from exc
    if cond.get("type") == "__param__":
        raise _err(
            source_name,
            line_no,
            f"'param:' ist nur in Laufzeit-Snippets erlaubt, nicht in DSL-Bedingung '{expr}'.",
        )
    return cond


def _combine_all_conditions(
    first: dict[str, Any] | None, second: dict[str, Any] | None
) -> dict[str, Any] | None:
    if first is None:
        return second
    if second is None:
        return first
    if first.get("type") == "all" and not first.get("not") and isinstance(first.get("conditions"), list):
        return {"type": "all", "conditions": list(first["conditions"]) + [second]}
    return {"type": "all", "conditions": [first, second]}


def _split_shorthand_tokens(raw: str, *, source_name: str, line_no: int) -> list[str]:
    tokens: list[str] = []
    idx = 0
    length = len(raw)
    while idx < length:
        while idx < length and raw[idx].isspace():
            idx += 1
        if idx >= length:
            break
        if raw[idx] in {'"', "'"}:
            val, idx = _read_quoted_value(raw, idx, source_name=source_name, line_no=line_no)
            tokens.append(val)
            continue
        start = idx
        quote: str | None = None
        while idx < length:
            ch = raw[idx]
            if quote is not None:
                if ch == "\\" and idx + 1 < length:
                    idx += 2
                    continue
                if ch == quote:
                    quote = None
                idx += 1
                continue
            if ch.isspace():
                break
            if ch in {'"', "'"}:
                quote = ch
            idx += 1
        if quote is not None:
            raise _err(source_name, line_no, "Nicht geschlossener String in Effekt-Zeile.")
        tokens.append(raw[start:idx])
    return tokens


def _parse_kv_pairs(
    tokens: list[str], *, source_name: str, line_no: int
) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    for tok in tokens:
        if "=" not in tok:
            raise _err(
                source_name,
                line_no,
                f"Erwartet key=value in Effekt-Update, erhalten: {tok!r}.",
            )
        k_raw, v_raw = tok.split("=", 1)
        key = k_raw.strip()
        if not key:
            raise _err(source_name, line_no, f"Leerer Schlüssel in '{tok}'.")
        updates[key] = _parse_scalar(v_raw)
    return updates


def _compile_effect_shorthand(
    raw_effect: str,
    *,
    context_npc: str | None,
    source_name: str,
    line_no: int,
) -> dict[str, Any]:
    """Compile a declarative `> <effect>` shorthand line into a schema-valid EffectData dict."""
    cleaned = raw_effect.strip()
    if not cleaned:
        raise _err(source_name, line_no, "Leere '>'-Effektzeile.")

    # Check message early so raw text whitespace/quotes stay exact
    if cleaned == "message" or cleaned.startswith(("message ", "message\t")):
        rest = cleaned[len("message") :].strip()
        log_type = "info"
        if rest.startswith("log_type="):
            first_tok, *tail = rest.split(None, 1)
            log_type = _strip_quotes(first_tok.split("=", 1)[1])
            rest = tail[0] if tail else ""
        msg_text = _strip_quotes(rest)
        if not msg_text:
            raise _err(source_name, line_no, "Effekt '> message' benötigt Text.")
        eff: dict[str, Any] = {"type": "message", "message": msg_text}
        if log_type != "info":
            eff["log_type"] = log_type
        return eff

    if cleaned == "game_over" or cleaned.startswith(("game_over ", "game_over\t")):
        reason = _strip_quotes(cleaned[len("game_over") :].strip())
        if not reason:
            raise _err(source_name, line_no, "Effekt '> game_over' benötigt einen Grund.")
        return {"type": "game_over", "reason": reason}

    tokens = _split_shorthand_tokens(cleaned, source_name=source_name, line_no=line_no)
    verb = tokens[0].lower()
    args = tokens[1:]

    if verb in {"learn", "forget"}:
        if len(args) != 1:
            raise _err(source_name, line_no, f"Effekt '> {verb}' erwartet genau 1 Fakt-ID.")
        return {"type": verb, "fact": args[0]}

    if verb == "rel":
        if len(args) < 2:
            raise _err(
                source_name,
                line_no,
                "Effekt '> rel' erwartet '<npc>[->tgt] <trust|suspicion|attitude=...|add_tag=...>'.",
            )
        actor_raw = args[0]
        if "->" in actor_raw:
            src, tgt = actor_raw.split("->", 1)
        else:
            src, tgt = actor_raw, "player"
        src = src.strip()
        tgt = tgt.strip()
        if not src or not tgt or src == tgt:
            raise _err(source_name, line_no, f"Ungültiges Akteurspaar '{actor_raw}' in '> rel'.")
        eff = {"type": "modify_rel", "source": src, "target": tgt}
        idx = 1
        while idx < len(args):
            tok = args[idx]
            low = tok.lower()
            if low in {"trust", "suspicion"}:
                if idx + 1 >= len(args):
                    raise _err(source_name, line_no, f"Fehlender Zahlenwert nach '{low}'.")
                val_tok = args[idx + 1]
                try:
                    if val_tok.startswith("="):
                        eff[f"{low}_set"] = float(val_tok[1:])
                    else:
                        eff[f"{low}_delta"] = float(val_tok)
                except ValueError as exc:
                    raise _err(
                        source_name, line_no, f"Ungültiger Zahlenwert '{val_tok}' für '{low}'."
                    ) from exc
                idx += 2
                continue
            if low == "symmetric":
                eff["symmetric"] = True
                idx += 1
                continue
            if "=" in tok:
                k_raw, v_raw = tok.split("=", 1)
                k = k_raw.strip().lower()
                v = _strip_quotes(v_raw)
                if k == "attitude":
                    eff["attitude"] = v
                elif k in {"add_tag", "tag"}:
                    eff.setdefault("add_tags", []).append(v)
                elif k == "remove_tag":
                    eff.setdefault("remove_tags", []).append(v)
                elif k == "trust_set":
                    eff["trust_set"] = float(v)
                elif k == "suspicion_set":
                    eff["suspicion_set"] = float(v)
                else:
                    raise _err(source_name, line_no, f"Unbekannte Option '{k}' in '> rel'.")
                idx += 1
                continue
            raise _err(source_name, line_no, f"Unverständliches Token '{tok}' in '> rel'.")
        return eff

    if verb == "clock":
        if len(args) < 2:
            raise _err(
                source_name,
                line_no,
                "Effekt '> clock' erwartet '<clock_id> <+N|-N|set N|start|stop>'.",
            )
        clock_id = args[0]
        action = args[1].lower()
        if action in {"start", "stop"}:
            return {"type": f"clock_{action}", "clock": clock_id}
        if action == "set":
            if len(args) < 3:
                raise _err(source_name, line_no, "'> clock <id> set <N>' benötigt Zielwert.")
            try:
                val_int = int(args[2])
            except ValueError as exc:
                raise _err(source_name, line_no, f"Ungültiger Clock-Wert '{args[2]}'.") from exc
            eff = {"type": "clock_set", "clock": clock_id, "value": val_int}
            for extra in args[3:]:
                low_e = extra.lower()
                if low_e == "active=true":
                    eff["active"] = True
                elif low_e == "active=false":
                    eff["active"] = False
                elif low_e == "reset_thresholds":
                    eff["reset_thresholds"] = True
                else:
                    raise _err(source_name, line_no, f"Unbekannte Clock-Option '{extra}'.")
            return eff
        try:
            delta_int = int(args[1])
        except ValueError as exc:
            raise _err(source_name, line_no, f"Ungültiges Clock-Delta '{args[1]}'.") from exc
        eff = {"type": "clock_tick", "clock": clock_id, "delta": delta_int}
        for extra in args[2:]:
            if extra.lower() == "activate":
                eff["activate"] = True
            else:
                raise _err(source_name, line_no, f"Unbekannte Clock-Option '{extra}'.")
        return eff

    if verb == "quest":
        if len(args) < 2:
            raise _err(
                source_name,
                line_no,
                "Effekt '> quest' erwartet '<id> <start|stage N|complete|fail>'.",
            )
        quest_id = args[0]
        q_act = args[1].lower()
        if q_act == "start":
            return {"type": "quest_start", "id": quest_id}
        if q_act == "stage":
            if len(args) != 3:
                raise _err(source_name, line_no, "'> quest <id> stage <N>' erwartet Stage-Zahl.")
            try:
                stage_n = int(args[2])
            except ValueError as exc:
                raise _err(source_name, line_no, f"Ungültige Quest-Stage '{args[2]}'.") from exc
            return {"type": "quest_update", "id": quest_id, "stage": stage_n}
        if q_act in {"complete", "fail"}:
            eff = {"type": f"quest_{q_act}", "id": quest_id}
            if len(args) >= 3:
                eff["outcome"] = args[2]
            return eff
        raise _err(source_name, line_no, f"Unbekannte Quest-Aktion '{q_act}'.")

    if verb == "tree":
        if len(args) < 2:
            raise _err(
                source_name,
                line_no,
                "Effekt '> tree' erwartet '<id> <start|cancel|jump <node>>'.",
            )
        tree_id = args[0]
        t_act = args[1].lower()
        if t_act == "start":
            return {"type": "tree_start", "tree": tree_id}
        if t_act == "cancel":
            return {"type": "tree_cancel", "tree": tree_id}
        if t_act == "jump":
            if len(args) != 3:
                raise _err(source_name, line_no, "'> tree <id> jump <node>' erwartet Zielknoten.")
            return {"type": "tree_jump", "tree": tree_id, "node": args[2]}
        raise _err(source_name, line_no, f"Unbekannte Tree-Aktion '{t_act}'.")

    if verb in {"state", "set_state", "set_npc_state"}:
        if len(args) == 1 and context_npc:
            return {"type": "set_npc_state", "npc": context_npc, "value": args[0]}
        if len(args) == 2:
            return {"type": "set_npc_state", "npc": args[0], "value": args[1]}
        raise _err(source_name, line_no, f"Effekt '> {verb}' erwartet '[<npc>] <state>'.")

    if verb == "room_state":
        if len(args) == 1:
            return {"type": "set_room_state", "value": args[0]}
        if len(args) == 2:
            return {"type": "set_room_state", "room": args[0], "value": args[1]}
        raise _err(source_name, line_no, "Effekt '> room_state' erwartet '[<room>] <state>'.")

    if verb in {"weather", "set_weather"}:
        if len(args) != 1:
            raise _err(source_name, line_no, "Effekt '> weather' erwartet '<value>'.")
        return {"type": "set_weather", "value": args[0]}

    if verb in {"room_dark", "set_room_dark"}:
        if len(args) == 1:
            return {
                "type": "set_room_dark",
                "value": _parse_bool(args[0], source_name=source_name, line_no=line_no, field="room_dark"),
            }
        if len(args) == 2:
            return {
                "type": "set_room_dark",
                "room": args[0],
                "value": _parse_bool(args[1], source_name=source_name, line_no=line_no, field="room_dark"),
            }
        raise _err(source_name, line_no, "Effekt '> room_dark' erwartet '[<room|all>] <true|false>'.")

    if verb in {"light", "set_light"}:
        if len(args) != 2:
            raise _err(source_name, line_no, "Effekt '> light' erwartet '<obj_id> <true|false>'.")
        return {
            "type": "set_light",
            "target": args[0],
            "value": _parse_bool(args[1], source_name=source_name, line_no=line_no, field="light"),
        }

    if verb in {"move_npc", "teleport_npc"}:
        if len(args) == 1 and context_npc:
            return {"type": verb, "npc": context_npc, "room": args[0]}
        if len(args) == 2:
            return {"type": verb, "npc": args[0], "room": args[1]}
        raise _err(source_name, line_no, f"Effekt '> {verb}' erwartet '<npc> <room>'.")

    if verb in {"move_player", "teleport_player"}:
        if len(args) != 1:
            raise _err(source_name, line_no, f"Effekt '> {verb}' erwartet '<room>'.")
        return {"type": verb, "room": args[0]}

    if verb == "receive_item":
        if len(args) != 1:
            raise _err(source_name, line_no, "Effekt '> receive_item' erwartet '<item_id>'.")
        return {"type": "receive_item", "item": args[0]}

    if verb == "spawn_item":
        if len(args) == 1:
            return {"type": "spawn_item", "item": args[0]}
        if len(args) == 2:
            return {"type": "spawn_item", "item": args[0], "location": args[1]}
        raise _err(source_name, line_no, "Effekt '> spawn_item' erwartet '<item_id> [<location>]'.")

    if verb == "update_object":
        if len(args) < 2:
            raise _err(
                source_name,
                line_no,
                "Effekt '> update_object' erwartet '<obj_id> key=val ...'.",
            )
        return {
            "type": "update_object",
            "target": args[0],
            "updates": _parse_kv_pairs(args[1:], source_name=source_name, line_no=line_no),
        }

    if verb == "update_room":
        if len(args) < 2:
            raise _err(
                source_name,
                line_no,
                "Effekt '> update_room' erwartet '<room_id> key=val ...'.",
            )
        return {
            "type": "update_room",
            "room": args[0],
            "updates": _parse_kv_pairs(args[1:], source_name=source_name, line_no=line_no),
        }

    if verb == "trigger_event":
        if len(args) != 1:
            raise _err(source_name, line_no, "Effekt '> trigger_event' erwartet '<event_id>'.")
        return {"type": "trigger_event", "id": args[0]}

    if verb == "damage_stability":
        if len(args) != 1:
            raise _err(source_name, line_no, "Effekt '> damage_stability' erwartet eine Zahl.")
        try:
            dmg = float(args[0])
        except ValueError as exc:
            raise _err(source_name, line_no, f"Ungültiger Stabilitätswert '{args[0]}'.") from exc
        return {"type": "damage_stability", "value": dmg}

    if verb == "advance_time":
        if len(args) != 1:
            raise _err(source_name, line_no, "Effekt '> advance_time' erwartet Minuten als ganze Zahl.")
        try:
            minutes = int(args[0])
        except ValueError as exc:
            raise _err(source_name, line_no, f"Ungültige Minutenanzahl '{args[0]}'.") from exc
        if minutes <= 0:
            raise _err(source_name, line_no, f"Effekt '> advance_time' erwartet > 0 Minuten, erhalten: {minutes}.")
        return {"type": "advance_time", "value": minutes}

    if verb == "load_chapter":
        if len(args) != 1:
            raise _err(source_name, line_no, "Effekt '> load_chapter' erwartet '<chapter_target>'.")
        return {"type": "load_chapter", "chapter": args[0]}

    raise _err(source_name, line_no, f"Unbekannter Effekt-Befehl '> {tokens[0]}'.")


def _preprocess_macros(
    source: str,
    *,
    source_name: str,
    external_macros: Mapping[str, _MacroDef] | None = None,
) -> tuple[list[_SourceLine], dict[str, _MacroDef]]:
    """Extract `:: macro` blocks and expand compile-time `@include` macro calls."""
    macros: dict[str, _MacroDef] = dict(external_macros) if external_macros else {}
    raw_lines = source.splitlines()
    body_lines: list[tuple[int, str]] = []

    idx = 0
    while idx < len(raw_lines):
        raw = raw_lines[idx]
        stripped = raw.strip()
        if not stripped or stripped.startswith("//") or (stripped.startswith("#")):
            idx += 1
            continue

        m_match = _MACRO_HEADER_RE.match(stripped)
        if m_match:
            m_name = m_match.group(1)
            params, defaults = _parse_macro_signature(
                m_match.group(2), source_name=source_name, line_no=idx + 1
            )
            header_indent = len(raw) - len(raw.lstrip(" \t"))
            m_body: list[str] = []
            idx += 1
            while idx < len(raw_lines):
                sub_raw = raw_lines[idx]
                sub_stripped = sub_raw.strip()
                if not sub_stripped:
                    idx += 1
                    continue
                sub_indent = len(sub_raw) - len(sub_raw.lstrip(" \t"))
                if sub_stripped.startswith("::") or sub_indent <= header_indent:
                    break
                m_body.append(sub_raw)
                idx += 1
            # Dedent macro body uniformly by minimum non-empty indentation
            non_empty = [line for line in m_body if line.strip()]
            min_indent = min((len(line) - len(line.lstrip(" \t")) for line in non_empty), default=0)
            dedented = tuple(line[min_indent:] if len(line) >= min_indent else line for line in m_body)
            macros[m_name] = _MacroDef(
                name=m_name,
                params=params,
                defaults=defaults,
                body_lines=dedented,
                source_name=source_name,
                line_no=idx + 1,
            )
            continue

        body_lines.append((idx + 1, raw))
        idx += 1

    # Detect block-level macro `@include` calls in section/structure context vs prose
    expanded_lines: list[_SourceLine] = []
    macro_expansions = 0

    def substitute_params(line_text: str, active_params: Mapping[str, str]) -> str:
        if "{" not in line_text or not active_params:
            return line_text

        def repl(match: re.Match[str]) -> str:
            key = match.group(1)
            return active_params[key] if key in active_params else match.group(0)

        return re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", repl, line_text)

    def expand_lines(
        items: list[tuple[int, str]],
        *,
        base_indent: str,
        depth: int,
        stack: frozenset[str],
        in_prose: bool = False,
    ) -> None:
        nonlocal macro_expansions
        section_prose = in_prose
        last_item_indent = -1
        for line_no, raw_line in items:
            full_line = f"{base_indent}{raw_line}" if base_indent and raw_line.strip() else raw_line
            stripped = full_line.strip()
            indent = len(full_line) - len(full_line.lstrip(" \t"))
            if not stripped or stripped.startswith("//") or stripped.startswith("#"):
                continue

            if stripped.startswith("::") or _BRANCH_HEADER_RE.match(stripped) or _TOPIC_HEADER_RE.match(stripped) or stripped == "greeting:" or stripped.startswith(("greeting ", "default:", "caught_stealing:", "caught_snooping:")):
                section_prose = False
                last_item_indent = indent
            elif stripped.startswith((">", "if:", "label:", "keywords:", "intent:", "transaction:", "show_item:", "hidden:", "always_visible:", "llm_secret:", "priority:", "id:", "desc:", "terminal:", "outcome:", "title:", "description:", "message:", "sound_msg:", "muffled_msg:", "origin_id:", "volume:", "quest_start:", "quest_update:", "quest_complete:", "on_enter:", "start:", "start_node:", "auto_start:", "carry_over:", "depends_on:", "exclusive_with:")):
                if last_item_indent >= 0 and indent <= last_item_indent:
                    last_item_indent = -1
                section_prose = False
            elif last_item_indent >= 0 and indent <= last_item_indent:
                section_prose = False
            elif last_item_indent >= 0 and indent > last_item_indent:
                section_prose = True

            inc_match = _INCLUDE_LINE_RE.match(full_line)
            if inc_match:
                inc_indent, inc_name, raw_args = inc_match.groups()
                if inc_name in macros:
                    if inc_name in stack or depth >= MAX_MACRO_DEPTH:
                        raise _err(
                            source_name,
                            line_no,
                            f"Zyklischer Makro-Aufruf '@include {inc_name}' erkannt.",
                        )
                    if macro_expansions >= MAX_MACRO_EXPANSIONS:
                        raise _err(
                            source_name,
                            line_no,
                            f"Makro-Expansionslimit ({MAX_MACRO_EXPANSIONS}) überschritten.",
                        )
                    macro_expansions += 1
                    macro = macros[inc_name]
                    call_args = _parse_call_args(
                        raw_args, source_name=source_name, line_no=line_no
                    )
                    if macro.params:
                        unknown = set(call_args) - set(macro.params)
                        if unknown:
                            raise _err(
                                source_name,
                                line_no,
                                f"Unbekannte Parameter {sorted(unknown)} für Makro '{inc_name}'.",
                            )
                    merged_args = dict(macro.defaults)
                    merged_args.update(call_args)
                    missing = [p for p in macro.params if p not in merged_args]
                    if missing:
                        raise _err(
                            source_name,
                            line_no,
                            f"Makro '{inc_name}' fehlen Pflichtparameter: {missing}.",
                        )
                    sub_items = [
                        (macro.line_no + off, substitute_params(ml, merged_args))
                        for off, ml in enumerate(macro.body_lines)
                    ]
                    expand_lines(
                        sub_items,
                        base_indent=inc_indent,
                        depth=depth + 1,
                        stack=stack | {inc_name},
                        in_prose=section_prose,
                    )
                    continue
                if not section_prose:
                    raise _err(
                        source_name,
                        line_no,
                        f"Unbekanntes Makro '@include {inc_name}' auf Strukturebene.",
                    )

            if len(expanded_lines) >= MAX_EXPANDED_LINES:
                raise _err(
                    source_name,
                    line_no,
                    f"Maximale DSL-Zeilenanzahl ({MAX_EXPANDED_LINES}) überschritten.",
                )
            expanded_lines.append(
                _SourceLine(line_no=line_no, indent=indent, text=stripped, raw=full_line)
            )

    expand_lines(body_lines, base_indent="", depth=0, stack=frozenset())
    return expanded_lines, macros


def _join_prose_lines(lines: list[str]) -> str:
    cleaned = [line.strip() for line in lines if line.strip()]
    if not cleaned:
        return ""
    if any(
        line.startswith(("@if ", "@if(", "@elif ", "@elif(", "@else", "@endif"))
        for line in cleaned
    ):
        return "\n".join(cleaned)
    return " ".join(cleaned)


def _parse_topic_block(
    lines: list[_SourceLine],
    start_idx: int,
    *,
    npc_id: str,
    state: str,
    source_name: str,
) -> tuple[str, dict[str, Any], int]:
    header_line = lines[start_idx]
    h_match = _TOPIC_HEADER_RE.match(header_line.text)
    if not h_match:
        raise _err(source_name, header_line.line_no, f"Ungültige Topic-Zeile: {header_line.text!r}")

    marker, topic_id, raw_tail = h_match.groups()
    is_once = marker == "*"

    header_part, inline_prose = _split_inline_colon(raw_tail.strip())
    attrs, flags, bare_label, header_cond = _parse_attrs_and_condition(
        header_part,
        allowed_flags=_BOOL_TOPIC_FLAGS,
        source_name=source_name,
        line_no=header_line.line_no,
    )

    entry: dict[str, Any] = {}
    if bare_label is not None:
        entry["label"] = bare_label
    if "label" in attrs:
        entry["label"] = attrs["label"]
    if "keywords" in attrs:
        kws = [k.strip() for k in attrs["keywords"].split(",") if k.strip()]
        entry["keywords"] = kws
    if "intent" in attrs:
        entry["intent"] = attrs["intent"]
    if "transaction" in attrs:
        entry["transaction"] = attrs["transaction"]
    if "show_item" in attrs:
        items = [s.strip() for s in attrs["show_item"].split(",") if s.strip()]
        entry["show_item"] = items[0] if len(items) == 1 else items
    for fl in flags:
        entry[fl] = True

    explicit_cond: dict[str, Any] | None = (
        _compile_dsl_condition(
            header_cond, source_name=source_name, line_no=header_line.line_no
        )
        if header_cond is not None
        else None
    )
    effects: list[dict[str, Any]] = []
    prose_lines: list[str] = [inline_prose] if inline_prose else []

    idx = start_idx + 1
    while idx < len(lines):
        cur = lines[idx]
        if cur.indent <= header_line.indent:
            break
        txt = cur.text
        if txt.startswith(">"):
            effects.append(
                _compile_effect_shorthand(
                    txt[1:],
                    context_npc=npc_id,
                    source_name=source_name,
                    line_no=cur.line_no,
                )
            )
            idx += 1
            continue
        if ":" in txt:
            k_raw, v_raw = txt.split(":", 1)
            k_low = k_raw.strip().lower()
            v_clean = v_raw.strip()
            if k_low == "label":
                entry["label"] = _strip_quotes(v_clean)
                idx += 1
                continue
            if k_low == "if":
                new_cond = _compile_dsl_condition(
                    v_clean, source_name=source_name, line_no=cur.line_no
                )
                explicit_cond = _combine_all_conditions(explicit_cond, new_cond)
                idx += 1
                continue
            if k_low == "keywords":
                entry["keywords"] = [k.strip() for k in _strip_quotes(v_clean).split(",") if k.strip()]
                idx += 1
                continue
            if k_low == "intent":
                entry["intent"] = _strip_quotes(v_clean)
                idx += 1
                continue
            if k_low == "transaction":
                entry["transaction"] = _strip_quotes(v_clean)
                idx += 1
                continue
            if k_low == "show_item":
                s_items = [s.strip() for s in _strip_quotes(v_clean).split(",") if s.strip()]
                entry["show_item"] = s_items[0] if len(s_items) == 1 else s_items
                idx += 1
                continue
            if k_low in _BOOL_TOPIC_FLAGS:
                entry[k_low] = _parse_bool(
                    v_clean, source_name=source_name, line_no=cur.line_no, field=k_low
                )
                idx += 1
                continue
        prose_lines.append(txt)
        idx += 1

    text_val = _join_prose_lines(prose_lines)
    if not text_val:
        raise _err(
            source_name,
            header_line.line_no,
            f"Dialog-Topic '{topic_id}' benötigt einen Antworttext.",
        )
    entry["text"] = text_val

    if is_once:
        once_fact = f"__dsl_once_{npc_id}_{state}_{topic_id}"
        once_guard = {"type": "knowledge", "value": once_fact, "not": True}
        final_cond = _combine_all_conditions(once_guard, explicit_cond)
        if final_cond is not None:
            entry["condition"] = final_cond
        effects.append({"type": "learn", "fact": once_fact})
    elif explicit_cond is not None:
        entry["condition"] = explicit_cond

    if effects:
        entry["effects"] = effects

    return topic_id, entry, idx


def _parse_dialogue_block(
    lines: list[_SourceLine],
    start_idx: int,
    *,
    npc_id: str,
    state: str,
    dialogues_out: dict[str, dict[str, dict[str, Any]]],
    source_name: str,
) -> int:
    state_db = dialogues_out.setdefault(npc_id, {}).setdefault(state, {})
    idx = start_idx
    while idx < len(lines):
        cur = lines[idx]
        if cur.text.startswith("::"):
            break

        if cur.text == "greeting" or cur.text.startswith(("greeting:", "greeting ", "greeting\t")):
            hdr_left, inline_text_opt = _split_inline_colon(cur.text)
            g_match = _GREETING_KEYWORD_RE.match(hdr_left)
            if g_match and inline_text_opt is not None:
                raw_hdr = (g_match.group(1) or "").strip()
                inline_text = inline_text_opt.strip()
                body_lines: list[str] = [inline_text] if inline_text else []
                sub_idx = idx + 1
                while sub_idx < len(lines) and lines[sub_idx].indent > cur.indent:
                    body_lines.append(lines[sub_idx].text)
                    sub_idx += 1
                text_val = _join_prose_lines(body_lines)
                if not text_val:
                    raise _err(source_name, cur.line_no, "'greeting:' benötigt Text.")
                if raw_hdr:
                    attrs, _, _, cond_expr = _parse_attrs_and_condition(
                        raw_hdr,
                        allowed_flags=frozenset(),
                        source_name=source_name,
                        line_no=cur.line_no,
                    )
                    g_entry: dict[str, Any] = {"text": text_val}
                    if "priority" in attrs:
                        try:
                            g_entry["priority"] = float(attrs["priority"]) if "." in attrs["priority"] else int(attrs["priority"])
                        except ValueError as exc:
                            raise _err(
                                source_name, cur.line_no, f"Ungültige Priority '{attrs['priority']}'."
                            ) from exc
                    if cond_expr is not None:
                        g_entry["condition"] = _compile_dsl_condition(
                            cond_expr, source_name=source_name, line_no=cur.line_no
                        )
                    state_db.setdefault("greetings", []).append(g_entry)
                else:
                    state_db["greeting"] = text_val
                idx = sub_idx
                continue

        matched_simple = False
        for special_key in ("default", "caught_stealing", "caught_snooping"):
            if cur.text.startswith(f"{special_key}:"):
                inline_text = cur.text.split(":", 1)[1].strip()
                body_lines = [inline_text] if inline_text else []
                sub_idx = idx + 1
                while sub_idx < len(lines) and lines[sub_idx].indent > cur.indent:
                    body_lines.append(lines[sub_idx].text)
                    sub_idx += 1
                text_val = _join_prose_lines(body_lines)
                if not text_val:
                    raise _err(source_name, cur.line_no, f"'{special_key}:' benötigt Text.")
                if special_key == "default":
                    state_db["default"] = text_val
                else:
                    state_db[special_key] = {"text": text_val}
                idx = sub_idx
                matched_simple = True
                break
        if matched_simple:
            continue

        if cur.text.startswith(("+", "*")):
            t_id, t_entry, next_idx = _parse_topic_block(
                lines,
                idx,
                npc_id=npc_id,
                state=state,
                source_name=source_name,
            )
            state_db[t_id] = t_entry
            idx = next_idx
            continue

        raise _err(
            source_name,
            cur.line_no,
            f"Unerwartete Zeile in ':: dialogue {npc_id}.{state}': {cur.text!r}",
        )
    return idx


def _parse_payload_block(
    lines: list[_SourceLine],
    start_idx: int,
    *,
    parent_indent: int,
    target_payload: dict[str, Any],
    source_name: str,
    allow_branch_meta: bool,
) -> int:
    idx = start_idx
    effects: list[dict[str, Any]] = list(target_payload.get("effects", []))
    while idx < len(lines):
        cur = lines[idx]
        if cur.indent <= parent_indent:
            break
        txt = cur.text
        if txt.startswith(("->", "::")):
            break
        if txt.startswith(">"):
            effects.append(
                _compile_effect_shorthand(
                    txt[1:],
                    context_npc=None,
                    source_name=source_name,
                    line_no=cur.line_no,
                )
            )
            idx += 1
            continue
        if ":" not in txt:
            raise _err(
                source_name,
                cur.line_no,
                f"Unerwartete Payload-Zeile '{txt}' (erwartet 'key: value' oder '> effect').",
            )
        k_raw, v_raw = txt.split(":", 1)
        key = k_raw.strip().lower()
        val_clean = v_raw.strip()

        # Gather indented continuation lines for prose payload fields
        cont_lines: list[str] = [val_clean] if val_clean else []
        sub_idx = idx + 1
        if key in _PAYLOAD_TEXT_KEYS:
            while sub_idx < len(lines) and lines[sub_idx].indent > cur.indent:
                cont_lines.append(lines[sub_idx].text)
                sub_idx += 1
            joined = _join_prose_lines(cont_lines)
            if not joined:
                raise _err(source_name, cur.line_no, f"Payload-Feld '{key}:' benötigt Text.")
            target_payload[key] = _strip_quotes(joined) if val_clean == joined else joined
            idx = sub_idx
            continue

        if key == "volume":
            try:
                target_payload["volume"] = float(val_clean)
            except ValueError as exc:
                raise _err(source_name, cur.line_no, f"Ungültiges Volume '{val_clean}'.") from exc
            idx += 1
            continue

        if key == "quest_update":
            q_parts = val_clean.split()
            if len(q_parts) != 2:
                raise _err(
                    source_name,
                    cur.line_no,
                    "'quest_update:' erwartet Format '<quest_id> <stage>'.",
                )
            try:
                q_stage = int(q_parts[1])
            except ValueError as exc:
                raise _err(source_name, cur.line_no, f"Ungültige Quest-Stage '{q_parts[1]}'.") from exc
            target_payload["quest_update"] = {"id": q_parts[0], "stage": q_stage}
            idx += 1
            continue

        if allow_branch_meta and key == "priority":
            try:
                target_payload["priority"] = int(val_clean)
            except ValueError as exc:
                raise _err(source_name, cur.line_no, f"Ungültige Priority '{val_clean}'.") from exc
            idx += 1
            continue

        if allow_branch_meta and key == "id":
            target_payload["id"] = _strip_quotes(val_clean)
            idx += 1
            continue

        if allow_branch_meta and key == "if":
            new_cond = _compile_dsl_condition(
                val_clean, source_name=source_name, line_no=cur.line_no
            )
            existing = target_payload.get("condition")
            target_payload["condition"] = _combine_all_conditions(existing, new_cond)
            idx += 1
            continue

        raise _err(source_name, cur.line_no, f"Unbekanntes Payload-Feld '{key}'.")

    if effects:
        target_payload["effects"] = effects
    return idx


def _parse_tree_section(
    lines: list[_SourceLine],
    start_idx: int,
    *,
    trees_out: dict[str, dict[str, Any]],
    source_name: str,
) -> int:
    hdr = lines[start_idx]
    t_match = _TREE_HEADER_RE.match(hdr.text)
    if not t_match:
        raise _err(source_name, hdr.line_no, f"Ungültiger Tree-Header: {hdr.text!r}")

    tree_id, raw_tail = t_match.groups()
    tree_def: dict[str, Any] = {"nodes": {}}
    if raw_tail:
        attrs, flags, bare_title, cond_expr = _parse_attrs_and_condition(
            raw_tail.strip(),
            allowed_flags=_BOOL_TREE_FLAGS,
            source_name=source_name,
            line_no=hdr.line_no,
        )
        if cond_expr is not None:
            raise _err(source_name, hdr.line_no, "':: tree' unterstützt keine 'if'-Bedingung.")
        if bare_title is not None:
            tree_def["title"] = bare_title
        if "title" in attrs:
            tree_def["title"] = attrs["title"]
        if "desc" in attrs:
            tree_def["desc"] = attrs["desc"]
        if "start" in attrs or "start_node" in attrs:
            tree_def["start_node"] = attrs.get("start_node", attrs.get("start"))
        if "depends_on" in attrs:
            tree_def["depends_on"] = [s.strip() for s in attrs["depends_on"].split(",") if s.strip()]
        if "exclusive_with" in attrs:
            tree_def["exclusive_with"] = [
                s.strip() for s in attrs["exclusive_with"].split(",") if s.strip()
            ]
        for fl in flags:
            tree_def[fl] = True

    first_node_id: str | None = None
    idx = start_idx + 1
    while idx < len(lines):
        cur = lines[idx]
        if cur.text.startswith("::"):
            node_match = _NODE_HEADER_RE.match(cur.text)
            if not node_match:
                break
            node_id, n_tail = node_match.groups()
            if first_node_id is None:
                first_node_id = node_id
            node_def: dict[str, Any] = {}
            if n_tail:
                n_attrs, n_flags, _, n_cond = _parse_attrs_and_condition(
                    n_tail.strip(),
                    allowed_flags=frozenset({"terminal"}),
                    source_name=source_name,
                    line_no=cur.line_no,
                )
                if n_cond is not None:
                    raise _err(source_name, cur.line_no, "':: node' unterstützt keine 'if'-Bedingung.")
                if "terminal" in n_flags:
                    node_def["terminal"] = True
                if "outcome" in n_attrs:
                    node_def["outcome"] = n_attrs["outcome"]
                if "desc" in n_attrs:
                    node_def["desc"] = n_attrs["desc"]

            branches: list[dict[str, Any]] = []
            idx += 1
            while idx < len(lines):
                n_line = lines[idx]
                if n_line.text.startswith("::"):
                    break
                b_match = _BRANCH_HEADER_RE.match(n_line.text)
                if b_match:
                    target_node, b_tail = b_match.groups()
                    branch: dict[str, Any] = {"to": target_node}
                    if b_tail:
                        b_attrs, _, _, b_cond = _parse_attrs_and_condition(
                            b_tail.strip(),
                            allowed_flags=frozenset(),
                            source_name=source_name,
                            line_no=n_line.line_no,
                        )
                        if "id" in b_attrs:
                            branch["id"] = b_attrs["id"]
                        if "priority" in b_attrs:
                            try:
                                branch["priority"] = int(b_attrs["priority"])
                            except ValueError as exc:
                                raise _err(
                                    source_name,
                                    n_line.line_no,
                                    f"Ungültige Priority '{b_attrs['priority']}'.",
                                ) from exc
                        if b_cond is not None:
                            branch["condition"] = _compile_dsl_condition(
                                b_cond, source_name=source_name, line_no=n_line.line_no
                            )
                    idx = _parse_payload_block(
                        lines,
                        idx + 1,
                        parent_indent=n_line.indent,
                        target_payload=branch,
                        source_name=source_name,
                        allow_branch_meta=True,
                    )
                    if "id" not in branch:
                        branch["id"] = f"{node_id}_to_{target_node}_{len(branches)}"
                    branches.append(branch)
                    continue

                if n_line.text.startswith("on_enter:"):
                    on_enter: dict[str, Any] = {}
                    idx = _parse_payload_block(
                        lines,
                        idx + 1,
                        parent_indent=n_line.indent,
                        target_payload=on_enter,
                        source_name=source_name,
                        allow_branch_meta=False,
                    )
                    node_def["on_enter"] = on_enter
                    continue

                if ":" in n_line.text:
                    k_raw, v_raw = n_line.text.split(":", 1)
                    k_low = k_raw.strip().lower()
                    v_clean = v_raw.strip()
                    if k_low == "desc":
                        node_def["desc"] = _strip_quotes(v_clean)
                        idx += 1
                        continue
                    if k_low == "outcome":
                        node_def["outcome"] = _strip_quotes(v_clean)
                        idx += 1
                        continue
                    if k_low == "terminal":
                        node_def["terminal"] = _parse_bool(
                            v_clean, source_name=source_name, line_no=n_line.line_no, field="terminal"
                        )
                        idx += 1
                        continue

                raise _err(
                    source_name,
                    n_line.line_no,
                    f"Unerwartete Zeile in ':: node {node_id}': {n_line.text!r}",
                )

            if branches or not node_def.get("terminal"):
                node_def["branches"] = branches
            tree_def["nodes"][node_id] = node_def
            continue

        # Tree-level metadata before the first `:: node`
        if ":" in cur.text:
            k_raw, v_raw = cur.text.split(":", 1)
            k_low = k_raw.strip().lower()
            v_clean = v_raw.strip()
            if k_low in {"title", "desc"}:
                tree_def[k_low] = _strip_quotes(v_clean)
                idx += 1
                continue
            if k_low in {"start", "start_node"}:
                tree_def["start_node"] = _strip_quotes(v_clean)
                idx += 1
                continue
            if k_low in _BOOL_TREE_FLAGS:
                tree_def[k_low] = _parse_bool(
                    v_clean, source_name=source_name, line_no=cur.line_no, field=k_low
                )
                idx += 1
                continue
            if k_low in {"depends_on", "exclusive_with"}:
                tree_def[k_low] = [s.strip() for s in _strip_quotes(v_clean).split(",") if s.strip()]
                idx += 1
                continue
        raise _err(
            source_name,
            cur.line_no,
            f"Unerwartete Zeile in ':: tree {tree_id}': {cur.text!r}",
        )

    if "start_node" not in tree_def:
        if first_node_id is None:
            raise _err(
                source_name,
                hdr.line_no,
                f"Tree '{tree_id}' enthält keine Knoten (':: node').",
            )
        tree_def["start_node"] = first_node_id

    trees_out[tree_id] = tree_def
    return idx


def compile_narrative_dsl(
    source: str,
    *,
    source_name: str = "<dsl>",
    default_npc_id: str | None = None,
    default_state: str = "default",
    external_macros: Mapping[str, _MacroDef] | None = None,
) -> dict[str, Any]:
    """Compile a declarative `.ndsl` script into canonical Narratrix dialogue and tree dicts."""
    if not isinstance(source, str):
        raise DSLCompileError(f"{source_name}: DSL-Quelle muss ein String sein.")

    _check_no_forbidden_directives(source, source_name)
    lines, macros = _preprocess_macros(
        source, source_name=source_name, external_macros=external_macros
    )

    dialogues: dict[str, dict[str, dict[str, Any]]] = {}
    trees: dict[str, dict[str, Any]] = {}
    active_npc: str | None = default_npc_id

    idx = 0
    while idx < len(lines):
        cur = lines[idx]
        dlg_match = _DIALOGUE_HEADER_RE.match(cur.text)
        if dlg_match:
            npc_id, state_opt = dlg_match.groups()
            active_npc = npc_id
            idx = _parse_dialogue_block(
                lines,
                idx + 1,
                npc_id=npc_id,
                state=state_opt or "default",
                dialogues_out=dialogues,
                source_name=source_name,
            )
            continue

        state_match = _STATE_HEADER_RE.match(cur.text)
        if state_match:
            if not active_npc:
                raise _err(
                    source_name,
                    cur.line_no,
                    "':: state' benötigt vorhergehendes ':: dialogue <npc>' oder einen NPC-Kontext.",
                )
            idx = _parse_dialogue_block(
                lines,
                idx + 1,
                npc_id=active_npc,
                state=state_match.group(1),
                dialogues_out=dialogues,
                source_name=source_name,
            )
            continue

        if _TREE_HEADER_RE.match(cur.text):
            idx = _parse_tree_section(
                lines, idx, trees_out=trees, source_name=source_name
            )
            continue

        if _NODE_HEADER_RE.match(cur.text):
            raise _err(source_name, cur.line_no, "':: node' außerhalb eines ':: tree'-Blocks.")

        if cur.text.startswith("::"):
            raise _err(source_name, cur.line_no, f"Unbekannte DSL-Sektion: {cur.text!r}")

        if default_npc_id is not None:
            idx = _parse_dialogue_block(
                lines,
                idx,
                npc_id=default_npc_id,
                state=default_state,
                dialogues_out=dialogues,
                source_name=source_name,
            )
            continue

        raise _err(
            source_name,
            cur.line_no,
            f"Unerwartete Top-Level-Zeile ohne ':: dialogue'/':: tree': {cur.text!r}",
        )

    return {
        "dialogues": dialogues,
        "narrative_trees": trees,
        "macros": macros,
    }


def compile_dialogue_dsl(
    source: str,
    *,
    npc_id: str,
    state: str = "default",
    source_name: str = "<dialogue_dsl>",
) -> dict[str, dict[str, Any]]:
    """Compile a per-NPC dialogue DSL block into `{state: {topic: entry, ...}}`."""
    compiled = compile_narrative_dsl(
        source,
        source_name=source_name,
        default_npc_id=npc_id,
        default_state=state,
    )
    if compiled["narrative_trees"]:
        raise DSLCompileError(
            f"{source_name}: ':: tree' ist in per-NPC 'dialogue_dsl' nicht erlaubt."
        )
    all_dlgs = compiled["dialogues"]
    extra_npcs = set(all_dlgs) - {npc_id}
    if extra_npcs:
        raise DSLCompileError(
            f"{source_name}: 'dialogue_dsl' für NPC '{npc_id}' darf keine fremden NPCs {sorted(extra_npcs)} definieren."
        )
    return all_dlgs.get(npc_id, {})


def compile_tree_dsl(
    source: str,
    *,
    source_name: str = "<tree_dsl>",
) -> dict[str, dict[str, Any]]:
    """Compile narrative-tree DSL text into `{tree_id: NarrativeTreeData}`."""
    compiled = compile_narrative_dsl(source, source_name=source_name)
    if compiled["dialogues"]:
        raise DSLCompileError(
            f"{source_name}: ':: dialogue' ist in 'narrative_trees_dsl' nicht erlaubt."
        )
    return compiled["narrative_trees"]


def _merge_compiled_dialogue(
    npc: dict[str, Any], state_name: str, state_db: dict[str, Any]
) -> None:
    if "states" in npc and isinstance(npc.get("states"), dict):
        if npc["states"] and state_name == "default" and "default" not in npc["states"]:
            npc_id = str(npc.get("id", "?"))
            raise DSLCompileError(
                f"NPC '{npc_id}': ':: dialogue {npc_id}' zielt auf Zustand 'default', aber 'states' definiert nur {sorted(npc['states'])}."
            )
        state_entry = npc["states"].setdefault(state_name, {})
        target_db = state_entry.setdefault("dialogue", {})
    else:
        dlg_root = npc.setdefault("dialogue", {})
        target_db = dlg_root.setdefault(state_name, {})

    for key, val in state_db.items():
        if key == "greetings" and isinstance(val, list):
            existing = target_db.setdefault("greetings", [])
            if isinstance(existing, list):
                existing.extend(val)
        else:
            target_db[key] = val


def expand_config_dsl(
    config: dict[str, Any], *, base_dir: Path | None = None
) -> dict[str, Any]:
    """Compile optional `dsl`, `dsl_files`, `narrative_trees_dsl`, and NPC `dialogue_dsl` into canonical schema dicts."""
    project_root = Path(__file__).resolve().parent.parent
    raw_npcs = config.get("npcs", [])
    npc_by_id: dict[str, dict[str, Any]] = {
        str(npc["id"]): npc
        for npc in raw_npcs
        if isinstance(npc, dict) and isinstance(npc.get("id"), str) and npc["id"]
    }

    macros_registry: dict[str, _MacroDef] = {}
    trees_out = config.setdefault("narrative_trees", {})
    if not isinstance(trees_out, dict):
        raise DSLCompileError("'narrative_trees' muss ein Dict sein.")

    def apply_compiled(compiled: dict[str, Any], origin: str) -> None:
        nonlocal macros_registry
        macros_registry.update(compiled.get("macros", {}))
        for npc_id, states_map in compiled.get("dialogues", {}).items():
            target_npc = npc_by_id.get(npc_id)
            if target_npc is None:
                raise DSLCompileError(
                    f"{origin}: ':: dialogue {npc_id}' verweist auf unbekannten NPC '{npc_id}'."
                )
            for st_name, st_db in states_map.items():
                _merge_compiled_dialogue(target_npc, st_name, st_db)
        for t_id, t_def in compiled.get("narrative_trees", {}).items():
            trees_out[t_id] = t_def

    # 1. Pre-register macros from inline `dsl` blocks so `.ndsl` files can @include them
    raw_dsl = config.pop("dsl", None)
    dsl_blocks: list[str] = []
    if raw_dsl is not None:
        raw_blocks = [raw_dsl] if isinstance(raw_dsl, str) else raw_dsl
        if not isinstance(raw_blocks, list) or not all(isinstance(b, str) for b in raw_blocks):
            raise DSLCompileError("'dsl' muss ein String oder eine Liste von Strings sein.")
        dsl_blocks = list(raw_blocks)
        for idx, block in enumerate(dsl_blocks):
            _, pre_macros = _preprocess_macros(
                block,
                source_name=f"config.dsl[{idx}]",
                external_macros=macros_registry,
            )
            macros_registry.update(pre_macros)

    # 2. External `.ndsl` files
    dsl_files = config.pop("dsl_files", None)
    if dsl_files is not None:
        if not isinstance(dsl_files, list) or not all(
            isinstance(p, str) and p.strip() for p in dsl_files
        ):
            raise DSLCompileError("'dsl_files' muss eine Liste nicht-leerer Dateipfade sein.")
        for raw_path in dsl_files:
            candidate = Path(raw_path)
            if not candidate.is_absolute():
                if base_dir is not None and (base_dir / candidate).is_file():
                    candidate = base_dir / candidate
                else:
                    candidate = project_root / candidate
            if not candidate.is_file():
                raise DSLCompileError(f"DSL-Datei '{raw_path}' nicht gefunden ({candidate}).")
            text = candidate.read_text(encoding="utf-8")
            apply_compiled(
                compile_narrative_dsl(
                    text,
                    source_name=str(raw_path),
                    external_macros=macros_registry,
                ),
                str(raw_path),
            )

    # 3. Inline module/chapter `dsl` blocks
    for idx, block in enumerate(dsl_blocks):
        label = f"config.dsl[{idx}]"
        apply_compiled(
            compile_narrative_dsl(
                block,
                source_name=label,
                external_macros=macros_registry,
            ),
            label,
        )

    # 3. Inline `narrative_trees_dsl`
    raw_tree_dsl = config.pop("narrative_trees_dsl", None)
    if raw_tree_dsl is not None:
        tree_blocks = [raw_tree_dsl] if isinstance(raw_tree_dsl, str) else raw_tree_dsl
        if not isinstance(tree_blocks, list) or not all(isinstance(b, str) for b in tree_blocks):
            raise DSLCompileError(
                "'narrative_trees_dsl' muss ein String oder eine Liste von Strings sein."
            )
        for idx, block in enumerate(tree_blocks):
            label = f"config.narrative_trees_dsl[{idx}]"
            compiled_trees = compile_tree_dsl(block, source_name=label)
            for t_id, t_def in compiled_trees.items():
                trees_out[t_id] = t_def

    # 4. Per-NPC `dialogue_dsl`
    for npc in raw_npcs:
        if not isinstance(npc, dict) or "dialogue_dsl" not in npc:
            continue
        npc_id = str(npc.get("id", "?"))
        raw_npc_dsl = npc.pop("dialogue_dsl")
        if raw_npc_dsl is None:
            continue
        if isinstance(raw_npc_dsl, str):
            states_map = compile_dialogue_dsl(
                raw_npc_dsl,
                npc_id=npc_id,
                state="default",
                source_name=f"NPC '{npc_id}'.dialogue_dsl",
            )
            for st_name, st_db in states_map.items():
                _merge_compiled_dialogue(npc, st_name, st_db)
        elif isinstance(raw_npc_dsl, dict):
            for st_name, st_dsl in raw_npc_dsl.items():
                if not isinstance(st_name, str) or not isinstance(st_dsl, str):
                    raise DSLCompileError(
                        f"NPC '{npc_id}'.dialogue_dsl: Alle Einträge müssen String -> String sein."
                    )
                states_map = compile_dialogue_dsl(
                    st_dsl,
                    npc_id=npc_id,
                    state=st_name,
                    source_name=f"NPC '{npc_id}'.dialogue_dsl['{st_name}']",
                )
                for compiled_state, st_db in states_map.items():
                    _merge_compiled_dialogue(npc, compiled_state, st_db)
        else:
            raise DSLCompileError(
                f"NPC '{npc_id}'.dialogue_dsl muss ein String oder ein Dict[str, str] sein."
            )

    return config
