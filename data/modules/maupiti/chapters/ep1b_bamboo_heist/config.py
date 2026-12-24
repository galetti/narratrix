from __future__ import annotations

from typing import Any

from .events import EVENTS, NARRATIVE_TREES, QUESTS
from .items import COMBINATIONS, ITEMS
from .npcs import NPCS
from .rooms import ROOMS

CHAPTER_CONFIG: dict[str, Any] = {
    "meta": {
        "name": "Zwischenspiel: Die Spur an Bord der Bamboo",
        "title": "Zwischenspiel: Die Spur an Bord der Bamboo",
        "start_room": "pier",
        "clock_start_minutes": 1080,
        "language": "de",
        "intro": (
            "31. Januar, 18:00 Uhr. Mit schmerzendem Schädel erreichst du den Pier. "
            "Der Einbrecher ist mit dem Piratenbuch hierher geflohen – und der Geruch von Diesel und kaltem Fisch "
            "weist eindeutig auf den Fischkutter Bamboo."
        ),
    },
    "settings": {
        "language": "de",
        "weather": "windy",
    },
    "rooms": ROOMS,
    "objects": ITEMS,
    "npcs": NPCS,
    "combinations": COMBINATIONS,
    "narrative_matrix": EVENTS,
    "events": [],
    "quests": QUESTS,
    "narrative_trees": NARRATIVE_TREES,
    "links": [],
}
