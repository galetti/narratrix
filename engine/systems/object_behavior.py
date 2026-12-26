# engine/systems/object_behavior.py
from __future__ import annotations

from typing import TYPE_CHECKING

from utils import rng
from engine.access import is_connecting_door, is_connecting_portal
from engine.constants import ATTR_NAME, LOC_VOID, STATE_BROKEN, TYPE_CONTAINER
from engine.handlers.common import CommonHandler
from engine.schema import ObjectBehaviorData, ObjectData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class ObjectBehaviorSystem:
    def __init__(self, game: GameState) -> None:
        self.game: GameState = game

    def update(self, minutes: int = 1) -> None:
        """Process autonomous object behavior once per game tick."""
        self.process_all_objects(minutes)

    def process_all_objects(self, minutes: int = 1) -> None:
        """Haupt-Loop: Prüft alle Objekte auf autonome Verhaltensweisen."""
        for obj in self.game.objects.values():
            behavior = obj.get('behavior')
            if behavior:
                self._process_single_object(obj, behavior, minutes)

    def _process_single_object(
        self, obj: ObjectData, behavior: ObjectBehaviorData, minutes: int = 1
    ) -> None:
        if (
            obj.get('location') == LOC_VOID
            or obj.get('is_locked')
            or obj.get('jammed')
            or obj.get('state') == STATE_BROKEN
        ):
            return

        b_type = behavior.get('type')

        # 1. Defekte Tür/Schott (Öffnet und schließt sich zufällig)
        if b_type == 'random_open_close':
            # Odd-parity toggle probability over `minutes` independent 1-minute steps.
            per_minute = max(0.0, min(100.0, float(behavior.get('chance', 20)))) / 100.0
            chance = ((1.0 - ((1.0 - 2.0 * per_minute) ** minutes)) / 2.0) * 100.0
            if rng.chance(chance, rng_instance=self.game.rng):
                # Toggle Zustand
                was_open = obj.get('is_open', False)
                obj['is_open'] = not was_open

                if (
                    obj['is_open']
                    and obj.get('type') == TYPE_CONTAINER
                    and CommonHandler.is_zero_gravity(self.game, obj)
                ):
                    CommonHandler.release_liquids_from_container(self.game, obj)

                # Wenn der Spieler im gleichen Raum (oder am angrenzenden Schott/Portal) ist -> Feedback
                if (
                    obj['location'] == self.game.location
                    or is_connecting_door(self.game, obj, self.game.location)
                    or is_connecting_portal(self.game, obj, self.game.location)
                ):
                    name = obj[ATTR_NAME]
                    if obj['is_open']:
                        self.game.log('event', Texts.OBJ_AUTO_OPEN.format(name=name))
                    else:
                        self.game.log('event', Texts.OBJ_AUTO_CLOSE.format(name=name))
