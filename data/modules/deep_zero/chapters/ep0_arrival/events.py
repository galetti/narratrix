# data/modules/deep_zero/chapters/ep0_arrival/events.py
from __future__ import annotations

from engine.schema import EventData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "station_onboarding": {
        "title": "Eingewöhnung auf Deep Zero",
        "desc": "Lerne die Station und Crew kennen, kalibriere die Laborwaage und gehe am zweiten Tag einer akustischen Spur nach.",
        "stages": {
            0: "Sprich mit Dr. Sato in Hangar Bay 4.",
            1: "Tag 1: Kalibriere die Präzisionswaage im Labor (Osten) auf exakt 2.00 kg und besuche die Kantine (Süden).",
            2: "Tag 1 geschafft: Verbringe den Feierabend in der Kantine und ruhe dich in Quartier 4B aus (Datapad an Schlafkoje).",
            3: "Tag 2: Triff Dr. Sato in der Kern-Galerie (Norden) und prüfe die Messkonsole mit dem Datapad.",
            4: "Tag 2: Folge dem verdächtigen Geräusch bis zum Wartungsschott im Osten und lausche mit dem Akustik-Stethoskop.",
            5: "Melde das seltsame Geräusch aus dem äußeren Ring bei Dr. Sato in der Kern-Galerie.",
            6: "Abgeschlossen.",
        },
        "transitions": {
            0: [1, 2],
            1: [2],
            2: [3],
            3: [4],
            4: [5],
            5: [6],
            6: [],
        },
        "completion_stage": 6,
    },
}

NARRATIVE_MATRIX: list[EventData] = [
    {
        "id": "ep0_intro",
        "trigger": "time",
        "trigger_time": 0,
        "description": (
            "Mit einem weichen Ruck setzt dein Shuttle 'Charon' in Hangar Bay 4 von Deep Zero auf. "
            "Kein Alarm, keine Hektik – nur das ruhige Summen einer weit draußen treibenden Forschungsstation."
        ),
        "quest_start": "station_onboarding",
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "C.O.R.E. (Headset): 'Guten Tag, Dr. Thorne. Willkommen auf Deep Zero. "
                    "Chefingenieur Dr. Sato erwartet Sie bereits im Hangar.'"
                ),
            },
        ],
    },
    {
        "id": "evt_cantina_day1_welcome",
        "trigger": "location",
        "location": "cantina_mess",
        "condition": {
            "type": "knowledge",
            "value": "ep0_day2_started",
            "not": True,
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Mira winkt dir hinter der Espressomaschine zu, während aus den Lautsprechern leise "
                    "akustische Gitarrenmusik läuft. Hier fühlt sich die Station fast wie ein Zuhause an."
                ),
            },
        ],
    },
]

EVENTS: list[EventData] = [
    {
        "id": "event_ep0_met_sato",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "ep0_met_sato"},
            {"type": "quest_update", "quest_update": {"id": "station_onboarding", "stage": 1}},
        ],
    },
    {
        "id": "event_ep0_lab_calibrated",
        "trigger": "condition",
        "condition": {
            "type": "scale_weight",
            "item": "precision_scale",
            "value": 2.0,
        },
        "effects": [
            {"type": "learn", "fact": "ep0_lab_calibrated"},
            {"type": "quest_update", "quest_update": {"id": "station_onboarding", "stage": 2}},
            {"type": "teleport_npc", "npc": "sato", "room": "cantina_mess"},
            {"type": "set_npc_state", "npc": "sato", "value": "cantina_evening"},
            {"type": "teleport_npc", "npc": "dr_vance", "room": "cantina_mess"},
            {"type": "set_npc_state", "npc": "dr_vance", "value": "cantina_evening"},
            {
                "type": "message",
                "log_type": "success",
                "message": (
                    "PING! Die Präzisionswaage rastet bei exakt 2.00 kg ein. Dr. Vance lächelt zufrieden: "
                    "'Perfekt! Feierabend für heute – wir treffen uns alle in der Kantine!'"
                ),
            },
        ],
    },
    {
        "id": "evt_cantina_evening_banter",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep0_lab_calibrated"},
                {"type": "location", "value": "cantina_mess"},
                {"type": "knowledge", "value": "ep0_day2_started", "not": True},
            ],
        },
        "effects": [
            {"type": "learn", "fact": "ep0_cantina_evening"},
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "In der Kantine sitzen Dr. Sato, Elena Vance und Mira gemütlich beisammen. "
                    "Sato hebt seinen Becher: 'Auf eine ruhige Woche, Thorne. Wenn Sie müde sind, "
                    "melden Sie sich einfach mit dem Datapad an Ihrer Schlafkoje ab.'"
                ),
            },
        ],
    },
    {
        "id": "event_ep0_start_day2",
        "trigger": "manual",
        "effects": [
            {"type": "advance_time", "value": 480},
            {"type": "learn", "fact": "ep0_day2_started"},
            {"type": "quest_update", "quest_update": {"id": "station_onboarding", "stage": 3}},
            {"type": "teleport_npc", "npc": "sato", "room": "core_gallery"},
            {"type": "set_npc_state", "npc": "sato", "value": "core_day2"},
            {"type": "set_npc_state", "npc": "mira", "value": "day2"},
            {"type": "teleport_npc", "npc": "rusty", "room": "outer_bulkhead"},
            {
                "type": "message",
                "log_type": "story",
                "message": (
                    "--- TAG 2 AUF DEEP ZERO ---\n"
                    "Ausgeruht wachst du in Quartier 4B auf. C.O.R.E. meldet über dein Headset, dass Dr. Sato "
                    "dich für den morgendlichen Kern-Abgleich in der Kern-Galerie im Norden erwartet."
                ),
            },
        ],
    },
    {
        "id": "evt_cantina_day2_morning",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep0_day2_started"},
                {"type": "location", "value": "cantina_mess"},
                {"type": "knowledge", "value": "ep0_core_checked", "not": True},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Mira schiebt einen frischen Kaffee über den Tresen: 'Morgen! Rusty ist vorhin schon "
                    "etwas klapperig Richtung äußerer Wartungsring abgebogen.'"
                ),
            },
        ],
    },
    {
        "id": "event_ep0_core_checked",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "ep0_core_checked"},
            {"type": "quest_update", "quest_update": {"id": "station_onboarding", "stage": 4}},
            {
                "type": "message",
                "log_type": "success",
                "message": (
                    "Die Kern-Telemetrie ist sauber im grünen Bereich. Doch plötzlich runzelt Dr. Sato die Stirn: "
                    "'Hören Sie das auch? Irgendetwas klopft da draußen in den Gängen. Gehen Sie dem Geräusch nach!'"
                ),
            },
        ],
    },
    {
        "id": "event_ep0_anomaly_hum",
        "trigger": "time",
        "trigger_time": 0,
        "repeat": True,
        "origin_id": "outer_bulkhead",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep0_core_checked"},
                {"type": "knowledge", "value": "ep0_noise_traced", "not": True},
            ],
        },
        "volume": 1.2,
        "muffled_msg": (
            "Ein schwaches, unregelmäßiges metallisches Klopfen und feines Resonanzsummen hallt gedämpft durch die Gänge."
        ),
        "sound_msg": (
            "Ein unregelmäßiges metallisches Schaben und Klopfen aus dem äußeren Wartungsring – "
            "fast so, als würde ein Wartungsbot wiederholt gegen ein Schott fahren."
        ),
        "listen_effects": [
            {"type": "learn", "fact": "ep0_noise_traced"},
            {"type": "set_npc_state", "npc": "sato", "value": "anomaly_report"},
            {"type": "quest_update", "quest_update": {"id": "station_onboarding", "stage": 5}},
            {
                "type": "message",
                "log_type": "success",
                "message": (
                    "Mit dem Akustik-Stethoskop lokalisierst du das Geräusch eindeutig hinter dem "
                    "Wartungsschott im äußeren Ring! Erstatte Dr. Sato in der Kern-Galerie Bericht."
                ),
            },
        ],
    },
    {
        "id": "event_ep0_complete",
        "trigger": "manual",
        "effects": [
            {"type": "quest_complete", "id": "station_onboarding"},
            {
                "type": "message",
                "log_type": "story",
                "message": (
                    "Zusammen mit Dr. Sato machst du dich auf den Weg zu den Schleusen des äußeren Rings, "
                    "um der Störung auf den Grund zu gehen..."
                ),
            },
            {
                "type": "load_chapter",
                "chapter": "data.modules.deep_zero.chapters.ep1_deep_zero.config",
            },
        ],
    },
]
