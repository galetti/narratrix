from __future__ import annotations

from typing import Any

MODULE_CONFIG: dict[str, Any] = {
    "id": "maupiti",
    "title": "Maupiti Island (Detektiv-Adventure)",
    "description": (
        "Tropen-Noir-Krimi nach Lankhor: Als Privatdetektiv Jérôme Lange "
        "untersuchst du während eines Zyklons das rätselhafte Verschwinden "
        "von Marie auf der Insel Maupiti."
    ),
    "start_chapter": "data.modules.maupiti.chapters.ep1_disappearance.config",
    "chapters": [
        "data.modules.maupiti.chapters.ep1_disappearance.config",
        "data.modules.maupiti.chapters.ep1b_bamboo_heist.config",
        "data.modules.maupiti.chapters.ep2_night.config",
        "data.modules.maupiti.chapters.ep3_finale.config",
    ],
    "theme": {
        "color_bg": "#0d1b2a",
        "color_panel": "#152638",
        "color_ui_border": "#2e4a62",
        "color_text": "#e8e4d9",
        "color_text_dim": "#90a4b7",
        "color_accent": "#e0b86b",
        "color_accent_dim": "#8c723f",
        "color_alert": "#e05a47",
        "color_dialogue_border": "#48a9a6",
        "color_selection": "#243b55",
    },
    "common_module": "data.modules.maupiti.common.config",
    "asset_dir": "data/modules/maupiti/assets/images",
    "minimap": {"enabled": True, "position": "left_of_graphic"},
}
