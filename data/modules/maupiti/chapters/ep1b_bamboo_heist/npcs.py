from __future__ import annotations

from engine.schema import NPCData

NPCS: list[NPCData] = [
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
            "You are Chris, a quiet, chain-smoking crewman on the Bamboo. "
            "You saw Roy return in a hurry with a leather-bound book and are willing to help Jerome check Roy's cabin. "
            "Do not hand over or mention the spare key unless Jerome asks about Roy's return, and never invent clues or locations."
        ),
        "schedule": [
            {
                "id": "ep1b_chris_routine",
                "rooms": {"pier": 65, "chris_cabin": 35},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Sie sehen aus, als hätten Sie einen harten Schlag abbekommen, Monsieur Lange.",
                "default": "Halten Sie sich vor Roy in Acht – er ist vorhin wie gejagt an Bord gerannt.",
                "ask_roy_return": {
                    "label": "Chris nach dem Einbrecher und Roys Rückkehr zur Bamboo fragen",
                    "condition": {"type": "knowledge", "value": "ep1b_chris_helped", "not": True},
                    "text": (
                        "Ich habe gesehen, wie Roy vor ein paar Minuten gehetzt über den Pier rannte – "
                        "unter der Jacke hielt er ein dunkles Buch fest. Wenn Sie seine Kabine durchsuchen "
                        "wollen: Hier ist mein Ersatzschlüssel für die Kajütenschubladen. Bringen Sie mich "
                        "aber nicht in Schwierigkeiten."
                    ),
                    "effect": [
                        {"type": "spawn_item", "item": "roy_drawer_key", "location": "inventory"},
                        {"type": "learn", "fact": "ep1b_chris_helped"},
                    ],
                },
                "hidden_roy_before": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep1b_chris_helped", "not": True},
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Roy benimmt sich heute seltsam. Er ist vorhin in aller Eile an Bord gerannt "
                        "und versucht jetzt im Salon, völlig unbeteiligt zu wirken. Fragen Sie mich ruhig "
                        "direkt nach seiner Rückkehr, wenn Sie seine Kabine überprüfen wollen."
                    ),
                },
                "hidden_roy_after": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep1b_chris_helped"},
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Seien Sie vorsichtig, wenn Sie in Roys Kabine gehen, Monsieur Lange. "
                        "Er hat ein eiskaltes Temperament und verzeiht es niemandem, wenn man ihm in die Quere kommt."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Kapitän Bruce ist seit dem Zyklon völlig gereizt. Er brüllt jeden an, "
                        "der Fragen über die Bamboo oder unsere Ladung stellt."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Die Bamboo ist ein alter Fischkutter, eigentlich nichts Besonderes. "
                        "Aber seit wir hier ankern, stecken Bruce und Roy öfter die Köpfe zusammen, "
                        "als dass sie sich um die Netze kümmern."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Ich weiß nicht, was in diesem alten, in dunkles Leder gebundenen Buch steht. "
                        "Ich habe nur gesehen, wie Roy es vorhin krampfhaft unter seiner Jacke festhielt."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Ich kannte Marie kaum, Monsieur. Man hat sie manchmal beim Gästehaus oder "
                        "mit Kapitän Bob gesehen. Dass man jetzt sogar ihr Zimmer durchwühlt, ist kein gutes Zeichen."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob und der Brisban fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob", "brisban", "jacht", "yacht"],
                    "text": (
                        "Kapitän Bob von der Brisban steht seit Maries Verschwinden völlig unter Strom. "
                        "Er lässt den Pier und unsere Crew kaum aus den Augen."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy und dem Gästehaus fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Madame Maguy führt ein strenges Haus. Sie traut niemandem von der Bamboo – "
                        "und ehrlich gesagt kann ich es ihr nach heute nicht verdenken."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach dem Fischer Juste fragen",
                    "hidden": True,
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Juste murmelt am Strand ständig etwas von bösen Vorzeichen. "
                        "Manchmal sieht der alte Mann aber mehr auf dem Wasser, als er zugibt."
                    ),
                },
            }
        },
    },
    {
        "id": "roy",
        "name": "Roy",
        "img": "face_roy",
        "aliases": ["roy"],
        "desc": "Seemann auf der Bamboo. Seine Knöchel sind leicht aufgeschürft, sein Blick bleibt eisig.",
        "location": "saloon",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Roy, a calculating sailor aboard the Bamboo. You just stole the pirate book from Marie's room "
            "and hid it in your locked cabin drawer. You feign innocence and warn Jerome away. "
            "Never confess to stealing the book or attacking Jerome, and never mention your locked drawer."
        ),
        "schedule": [
            {
                "id": "ep1b_roy_routine",
                "rooms": {"saloon": 55, "in_front_of_maguys": 25, "pier": 20},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange. Sie sehen mitgenommen aus – zu viel Sonne, oder ein Missgeschick?",
                "default": "Lassen Sie die Crew der Bamboo in Ruhe, Detektiv.",
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris? Der raucht zu viel und redet mit seinem eigenen Schatten. "
                        "Wenn Sie auf sein Geschwätz hören, verschwenden Sie Ihre Zeit."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Kapitän Bruce will den Kutter nach dem Zyklon wieder seetüchtig machen. "
                        "Schnüffler an Bord sind das Letzte, was er gebrauchen kann."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Die Bamboo ist ein Arbeitsschiff, kein Ausflugsdampfer. "
                        "In den Mannschaftskajüten haben Außenstehende nichts verloren."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Ein Piratenroman? Warum sollte ich mich für verstaubte Schmöker interessieren? "
                        "Suchen Sie Ihr Buch an Land, nicht bei mir."
                    ),
                },
                "hidden_breakin": {
                    "label": "Nach dem Überfall in Maries Zimmer fragen",
                    "hidden": True,
                    "keywords": ["einbruch", "einbrecher", "ueberfall", "überfall", "dieb", "schlag"],
                    "text": (
                        "Jemand hat Sie niedergeschlagen? Vielleicht haben Sie zu tief ins Glas geschaut "
                        "oder sind im Dunkeln gestolpert. Mit Ihren Verletzungen habe ich nichts zu tun."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Ich habe mit dieser Marie kaum zwei Worte gewechselt. "
                        "Ihre Geschichten gehen mich nichts an."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob und der Brisban fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob", "brisban", "jacht", "yacht"],
                    "text": (
                        "Kapitän Bob spielt den besorgten Ehrenmann auf seiner feinen Brisban. "
                        "Dabei sollte man sich lieber fragen, was seine eigene Crew so treibt."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy und dem Gästehaus fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Ich wollte mir im Salon nur einen Drink holen. "
                        "Dass Maguy hinter jedem Seemann einen Verbrecher vermutet, ist ihr Problem."
                    ),
                },
            }
        },
    },
    {
        "id": "bruce",
        "name": "Bruce",
        "img": "face_bruce",
        "aliases": ["bruce", "kapitaen bruce", "kapitän bruce"],
        "desc": "Kapitän des Fischkutters Bamboo. Er wirkt gereizt und wachsam.",
        "location": "bruce_cabin",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Bruce, captain of the fishing boat Bamboo. You distrust Jerome snooping around your ship. "
            "Keep your answers brusque and never volunteer information about your crew or cargo."
        ),
        "schedule": [
            {
                "id": "ep1b_bruce_routine",
                "rooms": {"bruce_cabin": 65, "pier": 35},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Was suchen Sie schon wieder auf meinem Kutter?",
                "default": "Machen Sie, dass Sie von der Bamboo verschwinden, sobald Sie fertig sind.",
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy"],
                    "text": (
                        "Roy tut seine Arbeit an Bord, und das reicht mir. "
                        "Was er an Land treibt, geht mich nichts an, solange auf meinem Schiff Ruhe herrscht."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris qualmt den ganzen Tag und starrt Löcher in die Luft. "
                        "Wenn er Ihnen Märchen erzählt hat, vergessen Sie sie gleich wieder."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo und der Ladung fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff", "ladung"],
                    "text": (
                        "Zyklon Harry hat uns den Laderaum beschädigt. Ich habe genug Reparaturen am Hals, "
                        "da brauche ich keinen Detektiv, der in meinen Kabinen herumschnüffelt."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Was soll ich mit einem Roman über Piraten? "
                        "Wenn bei Maguy etwas abhandengekommen ist, suchen Sie gefälligst an Land!"
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Ich kenne das Mädchen nicht und will die Bamboo nicht in dieses Inselgeschwätz "
                        "hineingezogen sehen."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob und der Brisban fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob", "brisban", "jacht", "yacht"],
                    "text": (
                        "Bob und seine geschniegelte Brisban blockieren den halben Pier. "
                        "Nur weil er eine Jacht steuert, gehört ihm noch lange nicht der Hafen."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Maguy führt die einzige Schänke weit und breit – das gibt ihr noch lange nicht "
                        "das Recht, mir einen Schnüffler auf den Hals zu hetzen."
                    ),
                },
            }
        },
    },
    {
        "id": "maguy",
        "name": "Maguy",
        "img": "face_maguy",
        "aliases": ["maguy", "wirtin", "chefin"],
        "desc": "Die resolute Besitzerin des Gästehauses auf Maupiti.",
        "location": "saloon",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Maguy, innkeeper on Maupiti. You urge Jerome to recover Marie's book from the Bamboo before nightfall. "
            "Stay in character as a worried, firm innkeeper and do not invent clues beyond what you know."
        ),
        "schedule": [
            {
                "id": "ep1b_maguy_routine",
                "rooms": {"saloon": 70, "kitchen": 30},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Beeilen Sie sich, Monsieur Lange! Wenn der Dieb auf der Bamboo ist, muss das Buch dort irgendwo versteckt sein.",
                "default": "Reden Sie mit Chris am Pier – der Junge hält meist Abstand zu Roy und Bruce.",
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Roy sitzt hier im Salon, als könnte er kein Wässerchen trüben. "
                        "Aber sein kalter Blick lässt mir das Blut in den Adern gefrieren – "
                        "passen Sie auf sich auf, Monsieur Lange!"
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris ist ein ruhiger Bursche und hält sich von Bruce und Roy fern. "
                        "Wenn jemand auf der Bamboo etwas beobachtet hat, dann er."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Kapitän Bruce ist seit der Ankunft der Bamboo gereizt und verschlossen. "
                        "Ich bin froh, wenn dieser Kutter unsere Insel bald wieder verlässt."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Die Bamboo liegt seit dem Sturm am Pier. Von Anfang an hatte ich bei "
                        "dieser Mannschaft ein ungutes Gefühl."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Marie hat dieses alte, in Leder gebundene Buch über die Piraten immer "
                        "sorgfältig weggeschlossen. Wenn der Dieb es gestohlen hat, muss darin "
                        "etwas sehr Wichtiges stehen!"
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Ich bete zu Gott, dass Marie noch lebt, Monsieur Lange. "
                        "Bringen Sie das Buch vor Einbruch der Nacht zurück – vielleicht führt es uns zu ihr."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob und der Brisban fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob", "brisban", "jacht", "yacht"],
                    "text": (
                        "Kapitän Bob ist vor Sorge um Marie außer sich und behält den Pier "
                        "wie ein Falke im Auge. Auf der Brisban herrscht seit gestern Ausnahmezustand."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "keywords": ["anita"],
                    "text": (
                        "Anita steckt wieder in ihrer scharfzüngigen Laune und misstraut jedem hier im Haus. "
                        "Aber im Moment habe ich andere Sorgen."
                    ),
                },
            }
        },
    },
]
