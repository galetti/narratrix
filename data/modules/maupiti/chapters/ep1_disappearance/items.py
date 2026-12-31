from __future__ import annotations

from engine.constants import LOC_VOID, TYPE_CONTAINER, TYPE_FIXTURE, TYPE_ITEM
from engine.schema import ObjectData, RecipeData

ITEMS: dict[str, ObjectData] = {
    "marie_door": {
        "id": "marie_door",
        "name": "Maries Zimmertür",
        "aliases": ["tuer marie", "tür marie", "maries tuer", "maries tür", "tür zu marie", "maries zimmertuer", "maries zimmertür"],
        "location": "saloon",
        "linked_exit": "northeast",
        "type": TYPE_FIXTURE,
        "is_open": False,
        "is_locked": True,
        "locked_msg": "Maguy lässt niemanden unangekündigt in Maries Zimmer. Sprich zuerst mit ihr im Salon.",
        "acoustic_damping": 0.2,
        "desc": "Die schwere Holztür zu Maries Zimmer.",
    },
    "anita_door": {
        "id": "anita_door",
        "name": "Anitas Zimmertür",
        "aliases": ["tuer anita", "tür anita", "anitas tuer", "anitas tür", "tür zu anita", "anitas zimmertuer", "anitas zimmertür"],
        "location": "saloon",
        "linked_exit": "east",
        "type": TYPE_FIXTURE,
        "is_open": False,
        "is_locked": False,
        "persist_across_chapters": True,
        "acoustic_damping": 0.25,
        "desc": "Eine weiß gestrichene Tür zu Anitas Zimmer.",
    },
    "roy_drawer": {
        "id": "roy_drawer",
        "name": "Schublade",
        "aliases": ["schublade", "fach", "roys schublade"],
        "location": "roy_cabin",
        "type": TYPE_CONTAINER,
        "is_open": False,
        "is_locked": False,
        "desc": "Eine klemmende Holzschublade unter Roys Koje.",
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
        "aliases": ["notgroschen", "bobs geld", "bob geld", "geld", "dollar", "dollars"],
        "location": "bob_wardrobe",
        "owner": "bob",
        "private": True,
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
        "aliases": ["erspartes", "roys geld", "roy geld", "geld", "dollar", "dollars"],
        "location": "roy_drawer",
        "owner": "roy",
        "private": True,
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 20,
        "weight": 0.05,
        "desc": "Sorgfältig gefaltete Dollarscheine, tief in Roys Schublade versteckt.",
    },
    "dollars_anton_stash": {
        "id": "dollars_anton_stash",
        "name": "Antons Wechselgeld",
        "aliases": ["wechselgeld", "antons geld", "anton geld", "geld", "dollar", "dollars"],
        "location": "anton_cupboard",
        "owner": "anton",
        "private": True,
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 10,
        "weight": 0.05,
        "desc": "Kleingeld und ein paar zerknitterte Dollarscheine aus Antons Wandschrank.",
    },
    "dollars_garden_cache": {
        "id": "dollars_garden_cache",
        "name": "Vergrabener Geldbeutel",
        "aliases": ["geldbeutel", "vergrabenes geld", "garten geld", "geld", "dollar", "dollars"],
        "location": "garden_stone_slab",
        "private": True,
        "witness_block_msg": "Solange {npc} zusieht, steckst du das Versteck aus dem Garten nicht einfach ein.",
        "type": TYPE_ITEM,
        "is_resource": True,
        "resource_id": "dollars",
        "count": 30,
        "weight": 0.05,
        "desc": "Ein lederner Beutel mit Münzen und Scheinen.",
    },
    "dollars_pirate_cache": {
        "id": "dollars_pirate_cache",
        "name": "Piratenschatz",
        "aliases": ["schatz", "piratengold", "goldmuenzen", "goldmünzen", "geld", "dollar", "dollars"],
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
            "'Lieber Monsieur Lange,\n"
            "unser Kontor in Yokohama erwartet Ihre Ankunft mit der nächsten verlässlichen Passage. "
            "Kapitän Bob übernimmt auf der Brisban Ihre Überfahrt bis nach Japan; halten Sie dieses "
            "Empfehlungsschreiben bei Ankunft für Konsul Morimoto bereit.'\n"
            "Darunter klebt ein feuchter Stempel der Hafenbehörde – Zyklon Harry hat deine Weiterreise "
            "vorerst auf Maupiti unterbrochen."
        ),
    },
    "piano_cord": {
        "id": "piano_cord",
        "name": "Klavierschnur",
        "aliases": ["schnur", "klavierschnur", "seil", "kordel"],
        "location": "saloon",
        "type": TYPE_ITEM,
        "weight": 0.3,
        "desc": "Eine reißfeste, geflochtene Schnur aus dem Salon.",
    },
    "jewel_box": {
        "id": "jewel_box",
        "name": "Schmuckkästchen",
        "aliases": ["schmuckkaestchen", "schmuckkästchen", "kaestchen", "kästchen", "schatulle"],
        "location": "marie_aquarium",
        "type": TYPE_CONTAINER,
        "is_open": False,
        "is_locked": False,
        "weight": 0.8,
        "on_examine": [{"type": "learn", "fact": "ep1_clue_jewel_box"}],
        "on_open": [{"type": "learn", "fact": "ep1_clue_jewel_box"}],
        "desc": "Ein kunstvoll verziertes Kästchen aus Maries Geheimfach hinter dem Aquarium. Der Deckel schließt mit einem einfachen, aber gut verborgenen Riegel.",
    },
    "bob_letter_to_marie": {
        "id": "bob_letter_to_marie",
        "name": "Bobs Brief an Marie",
        "aliases": ["bobs brief", "liebesbrief", "brief an marie"],
        "location": "jewel_box",
        "type": TYPE_ITEM,
        "weight": 0.02,
        "read_text": (
            "„Marie, wenn das so weitergeht, bringst du uns beide ins Unglück. "
            "Halt dich von diesen Leuten fern, sonst kann ich für nichts mehr garantieren. – Bob“"
        ),
        "desc": (
            "Ein gefalteter Brief, unterschrieben mit 'Bob'. Zwischen den Zeilen klingt "
            "eine deutliche Warnung vor jemandem auf der Insel an."
        ),
    },
    "marie_song_list": {
        "id": "marie_song_list",
        "name": "Maries Liedzettel",
        "aliases": ["liedzettel", "liederliste", "songliste", "liedliste"],
        "location": "jewel_box",
        "type": TYPE_ITEM,
        "weight": 0.02,
        "read_text": (
            "Eine handgeschriebene Liste mit Liedern, die Marie im Salon am Klavier spielte. "
            "„Nacht über Bora Bora“ ist mit einem kleinen Kreuz markiert."
        ),
        "desc": (
            "Eine handgeschriebene Liste mit Liedern, die Marie im Salon am Klavier spielte. "
            "Ein Titel ist mit einem kleinen Kreuz markiert."
        ),
    },
    "old_coin": {
        "id": "old_coin",
        "name": "Alte Münze",
        "aliases": ["muenze", "münze", "goldmuenze", "goldmünze", "alte muenze", "alte münze"],
        "location": "marie_floorboard",
        "type": TYPE_ITEM,
        "weight": 0.05,
        "desc": "Eine angelaufene Münze mit seltsamer Prägung.",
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
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "weight": 0.02,
        "read_text": "Code #1: ‚XQ VM KP TR LB …‘ – ohne den passenden Schlüssel oder ein Chiffrierbuch ergibt die Folge keinen Sinn.",
        "desc": "Ein gefalteter Notizzettel mit einer Kolonne aus Buchstabenpaaren.",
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
        "location": "marie_bookshelf",
        "type": TYPE_ITEM,
        "weight": 0.6,
        "read_text": (
            "„Die Piraten der Gesellschaftsinseln“ – auf einer der letzten Seiten sind mit Bleistift "
            "ein Brunnen, ein Gezeitenteich und die Worte „Drei Tote wiegen zwei Tote“ unterstrichen."
        ),
        "desc": (
            "Ein abgegriffener, in dunkles Leder gebundener Roman über die Piraten der Südsee. "
            "Einige Seiten sind hastig markiert."
        ),
    },
    "garden_paper": {
        "id": "garden_paper",
        "name": "Zerknitterter Notizzettel",
        "aliases": ["notizzettel", "notiz", "zettel", "papier", "drug traffic"],
        "location": "garden_stone_slab",
        "type": TYPE_ITEM,
        "weight": 0.02,
        "desc": "Ein feuchtes, zerknittertes Stück Papier mit flüchtig hingekritzelten Zeilen.",
        "read_text": "'Drug traffic – Bamboo hold / nächste Übergabe nach dem Sturm.'",
    },
    "bamboo_log": {
        "id": "bamboo_log",
        "name": "Logbuch der Bamboo",
        "aliases": ["logbuch", "bordbuch", "buch", "bamboo log"],
        "location": "bruce_desk",
        "type": TYPE_ITEM,
        "weight": 0.5,
        "desc": "Das abgegriffene Bordbuch von Kapitän Bruce. Mehrere Einträge über die Fahrt vor Maupiti sind hastig durchgestrichen.",
        "read_text": "Einträge zu Treibstoff und Kurs wirken geschönt; für die letzte Nacht fehlt jede Positionsangabe.",
    },
    "opium_pipe": {
        "id": "opium_pipe",
        "name": "Opiumpfeife",
        "aliases": ["pfeife", "opium", "opiumpfeife", "opium pipe"],
        "location": "bruce_desk",
        "type": TYPE_ITEM,
        "weight": 0.2,
        "desc": "Eine dunkle Holzpfeife mit süßlich-harzigem Rückstand im Kopf.",
    },
    "bullet": {
        "id": "bullet",
        "name": "Patronenhülse",
        "aliases": ["patrone", "patronenhuelse", "patronenhülse", "huelse", "hülse", "kugel", "messinghuelse"],
        "location": "bamboo_hold",
        "type": TYPE_ITEM,
        "weight": 0.03,
        "desc": "Eine abgefeuerte Messinghülse mit matten Kratzspuren am Rand.",
    },
    "pamphlet": {
        "id": "pamphlet",
        "name": "Politisches Flugblatt",
        "aliases": ["flugblatt", "pamphlet", "protestblatt", "blatt"],
        "location": "anita_dresser",
        "type": TYPE_ITEM,
        "weight": 0.03,
        "desc": "Ein scharf formuliertes Flugblatt gegen koloniale Ausbeutung und Schmuggel im Südpazifik.",
        "read_text": "Anita prangert darin korrupte Schiffskapitäne und geheime Warenlieferungen in der Bucht an.",
    },
    "newspaper": {
        "id": "newspaper",
        "name": "Alte Zeitung",
        "aliases": ["zeitung", "newspaper", "blatt", "paris"],
        "location": "anita_dresser",
        "type": TYPE_ITEM,
        "weight": 0.1,
        "desc": "Eine zerknitterte französische Übersee-Zeitung mit rot angestrichenen Randnotizen.",
        "read_text": "Ein Artikel berichtet über den mysteriösen Tod einer jungen Frau in Paris und eine verschwundene Mitwisserin.",
    },
    "lady_black_letters_1_3": {
        "id": "lady_black_letters_1_3",
        "name": "Briefe der 'Lady in Black'",
        "aliases": ["briefe", "brief", "lady in black", "schwarze dame", "liebesbriefe", "dreierpack briefe"],
        "location": "bob_dresser",
        "type": TYPE_ITEM,
        "weight": 0.05,
        "desc": "Drei auf parfümiertem Briefpapier geschriebene Briefe, unterzeichnet mit 'Lady in Black'.",
        "read_text": "Leidenschaftliche, aber fordernde Zeilen an Bob: Er solle sich auf Maupiti endlich entscheiden und das alte Schweigen brechen.",
    },
    "cigarette_bud": {
        "id": "cigarette_bud",
        "name": "Zigarettenkippe",
        "aliases": ["kippe", "zigarettenkippe", "zigarettenstummel", "zigarette", "stummel"],
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "weight": 0.01,
        "desc": "Eine frisch ausgedrückte Zigarettenkippe derselben starken Marke, die Chris auf der Bamboo raucht.",
    },
    "burnt_wig": {
        "id": "burnt_wig",
        "name": "Angesengte Perücke",
        "aliases": ["peruecke", "perücke", "verbrannte peruecke", "verbrannte perücke", "haar", "haare"],
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "weight": 0.15,
        "desc": "Eine halb verkohlte blonde Frauenperücke mit starkem Brandgeruch.",
    },
}

COMBINATIONS: list[RecipeData] = [
    {
        "verb": "use",
        "items": ["old_coin", "saloon_piano"],
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_overheard_piano_hint"},
                {"type": "knowledge", "value": "ep1_piano_opened", "not": True},
            ],
        },
        "refusal": "Du schiebst die alte Münze prüfend an die Klavierblende, aber ohne zu wissen, wo der Mechanismus sitzt, findest du keinen Halt.",
        "message": (
            "Mit der alten Münze hebelst du geschickt die Frontblende des Klaviers auf – "
            "das verborgene Resonanzfach springt auf!"
        ),
        "effects": [
            {"type": "update_object", "target": "saloon_piano", "updates": {"is_locked": False, "is_open": True}},
            {"type": "learn", "fact": "ep1_piano_opened"},
        ],
    },
    {
        "verb": "use",
        "items": ["kitchen_ashtray", "saloon_piano"],
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_overheard_piano_hint"},
                {"type": "knowledge", "value": "ep1_piano_opened", "not": True},
            ],
        },
        "refusal": "So drückst du nur ziellos gegen das polierte Holz – du solltest erst wissen, wo das Geheimfach des Klaviers liegt.",
        "message": (
            "Mit der schweren Kante des Glasaschenbechers drückst du die klemmende Frontblende des Klaviers auf – "
            "das verborgene Resonanzfach springt auf!"
        ),
        "effects": [
            {"type": "update_object", "target": "saloon_piano", "updates": {"is_locked": False, "is_open": True}},
            {"type": "learn", "fact": "ep1_piano_opened"},
        ],
    },
    {
        "id": "bribe_bob",
        "verb": "use",
        "items": ["dollars", "bob"],
        "ingredients": {"dollars": 25},
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_maguy_briefed"},
                {"type": "knowledge", "value": "ep1_bribed_bob", "not": True},
            ],
        },
        "refusal": "Bob schiebt deine Hand beiseite: 'Behalten Sie Ihr Geld, Jérôme. Ich lasse mich nicht kaufen.'",
        "message": "Bob mustert die Scheine, dann seufzt er und steckt sie ein: 'Sue hat etwas beobachtet – zwischen uns lief nicht alles so harmonisch. Fragen Sie sie.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_bob"},
            {"type": "learn", "fact": "ep1_bribed_bob_beach_hint"},
            {"type": "modify_rel", "npc": "bob", "trust_delta": 15, "suspicion_delta": -10, "add_tags": ["bribed"]},
        ],
    },
    {
        "id": "bribe_anita",
        "verb": "use",
        "items": ["dollars", "anita"],
        "ingredients": {"dollars": 20},
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_maguy_briefed"},
                {"type": "knowledge", "value": "ep1_bribed_anita", "not": True},
            ],
        },
        "refusal": "Anita verschränkt die Arme: 'So billig kaufen Sie mich nicht.'",
        "message": "Anita lässt die Scheine in ihrer Bluse verschwinden: 'Bruce hat am Strand von den Vargas-Brüdern gesprochen.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_anita"},
            {"type": "learn", "fact": "ep1_bribed_anita_vargas_hint"},
            {"type": "modify_rel", "npc": "anita", "trust_delta": 15, "suspicion_delta": -10, "add_tags": ["bribed"]},
        ],
    },
    {
        "id": "bribe_sue",
        "verb": "use",
        "items": ["dollars", "sue"],
        "ingredients": {"dollars": 12},
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_maguy_briefed"},
                {"type": "knowledge", "value": "ep1_bribed_sue", "not": True},
            ],
        },
        "refusal": "Sue schüttelt den Kopf: 'Ich will Ihr Geld nicht.'",
        "message": "Sue zögert, nimmt dann ein paar Scheine: 'Fragen Sie Juste nach dem, was er am Nordstrand gesehen hat.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_sue"},
            {"type": "learn", "fact": "ep1_bribed_sue_juste_hint"},
            {"type": "modify_rel", "npc": "sue", "trust_delta": 15, "suspicion_delta": -10, "add_tags": ["bribed"]},
        ],
    },
    {
        "id": "bribe_anton",
        "verb": "use",
        "items": ["dollars", "anton"],
        "ingredients": {"dollars": 15},
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_maguy_briefed"},
                {"type": "knowledge", "value": "ep1_bribed_anton", "not": True},
            ],
        },
        "refusal": "Anton schaut dich kalt an: 'Versuchen Sie das nicht noch einmal.'",
        "message": "Anton steckt das Geld wortlos ein, dann murmelt er: 'Ich war nicht die ganze Nacht auf Wache.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_anton"},
            {"type": "learn", "fact": "ep1_bribed_anton_watch_hint"},
            {"type": "modify_rel", "npc": "anton", "trust_delta": 15, "suspicion_delta": -10, "add_tags": ["bribed"]},
        ],
    },
    {
        "id": "bribe_juste",
        "verb": "use",
        "items": ["dollars", "juste"],
        "ingredients": {"dollars": 10},
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_maguy_briefed"},
                {"type": "knowledge", "value": "ep1_bribed_juste", "not": True},
            ],
        },
        "refusal": "Juste weicht zurück: 'Das ist nicht richtig, Monsieur.'",
        "message": "Juste steckt das Geld weg und murmelt: 'Die Algen am Nordstrand waren gelb. Gelb wie eine Perücke.'",
        "effects": [
            {"type": "learn", "fact": "ep1_bribed_juste"},
            {"type": "learn", "fact": "ep1_bribed_juste_wig_hint"},
            {"type": "modify_rel", "npc": "juste", "trust_delta": 15, "suspicion_delta": -10, "add_tags": ["bribed"]},
        ],
    },
]
