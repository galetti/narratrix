# data/modules/deep_zero/chapters/ep2_habitat_sector/rooms.py
from __future__ import annotations

from engine.constants import ATTR_DESC, ATTR_ID, ATTR_NAME
from engine.schema import RoomData

ROOMS: dict[str, RoomData] = {
    "quarters_airlock": {
        ATTR_ID: "quarters_airlock",
        ATTR_NAME: "Habitat-Schleuse",
        "img": "scifi_hub",
        ATTR_DESC: (
            "Eine kompakte Dekontaminations-Schleuse am Eingang des Wohnsektors. "
            "Ein {disinfection_scanner} summt leise über dem Eingang. "
            "Das massive {airlock_door} führt nach Osten in die Gemeinschaftslounge."
        ),
        "exits": {
            "east": "living_commons",
        },
        "acoustics": {
            "living_commons": 0.6,
        },
    },
    "living_commons": {
        ATTR_ID: "living_commons",
        ATTR_NAME: "Gemeinschaftslounge",
        "img": "scifi_mess",
        ATTR_DESC: (
            "Ein runder Aufenthaltsraum mit warmer Beleuchtung. An der Wand steht ein {dispenser} "
            "für Rationen und eine abgenutzte {couch}. Ein flackernder {information_screen} "
            "zeigt Statusberichte der Station. Im Süden trennt eine elektronische {cabin_door} "
            "die Lounge von den Mannschaftsquartieren, während ein zweiflügeliges Schott nach Norden "
            "in die Biosphäre leitet."
        ),
        "exits": {
            "west": "quarters_airlock",
            "north": "hydroponics_bay",
            "south": "crew_cabin_thorne",
        },
        "acoustics": {
            "quarters_airlock": 0.6,
            "hydroponics_bay": {"transmission": 0.75, "direction_text": "aus dem Biosphären-Trakt"},
            "crew_cabin_thorne": 0.4,
        },
    },
    "crew_cabin_thorne": {
        ATTR_ID: "crew_cabin_thorne",
        ATTR_NAME: "Quartier 4B (Thorne)",
        "img": "scifi_quarters",
        ATTR_DESC: (
            "Ein schmuckloses, funktionales Einzelquartier. An der Wand steht eine schmale {bunk_bed}. "
            "Gegenüber befindet sich ein {terminal_desk} mit Leseleuchte und ein metallener {locker} "
            "für persönliche Gegenstände. Die {cabin_door} führt zurück nach Norden in die Lounge."
        ),
        "exits": {
            "north": "living_commons",
        },
        "acoustics": {
            "living_commons": 0.4,
        },
    },
    "hydroponics_bay": {
        ATTR_ID: "hydroponics_bay",
        ATTR_NAME: "Biosphäre & Filteranlage",
        "img": "scifi_hydroponics",
        ATTR_DESC: (
            "Ein feuchter, warmer Hallentrakt voller üppiger Pflanzen und leuchtender {hydroponic_tanks}. "
            "In der Mitte brummt die zentrale {filtration_unit}. "
            "Eine gelbe {catwalk_ladder} führt hinauf zur Überdruckbühne auf Ebene 2, "
            "wo eine zischende {steam_pipe} und ein massives {pressure_valve} verbaut sind. "
            "Ein Durchgang führt nach Süden zurück zur Lounge."
        ),
        "exits": {
            "south": "living_commons",
        },
        "acoustics": {
            "living_commons": {"transmission": 0.75, "direction_text": "aus der Lounge"},
        },
    },
}
