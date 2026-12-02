# data/modules/deep_zero/chapters/ep0_arrival/items.py
from __future__ import annotations

from engine.constants import (
    ATTR_ALIASES,
    ATTR_DESC,
    ATTR_ID,
    ATTR_NAME,
    ATTR_WEIGHT,
    LOC_INVENTORY,
    LOC_VOID,
    TYPE_CONTAINER,
    TYPE_FIXTURE,
    TYPE_ITEM,
    TYPE_SURFACE,
)
from engine.schema import ObjectData, RecipeData

ITEMS: dict[str, ObjectData] = {
    # --- INVENTORY ---
    "parents_photo": {
        ATTR_ID: "parents_photo",
        ATTR_NAME: "Foto der Eltern",
        ATTR_DESC: "Ein altes analoges Foto aus deiner Zeit auf der Erde.",
        ATTR_ALIASES: ["foto", "bild", "eltern"],
        "location": LOC_INVENTORY,
        "type": TYPE_ITEM,
        ATTR_WEIGHT: 0.0,
    },
    # --- REWARD & TOOLS ---
    "station_datapad": {
        ATTR_ID: "station_datapad",
        ATTR_NAME: "Stations-Datapad",
        ATTR_DESC: (
            "Dein persönliches Dienst-Datapad für Schichtprotokolle, Messkonsolen und die Ruhezeit-Meldung "
            "in deinem Quartier."
        ),
        ATTR_ALIASES: ["datapad", "pad", "tablet", "logbuch", "schichtplan"],
        "location": LOC_VOID,
        "type": TYPE_ITEM,
        "is_tool": True,
        ATTR_WEIGHT: 0.2,
    },
    "acoustic_stethoscope": {
        ATTR_ID: "acoustic_stethoscope",
        ATTR_NAME: "Akustik-Stethoskop",
        ATTR_DESC: (
            "Ein hochempfindliches Kontaktmikrofon für Struktur- und Körperschallmessungen an Schotts und Leitungen."
        ),
        ATTR_ALIASES: ["stethoskop", "akustik-stethoskop", "sensor", "horchgerät", "mikrofon"],
        "location": "sample_rack",
        "type": TYPE_ITEM,
        "is_tool": True,
        "acoustic_boost": 0.55,
        ATTR_WEIGHT: 0.3,
    },
    # --- PRECISION LAB (WAAGE & GEWICHTE) ---
    "precision_scale": {
        ATTR_ID: "precision_scale",
        ATTR_NAME: "Präzisionswaage",
        ATTR_DESC: (
            "Eine geeichte Laborwaage mit digitaler Anzeige. Dr. Vance benötigt genau 2.00 kg Referenzmasse "
            "für den Tagesabgleich."
        ),
        ATTR_ALIASES: ["waage", "präzisionswaage", "laborwaage", "messwaage"],
        "location": "precision_lab",
        "type": TYPE_SURFACE,
        "is_open": True,
        "is_scale": True,
    },
    "sample_rack": {
        ATTR_ID: "sample_rack",
        ATTR_NAME: "Probenregal",
        ATTR_DESC: "Ein geordnetes Regal mit geeichten Prüfgewichten und Akustik-Werkzeug.",
        ATTR_ALIASES: ["regal", "probenregal", "ablage"],
        "location": "precision_lab",
        "type": TYPE_SURFACE,
        "is_open": True,
    },
    "weight_alpha": {
        ATTR_ID: "weight_alpha",
        ATTR_NAME: "Eichgewicht Alpha (1.2 kg)",
        ATTR_DESC: "Ein polierter Stahlzylinder mit der Gravur '1.20 kg'.",
        ATTR_ALIASES: ["alpha", "gewicht alpha", "eichgewicht alpha", "1.2"],
        "location": "sample_rack",
        "type": TYPE_ITEM,
        ATTR_WEIGHT: 1.2,
    },
    "weight_beta": {
        ATTR_ID: "weight_beta",
        ATTR_NAME: "Eichgewicht Beta (0.8 kg)",
        ATTR_DESC: "Ein kompakter Messingzylinder mit der Gravur '0.80 kg'.",
        ATTR_ALIASES: ["beta", "gewicht beta", "eichgewicht beta", "0.8"],
        "location": "sample_rack",
        "type": TYPE_ITEM,
        ATTR_WEIGHT: 0.8,
    },
    "weight_gamma": {
        ATTR_ID: "weight_gamma",
        ATTR_NAME: "Eichgewicht Gamma (0.5 kg)",
        ATTR_DESC: "Ein kleiner Titanzylinder mit der Gravur '0.50 kg'.",
        ATTR_ALIASES: ["gamma", "gewicht gamma", "eichgewicht gamma", "0.5"],
        "location": "sample_rack",
        "type": TYPE_ITEM,
        ATTR_WEIGHT: 0.5,
    },
    "weight_delta": {
        ATTR_ID: "weight_delta",
        ATTR_NAME: "Eichgewicht Delta (1.5 kg)",
        ATTR_DESC: "Ein schwerer Wolframzylinder mit der Gravur '1.50 kg'.",
        ATTR_ALIASES: ["delta", "gewicht delta", "eichgewicht delta", "1.5"],
        "location": "sample_rack",
        "type": TYPE_ITEM,
        ATTR_WEIGHT: 1.5,
    },
    # --- SERVICE CORRIDOR ---
    "bulkhead_door": {
        ATTR_ID: "bulkhead_door",
        ATTR_NAME: "Wartungsschott",
        ATTR_DESC: (
            "Ein schweres Stahlschott zum äußeren Wartungsring. Es ist während der Routineschicht verriegelt."
        ),
        ATTR_ALIASES: ["schott", "wartungsschott", "tür", "stahlschott"],
        "location": "service_corridor",
        "type": TYPE_CONTAINER,
        "linked_exit": "east",
        "is_open": False,
        "is_locked": True,
        "acoustic_damping": 0.25,
        "locked_msg": (
            "Das Wartungsschott zum äußeren Ring ist während der Routineschicht verriegelt. "
            "Mit einem Akustik-Sensor kannst du aber direkt am Schott lauschen."
        ),
    },
    # --- HANGAR BAY 4 ---
    "charon_shuttle": {
        ATTR_ID: "charon_shuttle",
        ATTR_NAME: "Shuttle 'Charon'",
        ATTR_DESC: "Dein Zubringerschiff steht sauber vertäut auf Landepad 4.",
        ATTR_ALIASES: ["shuttle", "charon", "schiff", "zubringerschiff"],
        "location": "hangar_bay_4",
        "type": TYPE_FIXTURE,
    },
    "welcome_terminal": {
        ATTR_ID: "welcome_terminal",
        ATTR_NAME: "Begrüßungsterminal",
        ATTR_DESC: "Auf dem Display steht: 'WILLKOMMEN AUF DEEP ZERO – DR. THORNE (AKUSTIK & TELEMETRIE).'",
        ATTR_ALIASES: ["terminal", "begrüßungsterminal", "display"],
        "location": "hangar_bay_4",
        "type": TYPE_FIXTURE,
    },
    # --- CENTRAL HUB ---
    "station_map_board": {
        ATTR_ID: "station_map_board",
        ATTR_NAME: "Stationstafel",
        ATTR_DESC: (
            "Lageplan: Norden -> Kern-Galerie, Osten -> Kalibrierungslabor, "
            "Süden -> Stations-Kantine & Quartiere, Westen -> Hangar Bay 4."
        ),
        ATTR_ALIASES: ["tafel", "stationstafel", "lageplan", "karte"],
        "location": "central_hub",
        "type": TYPE_FIXTURE,
    },
    "air_vent_grille": {
        ATTR_ID: "air_vent_grille",
        ATTR_NAME: "Lüftungsgitter",
        ATTR_DESC: "Frische, leicht kühle Stationsluft strömt gleichmäßig durch das Gitter.",
        ATTR_ALIASES: ["gitter", "lüftungsgitter", "lüftung"],
        "location": "central_hub",
        "type": TYPE_FIXTURE,
    },
    # --- CANTINA ---
    "coffee_machine": {
        ATTR_ID: "coffee_machine",
        ATTR_NAME: "Espressomaschine",
        ATTR_DESC: "Miras ganzer Stolz – das einzige Gerät auf Deep Zero, das nach echter Erde riecht.",
        ATTR_ALIASES: ["maschine", "espressomaschine", "kaffeemaschine", "kaffee"],
        "location": "cantina_mess",
        "type": TYPE_FIXTURE,
    },
    "cantina_table": {
        ATTR_ID: "cantina_table",
        ATTR_NAME: "Kantinenuhr-Tisch",
        ATTR_DESC: "Ein großer Gemeinschaftstisch aus hellem Kunststoff.",
        ATTR_ALIASES: ["tisch", "kantinentisch", "kantinenuhr-tisch", "esstisch"],
        "location": "cantina_mess",
        "type": TYPE_SURFACE,
        "is_open": True,
    },
    "coffee_mug": {
        ATTR_ID: "coffee_mug",
        ATTR_NAME: "Kaffeebecher",
        ATTR_DESC: "Ein schwerer Keramikbecher mit dem Logo von Deep Zero.",
        ATTR_ALIASES: ["becher", "kaffeebecher", "tasse"],
        "location": "cantina_table",
        "type": TYPE_ITEM,
        ATTR_WEIGHT: 0.3,
    },
    "notice_board": {
        ATTR_ID: "notice_board",
        ATTR_NAME: "Schwarzes Brett",
        ATTR_DESC: "Schichtpläne, ein Foto vom letzten Bordfest und ein Zettel: 'Rusty nicht mit Koffein schmieren!'",
        ATTR_ALIASES: ["brett", "schwarzes brett", "aushang"],
        "location": "cantina_mess",
        "type": TYPE_FIXTURE,
    },
    # --- QUARTERS ---
    "bunk_bed": {
        ATTR_ID: "bunk_bed",
        ATTR_NAME: "Schlafkoje",
        ATTR_DESC: "Eine bequeme Koje für die Nachtruhe. Scanne dein Stations-Datapad hier, um die Schicht zu beenden.",
        ATTR_ALIASES: ["koje", "schlafkoje", "bett", "schlafplatz"],
        "location": "thorne_quarters",
        "type": TYPE_FIXTURE,
    },
    "desk": {
        ATTR_ID: "desk",
        ATTR_NAME: "Schreibtisch",
        ATTR_DESC: "Ein ordentlicher Arbeitstisch mit kleiner Leseleuchte.",
        ATTR_ALIASES: ["schreibtisch", "pult"],
        "location": "thorne_quarters",
        "type": TYPE_FIXTURE,
    },
    "personal_locker": {
        ATTR_ID: "personal_locker",
        ATTR_NAME: "Quartierspind",
        ATTR_DESC: "Dein persönlicher Spind für Wechselkleidung und Reisegepäck.",
        ATTR_ALIASES: ["spind", "quartierspind", "schrank"],
        "location": "thorne_quarters",
        "type": TYPE_FIXTURE,
    },
    # --- LAB & CORE ---
    "acoustic_analyzer": {
        ATTR_ID: "acoustic_analyzer",
        ATTR_NAME: "Spektral-Analysator",
        ATTR_DESC: "Zeigt ruhige, grüne Referenzwellen der Stationshülle.",
        ATTR_ALIASES: ["analysator", "spektral-analysator", "oszilloskop"],
        "location": "precision_lab",
        "type": TYPE_FIXTURE,
    },
    "dark_matter_core_view": {
        ATTR_ID: "dark_matter_core_view",
        ATTR_NAME: "Panoramafenster zum Kern",
        ATTR_DESC: "Hinter dickem Bleiglas schwebt der Dunkle-Materie-Kern ruhig und gleichmäßig.",
        ATTR_ALIASES: ["fenster", "panoramafenster", "kern", "ausblick"],
        "location": "core_gallery",
        "type": TYPE_FIXTURE,
    },
    "core_telemetry_console": {
        ATTR_ID: "core_telemetry_console",
        ATTR_NAME: "Messkonsole",
        ATTR_DESC: "Das Hauptterminal für den täglichen Basis-Scan der Kernresonanz.",
        ATTR_ALIASES: ["konsole", "messkonsole", "terminal", "kernkonsole"],
        "location": "core_gallery",
        "type": TYPE_FIXTURE,
    },
}

COMBINATIONS: list[RecipeData] = [
    {
        "verb": "use",
        "items": ["station_datapad", "bunk_bed"],
        "tools": ["station_datapad"],
        "condition": {
            "type": "all",
            "conditions": [
                "ep0_lab_calibrated",
                {"type": "knowledge", "value": "ep0_day2_started", "not": True},
            ],
        },
        "message": (
            "Du meldest deine erste Schicht über das Stations-Datapad ab und legst dich in die Koje. "
            "Ein ruhiger Schlaf senkt sich über das Quartier..."
        ),
        "effects": [
            {"type": "trigger_event", "id": "event_ep0_start_day2"},
        ],
    },
    {
        "verb": "use",
        "items": ["station_datapad", "core_telemetry_console"],
        "tools": ["station_datapad"],
        "condition": {
            "type": "all",
            "conditions": [
                "ep0_day2_started",
                {"type": "knowledge", "value": "ep0_core_checked", "not": True},
            ],
        },
        "message": (
            "Du koppelst dein Stations-Datapad mit der Messkonsole und startest den routinemäßigen "
            "Basis-Frequenzscan des Dunkle-Materie-Kerns."
        ),
        "effects": [
            {"type": "trigger_event", "id": "event_ep0_core_checked"},
        ],
    },
]
