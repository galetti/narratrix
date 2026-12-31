from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

from engine.schema import ACTOR_PLAYER, VALID_ATTITUDES
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


def derive_attitude(trust: float, suspicion: float) -> str:
    """Derive qualitative NPC attitude from numeric trust (-100..100) and suspicion (0..100)."""
    if suspicion >= 70.0 or trust <= -40.0:
        return "hostile"
    if suspicion >= 35.0 or trust <= -15.0:
        return "wary"
    if trust >= 55.0 and suspicion < 25.0:
        return "allied"
    if trust >= 20.0 and suspicion < 30.0:
        return "friendly"
    return "neutral"


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _normalize_number(value: float) -> int | float:
    if float(value).is_integer():
        return int(round(value))
    return round(float(value), 2)


class RelationshipManager:
    """First-class declarative relationship store between player and NPCs."""

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.relations: dict[tuple[str, str], dict[str, Any]] = {}
        self._load_definitions(game.config.get("relationships", []))

    @staticmethod
    def _build_record(entry: dict[str, Any]) -> dict[str, Any]:
        trust = _clamp(float(entry.get("trust", 0)), -100.0, 100.0)
        suspicion = _clamp(float(entry.get("suspicion", 0)), 0.0, 100.0)
        raw_att = entry.get("attitude")
        attitude = (
            str(raw_att)
            if isinstance(raw_att, str) and raw_att in VALID_ATTITUDES
            else derive_attitude(trust, suspicion)
        )
        raw_tags = entry.get("tags", [])
        tags: list[str] = []
        if isinstance(raw_tags, list):
            for tag in raw_tags:
                if isinstance(tag, str):
                    cleaned = tag.strip()
                    if cleaned and cleaned not in tags:
                        tags.append(cleaned)
        return {
            "trust": _normalize_number(trust),
            "suspicion": _normalize_number(suspicion),
            "attitude": attitude,
            "tags": tags,
            "carry_over": bool(entry.get("carry_over", True)),
        }

    def _load_definitions(self, raw_entries: Any) -> None:
        if not isinstance(raw_entries, list):
            return
        pending_symmetric: list[tuple[str, str, dict[str, Any]]] = []
        for entry in raw_entries:
            if not isinstance(entry, dict):
                continue
            src = entry.get("source")
            tgt = entry.get("target", ACTOR_PLAYER)
            if not isinstance(src, str) or not src or not isinstance(tgt, str) or not tgt or src == tgt:
                continue
            record = self._build_record(entry)
            self.relations[(src, tgt)] = record
            if entry.get("symmetric"):
                pending_symmetric.append((tgt, src, copy.deepcopy(record)))
        for sym_src, sym_tgt, sym_record in pending_symmetric:
            if (sym_src, sym_tgt) not in self.relations:
                self.relations[(sym_src, sym_tgt)] = sym_record

    def get(self, source: str, target: str = ACTOR_PLAYER) -> dict[str, Any]:
        """Return a copy of the relationship record for (source -> target) or neutral default."""
        existing = self.relations.get((source, target))
        if existing is not None:
            return copy.deepcopy(existing)
        return {
            "trust": 0,
            "suspicion": 0,
            "attitude": "neutral",
            "tags": [],
            "carry_over": True,
        }

    def _apply_single(
        self,
        source: str,
        target: str,
        *,
        trust_delta: float = 0.0,
        trust_set: float | None = None,
        suspicion_delta: float = 0.0,
        suspicion_set: float | None = None,
        attitude: str | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
    ) -> dict[str, Any]:
        record = self.relations.get((source, target))
        if record is None:
            record = {
                "trust": 0,
                "suspicion": 0,
                "attitude": "neutral",
                "tags": [],
                "carry_over": True,
            }
            self.relations[(source, target)] = record

        old_trust = float(record.get("trust", 0))
        old_suspicion = float(record.get("suspicion", 0))

        new_trust = float(trust_set) if trust_set is not None else old_trust + float(trust_delta)
        new_susp = (
            float(suspicion_set)
            if suspicion_set is not None
            else old_suspicion + float(suspicion_delta)
        )
        new_trust = _clamp(new_trust, -100.0, 100.0)
        new_susp = _clamp(new_susp, 0.0, 100.0)

        record["trust"] = _normalize_number(new_trust)
        record["suspicion"] = _normalize_number(new_susp)

        tags: list[str] = list(record.get("tags", []))
        if add_tags:
            for tag in add_tags:
                if isinstance(tag, str):
                    cleaned = tag.strip()
                    if cleaned and cleaned not in tags:
                        tags.append(cleaned)
        if remove_tags:
            drop_set = {t.strip() for t in remove_tags if isinstance(t, str)}
            tags = [t for t in tags if t not in drop_set]
        record["tags"] = tags

        if attitude is not None and attitude in VALID_ATTITUDES:
            record["attitude"] = attitude
        elif (
            trust_set is not None
            or suspicion_set is not None
            or trust_delta != 0.0
            or suspicion_delta != 0.0
        ):
            record["attitude"] = derive_attitude(new_trust, new_susp)

        return copy.deepcopy(record)

    def modify(
        self,
        source: str,
        target: str = ACTOR_PLAYER,
        *,
        trust_delta: float = 0.0,
        trust_set: float | None = None,
        suspicion_delta: float = 0.0,
        suspicion_set: float | None = None,
        attitude: str | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
        symmetric: bool = False,
    ) -> dict[str, Any]:
        """Update relationship metrics/tags/attitude between actors and clamp values."""
        if not source or not target or source == target:
            return self.get(source, target)

        updated = self._apply_single(
            source,
            target,
            trust_delta=trust_delta,
            trust_set=trust_set,
            suspicion_delta=suspicion_delta,
            suspicion_set=suspicion_set,
            attitude=attitude,
            add_tags=add_tags,
            remove_tags=remove_tags,
        )
        if symmetric:
            self._apply_single(
                target,
                source,
                trust_delta=trust_delta,
                trust_set=trust_set,
                suspicion_delta=suspicion_delta,
                suspicion_set=suspicion_set,
                attitude=attitude,
                add_tags=add_tags,
                remove_tags=remove_tags,
            )
        return updated

    @staticmethod
    def _compare_numeric(actual: float, target: float, op: str) -> bool:
        if op == "==":
            return abs(actual - target) <= 1e-6
        if op == ">=":
            return actual >= target
        if op == "<=":
            return actual <= target
        if op == ">":
            return actual > target
        if op == "<":
            return actual < target
        return False

    def evaluate_condition(self, condition: dict[str, Any]) -> bool:
        """Evaluate a declarative 'rel_value' condition."""
        source = condition.get("source") or condition.get("npc")
        target = condition.get("target") or ACTOR_PLAYER
        if not isinstance(source, str) or not source or not isinstance(target, str) or not target:
            return False
        record = self.get(source, target)

        if "metric" in condition and condition.get("metric") is not None:
            metric = str(condition["metric"])
            if metric not in {"trust", "suspicion"}:
                return False
            actual = float(record.get(metric, 0))
            expected = float(condition.get("value", 0))
            op = str(condition.get("op", ">="))
            if not self._compare_numeric(actual, expected, op):
                return False

        if "attitude" in condition and condition.get("attitude") is not None:
            if record.get("attitude") != condition.get("attitude"):
                return False

        if "attitudes" in condition and condition.get("attitudes") is not None:
            allowed_atts = condition.get("attitudes")
            if not isinstance(allowed_atts, list) or record.get("attitude") not in allowed_atts:
                return False

        if "tag" in condition and condition.get("tag") is not None:
            if str(condition.get("tag")) not in record.get("tags", []):
                return False

        return True

    def reset_to_defaults(self) -> None:
        """Clear runtime relationships and reload initial definitions from config."""
        self.relations.clear()
        self._load_definitions(self.game.config.get("relationships", []))

    def get_save_data(self) -> list[dict[str, Any]]:
        """Serialize all current relationship records for JSON savegames."""
        result: list[dict[str, Any]] = []
        for (src, tgt), rec in sorted(self.relations.items()):
            result.append(
                {
                    "source": src,
                    "target": tgt,
                    "trust": rec.get("trust", 0),
                    "suspicion": rec.get("suspicion", 0),
                    "attitude": rec.get("attitude", "neutral"),
                    "tags": list(rec.get("tags", [])),
                    "carry_over": bool(rec.get("carry_over", True)),
                }
            )
        return result

    def load_save_data(self, raw: Any) -> None:
        """Validate and load saved relationship records atomically."""
        if not isinstance(raw, list):
            raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="relationships"))
        new_relations: dict[tuple[str, str], dict[str, Any]] = {}
        for entry in raw:
            if not isinstance(entry, dict):
                raise ValueError(Texts.ERR_REL_SAVE_ENTRY_INVALID)
            src = entry.get("source")
            tgt = entry.get("target")
            if not isinstance(src, str) or not src or not isinstance(tgt, str) or not tgt or src == tgt:
                raise ValueError(Texts.ERR_REL_SAVE_ACTORS_INVALID)
            new_relations[(src, tgt)] = self._build_record(entry)
        self.relations = new_relations

    def export_transfer_data(self) -> list[dict[str, Any]]:
        """Export relationships marked carry_over=True for episode transitions."""
        result: list[dict[str, Any]] = []
        for (src, tgt), rec in sorted(self.relations.items()):
            if not rec.get("carry_over", True):
                continue
            result.append(
                {
                    "source": src,
                    "target": tgt,
                    "trust": rec.get("trust", 0),
                    "suspicion": rec.get("suspicion", 0),
                    "attitude": rec.get("attitude", "neutral"),
                    "tags": list(rec.get("tags", [])),
                    "carry_over": True,
                }
            )
        return result

    def apply_transfer_data(self, raw: Any) -> None:
        """Merge transferred relationships over newly loaded chapter defaults."""
        if not isinstance(raw, list):
            return
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            src = entry.get("source")
            tgt = entry.get("target")
            if not isinstance(src, str) or not src or not isinstance(tgt, str) or not tgt or src == tgt:
                continue
            self.relations[(src, tgt)] = self._build_record(entry)

    def _actor_label(self, actor_id: str) -> str:
        if actor_id == ACTOR_PLAYER:
            return "the player"
        npc = next((n for n in self.game.npcs if n.get("id") == actor_id), None)
        if npc is not None:
            if hasattr(self.game, "ai"):
                return self.game.ai.get_display_name(npc)
            return str(npc.get("name") or actor_id)
        return actor_id

    @staticmethod
    def _is_non_default(rec: dict[str, Any]) -> bool:
        return (
            float(rec.get("trust", 0)) != 0.0
            or float(rec.get("suspicion", 0)) != 0.0
            or rec.get("attitude", "neutral") != "neutral"
            or bool(rec.get("tags"))
        )

    def format_for_llm(self, npc_id: str, present_npc_ids: list[str]) -> list[str]:
        """Return compact English relationship facts for LLM grounding."""
        lines: list[str] = []
        player_rel = self.relations.get((npc_id, ACTOR_PLAYER))
        if player_rel is not None and self._is_non_default(player_rel):
            tags = list(player_rel.get("tags", []))
            tag_part = f", tags: {', '.join(tags)}" if tags else ""
            lines.append(
                f"Towards the player: attitude={player_rel.get('attitude', 'neutral')} "
                f"(trust {player_rel.get('trust', 0)}, suspicion {player_rel.get('suspicion', 0)}{tag_part})"
            )

        seen_targets: set[str] = {ACTOR_PLAYER}
        candidate_targets: list[str] = list(present_npc_ids)
        for (src, tgt) in sorted(self.relations):
            if src == npc_id and tgt not in seen_targets:
                candidate_targets.append(tgt)

        for tgt in candidate_targets:
            if tgt in seen_targets or tgt == npc_id:
                continue
            seen_targets.add(tgt)
            rel = self.relations.get((npc_id, tgt))
            if rel is None or not self._is_non_default(rel):
                continue
            tags = list(rel.get("tags", []))
            tag_part = f", tags: {', '.join(tags)}" if tags else ""
            lines.append(
                f"Towards {self._actor_label(tgt)}: attitude={rel.get('attitude', 'neutral')} "
                f"(trust {rel.get('trust', 0)}, suspicion {rel.get('suspicion', 0)}{tag_part})"
            )
        return lines
