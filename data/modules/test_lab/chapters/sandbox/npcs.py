# data/modules/test_lab/chapters/sandbox/npcs.py
from __future__ import annotations

from engine.constants import ATTR_ALIASES, ATTR_DESC, ATTR_NAME
from engine.schema import NPCData

NPCS: list[NPCData] = [
    {
        "id": "runner_bot",
        ATTR_NAME: "Läufer-Bot",
        ATTR_DESC: "Ein kleiner Sicherheitsroboter auf Rädern mit blinkenden akustischen Sensoren.",
        ATTR_ALIASES: ["bot", "roboter", "läufer", "läufer-bot", "wache"],
        "location": "upper_deck",
        "img": "face_runner_bot",
        "state": "idle",
        "behavior_id": "guard",
        "speed": 2.0,
        "waypoints": ["upper_deck", "central_hub", "lower_deck", "central_hub"],
        "waypoint_index": 0,
        "orders": {
            "condition": {
                "type": "all",
                "conditions": [
                    {"type": "npc_state", "npc": "runner_bot", "state": "idle"},
                    {"type": "knowledge", "value": "axiom_paid_hint"},
                ],
            },
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "accept_msg": "{npc} bestätigt deinen Befehl und passt seine Route an.",
            "refuse_msg": "{npc} verweigert den Befehl – zunächst muss die Diagnosefreigabe über Axiom vorliegen.",
        },
        "dialogue": {
            "idle": {
                "greeting": "Beep boop. Sicherheitspatrouille aktiv.",
                "lauf": {
                    "label": "Geh zur Testkammer!",
                    "text": "Verstanden. Ändere Route zur Testkammer.",
                    "effect": {
                        "type": "move_npc",
                        "npc": "runner_bot",
                        "target": "test_chamber",
                    },
                },
                "status": {
                    "label": "Statusbericht",
                    "text": (
                        "Systeme nominal. Akustische Sensoren aktiv. "
                        "Bei Maschinenlärm im Unterdeck untersuche ich sofort die Quelle."
                    ),
                },
            }
        },
    },
    {
        "id": "shy_drone",
        ATTR_NAME: "Scheue Wartungsdrohne",
        ATTR_DESC: "Eine schwebende Diagnose-Drohne mit flackerndem Akku. Sie weicht hektisch zurück, wenn du ihr zu nahe kommst.",
        ATTR_ALIASES: ["drohne", "wartungsdrohne", "diagnose-drohne", "scheue"],
        "location": "upper_deck",
        "img": "face_shy_drone",
        "state": "skittish",
        "behavior_id": "fearful",
        "speed": 1.0,
        "states": {
            "skittish": {
                "visuals": {
                    "desc": "Eine schwebende Diagnose-Drohne mit fast leerem Akku. Sie zittert nervös.",
                },
                "behavior": {"behavior_id": "fearful"},
                "dialogue": {
                    "greeting": "Fiep! (Die Drohne weicht scheu zurück. Ihre Akku-Anzeige blinkt rot.)",
                    "calm": {
                        "label": "Beruhige dich, kleine Drohne.",
                        "text": "Bzzz... Niedrige Spannung... Brauche Energiezelle...",
                    },
                    "feed_cell": {
                        "hidden": True,
                        "condition": "received_energy_cell",
                        "text": (
                            "Zirr-Piep! (Die Drohne absorbiert die Energiezelle und projiziert "
                            "einen Kalibrierungscode an die Wand: 'Tresor-Waage: 1.50 kg Eichgewicht + "
                            "1.00 kg blauer Schlüssel = 2.50 kg. Resonanz-Frequenz übertragen!')"
                        ),
                        "effect": [
                            {"type": "learn", "fact": "knows_resonance_tuning"},
                            {"type": "set_npc_state", "npc": "shy_drone", "value": "friendly"},
                            {
                                "type": "quest_update",
                                "quest_update": {"id": "core_calibration", "stage": 2},
                            },
                        ],
                    },
                },
            },
            "friendly": {
                "visuals": {
                    "desc": "Die Wartungsdrohne summt zufrieden mit voll aufgeladenem Kern.",
                },
                "behavior": {"behavior_id": "idle"},
                "dialogue": {
                    "greeting": "Piep-Summ! (Die Drohne schwebt zutraulich neben dir.)",
                    "tip": {
                        "label": "Hast du noch einen Hinweis zum Resonanz-Kern?",
                        "text": (
                            "Projektion: 'Nach Öffnung des Tresors muss der beschädigte Resonanz-Kern "
                            "erst mit einem Werkzeug repariert werden, bevor er ins Zentral-Terminal passt.'"
                        ),
                    },
                },
            },
        },
    },
    {
        "id": "saboteur_vance",
        ATTR_NAME: "Chefingenieur Vance",
        ATTR_DESC: "Ein hagerer Ingenieur mit düsterem Blick und nervösen Fingerbewegungen.",
        ATTR_ALIASES: ["vance", "ingenieur", "chefingenieur"],
        "location": "soundproof_office",
        "img": "face_saboteur_vance",
        "state": "plotting",
        "behavior_id": "idle",
        "dialogue": {
            "plotting": {
                "greeting": "Was tust du hier?! Verschwinde sofort, das ist eine geheime Besprechung!",
            }
        },
    },
    {
        "id": "collaborator_ray",
        ATTR_NAME: "Techniker Ray",
        ATTR_DESC: "Ein untersetzter Techniker, der hastig Schaltpläne in einem Terminal überblendet.",
        ATTR_ALIASES: ["ray", "techniker"],
        "location": "soundproof_office",
        "img": "face_collaborator_ray",
        "state": "plotting",
        "behavior_id": "idle",
        "dialogue": {
            "plotting": {
                "greeting": "Wir sind hier beschäftigt. Geh zurück in den Hub!",
            }
        },
    },
    {
        "id": "evaluator_droid",
        ATTR_NAME: "Prüf-Droide Axiom",
        ATTR_DESC: "Ein goldglänzender Protokolldroide mit blauer Holo-Projektion. Er koordiniert die Testabläufe.",
        ATTR_ALIASES: ["axiom", "prüf-droide", "droide", "prüfdroide"],
        "location": "dialogue_lab",
        "img": "face_evaluator_droid",
        "state": "ready",
        "behavior_id": "routine",
        "schedule": [
            {
                "id": "axiom_lab_patrol",
                "rooms": {"dialogue_lab": 70, "central_hub": 30},
                "stay_minutes": 10,
            }
        ],
        "overrides": [
            {
                "id": "axiom_celebrate",
                "condition": {"type": "knowledge", "value": "lab_stabilized"},
                "target": "central_hub",
                "priority": 100,
            }
        ],
        "orders": {
            "enabled": True,
            "remote": True,
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "accept_msg": "{npc} nickt zustimmend und bestätigt die Anweisung.",
            "custom_orders": {
                "report": {
                    "aliases": ["bericht", "protokoll", "melden"],
                    "message": "{npc} übermittelt eine vollständige Diagnose-Zusammenfassung.",
                    "effects": {"type": "learn", "fact": "axiom_reported"},
                }
            },
        },
        "dialogue": {
            "ready": {
                "greeting": "Sei gegrüßt! Ich bin Axiom. Willkommen im Gesprächslabor des Narratrix-Testgeländes.",
                "sectors": {
                    "label": "Welche Testsektoren gibt es?",
                    "text": (
                        "Im Norden: Physik & Wiegerätsel. "
                        "Im Süden: Schwerelosigkeit, Zerstörung & Außenplattform. "
                        "Im Westen: Akustikdämpfung & Schallisolierung. "
                        "Oben: Klettern & Drohnen-KI. "
                        "Unten: Lärmsimulation & Werkbank."
                    ),
                },
                "buy_hint": {
                    "label": "Diagnose-Freigabe anfordern (10 Credits)",
                    "transaction": "buy_diagnostic_hint",
                    "text": (
                        "Freigabe erteilt! Der Läufer-Bot akzeptiert ab sofort deine direkten Befehle. "
                        "Tipp: Im Süden findest du das Brecheisen, die Gravitationskonsole und die Außenplattform."
                    ),
                },
                "secret_omega": {
                    "hidden": True,
                    "keywords": ["omega", "geheimcode"],
                    "text": "Stichwort 'omega' erkannt! Der versteckte Dialogkanal funktioniert einwandfrei.",
                    "effects": [{"type": "learn", "fact": "omega_unlocked"}],
                },
                "tree_status": {
                    "label": "Status des Diagnose-Ereignisbaums abfragen",
                    "condition": {
                        "type": "tree_state",
                        "tree": "sandbox_diagnostic_tree",
                        "status": "completed",
                    },
                    "text": "Der Diagnose-Ereignisbaum hat ein Terminal-Outcome erreicht!",
                },
                "sabotage_report": {
                    "label": "Ich habe geheime Sabotagepläne aufgedeckt!",
                    "condition": "sabotage_plan_uncovered",
                    "text": (
                        "Exzellent beobachtet! Du hast demonstriert, wie die Akustik-Physik "
                        "zur Informationsbeschaffung eingesetzt werden kann. Testprotokoll bestätigt!"
                    ),
                },
            }
        },
    },
]
