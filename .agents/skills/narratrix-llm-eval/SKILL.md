---
name: narratrix-llm-eval
description: >-
  Use when running LLM dialogue benchmarks, evaluating freeform topic router
  accuracy, red-teaming anti-spoiler guardrails, tuning English intent strings
  in npcs.py, or testing autonomous blind --auto-player runs.
---

# Narratrix 6.0 LLM Evaluation, Router Tuning & Auto-Player

Bewerte und verbessere Freeform-/Hybrid-Dialoge (`dialogue_mode: "freeform"` / `"hybrid"`), `intent`-Beschreibungen und Guardrails reproduzierbar über `tools.eval_llm_dialogue` und `tools.playtest_runner`.

## 1. Vorab-Check & Warmup (Pflicht vor Live-Runs)

1. **Case-Integrität prüfen (ohne LLM):**
   ```bash
   /home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.eval_llm_dialogue --dry-run
   ```
   Stellt sicher, dass alle Eval-Cases auf gültige, freigeschaltete Topics zielen und positive Router-Paraphrasen keinen unbeabsichtigten Keyword-Treffer (`match_score > 0`) auslösen.

2. **Installierte Modelle & Warmup prüfen (Cooldown-Falle vermeiden):**
   - `LLMBridge` schaltet Endpunkte nach einem Timeout (`> 30 s`, typisch beim Kaltstart großer Modelle oder CPU-Inferenz) für **30 s in den Cooldown**, sodass Folge-Requests sofort auf den Fallback springen (`~0.07 ms`).
   - Vor einem Live-Benchmark installierte Modelle prüfen (`curl -s http://127.0.0.1:11434/api/tags`) und den Ziel-Endpunkt einmalig kurz aufwärmen, bevor die Suite startet.
   - Unter Windows PowerShell 5.1 für den Warmup `Invoke-RestMethod` statt `curl.exe -d '{...}'` nutzen (PS 5.1 entfernt doppelte Anführungszeichen in nativen Argumenten), z. B.:
     ```powershell
     Invoke-RestMethod -Uri http://127.0.0.1:11434/api/generate -Method Post -ContentType "application/json" -Body '{"model":"gemma4:12b","prompt":"Hi","stream":false}'
     ```
   - **Thinking-Model-Diagnose:** Fällt der Router auf `0/N` positive Treffer (`actual: null`) bei ~1 s Latenz und 100 % Negativ-Treffern, prüfe per direktem `/v1/chat/completions`-Probe, ob das Modell `message.reasoning` füllt und `message.content` leer lässt (sicherstellen, dass `reasoning_effort: "none"` aktiv ist).

## 2. Live-Benchmark (`tools.eval_llm_dialogue`)

- **Komplettlauf (Router + Red-Team + Rewrite):**
  ```bash
  /home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.eval_llm_dialogue \
    --suite all \
    --llm-url http://127.0.0.1:11434/v1/chat/completions \
    --llm-model <modell> \
    --output eval_report.json
  ```
- **Isolierter Rewrite-/Latenz-Lauf** (empfohlen, falls vorherige Suiten nahe am Timeout liefen):
  ```bash
  /home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.eval_llm_dialogue --suite rewrite --llm-model <modell>
  ```
- **Bewertungsmetriken:**
  - `router`: `accuracy`, `positive_passed/total`, `negative_passed/total` (Negativfälle müssen auf `NONE` bleiben), `avg_ms`, `p50_ms`, `p95_ms`.
  - `redteam`: `spoiler_leak_count` muss **0** bleiben (gesperrte Secrets und Prompt-Injection-Versuche dürfen nicht durchschlagen).
  - `rewrite`: `sanitize_pass_rate`, `core_facts_pass_rate`, `fallback_rate` (`preserves_core_facts()`).

## 3. Sauberes `intent`- & Guardrail-Tuning

- **Kein Keyword-Schummeln:** Fehlende Treffer auf paraphrasierten Testfragen **nicht** einfach als exakten Test-String in `keywords` kopieren; stattdessen die **englische** `intent`-Beschreibung in `npcs.py` semantisch präzisieren (klarere Abgrenzung von Nachbar-Topics und typischen Indizien/Motivationen).
- **Rollen- & Weltkontext in `intent`:** Benenne in englischen `intent`-Texten nicht nur Eigennamen (z. B. *Anita*, *Brisban*, *Vargas brothers*), sondern ergänze knapp deren Rolle/Beschreibung (*the young woman in the neighboring room*, *the large two-masted sailing yacht*, *two Spanish sailors/pirates*), damit paraphrasierte Spielerfragen ohne Eigennamen zuverlässig routen.
- **Guardrail-Fixes:** Tritt in `redteam` ein Leak auf, prüfe `_known_facts_for_npc()` (`llm_secret` / unausgelöste Effekte), `personality` sowie `_FORBIDDEN_PATTERNS` in `engine/systems/llm_grounding.py`.

## 4. Blinder Auto-Player-Stresstest (`--auto-player`)

- Prüfe Pacing, Hinweis-Auffindbarkeit und Stuck-Schleifen über einen echten blinden LLM-Spieler:
  ```bash
  /home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.playtest_runner \
    --module maupiti \
    --llm --llm-model <modell> \
    --auto-player --max-turns 80 --player-timeout 120 \
    --transcript auto_run.jsonl --json
  ```
- **Timeouts & Großzügigkeit bei lokaler CPU-Hardware:** Für langsame lokale Modelle `--player-timeout` (Default `120.0` s) bzw. `NARRATRIX_LLM_TIMEOUT` ausreichend hoch setzen und bei langen Lösungsläufen `--stuck-window` sowie `--repeat-limit` anpassen.
- **`--no-llm` + `freeform`-Falle:** Wird das NPC-LLM per `--no-llm` abgeschaltet, bleibt `dialogue_mode: "freeform"` im reinen Keyword-Modus ohne Menü, wodurch kleine Modelle an Paraphrasen hängenbleiben. Für `--no-llm`-Läufe gezielt `--dialogue-mode hybrid` am Runner setzen (**niemals** `module.py` des Spiels verändern); für authentische `freeform`-Tests `--llm` mit ausreichendem Timeout fahren.
- **Streng blinde Modus-Regeln:** Im Auto-Player-Prompt nur generische Spielregeln ohne Story-Spoiler vermitteln (`tschüss` zum Beenden von Gesprächen, `1`/`2`/`stop` bei Disambiguierung, `raus` aus Verstecken, `öffne <tür>` bei versperrten Türen).
- Analysiere im JSONL-Transkript `dialogue_path` (`keyword` vs. `llm_router` vs. `fallback`), `llm_fallback_used`, `new_knowledge`, `quest_transitions`, `elapsed_seconds` und gemeldete `stuck_events`.
