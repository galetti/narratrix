from __future__ import annotations

from engine.schema import GameConfigData
from .events import COMMON_EVENTS, COMMON_MATRIX
from .items import COMMON_ITEMS
from .npcs import COMMON_NPCS
from .rooms import COMMON_ROOMS

COMMON_CONFIG: GameConfigData = {
    "rooms": COMMON_ROOMS,
    "objects": COMMON_ITEMS,
    "npcs": COMMON_NPCS,
    "matrix": COMMON_MATRIX,
    "events": COMMON_EVENTS,
    "quests": {},
    "combinations": [],
}
