from __future__ import annotations

from typing import Any

from .events import EVENTS, NARRATIVE_TREES, QUESTS
from .items import COMBINATIONS, ITEMS
from .npcs import NPCS
from .rooms import ROOMS

CHAPTER_CONFIG: dict[str, Any] = {
    "meta": {
        "name": "Episode 3: Tag der Wahrheit auf Maupiti",
        "title": "Episode 3: Tag der Wahrheit auf Maupiti",
        "start_room": "saloon",
        "clock_start_minutes": 420,
        "language": "de",
        "intro": (
            "1. Februar, 07:00 Uhr. Ein fahler Morgen bricht über Maupiti an. "
            "Der Mord an dem alten Fischer Juste liegt schwer über Maguys Gästehaus, und die Luft "
            "ist drückend und still – als zöge bereits ein zweites Unwetter über dem Pazifik auf. "
            "Heute müssen die letzten Geheimnisse der Insel ans Licht."
        ),
    },
    "settings": {
        "language": "de",
        "weather": "clear",
    },
    "exclude_npcs": ["juste"],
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
