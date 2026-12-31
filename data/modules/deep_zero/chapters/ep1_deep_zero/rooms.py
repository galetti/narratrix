# data/modules/deep_zero/chapters/ep1_deep_zero/rooms.py
from __future__ import annotations

from engine.constants import ATTR_DESC, ATTR_ID, ATTR_NAME
from engine.schema import RoomData

ROOMS: dict[str, RoomData] = {
    # 1. Hangar (Start)
    "room_outer_docking": {
        ATTR_ID: "room_outer_docking",
        ATTR_NAME: "Hangar Bay 4",
        "img": "scifi_hangar",
        ATTR_DESC: (
            "Die riesige Schleusenhalle riecht nach Ozon und kaltem Metall. Dein {charon_shuttle} steht angedockt hinter dir. "
            "Grüne Markierungen am Boden führen nach Osten zum 'Inner Ring'."
        ),
        "exits": {
            "east": "room_inner_corridor_north",
        },
        "acoustics": {
            "room_inner_corridor_north": 0.5,
        },
    },
    # 2. Innerer Korridor
    "room_inner_corridor_north": {
        ATTR_ID: "room_inner_corridor_north",
        ATTR_NAME: "Innerer Ring (Nord)",
        "img": "scifi_tunnel",
        ATTR_DESC: "Ein gebogener Korridor, der den Kern der Station umläuft. Leitungen hängen von der Decke.",
        "exits": {
            "west": "room_outer_docking",
            "east": "room_inner_greenhouse",
            "south": "room_inner_labs",
        },
        "acoustics": {
            "room_outer_docking": 0.5,
            "room_inner_greenhouse": 0.8,
            "room_inner_labs": 0.4,
        },
    },
    # 3. Labore
    "room_inner_labs": {
        ATTR_ID: "room_inner_labs",
        ATTR_NAME: "Server-Labor",
        "img": "scifi_server_lab",
        ATTR_DESC: (
            "Reihen von schwarzen Monolithen summen leise vor sich hin. Die Luft ist staubtrocken und kühl. "
            "Vor den Racks steht eine aktive {server_console}."
        ),
        "exits": {
            "north": "room_inner_corridor_north",
        },
        "acoustics": {
            "room_inner_corridor_north": 0.4,
        },
    },
    # 4. Gewächshaus
    "room_inner_greenhouse": {
        ATTR_ID: "room_inner_greenhouse",
        ATTR_NAME: "Hydroponik Sektor",
        "img": "scifi_hydroponics",
        ATTR_DESC: (
            "Das UV-Licht brennt in den Augen. Reihen von {algae_tanks} blubbern hier. "
            "Ein Schott führt nach Osten zur Müllverarbeitung."
        ),
        "exits": {
            "west": "room_inner_corridor_north",
            "east": "room_outer_waste",
        },
        "acoustics": {
            "room_inner_corridor_north": 0.8,
            "room_outer_waste": {"transmission": 0.7, "direction_text": "hinter dem Schott"},
        },
    },
    # 5. Müllverarbeitung
    "room_outer_waste": {
        ATTR_ID: "room_outer_waste",
        ATTR_NAME: "Müllverarbeitung",
        "img": "scifi_waste_bay",
        ATTR_DESC: (
            "Es stinkt nach verbranntem Plastik. In der Mitte steht eine {trash_compactor}. "
            "An der Wand führt eine {ladder} zu einem offenen Wartungsschacht hoch."
        ),
        "exits": {
            "west": "room_inner_greenhouse",
        },
        "climb_targets": {},
        "acoustics": {
            "room_inner_greenhouse": {"transmission": 0.7, "direction_text": "hinter dem Schott"},
        },
    },
}
