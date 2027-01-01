# data/modules/deep_zero/chapters/ep0_arrival/npcs.py
from __future__ import annotations

from engine.constants import ATTR_ALIASES, ATTR_DESC, ATTR_NAME
from engine.schema import NPCData

NPCS: list[NPCData] = [
    {
        "id": "sato",
        ATTR_NAME: "Dr. Sato",
        ATTR_DESC: "Chefingenieur Dr. Sato steht mit einer Kaffeetasse am Schott und wirkt heute ausnahmsweise entspannt.",
        ATTR_ALIASES: ["sato", "dr", "doktor", "chefingenieur", "ingenieur"],
        "location": "hangar_bay_4",
        "level": 0,
        "initial_state": "arrival",
        "state": "arrival",
        "behavior_id": "idle",
        "img": "face_aris_calm",
        "personality": "Warm, pragmatic chief engineer welcoming Dr. Thorne on a calm routine shift.",
        "states": {
            "arrival": {
                "visuals": {
                    "desc": "Chefingenieur Dr. Sato steht mit einer Kaffeetasse am Schott und wirkt heute ausnahmsweise entspannt.",
                },
                "dialogue": {
                    "greeting": "Willkommen an Bord von Deep Zero, Dr. Thorne! Gut, dass der Flug mit der 'Charon' ruhig war.",
                    "welcome": {
                        "label": "Schicht und Einweisung besprechen",
                        "condition": {"type": "knowledge", "value": "ep0_met_sato", "not": True},
                        "text": (
                            "Nehmen Sie sich heute Zeit zum Ankommen. Hier ist Ihr Stations-Datapad. "
                            "Schauen Sie im Kalibrierungslabor im Osten bei Dr. Vance vorbei – dort steht der tägliche "
                            "Waagen-Abgleich an. Und holen Sie sich unbedingt einen Kaffee bei Mira in der Kantine im Süden!"
                        ),
                        "effects": [
                            {"type": "receive_item", "item": "station_datapad"},
                            {"type": "trigger_event", "id": "event_ep0_met_sato"},
                        ],
                    },
                    "default": "Gehen Sie durch den Knotenpunkt im Osten – Dr. Vance und Mira freuen sich schon auf Sie.",
                },
            },
            "cantina_evening": {
                "visuals": {
                    "desc": "Dr. Sato lehnt entspannt am Kantinentisch und genießt den ruhigen Feierabend.",
                },
                "dialogue": {
                    "greeting": "Saubere Arbeit im Labor am ersten Tag, Thorne!",
                    "evening_chat": {
                        "label": "Über Deep Zero plaudern",
                        "text": (
                            "Genießen Sie die Stille, solange der Kern so ruhig schnurrt. Morgen früh treffen wir uns "
                            "in der Kern-Galerie für die Basis-Messung. Ruhen Sie sich vorher in Quartier 4B aus."
                        ),
                    },
                    "default": "Melden Sie sich einfach mit dem Datapad an Ihrer Schlafkoje ab, wenn Sie bereit für Tag 2 sind.",
                },
            },
            "core_day2": {
                "visuals": {
                    "desc": "Dr. Sato steht vor der Messkonsole in der Kern-Galerie und beobachtet die ruhige Kurve.",
                },
                "dialogue": {
                    "greeting": "Guten Morgen, Thorne! Gut geschlafen?",
                    "core_routine": {
                        "label": "Basis-Scan besprechen",
                        "text": (
                            "Koppeln Sie Ihr Stations-Datapad einfach mit der Messkonsole hier vor dem Fenster, "
                            "damit wir die Referenzwerte für heute im Logbuch haben."
                        ),
                    },
                    "default": "Nutzen Sie Ihr Datapad an der Messkonsole – das dauert nur einen Moment.",
                },
            },
            "anomaly_report": {
                "visuals": {
                    "img": "face_aris_alert",
                    "desc": "Dr. Sato runzelt nachdenklich die Stirn, als er deine akustische Messung hört.",
                },
                "dialogue": {
                    "greeting": "Sie haben etwas am äußeren Wartungsschott gehört, Thorne?",
                    "report_noise": {
                        "label": "Verdächtiges Geräusch melden",
                        "text": (
                            "Ein metallisches Schaben hinter dem Schott... Das klingt ganz nach unserem Wartungsbot Rusty, "
                            "der heute Morgen in die äußeren Schächte gerollt ist. Machen wir uns auf den Weg zur "
                            "Inspektion – das riecht nach unserem ersten echten Einsatz!"
                        ),
                        "effects": [
                            {"type": "trigger_event", "id": "event_ep0_complete"},
                        ],
                    },
                    "default": "Berichten Sie mir, was Sie am Wartungsschott gehört haben.",
                },
            },
        },
    },
    {
        "id": "dr_vance",
        ATTR_NAME: "Dr. Elena Vance",
        ATTR_DESC: "Dr. Elena Vance prüft konzentriert eine Reihe sauber polierter Messzylinder.",
        ATTR_ALIASES: ["vance", "elena", "dr", "biologin", "forscherin"],
        "location": "precision_lab",
        "level": 0,
        "initial_state": "lab_day1",
        "state": "lab_day1",
        "behavior_id": "idle",
        "img": "face_val_calm",
        "personality": "Focused, friendly biosphere lead scientist explaining calibration calmly.",
        "states": {
            "lab_day1": {
                "visuals": {
                    "desc": "Dr. Elena Vance prüft konzentriert eine Reihe sauber polierter Messzylinder.",
                },
                "dialogue": {
                    "greeting": "Hallo Dr. Thorne! Schön, ein neues Gesicht im Labor zu sehen.",
                    "calibration": {
                        "label": "Nach der Labor-Aufgabe fragen",
                        "text": (
                            "Eine ganz ruhige Einstiegsübung: Unsere Präzisionswaage braucht für den Tagesabgleich "
                            "exakt 2.00 kg Referenzmasse. Auf dem Probenregal liegen geeichte Gewichte – legen Sie "
                            "einfach eine passende Kombination auf die Waage. Und nehmen Sie ruhig das Akustik-Stethoskop "
                            "vom Regal mit, das gehört zu Ihrer Ausrüstung."
                        ),
                    },
                    "default": "Exakt 2.00 kg auf die Präzisionswaage legen – danach sehen wir uns in der Kantine!",
                },
            },
            "cantina_evening": {
                "visuals": {
                    "desc": "Dr. Vance rührt entspannt in ihrem Becher und plaudert mit Mira.",
                },
                "dialogue": {
                    "greeting": "Feierabend in der Kantine – die Algenkulturen in der Biosphäre wachsen prächtig.",
                    "biosphere_talk": {
                        "label": "Über die Biosphäre sprechen",
                        "text": (
                            "Noch läuft alles im grünen Bereich, auch wenn die Leitungen im Habitat-Sektor manchmal "
                            "etwas launisch sind. Schön, dass jetzt ein Akustik-Experte an Bord ist!"
                        ),
                    },
                    "default": "Gönnen Sie sich noch einen ruhigen Moment und ruhen Sie sich später in Quartier 4B aus.",
                },
            },
        },
    },
    {
        "id": "mira",
        ATTR_NAME: "Mira Kowalski",
        ATTR_DESC: "Die Stations-Quartiermeisterin hantiert gut gelaunt hinter der Espressomaschine.",
        ATTR_ALIASES: ["mira", "kowalski", "köchin", "quartiermeisterin", "kantine"],
        "location": "cantina_mess",
        "level": 0,
        "initial_state": "day1",
        "state": "day1",
        "behavior_id": "idle",
        "img": "face_mira_warm",
        "personality": "Warm, observant station quartermaster who knows everyone's habits.",
        "states": {
            "day1": {
                "dialogue": {
                    "greeting": "Hey, der Neue! Ich bin Mira. Kaffee geht heute aufs Haus – willkommen auf Deep Zero!",
                    "crew_gossip": {
                        "label": "Nach der Crew fragen",
                        "text": (
                            "Sato lebt quasi von meinem Espresso, Elena Vance verbringt mehr Zeit mit ihren Algen als "
                            "mit Menschen, und unser kleiner MK-1-Bot Rusty summt meistens fröhlich durch den Knotenpunkt."
                        ),
                    },
                    "default": "Schau dich ruhig um! Ein Kaffeebecher steht auf dem Tisch, und südlich liegt dein Quartier.",
                },
            },
            "day2": {
                "dialogue": {
                    "greeting": "Morgen, Thorne! Neuer Tag, frischer Kaffee.",
                    "morning_update": {
                        "label": "Was gibt es Neues?",
                        "text": (
                            "Dr. Sato ist schon früh nach Norden in die Kern-Galerie gegangen. Und Rusty hat heute Morgen "
                            "seine Runde durch den äußeren Wartungsring gestartet – war heute ungewöhnlich klapperig unterwegs."
                        ),
                    },
                    "default": "Dr. Sato wartet oben in der Kern-Galerie auf dich!",
                },
            },
        },
    },
    {
        "id": "rusty",
        ATTR_NAME: "Rusty (MK-1 Bot)",
        ATTR_DESC: "Der kleine kastenförmige Wartungsbot summt zufrieden vor sich hin. Seine Status-LED leuchtet grün.",
        ATTR_ALIASES: ["rusty", "bot", "roboter", "mk-1", "wartungsbot"],
        "location": "central_hub",
        "level": 0,
        "initial_state": "healthy",
        "state": "healthy",
        "behavior_id": "idle",
        "img": "bot_rusty_green",
        "personality": "Cheerful, diligent MK-1 maintenance robot on routine station rounds.",
        "states": {
            "healthy": {
                "dialogue": {
                    "greeting": "BEEP-BOOP! Willkommen auf Deep Zero, Dr. Thorne! Alle Korridore sauber und nominal.",
                    "default": "SUMM. Routinekontrolle des inneren Rings abgeschlossen.",
                },
            },
        },
    },
]
