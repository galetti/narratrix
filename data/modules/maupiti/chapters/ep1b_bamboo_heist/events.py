from __future__ import annotations

from engine.schema import EventData, NarrativeTreeData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "ep1b_recover_book": {
        "title": "Spur an Bord der Bamboo",
        "desc": "Der Einbrecher ist mit dem Piratenbuch Richtung Bamboo entkommen. Finde heraus, wer an Bord dahintersteckt, und hole das Buch zurück.",
        "start_stage": 0,
        "stages": {
            0: "Sprich am Pier mit Chris oder suche an Bord der Bamboo nach einer Spur zum Einbrecher",
            1: "Schließe Roys Schublade in seiner Kabine auf und sichere das Piratenbuch",
            2: "Das Piratenbuch ist zurückerobert",
        },
        "transitions": {0: [1, 2], 1: [2]},
        "outcomes": {
            "recovered_from_bamboo": "Du hast das Piratenbuch aus Roys verschlossener Schublade an Bord der Bamboo zurückgeholt und Roy überführt.",
        },
        "exclusive_with": [],
    }
}

NARRATIVE_TREES: dict[str, NarrativeTreeData] = {
    "ep1b_bamboo_recovery": {
        "title": "Rückeroberung an Bord der Bamboo",
        "start_node": "hunting_lead",
        "auto_start": True,
        "carry_over": True,
        "nodes": {
            "hunting_lead": {
                "branches": [
                    {
                        "id": "book_secured_direct",
                        "priority": 100,
                        "to": "book_recovered",
                        "condition": {"type": "inventory", "item": "pirates_book"},
                    },
                    {
                        "id": "chris_gave_key",
                        "priority": 80,
                        "to": "key_acquired",
                        "condition": {"type": "knowledge", "value": "ep1b_chris_helped"},
                        "quest_update": {"id": "ep1b_recover_book", "stage": 1},
                        "message": "Mit Chris' Ersatzschlüssel kannst du nun Roys Schublade auf der Bamboo öffnen.",
                    },
                ],
            },
            "key_acquired": {
                "branches": [
                    {
                        "id": "book_secured",
                        "priority": 100,
                        "to": "book_recovered",
                        "condition": {"type": "inventory", "item": "pirates_book"},
                    }
                ],
            },
            "book_recovered": {
                "terminal": True,
                "outcome": "recovered_from_bamboo",
                "on_enter": {
                    "message": (
                        "Du hältst das Piratenbuch wieder in den Händen – und damit den Beweis, dass Roy dich in "
                        "Maries Zimmer niedergeschlagen hat! Beim Durchblättern fällt dir auf einer der letzten "
                        "Seiten eine mit Bleistift unterstrichene Notiz über einen Brunnen, einen Gezeitenteich "
                        "und die Worte „Drei Tote wiegen zwei Tote“ ins Auge. Mit einbrechender Nacht kehrst du "
                        "zu Maguys Salon zurück."
                    ),
                    "effects": [
                        {"type": "learn", "fact": "ep1_roy_identified"},
                        {"type": "learn", "fact": "ep1b_book_recovered"},
                        {"type": "quest_complete", "id": "ep1b_recover_book", "outcome": "recovered_from_bamboo"},
                        {"type": "load_chapter", "chapter": "data.modules.maupiti.chapters.ep2_night.config"},
                    ],
                },
            },
        },
    }
}

EVENTS: list[EventData] = [
    {
        "id": "ep1b_start_quest",
        "trigger": "location",
        "location": "pier",
        "effects": [
            {"type": "learn", "fact": "ep1b_started"},
            {"type": "quest_start", "id": "ep1b_recover_book"},
        ],
    },
]
