from __future__ import annotations

import random
from typing import Sequence, TypeVar

T = TypeVar("T")


def pick(
    collection: Sequence[T] | None, *, rng_instance: random.Random | None = None
) -> T | None:
    """Wählt ein zufälliges Element aus einer Sequenz."""
    if not collection or isinstance(collection, (str, bytes)):
        return None
    chooser = rng_instance if rng_instance is not None else random
    return chooser.choice(collection)


def chance(
    percent: float, *, rng_instance: random.Random | None = None
) -> bool:
    """Gibt True zurück mit einer Wahrscheinlichkeit von percent%."""
    if percent <= 0:
        return False
    if percent >= 100:
        return True
    rng_obj = rng_instance if rng_instance is not None else random
    return (rng_obj.random() * 100.0) < percent
