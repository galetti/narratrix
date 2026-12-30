from __future__ import annotations

from engine.schema import EventData, NarrativeTreeData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "ep1_investigation": {
        "title": "Gestrandet auf Maupiti",
        "desc": "Nach dem Zyklon liegt die Brisban in der Bucht von Maupiti. Sieh dich an Bord und an Land um.",
        "start_stage": 0,
        "stages": {
            0: "Verlasse deine Kabine und gehe über den Korridor an Land zum Pier, um dich nach dem Sturm umzusehen (sprich mit Bob oder Maguy)",
            1: "Untersuche Maries Zimmer nach Spuren ihres Verschwindens",
            2: "Befrage die Bewohner im Haus und am Pier nach den Geschehnissen des Vorabends",
            3: "Beobachte den Eindringling in Maries Zimmer und sichere mögliche Spuren",
            4: "Berichte Maguy im Salon von deinen Erkenntnissen",
        },
        "transitions": {0: [1], 1: [2], 2: [3], 3: [4]},
        "outcomes": {
            "stealth_witness": "Du hast Roy beim Einbruch auf frischer Tat überführt und das Piratenbuch gesichert.",
            "stealth_unidentified": "Du hast den Einbruch beobachtet und das Piratenbuch gesichert – die Identität des Täters bleibt jedoch noch im Dunkeln.",
            "evidence_only": "Du hast das Piratenbuch nach dem Einbruch gesichert.",
            "ambushed_book_stolen": "Du wurdest beim Einbruch niedergeschlagen und der Täter entkam mit dem Piratenbuch Richtung Bamboo.",
        },
        "exclusive_with": [],
    }
}

NARRATIVE_TREES: dict[str, NarrativeTreeData] = {
    "ep1_roy_breakin": {
        "title": "Der Einbruch in Maries Zimmer",
        "start_node": "idle",
        "auto_start": True,
        "carry_over": True,
        "nodes": {
            "idle": {
                "branches": [
                    {
                        "id": "start_approach",
                        "priority": 100,
                        "to": "approaching",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "quest_state", "quest": "ep1_investigation", "stage": 2},
                                {"type": "knowledge", "value": "ep1_bob_contradicted"},
                                {"type": "dialogue_active", "not": True},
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
                        "quest_update": {"id": "ep1_investigation", "stage": 3},
                        "effects": [{"type": "learn", "fact": "ep1_roy_approaching"}],
                    }
                ],
            },
            "approaching": {
                "branches": [
                    {
                        "id": "bob_blocks_roy",
                        "priority": 100,
                        "to": "roy_known_no_book",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "location", "value": "marie_room"},
                                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                                {"type": "npc_location", "npc": "bob", "location": "marie_room"},
                            ],
                        },
                        "message": (
                            "Bob tritt hinter dir aus dem Schatten und erkennt den Eindringling sofort: "
                            "'Roy! Was treibst du hier?' Roy hält am verschlossenen Bücherschrank inne, "
                            "stößt einen Fluch aus und stürmt an Bob vorbei hinaus. Der Schrank bleibt unversehrt!"
                        ),
                        "effects": [
                            {"type": "learn", "fact": "ep1_saw_roy_breakin"},
                            {"type": "learn", "fact": "ep1_roy_identified"},
                            {"type": "learn", "fact": "ep1_roy_breakin_done"},
                            {
                                "type": "update_object",
                                "target": "marie_door",
                                "updates": {"is_open": True},
                            },
                            {"type": "move_npc", "npc": "roy", "room": "pier"},
                        ],
                    },
                    {
                        "id": "stealth_hidden",
                        "priority": 90,
                        "to": "book_found_culprit_unknown",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "location", "value": "marie_room"},
                                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                                {"type": "npc_location", "npc": "bob", "location": "marie_room", "not": True},
                                {"type": "hidden", "item": "marie_bed"},
                            ],
                        },
                        "message": (
                            "Aus deinem Versteck unter dem Bett siehst du im Halbdunkel nur schwere Seemannsstiefel "
                            "und eine dunkle Silhouette. Der Eindringling schlägt die Glasscheibe des Bücherschranks ein, "
                            "greift nach etwas und verschwindet hastig. Ein Buch ('Die Piraten') fällt dabei auf den Boden!"
                        ),
                        "effects": [
                            {"type": "learn", "fact": "ep1_saw_roy_breakin"},
                            {"type": "learn", "fact": "ep1_saw_intruder_boots"},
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
                        "id": "caught_exposed",
                        "priority": 80,
                        "to": "beaten_no_book_unknown",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "location", "value": "marie_room"},
                                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                                {"type": "npc_location", "npc": "bob", "location": "marie_room", "not": True},
                                {"type": "hidden", "not": True},
                            ],
                        },
                        "message": (
                            "Im Halbdunkel stößt du ungedeckt auf den Eindringling am zerschlagenen Bücherschrank! "
                            "Bevor du sein Gesicht erkennen kannst, schlägt er dich nieder – ein stechender Geruch "
                            "nach Diesel und kaltem Fisch hängt in der Luft, während schwere Schritte eilig Richtung "
                            "Pier davonjagen. Das Buch ist verschwunden."
                        ),
                        "effects": [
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
                            {"type": "spawn_item", "item": "pirates_book", "location": "roy_drawer"},
                            {
                                "type": "update_object",
                                "target": "marie_door",
                                "updates": {"is_open": True},
                            },
                            {"type": "move_npc", "npc": "roy", "room": "pier"},
                        ],
                    },
                    {
                        "id": "missed_outside",
                        "priority": 50,
                        "to": "book_found_culprit_unknown",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "location", "value": "marie_room", "not": True},
                                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                                {"type": "time_in_node", "op": ">=", "value": 6},
                            ],
                        },
                        "message": (
                            "Aus Maries Zimmer klirrt Glas, dann wird es wieder still – der Eindringling ist offenbar bereits geflohen."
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
                ],
            },
            "roy_known_no_book": {
                "branches": [
                    {
                        "id": "secured_via_maguy_key",
                        "priority": 100,
                        "to": "resolved_bob_witness",
                        "condition": {"type": "inventory", "item": "pirates_book"},
                    }
                ],
            },
            "book_found_culprit_unknown": {
                "branches": [
                    {
                        "id": "secured_after_stealth_or_miss",
                        "priority": 100,
                        "to": "resolved_stealth_book",
                        "condition": {"type": "inventory", "item": "pirates_book"},
                    }
                ],
            },
            "beaten_no_book_unknown": {
                "branches": [
                    {
                        "id": "recovered_from_roy_drawer",
                        "priority": 100,
                        "to": "resolved_recovered_from_roy",
                        "condition": {"type": "inventory", "item": "pirates_book"},
                        "message": (
                            "Das Piratenbuch lag in Roys Schublade versteckt – damit ist klar, "
                            "wer dich in Maries Zimmer niedergeschlagen hat!"
                        ),
                        "effects": [{"type": "learn", "fact": "ep1_roy_identified"}],
                    }
                ],
            },
            "resolved_bob_witness": {
                "terminal": True,
                "outcome": "bob_witness_key",
            },
            "resolved_stealth_book": {
                "terminal": True,
                "outcome": "stealth_book_only",
            },
            "resolved_recovered_from_roy": {
                "terminal": True,
                "outcome": "recovered_from_roy",
            },
        },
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
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "inventory", "item": "jewel_box"},
                {"type": "knowledge", "value": "ep1_clue_jewel_box", "not": True},
            ],
        },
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
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "knowledge", "value": "ep1_started"},
                {"type": "knowledge", "value": "ep1_piano_opened", "not": True},
                {"type": "npc_location", "npc": "anita", "location": "anita_room"},
                {"type": "npcs_together", "npcs": ["anita", "sue"]},
                {"type": "location", "value": "anita_room", "not": True},
            ],
        },
        "origin_id": "anita_room",
        "volume": 0.75,
        "sound_msg": (
            "Anitas gedämpfte Stimme: ‚… sprich leiser, Sue! Solange niemand das verborgene Klavierfach "
            "im Salon kennt, sind wir sicher. Ohne eine alte Münze oder etwas Flaches klemmt die Blende "
            "ohnehin – der Zettel muss dort bleiben, bis heute Nacht alles vorbei ist.‘ "
            "Eine nervöse zweite Stimme flüstert zustimmend zurück."
        ),
        "muffled_msg": "gedämpftes, erregtes Flüstern zweier Stimmen hinter einer geschlossenen Tür.",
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
                {"type": "knowledge", "value": "ep1_roy_identified"},
            ],
        },
        "message": "Episode 1 abgeschlossen: Du hast Roy beim Einbruch überführt und wichtige Beweise gesichert!",
        "effects": [
            {"type": "quest_complete", "id": "ep1_investigation", "outcome": "stealth_witness"},
            {"type": "load_chapter", "chapter": "data.modules.maupiti.chapters.ep2_night.config"},
        ],
    },
    {
        "id": "ep1_complete_stealth_unknown",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "quest_state", "quest": "ep1_investigation", "stage": 4},
                {"type": "knowledge", "value": "ep1_reported_to_maguy"},
                {"type": "knowledge", "value": "ep1_saw_roy_breakin"},
                {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
            ],
        },
        "message": "Episode 1 abgeschlossen: Du hast den Einbruch beobachtet und das Piratenbuch gesichert!",
        "effects": [
            {"type": "quest_complete", "id": "ep1_investigation", "outcome": "stealth_unidentified"},
            {"type": "load_chapter", "chapter": "data.modules.maupiti.chapters.ep2_night.config"},
        ],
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
        "effects": [
            {"type": "quest_complete", "id": "ep1_investigation", "outcome": "evidence_only"},
            {"type": "load_chapter", "chapter": "data.modules.maupiti.chapters.ep2_night.config"},
        ],
    },
    {
        "id": "ep1_complete_ambushed",
        "trigger": "condition",
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "tree_state", "tree": "ep1_roy_breakin", "node": "beaten_no_book_unknown"},
                {"type": "knowledge", "value": "ep1_reported_ambush"},
            ],
        },
        "message": "Episode 1 abgeschlossen: Der Einbrecher ist mit dem Piratenbuch entkommen – die Spur aus Diesel und kaltem Fisch führt direkt zur Bamboo!",
        "effects": [
            {"type": "quest_complete", "id": "ep1_investigation", "outcome": "ambushed_book_stolen"},
            {"type": "load_chapter", "chapter": "data.modules.maupiti.chapters.ep1b_bamboo_heist.config"},
        ],
    },
    {
        "id": "ep1_juste_smoke_at_pier",
        "trigger": "time",
        "trigger_time": 540,
        "condition": {
            "type": "all",
            "conditions": [
                {
                    "type": "any",
                    "conditions": [
                        {"type": "location", "value": "pier"},
                        {"type": "location", "value": "in_front_of_maguys"},
                        {"type": "location", "value": "in_front_of_justes"},
                    ],
                },
                {"type": "npc_location", "npc": "juste", "location": "juste_hut"},
            ],
        },
        "message": (
            "Über Justes Hütte steigt dichter, dunkler Rauch in den Abendhimmel – "
            "dort verbrennt jemand etwas."
        ),
    },
    {
        "id": "ep1_spawn_cigarette_bud",
        "trigger": "time",
        "trigger_time": 240,
        "effects": [{"type": "spawn_item", "item": "cigarette_bud", "location": "lucie_room"}],
    },
    {
        "id": "ep1_spawn_burnt_wig",
        "trigger": "time",
        "trigger_time": 570,
        "effects": [{"type": "spawn_item", "item": "burnt_wig", "location": "juste_hut"}],
    },
]
