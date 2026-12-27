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
        "can_open_doors": True,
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
                "default": "Diese Nacht hat zu viele Schatten, Monsieur Lange. Fragen Sie ruhig konkret nach, wenn Sie etwas herausgefunden haben.",
                "caught_stealing": {
                    "text": "Aber Monsieur Lange! Nicht in dieser Nacht – legen Sie {target} sofort wieder hin!",
                },
                "caught_snooping": {
                    "text": "In meinem Salon wird nicht heimlich an {target} herumgeschnüffelt, Monsieur Lange.",
                },
                "arc_bamboo_heist": {
                    "label": "Mit Maguy über das zurückeroberte Piratenbuch und die Nacht sprechen",
                    "intent": "Talk to Maguy about the recovered pirate book and what is happening tonight.",
                    "keywords": ["zurueckerobert", "zurückerobert", "piratenbuch", "anonymer brief", "abend", "nacht", "brief", "hilfe"],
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
                    "intent": "Talk to Maguy about Bob catching Roy and the events of the night.",
                    "keywords": ["vereitelt", "buecherschrank", "bücherschrank", "anonymer brief", "abend", "nacht", "brief", "einbruch"],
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
                    "intent": "Talk to Maguy about the unknown burglar and the events of the night.",
                    "keywords": ["unbekannter einbrecher", "anonymer brief", "einbrecher", "abend", "nacht", "brief", "einbruch"],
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
                    "intent": "Ask Maguy what is going on tonight and about the anonymous letter.",
                    "keywords": ["ereignisse des abends", "was ist los", "anonymer brief", "abend", "nacht", "brief", "passiert", "hilfe"],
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
                "report_juste_murder": {
                    "label": "Maguy von Justes Tod berichten",
                    "intent": "Report old Juste's murder to Maguy.",
                    "keywords": ["juste ist tot", "juste ermordet", "mord an juste", "juste", "ermordet", "mord", "leiche", "tot"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_juste_murdered"},
                            {"type": "knowledge", "value": "ep2_reported_juste_murder", "not": True},
                        ],
                    },
                    "text": (
                        "Barmherziger Gott – der alte Juste ist tot?! Erst Marie, dann der Einbruch, und jetzt "
                        "ein Mord auf unserer Insel… Monsieur Lange, wir dürfen niemanden mehr aus den Augen lassen!"
                    ),
                    "effect": {"type": "learn", "fact": "ep2_reported_juste_murder"},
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
                        "Chris wirkt anständig, im Gegensatz zum Rest der Bamboo-Mannschaft. "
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
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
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
                "hidden_code_sheet_found": {
                    "label": "Nach dem verschlüsselten Code im Klavier fragen",
                    "hidden": True,
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "inventory", "item": "code_sheet_1"},
                            {"type": "knowledge", "value": "ep2_roy_stole_code1", "not": True},
                            {"type": "knowledge", "value": "ep2_roy_missed_code1", "not": True},
                        ],
                    },
                    "keywords": ["code", "chiffre", "buchstaben", "resonanzfach"],
                    "text": (
                        "In meinem alten Klavier steckte ein verschlüsselter Zettel? "
                        "Kein Wunder, dass heute Abend so viele Blicke auf dem Salon lagen – "
                        "bewahren Sie ihn gut auf, Monsieur Lange!"
                    ),
                },
                "hidden_code_sheet_roy": {
                    "label": "Nach Roys Suche am Klavier fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_roy_stole_code1"},
                            {"type": "knowledge", "value": "ep2_roy_missed_code1"},
                        ],
                    },
                    "keywords": ["code", "chiffre", "buchstaben", "resonanzfach"],
                    "text": (
                        "Dieses verdächtige Klicken am Klavier – das war also Roy, der nach einem "
                        "verschlüsselten Code gesucht hat! Was für ein Treiben unter meinem Dach!"
                    ),
                },
                "hidden_anita_well_reaction": {
                    "label": "Nach dem Vorfall am alten Brunnen fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_witnessed_anita_well"},
                            {"type": "knowledge", "value": "ep2_anita_went_to_well"},
                            {"type": "knowledge", "value": "ep2_anita_well_questioned"},
                        ],
                    },
                    "keywords": ["rascheln", "gebuesch", "gebüsch", "falle", "schatten"],
                    "text": (
                        "Gott sei Dank ist Anita heil zurückgekehrt! Wenn sich im Gebüsch am Brunnen "
                        "wirklich jemand versteckt hat, müssen wir heute Nacht doppelt vorsichtig sein."
                    ),
                },
                "hidden_diamond": {
                    "label": "Nach dem Diamanten fragen",
                    "hidden": True,
                    "show_item": "diamond",
                    "condition": {"type": "inventory", "item": "diamond"},
                    "keywords": ["diamant", "edelstein", "juwel"],
                    "text": (
                        "Ein echter Diamant?! So etwas Kostbares gibt es bei uns Inselbewohnern nicht – "
                        "der muss von jemandem aus dem Gästehaus oder von den Schiffen stammen."
                    ),
                },
                "hidden_medaillon": {
                    "label": "Nach dem goldenen Medaillon fragen",
                    "hidden": True,
                    "show_item": "medaillon",
                    "condition": {"type": "inventory", "item": "medaillon"},
                    "keywords": ["medaillon", "amulett", "anhaenger", "anhänger", "initialen"],
                    "text": (
                        "Das ist Maries goldenes Medaillon mit den Initialen „M & B“! "
                        "Dass Sie es am Nordstrand gefunden haben, lässt mir das Blut in den Adern gefrieren."
                    ),
                },
                "hidden_anton_saw_roy": {
                    "label": "Nach Antons Beobachtung nahe Justes Hütte fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_anton_bribed"},
                    "keywords": [
                        "bestechung",
                        "bestochen",
                        "justes huette",
                        "justes hütte",
                        "huette",
                        "hütte",
                        "rueckweg",
                        "rückweg",
                    ],
                    "text": (
                        "Anton hat Roy mitten in der Nacht nahe Justes Hütte gesehen? "
                        "Lieber Himmel, dieser Mann bringt wirklich Unglück über unsere Insel!"
                    ),
                },
                "hidden_anton_sue_overheard": {
                    "label": "Nach dem heimlichen Treffen von Anton und Sue fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_overheard_anton_sue"},
                    "keywords": ["anton", "sue", "fluestern", "flüstern", "verabredung"],
                    "text": (
                        "In Sues Zimmer wurde mitten in der Nacht getuschelt – mit dem Ersten Offizier "
                        "der Brisban?! Was für Geheimnisse verbergen diese beiden vor uns?"
                    ),
                },
                "hidden_lantern_north_beach": {
                    "label": "Nach der Laterne Richtung Nordstrand fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_sue_bribed"},
                    "keywords": ["laterne", "nordstrand", "lichtschein"],
                    "text": (
                        "Eine einsame Laterne um zwei Uhr morgens auf dem Weg zum Nordstrand… "
                        "was haben diese Leute nur im Schilde, Monsieur Lange?"
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und der Inschrift Walassou fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift"],
                    "text": (
                        "Walassou… diesen Namen habe ich als Kind manchmal von den Alten gehört. "
                        "Bei Ebbe gibt der Gezeitenteich Dinge frei, die lange verborgen lagen."
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Der arme alte Juste ermordet in seiner eigenen Hütte… "
                        "Monsieur Lange, unter uns geht ein Mörder um!"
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
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Roy, a calculating sailor aboard the Bamboo. Depending on how Episode 1 went, "
            "you are either openly hostile toward Jerome or feign innocence. "
            "Never confess to stealing Marie's book or attacking Jerome, and never reveal your plans for tonight."
        ),
        "overrides": [
            {
                "id": "ep2_roy_piano_heist_override",
                "priority": 90,
                "concealed_name": "Eine dunkle Gestalt",
                "target": "saloon",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "time_of_day", "from": "23:00", "to": "23:30"},
                        {"type": "knowledge", "value": "ep2_roy_stole_code1", "not": True},
                        {"type": "knowledge", "value": "ep2_roy_missed_code1", "not": True},
                    ],
                },
            },
            {
                "id": "ep2_roy_piano_retreat_override",
                "priority": 85,
                "concealed_name": "Eine dunkle Gestalt",
                "target": "pier",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "time_of_day", "from": "23:00", "to": "23:35"},
                        {
                            "type": "any",
                            "conditions": [
                                {"type": "knowledge", "value": "ep2_roy_stole_code1"},
                                {"type": "knowledge", "value": "ep2_roy_missed_code1"},
                            ],
                        },
                        {
                            "type": "any",
                            "conditions": [
                                {"type": "npc_location", "npc": "roy", "location": "saloon"},
                                {"type": "npc_location", "npc": "roy", "location": "in_front_of_maguys"},
                            ],
                        },
                    ],
                },
            },
            {
                "id": "ep2_roy_murder_approach",
                "priority": 90,
                "concealed_name": "Eine dunkle Gestalt",
                "target": "in_front_of_justes",
                "condition": {"type": "time_of_day", "from": "01:15", "to": "01:45"},
            },
            {
                "id": "ep2_roy_murder_beach_cleanup",
                "priority": 85,
                "concealed_name": "Eine dunkle Gestalt",
                "target": "north_beach",
                "condition": {"type": "time_of_day", "from": "01:45", "to": "02:15"},
            },
            {
                "id": "ep2_roy_pond_heist",
                "priority": 90,
                "concealed_name": "Eine dunkle Gestalt",
                "target": "pond",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "time_of_day", "from": "05:30", "to": "06:30"},
                        {"type": "knowledge", "value": "ep2_roy_took_strongbox", "not": True},
                        {"type": "knowledge", "value": "ep2_player_took_strongbox", "not": True},
                    ],
                },
            },
            {
                "id": "ep2_roy_pond_retreat",
                "priority": 85,
                "concealed_name": "Eine dunkle Gestalt",
                "target": "pier",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "time_of_day", "from": "05:30", "to": "06:40"},
                        {
                            "type": "any",
                            "conditions": [
                                {"type": "knowledge", "value": "ep2_roy_took_strongbox"},
                                {"type": "knowledge", "value": "ep2_player_took_strongbox"},
                            ],
                        },
                        {
                            "type": "any",
                            "conditions": [
                                {"type": "npc_location", "npc": "roy", "location": "pond"},
                                {"type": "npc_location", "npc": "roy", "location": "in_front_of_justes"},
                            ],
                        },
                    ],
                },
            },
        ],
        "schedule": [
            {
                "id": "ep2_roy_piano_heist",
                "from": "23:00",
                "to": "23:30",
                "mandatory": True,
                "rooms": {"saloon": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep2_roy_midnight_prowl",
                "from": "01:15",
                "to": "02:15",
                "mandatory": True,
                "rooms": {"in_front_of_justes": 50, "north_beach": 50},
                "stay_minutes": 5,
            },
            {
                "id": "ep2_roy_low_tide_pond",
                "from": "05:30",
                "to": "06:30",
                "mandatory": True,
                "rooms": {"pond": 100},
                "stay_minutes": 10,
            },
            {
                "id": "ep2_roy_routine",
                "rooms": {"pier": 40, "saloon": 30, "roy_cabin": 30},
                "stay_minutes": 4,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Die Nacht auf einer kleinen Insel hat viele Schatten, Monsieur Lange.",
                "default": "Kümmern Sie sich um Ihre eigenen Angelegenheiten.",
                "caught_stealing": {
                    "text": "Lassen Sie {target} sofort liegen, Detektiv, sonst wird diese Nacht für Sie noch ungemütlicher.",
                },
                "caught_snooping": {
                    "text": "Finger weg von {target}! Ich dulde keine Schnüffler an meinen Sachen.",
                },
                "confront_exposed": {
                    "label": "Roy auf den Vorfall in Maries Zimmer ansprechen",
                    "intent": "Confront Roy about the break-in in Marie's room.",
                    "keywords": ["maries zimmer", "piratenbuch", "einbrecher", "einbruch", "vorfall"],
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
                    "intent": "Ask Roy about today's events and the guesthouse break-in.",
                    "keywords": ["heute passiert", "ereignisse des tages", "einbruch", "einbrecher", "tag"],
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
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Fischer? Der glaubt an Geister im Wasser. "
                        "Auf sein Gerede gebe ich nichts."
                    ),
                },
                "hidden_chess_book": {
                    "label": "Nach dem alten Schachbuch fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "chess_book"},
                    "keywords": ["schachbuch", "schach", "schachbrett", "spiegelung", "8x8"],
                    "text": (
                        "Schnüffeln Sie jetzt auch noch in meinen persönlichen Sachen herum, Monsieur Lange?! "
                        "Schach ist ein Zeitvertreib auf See – nicht mehr und nicht weniger."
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
                "hidden_code_sheet": {
                    "label": "Nach dem verschlüsselten Code im Klavier fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "code_sheet_1"},
                            {"type": "knowledge", "value": "ep2_roy_stole_code1"},
                            {"type": "knowledge", "value": "ep2_roy_missed_code1"},
                        ],
                    },
                    "keywords": ["code", "chiffre", "buchstaben", "resonanzfach"],
                    "text": (
                        "Ein Blatt mit Buchstabenpaaren? Reden Sie keinen Unsinn, Detektiv. "
                        "Ich habe im Salon nur nachsehen wollen, ob dort noch jemand wach ist."
                    ),
                },
                "hidden_roy_radio": {
                    "label": "Nach der Funkdurchsage in Roys Kabine fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_roy_radio_active"},
                    "keywords": ["funk", "funkgeraet", "funkgerät", "durchsage", "radio", "funkrauschen"],
                    "text": (
                        "Ein altes Schiffsfunkgerät rauscht bei jedem Wetterumschwung. "
                        "Wenn Sie dort Gespensterstimmen hören, sollten Sie weniger Kaffee trinken."
                    ),
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette aus dem Gezeitenteich fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "strongbox"},
                            {"type": "knowledge", "value": "ep2_player_took_strongbox"},
                            {"type": "knowledge", "value": "ep2_roy_took_strongbox"},
                        ],
                    },
                    "keywords": ["kassette", "geldkassette", "eisenkassette", "schatulle", "strongbox"],
                    "text": (
                        "Eine schwere Eisenkassette? Ein guter Rat, Detektiv: "
                        "Lassen Sie die Finger von Dingen, die Ihnen nicht gehören."
                    ),
                },
                "hidden_anton_saw_roy": {
                    "label": "Roy damit konfrontieren, dass Anton ihn nahe Justes Hütte sah",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_anton_bribed"},
                    "keywords": ["justes huette", "justes hütte", "rueckweg", "rückweg", "gesehen", "beobachtet"],
                    "text": (
                        "Der Erste Offizier der Brisban hat wohl zu tief ins Glas geschaut, "
                        "wenn er behauptet, mich in der Nähe von Justes Hütte gesehen zu haben."
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und der Inschrift Walassou fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift", "gezeitenteich"],
                    "text": (
                        "Ebbe legt auf jeder Insel alten Müll und Moos frei. "
                        "Was mich an einem stinkenden Teich interessieren sollte, wissen nur Sie, Detektiv."
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Der alte Fischer ist tot? Auf so einer Insel passieren nachts eben Unfälle. "
                        "Sparen Sie sich Ihre Verdächtigungen, Monsieur Lange."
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
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Chris, crewman on the Bamboo. You watch Roy closely at night. "
            "Keep your replies brief and cautious, and do not invent events or clues outside what you observed."
        ),
        "orders": {
            "enabled": True,
            "condition": {
                "type": "any",
                "conditions": [
                    {"type": "knowledge", "value": "ep1b_chris_helped"},
                    {"type": "tree_state", "tree": "ep1b_bamboo_recovery", "outcome": "recovered_from_bamboo"},
                    {"type": "knowledge", "value": "ep2_juste_murdered"},
                ],
            },
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "max_suspicion": 65,
            "accept_msg": "{npc} mustert kurz die Dunkelheit und nickt: 'Gut, Monsieur Lange. Ich komme mit.'",
            "refuse_msg": "{npc} schüttelt ruhig den Kopf: 'Ich mische mich heute Nacht nicht ohne Grund ein.'",
        },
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
                "caught_stealing": {
                    "text": "Monsieur Lange, lassen Sie {target} liegen. Ich sehe alles.",
                },
                "caught_snooping": {
                    "text": "Was suchen Sie an {target}? Solange ich hier bin, bleibt das zu.",
                },
                "remember_bamboo_help": {
                    "label": "Chris nach Roy und den Vorgängen im Salon fragen",
                    "intent": "Ask Chris about Roy watching the saloon piano after the Bamboo cabin search.",
                    "keywords": ["im salon", "altes klavier", "klavier", "salon", "roy", "buch"],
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
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Juste traut sich nach Einbruch der Dunkelheit kaum vor seine Hütte. "
                        "Er meint, diese Nacht bringe Unglück."
                    ),
                },
                "hidden_chess_book": {
                    "label": "Nach Roys Schachbuch fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "chess_book"},
                    "keywords": ["schachbuch", "schach", "schachbrett", "spiegelung", "8x8"],
                    "text": (
                        "Roy hat auf See manchmal Schachzüge notiert, aber dass er sich Notizen "
                        "über Spiegelungen macht, passt eher zu seiner Geheimniskrämerei."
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
                "hidden_code_sheet": {
                    "label": "Nach dem verschlüsselten Code im Klavier fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "code_sheet_1"},
                            {"type": "knowledge", "value": "ep2_roy_stole_code1"},
                            {"type": "knowledge", "value": "ep2_roy_missed_code1"},
                        ],
                    },
                    "keywords": ["code", "chiffre", "buchstaben", "resonanzfach"],
                    "text": (
                        "Ein verschlüsselter Code im Klavier? Dann hat Roy vorhin genau danach gesucht, "
                        "als er so starr ins Salonfenster blickte."
                    ),
                },
                "hidden_anita_well_reaction": {
                    "label": "Nach dem Vorfall am alten Brunnen fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_witnessed_anita_well"},
                            {"type": "knowledge", "value": "ep2_anita_went_to_well"},
                            {"type": "knowledge", "value": "ep2_anita_well_questioned"},
                        ],
                    },
                    "keywords": ["rascheln", "gebuesch", "gebüsch", "falle", "schatten"],
                    "text": (
                        "Wenn jemand Anita zum Brunnen gelockt und im Gebüsch gelauert hat, "
                        "wollte er sie entweder einschüchtern oder das Haus für einen Moment leer wissen."
                    ),
                },
                "hidden_roy_radio": {
                    "label": "Nach dem Funkrauschen in Roys Kabine fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_roy_radio_active"},
                    "keywords": ["funk", "funkgeraet", "funkgerät", "durchsage", "radio", "funkrauschen"],
                    "text": (
                        "Ich habe das Funkknistern aus Roys Kabine bis zum Pier gehört. "
                        "Normalerweise rührt er dieses Gerät nachts nie an – er steht mit jemandem in Kontakt."
                    ),
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette aus dem Gezeitenteich fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "strongbox"},
                            {"type": "knowledge", "value": "ep2_player_took_strongbox"},
                            {"type": "knowledge", "value": "ep2_roy_took_strongbox"},
                        ],
                    },
                    "keywords": ["kassette", "geldkassette", "eisenkassette", "schatulle", "strongbox"],
                    "text": (
                        "Eine schwere Geldkassette aus dem Gezeitenteich… "
                        "jetzt ist klar, warum Roy die ganze Nacht wie ein Raubtier auf und ab schlich."
                    ),
                },
                "hidden_anton_saw_roy": {
                    "label": "Nach Antons Beobachtung nahe Justes Hütte fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_anton_bribed"},
                    "keywords": ["justes huette", "justes hütte", "huette", "hütte", "rueckweg", "rückweg"],
                    "text": (
                        "Anton hat Roy nahe Justes Hütte gesehen? Das wundert mich kein bisschen – "
                        "Roy war heute Nacht öfter unterwegs, als er zugibt."
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und der Inschrift Walassou fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift", "gezeitenteich"],
                    "text": (
                        "Wenn das Wasser abläuft, kommen am Gezeitenteich Dinge zum Vorschein, "
                        "die den ganzen Tag über verborgen bleiben. Passen Sie auf, wer dort zuerst nachsieht."
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Juste tot in seiner Hütte… ich habe es geahnt, Monsieur Lange. "
                        "Nähern Sie sich Roy heute nicht mehr allein."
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
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anita, staying at Maguy's guesthouse. You are unsettled by an anonymous note inviting you to the well at midnight. "
            "Stay sharp-tongued and guarded, and do not invent who wrote the note."
        ),
        "schedule": [
            {
                "id": "ep2_anita_well_midnight",
                "from": "23:45",
                "to": "00:30",
                "mandatory": True,
                "rooms": {"well": 100},
                "stay_minutes": 15,
            },
            {
                "id": "ep2_anita_routine",
                "rooms": {"anita_room": 60, "saloon": 40},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Was wollen Sie um diese Uhrzeit noch, Detektiv?",
                "default": "Wenn mir jemand eine Nachricht hinterlässt, soll er den Mut haben, sie zu unterschreiben.",
                "caught_stealing": {
                    "text": "Hände weg von {target}! Erst dieser anonyme Zettel, und jetzt bedienen Sie sich in meinem Zimmer?!",
                },
                "caught_snooping": {
                    "text": "Schnüffeln Sie etwa in meiner Privatsphäre? Weg von {target}, sofort!",
                },
                "ask_midnight_well": {
                    "label": "Anita nach dem mitternächtlichen Treffen am Brunnen fragen",
                    "intent": "Ask Anita about her secret midnight trip to the well.",
                    "keywords": ["mitternacht am brunnen", "treffen am brunnen", "geheimen zettel", "brunnen", "mitternacht", "falle"],
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_witnessed_anita_well"},
                            {"type": "knowledge", "value": "ep2_anita_went_to_well"},
                        ],
                    },
                    "text": (
                        "Jemand hat mich mit diesem feigen Zettel zum Brunnen gelockt – und als ich ankam, "
                        "raschelte es nur im Gebüsch Richtung Gezeitenteich. Eine Falle, nichts weiter!"
                    ),
                    "effect": {"type": "learn", "fact": "ep2_anita_well_questioned"},
                },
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
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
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
                "hidden_well_bushes": {
                    "label": "Nach dem Rascheln im Gebüsch am Brunnen fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_witnessed_anita_well"},
                            {"type": "knowledge", "value": "ep2_anita_well_questioned"},
                        ],
                    },
                    "keywords": ["rascheln", "gebuesch", "gebüsch", "falle", "zweig"],
                    "text": (
                        "Ich habe genau gehört, wie im Gebüsch Richtung Gezeitenteich ein Zweig brach. "
                        "Wer auch immer mich dorthin bestellt hat, hatte nicht den Mut, sich zu zeigen."
                    ),
                },
                "hidden_diamond": {
                    "label": "Nach dem Diamanten fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "diamond"},
                    "keywords": ["diamant", "edelstein", "juwel"],
                    "text": (
                        "Ein funkelnder Diamant in einer armseligen Fischerhütte? "
                        "Solche Steine gehören zu Leuten, die über Leichen gehen, wenn das Geschäft platzt."
                    ),
                },
                "hidden_medaillon": {
                    "label": "Nach dem goldenen Medaillon fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "medaillon"},
                    "keywords": ["medaillon", "amulett", "anhaenger", "anhänger", "initialen"],
                    "text": (
                        "„M & B“ – Marie und Bob. Wenn ihr Medaillon draußen am Nordstrand lag, "
                        "sollte unser feiner Jachtkapitän vielleicht einmal erklären, was dort passiert ist."
                    ),
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette aus dem Gezeitenteich fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "strongbox"},
                            {"type": "knowledge", "value": "ep2_player_took_strongbox"},
                            {"type": "knowledge", "value": "ep2_roy_took_strongbox"},
                        ],
                    },
                    "keywords": ["kassette", "geldkassette", "eisenkassette", "schatulle", "strongbox"],
                    "text": (
                        "Eine verrostete Geldkassette aus dem Schlick – am Ende dreht sich dieses ganze "
                        "Inseltheater also doch nur um Geld und Beute."
                    ),
                },
                "hidden_code_sheet_roy": {
                    "label": "Nach Roys Suche am Klavier fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_roy_stole_code1"},
                            {"type": "knowledge", "value": "ep2_roy_missed_code1"},
                        ],
                    },
                    "keywords": ["code", "chiffre", "buchstaben", "resonanzfach"],
                    "text": (
                        "Roy hat im alten Klavier nach einem verschlüsselten Zettel gewühlt? "
                        "Kein Wunder, dass hier niemand mehr ein Auge zutut."
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und der Inschrift Walassou fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift", "gezeitenteich"],
                    "text": (
                        "Ein alter Name, den die Ebbe freigibt? Klingt nach Seemannsgarn – "
                        "außer es steckt tatsächlich eine alte Beute dahinter."
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Juste wurde ermordet?! Dann war das Rascheln heute Nacht kein harmloser Streich – "
                        "dieser Mensch tötet jeden, der ihm im Weg steht."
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
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Bob, captain of the Brisban, pacing nervously through the night while worrying about Marie. "
            "Stay focused on finding Marie and never invent new suspects or evidence."
        ),
        "orders": {
            "enabled": True,
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "max_suspicion": 65,
            "accept_msg": "{npc} nickt entschlossen: 'In dieser Nacht lasse ich Sie nicht allein, Jérôme.'",
        },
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
                "caught_stealing": {
                    "text": "Jérôme, bei aller Freundschaft – legen Sie {target} wieder hin!",
                },
                "caught_snooping": {
                    "text": "Was suchen Sie an {target}, Jérôme? Wir stehen doch auf derselben Seite.",
                },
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
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Fischer redet nur in Rätseln. "
                        "Für Aberglauben habe ich heute Nacht keinen Kopf, Jérôme."
                    ),
                },
                "hidden_chess_book": {
                    "label": "Nach dem alten Schachbuch fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "chess_book"},
                    "keywords": ["schachbuch", "schach", "schachbrett", "spiegelung", "8x8"],
                    "text": (
                        "Ein Schachbuch mit Notizen zu Spiegelungen auf einem 8×8-Brett? "
                        "Jérôme, das könnte der Schlüssel zu diesem verschlüsselten Code sein!"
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
                "hidden_code_sheet": {
                    "label": "Nach dem verschlüsselten Code im Klavier fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "code_sheet_1"},
                            {"type": "knowledge", "value": "ep2_roy_stole_code1"},
                            {"type": "knowledge", "value": "ep2_roy_missed_code1"},
                        ],
                    },
                    "keywords": ["code", "chiffre", "buchstaben", "resonanzfach"],
                    "text": (
                        "Ein verschlüsselter Zettel im Klavier?! Jérôme, wenn das mit den Erpressern "
                        "zusammenhängt, müssen wir herausfinden, wie man diese Buchstaben entziffert."
                    ),
                },
                "hidden_anita_well_reaction": {
                    "label": "Nach dem Vorfall am alten Brunnen fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_witnessed_anita_well"},
                            {"type": "knowledge", "value": "ep2_anita_went_to_well"},
                            {"type": "knowledge", "value": "ep2_anita_well_questioned"},
                        ],
                    },
                    "keywords": ["rascheln", "gebuesch", "gebüsch", "falle", "zweig"],
                    "text": (
                        "Anita war tatsächlich am Brunnen, und im Gebüsch Richtung Gezeitenteich "
                        "hat jemand gelauert? Das war ein Ablenkungsmanöver – oder eine Falle, Jérôme!"
                    ),
                },
                "hidden_roy_radio": {
                    "label": "Nach der verschlüsselten Funkdurchsage fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_roy_radio_active"},
                    "keywords": ["funk", "funkgeraet", "funkgerät", "durchsage", "radio", "funkrauschen"],
                    "text": (
                        "Eine verschlüsselte Durchsage auf der Bamboo?! Ich wusste, dass Roy und seine Leute "
                        "nicht nur wegen eines Sturms hier vor Anker liegen, Jérôme!"
                    ),
                },
                "hidden_diamond": {
                    "label": "Nach dem Diamanten fragen",
                    "hidden": True,
                    "show_item": "diamond",
                    "condition": {"type": "inventory", "item": "diamond"},
                    "keywords": ["diamant", "edelstein", "juwel"],
                    "text": (
                        "Ein geschliffener Diamant? Ich habe Marie so etwas nie geschenkt… "
                        "wer auf dieser Insel handelt mit solchen Steinen, Jérôme?"
                    ),
                },
                "hidden_medaillon": {
                    "label": "Nach dem goldenen Medaillon fragen",
                    "hidden": True,
                    "show_item": "medaillon",
                    "condition": {"type": "inventory", "item": "medaillon"},
                    "keywords": ["medaillon", "amulett", "anhaenger", "anhänger", "initialen"],
                    "text": (
                        "M & B… das ist Maries Medaillon, Jérôme! Ich habe es ihr selbst geschenkt! "
                        "Wenn es draußen am Nordstrand lag, ist ihr dort etwas zugestoßen!"
                    ),
                },
                "hidden_anton_sue_overheard": {
                    "label": "Nach Anton und Sue fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_overheard_anton_sue"},
                    "keywords": ["anton", "sue", "fluestern", "flüstern", "treffen", "verabredung"],
                    "text": (
                        "Mein Erster Offizier schleicht mitten in der Nacht in Sues Zimmer?! "
                        "Wenn Anton etwas über Marie weiß und es mir verschweigt, wird er mich kennenlernen!"
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und der Inschrift Walassou fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift"],
                    "text": (
                        "Bei Ebbe taucht am Gezeitenteich der Name „Walassou“ auf? "
                        "Genau davon stand etwas in Maries Piratenbuch, Jérôme!"
                    ),
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette aus dem Gezeitenteich fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "strongbox"},
                            {"type": "knowledge", "value": "ep2_player_took_strongbox"},
                            {"type": "knowledge", "value": "ep2_roy_took_strongbox"},
                        ],
                    },
                    "keywords": ["kassette", "geldkassette", "eisenkassette", "schatulle", "strongbox"],
                    "text": (
                        "Eine schwere Geldkassette aus dem Gezeitenteich?! "
                        "Darum also waren alle so besessen von Maries Buch!"
                    ),
                },
                "hidden_anton_bribed": {
                    "label": "Nach Antons Beobachtung nahe Justes Hütte fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_anton_bribed"},
                    "keywords": ["bestechung", "schweigegeld", "justes huette", "justes hütte", "rueckweg", "rückweg"],
                    "text": (
                        "Erst durch Bestechung gibt mein eigener Erster Offizier zu, "
                        "Roy nahe Justes Hütte gesehen zu haben? Verdammt, Anton!"
                    ),
                },
                "hidden_sue_bribed": {
                    "label": "Nach der Laterne Richtung Nordstrand fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_sue_bribed"},
                    "keywords": ["laterne", "nordstrand", "lichtschein"],
                    "text": (
                        "Um zwei Uhr eine Laterne Richtung Nordstrand… Jérôme, dort haben wir Maries "
                        "Spur verloren! Wenn jemand nachts dort war, muss er wissen, was passiert ist!"
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Der alte Juste wurde ermordet?! Jérôme, wir müssen den Mörder stellen, "
                        "bevor Marie das nächste Opfer wird!"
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
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Juste, old fisherman of Maupiti. You fear dark omens during the night of Day 1. "
            "Speak in superstitious, cryptic warnings and do not invent concrete plot facts."
        ),
        "schedule": [
            {
                "id": "ep2_juste_indoor_late",
                "from": "01:30",
                "to": "08:00",
                "mandatory": True,
                "rooms": {"juste_hut": 100},
                "stay_minutes": 30,
            },
            {
                "id": "ep2_juste_routine",
                "rooms": {"juste_hut": 70, "in_front_of_justes": 30},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Schließen Sie die Türen, Monsieur – heute Nacht geht etwas Böses über die Insel.",
                "default": "Der Gezeitenteich spricht erst bei Ebbe, aber die Geister wachen schon jetzt.",
                "caught_stealing": {
                    "text": "Halt, Monsieur! Rühren Sie {target} nicht an in der Dunkelheit – das bringt Unheil!",
                },
                "caught_snooping": {
                    "text": "Lassen Sie {target} ruhen, Monsieur. Ein alter Mann hat seine Geheimnisse.",
                },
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
                "hidden_diamond": {
                    "label": "Nach dem Diamanten fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "diamond"},
                    "keywords": ["diamant", "edelstein", "juwel"],
                    "text": (
                        "Verfluchter Glanz! Solche Steine locken nur Habgier und Messer in meine Hütte. "
                        "Schaffen Sie das Ding fort, Monsieur!"
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe, Walassou und der Geldkassette fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift", "kassette", "geldkassette", "strongbox"],
                    "text": (
                        "Walassou… wenn die Ebbe den Namen aus dem Schlick hebt, "
                        "fordern die Geister des Gezeitenteichs ihren Preis für jede Kassette!"
                    ),
                },
            }
        },
    },
    {
        "id": "anton",
        "name": "Anton",
        "img": "face_anton",
        "aliases": ["anton"],
        "desc": "Erster Offizier der Brisban, in der Dunkelheit noch verschlossener als am Tag.",
        "location": "anton_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anton, first mate of the Brisban. You are quiet, observant, and reluctant to talk "
            "about your secret nighttime meeting with Sue unless bribed. Never invent facts or clues."
        ),
        "schedule": [
            {
                "id": "ep2_anton_sue_meeting",
                "from": "02:30",
                "to": "03:30",
                "mandatory": True,
                "rooms": {"sue_room": 100},
                "stay_minutes": 15,
            },
            {
                "id": "ep2_anton_routine",
                "rooms": {"anton_cabin": 50, "corridor": 25, "pier": 25},
                "stay_minutes": 5,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Ruhige Nacht an Bord, Monsieur Lange.",
                "default": "Ich mische mich nicht in die Angelegenheiten an Land ein.",
                "caught_stealing": {
                    "text": "Legen Sie {target} wieder hin, Monsieur Lange. Auch nachts herrscht an Bord Ordnung.",
                },
                "caught_snooping": {
                    "text": "An {target} wird nicht herumgeschnüffelt, solange ich auf Wache bin.",
                },
                "bribe_anton_meeting": {
                    "label": "Anton auf das heimliche Treffen mit Sue ansprechen (Bestechung)",
                    "intent": "Confront or bribe Anton about his secret night meeting with Sue.",
                    "keywords": ["heimliches treffen", "treffen mit sue", "bestechen", "dollar", "geld", "sue", "treffen"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_overheard_anton_sue"},
                            {"type": "knowledge", "value": "ep2_anton_bribed", "not": True},
                        ],
                    },
                    "transaction": "ep2_bribe_anton",
                    "text": (
                        "Ich war nur kurz bei Sue. Aber auf dem Rückweg habe ich Roy nahe Justes Hütte gesehen!"
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": "Auf der Brisban gab es genug Streit zwischen Bob und Marie, mehr sage ich dazu nicht.",
                },
                "hidden_sue": {
                    "label": "Nach Sue fragen",
                    "hidden": True,
                    "keywords": ["sue", "treffen"],
                    "text": "Sue ist nervös wegen der ganzen Geschichte. Mehr gibt es da nicht zu reden.",
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy", "bamboo"],
                    "text": "Roy treibt sich nachts öfter herum, als einem Seemann guttut.",
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
                    "keywords": ["juste", "fischer"],
                    "text": "Der alte Fischer hält sich am liebsten in seiner Hütte versteckt.",
                },
                "hidden_letter": {
                    "label": "Nach dem anonymen Brief fragen",
                    "hidden": True,
                    "keywords": ["brief", "zettel", "anonymer brief"],
                    "text": "Von einem Brief an Anita weiß ich nichts.",
                },
                "hidden_anton_after_bribe": {
                    "label": "Anton nach seiner Beobachtung nach dem Treffen fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_anton_bribed"},
                    "keywords": ["fluestern", "flüstern", "bestechung", "schweigegeld", "huette", "hütte", "verabredung"],
                    "text": (
                        "Sie haben bezahlt und meine Antwort bekommen: Auf dem Rückweg von Sue "
                        "habe ich Roy nahe Justes Hütte gesehen. Fragen Sie mich nicht weiter nach Sue."
                    ),
                },
                "hidden_sue_contradicts": {
                    "label": "Anton auf Sues Aussage über die Laterne ansprechen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_sue_bribed"},
                    "keywords": ["laterne", "nordstrand", "luegt", "lügt", "widerspruch"],
                    "text": (
                        "Sue redet viel, wenn sie Angst hat. Ich habe weder eine Laterne am Nordstrand "
                        "gesehen noch habe ich Lust, ihre Geschichten zu bestätigen."
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und dem Gezeitenteich fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift", "gezeitenteich"],
                    "text": (
                        "Ebbe im Morgenlicht ist nichts Besonderes. Was an Land im Schlick liegt, "
                        "geht die Crew der Brisban nichts an."
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Ein Mord an Land… das ändert alles, Monsieur Lange. "
                        "Bis das geklärt ist, bleibt an Bord der Brisban jeder auf seinem Posten."
                    ),
                },
            }
        },
    },
    {
        "id": "sue",
        "name": "Sue",
        "img": "face_sue",
        "aliases": ["sue"],
        "desc": "Eine junge Frau, die in Maguys Gästehaus wohnt. Ihre Stimme zittert in der Stille der Nacht.",
        "location": "sue_room",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Sue, staying at Maguy's guesthouse. You are anxious and secretive about your "
            "late-night meeting with Anton unless bribed. Never invent clues or culprits."
        ),
        "schedule": [
            {
                "id": "ep2_sue_anton_meeting",
                "from": "02:30",
                "to": "03:30",
                "mandatory": True,
                "rooms": {"sue_room": 100},
                "stay_minutes": 15,
            },
            {
                "id": "ep2_sue_routine",
                "rooms": {"sue_room": 65, "saloon": 35},
                "stay_minutes": 4,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange! Sie erschrecken mich mitten in der Nacht!",
                "default": "Ich möchte einfach nur, dass diese Nacht bald vorbei ist.",
                "caught_stealing": {
                    "text": "Oh! Monsieur Lange, bitte legen Sie {target} wieder hin – das erschreckt mich!",
                },
                "caught_snooping": {
                    "text": "Bitte hören Sie auf, an {target} herumzuschnüffeln! Das gehört mir!",
                },
                "bribe_sue_meeting": {
                    "label": "Sue auf das heimliche Treffen mit Anton ansprechen (Bestechung)",
                    "intent": "Confront or bribe Sue about her secret night meeting with Anton.",
                    "keywords": ["heimliches treffen", "treffen mit anton", "bestechen", "dollar", "geld", "anton", "treffen"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep2_overheard_anton_sue"},
                            {"type": "knowledge", "value": "ep2_sue_bribed", "not": True},
                        ],
                    },
                    "transaction": "ep2_bribe_sue",
                    "text": (
                        "Anton lügt, wenn er behauptet, wir hätten nur geredet! Gegen zwei Uhr habe ich außerdem "
                        "eine Laterne Richtung Nordstrand wandern sehen."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": "Ich habe solche Angst, dass Marie etwas Schlimmes zugestoßen ist!",
                },
                "hidden_anton": {
                    "label": "Nach Anton fragen",
                    "hidden": True,
                    "keywords": ["anton", "offizier"],
                    "text": "Anton ist manchmal etwas schroff, aber er hat zumindest Manieren.",
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy", "bamboo"],
                    "text": "Roy macht mir Angst, wenn er so still durch das Dunkel schleicht.",
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "keywords": ["anita", "brief"],
                    "text": "Anita ist heute Abend noch gereizter als sonst – sie lässt niemanden an sich heran.",
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
                    "keywords": ["juste", "fischer"],
                    "text": "Juste redet immer von bösen Vorzeichen… heute Nacht glaube ich ihm fast.",
                },
                "hidden_sue_after_bribe": {
                    "label": "Sue nach der Laterne am Nordstrand fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_sue_bribed"},
                    "keywords": ["laterne", "nordstrand", "fluestern", "flüstern", "bestechung", "fenster"],
                    "text": (
                        "Ich schwöre es Ihnen, Monsieur Lange: Gegen zwei Uhr habe ich vom Fenster aus "
                        "eine Laterne Richtung Nordstrand wandern sehen! Und bitte… schweigen Sie über das Geld."
                    ),
                },
                "hidden_medaillon": {
                    "label": "Nach dem goldenen Medaillon fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "medaillon"},
                    "keywords": ["medaillon", "amulett", "anhaenger", "anhänger", "initialen"],
                    "text": (
                        "Das ist doch Maries goldenes Medaillon! Sie hat es nie abgelegt… "
                        "oh Gott, wenn es draußen am Nordstrand lag!"
                    ),
                },
                "hidden_anton_saw_roy": {
                    "label": "Nach Antons Beobachtung nahe Justes Hütte fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_anton_bribed"},
                    "keywords": ["justes huette", "justes hütte", "huette", "hütte", "rueckweg", "rückweg"],
                    "text": (
                        "Anton hat Roy nahe Justes Hütte gesehen, nachdem er bei mir war?! "
                        "Oh Gott… dann lief dieser unheimliche Mann wirklich mitten in der Nacht draußen herum!"
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und der Inschrift Walassou fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift", "gezeitenteich"],
                    "text": (
                        "Walassou… allein dieser Name klingt wie ein Fluch! "
                        "Bei Ebbe sieht der Gezeitenteich unheimlich aus."
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Oh mein Gott, der alte Juste ist ermordet worden?! "
                        "Ich traue mich heute keinen Schritt mehr vor die Tür, Monsieur Lange!"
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
        "desc": "Kapitän des Fischkutters Bamboo. Im schwachen Licht seiner Kajüte wirkt er noch übermüdeter und gereizter.",
        "location": "bruce_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Bruce, captain of the fishing boat Bamboo. You have shut yourself in your cabin "
            "for the night after the cyclone, irritable and suspicious of anyone asking about your cargo "
            "or crew. Keep replies brief and gruff, and never invent clues or confess to smuggling."
        ),
        "schedule": [
            {
                "id": "ep2_bruce_cabin_night",
                "rooms": {"bruce_cabin": 100},
                "stay_minutes": 30,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Was suchen Sie mitten in der Nacht in meiner Kajüte, Detektiv?",
                "default": "Gehen Sie von Bord und lassen Sie mich in Ruhe schlafen.",
                "caught_stealing": {
                    "text": "Verdammt noch mal, Hände weg von {target}! Raus aus meiner Kajüte!",
                },
                "caught_snooping": {
                    "text": "Ich hab's satt! Weg von {target}, bevor ich Sie persönlich über Bord werfe!",
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Dieses Mädchen geht mich nichts an. Ich habe genug Ärger mit meinem Kutter "
                        "und dem verfluchten Zyklon."
                    ),
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "keywords": ["roy", "einbrecher", "einbruch", "dieb"],
                    "text": (
                        "Roy ist erwachsen. Was er nachts an Land treibt, ist seine Sache – "
                        "solange er morgen früh pünktlich zum Auslaufen an Deck steht."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "keywords": ["chris"],
                    "text": (
                        "Chris soll lieber seine Arbeit machen, statt die ganze Nacht am Pier "
                        "zu qualmen und dummes Zeug zu reden."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo fragen",
                    "hidden": True,
                    "keywords": ["bamboo", "kutter", "fischkutter", "schiff", "laderaum"],
                    "text": (
                        "Der Sturm hat uns ordentlich durchgeschüttelt. "
                        "Mein Laderaum geht Sie trotzdem nichts an, Monsieur Lange."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "keywords": ["bob", "kapitaen bob", "kapitän bob"],
                    "text": (
                        "Bob läuft wie ein aufgescheuchtes Huhn über den Pier. "
                        "Sein Kummer um Marie ist nicht mein Problem."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Diese weiße Jacht da drüben gehört einer anderen Welt. "
                        "Ich habe genug damit zu tun, meinen eigenen Kutter seetüchtig zu halten."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered", "not": True},
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Fischer? Der sollte in seinem Alter nachts im Bett bleiben "
                        "und keine Märchen über das Meer erzählen."
                    ),
                },
                "hidden_chess_book": {
                    "label": "Nach Roys altem Schachbuch fragen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "chess_book"},
                    "keywords": ["schachbuch", "schach", "schachbrett", "spiegelung", "8x8"],
                    "text": (
                        "Roys altes Schachbuch? Was ein Seemann in seiner Kajüte liest, "
                        "interessiert mich nicht – solange er seinen Dienst an Deck tut."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Nach dem Piratenbuch fragen",
                    "hidden": True,
                    "keywords": ["piratenbuch", "die piraten", "lederbuch", "buch", "roman"],
                    "text": (
                        "Piratenmärchen? Auf Maupiti scheint jeder an Schatzgeschichten zu glauben. "
                        "Ich halte mich an ordentliche Seekarten."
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
                        "Von irgendwelchen Briefen an Land weiß ich nichts. "
                        "An Bord der Bamboo gibt es keine Geheimniskrämerei."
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
                        "Jemand lockt diese Anita wegen der Bamboo zum Brunnen? "
                        "Hören Sie auf, meinem Schiff jeden Zettel in die Schuhe zu schieben, Detektiv!"
                    ),
                },
                "hidden_well": {
                    "label": "Nach dem alten Brunnen fragen",
                    "hidden": True,
                    "keywords": ["brunnen", "alter brunnen", "mitternacht"],
                    "text": (
                        "Was scheren mich die alten Brunnen auf dieser Insel? "
                        "Wer sich dort um Mitternacht herumtreibt, soll selbst sehen, wie er wieder heimkommt."
                    ),
                },
                "hidden_code_sheet": {
                    "label": "Nach dem verschlüsselten Code im Klavier fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "code_sheet_1"},
                            {"type": "knowledge", "value": "ep2_roy_stole_code1"},
                            {"type": "knowledge", "value": "ep2_roy_missed_code1"},
                        ],
                    },
                    "keywords": ["code", "chiffre", "buchstaben", "resonanzfach"],
                    "text": (
                        "Ein verschlüsselter Zettel im Gästehaus? Wenn Roy dort wieder "
                        "herumgeschlichen ist, soll er das mit Ihnen klären – nicht mit mir."
                    ),
                },
                "hidden_roy_radio": {
                    "label": "Nach dem Funkrauschen in Roys Kabine fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_roy_radio_active"},
                    "keywords": ["funk", "funkgeraet", "funkgerät", "durchsage", "radio", "funkrauschen"],
                    "text": (
                        "Ein Kurzwellenradio knistert nach einem Zyklon immer noch auf jeder Frequenz. "
                        "Und was Roy auf meinem Kutter funkt, geht Sie einen feuchten Kehricht an!"
                    ),
                },
                "hidden_low_tide": {
                    "label": "Nach der Ebbe und der Inschrift Walassou fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_low_tide_active"},
                    "keywords": ["ebbe", "walassou", "inschrift", "gezeitenteich"],
                    "text": (
                        "Ebbe heißt für mich nur, dass der Tiefgang knapp wird. "
                        "Mit alten Inschriften am Teich halte ich mich nicht auf."
                    ),
                },
                "hidden_strongbox": {
                    "label": "Nach der Geldkassette aus dem Gezeitenteich fragen",
                    "hidden": True,
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "strongbox"},
                            {"type": "knowledge", "value": "ep2_player_took_strongbox"},
                            {"type": "knowledge", "value": "ep2_roy_took_strongbox"},
                        ],
                    },
                    "keywords": ["kassette", "geldkassette", "eisenkassette", "schatulle", "strongbox"],
                    "text": (
                        "Eine verrostete Eisenkassette aus dem Schlick? "
                        "Behalten Sie das Zeug bloß von meinem Deck fern, Monsieur Lange!"
                    ),
                },
                "hidden_juste_murdered": {
                    "label": "Nach Justes Ermordung fragen",
                    "hidden": True,
                    "condition": {"type": "knowledge", "value": "ep2_juste_murdered"},
                    "keywords": ["mord", "leiche", "leichnam", "toter", "ermordet", "juste", "fischer"],
                    "text": (
                        "Ein Mord auf dieser Insel? Verdammter Mist… "
                        "ich war die ganze Nacht in meiner Kajüte, und morgen lege ich hier ab!"
                    ),
                },
            }
        },
    },
]
