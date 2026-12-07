from __future__ import annotations

from typing import Any

MODULE_CONFIG: dict[str, Any] = {
    "id": "deep_zero",
    "title": "Deep Zero (Sci-Fi Adventure)",
    "description": "Vierteilige Sci-Fi-Kampagne auf der Forschungsstation Deep Zero.",
    "start_chapter": "data.modules.deep_zero.chapters.ep0_arrival.config",
    "chapters": [
        "data.modules.deep_zero.chapters.ep0_arrival.config",
        "data.modules.deep_zero.chapters.ep1_deep_zero.config",
        "data.modules.deep_zero.chapters.ep2_habitat_sector.config",
        "data.modules.deep_zero.chapters.ep3_reactor_core.config",
    ],
    "theme": "deep_zero",
    "common_module": "data.modules.deep_zero.common.config",
    "asset_dir": "data/modules/deep_zero/assets/images",
    "minimap": {"enabled": True, "position": "left_of_graphic"},
    "clock": {
        "start": "continue",
        "calendar": "shifts",
        "shifts": [
            {"id": "early", "start": "08:00", "end": "16:00"},
            {"id": "late", "start": "16:00", "end": "00:00"},
            {"id": "night", "start": "00:00", "end": "08:00"},
        ],
    },
    "ranks": {
        "captain": 100,
        "chief_scientist": 80,
        "officer": 60,
        "lab_tech": 30,
    },
    "player": {
        "rank": "chief_scientist",
        "shift": "early",
    },
}
