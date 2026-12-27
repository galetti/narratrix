---
name: narratrix-npc-audit
description: >-
  Use when auditing Narratrix 6.0 NPCs for LLM grounding quality, persona
  guardrails, dialogue fallbacks, orders, schedules, overrides, or remote_comms.
---

# Narratrix 6.0 NPC, Dialogue & Autonomy Audit

Prüfe die `npcs.py` (und zugehörige Events) eines Moduls auf sauberes LLM-Grounding, robuste Fallbacks und konsistente KI-Autonomie.

## Workflow

1. **Persona & LLM-Grounding (`personality`, `knowledge`) prüfen**
   - Vermeide bei Computer-/KI-Charakteren Beschreibungen, die lokale Modelle zu Meta-Floskeln („Als KI …“ / „As an AI …“) verleiten — formuliere sie als Bordrechner- oder Telemetrie-Interface.
   - Prüfe, ob wichtige Zahlen, Namen und Fakten klar im `knowledge`/Kontext stehen, sodass `preserves_core_facts()` und `sanitize_reply()` verlässlich greifen.

2. **Dialogbäume, Freeform-Kompatibilität, Beziehungen & Fallbacks prüfen**
   - Besitzt jeder ansprechbare NPC sinnvolle deterministische Fallbacks, passende zustandsabhängige `greetings` und stimmige `caught_stealing`/`caught_snooping`-Reaktionen?
   - Funktionieren `give`-/`show_item`-Reaktionen, Themen-Keywords, **englische** `intent`-Beschreibungen (für `dialogue_mode: "freeform"`/`"hybrid"` inkl. kritischer `hidden: True`-Topics), `passive_effects` (`llm_note`/`scent`/`disguise_as`) und Quest-/Beziehungs-Auslöser (`set_npc_state`, `quest_update`, `learn`, `modify_rel`)?
   - Prüfe gezielt auf **Primär-→`hidden`-Keyword-Verschattungen** im `freeform`-Modus (primäre Topics gewinnen immer vor `hidden: True`) sowie auf gefährliche kurze Substrings bei `transaction`-Topics (z. B. `"geld"` in `bribe`, das `"lösegeld"`/`"schweigegeld"` abfängt).
   - Bei Einsatz von `.ndsl` / `dialogue_dsl` oder `@if`/`snippets`: prüfe die kompilierten Dicts per `tools.validator --all` (kein `@py:`).

3. **Autonomie (`schedule`, `overrides`, Lebenszyklus) & Befehle (`orders`) prüfen**
   - Referenziert jedes `schedule`-/`overrides`-Ziel existierende Raum-IDs und gültige Condition-Schemata (`{"type": "all" | "any" | "complex", "conditions": [...]}`)?
   - Sind `from`/`to`-Zeitfenster (`"HH:MM"`), `concealed_name`-Overrides für Verhüllung, `can_open_doors: True` (bei Gebäuden mit unverschlossenen `linked_exit`-Türen) sowie `alive`/`incapacitated`-Zustände (z. B. bei Verhaftung/Tod) sauber gesetzt?
   - Ist `orders` (`enabled`, `condition`, `allowed`, `remote`, `custom_orders`, `min_trust`, `max_suspicion`, `forbid_attitudes`) konsistent zu `relationships` konfiguriert, ohne Engine-Sonderfälle zu erwarten?

4. **`remote_comms`, Timeline-Inspektion & Validierung**
   - Haben Funk-/Stations-NPCs sauber `"remote_comms": True` und `location: LOC_VOID`?
   - Prüfe Zeitpläne/Overrides optional im `tools.world_inspector` (`--export-json`), `intent`-Qualität via `tools.eval_llm_dialogue --dry-run` und verifiziere mit `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all` sowie der Testsuite.
