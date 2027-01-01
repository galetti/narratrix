# data/modules/test_lab/chapters/sandbox/events.py
from __future__ import annotations

from engine.schema import EventData, NarrativeTreeData, QuestDefinitionData

QUESTS: dict[str, QuestDefinitionData] = {
    "core_calibration": {
        "title": "Operation Resonanz-Kern",
        "desc": "Birg den Resonanz-Kern aus dem Akustik-Tresorraum, repariere ihn und setze ihn im Zentral-Terminal ein.",
        "stages": {
            0: "Verschaffe dir Zugang zum Tresorraum östlich der Testkammer und öffne den Gefahrgut-Spind.",
            1: "Das Eichgewicht (1.50 kg) ist aufgetaut. Finde den Frequenz-Code der Wartungsdrohne und kalibriere die Präzisionswaage auf exakt 2.50 kg.",
            2: "Du kennst die Resonanz-Frequenz. Kalibriere die Präzisionswaage im Tresorraum auf exakt 2.50 kg, um den Tresor zu öffnen.",
            3: "Der Resonanz-Kern ist geborgen! Repariere ihn mit einem Werkzeug und setze ihn in das Zentral-Terminal ein.",
            4: "Der Resonanz-Kern läuft stabil. Testlabor-Protokoll erfolgreich abgeschlossen!",
        },
        "transitions": {0: [1, 2, 3], 1: [2, 3], 2: [3], 3: [4], 4: []},
        "completion_stage": 4,
    },
    "investigate_sabotage": {
        "title": "Abgekartetes Spiel",
        "desc": "Im abhörsicheren Besprechungstrakt planen zwei Gestalten etwas Finsteres. Finde einen Weg, ihr Gespräch zu belauschen.",
        "stages": {
            0: "Du bist im Vorraum des Besprechungstrakts. Finde einen Weg, die Schallschutztür offen zu halten, damit du das Gespräch belauschen kannst.",
            1: "Die Schallschutztür ist verkeilt! Nutze ein akustisches Verstärkerglas an der verschlossenen Vorraum-Tür, um das Gespräch zu belauschen.",
            2: "Du hast die Sabotagepläne aufgedeckt und weißt nun über den geplanten Anschlag auf den Reaktor Bescheid!",
        },
        "completion_stage": 2,
    },
    "protocol_alpha": {
        "title": "Optionale Prüfung Alpha",
        "desc": "Demonstrationsquest für gegenseitig ausschließende Pfade und benannte Outcomes.",
        "stages": {
            0: "Prüfpfad Alpha ist aktiv.",
            1: "Prüfpfad Alpha abgeschlossen.",
        },
        "transitions": {0: [1], 1: []},
        "completion_stage": 1,
        "outcomes": {"alpha_done": "Pfad Alpha erfolgreich bestätigt."},
        "exclusive_with": ["protocol_beta"],
    },
    "protocol_beta": {
        "title": "Optionale Prüfung Beta",
        "desc": "Gegenpfad zu Prüfpfad Alpha.",
        "stages": {
            0: "Prüfpfad Beta ist aktiv.",
            1: "Prüfpfad Beta abgeschlossen.",
        },
        "transitions": {0: [1], 1: []},
        "completion_stage": 1,
        "outcomes": {"beta_done": "Pfad Beta erfolgreich bestätigt."},
        "exclusive_with": ["protocol_alpha"],
    },
}

NARRATIVE_TREES: dict[str, NarrativeTreeData] = {
    "sandbox_diagnostic_tree": {
        "title": "Diagnose-Ereignisbaum",
        "desc": "Demonstriert Verzweigungen, Zeitbedingungen, NPC-Nähe, Versteckstatus und Terminal-Outcomes.",
        "start_node": "idle",
        "auto_start": True,
        "carry_over": True,
        "nodes": {
            "idle": {
                "on_enter": {
                    "effects": [{"type": "learn", "fact": "diag_tree_started"}],
                },
                "branches": [
                    {
                        "id": "observed_bench_hide",
                        "priority": 100,
                        "to": "resolved",
                        "condition": {
                            "type": "all",
                            "conditions": [
                                {"type": "hidden", "value": "observation_bench"},
                                {"type": "time_of_day", "phase": "day"},
                            ],
                        },
                        "message": "Diagnose-Baum: Versteck auf der Außenplattform bei Tageslicht erkannt.",
                    },
                    {
                        "id": "lab_timeout_check",
                        "priority": 10,
                        "to": "monitoring",
                        "condition": {
                            "type": "time_in_node",
                            "op": ">=",
                            "value": 5,
                        },
                    },
                ],
            },
            "monitoring": {
                "branches": [
                    {
                        "id": "conspirators_and_token",
                        "priority": 80,
                        "to": "resolved",
                        "condition": {
                            "type": "complex",
                            "operator": "OR",
                            "conditions": [
                                {
                                    "type": "all",
                                    "conditions": [
                                        {
                                            "type": "npcs_together",
                                            "npcs": ["saboteur_vance", "collaborator_ray"],
                                        },
                                        {"type": "item_location", "item": "hidden_token", "location": "zero_g_bay"},
                                    ],
                                },
                                {
                                    "type": "all",
                                    "conditions": [
                                        {"type": "npc_with_player", "npc": "evaluator_droid"},
                                        {"type": "npc_order", "npc": "evaluator_droid", "order": "follow"},
                                    ],
                                },
                                {"type": "inventory", "item": "seal_flask"},
                            ],
                        },
                        "message": "Diagnose-Baum: Komplexe Bedingung (NPC-Nähe / Befehl / Inventar / Token) erfüllt.",
                    },
                    {
                        "id": "fallback_done",
                        "priority": 1,
                        "to": "resolved",
                        "condition": {
                            "type": "any",
                            "conditions": [
                                {"type": "event_triggered", "id": "protocol_complete"},
                                {"type": "stability", "op": "<", "value": 95},
                                {"type": "npc_location", "npc": "evaluator_droid", "location": "courtyard_deck"},
                            ],
                        },
                    },
                ],
            },
            "resolved": {
                "terminal": True,
                "outcome": "diagnostics_verified",
                "on_enter": {
                    "effects": [{"type": "learn", "fact": "diag_tree_completed"}],
                },
            },
        },
    }
}

NARRATIVE_MATRIX: list[EventData] = [
    {
        "id": "intro_test_lab",
        "trigger": "time",
        "trigger_time": 0,
        "description": (
            "=== SYSTEM-TESTGELÄNDE (SANDBOX) ===\n"
            "Willkommen in der modularen Narratrix-Testumgebung zur Demonstration von Spielmechaniken:\n"
            "• [NORDEN] Physikrätsel: Aggregatzustände & Wiegetest (verzweigt zum Tresor)\n"
            "• [SÜDEN] Gravitationskammer: Zero-G, Flüssigkeiten & Zerstörung (verzweigt zur Außenplattform)\n"
            "• [WESTEN] Physikrätsel: Akustikdämpfung & Belauschen (verzweigt zur Schallschutzkammer)\n"
            "• [OSTEN] Gesprächslabor: Dialogbäume & Wissensprüfungen\n"
            "• [OBEN] Kletterparcours: Höhenebenen & Drohnen-KI\n"
            "• [UNTEN] Maschinendeck: Lärmsimulation & Werkbank-Crafting\n"
            "Sieh dir die Sektorschilder an oder nutze das Zentral-Terminal, um die Testabläufe zu starten."
        ),
        "quest_start": "core_calibration",
    },
    {
        "id": "enter_anteroom",
        "trigger": "location",
        "location": "briefing_anteroom",
        "quest_start": "investigate_sabotage",
        "description": "Als du den Sicherheits-Vorraum betrittst, siehst du durch die dicke Glasscheibe der Schallschutztür Chefingenieur Vance und Techniker Ray hastig über einem Bauplan gestikulieren.",
    },
]

EVENTS: list[EventData] = [
    {
        "id": "machine_noise",
        "trigger": "time",
        "trigger_time": 0,
        "repeat": True,
        "origin_id": "lower_deck",
        "condition": {
            "type": "object_state",
            "item": "noisy_machine",
            "state": "on",
        },
        "sound_msg": "Ein tiefes, dröhnendes Wummern der Lärmmaschine.",
        "volume": 1.5,
    },
    {
        "id": "vault_hum",
        "trigger": "time",
        "trigger_time": 0,
        "repeat": True,
        "origin_id": "vault_room",
        "condition": {
            "type": "knowledge",
            "value": "vault_opened",
            "not": True,
        },
        "sound_msg": "Ein hochfrequentes Pulsieren hinter dem Tresor-Schott.",
        "volume": 0.4,
    },
    {
        "id": "capsule_melted",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "weight_recovered"},
            {
                "type": "quest_update",
                "quest_update": {"id": "core_calibration", "stage": 1},
            },
        ],
    },
    {
        "id": "vault_unlocked",
        "trigger": "condition",
        "condition": {
            "type": "scale_weight",
            "item": "precision_scale",
            "value": 2.5,
        },
        "effects": [
            {"type": "learn", "fact": "vault_opened"},
            {
                "type": "update_object",
                "target": "resonance_vault",
                "updates": {"is_locked": False, "is_open": True},
            },
            {
                "type": "spawn_item",
                "item": "resonance_core",
                "location": "vault_room",
            },
            {
                "type": "quest_update",
                "quest_update": {"id": "core_calibration", "stage": 3},
            },
            {
                "type": "message",
                "log_type": "success",
                "message": (
                    "KLICK-ZISCH! Die Präzisionswaage zeigt exakt 2.50 kg an. "
                    "Der Resonanz-Tresor springt auf und gibt den beschädigten Resonanz-Kern frei!"
                ),
            },
        ],
    },
    {
        "id": "protocol_complete",
        "trigger": "manual",
        "effects": [
            {"type": "learn", "fact": "lab_stabilized"},
            {"type": "quest_complete", "id": "core_calibration"},
            {
                "type": "message",
                "log_type": "success",
                "message": (
                    "Das Zentral-Terminal fährt mit einem harmonischen Summen hoch. "
                    "Alle Systeme des Testlabors sind kalibriert!"
                ),
            },
        ],
    },
    {
        "id": "sabotage_discussion",
        "trigger": "time",
        "trigger_time": 0,
        "repeat": True,
        "origin_id": "soundproof_office",
        "condition": {
            "type": "object_state",
            "item": "soundproof_door",
            "is_open": True,
        },
        "sound_msg": "Die Sabotage ist beschlossene Sache. Sobald die Schicht wechselt, kappen wir die Energiekopplung des Reaktors und legen die Station lahm!",
        "muffled_msg": "Gedämpfte Stimmen und unklares Gemurmel hinter der Vorraum-Tür.",
        "volume": 1.0,
        "listen_effects": [
            {"type": "learn", "fact": "sabotage_plan_uncovered"},
            {
                "type": "quest_update",
                "quest_update": {"id": "investigate_sabotage", "stage": 2},
            },
            {"type": "quest_complete", "id": "investigate_sabotage"},
        ],
    },
    {
        "id": "ev_gravity_disable",
        "trigger": "condition",
        "repeat": True,
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "object_state", "item": "gravity_console", "state": "off"},
                {"type": "gravity", "room": "zero_g_bay", "op": ">", "value": 0.0},
            ],
        },
        "effects": [
            {"type": "set_gravity", "room": "zero_g_bay", "value": 0.0},
            {
                "type": "message",
                "log_type": "alarm",
                "message": "Schwerkraftfeld deaktiviert! In der Kammer herrscht jetzt Schwerelosigkeit (0.0 g).",
            },
        ],
    },
    {
        "id": "ev_gravity_enable",
        "trigger": "condition",
        "repeat": True,
        "condition": {
            "type": "all",
            "conditions": [
                {"type": "object_state", "item": "gravity_console", "state": "on"},
                {"type": "gravity", "room": "zero_g_bay", "op": "==", "value": 0.0},
            ],
        },
        "effects": [
            {"type": "set_gravity", "room": "zero_g_bay", "value": 1.0},
            {
                "type": "message",
                "log_type": "info",
                "message": "Schwerkraftfeld reaktiviert (1.0 g).",
            },
        ],
    },
    {
        "id": "ev_complex_showcase",
        "trigger": "complex",
        "operator": "AND",
        "conditions": [
            {"type": "location", "value": "courtyard_deck"},
            {"type": "knowledge", "value": "axiom_paid_hint"},
            {"type": "quest_state", "quest": "core_calibration", "status": "active"},
        ],
        "effects": [
            {"type": "learn", "fact": "complex_trigger_seen"},
            {
                "type": "message",
                "log_type": "info",
                "message": "Komplexer Trigger ausgelöst: Außenplattform + Diagnosefreigabe + aktive Hauptquest.",
            },
        ],
    },
    {
        "id": "manual_showcase_effects",
        "trigger": "manual",
        "effects": [
            {"type": "damage_stability", "value": 10},
            {"type": "receive_item", "item": "hidden_token", "location": "inventory"},
            {"type": "set_state", "npc": "shy_drone", "value": "friendly"},
            {"type": "teleport_npc", "npc": "runner_bot", "room": "central_hub"},
            {"type": "teleport_player", "room": "central_hub"},
            {"type": "quest_start", "id": "protocol_alpha"},
            {"type": "quest_fail", "id": "protocol_alpha"},
            {"type": "tree_jump", "tree": "sandbox_diagnostic_tree", "node": "monitoring"},
        ],
    },
    {
        "id": "manual_showcase_tree_control",
        "trigger": "manual",
        "effects": [
            {"type": "tree_cancel", "tree": "sandbox_diagnostic_tree"},
            {"type": "tree_start", "tree": "sandbox_diagnostic_tree"},
        ],
    },
    {
        "id": "manual_showcase_game_over",
        "trigger": "manual",
        "effects": [
            {"type": "game_over", "reason": "Manuell ausgelöstes Sandbox-Testende."},
        ],
    },
]
