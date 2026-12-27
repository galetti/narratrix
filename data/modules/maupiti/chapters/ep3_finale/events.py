from __future__ import annotations

from engine.constants import LOC_VOID
from engine.schema import EventData, NarrativeTreeData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "ep3_final_investigation": {
        "title": "Tag der Wahrheit auf Maupiti",
        "desc": (
            "Sichere die letzten Beweise auf der Insel, entschlüssele die Codes, "
            "lüfte das Geheimnis der Piratenhöhle und stelle die Wahrheit im Salon vor allen Anwesenden bloß."
        ),
        "start_stage": 0,
        "stages": {
            0: "Erkunde die Morgenlage, das Klavier und die Gezeiten am Teich",
            1: "Kläre die Schüsse am Südstrand, die Codes und die Piratenhöhle",
            2: "Untersuche die Leiche am Südstrand und versammle alle im Salon",
            3: "Halte dein Abschlussplädoyer im verriegelten Salon",
        },
        "transitions": {
            0: [1, 2],
            1: [2, 3],
            2: [3],
        },
        "outcomes": {
            "case_solved_perfect": (
                "Glänzendes Abschlussplädoyer: Du hast Marie als Dame in Schwarz entlarvt, "
                "Roy als Mörder von Juste überführt und Lucie ihre wahre Identität zurückgegeben."
            ),
            "case_solved_partial": (
                "Du hast die Haupttäter Marie und Roy korrekt entlarvt, doch einzelne Details der "
                "Verschwörung bleiben vorerst im Dunkeln."
            ),
            "case_unsolved": (
                "Dein Abschlussplädoyer wies zu viele Lücken auf – die Wahrheit von Maupiti "
                "bleibt teilweise unbewiesen."
            ),
        },
        "exclusive_with": [],
    }
}

NARRATIVE_TREES: dict[str, NarrativeTreeData] = {
    "ep3_tide_cycle": {
        "title": "Gezeitenzyklus am Gezeitenteich (Tag 2)",
        "start_node": "tide_full_morning",
        "auto_start": True,
        "carry_over": False,
        "nodes": {
            "tide_full_morning": {
                "branches": [
                    {
                        "id": "to_medium_midday",
                        "priority": 100,
                        "to": "tide_medium_midday",
                        "condition": {"type": "time_of_day", "from": "13:00", "to": "15:59"},
                        "message": "Am Gezeitenteich beginnt das Wasser langsam zu sinken.",
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Halbebbe am Gezeitenteich: Der Wasserspiegel fällt spürbar, "
                                        "und am dunklen Uferfels tauchen erste eingemeißelte Buchstaben auf."
                                    )
                                },
                            },
                            {"type": "learn", "fact": "ep3_tide_medium_midday"},
                        ],
                    },
                    {
                        "id": "jump_to_low_afternoon",
                        "priority": 90,
                        "to": "tide_low_afternoon",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "16:00", "to": "17:00"},
                                {"type": "inventory", "item": "strongbox", "not": True},
                                {"type": "knowledge", "value": "ep2_roy_took_strongbox", "not": True},
                                {"type": "knowledge", "value": "ep2_player_took_strongbox", "not": True},
                                {"type": "knowledge", "value": "ep3_strongbox_opened", "not": True},
                            ],
                        },
                        "message": (
                            "Tiefste Ebbe am Gezeitenteich: Die Inschrift „Walassou“ liegt frei, "
                            "und im Schlick glänzt eine schwere Geldkassette!"
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Bei Ebbe liegt der Grund des Gezeitenteichs trocken: "
                                        "Auf dem Uferfels steht klar lesbar die Inschrift „Walassou“."
                                    ),
                                    "read_text": "Die in den Uferfels geschlagene Inschrift lautet schlicht: ‚Walassou‘.",
                                },
                            },
                            {"type": "spawn_item", "item": "strongbox", "location": "pond"},
                            {"type": "learn", "fact": "ep3_low_tide_walassou"},
                        ],
                    },
                    {
                        "id": "jump_to_low_afternoon_no_spawn",
                        "priority": 80,
                        "to": "tide_low_afternoon",
                        "condition": {"type": "time_of_day", "from": "16:00", "to": "17:00"},
                        "message": (
                            "Tiefste Ebbe am Gezeitenteich: Die Inschrift „Walassou“ liegt vollständig frei!"
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Bei Ebbe liegt der Grund des Gezeitenteichs trocken: "
                                        "Auf dem Uferfels steht klar lesbar die Inschrift „Walassou“."
                                    ),
                                    "read_text": "Die in den Uferfels geschlagene Inschrift lautet schlicht: ‚Walassou‘.",
                                },
                            },
                            {"type": "learn", "fact": "ep3_low_tide_walassou"},
                        ],
                    },
                    {
                        "id": "jump_to_medium_evening",
                        "priority": 70,
                        "to": "tide_medium_evening",
                        "condition": {"type": "time_of_day", "from": "17:00", "to": "24:00"},
                        "effects": [
                            {"type": "learn", "fact": "ep3_tide_medium_evening"},
                        ],
                    },
                ],
            },
            "tide_medium_midday": {
                "branches": [
                    {
                        "id": "to_low_afternoon",
                        "priority": 100,
                        "to": "tide_low_afternoon",
                        "condition": {"type": "time_of_day", "from": "16:00", "to": "17:00"},
                        "message": (
                            "Tiefste Ebbe am Gezeitenteich: Die Inschrift „Walassou“ liegt vollständig frei!"
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Bei Ebbe liegt der Grund des Gezeitenteichs trocken: "
                                        "Auf dem Uferfels steht klar lesbar die Inschrift „Walassou“."
                                    ),
                                    "read_text": "Die in den Uferfels geschlagene Inschrift lautet schlicht: ‚Walassou‘.",
                                },
                            },
                            {"type": "learn", "fact": "ep3_low_tide_walassou"},
                        ],
                    },
                    {
                        "id": "spawn_strongbox_if_missing",
                        "priority": 110,
                        "to": "tide_low_afternoon",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "16:00", "to": "17:00"},
                                {"type": "inventory", "item": "strongbox", "not": True},
                                {"type": "knowledge", "value": "ep2_roy_took_strongbox", "not": True},
                                {"type": "knowledge", "value": "ep2_player_took_strongbox", "not": True},
                                {"type": "knowledge", "value": "ep3_strongbox_opened", "not": True},
                            ],
                        },
                        "message": (
                            "Tiefste Ebbe am Gezeitenteich: Die Inschrift „Walassou“ liegt frei, "
                            "und im Schlick glänzt eine schwere Geldkassette!"
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Bei Ebbe liegt der Grund des Gezeitenteichs trocken: "
                                        "Auf dem Uferfels steht klar lesbar die Inschrift „Walassou“."
                                    ),
                                    "read_text": "Die in den Uferfels geschlagene Inschrift lautet schlicht: ‚Walassou‘.",
                                },
                            },
                            {"type": "spawn_item", "item": "strongbox", "location": "pond"},
                            {"type": "learn", "fact": "ep3_low_tide_walassou"},
                        ],
                    },
                    {
                        "id": "midday_skip_to_evening",
                        "priority": 50,
                        "to": "tide_medium_evening",
                        "condition": {"type": "time_of_day", "from": "17:00", "to": "24:00"},
                        "effects": [{"type": "learn", "fact": "ep3_tide_medium_evening"}],
                    },
                ],
            },
            "tide_low_afternoon": {
                "branches": [
                    {
                        "id": "to_medium_evening_submerge",
                        "priority": 110,
                        "to": "tide_medium_evening",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "17:00", "to": "24:00"},
                                {"type": "item_location", "item": "strongbox", "location": "pond"},
                            ],
                        },
                        "message": "Die Flut kehrt zurück, überspült den Gezeitenteich und versenkt die unberührte Geldkassette wieder im Schlick.",
                        "effects": [
                            {"type": "spawn_item", "item": "strongbox", "location": LOC_VOID},
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Das Wasser des Gezeitenteichs steigt wieder langsam an "
                                        "und verdeckt den Grund nach und nach."
                                    )
                                },
                            },
                            {"type": "learn", "fact": "ep3_tide_medium_evening"},
                        ],
                    },
                    {
                        "id": "to_medium_evening",
                        "priority": 100,
                        "to": "tide_medium_evening",
                        "condition": {"type": "time_of_day", "from": "17:00", "to": "24:00"},
                        "message": "Die Flut kehrt zurück und umspült wieder die Felsen am Gezeitenteich.",
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Das Wasser des Gezeitenteichs steigt wieder langsam an "
                                        "und verdeckt den Grund nach und nach."
                                    )
                                },
                            },
                            {"type": "learn", "fact": "ep3_tide_medium_evening"},
                        ],
                    },
                ],
            },
            "tide_medium_evening": {
                "branches": [
                    {
                        "id": "to_full_night",
                        "priority": 100,
                        "to": "tide_full_night",
                        "condition": {"type": "time_of_day", "from": "20:00", "to": "24:00"},
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Bei voller Flut bedeckt dunkles, unruhiges Wasser den gesamten "
                                        "Gezeitenteich."
                                    )
                                },
                            },
                            {"type": "learn", "fact": "ep3_tide_full_night"},
                        ],
                    }
                ],
            },
            "tide_full_night": {
                "terminal": True,
                "outcome": "tides_complete",
            },
        },
    },
    "ep3_day2_timeline": {
        "title": "Ereignisse des zweiten Tages (07:00–20:00)",
        "start_node": "morning",
        "auto_start": True,
        "carry_over": False,
        "nodes": {
            "morning": {
                "branches": [
                    {
                        "id": "south_beach_shots",
                        "priority": 100,
                        "to": "after_shots",
                        "condition": {"type": "time_of_day", "from": "10:30", "to": "11:59"},
                        "origin_id": "south_beach",
                        "volume": 1.0,
                        "sound_msg": "Scharfe Schüsse peitschen über den Südstrand und hallen von den Dünen wider!",
                        "muffled_msg": "Vom Südstrand her dringen zwei dumpfe, scharfe Knallgeräusche über die Insel.",
                        "effects": [
                            {"type": "learn", "fact": "ep3_shots_fired"},
                            {"type": "quest_update", "id": "ep3_final_investigation", "stage": 1},
                        ],
                    },
                    {
                        "id": "shots_window_passed",
                        "priority": 10,
                        "to": "after_shots",
                        "condition": {"type": "time_of_day", "from": "12:00", "to": "18:29"},
                        "effects": [
                            {"type": "learn", "fact": "ep3_shots_fired"},
                            {"type": "quest_update", "id": "ep3_final_investigation", "stage": 1},
                        ],
                    },
                    {
                        "id": "shots_window_passed_evening",
                        "priority": 5,
                        "to": "after_shots",
                        "condition": {"type": "time_of_day", "from": "18:30", "to": "24:00"},
                        "effects": [
                            {"type": "learn", "fact": "ep3_shots_fired"},
                            {"type": "quest_update", "id": "ep3_final_investigation", "stage": 1},
                        ],
                    },
                ],
            },
            "after_shots": {
                "branches": [
                    {
                        "id": "body_washes_up",
                        "priority": 100,
                        "to": "body_found",
                        "condition": {"type": "time_of_day", "from": "18:30", "to": "19:30"},
                        "origin_id": "south_beach",
                        "volume": 0.85,
                        "sound_msg": "Am Südstrand taumelt Bruce vor einem dunklen Schatten in der Brandung zurück!",
                        "muffled_msg": "Vom Südstrand dringt ein erstickter Schrei durch den auffrischenden Abendwind.",
                        "effects": [
                            {"type": "spawn_item", "item": "lucie_body", "location": "south_beach"},
                            {"type": "set_weather", "value": "storm"},
                            {"type": "learn", "fact": "ep3_body_washed_up"},
                            {"type": "quest_update", "id": "ep3_final_investigation", "stage": 2},
                        ],
                    },
                    {
                        "id": "body_and_report_late",
                        "priority": 50,
                        "to": "storm_gathering",
                        "condition": {"type": "time_of_day", "from": "19:30", "to": "24:00"},
                        "message": (
                            "Ein zweiter Zyklon bricht über Maupiti herein! Bruce stürzt bleich ins Gästehaus: "
                            "„Ich habe Marie gefunden… sie ist tot!“ – während der Sturm alle in den Salon treibt."
                        ),
                        "effects": [
                            {"type": "spawn_item", "item": "lucie_body", "location": "south_beach"},
                            {"type": "set_weather", "value": "cyclone"},
                            {"type": "learn", "fact": "ep3_body_washed_up"},
                            {"type": "learn", "fact": "ep3_body_reported"},
                            {"type": "learn", "fact": "ep3_storm_gathering_called"},
                            {"type": "quest_update", "id": "ep3_final_investigation", "stage": 2},
                        ],
                    },
                ],
            },
            "body_found": {
                "branches": [
                    {
                        "id": "bruce_reports_body",
                        "priority": 100,
                        "to": "storm_gathering",
                        "condition": {"type": "time_of_day", "from": "19:30", "to": "24:00"},
                        "message": (
                            "Ein zweiter Zyklon peitscht gegen die Fensterläden. Bruce verkündet tonlos: "
                            "„Ich habe Marie am Südstrand gefunden. Sie ist tot.“ "
                            "Alle Bewohner eilen vor dem Unwetter in den Salon von Maguys Villa!"
                        ),
                        "effects": [
                            {"type": "set_weather", "value": "cyclone"},
                            {"type": "learn", "fact": "ep3_body_reported"},
                            {"type": "learn", "fact": "ep3_storm_gathering_called"},
                        ],
                    }
                ],
            },
            "storm_gathering": {
                "terminal": True,
                "outcome": "gathering_called",
            },
        },
    },
    "ep3_pirate_scale_puzzle": {
        "title": "Waagenrätsel in der Piratenhöhle",
        "start_node": "scale_unsolved",
        "auto_start": True,
        "carry_over": False,
        "nodes": {
            "scale_unsolved": {
                "branches": [
                    {
                        "id": "pirate_scale_balanced",
                        "priority": 100,
                        "to": "scale_solved",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {
                                    "type": "scale_weight",
                                    "item": "pirate_scale",
                                    "op": "==",
                                    "value": 2.0,
                                    "tolerance": 0.05,
                                },
                                {"type": "item_location", "item": "pirate_skull_1", "location": "pirate_scale"},
                                {"type": "item_location", "item": "pirate_skull_2", "location": "pirate_scale"},
                                {"type": "item_location", "item": "pirate_skull_3", "location": "pirate_scale"},
                            ],
                        },
                        "message": (
                            "Die steinerne Waage rastet mit einem dumpfen Knirschen exakt bei zwei Kilogramm ein! "
                            "Neben den Reliefs schwingt das versteckte Piratenversteck laut knarrend auf."
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pirate_cache",
                                "updates": {"is_locked": False, "is_open": True},
                            },
                            {"type": "learn", "fact": "ep3_pirate_cache_opened"},
                        ],
                    }
                ],
            },
            "scale_solved": {
                "terminal": True,
                "outcome": "pirate_cache_unlocked",
            },
        },
    },
    "ep3_parlor_lockdown": {
        "title": "Salon-Versammlung im Sturm",
        "start_node": "waiting_for_assembly",
        "auto_start": True,
        "carry_over": False,
        "nodes": {
            "waiting_for_assembly": {
                "branches": [
                    {
                        "id": "all_assembled_lock_villa",
                        "priority": 100,
                        "to": "villa_locked",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "knowledge", "value": "ep3_storm_gathering_called"},
                                {"type": "location", "value": "saloon"},
                                {"type": "npc_location", "npc": "maguy", "location": "saloon"},
                                {"type": "npc_location", "npc": "roy", "location": "saloon"},
                                {"type": "npc_location", "npc": "chris", "location": "saloon"},
                                {"type": "npc_location", "npc": "bruce", "location": "saloon"},
                                {"type": "npc_location", "npc": "bob", "location": "saloon"},
                                {"type": "npc_location", "npc": "anton", "location": "saloon"},
                                {"type": "npc_location", "npc": "anita", "location": "saloon"},
                                {"type": "npc_location", "npc": "sue", "location": "saloon"},
                            ],
                        },
                        "message": (
                            "Der letzte Nachzügler stolpert in den Salon. Eine gewaltige Böe schlägt die "
                            "Verandatür zu, bläst fast alle Petroleumlampen aus und lässt den eisernen Querriegel "
                            "ins Schloss fallen – im düsteren Salon glimmt nur noch der Docht der Petroleumlampe auf dem Tisch. "
                            "Alle acht Anwesenden blicken gespannt auf dich: Es ist Zeit für dein Abschlussplädoyer."
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "saloon_front_door",
                                "updates": {"is_open": False, "is_locked": True},
                            },
                            {"type": "set_room_dark", "room": "saloon", "value": True},
                            {"type": "set_light", "target": "saloon_lamp", "value": False},
                            {"type": "learn", "fact": "ep3_parlor_assembled"},
                            {"type": "quest_update", "id": "ep3_final_investigation", "stage": 3},
                        ],
                    }
                ],
            },
            "villa_locked": {
                "branches": [
                    {
                        "id": "unlock_after_plea",
                        "priority": 100,
                        "to": "storm_passed",
                        "condition": {
                            "type": "any",
                            "conditions": [
                                {
                                    "type": "tree_state",
                                    "tree": "ep3_final_quiz",
                                    "outcome": "case_solved_perfect",
                                },
                                {
                                    "type": "tree_state",
                                    "tree": "ep3_final_quiz",
                                    "outcome": "case_solved_partial",
                                },
                                {
                                    "type": "tree_state",
                                    "tree": "ep3_final_quiz",
                                    "outcome": "case_unsolved",
                                },
                            ],
                        },
                        "message": (
                            "Draußen flaut das Tosen des Sturms langsam ab. Mit schwerem Ächzen lässt sich "
                            "der Querriegel der Verandatür wieder zurückschieben."
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "saloon_front_door",
                                "updates": {"is_open": True, "is_locked": False},
                            },
                            {"type": "set_room_dark", "room": "saloon", "value": False},
                            {"type": "set_light", "target": "saloon_lamp", "value": True},
                            {"type": "set_weather", "value": "rain"},
                            {"type": "forget", "fact": "ep3_storm_gathering_called"},
                        ],
                    }
                ],
            },
            "storm_passed": {
                "terminal": True,
                "outcome": "storm_subsided",
            },
        },
    },
    "ep3_final_quiz": {
        "title": "Abschlussplädoyer & Urteil",
        "start_node": "awaiting_plea",
        "auto_start": True,
        "carry_over": True,
        "nodes": {
            "awaiting_plea": {
                "branches": [
                    {
                        "id": "verdict_perfect",
                        "priority": 100,
                        "to": "solved_perfect",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "knowledge", "value": "ep3_quiz_q6_answered"},
                                {"type": "knowledge", "value": "ep3_quiz_q1_correct"},
                                {"type": "knowledge", "value": "ep3_quiz_q2_correct"},
                                {"type": "knowledge", "value": "ep3_quiz_q3_correct"},
                                {"type": "knowledge", "value": "ep3_quiz_q4_correct"},
                                {"type": "knowledge", "value": "ep3_quiz_q5_correct"},
                                {"type": "knowledge", "value": "ep3_quiz_q6_correct"},
                            ],
                        },
                        "message": (
                            "Stille senkt sich über den Salon, nur unterbrochen vom Prasseln des Regens. "
                            "Chris tritt vor, zieht sein Dienstabzeichen und legt Roy eiskalt die Handschellen an. "
                            "„Hervorragende Arbeit, Monsieur Lange!“ Alle sechs Glieder deiner Beweiskette halten stand: "
                            "Marie – die Dame in Schwarz – hat ihr Verschwinden inszeniert, Roy hat Juste wegen "
                            "Lucies blonder Perücke ermordet, und die Tote am Südstrand ist die verdeckte Ermittlerin Lucie."
                        ),
                        "effects": [
                            {
                                "type": "quest_complete",
                                "id": "ep3_final_investigation",
                                "outcome": "case_solved_perfect",
                            },
                            {"type": "learn", "fact": "ep3_case_solved_perfect"},
                            {"type": "set_npc_state", "npc": "roy", "value": "arrested"},
                        ],
                    },
                    {
                        "id": "verdict_partial",
                        "priority": 50,
                        "to": "solved_partial",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "knowledge", "value": "ep3_quiz_q6_answered"},
                                {
                                    "type": "any",
                                    "conditions": [
                                        {
                                            "type": "all",
                                            "conditions": [
                                                {"type": "knowledge", "value": "ep3_quiz_q2_correct"},
                                                {"type": "knowledge", "value": "ep3_quiz_q3_correct"},
                                                {"type": "knowledge", "value": "ep3_quiz_q5_correct"},
                                            ],
                                        },
                                        {
                                            "type": "all",
                                            "conditions": [
                                                {"type": "knowledge", "value": "ep3_quiz_q2_correct"},
                                                {"type": "knowledge", "value": "ep3_quiz_q3_correct"},
                                                {
                                                    "type": "any",
                                                    "conditions": [
                                                        {"type": "knowledge", "value": "ep3_quiz_q1_correct"},
                                                        {"type": "knowledge", "value": "ep3_quiz_q4_correct"},
                                                        {"type": "knowledge", "value": "ep3_quiz_q6_correct"},
                                                    ],
                                                },
                                            ],
                                        },
                                        {
                                            "type": "all",
                                            "conditions": [
                                                {"type": "knowledge", "value": "ep3_quiz_q1_correct"},
                                                {"type": "knowledge", "value": "ep3_quiz_q4_correct"},
                                                {"type": "knowledge", "value": "ep3_quiz_q5_correct"},
                                                {"type": "knowledge", "value": "ep3_quiz_q6_correct"},
                                                {
                                                    "type": "any",
                                                    "conditions": [
                                                        {"type": "knowledge", "value": "ep3_quiz_q2_correct"},
                                                        {"type": "knowledge", "value": "ep3_quiz_q3_correct"},
                                                    ],
                                                },
                                            ],
                                        },
                                    ],
                                },
                            ],
                        },
                        "message": (
                            "Im Salon bricht erregtes Gemurmel aus. Chris nickt ernst und sichert Roy ab: "
                            "„Die Hauptschuldigen haben wir, Monsieur Lange – Marie und Roy. "
                            "Auch wenn noch nicht jedes Detail Ihrer Rekonstruktion sitzt, ist der Ring gesprengt.“"
                        ),
                        "effects": [
                            {
                                "type": "quest_complete",
                                "id": "ep3_final_investigation",
                                "outcome": "case_solved_partial",
                            },
                            {"type": "learn", "fact": "ep3_case_solved_partial"},
                            {"type": "set_npc_state", "npc": "roy", "value": "arrested"},
                        ],
                    },
                    {
                        "id": "verdict_unsolved",
                        "priority": 10,
                        "to": "unsolved",
                        "condition": {"type": "knowledge", "value": "ep3_quiz_q6_answered"},
                        "message": (
                            "Kopfschütteln und eisiges Schweigen erfüllen den Raum. Chris schüttelt bedauernd "
                            "den Kopf: „Ohne eine lückenlose Beweiskette können wir hier niemanden festsetzen, "
                            "Monsieur Lange.“ Die Wahrheit über Maupiti bleibt vorerst im Dunkeln."
                        ),
                        "effects": [
                            {
                                "type": "quest_complete",
                                "id": "ep3_final_investigation",
                                "outcome": "case_unsolved",
                            },
                            {"type": "learn", "fact": "ep3_case_unsolved"},
                        ],
                    },
                ],
            },
            "solved_perfect": {
                "terminal": True,
                "outcome": "case_solved_perfect",
            },
            "solved_partial": {
                "terminal": True,
                "outcome": "case_solved_partial",
            },
            "unsolved": {
                "terminal": True,
                "outcome": "case_unsolved",
            },
        },
    },
}

EVENTS: list[EventData] = [
    {
        "id": "ep3_start_quest",
        "trigger": "location",
        "location": "saloon",
        "effects": [
            {"type": "learn", "fact": "ep3_started"},
            {"type": "quest_start", "id": "ep3_final_investigation"},
        ],
    },
    {
        "id": "ep3_restore_roy_strongbox",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep2_roy_took_strongbox"},
                {"type": "inventory", "item": "strongbox", "not": True},
            ],
        },
        "effects": [
            {"type": "spawn_item", "item": "strongbox", "location": "roy_cabin"},
        ],
    },
    {
        "id": "ep3_identify_lucie_from_photo",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep3_lucie_body_inspected"},
                {
                    "type": "any",
                    "conditions": [
                        {"type": "knowledge", "value": "ep3_saw_lucie_photo"},
                        {"type": "inventory", "item": "lucie_photo"},
                    ],
                },
            ],
        },
        "message": (
            "Du vergleichst die Gesichtszüge und das kurze schwarze Haar der Toten mit dem Foto aus "
            "Chris' Kajüte: Es gibt keinen Zweifel – die Tote am Südstrand ist Lucie!"
        ),
        "effects": [
            {"type": "learn", "fact": "ep3_lucie_identified"},
        ],
    },
]
