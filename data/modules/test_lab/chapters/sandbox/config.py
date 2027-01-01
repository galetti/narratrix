# data/modules/test_lab/chapters/sandbox/config.py
from __future__ import annotations

from engine.schema import GameConfigData
from .rooms import ROOMS
from .items import ITEMS, COMBINATIONS
from .npcs import NPCS
from .events import NARRATIVE_MATRIX, EVENTS, QUESTS, NARRATIVE_TREES

# WICHTIG: Der StoryLoader erwartet "CHAPTER_CONFIG" als Variablennamen!
CHAPTER_CONFIG: GameConfigData = {
    "meta": {
        "name": "Testlabor: Mechanik- & System-Sandbox",
        "author": "System",
        "description": "Modulare Testumgebung zur Demonstration von Physik-, Akustik-, Kletter-, Zero-G-, Ereignisbaum- und Dialog-Mechaniken.",
        "start_room": "central_hub",
        "version": "3.0",
        "clock_start_minutes": 600,
    },
    "theme": "cyan",
    "common_module": None,
    "asset_dir": "data/modules/test_lab/assets/images",
    "rooms": ROOMS,
    "objects": ITEMS,
    "npcs": NPCS,
    "combinations": COMBINATIONS,
    "narrative_matrix": NARRATIVE_MATRIX,
    "events": EVENTS,
    "quests": QUESTS,
    "narrative_trees": NARRATIVE_TREES,
}
