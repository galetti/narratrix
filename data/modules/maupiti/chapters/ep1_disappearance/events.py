from __future__ import annotations

from engine.schema import EventData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "ep1_investigation": {
        "title": "Gestrandet auf Maupiti",
        "desc": "Nach dem Zyklon liegt die Brisban in der Bucht von Maupiti. Sieh dich an Bord und an Land um.",
        "start_stage": 0,
        "stages": {
            0: "Gehe an Deck und an Land, um dich nach dem Sturm umzusehen (sprich mit Bob oder Maguy)",
            1: "Untersuche Maries Zimmer nach Spuren ihres Verschwindens",
            2: "Befrage die Bewohner im Haus und am Pier nach den Geschehnissen des Vorabends",
            3: "Beobachte den Eindringling in Maries Zimmer und sichere mögliche Spuren",
            4: "Berichte Maguy im Salon von deinen Erkenntnissen",
        },
        "transitions": {0: [1], 1: [2], 2: [3], 3: [4]},
        "outcomes": {
            "stealth_witness": "Du hast Roy beim Einbruch auf frischer Tat überführt und das Piratenbuch gesichert.",
            "evidence_only": "Du hast das Piratenbuch nach dem Einbruch gesichert.",
        },
        "exclusive_with": [],
    }
}

EVENTS: list[EventData] = [
    {
        "id": "ep1_start_investigation",
        "trigger": "location",
        "location": "jerome_cabin",
        "effects": [
            {"type": "learn", "fact": "ep1_started"},
            {"type": "quest_start", "id": "ep1_investigation"},
        ],
    },
    {
        "id": "ep1_briefed_advance_stage_1",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep1_investigation", "stage": 0},
                {"type": "knowledge", "value": "ep1_maguy_briefed"},
            ],
        },
        "message": "Maguy hat dir die Lage geschildert und Maries Zimmer für deine Ermittlungen geöffnet. Sieh dich dort genau um.",
        "effects": [
            {"type": "quest_update", "id": "ep1_investigation", "stage": 1},
            {"type": "update_object", "target": "marie_door", "updates": {"is_locked": False, "is_open": True}},
        ],
    },
    {
        "id": "ep1_found_teacup",
        "trigger": "condition",
        "condition": {"type": "inventory", "item": "marie_teacup"},
        "message": (
            "Hinweis gesichert: Die Teetasse riecht stechend nach Kampfer und Ammoniak – "
            "Marie wurde offenbar betäubt!"
        ),
        "effects": [{"type": "learn", "fact": "ep1_clue_drugged_tea"}],
    },
    {
        "id": "ep1_found_jewel_box",
        "trigger": "condition",
        "condition": {"type": "inventory", "item": "jewel_box"},
        "message": (
            "Hinweis gesichert: Hinter dem Aquarium verbirgt sich ein geschlossenes Schmuckkästchen."
        ),
        "effects": [{"type": "learn", "fact": "ep1_clue_jewel_box"}],
    },
    {
        "id": "ep1_advance_stage_2",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep1_investigation", "stage": 1},
                {"type": "knowledge", "value": "ep1_clue_drugged_tea"},
                {"type": "knowledge", "value": "ep1_clue_jewel_box"},
            ],
        },
        "message": "Du hast genug Indizien aus Maries Zimmer. Zeit, Maguy, Sue und Bob zu befragen.",
        "effects": [{"type": "quest_update", "id": "ep1_investigation", "stage": 2}],
    },
    {
        "id": "ep1_anita_room_whisper",
        "trigger": "manual",
        "condition": {"type": "knowledge", "value": "ep1_started"},
        "origin_id": "anita_room",
        "volume": 0.75,
        "sound_msg": "Die alte Münze öffnet das Klavierfach – der erste Code liegt bald darin!",
        "muffled_msg": "Aus Anitas Zimmer dringen gedämpfte Stimmen.",
        "listen_effects": [{"type": "learn", "fact": "ep1_overheard_piano_hint"}],
    },
    {
        "id": "ep1_piano_code_spawns",
        "trigger": "condition",
        "condition": {"type": "knowledge", "value": "ep1_piano_opened"},
        "message": "Im geöffneten Resonanzfach des Klaviers liegt ein verschlüsselter Zettel!",
        "effects": [{"type": "spawn_item", "item": "code_sheet_1", "location": "saloon_piano"}],
    },
    {
        "id": "ep1_roy_approaching_event",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep1_investigation", "stage": 2},
                {"type": "knowledge", "value": "ep1_bob_contradicted"},
                {"type": "location", "value": "marie_room", "not": True},
            ],
        },
        "origin_id": "in_front_of_maguys",
        "volume": 0.9,
        "sound_msg": "Auf der Veranda vor dem Haus knarren schwere Schritte – jemand schleicht Richtung Salon!",
        "muffled_msg": "Aus Richtung der Veranda dringen gedämpfte, eilige Schritte.",
        "message": (
            "Unruhe vor dem Gästehaus: Eine dunkle Gestalt streift über die Veranda und hält auf Maries Zimmer zu. "
            "Wenn du erfahren willst, wer dahintersteckt, solltest du den Eindringling unbemerkt beobachten."
        ),
        "effects": [
            {"type": "learn", "fact": "ep1_roy_approaching"},
            {"type": "quest_update", "id": "ep1_investigation", "stage": 3},
        ],
    },
    {
        "id": "ep1_roy_breakin_bob_present",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_roy_approaching"},
                {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                {"type": "location", "value": "marie_room"},
                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                {"type": "npc_location", "npc": "bob", "location": "marie_room"},
            ],
        },
        "message": (
            "Bob tritt hinter dir aus dem Schatten und erkennt den Eindringling: 'Roy! Was treibst du hier?' "
            "Roy schlägt die Glasscheibe des Bücherschranks ein, reißt etwas an sich und stürmt an Bob vorbei hinaus. "
            "Ein Buch ('Die Piraten') fällt dabei auf den Boden!"
        ),
        "effects": [
            {"type": "learn", "fact": "ep1_saw_roy_breakin"},
            {"type": "learn", "fact": "ep1_roy_identified"},
            {"type": "learn", "fact": "ep1_roy_breakin_done"},
            {
                "type": "update_object",
                "target": "marie_bookshelf",
                "updates": {
                    "state": "broken",
                    "is_open": True,
                    "is_locked": False,
                    "desc": "Der Bücherschrank hat eingeschlagene Glastüren; Glassplitter funkeln zwischen den alten Abenteuerromanen.",
                },
            },
            {"type": "spawn_item", "item": "pirates_book", "location": "marie_room"},
            {
                "type": "update_object",
                "target": "marie_door",
                "updates": {"is_open": True},
            },
            {"type": "move_npc", "npc": "roy", "room": "pier"},
        ],
    },
    {
        "id": "ep1_roy_breakin_stealth",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_roy_approaching"},
                {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                {"type": "location", "value": "marie_room"},
                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                {"type": "npc_location", "npc": "bob", "location": "marie_room", "not": True},
                {"type": "hidden", "item": "marie_bed"},
            ],
        },
        "message": (
            "Aus deinem Versteck unter dem Bett beobachtest du, wie Roy das Zimmer betritt, "
            "die Glasscheibe des Bücherschranks einschlägt, etwas an sich nimmt und hastig verschwindet. "
            "Ein Buch ('Die Piraten') fällt dabei auf den Boden!"
        ),
        "effects": [
            {"type": "learn", "fact": "ep1_saw_roy_breakin"},
            {"type": "learn", "fact": "ep1_roy_identified"},
            {"type": "learn", "fact": "ep1_roy_breakin_done"},
            {
                "type": "update_object",
                "target": "marie_bookshelf",
                "updates": {
                    "state": "broken",
                    "is_open": True,
                    "is_locked": False,
                    "desc": "Der Bücherschrank hat eingeschlagene Glastüren; Glassplitter funkeln zwischen den alten Abenteuerromanen.",
                },
            },
            {"type": "spawn_item", "item": "pirates_book", "location": "marie_room"},
            {
                "type": "update_object",
                "target": "marie_door",
                "updates": {"is_open": True},
            },
            {"type": "move_npc", "npc": "roy", "room": "pier"},
        ],
    },
    {
        "id": "ep1_roy_breakin_caught",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_roy_approaching"},
                {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                {"type": "location", "value": "marie_room"},
                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                {"type": "npc_location", "npc": "bob", "location": "marie_room", "not": True},
                {"type": "hidden", "not": True},
            ],
        },
        "message": (
            "Roy steht plötzlich vor dir am zerschlagenen Bücherschrank! "
            "Bevor du reagieren kannst, stößt er dich nieder und flieht aus dem Zimmer!"
        ),
        "effects": [
            {"type": "learn", "fact": "ep1_roy_identified"},
            {"type": "learn", "fact": "ep1_roy_breakin_done"},
            {"type": "damage_stability", "value": 25},
            {
                "type": "update_object",
                "target": "marie_bookshelf",
                "updates": {
                    "state": "broken",
                    "is_open": True,
                    "is_locked": False,
                    "desc": "Der Bücherschrank hat eingeschlagene Glastüren; Glassplitter funkeln zwischen den alten Abenteuerromanen.",
                },
            },
            {"type": "spawn_item", "item": "pirates_book", "location": "marie_room"},
            {
                "type": "update_object",
                "target": "marie_door",
                "updates": {"is_open": True},
            },
            {"type": "move_npc", "npc": "roy", "room": "pier"},
        ],
    },
    {
        "id": "ep1_roy_breakin_missed",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_roy_at_bookshelf"},
                {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                {"type": "location", "value": "marie_room", "not": True},
                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
            ],
        },
        "message": (
            "In Maries Zimmer wird es wieder still – der Einbrecher ist offenbar bereits geflohen."
        ),
        "effects": [
            {"type": "learn", "fact": "ep1_roy_breakin_done"},
            {
                "type": "update_object",
                "target": "marie_bookshelf",
                "updates": {
                    "state": "broken",
                    "is_open": True,
                    "is_locked": False,
                    "desc": "Der Bücherschrank hat eingeschlagene Glastüren; Glassplitter funkeln zwischen den alten Abenteuerromanen.",
                },
            },
            {"type": "spawn_item", "item": "pirates_book", "location": "marie_room"},
            {
                "type": "update_object",
                "target": "marie_door",
                "updates": {"is_open": True},
            },
            {"type": "move_npc", "npc": "roy", "room": "pier"},
        ],
    },
    {
        "id": "ep1_roy_at_bookshelf",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_roy_approaching"},
                {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                {"type": "location", "value": "marie_room", "not": True},
                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
            ],
        },
        "message": (
            "Aus Richtung von Maries Zimmer klirrt Glas – dort macht sich gerade jemand zu schaffen!"
        ),
        "effects": [
            {"type": "learn", "fact": "ep1_roy_at_bookshelf"},
        ],
    },
    {
        "id": "ep1_found_pirates_book",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep1_investigation", "stage": 3},
                {"type": "inventory", "item": "pirates_book"},
            ],
        },
        "message": "Du hast das Piratenbuch gesichert! Berichte Maguy im Salon von deinen Erkenntnissen.",
        "effects": [
            {"type": "learn", "fact": "ep1_found_pirates_book"},
            {"type": "quest_update", "id": "ep1_investigation", "stage": 4},
        ],
    },
    {
        "id": "ep1_complete_stealth",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep1_investigation", "stage": 4},
                {"type": "knowledge", "value": "ep1_reported_to_maguy"},
                {"type": "knowledge", "value": "ep1_saw_roy_breakin"},
            ],
        },
        "message": "Episode 1 abgeschlossen: Du hast Roy beim Einbruch überführt und wichtige Beweise gesichert!",
        "effects": [{"type": "quest_complete", "id": "ep1_investigation", "outcome": "stealth_witness"}],
    },
    {
        "id": "ep1_complete_evidence",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep1_investigation", "stage": 4},
                {"type": "knowledge", "value": "ep1_reported_to_maguy"},
                {"type": "knowledge", "value": "ep1_saw_roy_breakin", "not": True},
            ],
        },
        "message": "Episode 1 abgeschlossen: Das Piratenbuch ist in deinem Besitz, auch wenn der Einbrecher entkommen ist.",
        "effects": [{"type": "quest_complete", "id": "ep1_investigation", "outcome": "evidence_only"}],
    },
    {
        "id": "ep1_juste_smoke_at_pier",
        "trigger": "time",
        "trigger_time": 540,
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "location", "value": "pier"},
                {"type": "npc_location", "npc": "juste", "location": "juste_hut"},
            ],
        },
        "message": (
            "Über Justes Hütte steigt dichter, dunkler Rauch in den Abendhimmel – "
            "dort verbrennt jemand etwas."
        ),
    },
]
