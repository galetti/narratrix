from __future__ import annotations

from engine.constants import LOC_VOID, TYPE_FIXTURE, TYPE_ITEM
from engine.schema import ObjectData, RecipeData

ITEMS: dict[str, ObjectData] = {
    "juste_hut_door": {
        "id": "juste_hut_door",
        "name": "Hüttentür",
        "aliases": ["huettentuer", "hüttentür", "tuer juste", "tür juste", "justes tuer", "justes tür", "tür zur hütte", "tuer"],
        "location": "in_front_of_justes",
        "linked_exit": "west",
        "type": TYPE_FIXTURE,
        "is_open": True,
        "is_locked": False,
        "key_id": "juste_key",
        "locked_msg": "Die Tür zu Justes Hütte ist von außen abgeschlossen – du brauchst den Hüttenschlüssel.",
        "acoustic_damping": 0.35,
        "desc": "Eine wettergegerbte Holztür mit einfachem Messingschloss am Eingang zu Justes Hütte.",
    },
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
        "type": TYPE_ITEM,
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
            "die piraten",
            "buch die piraten",
            "piraten",
            "roman",
            "pirates_book",
        ],
        "desc": (
            "Ein abgegriffener, in dunkles Leder gebundener Roman über die Piraten der Südsee. "
            "Einige Seiten sind hastig markiert."
        ),
        "location": "inventory",
        "type": TYPE_ITEM,
        "read_text": (
            "„Die Piraten der Gesellschaftsinseln“ – auf einer der letzten Seiten sind mit Bleistift "
            "ein Brunnen, ein Gezeitenteich und die Worte „Drei Tote wiegen zwei Tote“ unterstrichen."
        ),
        "weight": 0.6,
    },
    "code_sheet_1": {
        "id": "code_sheet_1",
        "name": "Verschlüsselter Codezettel #1",
        "aliases": [
            "code",
            "codezettel",
            "codezettel #1",
            "codezettel 1",
            "code 1",
            "zettel",
            "notizzettel",
            "blatt",
            "papier",
            "verschluesselter zettel",
            "verschlüsselter zettel",
            "verschluesselter codezettel",
            "verschlüsselter codezettel",
        ],
        "desc": "Ein gefalteter Notizzettel mit einer Kolonne aus Buchstabenpaaren.",
        "location": "saloon_piano",
        "type": TYPE_ITEM,
        "read_text": "Code #1: ‚XQ VM KP TR LB …‘ – ohne den passenden Schlüssel oder ein Chiffrierbuch ergibt die Folge keinen Sinn.",
        "weight": 0.02,
    },
    "diamond": {
        "id": "diamond",
        "name": "Funkelnder Diamant",
        "aliases": ["diamant", "funkelnder diamant", "edelstein", "juwel", "stein", "diamond"],
        "desc": "Ein kleiner, geschliffener Diamant, dessen Facetten im schwachen Licht kalt aufblitzen.",
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "weight": 0.02,
    },
    "medaillon": {
        "id": "medaillon",
        "name": "Goldenes Medaillon",
        "aliases": ["medaillon", "medallion", "goldenes medaillon", "amulett", "anhaenger", "anhänger"],
        "desc": "Ein zerkratztes goldenes Medaillon, in dessen feinen Ritzen noch Spuren von Korallensand haften.",
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "read_text": "Auf der Innenseite sind die Initialen „M & B“ sauber eingraviert.",
        "weight": 0.05,
    },
    "juste_key": {
        "id": "juste_key",
        "name": "Justes Hüttenschlüssel",
        "aliases": [
            "justes schluessel",
            "justes schlüssel",
            "justes huetten-schluessel",
            "justes hütten-schlüssel",
            "huettenschluessel",
            "hüttenschlüssel",
            "huetten-schluessel",
            "hütten-schlüssel",
            "fischerschluessel",
            "fischerschlüssel",
            "messingschluessel",
            "messingschlüssel",
            "schluessel",
            "schlüssel",
        ],
        "desc": "Ein alter, salzverkrusteter Messingschlüssel an einem Stück geflochtener Angelschnur.",
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "weight": 0.05,
    },
    "chess_book": {
        "id": "chess_book",
        "name": "Altes Schachbuch",
        "aliases": ["schachbuch", "altes schachbuch", "buch", "handbuch", "schach", "chess_book"],
        "desc": "Ein abgegriffenes Handbuch über klassische Schachpartien, mit handschriftlichen Randnotizen zu Spiegelungen auf einem 8×8-Brett.",
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "read_text": (
            "Am Rand neben einem 8×8-Diagramm steht in krakeliger Schrift: "
            "„Jedes Paar spiegelt sich über die Mittelachse des Bretts.“"
        ),
        "weight": 0.4,
    },
    "strongbox": {
        "id": "strongbox",
        "name": "Schwere Geldkassette",
        "aliases": [
            "kassette",
            "geldkassette",
            "schwere geldkassette",
            "eisenkassette",
            "metallkassette",
            "schatulle",
            "strongbox",
        ],
        "desc": "Eine schwere, mit Seepocken und nassem Schlick bedeckte Eisenkassette.",
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "openable": True,
        "is_open": False,
        "is_locked": True,
        "locked_msg": "Die schwere Geldkassette ist fest verschlossen und vom Schlick verkrustet – vielleicht lässt sie sich mit einem schweren Hebelwerkzeug bei Tage knacken.",
        "weight": 3.5,
    },
    "juste_body": {
        "id": "juste_body",
        "name": "Leiche von Juste",
        "aliases": [
            "leiche",
            "leiche von juste",
            "leichnam",
            "toter",
            "toter juste",
            "justes leiche",
            "juste",
            "fischer",
            "koerper",
            "körper",
        ],
        "desc": (
            "Der alte Fischer liegt reglos neben seiner Pritsche. Sein Gesicht ist verzerrt, "
            "der Körper bereits kalt. Auf dem Boden finden sich Spuren eines kurzen Gerangels, "
            "und am Ärmel seiner Jacke haften feine Salzkristalle."
        ),
        "on_examine": [{"type": "learn", "fact": "ep2_juste_murdered"}],
        "location": LOC_VOID,
        "type": TYPE_FIXTURE,
    },
    "dollars": {
        "id": "dollars",
        "name": "Dollarnoten",
        "aliases": ["geld", "dollar", "dollars", "dollarnoten", "bargeld", "noten", "scheine", "geldschein", "geldscheine"],
        "location": "jerome_dresser",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 35,
        "weight": 0.05,
        "desc": "Abgegriffene Dollarnoten aus deiner Reisekasse.",
    },
    "dollars_ep2_reserve": {
        "id": "dollars_ep2_reserve",
        "name": "Notreserve an Bord",
        "aliases": ["notreserve", "reserve", "geld", "dollar", "dollars"],
        "location": "jerome_cupboard",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 30,
        "weight": 0.05,
        "desc": "Ein kleines Notbündel Dollarscheine in deinem Kabinenschrank für unvorhergesehene Ausgaben.",
    },
}

COMBINATIONS: list[RecipeData] = [
    {
        "id": "ep2_decode_code1",
        "verb": "use",
        "items": ["chess_book", "code_sheet_1"],
        "condition": {"type": "knowledge", "value": "ep3_code1_decoded", "not": True},
        "message": (
            "Mithilfe der 8×8-Spiegelachse aus dem Schachbuch entschlüsselst du Codezettel #1: "
            "„WIR ERWARTEN DAS BOOT.“ – eine klare Botschaft für Roy und die Bamboo."
        ),
        "effects": [
            {"type": "learn", "fact": "ep3_code1_decoded"},
            {
                "type": "update_object",
                "target": "code_sheet_1",
                "updates": {
                    "read_text": "Code #1 (entschlüsselt): „WIR ERWARTEN DAS BOOT.“"
                },
            },
        ],
    },
    {
        "id": "ep2_bribe_anton",
        "verb": "use",
        "items": ["dollars", "anton"],
        "ingredients": {"dollars": 15},
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep2_overheard_anton_sue"},
                {"type": "knowledge", "value": "ep2_anton_bribed", "not": True},
            ],
        },
        "refusal": "Anton schaut dich kalt an: „Versuchen Sie das nicht noch einmal.“",
        "message": (
            "Anton lässt die Scheine hastig in seiner Jackentasche verschwinden und flüstert: "
            "„Ich war nur kurz bei Sue. Aber auf dem Rückweg habe ich Roy nahe Justes Hütte gesehen!“"
        ),
        "effects": [{"type": "learn", "fact": "ep2_anton_bribed"}],
    },
    {
        "id": "ep2_bribe_sue",
        "verb": "use",
        "items": ["dollars", "sue"],
        "ingredients": {"dollars": 12},
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep2_overheard_anton_sue"},
                {"type": "knowledge", "value": "ep2_sue_bribed", "not": True},
            ],
        },
        "refusal": "Sue schüttelt heftig den Kopf: „Behalten Sie Ihr Geld!“",
        "message": (
            "Sue greift nervös nach den Scheinen und wispert: "
            "„Anton lügt, wenn er behauptet, wir hätten nur geredet! Gegen zwei Uhr habe ich außerdem "
            "eine Laterne Richtung Nordstrand wandern sehen.“"
        ),
        "effects": [{"type": "learn", "fact": "ep2_sue_bribed"}],
    },
]
