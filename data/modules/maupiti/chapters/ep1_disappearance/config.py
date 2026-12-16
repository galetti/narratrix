from __future__ import annotations

from typing import Any

from .events import EVENTS, NARRATIVE_TREES, QUESTS
from .items import COMBINATIONS, ITEMS
from .npcs import NPCS
from .rooms import ROOMS

CHAPTER_CONFIG: dict[str, Any] = {
    "meta": {
        "title": "Episode 1: Gestrandet auf Maupiti",
        "start_room": "jerome_cabin",
        "clock_start_minutes": 600,
        "language": "de",
        "intro": (
            "31. Januar, 10:00 Uhr. Auf der Überfahrt nach Japan zwingt Zyklon Harry eure Jacht Brisban, "
            "in der geschützten Bucht von Maupiti Island Anker zu werfen. Als Privatdetektiv Jérôme Lange "
            "wolltest du eigentlich nur einen ruhigen Auftrag in Yokohama antreten – doch nach einer "
            "stürmischen Nacht erwachst du in deiner Kabine in der Stille eines ungewöhnlichen Morgens."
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
    "narrative_trees": NARRATIVE_TREES,
    "links": [],
}
