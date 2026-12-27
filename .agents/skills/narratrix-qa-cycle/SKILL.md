---
name: narratrix-qa-cycle
description: >-
  Orchestrator for running a full Narratrix 6.0 chapter/module QA cycle across
  all specialized audit, dialogue, polish, art, and playtest subagents.
---

# Narratrix 6.0 QA-Cycle Orchestrator

Koordiniere einen vollständigen Qualitätssicherungs-Zyklus für ein Zielkapitel oder -modul (`data/modules/<module>/chapters/<chapter>/` bzw. das gesamte Modul), indem du die spezialisierten Projekt-Skills gestaffelt über `invoke_subagent` ausführst, Dateikonflikte vermeidest und am Ende über Validator und Testsuite abnimmst.

## Modi

- **`fix` (Standard):** Jeder Subagent behebt Funde in seinem Zuständigkeitsbereich direkt und meldet alle Änderungen.
- **`report` (Nur-Prüfung):** Alle Subagenten prüfen ausschließlich lesend (`research` oder `self` mit Read-Only-Auftrag) und liefern einen konsolidierten Maßnahmenkatalog ohne Dateiänderungen.

## Ablauf (Gestaffelte Phasen)

### Phase 1: Struktur, Technik & Assets
Starte möglichst parallel (achte im `fix`-Modus darauf, dass nie zwei Subagenten gleichzeitig dieselbe Datei editieren):
1. **`narratrix-map-audit`** (`rooms.py`, Exits, 3D-Minimap-Koordinaten, `linked_exit`, `outdoor`).
2. **`narratrix-object-audit`** (`items.py`, fehlende Scenery/Fixtures, Aliase, Interaktionen — im `fix`-Modus nach `narratrix-map-audit`, falls beide `rooms.py` anfassen).
3. **`narratrix-npc-audit`** (`npcs.py`, LLM-Grounding, Persona-Guardrails, Fallbacks, `orders`, `schedule`, `remote_comms`).
4. **`narratrix-art-and-design`** (fehlende Raumbilder, transparente RGBA-Porträts, `asset_dir`, Theme-Kontrast).

### Phase 2: Dialogtiefe & Text-Lektorat
Auf den bereinigten `npcs.py` / `rooms.py` / `items.py` / `events.py` nacheinander ausführen:
5. **`narratrix-dialogue-author`** (nach `narratrix-npc-audit`: versteckte Stichwort-Dialoge `hidden: true` + `keywords`, Reaktionen auf Charaktere/Orte/Ereignisse, dynamische Progression über `knowledge`/`state`, Spoiler-Schutz).
6. **`narratrix-text-polish`** (nach `narratrix-dialogue-author`: Du-Form/Präsens, Pacing, Spieler-Agentur und Wissensstand-Konsistenz / Premature-Knowledge-Check über alle Bestands- und neuen Texte).

### Phase 3: End-to-End-Abnahme & Quality Gate
7. **`narratrix-playtester`** (spielt das Kapitel live und blind über `python -m tools.playtest_runner --module <id> ...` inkl. `--transcript` und optional `--llm`/`--auto-player` durch, bevor Quelldateien oder `tools.cli_debug` geöffnet werden; prüft Rätselketten gegen Blaupause/`.xlsx`, Softlocks und Wissensstand-Verletzungen).
8. **Optional bei Freeform-/LLM-Kapiteln (`narratrix-llm-eval`) & Struktur-Check:**
   - `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.eval_llm_dialogue --dry-run` (oder Live-Eval gegen lokales Modell)
   - `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.world_inspector --module <id> --export-json <pfad>` (Raumkanäle, Trees, Quests & NPC-Timelines)
9. **Automatische Gates ausführen:**
   - `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all`
   - `SDL_VIDEODRIVER=dummy /home/thorsten/miniconda3/envs/narratrix/bin/python -m unittest discover tests`

### Phase 4: Konsolidierter QS-Bericht
Fasse für den Nutzer kompakt zusammen:
- Welche Phasen/Subagenten gelaufen sind und welche Dateien geändert wurden
- Offene Blocker oder manuelle Entscheidungen (z. B. fehlende Assets oder API-Quotas)
- Exakte Ergebnisse von `tools.validator --all` und `unittest discover tests`
- Empfehlung für den nächsten Schritt (z. B. Commit oder gezielte Nacharbeit)
