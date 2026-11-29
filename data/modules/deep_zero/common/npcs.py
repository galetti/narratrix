# data/modules/deep_zero/common/npcs.py
from __future__ import annotations

from engine.constants import ATTR_ALIASES, ATTR_DESC, ATTR_NAME, LOC_VOID
from engine.schema import NPCData

COMMON_NPCS: list[NPCData] = [
    {
        "id": "core_ai",
        ATTR_NAME: "C.O.R.E.",
        ATTR_DESC: (
            "Die zentrale Stations-KI von Deep Zero. Sie kommuniziert direkt über "
            "dein Neural-Headset und überwacht Telemetrie, Lebenserhaltung und Reaktorsicherheit."
        ),
        ATTR_ALIASES: [
            "core",
            "c.o.r.e",
            "c.o.r.e.",
            "ki",
            "ai",
            "headset",
            "computer",
            "stations-ki",
            "system",
        ],
        "location": LOC_VOID,
        "remote_comms": True,
        "level": 0,
        "initial_state": "online",
        "state": "online",
        "behavior_id": "idle",
        "img": "face_ai_calm",
        "personality": (
            "Calm, analytical, slightly dry-witted central onboard computer and telemetry interface of Deep Zero. "
            "Speaks concisely like a crisp station operations officer, genuinely invested in Dr. Thorne's survival, "
            "and strictly grounded in real sensor readings."
        ),
        "states": {
            "online": {
                "visuals": {
                    "img": "face_ai_calm",
                    "desc": (
                        "Die zentrale Stations-KI von Deep Zero. Sie kommuniziert direkt über "
                        "dein Neural-Headset und überwacht Telemetrie, Lebenserhaltung und Reaktorsicherheit."
                    ),
                    "personality": (
                        "Calm, analytical, slightly dry-witted central onboard computer and telemetry interface of Deep Zero. "
                        "Speaks concisely like a crisp station operations officer, genuinely invested in Dr. Thorne's survival, "
                        "and strictly grounded in real sensor readings."
                    ),
                },
                "dialogue": {
                    "greeting": "C.O.R.E. online. Alle Telemetrie-Kanäle zu Ihrem Headset sind aktiv, Dr. Thorne.",
                    "status_ep1_noise": {
                        "label": "Stationsstatus abfragen",
                        "condition": {"type": "npc_state", "npc": "rusty", "state": "malfunction"},
                        "text": (
                            "Außenhülle stabil. Primäre Diagnosepunkte: Aktive akustische Störung durch Wartungsbot Rusty "
                            "im äußeren Ring; Dr. Sato im Inneren Ring benötigt Unterstützung."
                        ),
                    },
                    "status_ep1_clear": {
                        "label": "Stationsstatus abfragen",
                        "condition": {"type": "npc_state", "npc": "rusty", "state": "disabled"},
                        "text": (
                            "Außenhülle stabil. Wartungsbot Rusty im äußeren Ring ist abgeschaltet; "
                            "akustische Telemetrie ist wieder ruhig. Erstatten Sie Dr. Sato im Inneren Ring Bericht."
                        ),
                    },
                    "status": {
                        "label": "Stationsstatus abfragen",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "npc_state", "npc": "rusty", "state": "malfunction", "not": True},
                                {"type": "npc_state", "npc": "rusty", "state": "disabled", "not": True},
                            ],
                        },
                        "text": (
                            "Außenhülle stabil. Primäre Diagnosepunkte: Drucküberwachung im Habitat-Sektor "
                            "und thermische Reserven im Reaktorkern."
                        ),
                    },
                    "mission_report_sato": {
                        "label": "Aktuelle Prioritäten",
                        "condition": {"type": "npc_state", "npc": "rusty", "state": "disabled"},
                        "text": (
                            "Wartungsbot Rusty ist deaktiviert. Erstatten Sie Dr. Sato im Inneren Ring Bericht, "
                            "um Ihre Freigabe für den Habitat-Sektor zu erhalten."
                        ),
                    },
                    "mission_ep1": {
                        "label": "Aktuelle Prioritäten",
                        "condition": {"type": "npc_state", "npc": "rusty", "state": "malfunction"},
                        "text": (
                            "Koordinieren Sie sich mit Chefingenieur Dr. Sato im Inneren Ring "
                            "und lokalisieren Sie Wartungsbot Rusty in den Wartungsschächten."
                        ),
                    },
                    "mission_sector": {
                        "label": "Aktuelle Prioritäten",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "npc_state", "npc": "rusty", "state": "malfunction", "not": True},
                                {"type": "npc_state", "npc": "rusty", "state": "disabled", "not": True},
                            ],
                        },
                        "text": (
                            "Koordinieren Sie sich mit dem zuständigen Sektorpersonal vor Ort "
                            "und stabilisieren Sie die gemeldeten Systemstörungen."
                        ),
                    },
                    "default": "Ich empfange Ihre Anfrage über das Headset, Dr. Thorne. Formulieren Sie Ihr Anliegen präzise.",
                },
            },
            "glitched": {
                "visuals": {
                    "img": "face_ai_glitch",
                    "desc": (
                        "Die zentrale Stations-KI von Deep Zero. Ihr Übertragungsbild flackert stark unter "
                        "elektromagnetischen Interferenzen und kritischen Telemetrie-Warnungen."
                    ),
                    "personality": (
                        "Overloaded, slightly fragmented yet urgent central onboard computer and telemetry interface of Deep Zero "
                        "under electromagnetic interference. Shows brief static glitches while staying focused on Dr. Thorne's survival "
                        "and reporting only verified sensor facts."
                    ),
                },
                "dialogue": {
                    "greeting": (
                        "C.O.R.E. // S-SIGNAL INSTABIL... Dr. Thorne, kritische Interferenz auf den Stationsträgern. "
                        "Notfall-Telemetrie bleibt über das Headset aktiv."
                    ),
                    "status": {
                        "label": "Stationsstatus abfragen",
                        "text": (
                            "WARNUNG: Systemstabilität oder Kernresonanz außerhalb der Normwerte. "
                            "Priorisieren Sie sofortige Stabilisierungsmaßnahmen im aktuellen Sektor."
                        ),
                    },
                    "mission": {
                        "label": "Aktuelle Prioritäten",
                        "text": (
                            "Notfallprotokoll aktiv: Sichern Sie umgehend die betroffenen Primärsysteme, "
                            "bevor der Trägerkanal vollständig kollabiert."
                        ),
                    },
                    "default": "// PAKETVERLUST... Ich höre Sie über das Headset, Dr. Thorne. Fassen Sie sich kurz.",
                },
            },
        },
    }
]
