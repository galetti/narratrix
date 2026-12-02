# data/modules/deep_zero/chapters/ep3_reactor_core/npcs.py
from __future__ import annotations

from engine.constants import ATTR_ALIASES, ATTR_DESC, ATTR_NAME, LOC_VOID
from engine.schema import NPCData

NPCS: list[NPCData] = [
    {
        "id": "sato",
        ATTR_NAME: "Dr. Sato",
        ATTR_DESC: "Chefingenieur Sato steht vor den Reaktor-Monitoren im Leitstand. Seine Stirn liegt in tiefen Sorgenfalten.",
        ATTR_ALIASES: ["sato", "dr", "doktor", "chefingenieur", "ingenieur"],
        "location": "control_room",
        "level": 0,
        "state": "urgent",
        "behavior_id": "idle",
        "img": "face_aris_alert",
        "personality": "Focused, urgent chief engineer fighting against time to save the dark-matter reactor.",
        "dialogue": {
            "urgent": {
                "greeting": "Thorne! Zum Glück bist du hier! Die thermische Resonanz des Kerns gerät außer Kontrolle!",
                "problem": {
                    "label": "Wie ist die Lage?",
                    "text": (
                        "Die Temperatur im Dunkle-Materie-Kern steigt exponentiell! Wir müssen den Notkühlkanister "
                        "aus dem Kryo-Lager holen und oben auf Ebene 2 an den Injektor-Verteiler anschließen. "
                        "Nimm unbedingt die Isolierhandschuhe aus dem Wandfach hier! Danach müssen wir das Magnetfeld "
                        "über die Steuerkonsole kalibrieren!"
                    ),
                    "effect": {"type": "trigger_event", "id": "event_quest_start"},
                },
            },
            "waiting": {
                "greeting": "Die Reaktortemperatur ist immer noch im roten Bereich! Bring den Kühlkanister mit den Isolierhandschuhen auf Ebene 2!",
                "solution": {
                    "label": "Ich starte die Notkühlung.",
                    "text": (
                        "Beeil dich! Hol die Isolierhandschuhe aus dem Wandfach und den Kryo-Kühlkanister aus dem Kühllager im Norden. "
                        "Klettere in der Reaktorkammer die Leiter auf Ebene 2 hoch und kuppele ihn an den Verteiler an. "
                        "Danach stimmst du hier die Steuerkonsole mit deinem Omni-Tool ab!"
                    ),
                    "condition": "ep3_quest_started",
                },
                "default": "Isolierhandschuhe aus dem Wandfach, Kühlkanister aus dem Lager holen, in die Reaktorkammer gehen, auf Ebene 2 klettern und einkoppeln!",
            },
            "celebrating": {
                "greeting": "Unglaublich, Thorne! Die Temperatur fällt rapide und das Magnetfeld steht felsenfest!",
                "reward": {
                    "label": "Einsatz beenden",
                    "text": (
                        "Du hast nicht nur den Reaktor gerettet, sondern die gesamte Station und die Besatzung. "
                        "Im Namen der gesamten Crew: Danke! Hiermit überreiche ich dir den Generalschlüssel von Deep Zero."
                    ),
                    "effect": [
                        {"type": "receive_item", "item": "master_station_key"},
                        {"type": "trigger_event", "id": "event_station_saved"},
                    ],
                },
            },
        },
    },
    {
        "id": "aegis",
        ATTR_NAME: "Aegis (MK-3)",
        ATTR_DESC: "Ein schwer gepanzerter Sicherheits- und Gefahrengut-Droide mit gelben Warnsignalen.",
        ATTR_ALIASES: ["aegis", "drohne", "bot", "mk-3", "sicherheitsdrohne", "schutzbot"],
        "location": "reactor_bridge",
        "level": 0,
        "state": "alert",
        "behavior_id": "idle",
        "personality": "Stoic, protocol-driven armored hazard-containment droid guarding reactor access.",
        "dialogue": {
            "alert": {
                "greeting": "BEEP. WARNUNG: Reaktor-Containment aktiv. Autorisierungschip von Dr. Vance bestätigt. Zutritt gewährt.",
                "default": "BEEP. Halten Sie Sicherheitsabstand zu Plasma-Entladungen. Schutzprotokoll 7 aktiv.",
            },
        },
    },
    {
        "id": "rusty",
        ATTR_NAME: "Rusty (MK-1 Bot)",
        ATTR_DESC: (
            "Der reparierte MK-1-Wartungsbot aus dem Habitat-Sektor. Seine Status-LED leuchtet grün."
        ),
        ATTR_ALIASES: ["rusty", "bot", "roboter", "mk-1", "wartungsbot"],
        "location": LOC_VOID,
        "level": 0,
        "initial_state": "repaired",
        "state": "repaired",
        "behavior_id": "idle",
        "speed": 1.0,
        "img": "bot_rusty_green",
        "personality": "Repaired MK-1 maintenance utility robot synced to C.O.R.E. frequency.",
        "states": {
            "repaired": {
                "visuals": {
                    "name": "Rusty (MK-1 Bot)",
                    "desc": (
                        "Der reparierte MK-1-Wartungsbot ist dir durch die Reaktorschleuse gefolgt. "
                        "Sein Transceiver blinkt auf der Stationsfrequenz von C.O.R.E."
                    ),
                },
                "behavior": {
                    "behavior_id": "idle",
                    "orders": {
                        "enabled": False,
                        "refuse_msg": (
                            "Rusty piept ratlos. Ohne eine aktive Telemetrie-Brücke zu C.O.R.E. versteht er keine freien Befehle."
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
                    "name": "Rusty [C.O.R.E.]",
                    "desc": (
                        "Rustys MK-1-Chassis wird von C.O.R.E. ferngesteuert. Wegen der Reaktor-Interferenzen "
                        "flackert seine grüne Status-LED leicht."
                    ),
                    "personality": (
                        "Central station onboard computer and telemetry interface C.O.R.E. operating through Rusty's "
                        "MK-1 chassis under mild reactor interference. Analytical, dry-witted, and loyal to Dr. Thorne."
                    ),
                },
                "behavior": {
                    "behavior_id": "idle",
                    "orders": {
                        "enabled": True,
                        "condition": "rusty_core_linked",
                        "allowed": ["move", "goto", "follow", "stay", "dismiss"],
                        "remote": True,
                        "accept_msg": "{npc} bestätigt trotz leichtem Rauschen: 'Verstanden, Dr. Thorne.'",
                        "refuse_msg": "{npc} empfängt derzeit keine aktive Steuerungsbrücke.",
                        "blocked_msg": "{npc} meldet: 'Durchgang blockiert, Dr. Thorne.'",
                        "custom_orders": {
                            "scan": {
                                "aliases": ["scanne", "scannen", "analyse", "analysiere", "diagnose"],
                                "message": (
                                    "{npc} scannt die Umgebung unter leichten EM-Störungen: "
                                    "'Hohe Resonanzwerte im Reaktor-Sektor. Mit einer lokalen NPU-Platine könnte ich präziser analysieren.'"
                                ),
                                "effects": {"type": "learn", "fact": "rusty_ep3_scanned"},
                            },
                        },
                    },
                },
                "dialogue": {
                    "greeting": "C.O.R.E. (Rusty): '// Leichte EM-Interferenz im Reaktor-Sektor, aber ich bin an Ihrer Seite, Dr. Thorne.'",
                    "npu_hint": {
                        "label": "Wie können wir die Interferenzen umgehen?",
                        "text": (
                            "Im Wandfach des Reaktor-Leitstands müsste eine hochintegrierte NPU-Platine liegen. "
                            "Mit Ihrem Omni-Tool könnten Sie sie direkt in mein Chassis einsetzen."
                        ),
                    },
                    "default": "C.O.R.E. (Rusty): 'Ich halte die Verbindung, Dr. Thorne. Erteilen Sie jederzeit Befehle.'",
                },
            },
            "core_npu": {
                "visuals": {
                    "img": "bot_rusty_npu",
                    "name": "Rusty [C.O.R.E. NPU]",
                    "desc": (
                        "Dank der eingesetzten NPU-Platine leuchtet Rustys Status-LED in klarem Blau. "
                        "C.O.R.E. läuft lokal und völlig immun gegen die EM-Interferenzen des Reaktors."
                    ),
                    "personality": (
                        "Central station onboard computer and telemetry interface C.O.R.E. running locally on an upgraded "
                        "NPU board inside Rusty's MK-1 chassis. Razor-sharp, interference-free, dry-witted, and loyal to Dr. Thorne."
                    ),
                },
                "behavior": {
                    "behavior_id": "idle",
                    "orders": {
                        "enabled": True,
                        "condition": "rusty_core_linked",
                        "allowed": ["move", "goto", "follow", "stay", "dismiss"],
                        "remote": True,
                        "accept_msg": "{npc} bestätigt glasklar: 'Sofort, Dr. Thorne.'",
                        "refuse_msg": "{npc} empfängt derzeit keine aktive Steuerungsbrücke.",
                        "blocked_msg": "{npc} meldet: 'Durchgang blockiert, Dr. Thorne.'",
                        "custom_orders": {
                            "scan": {
                                "aliases": ["scanne", "scannen", "analyse", "analysiere", "diagnose"],
                                "message": (
                                    "{npc} führt einen blitzschnellen NPU-Tiefenscan durch: "
                                    "'Dunkle-Materie-Resonanz exakt kartiert – lokale Inferenz arbeitet zu 100 Prozent störungsfrei.'"
                                ),
                                "effects": {"type": "learn", "fact": "rusty_ep3_npu_scanned"},
                            },
                        },
                    },
                },
                "dialogue": {
                    "greeting": (
                        "C.O.R.E. (Rusty NPU): 'Lokale NPU-Inferenz aktiv, Dr. Thorne. Keine Paketverluste, volle Rechenleistung!'"
                    ),
                    "reactor_advice": {
                        "label": "Reaktor-Taktik abfragen",
                        "text": (
                            "Isolierhandschuhe aus dem Wandfach, Kryo-Kühlkanister aus dem Kühllager auf Ebene 2 "
                            "am Verteiler anschließen und danach das Magnetfeld an der Steuerkonsole mit dem Omni-Tool kalibrieren."
                        ),
                    },
                    "orders_help": {
                        "label": "Befehlsübersicht",
                        "text": (
                            "Alle Befehle stehen störungsfrei bereit: 'Rusty, folge mir', 'Rusty, bleib hier', "
                            "'Rusty, geh nach <Raum>' und 'Rusty, scanne'."
                        ),
                    },
                    "default": "C.O.R.E. (Rusty NPU): 'Alle lokalen Neural-Kerne nominal. Was ist unser nächster Schritt, Dr. Thorne?'",
                },
            },
        },
    },
]
