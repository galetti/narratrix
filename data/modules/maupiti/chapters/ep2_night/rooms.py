from __future__ import annotations

from data.modules.maupiti.common.rooms import COMMON_ROOMS
from engine.schema import RoomData

ROOMS: dict[str, RoomData] = {
    "juste_hut": {
        **COMMON_ROOMS["juste_hut"],
        "desc_addons": [
            {
                "condition": {"type": "item_location", "item": "juste_body", "location": "juste_hut"},
                "text": "Neben der Pritsche liegt leblos die {juste_body}; auf dem Boden zeigen sich Spuren eines kurzen Gerangels.",
            },
        ],
    },
}
