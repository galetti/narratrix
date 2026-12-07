# data/modules/deep_zero/chapters/ep0_arrival/config.py
from __future__ import annotations

from engine.schema import GameConfigData
from .rooms import ROOMS
from .items import ITEMS, COMBINATIONS
from .npcs import NPCS
from .events import NARRATIVE_MATRIX, EVENTS, QUESTS

CHAPTER_CONFIG: GameConfigData = {
    "meta": {
        "name": "Prolog: Ankunft auf Deep Zero",
        "author": "Narratrix Team",
        "description": "Zwei ruhige erste Tage auf der Forschungsstation Deep Zero – Crew, Labor und erste akustische Spuren.",
        "start_room": "hangar_bay_4",
        "version": "2.0",
    },
    "theme": "deep_zero",
    "clock": {"start": "Tag 1 08:00"},
    "common_module": "data.modules.deep_zero.common.config",
    "asset_dir": "data/modules/deep_zero/assets/images",
    "rooms": ROOMS,
    "objects": ITEMS,
    "npcs": NPCS,
    "combinations": COMBINATIONS,
    "narrative_matrix": NARRATIVE_MATRIX,
    "events": EVENTS,
    "quests": QUESTS,
}
