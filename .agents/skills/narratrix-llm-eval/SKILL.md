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
- **Guardrail-Fixes:** Tritt in `redteam` ein Leak auf, prüfe `_known_facts_for_npc()` (`llm_secret` / unausgelöste Effekte), `personality` sowie `_FORBIDDEN_PATTERNS` in `engine/systems/llm_grounding.py`.

## 4. Blinder Auto-Player-Stresstest (`--auto-player`)

- Prüfe Pacing, Hinweis-Auffindbarkeit und Stuck-Schleifen über einen echten blinden LLM-Spieler:
  ```bash
  /home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.playtest_runner \
    --module maupiti \
    --llm --llm-model <modell> \
    --auto-player --max-turns 80 \
    --transcript auto_run.jsonl --json
  ```
- Analysiere im JSONL-Transkript `dialogue_path` (`keyword` vs. `llm_router` vs. `fallback`), `llm_fallback_used`, `new_knowledge`, `quest_transitions` und gemeldete `stuck_events`.
