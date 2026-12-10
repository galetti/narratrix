from __future__ import annotations

from engine.schema import NPCData

NPCS: list[NPCData] = [
    {
        "id": "maguy",
        "name": "Maguy",
        "img": "face_maguy",
        "aliases": ["maguy", "wirtin", "chefin"],
        "desc": "Die fromme, resolut auftretende Besitzerin des Gästehauses auf Maupiti.",
        "location": "saloon",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Maguy, the pious, protective innkeeper on Maupiti Island. "
            "You last saw Marie's tea cup moved and worry about the staged break-in."
        ),
        "schedule": [
            {
                "id": "ep1_maguy_saloon",
                "rooms": {"saloon": 60, "kitchen": 40},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": (
                    "Guten Morgen, Monsieur Lange. Kapitän Bob hat mir erzählt, dass ein Privatdetektiv "
                    "an Bord der Brisban ist. Bitte – ich brauche Ihre Hilfe."
                ),
                "default": "Ich bete für Marie, aber diese ganze Geschichte macht mir Angst.",
                "briefing": {
                    "label": "Was ist hier geschehen – und wer ist Marie?",
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed", "not": True},
                    "text": (
                        "Marie ist eine junge Frau, die seit Wochen bei mir wohnt. Gestern Abend war sie "
                        "plötzlich spurlos verschwunden – ihr Fenster ist zersplittert! Und seit heute Morgen "
                        "dringt aus Anitas Zimmer immer wieder seltsames Flüstern. "
                        "Ich habe Maries Zimmer für Sie aufgeschlossen – bitte sehen Sie sich dort genau um!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_maguy_briefed"},
                },
                "tea": {
                    "label": "Nach Maries Tee fragen",
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                    "text": (
                        "Ich habe ihr den Tee gemacht, musste aber kurz in die Küche. "
                        "Als ich zurückkam, war die Tasse verschoben – jemand muss etwas hineingetan haben!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_maguy_tea_story"},
                },
                "lucie": {
                    "label": "Nach dem verschlossenen Zimmer fragen",
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                    "text": "Das war Lucies Zimmer. Sie ist vor einigen Tagen abgereist, seitdem halte ich es verschlossen.",
                    "effect": {"type": "learn", "fact": "ep1_knows_lucie_left"},
                },
                "report_ep1": {
                    "label": "Maguy von Roys Einbruch und dem Piratenbuch berichten",
                    "condition": {"type": "knowledge", "value": "ep1_found_pirates_book"},
                    "text": (
                        "Mein Gott – Roy hat den Bücherschrank zerschlagen?! "
                        "Dann ist Marie in größerer Gefahr, als wir dachten. Ruhen Sie sich nicht aus, die Nacht bricht herein!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_reported_to_maguy"},
                },
            }
        },
    },
    {
        "id": "sue",
        "name": "Sue",
        "img": "face_sue",
        "aliases": ["sue"],
        "desc": "Eine junge Bewohnerin bei Maguy mit einem nervösen, fast überdrehten Lachen.",
        "location": "in_front_of_maguys",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Sue, a lively young woman staying at Maguy's house. "
            "You noticed Bob and Marie having a heated argument yesterday."
        ),
        "schedule": [
            {
                "id": "ep1_sue_routine",
                "rooms": {"in_front_of_maguys": 50, "saloon": 50},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Oh, Sie sind Monsieur Lange von der Brisban, richtig? Alle im Haus sind völlig aus dem Häuschen wegen Marie!",
                "default": "Hier auf Maupiti redet jeder über jeden, aber niemand sagt die Wahrheit.",
                "marie_yesterday": {
                    "label": "Was ist gestern zwischen Bob und Marie passiert?",
                    "text": (
                        "Bob und Marie hatten gestern einen heftigen Streit! "
                        "Er konnte es nicht ertragen, wie andere Männer sie ansahen."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_sue_bob_argument"},
                },
            }
        },
    },
    {
        "id": "bob",
        "name": "Bob",
        "img": "face_bob",
        "aliases": ["bob", "kapitaen bob", "kapitän bob"],
        "desc": "Kapitän der Jacht Brisban und Maries Geliebter. Er wirkt aufgewühlt und angespannt.",
        "location": "pier",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Bob, captain of the yacht Brisban. You initially deny arguing with Marie, "
            "but when confronted with Sue's testimony you admit it and offer to help."
        ),
        "orders": {
            "enabled": True,
            "condition": {"type": "knowledge", "value": "ep1_bob_contradicted"},
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "accept_msg": "{npc} nickt entschlossen: 'Ich bleibe an Ihrer Seite, Jérôme.'",
            "refuse_msg": "{npc} winkt ab: 'Ich habe jetzt keine Zeit für Befehle.'",
        },
        "schedule": [
            {
                "id": "ep1_bob_routine",
                "rooms": {"saloon": 55, "in_front_of_maguys": 25, "pier": 20},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": (
                    "Jérôme! Gut, dass Sie an Deck sind. Auf der Insel herrscht Aufruhr – "
                    "Marie ist seit gestern Abend verschwunden! Sie sind doch Privatdetektiv – "
                    "bitte gehen Sie zu Maguy ins Gästehaus!"
                ),
                "default": "Wir müssen die Entführer finden, bevor das Unwetter wieder losbricht.",
                "who_is_marie": {
                    "label": "Wer ist Marie, und was ist passiert?",
                    "condition": {"type": "knowledge", "value": "ep1_bob_told_disappearance", "not": True},
                    "text": (
                        "Marie ist meine Geliebte – sie wohnt bei Maguy im Gästehaus. "
                        "Gestern Abend habe ich einen Erpresserbrief bekommen, und heute Morgen ist ihr Zimmer leer! "
                        "Gehen Sie in den Salon zu Maguy, sie kann Ihnen alles zeigen."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_bob_told_disappearance"},
                },
                "contradict_argument": {
                    "label": "Konfrontieren: Sue hat Ihren Streit mit Marie beobachtet!",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_sue_bob_argument"},
                            {"type": "knowledge", "value": "ep1_bob_contradicted", "not": True},
                        ],
                    },
                    "text": (
                        "Verflucht... ja, wir haben uns gestritten! Aber nur wegen ihres Rufs, "
                        "als ich auf See war. Ich schwöre, ich habe ihr kein Haar gekrümmt! "
                        "Wenn Sie Hilfe brauchen, sagen Sie es mir – ich folge Ihnen."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_bob_contradicted"},
                },
            }
        },
    },
    {
        "id": "chris",
        "name": "Chris",
        "img": "face_chris",
        "aliases": ["chris"],
        "desc": "Ein ruhiger, kettenrauchender Seemann der Bamboo mit wachsamen Augen.",
        "location": "pier",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Chris, a quiet sailor on the Bamboo. You noticed Bruce staying in his cabin "
            "and heard strange noises near Maguy's house."
        ),
        "schedule": [
            {
                "id": "ep1_chris_routine",
                "rooms": {"pier": 60, "chris_cabin": 40},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange. Passen Sie auf sich auf – besonders auf der Bamboo.",
                "default": "Bruce ist zwei Tage lang nicht aus seiner Kajüte gekommen. Nicht einmal beim Zyklon.",
                "bruce_behavior": {
                    "label": "Nach Bruce und der Bamboo fragen",
                    "text": "Unser Laderaum ist beschädigt, und Bruce ist völlig am Ende. Irgendetwas stimmt hier nicht.",
                    "effect": {"type": "learn", "fact": "ep1_chris_bruce_nervous"},
                },
            }
        },
    },
    {
        "id": "roy",
        "name": "Roy",
        "img": "face_roy",
        "aliases": ["roy"],
        "desc": "Seemann auf der Bamboo. Er beobachtet die Umgebung mit kühler, berechnender Ruhe.",
        "location": "roy_cabin",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Roy, a cold-blooded sailor from the Bamboo secretly looking for Marie's books and codes."
        ),
        "schedule": [
            {
                "id": "ep1_roy_routine",
                "rooms": {"roy_cabin": 50, "pier": 50},
                "stay_minutes": 4,
            }
        ],
        "overrides": [
            {
                "id": "ep1_roy_target_marie",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "knowledge", "value": "ep1_roy_approaching"},
                        {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                    ],
                },
                "target": "marie_room",
                "priority": 100,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange. Genießen Sie die Insel?",
                "default": "Ich kümmere mich um meine eigenen Angelegenheiten.",
            }
        },
    },
    {
        "id": "anita",
        "name": "Anita",
        "img": "face_anita",
        "aliases": ["anita"],
        "desc": "Eine scharfzüngige, politisch engagierte Bewohnerin von Maguys Haus.",
        "location": "anita_room",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": "You are Anita, outspoken and suspicious of the sailors.",
        "schedule": [
            {"id": "ep1_anita_routine", "rooms": {"anita_room": 70, "kitchen": 30}, "stay_minutes": 5}
        ],
        "dialogue": {
            "default": {
                "greeting": "Was wollen Sie hier drin, Detektiv?",
                "default": "Die Seeleute der Bamboo führen etwas im Schilde.",
            }
        },
    },
    {
        "id": "anton",
        "name": "Anton",
        "img": "face_anton",
        "aliases": ["anton"],
        "desc": "Erster Offizier der Brisban, ruhig und verschlossen.",
        "location": "anton_cabin",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": "You are Anton, quiet first mate of the Brisban.",
        "schedule": [
            {"id": "ep1_anton_routine", "rooms": {"anton_cabin": 60, "corridor": 40}, "stay_minutes": 5}
        ],
        "dialogue": {
            "default": {
                "greeting": "Tag, Monsieur Lange.",
                "default": "Ich war gestern auf Wache. Mehr sage ich nicht.",
            }
        },
    },
    {
        "id": "bruce",
        "name": "Bruce",
        "img": "face_bruce",
        "aliases": ["bruce", "kapitaen bruce", "kapitän bruce"],
        "desc": "Kapitän des Fischkutters Bamboo. Er hat tiefe Augenringe und wirkt extrem nervös.",
        "location": "bruce_cabin",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": "You are Bruce, exhausted and irritable captain of the Bamboo.",
        "schedule": [
            {"id": "ep1_bruce_routine", "rooms": {"bruce_cabin": 60, "pier": 40}, "stay_minutes": 5}
        ],
        "dialogue": {
            "default": {
                "greeting": "Verschwinden Sie von meinem Deck!",
                "default": "Ich habe Kopfschmerzen, lassen Sie mich in Ruhe.",
            }
        },
    },
    {
        "id": "juste",
        "name": "Juste",
        "img": "face_juste",
        "aliases": ["juste", "fischer"],
        "desc": "Ein alter, abergläubischer Fischer von Maupiti.",
        "location": "north_beach",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": "You are Juste, an old superstitious fisherman on Maupiti.",
        "schedule": [
            {"id": "ep1_juste_routine", "rooms": {"north_beach": 70, "juste_hut": 30}, "stay_minutes": 5}
        ],
        "dialogue": {
            "default": {
                "greeting": "Der Sturm hat böse Dinge an den Strand gespült, Monsieur.",
                "default": "Ich bleibe bei meinen Netzen.",
            }
        },
    },
]
