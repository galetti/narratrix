# data/modules/deep_zero/chapters/ep2_habitat_sector/events.py
from __future__ import annotations

from engine.schema import EventData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "biosphere_pressure": {
        "title": "Kritischer Druckabfall",
        "desc": "Stabilisiere das Überdruckventil und versiegele die Dampfleitung in der Biosphäre.",
        "stages": {
            0: "Dr. Elena Vance braucht dringend Hilfe in der Biosphäre.",
            1: "Die Reparatur auf Ebene 2 läuft. Ventil und Dampfleitung müssen versorgt werden.",
            2: "Die Lebenshaltung ist gerettet. Erstatte Dr. Vance Bericht.",
            3: "Abgeschlossen.",
        },
        "transitions": {0: [1, 2], 1: [2], 2: [3], 3: []},
        "completion_stage": 3,
    },
}

NARRATIVE_MATRIX: list[EventData] = [
    {
        "id": "habitat_intro",
        "trigger": "time",
        "trigger_time": 0,
        "description": (
            "Das Schott schließt sich hinter dir. Du stehst in der Habitat-Schleuse von Deep Zero. "
            "Die Luft riecht hier süßlicher nach feuchter Erde und Algenkulturen."
        ),
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "C.O.R.E. (Headset): 'Dr. Thorne, Ihr persönliches Quartier 4B ist freigeschaltet. "
                    "Achtung: Im Biosphären-Trakt liegt eine Überdruckwarnung der Stufe 2 vor.'"
                ),
            },
        ],
    },
]

EVENTS: list[EventData] = [
    {
        "id": "event_quest_start",
        "trigger": "manual",
        "quest_start": "biosphere_pressure",
        "effects": [
            {"type": "learn", "fact": "ep2_quest_started"},
            {"type": "set_npc_state", "npc": "dr_vance", "value": "waiting"},
        ],
    },
    {
        "id": "steam_hiss_loop",
        "trigger": "time",
        "trigger_time": 0,
        "repeat": True,
        "origin_id": "hydroponics_bay",
        "condition": {"type": "knowledge", "value": "steam_fixed", "not": True},
        "sound_msg": "Ein schrilles Pfeifen und Zischen von entweichendem Heißdampf.",
        "volume": 1.8,
    },
    {
        "id": "event_valve_calibrated",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "valve_calibrated"},
            {"type": "update_object", "target": "pressure_valve", "updates": {"desc": "Das Ventil ist freigängig und der Stellmotor sauber kalibriert."}},
            {"type": "quest_start", "id": "biosphere_pressure"},
            {"type": "quest_update", "quest_update": {"id": "biosphere_pressure", "stage": 1}},
            {"type": "message", "message": "Der Überdruck im Rohrsystem fällt ab. Das Ventil arbeitet wieder vorschriftsmäßig."},
        ],
    },
    {
        "id": "event_steam_sealed",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "steam_fixed"},
            {"type": "update_object", "target": "steam_pipe", "updates": {"desc": "Die Dampfleitung ist mit dem hitzefesten Nanopolymer-Band nahtlos abgedichtet."}},
            {"type": "quest_start", "id": "biosphere_pressure"},
            {"type": "quest_update", "quest_update": {"id": "biosphere_pressure", "stage": 1}},
            {"type": "message", "message": "Das Leck ist vollständig versiegelt."},
        ],
    },
    {
        "id": "event_biosphere_stabilized",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "valve_calibrated"},
                {"type": "knowledge", "value": "steam_fixed"},
            ],
        },
        "effects": [
            {"type": "set_npc_state", "npc": "dr_vance", "value": "relieved"},
            {"type": "quest_start", "id": "biosphere_pressure"},
            {"type": "quest_update", "quest_update": {"id": "biosphere_pressure", "stage": 2}},
            {"type": "message", "message": "Ventil und Dampfleitung sind stabilisiert. Endlich kehrt Ruhe im Biosphären-Trakt ein."},
        ],
    },
    {
        "id": "event_chapter_end",
        "trigger": "manual",
        "effects": [
            {"type": "quest_complete", "id": "biosphere_pressure"},
            {"type": "message", "message": "Du nimmst den Reaktorkern-Zugangschip entgegen und eilst weiter zum Reaktor-Sektor."},
            {
                "type": "load_chapter",
                "chapter": "data.modules.deep_zero.chapters.ep3_reactor_core.config",
            },
        ],
    },
    {
        "id": "event_rusty_repaired",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "rusty_repaired"},
            {"type": "set_npc_state", "npc": "rusty", "value": "repaired"},
            {
                "type": "message",
                "log_type": "success",
                "message": (
                    "Rusty fährt hoch! Sein Kurzstrecken-Transceiver blinkt auf derselben Frequenz wie C.O.R.E."
                ),
            },
        ],
    },
    {
        "id": "event_rusty_core_takeover",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "rusty_core_linked"},
            {"type": "set_npc_state", "npc": "rusty", "value": "core_linked"},
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Telemetrie-Brücke aktiv. Ich begleite Sie ab jetzt auf Wunsch auch physisch, Dr. Thorne.'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_commons",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "location", "value": "living_commons"},
                {"type": "npc_location", "npc": "rusty", "location": "living_commons"},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Scrubber MK-2 hält hier eisern die Staubquote unter 2 Prozent. "
                    "Ein etwas engstirniger Kollege, aber zuverlässig.'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_quarters",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "location", "value": "crew_cabin_thorne"},
                {"type": "npc_location", "npc": "rusty", "location": "crew_cabin_thorne"},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Ihr Quartier 4B, Dr. Thorne. Kompakt, funktional – und im Wandspind liegt noch Notfall-Ausrüstung.'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_biosphere",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "location", "value": "hydroponics_bay"},
                {"type": "npc_location", "npc": "rusty", "location": "hydroponics_bay"},
                {"type": "knowledge", "value": "steam_fixed", "not": True},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Hohe Luftfeuchtigkeit und Überdruck auf Ebene 2. "
                    "Dr. Vance wirkt am Limit – lassen Sie uns Ventil und Dampfleitung rasch sichern.'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_biosphere_saved",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "knowledge", "value": "valve_calibrated"},
                {"type": "knowledge", "value": "steam_fixed"},
                {"type": "npc_location", "npc": "rusty", "location": "hydroponics_bay"},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Sauerstoffkurve stabilisiert. Gute Teamarbeit, Dr. Thorne – dieses Chassis gefällt mir immer besser.'"
                ),
            },
        ],
    },
]
