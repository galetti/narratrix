---
name: narratrix-code-audit
description: >-
  Use this skill when the user asks for a structured codebase breakdown,
  multi-step architecture/security/content audit, or persisted evaluation report
  for Narratrix 6.0.
---

# Narratrix 6.0 Code Audit

Run a read-only, 8-step evaluation of Narratrix and optionally persist a deduplicated Markdown report under `docs/reports/`.

## Reference Baseline

- Canonical step definitions, architectural piece map, and report layout:
  [codebase_evaluation_plan_and_report.md](../../../docs/reports/codebase_evaluation_plan_and_report.md)

## Steps

1. **Run Automated Baseline Gates (Step 1)**
   - Tests:
     `SDL_VIDEODRIVER=dummy /home/thorsten/miniconda3/envs/narratrix/bin/python -m unittest discover -v tests`
   - Module integrity:
     `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all`
   - LLM eval dry-run:
     `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.eval_llm_dialogue --dry-run`
   - Lint & typing baseline:
     `/home/thorsten/miniconda3/envs/narratrix/bin/ruff check engine --ignore E501`
     `/home/thorsten/miniconda3/envs/narratrix/bin/mypy engine`
   - AST & workspace check: verify `from __future__ import annotations`, zero `print()` / Python 3.11+ `typing` imports / untyped defs in `engine/`, check non-docstring German strings outside `engine/strings.py` and `engine/systems/llm_grounding.py`, and check `git ls-files` plus untracked `.pyc`/legacy directories.

2. **Execute Layer-by-Layer Read-Only Audits (Steps 2–8)**
   - **Step 2 (Core & State):** `engine/{constants,schema,strings,story_loader,archetypes,text_template,narrative_dsl,game_state}.py`
   - **Step 3 & 4 (Access, Connections, Parsers & Handlers):** `engine/{access,resolver,action_dispatcher}.py`, `engine/systems/connections.py`, `engine/parser/*.py`, `engine/handlers/*.py`
   - **Step 5 (Simulation & Analysis):** `engine/systems/{event_manager,effect_processor,quest_manager,narrative_tree,relationships,clocks,passive_effects,crafting,acoustics,pathfinder,ai,object_behavior}.py`, `engine/analysis.py`, `utils/rng.py`
   - **Step 6 (LLM & Dialogue):** `engine/llm_bridge.py`, `engine/systems/{llm_grounding,dialogue_system}.py`
   - **Step 7 (GUI, Bridge & Tooling):** `main_gui.py`, `launch.py`, `engine/bridge.py`, `engine/theme.py`, `engine/ui/*.py`, `tools/*.py`, `tools/web_static/*`, `tools/inspector_static/*`
   - **Step 8 (Content, Docs & Tests):** `data/config.json`, `data/modules/**`, `docs/module_authoring_guide.md`, `tests/*.py`

3. **Verify Critical Findings Directly**
   - Read concrete file/line ranges for every Blocker and High issue before reporting; never cite unverified paths, symbols, or line numbers.

4. **Deduplicate Cross-Cutting Findings**
   - Assign each cross-cutting root cause (e.g., `RLock` across LLM calls, `DialogueOptionData["effects"]`, `acoustics` overrides, `validator.py` quest graph checks) one primary owner section and cross-reference secondary occurrences so severity tables never double-count.

5. **Persist Report (When Requested)**
   - Write to `docs/reports/<report_name>.md` using relative links (`../../...`) and four parts: Logical Breakdown, Evaluation Plan, Step-by-Step Findings (Blocker/High/Medium/Low + Strengths), and Wave 0–3 Remediation Roadmap.

6. **Validate Persisted Output**
   - Verify `git status --short` shows only the intended report file.
   - Run an inline Python check confirming all Markdown links resolve on disk, `#L...` anchors are within file bounds, and Executive Summary severity counts match Part 3 bullet counts 1-to-1.
