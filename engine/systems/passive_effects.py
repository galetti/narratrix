from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.constants import STATE_BROKEN, STATE_SABOTAGED
from engine.handlers.common import CommonHandler

if TYPE_CHECKING:
    from engine.game_state import GameState


class PassiveEffectSystem:
    """Evaluates item-bound and condition-bound passive traits and simulation modifiers."""

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self._evaluating: bool = False

    def get_active_effects(self) -> list[dict[str, Any]]:
        """Collect all currently active passive effect dicts across carried items and config."""
        if self._evaluating:
            return []
        self._evaluating = True
        try:
            active: list[dict[str, Any]] = []
            for obj in self.game.objects.values():
                if obj.get("state") in {STATE_BROKEN, STATE_SABOTAGED}:
                    continue
                entries = obj.get("passive_effects")
                if not isinstance(entries, list) or not entries:
                    continue
                if not CommonHandler.is_held_by_player(self.game, obj):
                    continue
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    if entry.get("require_lit") and not self.game.is_object_emitting_light(obj):
                        continue
                    cond = entry.get("condition")
                    if cond is not None and not self.game.events.evaluate_condition(cond):
                        continue
                    active.append(entry)

            global_entries = self.game.config.get("passive_effects", [])
            if isinstance(global_entries, list):
                for entry in global_entries:
                    if not isinstance(entry, dict):
                        continue
                    cond = entry.get("condition")
                    if cond is not None and not self.game.events.evaluate_condition(cond):
                        continue
                    active.append(entry)

            current_room = self.game.rooms.get(self.game.location)
            room_entries = (
                current_room.get("passive_effects", [])
                if isinstance(current_room, dict)
                else []
            )
            if isinstance(room_entries, list):
                for entry in room_entries:
                    if not isinstance(entry, dict):
                        continue
                    cond = entry.get("condition")
                    if cond is not None and not self.game.events.evaluate_condition(cond):
                        continue
                    active.append(entry)

            return active
        finally:
            self._evaluating = False

    def get_active_traits(self) -> set[str]:
        traits: set[str] = set()
        for entry in self.get_active_effects():
            trait = entry.get("trait")
            if isinstance(trait, str) and trait.strip():
                traits.add(trait.strip())
        return traits

    def has_trait(self, trait: str) -> bool:
        return bool(trait) and trait.strip() in self.get_active_traits()

    def get_noise_multiplier(self) -> float:
        factor = 1.0
        for entry in self.get_active_effects():
            mult = entry.get("noise_multiplier")
            if isinstance(mult, (int, float)) and not isinstance(mult, bool):
                factor *= max(0.0, float(mult))
        return max(0.0, min(3.0, factor))

    def get_stability_damage_multiplier(self) -> float:
        factor = 1.0
        for entry in self.get_active_effects():
            mult = entry.get("stability_damage_multiplier")
            if isinstance(mult, (int, float)) and not isinstance(mult, bool):
                factor *= max(0.0, float(mult))
        return max(0.0, min(3.0, factor))

    def get_acoustic_boost(self) -> float:
        best = 0.0
        for entry in self.get_active_effects():
            boost = entry.get("acoustic_boost")
            if isinstance(boost, (int, float)) and not isinstance(boost, bool):
                best = max(best, float(boost))
        return max(0.0, min(1.0, best))

    def get_disguise(self) -> str | None:
        disguise: str | None = None
        for entry in self.get_active_effects():
            val = entry.get("disguise_as")
            if isinstance(val, str) and val.strip():
                disguise = val.strip()
        return disguise

    def provides_light(self) -> bool:
        return any(bool(entry.get("provides_light", False)) for entry in self.get_active_effects())

    def format_for_llm(self, *, include_visual: bool = True) -> list[str]:
        """Return compact, deduplicated English trait lines observable by local NPCs."""
        lines: list[str] = []
        if include_visual:
            disguise = self.get_disguise()
            if disguise:
                lines.append(f"Disguised as: {disguise}")
        seen_scents: set[str] = set()
        seen_notes: set[str] = set()
        for entry in self.get_active_effects():
            scent = entry.get("scent")
            if isinstance(scent, str) and scent.strip():
                cleaned_scent = scent.strip()
                if cleaned_scent not in seen_scents:
                    seen_scents.add(cleaned_scent)
                    lines.append(f"Noticeable scent: {cleaned_scent}")
            note = entry.get("llm_note")
            if isinstance(note, str) and note.strip():
                cleaned_note = note.strip()
                if cleaned_note not in seen_notes:
                    seen_notes.add(cleaned_note)
                    lines.append(cleaned_note)
        return lines
