from __future__ import annotations

from engine.constants import LOC_VOID, TYPE_CONTAINER, TYPE_FIXTURE, TYPE_ITEM
from engine.schema import ObjectData, RecipeData

ITEMS: dict[str, ObjectData] = {
    "marie_door": {
        "id": "marie_door",
        "name": "Maries Zimmertür",
        "aliases": ["tuer marie", "maries tuer", "tür zu marie", "maries zimmertür"],
        "location": "saloon",
        "linked_exit": "northeast",
        "type": TYPE_FIXTURE,
        "is_open": False,
        "is_locked": True,
        "locked_msg": "Maguy lässt niemanden unangekündigt in Maries Zimmer. Sprich zuerst mit ihr im Salon.",
        "acoustic_damping": 0.2,
        "desc": "Die schwere Holztür zu Maries Zimmer.",
    },
    "dollars": {
        "id": "dollars",
        "name": "Dollarnoten",
        "aliases": ["geld", "dollar", "dollars", "bargeld", "noten"],
        "location": "jerome_dresser",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 35,
        "weight": 0.05,
        "desc": "35 Dollar in abgegriffenen Scheinen – nützlich, falls jemand auf der Insel für Informationen bezahlt werden will.",
    },
    "jerome_letter": {
        "id": "jerome_letter",
        "name": "Brief an Jérôme",
        "aliases": ["brief", "empfehlungsschreiben", "schreiben"],
        "location": "jerome_dresser",
        "type": TYPE_ITEM,
        "weight": 0.05,
        "desc": (
            "Ein zerknittertes Empfehlungsschreiben an 'Jérôme Lange, Privatdetektiv'. "
            "Es sollte dich zu einem Fall nach Japan führen – bevor Zyklon Harry die Brisban nach Maupiti zwang."
        ),
    },
    "listening_glass": {
        "id": "listening_glass",
        "name": "Trinkglas",
        "aliases": ["glas", "trinkglas", "horchglas"],
        "location": "kitchen_cupboard",
        "type": TYPE_ITEM,
        "weight": 0.2,
        "is_tool": True,
        "acoustic_boost": 0.45,
        "fragile": True,
        "desc": "Ein dünnwandiges Wasserglas. An eine geschlossene Tür gedrückt, verstärkt es selbst leises Flüstern.",
    },
    "piano_cord": {
        "id": "piano_cord",
        "name": "Klavierschnur",
        "aliases": ["schnur", "klavierschnur", "seil", "kordel"],
        "location": "saloon",
        "type": TYPE_ITEM,
        "weight": 0.3,
        "desc": "Eine reißfeste, geflochtene Schnur, die am Wandnetz neben dem Klavier hängt.",
    },
    "jewel_box": {
        "id": "jewel_box",
        "name": "Schmuckkästchen",
        "aliases": ["schmuckkaestchen", "kaestchen", "kästchen", "schatulle"],
        "location": "marie_aquarium",
        "type": TYPE_CONTAINER,
        "is_open": False,
        "is_locked": True,
        "weight": 0.8,
        "locked_msg": "Das Schmuckkästchen ist durch sechs farbige Steine gesichert. Dir fehlt noch die richtige Reihenfolge.",
        "desc": "Ein kunstvoll verziertes Kästchen aus Maries Geheimfach hinter dem Aquarium.",
    },
    "old_coin": {
        "id": "old_coin",
        "name": "Alte Münze",
        "aliases": ["muenze", "münze", "goldmuenze"],
        "location": "marie_floorboard",
        "type": TYPE_ITEM,
        "weight": 0.05,
        "desc": "Eine angelaufene Münze mit seltsamer Prägung, versteckt unter Maries lockerer Diele.",
    },
    "code_sheet_1": {
        "id": "code_sheet_1",
        "name": "Verschlüsselter Zettel #1",
        "aliases": ["zettel", "code", "notiz", "papier"],
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "weight": 0.02,
        "desc": "Ein Blatt mit Zahlen und Buchstaben aus dem Geheimfach des Klaviers.",
    },
    "pirates_book": {
        "id": "pirates_book",
        "name": "Buch 'Die Piraten'",
        "aliases": ["buch", "piraten", "piratenbuch", "die piraten"],
        "location": "marie_bookshelf",
        "type": TYPE_ITEM,
        "weight": 0.6,
        "desc": "Ein abgegriffenes Buch über die Piraten von Maupiti. Mehrere Stellen über den alten Brunnen sind unterstrichen.",
    },
}

COMBINATIONS: list[RecipeData] = [
    {
        "verb": "use",
        "items": ["old_coin", "saloon_piano"],
        "condition": {"type": "knowledge", "value": "ep1_overheard_piano_hint"},
        "message": (
            "Mit der alten Münze hebelst du geschickt die Frontblende des Klaviers auf – "
            "das verborgene Resonanzfach springt auf!"
        ),
        "effects": [
            {"type": "update_object", "target": "saloon_piano", "updates": {"is_open": True}},
            {"type": "learn", "fact": "ep1_piano_opened"},
        ],
    },
]
