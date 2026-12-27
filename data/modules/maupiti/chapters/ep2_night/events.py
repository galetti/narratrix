from __future__ import annotations

from engine.constants import LOC_VOID
from engine.schema import EventData, NarrativeTreeData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "ep2_night_investigation": {
        "title": "Schatten der ersten Nacht",
        "desc": "Mit dem Einbruch der Nacht verlagern sich die Intrigen auf Maupiti in die Schatten. Sprich im Salon mit Maguy und gehe den neuen Spuren auf den Grund.",
        "start_stage": 0,
        "stages": {
            0: "Sprich im Salon mit Maguy und untersuche den anonymen Brief an Anita",
            1: "Nimm den anonymen Brief an dich und bereite dich auf die Nacht vor",
        },
        "transitions": {0: [1]},
        "outcomes": {
            "night_clues_secured": "Du hast die ersten Hinweise dieser Nacht gesichert und bist für die Ereignisse um Mitternacht gewappnet.",
        },
        "exclusive_with": [],
    }
}

NARRATIVE_TREES: dict[str, NarrativeTreeData] = {
    "ep2_night_arc": {
        "title": "Folgen des Einbruchs in der Nacht",
        "start_node": "night_begins",
        "auto_start": True,
        "carry_over": True,
        "nodes": {
            "night_begins": {
                "branches": [
                    {
                        "id": "from_bamboo_heist",
                        "priority": 100,
                        "to": "night_investigating",
                        "condition": {
                            "type": "tree_state",
                            "tree": "ep1b_bamboo_recovery",
                            "outcome": "recovered_from_bamboo",
                        },
                        "message": (
                            "Nach der Konfrontation an Bord der Bamboo weiß Roy genau, dass du ihm auf den Fersen bist."
                        ),
                    },
                    {
                        "id": "from_bob_witness",
                        "priority": 90,
                        "to": "night_investigating",
                        "condition": {
                            "type": "tree_state",
                            "tree": "ep1_roy_breakin",
                            "outcome": "bob_witness_key",
                        },
                        "message": (
                            "Maries Bücherschrank blieb unversehrt und Roy wurde vor Bob bloßgestellt – "
                            "in dieser Nacht dürfte er umso skrupelloser handeln."
                        ),
                    },
                    {
                        "id": "from_stealth_unknown",
                        "priority": 80,
                        "to": "night_investigating",
                        "condition": {
                            "type": "tree_state",
                            "tree": "ep1_roy_breakin",
                            "outcome": "stealth_book_only",
                        },
                        "message": (
                            "Du hast das Piratenbuch gesichert, doch der Einbrecher kennt dein Gesicht nicht – "
                            "und bewegt sich weiter frei auf der Insel."
                        ),
                    },
                    {
                        "id": "standalone_start",
                        "priority": 1,
                        "to": "night_investigating",
                        "condition": {"type": "knowledge", "value": "ep2_started"},
                    },
                ],
            },
            "night_investigating": {
                "branches": [
                    {
                        "id": "letter_secured",
                        "priority": 100,
                        "to": "night_clues_ready",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
                                {"type": "inventory", "item": "anita_anonymous_letter"},
                            ],
                        },
                        "message": (
                            "Du hast den anonymen Brief gesichert: Jemand lockt Anita um Mitternacht zum alten Brunnen!"
                        ),
                    }
                ],
            },
            "night_clues_ready": {
                "terminal": True,
                "outcome": "night_clues_secured",
                "on_enter": {
                    "effects": [
                        {
                            "type": "quest_complete",
                            "id": "ep2_night_investigation",
                            "outcome": "night_clues_secured",
                        }
                    ],
                },
            },
        },
    },
    "ep2_midnight_timeline": {
        "title": "Mitternachtsereignisse (19:30–07:00)",
        "start_node": "evening",
        "auto_start": True,
        "carry_over": True,
        "nodes": {
            "evening": {
                "branches": [
                    {
                        "id": "roy_steals_code",
                        "priority": 100,
                        "to": "after_piano",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "23:00", "to": "24:00"},
                                {"type": "npc_location", "npc": "roy", "location": "saloon"},
                                {"type": "item_location", "item": "code_sheet_1", "location": "saloon_piano"},
                            ],
                        },
                        "origin_id": "saloon",
                        "volume": 0.7,
                        "sound_msg": "Im Salon knarrt die Klavierblende – jemand greift hastig in das Resonanzfach!",
                        "muffled_msg": "Aus dem Salon dringt ein kurzes, metallisches Klicken.",
                        "effects": [
                            {"type": "spawn_item", "item": "code_sheet_1", "location": "roy_drawer"},
                            {"type": "learn", "fact": "ep2_roy_stole_code1"},
                        ],
                    },
                    {
                        "id": "roy_misses_code",
                        "priority": 90,
                        "to": "after_piano",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "23:00", "to": "24:00"},
                                {"type": "npc_location", "npc": "roy", "location": "saloon"},
                                {"type": "item_location", "item": "code_sheet_1", "location": "saloon_piano", "not": True},
                            ],
                        },
                        "origin_id": "saloon",
                        "volume": 0.6,
                        "sound_msg": "Am Klavier im Salon flucht jemand leise – das Resonanzfach ist bereits leer.",
                        "muffled_msg": "Aus dem Salon dringt ein gedämpfter Fluch.",
                        "effects": [{"type": "learn", "fact": "ep2_roy_missed_code1"}],
                    },
                    {
                        "id": "midnight_bypass",
                        "priority": 10,
                        "to": "after_piano",
                        "condition": {"type": "time_of_day", "from": "00:00", "to": "08:30"},
                    },
                ],
            },
            "after_piano": {
                "branches": [
                    {
                        "id": "anita_at_well_witnessed",
                        "priority": 100,
                        "to": "after_midnight_well",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "00:00", "to": "01:30"},
                                {"type": "location", "value": "well"},
                                {"type": "npc_location", "npc": "anita", "location": "well"},
                            ],
                        },
                        "message": (
                            "Im fahlen Mondlicht siehst du Anita allein am alten Brunnen warten – "
                            "im Gebüsch Richtung Gezeitenteich knackt plötzlich ein Zweig!"
                        ),
                        "effects": [{"type": "learn", "fact": "ep2_witnessed_anita_well"}],
                    },
                    {
                        "id": "anita_at_well_unseen",
                        "priority": 50,
                        "to": "after_midnight_well",
                        "condition": {"type": "time_of_day", "from": "00:15", "to": "08:30"},
                        "effects": [{"type": "learn", "fact": "ep2_anita_went_to_well"}],
                    },
                ],
            },
            "after_midnight_well": {
                "branches": [
                    {
                        "id": "juste_murder_clues",
                        "priority": 100,
                        "to": "after_murder_window",
                        "condition": {"type": "time_of_day", "from": "01:30", "to": "08:30"},
                        "origin_id": "roy_cabin",
                        "volume": 0.65,
                        "sound_msg": "In Roys Kabine knistert das alte Funkgerät mit einer kurzen, verschlüsselten Durchsage.",
                        "muffled_msg": "Vom Fischkutter Bamboo weht leises Funkrauschen herüber.",
                        "effects": [
                            {"type": "spawn_item", "item": "juste_body", "location": "juste_hut"},
                            {
                                "type": "update_object",
                                "target": "juste",
                                "updates": {
                                    "location": LOC_VOID,
                                    "alive": False,
                                    "schedule": [],
                                },
                            },
                            {
                                "type": "update_object",
                                "target": "juste_hut_door",
                                "updates": {"is_open": False, "is_locked": True},
                            },
                            {"type": "set_weather", "value": "rain"},
                            {"type": "spawn_item", "item": "diamond", "location": "juste_hut"},
                            {"type": "spawn_item", "item": "medaillon", "location": "north_beach"},
                            {"type": "spawn_item", "item": "juste_key", "location": "pier"},
                            {"type": "spawn_item", "item": "chess_book", "location": "roy_cabin"},
                            {
                                "type": "update_object",
                                "target": "roy_radio",
                                "updates": {
                                    "desc": (
                                        "Das alte Kurzwellenradio ist noch warm vom Betrieb. Die Skala steht "
                                        "auf einer markierten Seefunkfrequenz, und ein Fetzen Störgeräusch "
                                        "knistert nach der verschlüsselten Durchsage."
                                    ),
                                    "on_examine": [{"type": "learn", "fact": "ep2_roy_radio_active"}],
                                },
                            },
                            {"type": "learn", "fact": "ep2_murder_clues_spawned"},
                        ],
                    },
                ],
            },
            "after_murder_window": {
                "branches": [
                    {
                        "id": "anton_sue_rendezvous",
                        "priority": 100,
                        "to": "before_tide",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "02:30", "to": "03:30"},
                                {"type": "npcs_together", "npcs": ["anton", "sue"]},
                            ],
                        },
                        "origin_id": "sue_room",
                        "volume": 0.65,
                        "sound_msg": "In Sues Zimmer flüstern Anton und Sue erregt miteinander.",
                        "muffled_msg": "Aus Sues Zimmer dringen gedämpfte Stimmen durch die geschlossene Tür.",
                        "effects": [{"type": "learn", "fact": "ep2_overheard_anton_sue"}],
                    },
                    {
                        "id": "anton_sue_missed",
                        "priority": 10,
                        "to": "before_tide",
                        "condition": {"type": "time_of_day", "from": "03:30", "to": "08:30"},
                    },
                ],
            },
            "before_tide": {
                "branches": [
                    {
                        "id": "low_tide_strongbox",
                        "priority": 100,
                        "to": "low_tide_window",
                        "condition": {"type": "time_of_day", "from": "05:00", "to": "08:30"},
                        "message": (
                            "Die Ebbe setzt ein: Am Gezeitenteich sinkt der Wasserspiegel und legt den Grund frei."
                        ),
                        "effects": [
                            {
                                "type": "update_object",
                                "target": "pond_water",
                                "updates": {
                                    "desc": (
                                        "Bei Ebbe liegt der Grund des Gezeitenteichs fast trocken: "
                                        "Am Uferfels zeichnet sich die Inschrift „Walassou“ ab."
                                    ),
                                    "read_text": "Die in den Uferfels geschlagene Inschrift lautet schlicht: ‚Walassou‘.",
                                },
                            },
                            {"type": "spawn_item", "item": "strongbox", "location": "pond"},
                            {"type": "learn", "fact": "ep2_low_tide_active"},
                        ],
                    },
                ],
            },
            "low_tide_window": {
                "branches": [
                    {
                        "id": "player_takes_strongbox",
                        "priority": 100,
                        "to": "awaiting_dawn",
                        "condition": {"type": "inventory", "item": "strongbox"},
                        "effects": [{"type": "learn", "fact": "ep2_player_took_strongbox"}],
                    },
                    {
                        "id": "roy_takes_strongbox",
                        "priority": 90,
                        "to": "awaiting_dawn",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "time_of_day", "from": "05:30", "to": "07:00"},
                                {"type": "npc_location", "npc": "roy", "location": "pond"},
                                {"type": "inventory", "item": "strongbox", "not": True},
                            ],
                        },
                        "origin_id": "pond",
                        "volume": 0.5,
                        "sound_msg": "Am Gezeitenteich scharrt jemand schweres Metall aus dem Schlick und schleppt es fort!",
                        "muffled_msg": "Aus Richtung des Gezeitenteichs dringt ein dumpfes Schleifgeräusch.",
                        "effects": [
                            {"type": "spawn_item", "item": "strongbox", "location": "roy_cabin"},
                            {"type": "learn", "fact": "ep2_roy_took_strongbox"},
                        ],
                    },
                    {
                        "id": "dawn_timeout",
                        "priority": 10,
                        "to": "awaiting_dawn",
                        "condition": {"type": "time_of_day", "from": "07:00", "to": "09:00"},
                    },
                ],
            },
            "awaiting_dawn": {
                "branches": [
                    {
                        "id": "juste_body_discovered",
                        "priority": 100,
                        "to": "dawn_complete",
                        "condition": {"type": "time_of_day", "from": "07:00", "to": "19:30"},
                        "origin_id": "juste_hut",
                        "volume": 0.95,
                        "sound_msg": "Vor Justes Hütte ertönt ein entsetzter Ruf – der alte Fischer liegt ermordet in seiner Hütte!",
                        "muffled_msg": "Von Justes Hütte her hallt ein erschrockener Aufschrei über die Bucht.",
                        "message": (
                            "Mit dem ersten Morgenlicht erreicht dich die Schreckensnachricht: "
                            "Der alte Juste wurde tot in seiner Hütte entdeckt!"
                        ),
                        "effects": [
                            {"type": "spawn_item", "item": "juste_body", "location": "juste_hut"},
                            {
                                "type": "update_object",
                                "target": "juste",
                                "updates": {
                                    "location": LOC_VOID,
                                    "alive": False,
                                    "schedule": [],
                                },
                            },
                            {"type": "learn", "fact": "ep2_juste_murdered"},
                        ],
                    },
                ],
            },
            "dawn_complete": {
                "terminal": True,
                "outcome": "dawn_juste_murdered",
            },
        },
    },
}

EVENTS: list[EventData] = [
    {
        "id": "ep2_start_quest",
        "trigger": "location",
        "location": "saloon",
        "effects": [
            {"type": "learn", "fact": "ep2_started"},
            {"type": "quest_start", "id": "ep2_night_investigation"},
        ],
    },
    {
        "id": "ep2_briefed_stage_1",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep2_night_investigation", "stage": 0},
                {"type": "knowledge", "value": "ep2_maguy_night_briefed"},
            ],
        },
        "effects": [{"type": "quest_update", "id": "ep2_night_investigation", "stage": 1}],
    },
    {
        "id": "ep2_transition_to_ep3",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep2_juste_murdered"},
                {"type": "knowledge", "value": "ep2_reported_juste_murder"},
            ],
        },
        "message": (
            "Mit dem ersten grauen Licht des neuen Tages endet diese lange Nacht. "
            "Nach Justes Tod gibt es auf Maupiti kein Zurück mehr – der Tag der Wahrheit bricht an."
        ),
        "effects": [
            {"type": "load_chapter", "chapter": "data.modules.maupiti.chapters.ep3_finale.config"},
        ],
    },
]
