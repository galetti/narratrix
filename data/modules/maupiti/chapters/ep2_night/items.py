from __future__ import annotations

from engine.schema import ObjectData, RecipeData

ITEMS: dict[str, ObjectData] = {
    "anita_anonymous_letter": {
        "id": "anita_anonymous_letter",
        "name": "Anonymer Brief an Anita",
        "aliases": [
            "anonymer brief",
            "anonymer zettel",
            "brief",
            "brief an anita",
            "zettel",
            "nachricht",
            "anitas brief",
        ],
        "desc": "Ein hastig gefalteter, anonymer Zettel aus einfachem Papier ohne Absender, adressiert an Anita.",
        "location": "saloon",
        "type": "item",
        "takeable": True,
        "readable": True,
        "read_text": (
            "„Anita – wenn Sie die Wahrheit über Marie und die Bamboo erfahren wollen, "
            "kommen Sie heute Nacht um Punkt 00:00 Uhr allein zum alten Brunnen.“"
        ),
        "weight": 0.05,
    },
    "pirates_book": {
        "id": "pirates_book",
        "name": "Buch „Die Piraten“",
        "aliases": [
            "piratenbuch",
            "buch",
            "piraten",
            "die piraten",
            "buch die piraten",
            "roman",
            "pirates_book",
        ],
        "desc": (
            "Ein abgegriffener, in dunkles Leder gebundener Roman über die Piraten der Südsee. "
            "Einige Seiten sind hastig markiert."
        ),
        "location": "inventory",
        "type": "item",
        "takeable": True,
        "readable": True,
        "read_text": (
            "„Die Piraten der Gesellschaftsinseln“ – auf einer der letzten Seiten sind mit Bleistift "
            "ein Brunnen, ein Gezeitenteich und die Worte „Drei Tote wiegen zwei Tote“ unterstrichen."
        ),
        "weight": 0.6,
    },
}

COMBINATIONS: list[RecipeData] = []
