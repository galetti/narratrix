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

2. **Dialogbäume, Freeform-Kompatibilität & Fallbacks prüfen**
   - Besitzt jeder ansprechbare NPC sinnvolle deterministische Fallbacks (wenn kein LLM verfügbar ist oder eine Antwort verworfen wird)?
   - Funktionieren `give`-/`show_item`-Reaktionen, Themen-Keywords, `intent`-Beschreibungen (für `dialogue_mode: "freeform"`/`"hybrid"` ohne ungewollte Keyword-Kollisionen) und Quest-Auslöser (`set_npc_state`, `quest_update`, `learn`)?
   - Haben Besitzer privater Räume/Verstecke stimmige `caught_stealing`/`caught_snooping`-Reaktionen?

3. **Autonomie (`schedule`, `overrides`, Lebenszyklus) & Befehle (`orders`) prüfen**
   - Referenziert jedes `schedule`-/`overrides`-Ziel existierende Raum-IDs und gültige Condition-Schemata (`{"type": "all" | "any" | "complex", "conditions": [...]}`)?
   - Sind `from`/`to`-Zeitfenster (`"HH:MM"`), `can_open_doors: True` (bei Gebäuden mit unverschlossenen `linked_exit`-Türen) sowie `alive`/`incapacitated`-Zustände (z. B. bei Verhaftung/Tod) sauber gesetzt?
   - Ist `orders` (`enabled`, `condition`, `allowed`, `remote`, `custom_orders`) deklarativ konfiguriert, ohne Engine-Sonderfälle zu erwarten?

4. **`remote_comms` & Validierung**
   - Haben Funk-/Stations-NPCs sauber `"remote_comms": True` und `location: LOC_VOID`?
   - Verifiziere mit `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all` und den Tests.
