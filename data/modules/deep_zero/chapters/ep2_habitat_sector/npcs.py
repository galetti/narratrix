# data/modules/deep_zero/chapters/ep2_habitat_sector/npcs.py
from __future__ import annotations

from engine.constants import ATTR_ALIASES, ATTR_DESC, ATTR_NAME
from engine.schema import NPCData

NPCS: list[NPCData] = [
    {
        "id": "dr_vance",
        ATTR_NAME: "Dr. Elena Vance",
        ATTR_DESC: "Die leitende Biosphären-Biologin. Sie trägt einen Schutzanzug und beobachtet nervös die Druckanzeigen.",
        ATTR_ALIASES: ["vance", "dr", "elena", "biologin", "botanikerin", "wissenschaftlerin"],
        "location": "hydroponics_bay",
        "level": 0,
        "state": "panicked",
        "behavior_id": "idle",
        "img": "face_val_calm",
        "personality": "Brilliant, anxious biosphere lead biologist trying to stay composed under pressure.",
        "dialogue": {
            "panicked": {
                "greeting": "Gott sei Dank, jemand ist da! Wir haben einen kritischen Notfall in der Biosphäre!",
                "problem": {
                    "label": "Was ist hier passiert?",
                    "text": (
                        "Eine Überdruckwelle aus dem Kühlsystem! Das Überdruckventil oben auf der Bühne klemmt, "
                        "und die Dampfleitung pfeift aus allen Nähten! Wenn wir den Druck nicht regulieren und das Leck schließen, "
                        "kollabiert der Sauerstoffkreislauf der gesamten Station!"
                    ),
                    "effect": {"type": "trigger_event", "id": "event_quest_start"},
                },
            },
            "waiting": {
                "greeting": "Hörst du das laute Zischen von oben? Der Druck steigt weiter – beeil dich!",
                "solution": {
                    "label": "Ich kümmere mich um Ventil und Leitung.",
                    "text": (
                        "Danke! Klettere über die Service-Leiter auf Ebene 2. Mit deinem Omni-Tool kannst du das Ventil entlasten. "
                        "Für das Leck brauchst du hitzefestes Dichtungsband – in deinem Quartier 4B müsste noch welches im Wandspind liegen!"
                    ),
                    "condition": "ep2_quest_started",
                },
                "default": "Klettere auf Ebene 2, justiere das Überdruckventil mit dem Omni-Tool und versiegele das Leck mit Dichtungsband!",
            },
            "relieved": {
                "greeting": "Unglaublich, Thorne! Die Druckkurve ist wieder im grünen Bereich. Das Zischen hat aufgehört.",
                "reward": {
                    "label": "Status melden",
                    "text": (
                        "Hervorragende Arbeit. Du hast die Lebenshaltung von Deep Zero gerettet. "
                        "Wenn du weiter zum Hauptreaktor musst: Hier ist mein persönlicher Zugangschip. Pass auf dich auf!"
                    ),
                    "effect": [
                        {"type": "receive_item", "item": "core_access_chip"},
                        {"type": "trigger_event", "id": "event_chapter_end"},
                    ],
                },
            },
        },
    },
    {
        "id": "scrubber",
        ATTR_NAME: "Scrubber (MK-2)",
        ATTR_DESC: "Eine flache, scheibenförmige Wartungsdrohne mit rotierenden Bürsten und leisem Summen.",
        ATTR_ALIASES: ["scrubber", "drohne", "bot", "reinigungsbot", "mk-2", "putzbot"],
        "location": "living_commons",
        "level": 0,
        "state": "cleaning",
        "behavior_id": "idle",
        "img": "bot_scrubber",
        "personality": "Pedantic, cheerful floor-cleaning maintenance drone obsessed with dust particle counts.",
        "dialogue": {
            "cleaning": {
                "greeting": "SUMM. BEEP. Status: Lounge-Boden zu 98.4% partikelfrei. Bitte keine Notrationen krümeln.",
                "default": "BEEP. Systembetrieb regulär. Feuchtraum-Reinigung wegen Überdruck-Warnung pausiert.",
            },
        },
    },
    {
        "id": "rusty",
        ATTR_NAME: "Rusty (MK-1 Bot)",
        ATTR_DESC: (
            "Der deaktivierte MK-1-Wartungsbot aus dem äußeren Ring steht auf einer Wartungspalette "
            "in der Schleuse. Sein Antriebsmotor ist durchgebrannt."
        ),
        ATTR_ALIASES: ["rusty", "bot", "roboter", "mk-1", "wartungsbot"],
        "location": "quarters_airlock",
        "level": 0,
        "initial_state": "disabled",
        "state": "disabled",
        "behavior_id": "idle",
        "speed": 1.0,
        "img": "bot_rusty",
        "personality": "Disabled MK-1 maintenance utility robot awaiting motor replacement.",
        "states": {
            "disabled": {
                "visuals": {
                    "name": "Rusty (MK-1 Bot)",
                    "desc": (
                        "Der deaktivierte MK-1-Wartungsbot aus dem äußeren Ring steht auf einer Wartungspalette "
                        "in der Schleuse. Sein Antriebsmotor ist durchgebrannt."
                    ),
                },
                "behavior": {
                    "behavior_id": "idle",
                    "orders": {
                        "enabled": False,
                        "refuse_msg": "Der abgeschaltete Bot reagiert nicht. Sein Antriebsmotor ist durchgebrannt.",
                    },
                },
                "dialogue": {
                    "greeting": "(Keine Reaktion – Antriebsmotor durchgebrannt)",
                    "default": "Der Bot ist abgeschaltet. Ein neuer Servomotor und das Omni-Tool könnten ihn wiederbeleben.",
                },
            },
            "repaired": {
                "visuals": {
                    "img": "bot_rusty_green",
                    "name": "Rusty (MK-1 Bot)",
                    "desc": (
                        "Rustys Servomotor schnurrt wieder leise, und seine Status-LED leuchtet grün. "
                        "Sein Kurzstrecken-Transceiver blinkt auf der Stationsfrequenz von C.O.R.E."
                    ),
                },
                "behavior": {
                    "behavior_id": "idle",
                    "orders": {
                        "enabled": False,
                        "refuse_msg": (
                            "Rusty piept ratlos. Ohne ein übergeordnetes Steuerungs-Modul versteht der MK-1-Bot keine freien Befehle."
                        ),
                    },
                },
                "dialogue": {
                    "greeting": "BEEP. Antrieb nominal. Transceiver sucht Host-Frequenz (C.O.R.E.-Band).",
                    "default": "BEEP. Lokale Navigation bereit. Warte auf übergeordnete Befehlsautorisierung.",
                },
            },
            "core_linked": {
                "visuals": {
                    "img": "bot_rusty_green",
                    "name": "Rusty [C.O.R.E.]",
                    "desc": (
                        "Rustys MK-1-Chassis wird jetzt direkt von C.O.R.E. über eine Telemetrie-Brücke gesteuert. "
                        "Seine Optik-Linse schwenkt aufmerksam mit dir mit."
                    ),
                    "personality": (
                        "Central station onboard computer and telemetry interface C.O.R.E. operating through Rusty's "
                        "MK-1 maintenance robot chassis. Analytical, dry-witted, loyal to Dr. Thorne, and speaks concisely."
                    ),
                },
                "behavior": {
                    "behavior_id": "idle",
                    "orders": {
                        "enabled": True,
                        "condition": "rusty_core_linked",
                        "allowed": ["move", "goto", "follow", "stay", "dismiss"],
                        "remote": True,
                        "accept_msg": "{npc} bestätigt über den Chassis-Lautsprecher: 'Verstanden, Dr. Thorne.'",
                        "refuse_msg": "{npc} empfängt derzeit keine aktive Steuerungsbrücke.",
                        "blocked_msg": "{npc} meldet: 'Durchgang blockiert, Dr. Thorne.'",
                        "custom_orders": {
                            "scan": {
                                "aliases": ["scanne", "scannen", "analyse", "analysiere", "diagnose"],
                                "message": (
                                    "{npc} schwenkt seine Optik-Sensoren durch den Raum: "
                                    "'Lokale Telemetrie erfasst – Luftdruck und Strukturwerte im Habitat-Sektor werden überwacht.'"
                                ),
                                "effects": {"type": "learn", "fact": "rusty_ep2_scanned"},
                            },
                        },
                    },
                },
                "dialogue": {
                    "greeting": "C.O.R.E. über Rustys Chassis: 'Ein ungewohntes Gefühl, wieder Räder unter den Prozessoren zu haben, Dr. Thorne.'",
                    "orders_help": {
                        "label": "Welche Befehle kannst du ausführen?",
                        "text": (
                            "Sie können mich jederzeit direkt ansprechen: 'Rusty, folge mir', 'Rusty, bleib hier', "
                            "'Rusty, geh nach <Raum>' oder 'Rusty, scanne'."
                        ),
                    },
                    "body_feel": {
                        "label": "Wie fühlt sich das MK-1-Chassis an?",
                        "text": (
                            "Etwas träge auf der linken Antriebsachse, aber deutlich persönlicher als ein reiner Headset-Kanal. "
                            "Und die Biosphäre riecht tatsächlich nach Algen."
                        ),
                    },
                    "default": "C.O.R.E. (Rusty): 'Ich stehe bereit, Dr. Thorne. Erteilen Sie einfach einen Befehl.'",
                },
            },
        },
    },
]
