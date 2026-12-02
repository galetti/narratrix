# data/modules/deep_zero/chapters/ep0_arrival/rooms.py
from __future__ import annotations

from engine.constants import ATTR_DESC, ATTR_ID, ATTR_NAME
from engine.schema import RoomData

ROOMS: dict[str, RoomData] = {
    "hangar_bay_4": {
        ATTR_ID: "hangar_bay_4",
        ATTR_NAME: "Hangar Bay 4",
        "img": "scifi_hangar",
        ATTR_DESC: (
            "Sanftes Decklicht fällt auf die Landeplattform. Dein {charon_shuttle} kühlt mit leisem Knacken "
            "in den Andockklammern aus, während das {welcome_terminal} am Schott grün blinkt. "
            "Nach Osten führt der breite Hauptzugang in den zentralen Knotenpunkt der Station."
        ),
        "exits": {
            "east": "central_hub",
        },
        "acoustics": {
            "central_hub": 0.4,
        },
    },
    "central_hub": {
        ATTR_ID: "central_hub",
        ATTR_NAME: "Zentraler Knotenpunkt",
        "img": "scifi_hub",
        ATTR_DESC: (
            "Das ruhige Herz des Wohn- und Forschungsrings. Eine übersichtliche {station_map_board} zeigt die "
            "Sektoren von Deep Zero, und über einem {air_vent_grille} summt gleichmäßig die Luftumwälzung. "
            "Wege führen nach Westen zum Hangar, nach Norden zur Kern-Galerie, nach Osten ins Kalibrierungslabor "
            "und nach Süden in die Stations-Kantine."
        ),
        "exits": {
            "west": "hangar_bay_4",
            "north": "core_gallery",
            "east": "precision_lab",
            "south": "cantina_mess",
        },
        "acoustics": {
            "hangar_bay_4": 0.4,
            "core_gallery": 0.7,
            "precision_lab": 0.75,
            "cantina_mess": 0.5,
        },
    },
    "cantina_mess": {
        ATTR_ID: "cantina_mess",
        ATTR_NAME: "Stations-Kantine",
        "img": "scifi_mess",
        ATTR_DESC: (
            "Warmes Licht, der Duft nach frisch gebrühtem Kaffee aus der {coffee_machine} und leises Gemurmel. "
            "In der Mitte lädt ein runder {cantina_table} zur Pause ein, daneben hängt ein buntes {notice_board}. "
            "Nach Norden geht es zurück zum Knotenpunkt, nach Süden zu deinem Quartier."
        ),
        "exits": {
            "north": "central_hub",
            "south": "thorne_quarters",
        },
        "acoustics": {
            "central_hub": 0.5,
            "thorne_quarters": 0.3,
        },
    },
    "thorne_quarters": {
        ATTR_ID: "thorne_quarters",
        ATTR_NAME: "Quartier 4B (Thorne)",
        "img": "scifi_quarters",
        ATTR_DESC: (
            "Dein ruhiges Einzelquartier auf Deep Zero. Eine bezogene {bunk_bed}, ein aufgeräumter {desk} "
            "und ein metallener {personal_locker} warten auf deine erste Schicht. "
            "Nach Norden führt die Tür zurück in die Stations-Kantine."
        ),
        "exits": {
            "north": "cantina_mess",
        },
        "acoustics": {
            "cantina_mess": 0.3,
        },
    },
    "precision_lab": {
        ATTR_ID: "precision_lab",
        ATTR_NAME: "Akustik- & Kalibrierungslabor",
        "img": "scifi_server_lab",
        ATTR_DESC: (
            "Ein helles Forschungslabor voller sauber geordneter Messgeräte. Auf dem zentralen Arbeitstisch steht "
            "eine empfindliche {precision_scale}, daneben ein {sample_rack} mit Eichgewichten sowie ein "
            "leise summender {acoustic_analyzer}. Nach Westen geht es zum Knotenpunkt, nach Osten in den Wartungsgang."
        ),
        "exits": {
            "west": "central_hub",
            "east": "service_corridor",
        },
        "acoustics": {
            "central_hub": 0.75,
            "service_corridor": {"transmission": 0.8, "direction_text": "aus dem Wartungsgang im Osten"},
        },
    },
    "core_gallery": {
        ATTR_ID: "core_gallery",
        ATTR_NAME: "Kern-Galerie & Messwarte",
        "img": "scifi_bridge",
        ATTR_DESC: (
            "Durch das große {dark_matter_core_view} blickst du tief hinab auf den ruhig pulsierenden "
            "Dunkle-Materie-Kern von Deep Zero. Davor steht die {core_telemetry_console} für die tägliche "
            "Frequenzprüfung. Nach Süden führt der Gang zurück zum Knotenpunkt."
        ),
        "exits": {
            "south": "central_hub",
        },
        "acoustics": {
            "central_hub": 0.7,
        },
    },
    "service_corridor": {
        ATTR_ID: "service_corridor",
        ATTR_NAME: "Äußerer Wartungsgang",
        "img": "scifi_tunnel",
        ATTR_DESC: (
            "Ein kühler Versorgungskorridor mit sauber verlegten Kabeltrassen. Am östlichen Ende trennt ein "
            "schweres {bulkhead_door} diesen Bereich vom äußeren Wartungsring. Nach Westen liegt das Labor."
        ),
        "exits": {
            "west": "precision_lab",
            "east": "outer_bulkhead",
        },
        "acoustics": {
            "precision_lab": 0.8,
            "outer_bulkhead": {"transmission": 0.6, "direction_text": "hinter dem Wartungsschott im Osten"},
        },
    },
    "outer_bulkhead": {
        ATTR_ID: "outer_bulkhead",
        ATTR_NAME: "Äußerer Wartungsring (Hinter dem Schott)",
        "img": "scifi_waste_bay",
        ATTR_DESC: (
            "Die schmalen Wartungsschächte des äußeren Stationsrings hinter dem geschlossenen Schott."
        ),
        "exits": {
            "west": "service_corridor",
        },
        "acoustics": {
            "service_corridor": {"transmission": 0.6, "direction_text": "hinter dem Wartungsschott im Osten"},
        },
    },
}
