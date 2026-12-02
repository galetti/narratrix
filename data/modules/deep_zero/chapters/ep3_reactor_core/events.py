# data/modules/deep_zero/chapters/ep3_reactor_core/events.py
from __future__ import annotations

from engine.schema import EventData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "reactor_overdrive": {
        "title": "Kritische Resonanz",
        "desc": "Kühle den überhitzten Reaktorkern und stabilisiere das Magnetische Containment.",
        "stages": {
            0: "Melde dich bei Dr. Sato im Reaktor-Leitstand.",
            1: "Isolierhandschuhe im Leitstand und Kühlkanister aus dem Kühllager holen, dann auf Ebene 2 anschließen.",
            2: "Magnetfeld an der Steuerkonsole mit dem Omni-Tool kalibrieren.",
            3: "Station gerettet. Erstatte Dr. Sato Bericht.",
            4: "Abgeschlossen.",
        },
        "transitions": {0: [1, 2, 3], 1: [2, 3], 2: [3], 3: [4], 4: []},
        "completion_stage": 4,
    },
}

NARRATIVE_MATRIX: list[EventData] = [
    {
        "id": "core_intro",
        "trigger": "time",
        "trigger_time": 0,
        "description": (
            "Die Panzerschleuse zum Reaktor-Sektor schwingt auf. Ein tiefes, pulsierendes "
            "Resonanzdröhnen vibriert durch die Gitterroste unter deinen Stiefeln."
        ),
        "effects": [
            {"type": "learn", "fact": "ep3_reactor_crisis_active"},
            {"type": "set_npc_state", "npc": "core_ai", "value": "glitched"},
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "C.O.R.E. (Headset): 'Kritische Warnung: Reaktortemperatur bei 140%. "
                    "Dr. Sato erwartet Sie im Reaktor-Leitstand östlich der Brücke.'"
                ),
            },
        ],
    },
]

EVENTS: list[EventData] = [
    {
        "id": "event_quest_start",
        "trigger": "manual",
        "quest_start": "reactor_overdrive",
        "effects": [
            {"type": "learn", "fact": "ep3_quest_started"},
            {"type": "set_npc_state", "npc": "sato", "value": "waiting"},
            {"type": "quest_update", "quest_update": {"id": "reactor_overdrive", "stage": 1}},
        ],
    },
    {
        "id": "reactor_hum_loop",
        "trigger": "time",
        "trigger_time": 0,
        "repeat": True,
        "origin_id": "reactor_chamber",
        "condition": {"type": "knowledge", "value": "core_stabilized", "not": True},
        "sound_msg": "Ein bedrohlich anschwellendes, tiefes Resonanzdröhnen aus der Reaktorkammer.",
        "volume": 2.2,
    },
    {
        "id": "event_core_cooled",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "core_cooled"},
            {"type": "update_object", "target": "dark_matter_core", "updates": {"desc": "Der Dunkle-Materie-Kern ist auf sichere Betriebstemperatur abgekühlt."}},
            {"type": "quest_start", "id": "reactor_overdrive"},
            {"type": "quest_update", "quest_update": {"id": "reactor_overdrive", "stage": 2}},
            {"type": "message", "message": "Die Überhitzungswarnung erlischt! Das Containment-Magnetfeld muss nun an der Steuerkonsole kalibriert werden."},
        ],
    },
    {
        "id": "event_core_stabilized",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "core_stabilized"},
            {"type": "set_npc_state", "npc": "sato", "value": "celebrating"},
            {"type": "quest_start", "id": "reactor_overdrive"},
            {"type": "quest_update", "quest_update": {"id": "reactor_overdrive", "stage": 3}},
            {"type": "message", "message": "Die Resonanzfrequenz schwingt ein. Der Kern pulsiert in vollkommener Stabilität!"},
        ],
    },
    {
        "id": "event_station_saved",
        "trigger": "manual",
        "effects": [
            {"type": "quest_complete", "id": "reactor_overdrive"},
            {"type": "message", "message": "Du nimmst den Generalschlüssel von Deep Zero entgegen. Die Station ist gerettet!"},
            {"type": "game_over", "reason": "KAMPAGNE ERFOLGREICH BEENDET - Deep Zero ist stabilisiert und bereit für neue Entdeckungen!"},
        ],
    },
    {
        "id": "event_rusty_ep3_arrive_linked",
        "trigger": "time",
        "trigger_time": 0,
        "condition": {
            "type": "all",
            "conditions": ["rusty_repaired", "rusty_core_linked"],
        },
        "effects": [
            {"type": "teleport_npc", "npc": "rusty", "room": "reactor_bridge"},
            {"type": "set_npc_state", "npc": "rusty", "value": "core_linked"},
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Ich habe die Reaktorschleuse mit Ihnen passiert, Dr. Thorne. "
                    "Die Telemetrie-Brücke flackert hier etwas, aber ich bin einsatzbereit.'"
                ),
            },
        ],
    },
    {
        "id": "event_rusty_ep3_arrive_repaired",
        "trigger": "time",
        "trigger_time": 0,
        "condition": {
            "type": "all",
            "conditions": [
                "rusty_repaired",
                {"type": "knowledge", "value": "rusty_core_linked", "not": True},
            ],
        },
        "effects": [
            {"type": "teleport_npc", "npc": "rusty", "room": "reactor_bridge"},
            {"type": "set_npc_state", "npc": "rusty", "value": "repaired"},
            {
                "type": "message",
                "log_type": "info",
                "message": (
                    "Der reparierte Wartungsbot Rusty rollt dir durch die Schleuse auf die Reaktor-Zugangsbrücke hinterher."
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
                    "Rusty [C.O.R.E.]: 'Telemetrie-Brücke im Reaktor-Sektor etabliert. Ich nehme ab sofort Ihre Befehle entgegen, Dr. Thorne.'"
                ),
            },
        ],
    },
    {
        "id": "event_rusty_npu_installed",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "rusty_npu_upgraded"},
            {
                "type": "message",
                "log_type": "success",
                "message": (
                    "Die NPU-Platine ist in Rustys Chassis integriert! Lokale Neural-Hardware steht bereit."
                ),
            },
        ],
    },
    {
        "id": "event_rusty_sync_npu_state",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": ["rusty_core_linked", "rusty_npu_upgraded"],
        },
        "effects": [
            {"type": "set_npc_state", "npc": "rusty", "value": "core_npu"},
            {"type": "set_npc_state", "npc": "core_ai", "value": "online"},
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E. NPU]: 'Lokale NPU-Inferenz aktiv! Die Reaktor-Interferenzen können meinem Signal "
                    "nichts mehr anhaben, Dr. Thorne. Auch mein Headset-Kanal ist wieder glasklar.'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_aegis",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "location", "value": "reactor_bridge"},
                {"type": "npc_location", "npc": "rusty", "location": "reactor_bridge"},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Aegis MK-3 wirkt beeindruckend gepanzert – aber gegen ein bisschen improvisierten "
                    "MK-1-Charme kommt keine Sicherheitsroutine an.'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_control_room",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "location", "value": "control_room"},
                {"type": "npc_location", "npc": "rusty", "location": "control_room"},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Dr. Sato hat hier alle Hände voll zu tun. Sehen Sie sich das Wandfach an – "
                    "dort liegen die Isolierhandschuhe und sogar eine NPU-Platine.'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_cryo",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "location", "value": "coolant_depot"},
                {"type": "npc_location", "npc": "rusty", "location": "coolant_depot"},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Erfrischende Minustemperaturen im Kryo-Lager. Perfekt für meine Prozessorkühlung – "
                    "nehmen Sie den Kryo-Kühlkanister mit!'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_reactor",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "location", "value": "reactor_chamber"},
                {"type": "npc_location", "npc": "rusty", "location": "reactor_chamber"},
                {"type": "knowledge", "value": "core_stabilized", "not": True},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Enorme Energiedichte am Dunkle-Materie-Kern. Klettern Sie mit den Isolierhandschuhen "
                    "und dem Kühlkanister auf Ebene 2 zum Verteiler!'"
                ),
            },
        ],
    },
    {
        "id": "rusty_comment_core_saved",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "rusty_core_linked"},
                {"type": "knowledge", "value": "core_stabilized"},
            ],
        },
        "effects": [
            {
                "type": "message",
                "log_type": "character",
                "message": (
                    "Rusty [C.O.R.E.]: 'Reaktorresonanz bei optimalen 100 Prozent! Es war mir eine Ehre, "
                    "diesmal Schulter an Chassis mit Ihnen zu arbeiten, Dr. Thorne.'"
                ),
            },
        ],
    },
]
