from __future__ import annotations

from engine.schema import NPCData

NPCS: list[NPCData] = [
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
            "You are Maguy, innkeeper on Maupiti Island. Night has fallen after the cyclone, "
            "and an anonymous letter for Anita has appeared in the saloon. "
            "Stay in character as a worried, devout innkeeper and do not speculate beyond what you observed in the saloon."
        ),
        "schedule": [
            {
                "id": "ep2_maguy_routine",
                "rooms": {"saloon": 65, "kitchen": 35},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Guten Abend, Monsieur Lange. Die Nacht legt sich über Maupiti, und im Haus liegt Spannung in der Luft.",
                "default": "Sehen Sie sich im Salon um – vorhin wurde hier ein seltsamer Brief für Anita abgelegt.",
                "arc_bamboo_heist": {
                    "label": "Mit Maguy über das zurückeroberte Piratenbuch und die Nacht sprechen",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {
                                "type": "tree_state",
                                "tree": "ep1b_bamboo_recovery",
                                "outcome": "recovered_from_bamboo",
                            },
                        ],
                    },
                    "text": (
                        "Gott sei Dank haben Sie das Piratenbuch von der Bamboo zurückgeholt! "
                        "Aber kaum kehrt Ruhe ein, finde ich im Salon diesen anonymen Brief an Anita. "
                        "Sehen Sie ihn sich genau an, bevor Mitternacht schlägt!"
                    ),
                    "effect": {"type": "learn", "fact": "ep2_maguy_night_briefed"},
                },
                "arc_bob_witness": {
                    "label": "Mit Maguy über Roys vereitelten Einbruch und die Nacht sprechen",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {
                                "type": "tree_state",
                                "tree": "ep1_roy_breakin",
                                "outcome": "bob_witness_key",
                            },
                        ],
                    },
                    "text": (
                        "Dass Kapitän Bob Roy rechtzeitig vor dem unversehrten Bücherschrank abgefangen hat, "
                        "war unser Glück – aber Roy kocht vor Wut. Und eben lag hier im Salon dieser anonyme "
                        "Brief für Anita. Sehen Sie ihn sich an!"
                    ),
                    "effect": {"type": "learn", "fact": "ep2_maguy_night_briefed"},
                },
                "arc_stealth_unknown": {
                    "label": "Mit Maguy über den unbekannten Einbrecher und die Nacht sprechen",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {
                                "type": "tree_state",
                                "tree": "ep1_roy_breakin",
                                "outcome": "stealth_book_only",
                            },
                        ],
                    },
                    "text": (
                        "Der Gedanke, dass der Einbrecher noch immer unerkannt unter uns herumschleicht, "
                        "lässt mir keine Ruhe. Zu allem Überfluss liegt im Salon ein anonymer Brief für Anita!"
                    ),
                    "effect": {"type": "learn", "fact": "ep2_maguy_night_briefed"},
                },
                "brief_night_fallback": {
                    "label": "Maguy nach den Ereignissen des Abends fragen",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo", "not": True},
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key", "not": True},
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "stealth_book_only", "not": True},
                        ],
                    },
                    "text": (
                        "Hier geht etwas Seltsames vor, Monsieur Lange. Jemand hat im Salon einen anonymen "
                        "Brief für Anita hinterlassen. Lesen Sie ihn unbedingt!"
                    ),
                    "effect": {"type": "learn", "fact": "ep2_maguy_night_briefed"},
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Ich habe für Marie heute Abend eine Kerze angezündet. "
                        "Je tiefer die Nacht wird, desto größer wird meine Angst um sie."
                    ),
                },
                "hidden_roy_exposed": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key"},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo"},
                        ],
                    },
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Dass Roy nach allem, was heute passiert ist, noch frei über die Insel schleicht, "
                        "macht mir Angst. Lassen Sie ihn heute Nacht nicht aus den Augen, Monsieur Lange!"
                    ),
                },
                "hidden_roy_unexposed": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key", "not": True},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo", "not": True},
                        ],
                    },
                    "keywords": ["roy"],
                    "text": (
                        "Dieser Roy von der Bamboo saß vorhin im Salon und hat kaum ein Wort gesagt. "
                        "Sein kalter Blick behagt mir überhaupt nicht."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris wirkt anständig, im Gegensatz zu dem Rest der Bamboo-Mannschaft. "
                        "Er steht oft draußen am Pier und raucht."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Kapitän Bruce hat sich heute Abend kaum blicken lassen. "
                        "Mir ist es recht, wenn er auf seinem Kutter bleibt."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Seit die Bamboo nach dem Zyklon hier angelegt hat, liegt Unheil über unserem Haus. "
                        "Vor dem Sturm war Maupiti ein ruhiger Ort."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Auf der Brisban brennt noch immer Licht. Kapitän Bob und seine Leute "
                        "kommen heute Nacht wohl ebenso wenig zur Ruhe wie wir."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob"],
                    "text": (
                        "Der arme Bob ist völlig aufgelöst. Er wandert zwischen seiner Kajüte, dem Pier "
                        "und meinem Salon hin und her, als könnte er Marie so herbeizwingen."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "keywords": ["anita"],
                    "text": (
                        "Anita hat sich in ihr Zimmer zurückgezogen und lässt kaum jemanden an sich heran. "
                        "Ich mache mir Sorgen, was dieser anonyme Brief für sie bedeutet."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Juste sitzt bei Einbruch der Nacht in seiner Hütte. "
                        "Manchmal murmelt er von alten Flüchen, aber ein frommes Gebet hilft da mehr."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Dieses alte Piratenbuch gehörte zu den wenigen Dingen, die Marie wirklich hütete. "
                        "Wenn darin von einem Brunnen und dem Gezeitenteich die Rede ist, "
                        "hat das sicher einen ernsten Grund."
                    ),
                },
                "hidden_piano": {
                    "label": "Nach dem Klavier im Salon fragen",
                    "hidden": True,
                    "keywords": ["klavier", "piano", "fluegel", "flügel"],
                    "text": (
                        "Das alte Klavier steht seit Jahren hier im Salon. Seit Marie verschwunden ist, "
                        "hat niemand mehr darauf gespielt – umso seltsamer, dass sich heute Abend "
                        "einige Leute auffällig dafür interessieren."
                    ),
                },
                "hidden_letter_before": {
                    "label": "Nach dem anonymen Brief fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {"type": "inventory", "item": "anita_anonymous_letter", "not": True},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Ja, hier im Salon wurde vorhin ein anonymer Brief für Anita abgelegt. "
                        "Ich habe ihn nicht angerührt – sehen Sie ihn sich bitte selbst an!"
                    ),
                },
                "hidden_letter_after": {
                    "label": "Nach dem anonymen Brief und dem Treffen am Brunnen fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
                            {"type": "inventory", "item": "anita_anonymous_letter"},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Um Mitternacht allein zum alten Brunnen – das riecht nach einer Falle, Monsieur Lange! "
                        "Anita darf auf keinen Fall ungeschützt dorthin gehen."
                    ),
                },
                "hidden_well_before": {
                    "label": "Nach dem alten Brunnen fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {"type": "inventory", "item": "anita_anonymous_letter", "not": True},
                        ],
                    },
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Der alte Brunnen liegt draußen im Dunkeln. Bei Nacht geht dort niemand freiwillig hin, "
                        "wenn es nicht unbedingt sein muss."
                    ),
                },
                "hidden_well_after": {
                    "label": "Nach dem alten Brunnen um Mitternacht fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
                            {"type": "inventory", "item": "anita_anonymous_letter"},
                        ],
                    },
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Der alte Brunnen ist abgelegen und von Schatten umgeben. "
                        "Wenn jemand Anita Punkt Mitternacht dorthin bestellt, führt er nichts Gutes im Schilde."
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
        "desc": "Seemann auf der Bamboo. In der Dunkelheit wirkt sein Blick noch kälter als am Tag.",
        "location": "pier",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Roy, a calculating sailor aboard the Bamboo. Depending on how Episode 1 went, "
            "you are either openly hostile toward Jerome or feign innocence. "
            "Never confess to stealing Marie's book or attacking Jerome, and never reveal your plans for tonight."
        ),
        "schedule": [
            {
                "id": "ep2_roy_routine",
                "rooms": {"pier": 40, "saloon": 30, "roy_cabin": 30},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Die Nacht auf einer kleinen Insel hat viele Schatten, Monsieur Lange.",
                "default": "Kümmern Sie sich um Ihre eigenen Angelegenheiten.",
                "confront_exposed": {
                    "label": "Roy auf den Vorfall in Maries Zimmer ansprechen",
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key"},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo"},
                        ],
                    },
                    "text": (
                        "Sie schnüffeln eindeutig zu viel herum, Detektiv. Kommen Sie mir heute Nacht "
                        "nicht noch einmal in die Quere!"
                    ),
                },
                "feigned_innocence": {
                    "label": "Roy nach den Ereignissen des Tages fragen",
                    "condition": {
                        "type": "tree_state",
                        "tree": "ep1_roy_breakin",
                        "outcome": "stealth_book_only",
                    },
                    "text": (
                        "Ein Einbruch im Gästehaus? Klingt nach Problemen der Landratten. "
                        "Ich war den ganzen Nachmittag mit Reparaturen beschäftigt."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Immer noch diese Geschichte um Marie? "
                        "Vielleicht wollte sie von dieser Insel einfach nur weg."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris steht die halbe Nacht am Pier und qualmt. "
                        "Er sollte lieber schlafen, statt sich in Dinge einzumischen, die ihn nichts angehen."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Bruce bleibt heute Nacht in seiner Kabine. "
                        "Kapitäne mögen keine ungebetenen Gäste nach Sonnenuntergang."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Die Bamboo liegt ruhig vertäut am Pier. "
                        "Mehr gibt es über unseren Kutter heute Nacht nicht zu sagen."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Diese weiße Luxusjacht passt hierher wie ein Haifisch ins Planschbecken. "
                        "Bob und seine Leute halten sich für etwas Besseres."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob"],
                    "text": (
                        "Bob läuft herum wie ein angeschossener Hund. "
                        "Wenn er klug ist, bleibt er heute Nacht auf seiner Jacht."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Die alte Wirtin sieht überall Gespenster. "
                        "Kein Wunder, dass in ihrem Haus alle nervös sind."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "keywords": ["anita"],
                    "text": (
                        "Eine scharfe Zunge hat sie, diese Anita. "
                        "Manchmal redet sie sich damit noch selbst um Kopf und Kragen."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Fischer? Der glaubt an Geister im Wasser. "
                        "Auf sein Gerede gebe ich nichts."
                    ),
                },
                "hidden_pirates_book_exposed": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key"},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo"},
                        ],
                    },
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Sie haben Ihren verdammten Schmöker doch wieder, Monsieur Lange. "
                        "Bilden Sie sich bloß nicht ein, dass Sie damit irgendetwas beweisen können."
                    ),
                },
                "hidden_pirates_book_unexposed": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key", "not": True},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo", "not": True},
                        ],
                    },
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Ein Piratenbuch? Ich habe keine Ahnung, wovon Sie reden, Detektiv."
                    ),
                },
                "hidden_piano": {
                    "label": "Nach dem Klavier im Salon fragen",
                    "hidden": True,
                    "keywords": ["klavier", "piano", "fluegel", "flügel"],
                    "text": (
                        "Ein verstaubtes altes Klavier im Salon? "
                        "Was sollte mich an diesem Möbelstück schon interessieren?"
                    ),
                },
                "hidden_letter": {
                    "label": "Nach dem anonymen Brief fragen",
                    "hidden": True,
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Ein anonymer Brief? Auf dieser Insel schreibt offenbar jeder irgendwelche Zettel. "
                        "Ich habe damit nichts zu tun."
                    ),
                },
                "hidden_well": {
                    "label": "Nach dem alten Brunnen fragen",
                    "hidden": True,
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Der alte Brunnen liegt im Finstern. "
                        "Wer sich dort um Mitternacht herumtreibt, sucht wohl Ärger."
                    ),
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
            "You are Chris, crewman on the Bamboo. You watch Roy closely at night. "
            "Keep your replies brief and cautious, and do not invent events or clues outside what you observed."
        ),
        "schedule": [
            {
                "id": "ep2_chris_routine",
                "rooms": {"pier": 55, "chris_cabin": 45},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Ruhige Nacht nach dem Sturm – zu ruhig, wenn Sie mich fragen.",
                "default": "Halten Sie die Augen offen, Monsieur Lange.",
                "remember_bamboo_help": {
                    "label": "Chris nach Roy und den Vorgängen im Salon fragen",
                    "condition": {
                        "type": "tree_state",
                        "tree": "ep1b_bamboo_recovery",
                        "outcome": "recovered_from_bamboo",
                    },
                    "text": (
                        "Seit Sie das Buch aus seiner Kabine geholt haben, ist Roy wie ausgewechselt. "
                        "Eben starrte er durch das Fenster immer wieder auf das alte Klavier im Salon."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Alle reden nur noch von Marie. Bei diesem ganzen Geheimniskram auf der Insel "
                        "habe ich kein gutes Gefühl."
                    ),
                },
                "hidden_roy_exposed": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key"},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo"},
                        ],
                    },
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Roy kocht innerlich vor Wut, auch wenn er es sich kaum anmerken lässt. "
                        "Nähern Sie sich ihm heute Nacht lieber nicht ohne Zeugen, Monsieur Lange."
                    ),
                },
                "hidden_roy_unexposed": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key", "not": True},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo", "not": True},
                        ],
                    },
                    "keywords": ["roy"],
                    "text": (
                        "Roy schleicht heute Nacht unruhig zwischen dem Pier und dem Salon hin und her. "
                        "Irgendetwas beschäftigt ihn gewaltig."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Kapitän Bruce hat sich in seiner Kabine eingeschlossen. "
                        "Bei ihm brennt nur noch eine kleine Funzel."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Auf der Bamboo knarren nachts die Planken und Taue. "
                        "Trotzdem habe ich das Gefühl, dass hier an Bord heute noch niemand schläft."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Drüben auf der Brisban ist es still, aber Kapitän Bob läuft alle paar Minuten "
                        "an Deck auf und ab."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob"],
                    "text": (
                        "Kapitän Bob sieht aus, als hätte er seit zwei Tagen kein Auge zugetan. "
                        "Die Sorge um Marie frisst ihn auf."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Im Salon bei Madame Maguy brennt noch Licht. "
                        "Für eine sonst so ruhige Insel ist heute Nacht viel Bewegung."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "keywords": ["anita"],
                    "text": (
                        "Ich habe Anita vorhin nur kurz gesehen. Sie wirkte angespannt und "
                        "wollte mit niemandem reden."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Juste traut sich nach Einbruch der Dunkelheit kaum vor seine Hütte. "
                        "Er meint, diese Nacht bringe Unglück."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Was auch immer in diesem Piratenbuch steht – Roy war wie besessen davon. "
                        "Behalten Sie es gut bei sich, Monsieur Lange."
                    ),
                },
                "hidden_piano_bamboo": {
                    "label": "Nach dem Klavier im Salon fragen",
                    "hidden": True,
                    "condition": {
                        "type": "tree_state",
                        "tree": "ep1b_bamboo_recovery",
                        "outcome": "recovered_from_bamboo",
                    },
                    "keywords": ["klavier", "piano", "fluegel", "flügel"],
                    "text": (
                        "Wie gesagt: Roy hat vorhin durch das Fenster immer wieder auf das alte Klavier "
                        "im Salon gestarrt. Als würde er dort etwas suchen oder erwarten."
                    ),
                },
                "hidden_piano_other": {
                    "label": "Nach dem Klavier im Salon fragen",
                    "hidden": True,
                    "condition": {
                        "type": "tree_state",
                        "tree": "ep1b_bamboo_recovery",
                        "outcome": "recovered_from_bamboo",
                        "not": True,
                    },
                    "keywords": ["klavier", "piano", "fluegel", "flügel"],
                    "text": (
                        "Das alte Klavier im Salon? Ich habe vorhin jemanden vor dem Salonfenster "
                        "gesehen, der hineinstarrte – in der Dunkelheit konnte ich aber nicht genau erkennen, wer es war."
                    ),
                },
                "hidden_letter_before": {
                    "label": "Nach dem anonymen Brief fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {"type": "inventory", "item": "anita_anonymous_letter", "not": True},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Ein Brief? Tut mir leid, Monsieur Lange, davon habe ich hier draußen am Pier "
                        "nichts mitbekommen."
                    ),
                },
                "hidden_letter_after": {
                    "label": "Nach dem anonymen Brief an Anita fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
                            {"type": "inventory", "item": "anita_anonymous_letter"},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Jemand lockt Anita mitten in der Nacht nach draußen? "
                        "Das klingt überhaupt nicht gut, Monsieur Lange. Seien Sie wachsam."
                    ),
                },
                "hidden_well": {
                    "label": "Nach dem alten Brunnen fragen",
                    "hidden": True,
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Den alten Brunnen kenne ich nur vom Vorbeigehen. "
                        "Nachts sieht man dort keine drei Schritte weit."
                    ),
                },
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
        "personality": (
            "You are Anita, staying at Maguy's guesthouse. You are unsettled by an anonymous note inviting you to the well at midnight. "
            "Stay sharp-tongued and guarded, and do not invent who wrote the note."
        ),
        "schedule": [
            {
                "id": "ep2_anita_routine",
                "rooms": {"anita_room": 60, "saloon": 40},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Was wollen Sie um diese Uhrzeit noch, Detektiv?",
                "default": "Wenn mir jemand eine Nachricht hinterlässt, soll er den Mut haben, sie zu unterschreiben.",
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Marie war naiv, sich auf jemanden wie Kapitän Bob einzulassen. "
                        "Trotzdem wünsche ich ihr nicht, was ihr offenbar zugestoßen ist."
                    ),
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Dieser Roy von der Bamboo ist mir von Anfang an zuwider gewesen. "
                        "Ein Mann mit eisigen Augen, der niemandem in die Seele schauen lässt."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris wirkt harmloser als seine Kameraden, aber am Ende stecken Seeleute "
                        "doch immer unter einer Decke."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Bruce ist ein grober Klotz mit einem schlechten Gewissen, wenn Sie mich fragen."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Seit dieser Fischkutter am Pier liegt, ist der Frieden auf Maupiti vorbei."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Reiche Männer auf weißen Jachten denken, sie könnten sich auf jeder Insel "
                        "alles erlauben. Die Brisban macht da keine Ausnahme."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob"],
                    "text": (
                        "Bob spielt den verzweifelten Liebhaber, aber ich traue seiner Eifersucht "
                        "keinen Meter über den Weg."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Maguy betet für Ordnung und Moral, merkt aber gar nicht, was unter ihrem "
                        "eigenen Dach alles vor sich geht."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Juste steckt in seinem Aberglauben fest. "
                        "Geister sind es ganz sicher nicht, die auf dieser Insel ihr Spiel treiben."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Ich interessiere mich nicht für verstaubte Piratengeschichten. "
                        "Wenn alle so versessen auf dieses Buch sind, steckt vermutlich Geld oder Erpressung dahinter."
                    ),
                },
                "hidden_piano": {
                    "label": "Nach dem Klavier im Salon fragen",
                    "hidden": True,
                    "keywords": ["klavier", "piano", "fluegel", "flügel"],
                    "text": (
                        "Das Klavier im Salon ist völlig verstimmt – genau wie die Nerven aller "
                        "Menschen in diesem Haus heute Nacht."
                    ),
                },
                "hidden_letter_before": {
                    "label": "Nach dem anonymen Brief fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {"type": "inventory", "item": "anita_anonymous_letter", "not": True},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Ich lasse mir von niemandem feige Botschaften zustecken – "
                        "erst recht nicht anonym im Schutz der Dunkelheit."
                    ),
                },
                "hidden_letter_after": {
                    "label": "Nach dem anonymen Brief für Anita fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
                            {"type": "inventory", "item": "anita_anonymous_letter"},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Dieses feige Gekritzel, das mich um Mitternacht zum alten Brunnen locken soll? "
                        "Ich wüsste zu gern, wer glaubt, mich mit Maries Namen ködern zu können."
                    ),
                },
                "hidden_well_before": {
                    "label": "Nach dem alten Brunnen fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {"type": "inventory", "item": "anita_anonymous_letter", "not": True},
                        ],
                    },
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Was soll ich mitten in der Nacht am alten Brunnen wollen, Detektiv? "
                        "Dort draußen gibt es nur Dunkelheit und Mücken."
                    ),
                },
                "hidden_well_after": {
                    "label": "Nach dem Treffen am alten Brunnen um Mitternacht fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
                            {"type": "inventory", "item": "anita_anonymous_letter"},
                        ],
                    },
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Punkt Mitternacht allein am alten Brunnen – so naiv bin ich nicht, Monsieur Lange. "
                        "Aber wenn dort wirklich die Wahrheit über Marie ans Licht kommt, lässt es mir keine Ruhe."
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
        "desc": "Kapitän der Jacht Brisban. Er wirkt aufgewühlt und angespannt.",
        "location": "bob_cabin",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Bob, captain of the Brisban, pacing nervously through the night while worrying about Marie. "
            "Stay focused on finding Marie and never invent new suspects or evidence."
        ),
        "schedule": [
            {
                "id": "ep2_bob_routine",
                "rooms": {"bob_cabin": 50, "saloon": 30, "pier": 20},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Noch immer keine Spur von Marie, Jérôme… diese Nacht wird endlos.",
                "default": "Wir müssen bis zum Morgen herausfinden, wer hinter all dem steckt.",
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Marie ist alles für mich, Jérôme. Ich halte diesen Gedanken kaum aus, "
                        "dass sie irgendwo da draußen in der Dunkelheit ist."
                    ),
                },
                "hidden_roy_exposed": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key"},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo"},
                        ],
                    },
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Dieser Roy hat sich an Maries Sachen vergriffen! "
                        "Wenn er ihr auch nur ein Haar gekrümmt hat, vergesse ich mich, Jérôme!"
                    ),
                },
                "hidden_roy_unexposed": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "outcome": "bob_witness_key", "not": True},
                            {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo", "not": True},
                        ],
                    },
                    "keywords": ["roy"],
                    "text": (
                        "Dieser schweigsame Seemann von der Bamboo geht mir auf die Nerven. "
                        "Er schleicht hier herum, als würde er etwas abpassen."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris von der Bamboo scheint wenigstens noch ein Gewissen zu haben. "
                        "Mehr kann ich über diese Crew nicht sagen."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Bruce tut so, als ginge ihn das alles nichts an, dabei ankert sein Kutter "
                        "genau zur rechten Zeit hier vor Maupiti."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Die Bamboo ist mir unheimlich. Seit der Kutter im Hafen liegt, "
                        "stimmt hier nichts mehr."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Die Brisban ist bereit zum Auslaufen, sobald ich Marie zurückhabe. "
                        "Vorher verlasse ich diese Insel nicht."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Maguy hat ein gutes Herz und sorgt sich ehrlich um Marie. "
                        "Ohne sie wären wir hier völlig verloren."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "keywords": ["anita"],
                    "text": (
                        "Anita kann einem mit ihrem Sarkasmus den letzten Nerv rauben, "
                        "aber wenn sie in Gefahr schwebt, dürfen wir sie nicht allein lassen."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Fischer redet nur in Rätseln. "
                        "Für Aberglauben habe ich heute Nacht keinen Kopf, Jérôme."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Marie hat manchmal abends in diesem alten Buch über Piraten geblättert. "
                        "Dass darin Hinweise auf einen Brunnen und den Gezeitenteich stehen sollen, "
                        "lässt mir keine Ruhe."
                    ),
                },
                "hidden_piano": {
                    "label": "Nach dem Klavier im Salon fragen",
                    "hidden": True,
                    "keywords": ["klavier", "piano", "fluegel", "flügel"],
                    "text": (
                        "Marie mochte das alte Klavier im Salon. "
                        "Heute Abend schnürt es mir die Kehle zu, wenn ich es nur ansehe."
                    ),
                },
                "hidden_letter_before": {
                    "label": "Nach dem anonymen Brief fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed", "not": True},
                            {"type": "inventory", "item": "anita_anonymous_letter", "not": True},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Noch ein Brief? Seit dem Erpresserbrief um Marie dreht sich mir bei jedem "
                        "unbekannten Zettel der Magen um."
                    ),
                },
                "hidden_letter_after": {
                    "label": "Nach dem anonymen Brief an Anita fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
                            {"type": "inventory", "item": "anita_anonymous_letter"},
                        ],
                    },
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Jemand lockt Anita mit Maries Namen um Mitternacht zum alten Brunnen?! "
                        "Jérôme, das muss eine Falle sein – oder derjenige weiß wirklich, wo Marie ist!"
                    ),
                },
                "hidden_well": {
                    "label": "Nach dem alten Brunnen fragen",
                    "hidden": True,
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Wenn beim alten Brunnen um Mitternacht etwas passiert, "
                        "müssen wir vorbereitet sein, Jérôme."
                    ),
                },
            }
        },
    },
    {
        "id": "juste",
        "name": "Juste",
        "img": "face_juste",
        "aliases": ["juste", "fischer"],
        "desc": "Ein alter, abergläubischer Fischer von Maupiti.",
        "location": "juste_hut",
        "behavior_id": "routine",
        "speed": 1.0,
        "personality": (
            "You are Juste, old fisherman of Maupiti. You fear dark omens during the night of Day 1. "
            "Speak in superstitious, cryptic warnings and do not invent concrete plot facts."
        ),
        "schedule": [
            {
                "id": "ep2_juste_routine",
                "rooms": {"juste_hut": 70, "in_front_of_justes": 30},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Schließen Sie die Türen, Monsieur – heute Nacht geht etwas Böses über die Insel.",
                "default": "Der Gezeitenteich spricht erst bei Ebbe, aber die Geister wachen schon jetzt.",
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Das Mädchen hat nach Schatten gegriffen, die älter sind als diese Insel. "
                        "Die Nacht gibt nicht leicht zurück, was sie verschlungen hat."
                    ),
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Der Mann mit den kalten Augen trägt keinen Frieden in sich. "
                        "Gehen Sie ihm im Dunkeln aus dem Weg, Monsieur."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Der junge Raucher am Pier fürchtet das Wasser nicht, aber er fürchtet seine eigenen Kameraden."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "keywords": ["bruce", "kapitaen bruce", "kapitän bruce"],
                    "text": (
                        "Der Kapitän der Bamboo hat den Blick eines Mannes, der vor etwas flieht."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff"],
                    "text": (
                        "Der Zyklon hat diesen Kutter nicht zufällig an unsere Küste gespült. "
                        "Manches Schiff bringt den Sturm erst an Land."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Weißes Holz und stolze Segel schützen niemanden vor dem, was unter der Oberfläche lauert."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob"],
                    "text": (
                        "Liebe und Eifersucht brennen in diesem Mann wie ein Feuer im Wind. "
                        "Solche Männer hören die Warnungen des Meeres nicht."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "keywords": ["maguy", "wirtin", "gaestehaus", "gästehaus", "salon"],
                    "text": (
                        "Madame Maguy betet viel, doch heute Nacht reichen Gebete allein nicht aus, "
                        "um ihr Haus zu schützen."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "keywords": ["anita"],
                    "text": (
                        "Die Frau mit der scharfen Zunge lacht über alte Zeichen – "
                        "bis die Dunkelheit ihren Namen ruft."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Alte Worte auf Papier wecken manchmal Dinge, die besser geschlafen hätten. "
                        "Vom Gezeitenteich und vom Brunnen spricht man in diesen Nächten nur leise."
                    ),
                },
                "hidden_piano": {
                    "label": "Nach dem Klavier fragen",
                    "hidden": True,
                    "keywords": ["klavier", "piano", "fluegel", "flügel"],
                    "text": (
                        "Wenn in einer solchen Nacht eine Saite klingt, dann nicht durch den Wind."
                    ),
                },
                "hidden_letter": {
                    "label": "Nach dem anonymen Brief fragen",
                    "hidden": True,
                    "keywords": ["brief", "zettel", "nachricht", "anonymer brief", "anonymer zettel"],
                    "text": (
                        "Botschaften ohne Namen sind wie Flaschenpost aus tiefer See: "
                        "Man weiß nie, wer sie geschickt hat, bis es zu spät ist."
                    ),
                },
                "hidden_well": {
                    "label": "Nach dem alten Brunnen und dem Gezeitenteich fragen",
                    "hidden": True,
                    "keywords": ["brunnen", "alter brunnen", "mitternacht", "gezeitenteich"],
                    "text": (
                        "Der alte Brunnen und der Gezeitenteich sind heute Nacht keine Orte für Lebende. "
                        "Bleiben Sie wachsam, wenn die zwölfte Stunde schlägt."
                    ),
                },
            }
        },
    },
]
