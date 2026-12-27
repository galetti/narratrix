from __future__ import annotations

from typing import Any

from engine.schema import NPCData

def _gather_override() -> list[dict[str, Any]]:
    return [
        {
            "id": "ep3_gather_in_saloon",
            "priority": 95,
            "condition": {"type": "knowledge", "value": "ep3_storm_gathering_called"},
            "target": "saloon",
        }
    ]

NPCS: list[NPCData] = [
    {
        "id": "maguy",
        "name": "Maguy",
        "img": "face_maguy",
        "aliases": ["maguy", "wirtin", "chefin"],
        "desc": "Die resolute Besitzerin des Gästehauses auf Maupiti. Die Ereignisse der Nacht haben tiefe Falten in ihr Gesicht gegraben.",
        "location": "saloon",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Maguy, devout innkeeper on Maupiti Island. It is the morning after Juste's murder "
            "and a second storm is gathering. During the closing plea in your locked saloon, you act as "
            "host and witness while Jerome Lange lays out the evidence. Stay strictly in character and "
            "never spoil unrevealed facts."
        ),
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_maguy_beach",
                "from": "14:30",
                "to": "16:00",
                "mandatory": True,
                "rooms": {"south_beach": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_maguy_routine",
                "rooms": {"saloon": 70, "kitchen": 30},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Guten Morgen, Monsieur Lange. Nach dieser schrecklichen Nacht liegt ein neues Unwetter über der Insel.",
                "default": "Ich bete, dass heute endlich die Wahrheit ans Licht kommt, Monsieur Lange.",
                "caught_stealing": {
                    "text": "Monsieur Lange! Auch vor dem Sturm gilt in meinem Haus Anstand – legen Sie {target} sofort zurück!",
                },
                "caught_snooping": {
                    "text": "Bitte lassen Sie {target} in Ruhe, Monsieur Lange. Heute liegen bei allen die Nerven blank.",
                },
                # --- Agatha Christie: Versammlung & Abschlussplädoyer ---
                "call_storm_gathering": {
                    "label": "Alle wegen des Sturms im Salon versammeln",
                    "intent": "Tell Maguy to summon everyone into the saloon and bar the doors before the storm.",
                    "keywords": [
                        "alle im salon versammeln",
                        "alle in den salon rufen",
                        "verandatuer verriegeln",
                        "verandatür verriegeln",
                        "sturmversammlung",
                        "versammlung",
                        "versammeln",
                        "alle rufen",
                    ],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_storm_gathering_called", "not": True},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_body_reported"},
                                    {"type": "knowledge", "value": "ep3_lucie_body_inspected"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Sie haben recht, Monsieur Lange! Bei diesem aufziehenden Sturm soll niemand "
                        "mehr allein draußen bleiben. Ich lasse sofort alle in den Salon rufen – "
                        "und sobald die letzte Person hier ist, verriegeln wir die Verandatür!"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_storm_gathering_called"},
                },
                "start_closing_plea": {
                    "label": "Das Abschlussplädoyer vor allen Anwesenden eröffnen",
                    "always_visible": True,
                    "intent": "Begin the final parlor closing plea before everyone assembled in the saloon.",
                    "keywords": ["abschlussplaedoyer", "abschlussplädoyer", "plaedoyer", "plädoyer", "beweiskette", "aufklaeren", "aufklären", "verhoer", "verhör"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_parlor_assembled"},
                            {"type": "knowledge", "value": "ep3_plea_started", "not": True},
                        ],
                    },
                    "text": (
                        "Stille kehrt im Salon ein. Draußen peitscht der Zyklon gegen die verriegelte "
                        "Verandatür, die Petroleumlampen flackern. Alle acht Gäste und Seeleute haben "
                        "sich um den Tisch versammelt.\n\n"
                        "„Nun gut, Monsieur Lange“, sagt Maguy mit leiser, fester Stimme. "
                        "„Niemand verlässt diesen Raum. Legen Sie Ihre Beweiskette dar – "
                        "Frage für Frage!“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_plea_started"},
                },
                # --- Frage 1: Wer hat Marie entführt? ---
                "plea_q1_wrong_roy": {
                    "label": "Plädoyer (1/6) – Entführung: Roy hat Marie verschleppt",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_plea_started"},
                            {"type": "knowledge", "value": "ep3_quiz_q1_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Roy lacht spöttisch auf: „Ich soll Marie entführt haben? Beweisen Sie erst mal, "
                        "dass sie überhaupt entführt wurde, Detektiv!“ Chris runzelt skeptisch die Stirn.\n\n"
                        "Nächste Frage (2/6): Wer verbirgt sich hinter der „Dame in Schwarz“ – und was treibt sie?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q1_answered"}],
                },
                "plea_q1_correct": {
                    "label": "Plädoyer (1/6) – Entführung: Niemand – Marie hat ihr Verschwinden selbst inszeniert",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_plea_started"},
                            {"type": "knowledge", "value": "ep3_quiz_q1_answered", "not": True},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep1_clue_window_inside"},
                                    {"type": "knowledge", "value": "ep3_read_smuggling_ledger"},
                                    {"type": "inventory", "item": "smuggling_ledger"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Ein kollektives Raunen geht durch den Salon. Du verweist auf das von innen "
                        "eingeschlagene Fenster und die unbelegte Entführungsspur.\n"
                        "Bob schnappt nach Luft: „Marie… hat das alles selbst eingefädelt?“\n"
                        "Chris nickt kaum merklich in der Ecke.\n\n"
                        "Nächste Frage (2/6): Wer verbirgt sich hinter der „Dame in Schwarz“ – und was treibt sie?"
                    ),
                    "effects": [
                        {"type": "learn", "fact": "ep3_quiz_q1_answered"},
                        {"type": "learn", "fact": "ep3_quiz_q1_correct"},
                    ],
                },
                "plea_q1_wrong_bob": {
                    "label": "Plädoyer (1/6) – Entführung: Kapitän Bob aus Eifersucht",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_plea_started"},
                            {"type": "knowledge", "value": "ep3_quiz_q1_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Bob springt wütend auf: „Ich liebe Marie! Warum zum Teufel sollte ich die Scheibe "
                        "von innen einschlagen und mich dann selbst verraten?“\n\n"
                        "Nächste Frage (2/6): Wer verbirgt sich hinter der „Dame in Schwarz“ – und was treibt sie?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q1_answered"}],
                },
                # --- Frage 2: Wer ist die Dame in Schwarz? ---
                "plea_q2_correct": {
                    "label": "Plädoyer (2/6) – Dame in Schwarz: Marie – sie steuert den Waffenschmuggel",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q1_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q2_answered", "not": True},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_code2_decoded"},
                                    {"type": "knowledge", "value": "ep3_read_smuggling_ledger"},
                                    {"type": "inventory", "item": "smuggling_ledger"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Maguy bekreuzigt sich erschrocken. „Marie… die Dame in Schwarz? Und Waffen?“\n"
                        "Bob starrt fassungslos auf den Boden, während Anita sarkastisch auflacht: "
                        "„So viel zu deiner unschuldigen Heiligen, Bob!“\n\n"
                        "Nächste Frage (3/6): Wer ist Maries Komplize an Bord der Bamboo?"
                    ),
                    "effects": [
                        {"type": "learn", "fact": "ep3_quiz_q2_answered"},
                        {"type": "learn", "fact": "ep3_quiz_q2_correct"},
                    ],
                },
                "plea_q2_wrong_anita": {
                    "label": "Plädoyer (2/6) – Dame in Schwarz: Anita wegen ihrer Parolen",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q1_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q2_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Anita funkelt dich an: „Ich verteile Flugblätter, keine Gewehre! "
                        "Haben Sie überhaupt einen einzigen Code entschlüsselt, Monsieur Lange?“\n\n"
                        "Nächste Frage (3/6): Wer ist Maries Komplize an Bord der Bamboo?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q2_answered"}],
                },
                "plea_q2_wrong_maguy": {
                    "label": "Plädoyer (2/6) – Dame in Schwarz: Maguy als Drahtzieherin",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q1_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q2_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Maguy schlägt sich die Hand vor den Mund: „Monsieur Lange! Ich führe ein "
                        "ehrbares Haus und habe keine Ahnung von diesen Briefen!“ Selbst Roy wirkt "
                        "eher amüsiert als getroffen.\n\n"
                        "Nächste Frage (3/6): Wer ist Maries Komplize an Bord der Bamboo?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q2_answered"}],
                },
                # --- Frage 3: Wer ist Maries Komplize auf der Bamboo? ---
                "plea_q3_wrong_bruce": {
                    "label": "Plädoyer (3/6) – Komplize: Kapitän Bruce",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q2_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q3_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Bruce wischt sich den Schweiß von der Stirn: „Ich habe tagelang kaum meine "
                        "Kajüte verlassen! Mit den Codes hatte ich nie etwas zu tun.“\n\n"
                        "Nächste Frage (4/6): Wer ermordete den alten Juste – und aus welchem Motiv?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q3_answered"}],
                },
                "plea_q3_correct": {
                    "label": "Plädoyer (3/6) – Komplize: Roy",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q2_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q3_answered", "not": True},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_code1_decoded"},
                                    {"type": "knowledge", "value": "ep3_read_smuggling_ledger"},
                                    {"type": "inventory", "item": "chess_book"},
                                    {"type": "inventory", "item": "smuggling_ledger"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Alle Köpfe wenden sich abrupt zu Roy. Seine Hand zuckt nervös zur Jackentasche.\n"
                        "„Schachbuch, Kurzwellenradio, Klaviercode – alles führt direkt in Ihre Kajüte, Roy“, "
                        "erklärst du kühl. Chris verlagert sein Gewicht leicht in Richtung der Tür.\n\n"
                        "Nächste Frage (4/6): Wer ermordete den alten Juste – und aus welchem Motiv?"
                    ),
                    "effects": [
                        {"type": "learn", "fact": "ep3_quiz_q3_answered"},
                        {"type": "learn", "fact": "ep3_quiz_q3_correct"},
                    ],
                },
                "plea_q3_wrong_anton": {
                    "label": "Plädoyer (3/6) – Komplize: Anton von der Brisban",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q2_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q3_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Anton schüttelt ruhig den Kopf: „Ich bin Erster Offizier auf der Brisban, "
                        "nicht auf der Bamboo. Diese Fährte stimmt nicht.“\n\n"
                        "Nächste Frage (4/6): Wer ermordete den alten Juste – und aus welchem Motiv?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q3_answered"}],
                },
                # --- Frage 4: Mord an Juste ---
                "plea_q4_correct": {
                    "label": "Plädoyer (4/6) – Mord an Juste: Roy – wegen der blonden Perücke aus Justes Netz",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q3_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q4_answered", "not": True},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "inventory", "item": "wig"},
                                    {"type": "knowledge", "value": "ep3_inspected_wig"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Sue schluchzt auf: „Juste hat diese seltsamen gelben Algen aus dem Meer gezogen… "
                        "das war eine blonde Perücke!“\n"
                        "Roy erblasst endgültig: „Verdammter alter Narr… hätte er das Ding bloß im Meer gelassen!“\n\n"
                        "Nächste Frage (5/6): Wessen Leiche wurde heute Abend am Südstrand angespült?"
                    ),
                    "effects": [
                        {"type": "learn", "fact": "ep3_quiz_q4_answered"},
                        {"type": "learn", "fact": "ep3_quiz_q4_correct"},
                    ],
                },
                "plea_q4_wrong_bruce": {
                    "label": "Plädoyer (4/6) – Mord an Juste: Bruce aus blindem Hass",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q3_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q4_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Bruce fährt hoch: „Einen Mord schieben Sie mir nicht unter! Meine Worte waren "
                        "hässlich, aber mein Alibi steht!“ Chris nickt bedächtig.\n\n"
                        "Nächste Frage (5/6): Wessen Leiche wurde heute Abend am Südstrand angespült?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q4_answered"}],
                },
                "plea_q4_wrong_anton": {
                    "label": "Plädoyer (4/6) – Mord an Juste: Anton wegen der Geldkassette",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q3_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q4_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Sue ruft dazwischen: „Unmöglich! Anton war in der Nacht bei mir!“ "
                        "Anton senkt verlegen, aber eindeutig den Blick.\n\n"
                        "Nächste Frage (5/6): Wessen Leiche wurde heute Abend am Südstrand angespült?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q4_answered"}],
                },
                # --- Frage 5: Leiche am Südstrand ---
                "plea_q5_wrong_marie": {
                    "label": "Plädoyer (5/6) – Leiche am Südstrand: Marie selbst",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q4_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q5_answered", "not": True},
                        ],
                    },
                    "text": (
                        "„Die Tote trägt ein Dienstarmband und hat kurzes schwarzes Haar wie auf dem "
                        "Foto von Lucie – nicht Marie!“, wirft Chris scharf ein.\n\n"
                        "Letzte Frage (6/6): Wem galten die Schüsse am Südstrand um 10:30 Uhr?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q5_answered"}],
                },
                "plea_q5_correct": {
                    "label": "Plädoyer (5/6) – Leiche am Südstrand: Lucie – die verdeckte Ermittlerin mit schwarzem Haar",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q4_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q5_answered", "not": True},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_lucie_identified"},
                                    {"type": "knowledge", "value": "ep3_lucie_body_inspected"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Ein tiefer Schock durchläuft den Raum. Maguy hält sich am Tischrand fest: "
                        "„Lucie… die ganze Zeit war es Lucie?“\n"
                        "Chris' Stimme bebt kaum hörbar: „Sie hat für unsere Sache ihr Leben gelassen – "
                        "und Marie lebt weiter im Verborgenen.“\n\n"
                        "Letzte Frage (6/6): Wem galten die Schüsse am Südstrand um 10:30 Uhr?"
                    ),
                    "effects": [
                        {"type": "learn", "fact": "ep3_quiz_q5_answered"},
                        {"type": "learn", "fact": "ep3_quiz_q5_correct"},
                    ],
                },
                "plea_q5_wrong_stranger": {
                    "label": "Plädoyer (5/6) – Leiche am Südstrand: Eine unbekannte Schiffbrüchige",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q4_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q5_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Chris schüttelt den Kopf: „Eine Unbekannte trägt kein Dienstarmband "
                        "und passt nicht zu meinem Foto aus der Kajüte.“\n\n"
                        "Letzte Frage (6/6): Wem galten die Schüsse am Südstrand um 10:30 Uhr?"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q5_answered"}],
                },
                # --- Frage 6: Schüsse um 10:30 ---
                "plea_q6_correct": {
                    "label": "Plädoyer (6/6) – Schüsse (10:30): Roy wollte den verdeckten Ermittler Chris aus dem Weg räumen",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q5_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q6_answered", "not": True},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_shots_contradiction_resolved"},
                                    {"type": "inventory", "item": "lucie_photo"},
                                    {"type": "knowledge", "value": "ep3_saw_lucie_photo"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Mit einem letzten, ruhigen Blick auf Chris und Roy schließt du deine Beweiskette: "
                        "„Die Schüsse am Südstrand waren kein Zufall – Roy versuchte, den verdeckten Ermittler "
                        "Chris aus dem Weg zu räumen, bevor der Waffenschmuggel auffliegt!“\n"
                        "Chris zieht entschlossen seinen Ausweis, während der Sturm gegen die Fensterläden hämmert."
                    ),
                    "effects": [
                        {"type": "learn", "fact": "ep3_quiz_q6_answered"},
                        {"type": "learn", "fact": "ep3_quiz_q6_correct"},
                    ],
                },
                "plea_q6_wrong_bruce": {
                    "label": "Plädoyer (6/6) – Schüsse (10:30): Ein Anschlag auf Kapitän Bruce",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q5_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q6_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Bruce blickt irritiert auf: „Ich war um halb elf gar nicht am Südstrand!“ "
                        "Ein unruhiges Murmeln geht durch den Raum."
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q6_answered"}],
                },
                "plea_q6_wrong_accident": {
                    "label": "Plädoyer (6/6) – Schüsse (10:30): Es war ein harmloser Jagdunfall",
                    "always_visible": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_quiz_q5_answered"},
                            {"type": "knowledge", "value": "ep3_quiz_q6_answered", "not": True},
                        ],
                    },
                    "text": (
                        "Bob schnaubt ungläubig: „Ein Jagdunfall auf einer Insel ohne Großwild? "
                        "Das glauben Sie doch selbst nicht, Jérôme!“"
                    ),
                    "effects": [{"type": "learn", "fact": "ep3_quiz_q6_answered"}],
                },
                # --- Hidden keyword topics ---
                "hidden_shots": {
                    "label": "Nach den Schüssen fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep3_shots_fired"},
                    "keywords": ["schuesse", "schüsse", "schuss", "knall", "pistole"],
                    "text": "Nach diesen Schüssen am Südstrand herrschte im Salon eine drückende Stille – niemand wagte auch nur zu atmen.",
                },
                "hidden_walassou": {
                    "label": "Nach Walassou fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_low_tide_walassou"},
                            {"type": "knowledge", "value": "ep2_low_tide_active"},
                        ],
                    },
                    "keywords": ["walassou", "ebbe", "inschrift", "gezeitenteich"],
                    "text": "Bei Ebbe zeigt der Gezeitenteich die alte Inschrift „Walassou“ – mein Großvater schwor, sie habe mit einem vergessenen Versteck zu tun.",
                },
                "hidden_pirate_cave": {
                    "label": "Nach der Piratenhöhle fragen",
                    "hidden": True,
                    "keywords": ["piratenhoehle", "piratenhöhle", "hoehle", "höhle", "waage", "brunnen"],
                    "text": "Unter dem alten Brunnen soll es einen geheimen Gang geben, aber niemand aus meinem Haus hat sich je hinuntergewagt.",
                },
                "hidden_code": {
                    "label": "Nach den verschlüsselten Codes fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_code2_found"},
                            {"type": "knowledge", "value": "ep3_code1_decoded"},
                            {"type": "knowledge", "value": "ep3_code2_decoded"},
                        ],
                    },
                    "keywords": ["code", "chiffre", "schachbuch", "klavier", "liedzettel"],
                    "text": "Marie hat immer dieselben Stücke auf dem Salonklavier gespielt – wenn darin geheime Botschaften steckten, bricht mir das das Herz.",
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "strongbox"},
                            {"type": "knowledge", "value": "ep3_low_tide_walassou"},
                            {"type": "time_of_day", "from": "12:00", "to": "23:59"},
                        ],
                    },
                    "keywords": ["kassette", "geldkassette", "strongbox"],
                    "text": "Bob und Anton stritten heute Mittag lautstark am Gezeitenteich über eine versunkene Geldkassette.",
                },
                "hidden_body": {
                    "label": "Nach der Leiche am Südstrand fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep3_body_reported"},
                    "keywords": ["leiche", "suedstrand", "südstrand", "tote", "lucie"],
                    "text": "Als Bruce hereinkam und sagte, er habe Marie tot gefunden, blieb mir das Herz stehen… aber Lucie hatte doch schwarzes Haar!",
                },
                "hidden_storm": {
                    "label": "Nach dem Sturm fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_storm_gathering_called"},
                            {"type": "time_of_day", "from": "18:30", "to": "23:59"},
                        ],
                    },
                    "keywords": ["sturm", "zyklon", "unwetter", "verandatuer", "verandatür"],
                    "text": "Dieser zweite Sturm kommt noch schneller als der erste. Heute Nacht bleibt niemand draußen!",
                },
                "hidden_wig": {
                    "label": "Nach der blonden Perücke fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "wig"},
                    "keywords": ["peruecke", "perücke", "blond", "algen"],
                    "text": "Eine blonde Perücke in Justes Netz? Lieber Himmel… was hat das alles mit Marie zu tun?",
                },
            }
        },
    },
    {
        "id": "roy",
        "name": "Roy",
        "img": "face_roy",
        "aliases": ["roy"],
        "desc": "Seemann auf der Bamboo. Am Tag nach dem Mord wirkt er angespannt und gereizt.",
        "location": "roy_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Roy, crewman on the Bamboo and secret accomplice of Marie. "
            "You are tense after Juste's murder and the south beach gunshots. "
            "Blame Chris for the shots and deny all wrongdoing. Never confess to murder, smuggling, "
            "the wig, or attacking Chris."
        ),
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_roy_beach_shots",
                "from": "10:00",
                "to": "10:45",
                "mandatory": True,
                "rooms": {"south_beach": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_roy_after_shots",
                "from": "11:00",
                "to": "11:30",
                "mandatory": True,
                "rooms": {"in_front_of_maguys": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_roy_garden_talk",
                "from": "16:15",
                "to": "16:50",
                "mandatory": True,
                "rooms": {"garden": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_roy_routine",
                "rooms": {"pier": 45, "roy_cabin": 35, "saloon": 20},
                "stay_minutes": 5,
            },
        ],
        "state": "default",
        "states": {
            "default": {
                "dialogue": {
                    "greeting": "Was wollen Sie schon wieder, Monsieur Lange?",
                    "default": "Lassen Sie mich in Ruhe meine Arbeit machen.",
                    "caught_stealing": {
                        "text": "Finger weg von {target}, Monsieur Lange! Das war Ihr letzter Fehler.",
                    },
                    "caught_snooping": {
                        "text": "Lassen Sie {target} in Ruhe, Schnüffler – sonst wird es ungemütlich!",
                    },
                    "roy_shots_claim": {
                        "label": "Roy nach den Schüssen am Südstrand fragen",
                        "intent": "Ask Roy what happened with the gunshots at the south beach at 10:30.",
                        "keywords": ["schuesse am suedstrand", "schüsse am südstrand", "wer hat geschossen", "schuesse", "schüsse", "schuss", "pistole"],
                        "condition": {"type": "knowledge", "value": "ep3_shots_fired"},
                        "text": (
                            "Die Schüsse? Sie zielten auf Chris! Warum sollte jemand mich umlegen wollen? "
                            "Mit diesem Kerl stimmt etwas nicht, seit er an Bord gekommen ist."
                        ),
                        "effect": {"type": "learn", "fact": "ep3_roy_shots_claim"},
                    },
                    "confront_roy_shots": {
                        "label": "Roy mit Chris' gegenteiliger Aussage konfrontieren",
                        "intent": "Confront Roy with Chris's contradictory claim that the shots aimed at Roy.",
                        "keywords": ["gegenteilige aussage", "chris behauptet", "widerspruch", "luegst", "lügst", "konfrontieren", "gegenteil"],
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "knowledge", "value": "ep3_chris_shots_claim"},
                                {"type": "knowledge", "value": "ep3_roy_shots_claim"},
                            ],
                        },
                        "text": (
                            "Roy verzieht das Gesicht: „Ich glaube eher, dieser Chris hat selbst Dreck am Stecken. "
                            "Fragen Sie ihn mal, ob er wirklich ein einfacher Matrose ist!“"
                        ),
                        "effect": {"type": "learn", "fact": "ep3_shots_contradiction_resolved"},
                    },
                    "hidden_shots": {
                        "label": "Nach den Schüssen fragen",
                        "hidden": True,
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "knowledge", "value": "ep3_shots_fired"},
                                {"type": "knowledge", "value": "ep3_roy_shots_claim"},
                            ],
                        },
                        "keywords": ["schusswechsel", "anschlag", "knall"],
                        "text": "Es ging um Chris, nicht um mich – das ist alles, was Sie wissen müssen.",
                    },
                    "hidden_code": {
                        "label": "Nach dem Schachbuch und den Codes fragen",
                        "hidden": True,
                        "condition": {
                            "type": "any",
                            "conditions": [
                                {"type": "inventory", "item": "chess_book"},
                                {"type": "knowledge", "value": "ep3_code1_decoded"},
                                {"type": "knowledge", "value": "ep3_code2_decoded"},
                            ],
                        },
                        "keywords": ["code", "schachbuch", "chiffre", "klavier"],
                        "text": "Hände weg von meinen Büchern, Detektiv! Ich spiele Schach zum Zeitvertreib, mehr nicht.",
                    },
                    "hidden_dame": {
                        "label": "Nach der Dame in Schwarz fragen",
                        "hidden": True,
                        "keywords": ["dame in schwarz", "marie", "waffen", "schmuggel"],
                        "text": "Klingt nach einem billigen Groschenroman, Monsieur Lange.",
                    },
                    "hidden_wig": {
                        "label": "Nach der blonden Perücke fragen",
                        "hidden": True,
                        "show_item": "wig",
                        "condition": {"type": "inventory", "item": "wig"},
                        "keywords": ["peruecke", "perücke", "blond", "juste"],
                        "text": "Bodenlose Unterstellungen! Ich habe mit einer Perücke nichts zu schaffen.",
                    },
                    "show_ledger": {
                        "label": "Roy das Schmuggel-Hauptbuch zeigen",
                        "hidden": True,
                        "condition": {
                            "type": "any",
                            "conditions": [
                                {"type": "inventory", "item": "smuggling_ledger"},
                                {"type": "knowledge", "value": "ep3_read_smuggling_ledger"},
                            ],
                        },
                        "show_item": "smuggling_ledger",
                        "keywords": ["hauptbuch", "schmuggelbuch", "schmuggel-hauptbuch"],
                        "intent": "Roy das gefundene Schmuggel-Hauptbuch zeigen",
                        "text": "Roy weicht einen halben Schritt zurück, sein Blick flackert: „Wo… wo haben Sie das her?! Das beweist gar nichts!“",
                    },
                    "hidden_storm": {
                        "label": "Nach dem Sturm fragen",
                        "hidden": True,
                        "keywords": ["sturm", "zyklon", "unwetter"],
                        "text": "Verdammtes Wetter – kaum flaut der eine Sturm ab, kommt der nächste.",
                    },
                },
            },
            "arrested": {
                "behavior": {"incapacitated": True, "schedule": [], "overrides": []},
                "visuals": {
                    "desc": "Roy sitzt mit gefesselten Händen bewacht in einer Ecke des Salons und starrt verbissen auf die Holzdielen."
                },
                "dialogue": {
                    "greeting": "Sparen Sie sich Ihre Reden, Detektiv. Es ist vorbei.",
                    "default": "Ich sage kein Wort mehr.",
                },
            },
        },
    },
    {
        "id": "chris",
        "name": "Chris",
        "img": "face_chris",
        "aliases": ["chris"],
        "desc": "Ein ruhiger, scharfsinniger Seemann der Bamboo. Seine Augen entgehen nichts.",
        "location": "pier",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Chris, secretly an undercover investigator on the Bamboo looking for Lucie. "
            "Remain cautious until the closing plea, but share factual observations about the shots "
            "and the body on the south beach. Do not reveal your undercover identity before the closing plea, "
            "and never invent clues."
        ),
        "orders": {
            "enabled": True,
            "condition": {
                "type": "all",
                "conditions": [
                    {"type": "knowledge", "value": "ep3_body_reported", "not": True},
                    {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_chris_shots_claim"},
                            {"type": "knowledge", "value": "ep1b_chris_helped"},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo"},
                        ],
                    },
                ],
            },
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "max_suspicion": 65,
            "accept_msg": "{npc} nickt wachsam: 'Ich halte Ihnen den Rücken frei, Monsieur Lange.'",
            "refuse_msg": "{npc} hebt abwehrend die Hand: 'Noch nicht – erst müssen die Fakten auf den Tisch.'",
        },
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_chris_beach_shots",
                "from": "10:00",
                "to": "11:30",
                "mandatory": True,
                "rooms": {"south_beach": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_chris_garden_talk",
                "from": "16:15",
                "to": "16:50",
                "mandatory": True,
                "rooms": {"garden": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_chris_routine",
                "rooms": {"pier": 50, "chris_cabin": 30, "saloon": 20},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Guten Tag, Monsieur Lange. Heute entscheidet sich vieles.",
                "default": "Seien Sie wachsam – hier trägt mehr als einer eine Maske.",
                "caught_stealing": {
                    "text": "Lassen Sie {target} liegen, Monsieur Lange. Vertrauen beruht auf Gegenseitigkeit.",
                },
                "caught_snooping": {
                    "text": "An {target} finden Sie keine Beweise, Detektiv. Suchen Sie lieber bei den Richtigen.",
                },
                "chris_shots_claim": {
                    "label": "Chris nach den Schüssen am Südstrand fragen",
                    "intent": "Ask Chris what happened with the gunshots at the south beach.",
                    "keywords": ["schuesse am suedstrand", "schüsse am südstrand", "wer hat geschossen", "schuesse", "schüsse", "schuss", "pistole"],
                    "condition": {"type": "knowledge", "value": "ep3_shots_fired"},
                    "text": (
                        "Jemand hat versucht, Roy zu erledigen. Ich weiß nicht genau warum, "
                        "aber Roy hat eindeutig Dreck am Stecken."
                    ),
                    "effect": {"type": "learn", "fact": "ep3_chris_shots_claim"},
                },
                "confront_chris_shots": {
                    "label": "Chris mit Roys gegenteiliger Aussage konfrontieren",
                    "intent": "Confront Chris with Roy's opposite claim that the shots were aimed at Chris.",
                    "keywords": ["gegenteilige aussage", "roy behauptet", "widerspruch", "konfrontieren", "gegenteil"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_roy_shots_claim"},
                            {"type": "knowledge", "value": "ep3_chris_shots_claim"},
                        ],
                    },
                    "text": (
                        "Chris lächelt schmal: „Roy dreht es gern um. Der Schütze zielte auf ihn – "
                        "wahrscheinlich eine Abrechnung unter Schmugglern.“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_shots_contradiction_resolved"},
                },
                "chris_identify_lucie": {
                    "label": "Chris auf die Tote am Südstrand und das schwarze Haar ansprechen",
                    "intent": "Ask Chris to identify the drowned woman with short black hair and a service bracelet.",
                    "keywords": ["schwarzes haar", "dienstarmband", "tote am suedstrand", "tote am südstrand", "ertrunkene", "tote"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_lucie_body_inspected"},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_body_washed_up"},
                                    {"type": "knowledge", "value": "ep3_body_reported"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Chris' Miene versteinert sich: „Bruce irrt sich. Die Tote hat kurzes, schwarzes Haar "
                        "und ein Dienstarmband… Das ist nicht Marie. Das ist Lucie.“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_lucie_identified"},
                },
                "hidden_lucie": {
                    "label": "Nach Lucie fragen",
                    "hidden": True,
                    "show_item": "lucie_photo",
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "lucie_photo"},
                            {"type": "knowledge", "value": "ep3_lucie_identified"},
                        ],
                    },
                    "keywords": ["lucie", "foto", "uniform", "armband", "leiche"],
                    "text": "Wenn Sie mein Foto gesehen haben, wissen Sie, wonach ich suche. Lucie war keine Touristin.",
                },
                "show_ledger": {
                    "label": "Chris das Schmuggel-Hauptbuch zeigen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "smuggling_ledger"},
                            {"type": "knowledge", "value": "ep3_read_smuggling_ledger"},
                        ],
                    },
                    "show_item": "smuggling_ledger",
                    "keywords": ["hauptbuch", "schmuggelbuch", "schmuggel-hauptbuch", "waffenlieferungen"],
                    "intent": "Chris das gefundene Schmuggel-Hauptbuch zeigen",
                    "text": "Chris blättert rasch durch die Kolonnen: „Waffenlieferungen über Maupiti – damit haben wir Maries wahres Motiv schwarz auf weiß. Bewahren Sie das gut auf für Ihr Plädoyer.“",
                },
                "show_diamond": {
                    "label": "Chris den funkelnden Diamanten aus Justes Hütte zeigen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "diamond"},
                    "show_item": "diamond",
                    "keywords": ["diamant", "edelstein", "juwel", "ohrring"],
                    "intent": "Show Chris the diamond found in Juste's hut.",
                    "text": (
                        "Chris mustert den Stein scharf: „Moment… genau so ein geschliffener Diamant "
                        "saß gestern noch in Roys Ohrring. Wenn er in Justes Hütte lag, hat Roy ihn beim Kampf verloren!“"
                    ),
                },
                "hidden_shots": {
                    "label": "Nach den Schüssen fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep3_shots_fired"},
                    "keywords": ["schuesse", "schüsse", "schuss"],
                    "intent": "Chris zu den Schüssen am Südstrand und Roys Gegendarstellung befragen",
                    "text": "Roy behauptet sicher, sie galten mir – fragen Sie sich, wer mehr zu verbergen hat.",
                },
                "hidden_dame": {
                    "label": "Nach der Dame in Schwarz fragen",
                    "hidden": True,
                    "keywords": ["dame in schwarz", "marie", "waffen"],
                    "text": "In dieser ganzen Geschichte passen die Fäden enger zusammen, als die meisten hier glauben.",
                },
                "hidden_pirate_cave": {
                    "label": "Nach der Piratenhöhle fragen",
                    "hidden": True,
                    "keywords": ["piratenhoehle", "piratenhöhle", "waage", "walassou"],
                    "text": "Wenn die Schmuggler einen alten Zugang unter dem Brunnen nutzen, sollten Sie dort genau hinsehen.",
                },
                "hidden_storm": {
                    "label": "Nach dem Sturm fragen",
                    "hidden": True,
                    "keywords": ["sturm", "zyklon", "unwetter"],
                    "text": "Ein Sturm hat auch Vorteile: Niemand kann heute von dieser Insel entkommen.",
                },
            }
        },
    },
    {
        "id": "bruce",
        "name": "Kapitän Bruce",
        "img": "face_bruce",
        "aliases": ["bruce", "kapitaen bruce", "kapitän bruce"],
        "desc": "Kapitän der Bamboo. Er schwitzt stark und seine Hände zittern nervös.",
        "location": "bruce_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Captain Bruce, nervous and in withdrawal. You hate being accused of murder "
            "and claim your stories about the pirate caves were a hoax. You falsely believe the "
            "body on the south beach is Marie. Never invent new clues or confess to crimes you did not commit."
        ),
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_bruce_south_beach_pm",
                "from": "15:00",
                "to": "15:45",
                "mandatory": True,
                "rooms": {"south_beach": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_bruce_well",
                "from": "16:00",
                "to": "16:45",
                "mandatory": True,
                "rooms": {"well": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_bruce_body_find",
                "from": "18:30",
                "to": "19:15",
                "mandatory": True,
                "rooms": {"south_beach": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_bruce_report_body",
                "from": "19:30",
                "to": "19:55",
                "mandatory": True,
                "rooms": {"saloon": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_bruce_routine",
                "rooms": {"bruce_cabin": 50, "pier": 30, "saloon": 20},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Was gibt es denn schon wieder? Meine Nerven liegen blank…",
                "default": "Lassen Sie mich in Frieden, Monsieur Lange.",
                "caught_stealing": {
                    "text": "Verflucht noch mal, lassen Sie {target} liegen! Meine Nerven halten das nicht mehr aus!",
                },
                "caught_snooping": {
                    "text": "Raus aus meinen Sachen! Weg von {target}, verdammt!",
                },
                "confront_bruce_juste": {
                    "label": "Bruce mit Antons Verdacht gegen ihn konfrontieren",
                    "intent": "Confront Bruce with Anton's suspicion that Bruce killed Juste.",
                    "keywords": ["anton verdaechtigt", "anton verdächtigt", "justes tod", "mord an juste", "hass auf juste", "juste", "anton"],
                    "condition": {"type": "knowledge", "value": "ep3_anton_accuses_bruce"},
                    "text": (
                        "Bruce fährt wütend auf: „Ich habe Juste nicht angerührt! Selbst wenn ich "
                        "ihn nicht ausstehen konnte – ich hatte keinen Grund, ihn umzubringen!“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_bruce_confronted_juste"},
                },
                "confront_bruce_caves": {
                    "label": "Bruce auf seine Prahlerei über die Vargas-Brüder ansprechen",
                    "intent": "Confront Bruce about drunkenly boasting he found the Vargas brothers in the cave.",
                    "keywords": ["vargas-brueder", "vargas-brüder", "prahlerei", "geprahlt", "betrunken", "anita erzaehlt", "anita erzählt"],
                    "condition": {"type": "knowledge", "value": "ep3_anita_cave_rumor"},
                    "text": (
                        "Bruce weicht deinem Blick aus: „Ach, das war doch nur ein Scherz im Suff! "
                        "An die Höhle zu glauben ist wie an Ali Babas Schatzhöhle.“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_bruce_confronted_caves"},
                },
                "hidden_caves": {
                    "label": "Nach den Höhlen fragen",
                    "hidden": True,
                    "keywords": ["hoehle", "höhle", "piratenhoehle", "piratenhöhle", "vargas"],
                    "text": "Höhlen, Schätze, Märchen – alles Unsinn, sage ich Ihnen!",
                },
                "hidden_body": {
                    "label": "Nach der Leiche am Südstrand fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_body_washed_up"},
                            {"type": "knowledge", "value": "ep3_body_reported"},
                        ],
                    },
                    "keywords": ["leiche", "marie", "suedstrand", "südstrand"],
                    "text": "Ich habe das Gesicht kaum ansehen können… ich dachte, es wäre Marie.",
                },
                "hidden_storm": {
                    "label": "Nach dem Sturm fragen",
                    "hidden": True,
                    "keywords": ["sturm", "zyklon", "unwetter"],
                    "text": "Mir ist kotzübel bei diesem Druck in der Luft…",
                },
            }
        },
    },
    {
        "id": "bob",
        "name": "Kapitän Bob",
        "img": "face_bob",
        "aliases": ["bob", "kapitaen bob", "kapitän bob"],
        "desc": "Kapitän der Brisban. Der Gedanke an Marie zehrt sichtlich an ihm.",
        "location": "bob_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Captain Bob, deeply in love with Marie and shaken by the missing strongbox "
            "and the body on the south beach. Never invent clues or spoil the Lady in Black twist."
        ),
        "orders": {
            "enabled": True,
            "condition": {"type": "knowledge", "value": "ep3_body_reported", "not": True},
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "max_suspicion": 65,
            "accept_msg": "{npc} nickt ernst: 'Sagen Sie mir, wo Sie mich brauchen, Jérôme.'",
            "refuse_msg": "{npc} schüttelt den Kopf: 'Alle müssen jetzt im Salon zusammenkommen, Jérôme!'",
        },
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_bob_pond",
                "from": "12:00",
                "to": "12:45",
                "mandatory": True,
                "rooms": {"pond": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_bob_evening_saloon",
                "from": "19:00",
                "to": "19:30",
                "mandatory": True,
                "rooms": {"saloon": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_bob_routine",
                "rooms": {"pier": 45, "bob_cabin": 35, "saloon": 20},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Jérôme… sagen Sie mir, dass wir heute endlich erfahren, was mit Marie geschehen ist.",
                "default": "Ich weiß nicht mehr, wem ich hier noch trauen kann.",
                "caught_stealing": {
                    "text": "Jérôme, nicht an {target}! Ich vertraue Ihnen doch!",
                },
                "caught_snooping": {
                    "text": "Was suchen Sie an {target}, Jérôme? Sagen Sie mir doch einfach, was Sie brauchen.",
                },
                "bob_body_reaction": {
                    "label": "Bob auf die Tote am Südstrand ansprechen",
                    "intent": "Ask Bob about the washed-up body at the south beach (when you know Lucie's photo).",
                    "keywords": ["tote am suedstrand", "tote am südstrand", "leiche", "tote", "ertrunkene", "dienstarmband", "schwarzes haar"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_lucie_body_inspected"},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_body_washed_up"},
                                    {"type": "knowledge", "value": "ep3_body_reported"},
                                ],
                            },
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_saw_lucie_photo"},
                                    {"type": "inventory", "item": "lucie_photo"},
                                ],
                            },
                        ],
                    },
                    "text": (
                        "Bob schüttelt verzweifelt den Kopf: „Das kann nicht Marie sein! "
                        "Schauen Sie sich das Dienstarmband und das kurze schwarze Haar an – "
                        "genau wie auf dem Foto von Lucie!“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_lucie_identified"},
                },
                "bob_body_reaction_no_photo": {
                    "label": "Bob auf die Tote am Südstrand ansprechen",
                    "intent": "Ask Bob about the washed-up body at the south beach (without Lucie's photo).",
                    "keywords": ["tote am suedstrand", "tote am südstrand", "leiche", "tote", "ertrunkene", "dienstarmband", "schwarzes haar"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_lucie_body_inspected"},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_body_washed_up"},
                                    {"type": "knowledge", "value": "ep3_body_reported"},
                                ],
                            },
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "knowledge", "value": "ep3_saw_lucie_photo"},
                                    {"type": "inventory", "item": "lucie_photo"},
                                ],
                                "not": True,
                            },
                        ],
                    },
                    "text": (
                        "Bob schüttelt vehement den Kopf: „Das kann nicht Marie sein, Jérôme! "
                        "Die Ertrunkene hat kurzes schwarzes Haar und trägt ein Dienstarmband – Marie hatte langes blondes Haar!“"
                    ),
                },
                "show_medaillon": {
                    "label": "Bob das goldene Medaillon zeigen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "medaillon"},
                    "show_item": "medaillon",
                    "keywords": ["medaillon", "amulett", "goldenes medaillon", "initialen"],
                    "intent": "Show Bob the golden M & B medallion found at the north beach.",
                    "text": (
                        "Bob starrt auf das goldene Medaillon mit den Initialen ‚M & B‘: „Das habe ich Marie selbst geschenkt! "
                        "Wenn es am Nordstrand im Sand lag, war sie nach dem Sturm dort draußen!“"
                    ),
                },
                "show_diamond": {
                    "label": "Bob den funkelnden Diamanten zeigen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "diamond"},
                    "show_item": "diamond",
                    "keywords": ["diamant", "edelstein", "juwel", "ohrring"],
                    "intent": "Show Bob the diamond found in Juste's hut.",
                    "text": (
                        "Bob runzelt die Stirn: „Aus Justes Hütte? Der gehört weder mir noch Marie – "
                        "trägt nicht einer der Seeleute von der Bamboo so einen Stein am Ohr?“"
                    ),
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette fragen",
                    "hidden": True,
                    "keywords": ["kassette", "geldkassette", "strongbox", "walassou", "pond"],
                    "text": "Diese Geldkassette lag im Gezeitenteich – und jetzt ist sie spurlos verschwunden!",
                },
                "hidden_dame": {
                    "label": "Nach den Briefen der Dame in Schwarz fragen",
                    "hidden": True,
                    "keywords": ["dame in schwarz", "briefe", "marie", "schmuggel"],
                    "text": "Ich habe drei Briefe von einer ‚Dame in Schwarz‘ erhalten… aber ich kann nicht glauben, dass Marie dahintersteckt.",
                },
                "hidden_shots": {
                    "label": "Nach den Schüssen fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep3_shots_fired"},
                    "keywords": ["schuesse", "schüsse", "schuss"],
                    "text": "Erst Juste tot, und dann Schüsse am Südstrand – diese Insel versinkt im Wahnsinn.",
                },
                "hidden_storm": {
                    "label": "Nach dem Sturm fragen",
                    "hidden": True,
                    "keywords": ["sturm", "zyklon", "unwetter"],
                    "text": "Bei diesem Sturm kommt hier kein Schiff weg.",
                },
            }
        },
    },
    {
        "id": "anton",
        "name": "Anton",
        "img": "face_anton",
        "aliases": ["anton"],
        "desc": "Erster Offizier der Brisban. Er wirkt nachdenklich und bedrückt.",
        "location": "anton_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anton, first mate of the Brisban. You suspect Captain Bruce killed Juste "
            "because of his prejudice, and you deny touching the strongbox in the pond. "
            "Never invent clues beyond your suspicion of Bruce."
        ),
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_anton_pond",
                "from": "12:00",
                "to": "12:45",
                "mandatory": True,
                "rooms": {"pond": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_anton_routine",
                "rooms": {"pier": 45, "corridor": 30, "saloon": 25},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Guten Tag, Monsieur Lange.",
                "default": "Diese ganze Geschichte hat mich um den Schlaf gebracht.",
                "caught_stealing": {
                    "text": "Legen Sie {target} wieder hin, Monsieur Lange. Ich dulde das nicht.",
                },
                "caught_snooping": {
                    "text": "Hände weg von {target}. Wenn Sie Fragen haben, stellen Sie sie mir offen.",
                },
                "anton_accuses_bruce": {
                    "label": "Anton fragen, wen er für Justes Mörder hält",
                    "intent": "Ask Anton whom he suspects of murdering old Juste.",
                    "keywords": ["justes moerder", "justes mörder", "wer hat juste", "moerder", "mörder", "verdacht", "juste", "bruce"],
                    "text": (
                        "Anton senkt die Stimme: „Wenn Sie mich fragen, war es Bruce. "
                        "Der Mann hasst Juste bis aufs Blut – fragen Sie ihn selbst, warum!“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_anton_accuses_bruce"},
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette fragen",
                    "hidden": True,
                    "keywords": ["kassette", "geldkassette", "strongbox", "gezeitenteich"],
                    "text": "Ich habe die Geldkassette nicht angerührt! Sie muss wieder zurückgesunken sein.",
                },
                "hidden_storm": {
                    "label": "Nach dem Sturm fragen",
                    "hidden": True,
                    "keywords": ["sturm", "zyklon", "unwetter"],
                    "text": "Der Luftdruck fällt rapide. Das gibt noch eine raue Nacht.",
                },
            }
        },
    },
    {
        "id": "anita",
        "name": "Anita",
        "img": "face_anita",
        "aliases": ["anita"],
        "desc": "Die temperamentvolle Gästehaus-Bewohnerin. Justes Tod hat sie sichtlich mitgenommen.",
        "location": "anita_room",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anita, outspoken and shaken by Juste's death. You remember Bruce drunkenly "
            "boasting about finding the Vargas brothers in the pirate cave. "
            "Stay sharp-tongued and never invent clues."
        ),
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_anita_beach",
                "from": "14:30",
                "to": "16:00",
                "mandatory": True,
                "rooms": {"south_beach": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_anita_routine",
                "rooms": {"saloon": 50, "anita_room": 30, "kitchen": 20},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Erst der arme Juste… ich will nur noch weg von dieser verfluchten Insel.",
                "default": "Diese ganze feine Gesellschaft hier hat Dreck am Stecken.",
                "caught_stealing": {
                    "text": "Haben Sie den Verstand verloren?! Legen Sie {target} sofort wieder hin!",
                },
                "caught_snooping": {
                    "text": "Weg von {target}, Detektiv! In meinem Zimmer haben Sie nichts zu suchen!",
                },
                "anita_cave_rumor": {
                    "label": "Anita nach der Piratenhöhle und Bruce fragen",
                    "intent": "Ask Anita about the pirate cave rumors and what Bruce boasted about the Vargas brothers.",
                    "keywords": ["piratenhoehle", "piratenhöhle", "vargas-brueder", "vargas-brüder", "vargas", "bruce", "hoehle", "höhle", "geruecht", "gerücht", "geprahlt"],
                    "text": (
                        "Anita schnaubt: „Eines Nachts, als er völlig betrunken war, prahlte Bruce "
                        "damit, er sei in der Höhle gewesen und habe dort die Vargas-Brüder gefunden!“"
                    ),
                    "effect": {"type": "learn", "fact": "ep3_anita_cave_rumor"},
                },
                "hidden_dame": {
                    "label": "Nach der Dame in Schwarz fragen",
                    "hidden": True,
                    "keywords": ["dame in schwarz", "briefe", "marie"],
                    "text": "Bob glaubt allen Ernstes, ich hätte diese lächerlichen Briefe geschrieben!",
                },
                "hidden_pirate_cave": {
                    "label": "Nach der Piratenhöhle fragen",
                    "hidden": True,
                    "keywords": ["brunnen", "versteck", "schatz"],
                    "text": "Fragen Sie Bruce nach den Vargas-Brüdern – im Rausch redet er zu viel.",
                },
                "hidden_storm": {
                    "label": "Nach dem Sturm fragen",
                    "hidden": True,
                    "keywords": ["sturm", "zyklon", "unwetter"],
                    "text": "Kaum wollen wir aufs nächste Boot, sperrt uns der Sturm wieder hier ein.",
                },
            }
        },
    },
    {
        "id": "sue",
        "name": "Sue",
        "img": "face_sue",
        "aliases": ["sue"],
        "desc": "Sues sonst so unbeschwertes Lachen ist heute wie weggewischt.",
        "location": "sue_room",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Sue, frightened by the murder and eager to leave Maupiti. "
            "You remember Juste pulling strange yellow algae out of the sea. "
            "Never invent clues or accuse anyone without evidence."
        ),
        "overrides": _gather_override(),
        "schedule": [
            {
                "id": "ep3_sue_beach",
                "from": "14:30",
                "to": "16:00",
                "mandatory": True,
                "rooms": {"south_beach": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep3_sue_routine",
                "rooms": {"saloon": 50, "sue_room": 30, "kitchen": 20},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Ich will mit dem ersten Boot fort von hier, Monsieur Lange…",
                "default": "Ich bekomme bei jedem Windstoß eine Gänsehaut.",
                "caught_stealing": {
                    "text": "Bitte nicht {target}, Monsieur Lange! Ich habe doch schon genug Angst!",
                },
                "caught_snooping": {
                    "text": "Lassen Sie {target} bitte zu – ich mag es nicht, wenn jemand in meinen Sachen sucht!",
                },
                "hidden_wig": {
                    "label": "Nach der blonden Perücke fragen",
                    "hidden": True,
                    "show_item": "wig",
                    "condition": {"type": "inventory", "item": "wig"},
                    "keywords": ["peruecke", "perücke", "blond", "algen", "juste"],
                    "text": "Juste hat am Tag vor seinem Tod seltsame gelbe Algen aus dem Meer gezogen – jetzt weiß ich, was es wirklich war!",
                },
                "hidden_body": {
                    "label": "Nach der Leiche am Südstrand fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep3_body_washed_up"},
                            {"type": "knowledge", "value": "ep3_body_reported"},
                        ],
                    },
                    "keywords": ["leiche", "lucie", "marie", "suedstrand", "südstrand"],
                    "text": "Ich traue mich gar nicht, den Strand noch einmal anzusehen…",
                },
                "hidden_storm": {
                    "label": "Nach dem Sturm fragen",
                    "hidden": True,
                    "keywords": ["sturm", "zyklon", "unwetter"],
                    "text": "Bleiben wir bloß alle drinnen im Salon, solange der Wind so tobt.",
                },
            }
        },
    },
]
