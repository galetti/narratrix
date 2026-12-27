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
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Chris, a quiet, chain-smoking crewman on the Bamboo. "
            "You saw Roy return in a hurry with a leather-bound book and are willing to help Jerome check Roy's cabin. "
            "Do not hand over or mention the spare key unless Jerome asks about Roy's return, and never invent clues or locations."
        ),
        "orders": {
            "enabled": True,
            "condition": {"type": "knowledge", "value": "ep1b_chris_helped"},
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "max_suspicion": 65,
            "accept_msg": "{npc} drückt seine Zigarette aus und nickt knapp: 'In Ordnung, Monsieur Lange – aber seien Sie diskret.'",
            "refuse_msg": "{npc} zuckt die Schultern: 'Ich kenne Sie kaum, Monsieur. Lassen Sie mich da raus.'",
        },
        "schedule": [
            {
                "id": "ep1b_chris_routine",
                "rooms": {"pier": 55, "chris_cabin": 25, "bruce_cabin": 20},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Sie sehen aus, als hätten Sie einen harten Schlag abbekommen, Monsieur Lange.",
                "default": "Halten Sie sich vor Roy in Acht – er ist vorhin wie gejagt an Bord gerannt.",
                "caught_stealing": {
                    "text": "Hände weg von {target}, Monsieur Lange. Das gibt nur Ärger.",
                },
                "caught_snooping": {
                    "text": "Hier an {target} finden Sie nichts, was Sie suchen. Halten Sie sich lieber an Roys Koje.",
                },
                "ask_roy_return": {
                    "label": "Chris nach dem Einbrecher und Roys Rückkehr zur Bamboo fragen",
                    "intent": "Ask Chris about Roy rushing back onto the Bamboo after the break-in and borrow his spare drawer key.",
                    "keywords": [
                        "roys rueckkehr",
                        "roys rückkehr",
                        "ersatzschluessel",
                        "ersatzschlüssel",
                        "kajuete durchsuchen",
                        "kajüte durchsuchen",
                        "schublade",
                        "einbrecher",
                        "einbruch",
                        "rueckkehr",
                        "rückkehr",
                        "schluessel",
                        "schlüssel",
                        "kabine",
                        "kajuete",
                        "kajüte",
                    ],
                    "condition": {"type": "knowledge", "value": "ep1b_chris_helped", "not": True},
                    "text": (
                        "Ich habe gesehen, wie Roy vor ein paar Minuten gehetzt über den Pier rannte – "
                        "unter der Jacke hielt er ein dunkles Buch fest. Wenn Sie seine Kabine durchsuchen "
                        "wollen: Hier ist mein Ersatzschlüssel – er passt für Roys Kabinentür und die Kajütenschubladen. "
                        "Bringen Sie mich aber nicht in Schwierigkeiten."
                    ),
                    "effect": [
                        {"type": "spawn_item", "item": "roy_drawer_key", "location": "inventory"},
                        {"type": "learn", "fact": "ep1b_chris_helped"},
                    ],
                },
                "ask_chris_distract_bruce": {
                    "label": "Chris bitten, Kapitän Bruce von seiner Kajüte wegzulocken",
                    "intent": "Ask Chris to distract Captain Bruce away from his cabin on the Bamboo.",
                    "keywords": [
                        "bruce ablenken",
                        "ablenken",
                        "ablenkung",
                        "weglocken",
                        "kajuete frei",
                        "kajüte frei",
                        "bruce weglocken",
                    ],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1b_chris_helped"},
                            {"type": "knowledge", "value": "ep1b_bruce_distracted", "not": True},
                        ],
                    },
                    "text": (
                        "Kapitän Bruce hängt an seinem Schreibtisch, als wäre er festgeschraubt. "
                        "Geben Sie mir einen Moment – ich rufe ihn wegen angeblich gerissener Taue nach vorn "
                        "vor Maguys Haus, dann haben Sie freie Bahn."
                    ),
                    "effect": {"type": "learn", "fact": "ep1b_bruce_distracted"},
                },
                "hidden_roy_before": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep1b_chris_helped", "not": True},
                    "keywords": ["roy", "bamboo", "benimmt"],
                    "text": (
                        "Roy benimmt sich heute seltsam. Er ist vorhin in aller Eile an Bord gerannt "
                        "und versucht jetzt an Land oder im Gästehaus, völlig unbeteiligt zu wirken. "
                        "Fragen Sie mich ruhig direkt nach seiner Rückkehr, wenn Sie seine Kabine überprüfen wollen."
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
        "can_open_doors": True,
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
                "caught_stealing": {
                    "text": (
                        "Lassen Sie {target} sofort liegen, Monsieur Lange – oder das Missgeschick "
                        "in Maries Zimmer wiederholt sich hier an Bord."
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Finger weg von {target}! In den Kajüten der Bamboo wird nicht herumgeschnüffelt, "
                        "solange ich hier stehe."
                    ),
                },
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
        "behavior_id": "guard",
        "can_open_doors": True,
        "speed": 1.0,
        "waypoints": ["bruce_cabin", "pier"],
        "personality": (
            "You are Bruce, captain of the fishing boat Bamboo. You distrust Jerome snooping around your ship. "
            "Keep your answers brusque and never volunteer information about your crew or cargo."
        ),
        "overrides": [
            {
                "id": "ep1b_bruce_lured_away",
                "condition": {"type": "knowledge", "value": "ep1b_bruce_distracted"},
                "target": "in_front_of_maguys",
                "priority": 80,
            }
        ],
        "schedule": [
            {
                "id": "ep1b_bruce_patrol",
                "rooms": {"bruce_cabin": 55, "pier": 45},
                "stay_minutes": 3,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Was suchen Sie schon wieder auf meinem Kutter?",
                "default": "Machen Sie, dass Sie von der Bamboo verschwinden, sobald Sie fertig sind.",
                "caught_stealing": {
                    "text": "Was zum Teufel machen Sie mit {target}?! Legen Sie das sofort hin und runter von meinem Schiff!",
                },
                "caught_snooping": {
                    "text": "Hände weg von {target}! Ich habe Ihnen nicht erlaubt, meine Kabine zu durchwühlen!",
                },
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
        "can_open_doors": True,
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
                "caught_stealing": {
                    "text": "Monsieur Lange! Das Buch ist auf der Bamboo, nicht hier! Legen Sie {target} sofort wieder hin!",
                },
                "caught_snooping": {
                    "text": "Bitte lassen Sie {target} in Ruhe, Monsieur Lange. Uns läuft die Zeit davon!",
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Roy tut so, als könnte er kein Wässerchen trüben, wenn man ihm begegnet. "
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
    {
        "id": "bob",
        "name": "Bob",
        "img": "face_bob",
        "aliases": ["bob", "kapitaen bob", "kapitän bob"],
        "desc": "Kapitän der Jacht Brisban. Nach dem Überfall auf dich ist er kaum noch zu bremsen.",
        "location": "pier",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Captain Bob of the Brisban, tense and angry about the break-in in Marie's room. "
            "Stay focused on finding the book on the Bamboo and never invent new clues or suspects."
        ),
        "orders": {
            "enabled": True,
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "max_suspicion": 65,
            "accept_msg": "{npc} nickt grimmig: 'Ich halte Ihnen den Rücken frei, Jérôme.'",
        },
        "schedule": [
            {
                "id": "ep1b_bob_routine",
                "rooms": {"pier": 55, "bob_cabin": 25, "saloon": 20},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Jérôme! Man hat Sie in Maries Zimmer niedergeschlagen? Durchsuchen Sie die Bamboo!",
                "default": "Wenn dieser Kerl von der Bamboo hinter allem steckt, mache ich ihn eigenhändig dingfest.",
                "caught_stealing": {
                    "text": "Jérôme, nicht an {target}! Das bringt uns Marie keinen Schritt näher.",
                },
                "caught_snooping": {
                    "text": "Was suchen Sie an {target}, Jérôme? Die Spur führt auf die Bamboo!",
                },
            }
        },
    },
    {
        "id": "anton",
        "name": "Anton",
        "img": "face_anton",
        "aliases": ["anton"],
        "desc": "Erster Offizier der Brisban, ruhig und aufmerksam am Pier.",
        "location": "anton_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anton, quiet first mate of the Brisban watching the pier at dusk. "
            "Keep replies brief and cautious; do not invent clues."
        ),
        "schedule": [
            {
                "id": "ep1b_anton_routine",
                "rooms": {"anton_cabin": 45, "corridor": 25, "pier": 30},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Guten Abend, Monsieur Lange. Jemand ist vorhin hastig vom Pier auf die Bamboo gerannt.",
                "default": "Halten Sie die Augen offen, wenn Sie an Bord des Kutters gehen.",
                "caught_stealing": {
                    "text": "Hände weg von {target}, Monsieur Lange. Ich muss hier die Brisban bewachen.",
                },
                "caught_snooping": {
                    "text": "An {target} hat niemand außer der Mannschaft etwas zu suchen, Monsieur.",
                },
            }
        },
    },
    {
        "id": "sue",
        "name": "Sue",
        "img": "face_sue",
        "aliases": ["sue"],
        "desc": "Eine nervöse Bewohnerin bei Maguy, verängstigt nach dem Einbruch.",
        "location": "saloon",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Sue, frightened by the break-in in Marie's room at dusk. "
            "Stay nervous and brief; never invent clues or culprits."
        ),
        "schedule": [
            {
                "id": "ep1b_sue_routine",
                "rooms": {"saloon": 60, "sue_room": 40},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange! Sie bluten ja fast – ist Ihnen in Maries Zimmer etwas zugestoßen?!",
                "default": "Bitte bleiben Sie nicht zu lange allein auf den Schiffen!",
                "caught_stealing": {
                    "text": "Oh! Monsieur Lange, warum nehmen Sie {target} einfach an sich?",
                },
                "caught_snooping": {
                    "text": "Erschrecken Sie mich doch nicht so! Was suchen Sie denn an {target}?",
                },
            }
        },
    },
    {
        "id": "anita",
        "name": "Anita",
        "img": "face_anita",
        "aliases": ["anita"],
        "desc": "Anita blickt finster drein und misstraut der Bamboo-Mannschaft noch mehr als zuvor.",
        "location": "anita_room",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anita, bitter and convinced the Bamboo crew are dangerous criminals. "
            "Stay sharp-tongued and do not invent clues beyond what you heard."
        ),
        "schedule": [
            {
                "id": "ep1b_anita_routine",
                "rooms": {"anita_room": 50, "saloon": 30, "kitchen": 20},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Erst Marie, jetzt ein Überfall mitten im Haus – und alle reden immer noch höflich!",
                "default": "Suchen Sie auf der Bamboo. Dort sitzt das Übel.",
                "caught_stealing": {
                    "text": "Nehmen Sie die Finger von {target}, Detektiv! Erst recht nach diesem Abend.",
                },
                "caught_snooping": {
                    "text": "Schnüffeln Sie lieber auf der Bamboo herum statt an {target}!",
                },
            }
        },
    },
    {
        "id": "juste",
        "name": "Juste",
        "img": "face_juste",
        "aliases": ["juste", "fischer"],
        "desc": "Der alte Fischer schaut besorgt in den dämmrigen Himmel.",
        "location": "juste_hut",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Juste, wary in your hut as dusk settles over Maupiti. "
            "Speak cautiously of bad omens and never invent concrete plot facts."
        ),
        "schedule": [
            {
                "id": "ep1b_juste_routine",
                "rooms": {"juste_hut": 70, "north_beach": 30},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Die Nacht kommt, Monsieur Lange. Trauen Sie keinem von dem fremden Kutter.",
                "default": "Manchmal spült die See Warnungen an Land, die niemand hören will.",
                "caught_stealing": {
                    "text": "Lassen Sie {target} liegen, Monsieur. Die See straft Langfinger.",
                },
                "caught_snooping": {
                    "text": "In meiner Hütte gibt es nichts an {target}, das Ihnen gegen die Fremden hilft.",
                },
            }
        },
    },
]
