from __future__ import annotations

from typing import Any

from .events import EVENTS, QUESTS
from .items import COMBINATIONS, ITEMS
from .npcs import NPCS
from .rooms import ROOMS

CHAPTER_CONFIG: dict[str, Any] = {
    "meta": {
        "title": "Episode 1: Das Verschwinden von Marie",
        "start_room": "jerome_cabin",
        "clock_start_minutes": 600,
        "language": "de",
        "intro": (
            "31. Januar, 10:00 Uhr. Auf der Überfahrt nach Japan zwingt Zyklon Harry eure Jacht Brisban, "
            "in der geschützten Bucht von Maupiti Island Anker zu werfen. Schon am ersten Morgen "
            "erschüttert eine Nachricht die kleine Inselgemeinschaft: Die junge Marie ist spurlos verschwunden. "
            "Als Privatdetektiv Jérôme Lange übernimmst du die Ermittlungen."
        ),
    },
    "settings": {
        "language": "de",
    },
    "rooms": ROOMS,
    "objects": ITEMS,
    "npcs": NPCS,
    "combinations": COMBINATIONS,
    "narrative_matrix": EVENTS,
    "events": [],
    "quests": QUESTS,
    "links": [],
}
