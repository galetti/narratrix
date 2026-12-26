from __future__ import annotations

from typing import Any

from .events import EVENTS, NARRATIVE_TREES, QUESTS
from .items import COMBINATIONS, ITEMS
from .npcs import NPCS
from .rooms import ROOMS

CHAPTER_CONFIG: dict[str, Any] = {
    "meta": {
        "name": "Episode 2: Die Nacht auf Maupiti",
        "title": "Episode 2: Die Nacht auf Maupiti",
        "start_room": "saloon",
        "clock_start_minutes": 1170,
        "language": "de",
        "intro": (
            "31. Januar, 19:30 Uhr. Tiefe Dunkelheit hat sich über Maupiti gesenkt. "
            "Im Salon von Maguys Gästehaus flackern die Lampen im Abendwind, während draußen die Brandung "
            "gegen den Pier schlägt – und die eigentliche Nacht der Geheimnisse erst beginnt."
        ),
    },
    "settings": {
        "language": "de",
        "weather": "windy",
        "outdoor_dark_at_night": True,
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
