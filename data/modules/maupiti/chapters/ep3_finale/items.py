from __future__ import annotations

from engine.constants import (
    LOC_VOID,
    TYPE_CONTAINER,
    TYPE_FIXTURE,
    TYPE_ITEM,
    TYPE_SCENERY,
    TYPE_SURFACE,
)
from engine.schema import ObjectData, RecipeData

ITEMS: dict[str, ObjectData] = {
    # --- Sturmtür des Salons (verriegelt während des Abschlussplädoyers) ---
    "saloon_front_door": {
        "id": "saloon_front_door",
        "name": "Verandatür",
        "aliases": [
            "verandatuer",
            "verandatür",
            "haustuer",
            "haustür",
            "ausgangstuer",
            "ausgangstür",
            "eingangstuer",
            "eingangstür",
            "salontuer",
            "salontür",
        ],
        "location": "saloon",
        "linked_exit": "south",
        "type": TYPE_FIXTURE,
        "is_open": True,
        "is_locked": False,
        "locked_msg": (
            "Der Tropensturm rüttelt mit voller Wucht an der Verandatür – "
            "niemand kann die Villa verlassen, bevor dein Abschlussplädoyer abgeschlossen ist."
        ),
        "acoustic_damping": 0.25,
        "desc": (
            "Die schwere Flügeltür zur Veranda von Maguys Gästehaus. "
            "Ein eiserner Querriegel hält ihr bei Bedarf auch im stärksten Zyklon stand."
        ),
    },
    # --- Klavier (bereits entriegelt, mit Play-Hook wenn Liedzettel dabei) ---
    "saloon_piano": {
        "id": "saloon_piano",
        "name": "Klavier",
        "aliases": ["klavier", "piano", "fluegel", "flügel"],
        "location": "saloon",
        "type": TYPE_CONTAINER,
        "is_open": False,
        "is_locked": False,
        "hide_container_tag": True,
        "persist_across_chapters": True,
        "playable": True,
        "play_text": (
            "Du drückst ein paar Tasten auf dem verstimmten Klavier. "
            "Wenn du Maries markierten Liedzettel kennst, kannst du gezielt ihre Melodie anschlagen."
        ),
        "play_audience_text": "Aus dem Raum dringt ein unüberhörbares, verächtliches Schnauben.",
        "play_noise": 0.4,
        "desc": "Ein altes, leicht verstimmtes Klavier mit poliertem Holzgehäuse.",
    },
    # --- Carry-over / Standalone-Objekte ---
    "marie_song_list": {
        "id": "marie_song_list",
        "name": "Maries Liedzettel",
        "aliases": ["liedzettel", "liederliste", "songliste", "liedliste"],
        "location": "marie_room",
        "type": TYPE_ITEM,
        "read_text": (
            "Eine handgeschriebene Liste mit Liedern, die Marie im Salon am Klavier spielte. "
            "„Nacht über Bora Bora“ ist mit einem kleinen Kreuz markiert."
        ),
        "weight": 0.02,
        "desc": (
            "Eine handgeschriebene Liste mit Liedern, die Marie im Salon am Klavier spielte. "
            "Ein Titel ist mit einem kleinen Kreuz markiert."
        ),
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
            "verschluesselter codezettel",
            "verschlüsselter codezettel",
        ],
        "desc": "Ein gefalteter Notizzettel mit einer Kolonne aus Buchstabenpaaren.",
        "location": "roy_drawer",
        "type": TYPE_ITEM,
        "read_text": "Code #1: ‚XQ VM KP TR LB …‘ – ohne das Schachbuch als Spiegelmatrix ergibt die Folge keinen Sinn.",
        "weight": 0.02,
    },
    "code_sheet_2": {
        "id": "code_sheet_2",
        "name": "Verschlüsselter Codezettel #2",
        "aliases": [
            "codezettel #2",
            "codezettel 2",
            "code 2",
            "code #2",
            "zweiter code",
            "zweiter codezettel",
            "codeblatt 2",
        ],
        "desc": "Ein frisches Blatt aus dem Resonanzfach des Klaviers, bedeckt mit eng gesetzten Buchstabenpaaren.",
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "read_text": (
            "Code #2: ‚DK LP ZN RV BM …‘ – das gleiche 8×8-Spiegelmuster wie auf dem ersten Codezettel."
        ),
        "weight": 0.02,
    },
    "chess_book": {
        "id": "chess_book",
        "name": "Altes Schachbuch",
        "aliases": ["schachbuch", "altes schachbuch", "buch", "handbuch", "schach", "chess_book"],
        "desc": (
            "Ein abgegriffenes Handbuch über klassische Schachpartien, mit handschriftlichen "
            "Randnotizen zu Spiegelungen auf einem 8×8-Brett."
        ),
        "location": "roy_cabin",
        "type": TYPE_ITEM,
        "read_text": (
            "Am Rand neben einem 8×8-Diagramm steht in krakeliger Schrift: "
            "„Jedes Paar spiegelt sich über die Mittelachse des Bretts.“"
        ),
        "weight": 0.4,
    },
    "diamond": {
        "id": "diamond",
        "name": "Funkelnder Diamant",
        "aliases": ["diamant", "funkelnder diamant", "edelstein", "juwel", "stein", "diamond"],
        "desc": "Ein kleiner, geschliffener Diamant, dessen Facetten im schwachen Licht kalt aufblitzen.",
        "location": "juste_hut",
        "type": TYPE_ITEM,
        "weight": 0.02,
    },
    "medaillon": {
        "id": "medaillon",
        "name": "Goldenes Medaillon",
        "aliases": ["medaillon", "medallion", "goldenes medaillon", "amulett", "anhaenger", "anhänger"],
        "desc": "Ein zerkratztes goldenes Medaillon, in dessen feinen Ritzen noch Spuren von Korallensand haften.",
        "location": "north_beach",
        "type": TYPE_ITEM,
        "read_text": "Auf der Innenseite sind die Initialen „M & B“ sauber eingraviert.",
        "weight": 0.05,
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
        "locked_msg": "Die verkrustete Eisenkassette klemmt fest – mit einem schweren Gegenstand oder Schlüssel könntest du das verrostete Schloss aufbrechen.",
        "open_desc": "Die aufgebrochene Eisenkassette ist innen feucht; auf einem vergilbten Schuldschein steht ‚Bamboo – Lieferung Walassou‘.",
        "read_text": "Im Inneren klebt ein durchnässter Lieferschein mit der Aufschrift ‚Bamboo – Lieferung Walassou‘.",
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
        "location": "juste_hut",
        "type": TYPE_FIXTURE,
    },
    "wig": {
        "id": "wig",
        "name": "Blonde Perücke",
        "aliases": ["peruecke", "perücke", "blonde peruecke", "blonde perücke", "wig"],
        "desc": "Eine angesengte, feuchte und sorgfältig gearbeitete blonde Perücke mit Spuren von gelben Algen.",
        "location": "juste_cupboard",
        "type": TYPE_ITEM,
        "on_examine": [{"type": "learn", "fact": "ep3_inspected_wig"}],
        "on_read": [{"type": "learn", "fact": "ep3_inspected_wig"}],
        "read_text": "Im Futter ist eine feine Pariser Maßnummer eingenäht – dieselbe blonde Tarnperücke, unter der die schwarzhaarige Lucie auf der Insel auftrat.",
        "weight": 0.15,
    },
    "lucie_photo": {
        "id": "lucie_photo",
        "name": "Foto von Lucie",
        "aliases": ["foto", "lucies foto", "bild", "photographie", "fotografie", "uniformfoto"],
        "desc": "Ein leicht abgegriffenes Schwarzweißfoto einer jungen Frau mit kurzem, schwarzem Haar in Uniform.",
        "location": "chris_cupboard",
        "type": TYPE_ITEM,
        "on_examine": [{"type": "learn", "fact": "ep3_saw_lucie_photo"}],
        "on_read": [{"type": "learn", "fact": "ep3_saw_lucie_photo"}],
        "read_text": "Auf der Rückseite steht in ordentlicher Handschrift: „Lucie – Operation Ciceron“.",
        "weight": 0.02,
    },
    # --- Piratenhöhle: Relief, Waage, 3 Schädel-Gewichte, Versteck & Hauptbuch ---
    "pirate_reliefs": {
        "id": "pirate_reliefs",
        "name": "Verwitterte Reliefs",
        "aliases": ["reliefs", "relief", "wand", "tropfsteine", "inschrift", "pirateninschrift"],
        "location": "pirate_cave",
        "type": TYPE_SCENERY,
        "read_text": (
            "„Drei Tote wiegen zwei Tote – lege das Gewicht der drei Gefallenen auf die steinerne Waage, "
            "und das Eisen dreht sich auf das Signal der Piraten.“"
        ),
        "desc": (
            "In den Kalkstein gemeißelte Symbole von Ankern, Sternen und drei Totenköpfen. "
            "Unter dem Relief zieht sich eine tiefe Kerbe bis zur steinernen Waage."
        ),
    },
    "pirate_scale": {
        "id": "pirate_scale",
        "name": "Steinerne Waage",
        "aliases": ["waage", "steinwaage", "piratenwaage", "schale", "waagschale"],
        "location": "pirate_cave",
        "type": TYPE_SURFACE,
        "is_scale": True,
        "scale_display_fmt": "Der steinerne Waagebalken neigt sich und zeigt eine Belastung von {weight:.2f} kg an.",
        "desc": (
            "Eine schwere, verwitterte Steinwaage, deren eiserner Balken über eine Kette "
            "tief in die Felswand greift."
        ),
    },
    "pirate_skull_1": {
        "id": "pirate_skull_1",
        "name": "Kleiner Bronzeschädel",
        "aliases": [
            "bronzeschädel",
            "bronzeschadel",
            "erster schädel",
            "erster schaedel",
            "schaedel 1",
            "schädel 1",
            "kleiner schädel",
            "gewicht 1",
        ],
        "location": "pirate_vase",
        "type": TYPE_ITEM,
        "weight": 0.5,
        "desc": "Ein ein Pfund (0,5 kg) schwerer, hohl gegossener Bronzeschädel mit der Ziffer ‚I‘ auf der Stirn.",
    },
    "pirate_skull_2": {
        "id": "pirate_skull_2",
        "name": "Zweiter Bronzeschädel",
        "aliases": [
            "zweiter bronzeschädel",
            "zweiter bronzeschadel",
            "zweiter schädel",
            "zweiter schaedel",
            "schaedel 2",
            "schädel 2",
            "gewicht 2",
        ],
        "location": "in_the_well",
        "type": TYPE_ITEM,
        "weight": 0.5,
        "desc": "Ein ein Pfund (0,5 kg) schwerer Bronzeschädel aus dem Becken am Grund des Brunnens, markiert mit ‚II‘.",
    },
    "pirate_skull_3": {
        "id": "pirate_skull_3",
        "name": "Schwerer Eisenschädel",
        "aliases": ["eisenschädel", "eisenschaedel", "schwerer schädel", "schaedel 3", "schädel 3", "gewicht 3"],
        "location": "pirate_cave",
        "type": TYPE_ITEM,
        "weight": 1.0,
        "desc": "Ein massiver, ein Kilogramm schwerer Eisenschädel mit der Gravur ‚III‘.",
    },
    "pirate_cache": {
        "id": "pirate_cache",
        "name": "Piratenversteck",
        "aliases": ["versteck", "piratenversteck", "nische", "fach", "steinplatte", "tresor", "eisenklappe", "klappe", "felsfach"],
        "location": "pirate_cave",
        "type": TYPE_CONTAINER,
        "is_open": False,
        "is_locked": True,
        "locked_msg": "Der steinerne Mechanismus rührt sich nicht – er scheint mit der Waage verbunden zu sein.",
        "desc": "Eine in den Fels eingelassene Eisenklappe neben den Reliefs.",
    },
    "smuggling_ledger": {
        "id": "smuggling_ledger",
        "name": "Schmuggel-Hauptbuch",
        "aliases": ["hauptbuch", "schmuggelbuch", "buch", "ledger", "dokumente", "beweisbuch"],
        "location": "pirate_cache",
        "type": TYPE_ITEM,
        "on_examine": [{"type": "learn", "fact": "ep3_read_smuggling_ledger"}],
        "on_read": [{"type": "learn", "fact": "ep3_read_smuggling_ledger"}],
        "read_text": (
            "Lieferlisten für Waffen auf der Bamboo, unterschrieben von ‚Dame in Schwarz (Marie)‘ "
            "und quittiert von ‚R.‘ – samt Notiz über eine vorgetäuschte Entführung vor dem Sturm."
        ),
        "weight": 0.4,
        "desc": "Ein wachstuchgebundenes Hauptbuch voller Daten, Hafenstempel und Unterschriften.",
    },
    # --- Leiche am Südstrand (18:30) ---
    "lucie_body": {
        "id": "lucie_body",
        "name": "Angespülte Leiche",
        "aliases": [
            "leiche",
            "angespuelte leiche",
            "angespülte leiche",
            "tote",
            "leichnam",
            "koerper",
            "körper",
            "lucie",
            "lucies leiche",
        ],
        "location": LOC_VOID,
        "type": TYPE_FIXTURE,
        "on_examine": [
            {"type": "learn", "fact": "ep3_lucie_body_inspected"},
            {
                "type": "message",
                "log_type": "info",
                "message": (
                    "Du kniest neben der Toten nieder: kurzes schwarzes Haar und ein schlichtes "
                    "Dienstarmband – das ist nicht die blonde Marie!"
                ),
            },
        ],
        "desc": (
            "Die Brandung hat eine junge Frau an den Südstrand gespült. Ihr Gesicht ist vom Meer "
            "entstellt, doch ihr kurzes, schwarzes Haar widerspricht allem, was man über die blonde Marie erzählt. "
            "Am Handgelenk schimmert ein schlichtes Dienstarmband, wie es verdeckte Ermittler tragen."
        ),
    },
}

COMBINATIONS: list[RecipeData] = [
    {
        "id": "ep3_play_marie_song",
        "verb": "use",
        "items": ["marie_song_list", "saloon_piano"],
        "condition": {"type": "knowledge", "value": "ep3_code2_found", "not": True},
        "message": (
            "Du schlägst die markierten Takte von „Nacht über Bora Bora“ auf dem alten Klavier an. "
            "Im Resonanzkasten klickt eine verborgene Feder, und ein zweiter verschlüsselter Codezettel "
            "fällt dir entgegen!"
        ),
        "effects": [
            {"type": "update_object", "target": "saloon_piano", "updates": {"is_open": True}},
            {"type": "spawn_item", "item": "code_sheet_2", "location": "saloon_piano"},
            {"type": "learn", "fact": "ep3_code2_found"},
        ],
    },
    {
        "id": "ep3_decode_code1",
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
        "id": "ep3_decode_code2",
        "verb": "use",
        "items": ["chess_book", "code_sheet_2"],
        "condition": {"type": "knowledge", "value": "ep3_code2_decoded", "not": True},
        "message": (
            "Mit der 8×8-Spiegelmatrix entschlüsselst du auch Codezettel #2: "
            "„WAFFENLIEFERUNG BEREIT – DAME IN SCHWARZ BESTÄTIGT. MARIE.“"
        ),
        "effects": [
            {"type": "learn", "fact": "ep3_code2_decoded"},
            {
                "type": "update_object",
                "target": "code_sheet_2",
                "updates": {
                    "read_text": "Code #2 (entschlüsselt): „WAFFENLIEFERUNG BEREIT – DAME IN SCHWARZ BESTÄTIGT. MARIE.“"
                },
            },
        ],
    },
    {
        "id": "ep3_open_strongbox_ashtray",
        "verb": "use",
        "items": ["kitchen_ashtray", "strongbox"],
        "condition": {"type": "knowledge", "value": "ep3_strongbox_opened", "not": True},
        "message": (
            "Mit einem kräftigen Schlag des schweren Glasaschenbechers sprengst du das verrostete Schloss "
            "der Geldkassette! Darin klebt ein feuchter Lieferschein: ‚Bamboo – Lieferung Walassou‘."
        ),
        "effects": [
            {"type": "update_object", "target": "strongbox", "updates": {"is_locked": False, "is_open": True}},
            {"type": "learn", "fact": "ep3_strongbox_opened"},
        ],
    },
    {
        "id": "ep3_open_strongbox_ironkey",
        "verb": "use",
        "items": ["pirate_cave_key", "strongbox"],
        "condition": {"type": "knowledge", "value": "ep3_strongbox_opened", "not": True},
        "message": (
            "Mit dem schweren Eisenschlüssel hebelst du das verkrustete Schloss der Geldkassette auf! "
            "Innen liegt ein durchnässter Lieferschein: ‚Bamboo – Lieferung Walassou‘."
        ),
        "effects": [
            {"type": "update_object", "target": "strongbox", "updates": {"is_locked": False, "is_open": True}},
            {"type": "learn", "fact": "ep3_strongbox_opened"},
        ],
    },
]
