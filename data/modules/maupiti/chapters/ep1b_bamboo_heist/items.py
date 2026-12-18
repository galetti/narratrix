from __future__ import annotations

from engine.schema import ObjectData, RecipeData

ITEMS: dict[str, ObjectData] = {
    "roy_drawer": {
        "id": "roy_drawer",
        "name": "Schublade in Roys Kabine",
        "aliases": [
            "schublade",
            "fach",
            "kommode",
            "roys schublade",
            "kajuetenschublade",
            "kajütenschublade",
            "holzschublade",
        ],
        "desc": "Eine robuste Kajütenschublade mit einem Messingschloss, an dem frische Kratzer zu sehen sind.",
        "location": "roy_cabin",
        "type": "container",
        "is_open": False,
        "is_locked": True,
        "key_id": "roy_drawer_key",
        "locked_msg": "Die Kajütenschublade ist fest abgeschlossen. Ohne einen passenden Schlüssel kommst du hier nicht weiter.",
        "openable": True,
        "max_weight": 8.0,
        "takeable": False,
    },
    "roy_drawer_key": {
        "id": "roy_drawer_key",
        "name": "Ersatzschlüssel für Roys Schublade",
        "aliases": [
            "ersatzschluessel",
            "ersatzschlüssel",
            "schluessel",
            "schlüssel",
            "kajuetenschluessel",
            "kajütenschlüssel",
            "messingschluessel",
            "messingschlüssel",
            "schubladenschluessel",
            "schubladenschlüssel",
        ],
        "desc": "Ein kleiner, leicht öliger Messingschlüssel, den Chris für die Kajütenschlösser der Bamboo aufbewahrt.",
        "location": "chris_cabin",
        "type": "item",
        "takeable": True,
        "weight": 0.1,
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
        "location": "roy_drawer",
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
