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
        "desc": "35 Dollar in abgegriffenen Scheinen aus deiner Reisekasse.",
    },
    "dollars_bob_stash": {
        "id": "dollars_bob_stash",
        "name": "Bobs Notgroschen",
        "aliases": ["notgroschen", "bobs geld", "bob geld"],
        "location": "bob_wardrobe",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 25,
        "weight": 0.05,
        "desc": "Ein in ein Tuch gewickeltes Bündel Scheine aus Bobs Kapitänsschrank.",
    },
    "dollars_roy_stash": {
        "id": "dollars_roy_stash",
        "name": "Roys Erspartes",
        "aliases": ["erspartes", "roys geld", "roy geld"],
        "location": "roy_drawer",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 20,
        "weight": 0.05,
        "desc": "Sorgfältig gefaltete Scheine in Roys Schublade – Schwarzgeld, wie es aussieht.",
    },
    "dollars_anton_stash": {
        "id": "dollars_anton_stash",
        "name": "Antons Wechselgeld",
        "aliases": ["wechselgeld", "antons geld", "anton geld"],
        "location": "anton_cupboard",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 10,
        "weight": 0.05,
        "desc": "Kleingeld und ein paar Scheine, die Anton im Wandschrank versteckt hält.",
    },
    "dollars_garden_cache": {
        "id": "dollars_garden_cache",
        "name": "Vergrabener Geldbeutel",
        "aliases": ["geldbeutel", "vergrabenes geld", "garten geld"],
        "location": "garden_stone_slab",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 30,
        "weight": 0.05,
        "desc": "Ein lederner Beutel mit Münzen und Scheinen, unter der losen Steinplatte versteckt.",
    },
    "dollars_pirate_cache": {
        "id": "dollars_pirate_cache",
        "name": "Piratenschatz",
        "aliases": ["schatz", "piratengold", "goldmuenzen", "goldmünzen"],
        "location": "pirate_vase",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 40,
        "weight": 0.2,
        "desc": "Eine Handvoll alter Münzen und vergilbter Banknoten aus der Tonvase der Piratenhöhle.",
    },
    "jerome_letter": {
        "id": "jerome_letter",
        "name": "Brief an Jérôme",
        "aliases": ["brief", "empfehlungsschreiben", "schreiben", "jeromes brief", "jérômes brief", "umschlag"],
        "location": "jerome_dresser",
        "type": TYPE_ITEM,
        "openable": True,
        "is_open": False,
        "weight": 0.05,
        "desc": (
            "Ein zerknitterter, noch versiegelter Briefumschlag, adressiert an 'Jérôme Lange, Privatdetektiv'. "
            "Ein rotes Wachssiegel hält die Klappe verschlossen."
        ),
        "open_desc": (
            "Der geöffnete Umschlag gibt einen gefalteten Bogen feinen Briefpapiers frei, "
            "ausgestellt für 'Jérôme Lange, Privatdetektiv'."
        ),
        "read_text": (
            "»Lieber Monsieur Lange,\n"
            "unser Kontor in Yokohama erwartet Ihre Ankunft mit der nächsten verlässlichen Passage. "
            "Kapitän Bob übernimmt auf der Brisban Ihre Überfahrt bis nach Japan; halten Sie dieses "
            "Empfehlungsschreiben bei Ankunft für Konsul Morimoto bereit.«\n"
            "Darunter klebt ein feuchter Stempel der Hafenbehörde – Zyklon Harry hat deine Weiterreise "
            "vorerst auf Maupiti unterbrochen."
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
        "is_locked": False,
        "weight": 0.8,
        "desc": "Ein kunstvoll verziertes Kästchen aus Maries Geheimfach hinter dem Aquarium. Der Deckel schließt mit einem einfachen, aber gut verborgenen Riegel.",
    },
    "bob_letter_to_marie": {
        "id": "bob_letter_to_marie",
        "name": "Bobs Brief an Marie",
        "aliases": ["bobs brief", "liebesbrief", "brief an marie"],
        "location": "jewel_box",
        "type": TYPE_ITEM,
        "weight": 0.02,
        "desc": (
            "Ein gefalteter Brief in Bobs Handschrift. Zwischen den Zeilen wird deutlich, "
            "dass er Marie vor etwas oder jemandem auf der Insel warnen wollte."
        ),
    },
    "marie_song_list": {
        "id": "marie_song_list",
        "name": "Maries Liedzettel",
        "aliases": ["liedzettel", "liederliste", "songliste", "liedliste"],
        "location": "jewel_box",
        "type": TYPE_ITEM,
        "weight": 0.02,
        "desc": (
            "Eine handgeschriebene Liste mit Liedern, die Marie im Salon am Klavier spielte. "
            "Ein Titel ist mit einem kleinen Kreuz markiert."
        ),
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
    {
        "id": "bribe_bob",
        "verb": "use",
        "items": ["dollars", "bob"],
        "ingredients": {"dollars": 25},
        "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
        "refusal": "Bob schiebt deine Hand beiseite: 'Behalte dein Geld. Ich rede nicht über Marie.'",
        "message": "Bob mustert die Scheine, dann seufzt er und steckt sie ein: 'Sue hat gestern etwas am Nordstrand gesehen. Frag sie.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_bob"},
            {"type": "learn", "fact": "ep1_bribed_bob_beach_hint"},
        ],
    },
    {
        "id": "bribe_anita",
        "verb": "use",
        "items": ["dollars", "anita"],
        "ingredients": {"dollars": 20},
        "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
        "refusal": "Anita verschränkt die Arme: 'So billig kaufst du mich nicht.'",
        "message": "Anita lässt die Scheine in ihrer Bluse verschwinden: 'Bruce hat am Strand von den Vargas-Brüdern gesprochen.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_anita"},
            {"type": "learn", "fact": "ep1_bribed_anita_vargas_hint"},
        ],
    },
    {
        "id": "bribe_sue",
        "verb": "use",
        "items": ["dollars", "sue"],
        "ingredients": {"dollars": 12},
        "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
        "refusal": "Sue schüttelt den Kopf: 'Ich will dein Geld nicht.'",
        "message": "Sue zögert, nimmt dann ein paar Scheine: 'Frag Juste nach dem, was er am Nordstrand gesehen hat.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_sue"},
            {"type": "learn", "fact": "ep1_bribed_sue_juste_hint"},
        ],
    },
    {
        "id": "bribe_anton",
        "verb": "use",
        "items": ["dollars", "anton"],
        "ingredients": {"dollars": 15},
        "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
        "refusal": "Anton schaut dich kalt an: 'Versuch das nicht noch einmal.'",
        "message": "Anton nimmt das Geld ohne ein Wort: 'Ich war nicht die ganze Nacht auf Wache.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_anton"},
            {"type": "learn", "fact": "ep1_bribed_anton_watch_hint"},
        ],
    },
    {
        "id": "bribe_juste",
        "verb": "use",
        "items": ["dollars", "juste"],
        "ingredients": {"dollars": 10},
        "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
        "refusal": "Juste weicht zurück: 'Das ist nicht richtig, Monsieur.'",
        "message": "Juste steckt das Geld weg und murmelt: 'Die Algen am Nordstrand waren gelb. Gelb wie eine Perücke.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_juste"},
            {"type": "learn", "fact": "ep1_bribed_juste_wig_hint"},
        ],
    },
]
