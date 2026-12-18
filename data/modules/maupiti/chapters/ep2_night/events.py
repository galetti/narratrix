from __future__ import annotations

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
    }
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
]
