# Narratrix 6.0 — Full Engine Review & Audit Report

- **Date:** 2026-12-31
- **Repository / Commit:** `narratrix` (`neutron` @ `7166ba1`)
- **Runtime Audited:** Python `3.10.19` (`/home/thorsten/miniconda3/envs/narratrix/bin/python`)
- **Codebase Size:** `70,951` lines across `165` source/content/test files (`engine/`: `25,329` L / `47` files; `tools/` + static UIs: `8,226` L / `15` files; `main_gui.py` + `launch.py` + `utils/rng.py`: `2,977` L / `3` files; `data/modules/` + `data/config.json`: `18,358` L / `77` files; `tests/`: `16,061` L / `23` files)
- **Audit Mode:** Read-only full 8-step evaluation (no engine, tool, content, test, or authoring-guide files modified)

---

## Executive Summary

Narratrix 6.0 has matured into a highly capable, strictly declarative parser-driven adventure engine with deterministic simulation systems, lock-free LLM dialogue grounding, an interactive Pygame desktop GUI, a decoupled HTTP/WebSocket web frontend (`engine/bridge.py`, `tools/web_bridge.py`), a live-reload world/graph inspector (`tools/world_inspector.py`), declarative inline templates (`engine/text_template.py`), and a narrative/dialogue DSL (`engine/narrative_dsl.py`). All **290/290 unit tests**, **3/3 module validations (9/9 chapters)**, and **61/61 LLM eval dry-run cases** pass on `7166ba1`.

Compared to the earlier [Nov 28 baseline](codebase_evaluation_plan_and_report.md) (`6` Critical Blockers) and [Dec 26 lighting/connections audit](qs_audit_2026_12_26_lighting_connections.md) (`0` Blockers), **all 6 original Blockers remain resolved** (including lock-free LLM calls, `DialogueOptionData["effects"]` parity, soundproof `0.0` acoustic barriers, `EventManager` recursion/cycle guards, `CraftingSystem` multi-stack resource handling, and `ConnectionSystem` channel parity). This full review identifies **0 Critical Blockers**, **18 High**, **39 Medium**, and **16 Low** unique findings (**73 total**), concentrated in four themes:

1. **Web Bridge / Inspector Security & Protocol Hardening:** Missing WebSocket `Origin` validation (CSWSH), unvalidated `chapter`/`module` loading in HTTP endpoints, and WS stream desynchronization across `socket.timeout` or interleaved control frames.
2. **State & Concurrency Edge Cases:** `GameState.__init__` starting `auto_start` narrative trees before `clocks`/`passive_effects` exist, post-LLM TOCTOU races in dialogue/`give`/`show`, `ClockManager` threshold re-entrancy overwrites, and `apply_transfer_state` overriding `persist_across_chapters: False` (`roy_cabin_door` in Maupiti `ep1b`).
3. **Entity Concealment, Tampering & Disambiguation Parity:** `concealed_name` breaking NPC targeting and leaking true identities in `llm_grounding.py`/`relationships.py`, `use X mit Y` bypassing tampering checks, and disambiguation argument corruption when stopwords are pre-cleaned.
4. **Template/DSL Resource Limits & Static/Tooling Drift:** Unbounded exponential DAG expansion in nested snippets/macros, silent intra-layer ID collisions in `StoryLoader._merge_by_id`, and schema/validator/guide drift across new v6 subsystems.

### Baseline Gate Status

| Check / Gate | Command | Result | Notes |
| :--- | :--- | :---: | :--- |
| **Unit Test Suite** | `SDL_VIDEODRIVER=dummy /home/thorsten/miniconda3/envs/narratrix/bin/python -m unittest discover tests` | **290 / 290 Passed** | Ran in `45.36s` across 21 test files; emits `pygame.pkgdata` `pkg_resources` deprecation warning. |
| **Module Integrity Validator** | `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all` | **9 / 9 Chapters Passed** | Validates `deep_zero` (4), `maupiti` (4), and `test_lab` (1), plus quest graphs, narrative trees, and chapter graphs. |
| **LLM Eval Dry-Run** | `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.eval_llm_dialogue --dry-run` | **61 / 61 Validated** | `42` Router, `9` Red-Team, and `10` Rewrite cases validated. |
| **AST Hygiene (`engine/`)** | AST scan across all `47` `engine/**/*.py` files | **Passed** | `0` missing `from __future__`, `0` `print()`, `0` Python 3.11+ `typing` imports, `0` bare `except:`, `0` untyped public defs. |
| **Schema ↔ Runtime Parity** | `SUPPORTED_CONDITIONS` / `SUPPORTED_EFFECTS` scan | **Passed** | `30 / 30` conditions wired in `event_manager.py`; `34 / 34` effects wired in `effect_processor.py`. |
| **LLM Prompt Hygiene** | AST scan of `engine/systems/llm_grounding.py` | **Passed** | `0` German prose in English system prompts (only anti-leak regex/quote literals contain non-ASCII chars). |
| **Git Index & Linters** | `git ls-files` + `which ruff mypy` | **Index Clean / No Linters** | Zero `.pyc`/`__pycache__` in Git; stale untracked `.pyc` files under legacy `data/common/`, `data/chapters/`; `ruff`/`mypy` missing in env. |

### Deduplicated Severity Summary (73 Unique Findings)

Cross-cutting defects are assigned one primary owner section (`S<step>-<Severity><n>`) and cross-referenced in secondary steps so severity counts never double-count.

| Audit Scope | Blocker | High | Medium | Low | Total |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Step 1:** Automated Baseline, Environment & Code Hygiene | 0 | 0 | 3 | 1 | **4** |
| **Step 2:** Core Contracts, Loader, Archetypes, Templates, DSL & State | 0 | 4 | 7 | 3 | **14** |
| **Step 3 & 4:** Access, Connections, Resolver, Parsers, Dispatcher & Handlers | 0 | 4 | 6 | 1 | **11** |
| **Step 5:** Deterministic Simulation Systems & Static Analysis | 0 | 3 | 6 | 2 | **11** |
| **Step 6:** LLM Integration, Grounding & Dynamic Dialogue | 0 | 3 | 4 | 1 | **8** |
| **Step 7:** GUI, Headless Bridge, Web/Inspector Frontends & Tooling | 0 | 3 | 7 | 4 | **14** |
| **Step 8:** Content Modules, Documentation & Test Suite Quality | 0 | 1 | 6 | 4 | **11** |
| **Total Unique Findings** | **0** | **18** | **39** | **16** | **73** |

### Top Priority Highlights (Wave 0 & Wave 1)

- **Security & Protocol (`S7-H1`, `S7-H2`, `S7-H3`, `S6-H3`, `S2-H2`):** Enforce `Origin` validation on `tools/web_bridge.py` WebSocket/POST/DELETE endpoints, whitelist `chapter`/`module` parameters against `StoryLoader.discover_modules()` in `web_bridge.py` and `world_inspector.py`, fix WS `socket.timeout`/interleaved control-frame fragmentation state, validate `LLMBridge` URLs (`http`/`https`, `allow_redirects=False`, redacted logs, restricted `api_key_env`), and cap snippet/macro DAG expansion + recursion depth.
- **State & Runtime Correctness (`S5-H1`, `S8-H1`, `S5-H2`, `S6-H1`, `S2-H3`):** Initialize `clocks` and `passive_effects` before `trees.load_definitions(...)` in `GameState.__init__`; honor `persist_across_chapters: False` in `apply_transfer_state()`; fix `ClockManager` threshold re-entrancy/same-`at` suppression; re-validate dialogue partner/active state after `LLMBridge.call()` in `print_dialogue`/`give`/`show`; and stop `GameState.clone()` from mutating `self.rng` or sharing mutable `config`.
- **Player Interaction & Concealment (`S3-H1`, `S3-H2`, `S3-H3`, `S3-H4`, `S6-H2`, `S2-H4`):** Support `AISystem.get_display_name` consistently in `Resolver`, `OrderHandler`, `ActionDispatcher`, `llm_grounding.py`, and `relationships.py`; check `check_observed_action` in `use X mit Y`; add `"ausgang"` to default `"out"` direction vocabulary; preserve ambiguity and active-NPC priority in `find_mentioned_npc`; and fix disambiguation argument reconstruction.

---

## Part 1: Logical Breakdown of the Codebase (9 Architectural Pieces)

| # | Architectural Piece | LOC (Files) | Files & Core Responsibilities |
| :-: | :--- | :---: | :--- |
| **1** | **Core Contracts, DSL, Templates & World State** | `10,570` (`8`) | [constants.py](../../engine/constants.py) (46), [schema.py](../../engine/schema.py) (3,003), [strings.py](../../engine/strings.py) (572), [story_loader.py](../../engine/story_loader.py) (542), [archetypes.py](../../engine/archetypes.py) (323), [text_template.py](../../engine/text_template.py) (1,737), [narrative_dsl.py](../../engine/narrative_dsl.py) (1,773), [game_state.py](../../engine/game_state.py) (1,974). |
| **2** | **Spatial Access, Portals & Entity Resolution** | `1,006` (`3`) | [access.py](../../engine/access.py) (211), [connections.py](../../engine/systems/connections.py) (491), [resolver.py](../../engine/resolver.py) (304). Reachability, multi-channel portals/doors, lighting spill, fuzzy/alias resolution. |
| **3** | **Input Parsing & Command Dispatch** | `911` (`3`) | [rule_based.py](../../engine/parser/rule_based.py) (158), [spacy_parser.py](../../engine/parser/spacy_parser.py) (347), [action_dispatcher.py](../../engine/action_dispatcher.py) (406). Fallback & spaCy parsers, pending interactions, disambiguation, lock-free handler routing. |
| **4** | **Action Handlers — Player Interaction Layer** | `5,065` (`8`) | [common.py](../../engine/handlers/common.py) (635), [dialogue.py](../../engine/handlers/dialogue.py) (332), [exploration.py](../../engine/handlers/exploration.py) (767), [inventory.py](../../engine/handlers/inventory.py) (683), [mechanics.py](../../engine/handlers/mechanics.py) (1,215), [movement.py](../../engine/handlers/movement.py) (534), [orders.py](../../engine/handlers/orders.py) (539), [system.py](../../engine/handlers/system.py) (360). |
| **5** | **Deterministic Simulation Systems & Static Analysis** | `5,693` (`14`) | [event_manager.py](../../engine/systems/event_manager.py) (563), [effect_processor.py](../../engine/systems/effect_processor.py) (463), [quest_manager.py](../../engine/systems/quest_manager.py) (274), [narrative_tree.py](../../engine/systems/narrative_tree.py) (323), [relationships.py](../../engine/systems/relationships.py) (371), [clocks.py](../../engine/systems/clocks.py) (315), [passive_effects.py](../../engine/systems/passive_effects.py) (125), [crafting.py](../../engine/systems/crafting.py) (364), [acoustics.py](../../engine/systems/acoustics.py) (216), [pathfinder.py](../../engine/systems/pathfinder.py) (75), [ai.py](../../engine/systems/ai.py) (908), [object_behavior.py](../../engine/systems/object_behavior.py) (72), [analysis.py](../../engine/analysis.py) (1,395), [rng.py](../../utils/rng.py) (28). |
| **6** | **LLM Integration, Grounding & Dynamic Dialogue** | `1,557` (`3`) | [llm_bridge.py](../../engine/llm_bridge.py) (385), [llm_grounding.py](../../engine/systems/llm_grounding.py) (553), [dialogue_system.py](../../engine/systems/dialogue_system.py) (619). Multi-provider OpenAI client, anti-spoiler world snapshot, topic routing, conversation history. |
| **7** | **GUI, Headless Bridge, Web/Inspector UI & Bootstrapper** | `4,284` (`8`) | [main_gui.py](../../main_gui.py) (2,741), [launch.py](../../launch.py) (208), [bridge.py](../../engine/bridge.py) (532), [theme.py](../../engine/theme.py) (311), [assets.py](../../engine/ui/assets.py) (82), [config.py](../../engine/ui/config.py) (139), [minimap.py](../../engine/ui/minimap.py) (143), [rich_text.py](../../engine/ui/rich_text.py) (136), [ui/__init__.py](../../engine/ui/__init__.py) (13). |
| **8** | **Content Modules & Authoring Docs** | `18,358` (`77`) | [data/config.json](../../data/config.json), `data/modules/deep_zero/` (`ep0`–`ep3`), `data/modules/maupiti/` (`ep1`, `ep1b`, `ep2`, `ep3`), `data/modules/test_lab/` (`sandbox`), plus [module_authoring_guide.md](../../docs/module_authoring_guide.md). |
| **9** | **Developer Tooling, Web Assets & Test Suite** | `24,287` (`38`) | [web_bridge.py](../../tools/web_bridge.py) (758), [world_inspector.py](../../tools/world_inspector.py) (349), [cli_debug.py](../../tools/cli_debug.py) (1,406), [eval_llm_dialogue.py](../../tools/eval_llm_dialogue.py) (856), [playtest_runner.py](../../tools/playtest_runner.py) (785), [world_editor.py](../../tools/world_editor.py) (745), [sim_viewer.py](../../tools/sim_viewer.py) (237), [validator.py](../../tools/validator.py) (225), `tools/web_static/*`, `tools/inspector_static/*`, `tests/test_*.py` (`16,061` L across `23` files). |

---

## Part 2: Repeatable 8-Step Evaluation Plan

1. **Step 1 — Automated Baseline, Environment & Code Hygiene:** Run `unittest discover tests`, `tools.validator --all`, and `tools.eval_llm_dialogue --dry-run`; run AST scans across `engine/**/*.py` (`__future__`, `print()`, Py3.11+ typing, bare `except:`, public annotations, hardcoded non-docstring German strings); verify `SUPPORTED_CONDITIONS`/`SUPPORTED_EFFECTS` parity, `llm_grounding.py` prompt language, `pyproject.toml` tool availability, and Git/workspace `.pyc` hygiene.
2. **Step 2 — Core Contracts, Loader, Archetypes, Templates, DSL & World State:** Audit `schema.py` TypedDicts and validator completeness; `archetypes.py` cycle/merge safety; `text_template.py` and `narrative_dsl.py` sandbox security, DoS budgets, and AST/CRLF edge cases; `story_loader.py` discovery/merging; `game_state.py` `RLock` coverage, `clone()`, save/load atomicity, transfer state, and darkness/affordances; and `strings.py` usage/grammar.
3. **Step 3 & 4 — Spatial Access, Connections, Resolver, Parsers, Dispatcher & Action Handlers:** Audit `access.py`, `connections.py`, and `resolver.py` for cycles, concealment, darkness, and door-vs-portal parity; verify `RuleBasedParser`/`SpacyParser` parity, `ActionDispatcher` pending/disambiguation machines and lock-free dispatch; and inspect all 8 handler modules (`common`, `dialogue`, `exploration`, `inventory`, `mechanics`, `movement`, `orders`, `system`) for reachability, tampering, physics, path traversal, and tick consistency.
4. **Step 5 — Deterministic Simulation Systems & Static Analysis:** Audit manager initialization ordering, recursion/short-circuit guards, `EventManager`/`EffectProcessor` atomicity, `QuestManager`/`NarrativeTreeManager` transitions, `RelationshipManager`/`ClockManager`/`PassiveEffectSystem` clamping and re-entrancy, `CraftingSystem` rollback/weights, `AcousticsSystem`/`Pathfinder`/`AISystem` recovery/determinism, and `analysis.py` static checks + RNG isolation.
5. **Step 6 — LLM Integration, Grounding & Dynamic Dialogue:** Audit lock-freedom and TOCTOU safety around `LLMBridge.call()`; verify URL/SSRF/redirect/log redaction in `llm_bridge.py`; inspect anti-spoiler, `concealed_name`, dark-room, `remote_comms`, prompt-injection, and numeric/code fact preservation in `llm_grounding.py`; and verify topic routing, history alternation, and lock synchronization in `dialogue_system.py`.
6. **Step 7 — GUI, Headless Bridge, Web/Inspector Frontends & Tooling:** Audit `main_gui.py` worker/probe cancellation, snapshot locking, render caching, clipboard, and `AssetLoader` path safety; verify `launch.py` venv bootstrapper; inspect `engine/bridge.py`, `tools/web_bridge.py`, `tools/world_inspector.py`, and static JS for CSWSH/CORS/Origin, arbitrary module import, RFC 6455 WS parsing, XSS, and thread/session bounds; and verify `validator.py`, `cli_debug.py`, `playtest_runner.py`, `eval_llm_dialogue.py`, `sim_viewer.py`, and `world_editor.py`.
7. **Step 8 — Content Modules, Documentation & Test Suite Quality:** Run programmatic asset, exit, portal, acoustics, transfer, and knowledge checks across all 3 modules (`9` chapters); compare `docs/module_authoring_guide.md` against `engine/schema.py` and runtime systems; and audit `tests/test_*.py` for coverage gaps and execution-time hotspots.
8. **Step 9 — Deduplication, Report Persistence & Link/Count Verification:** Assign every cross-cutting root cause one primary owner, write `docs/reports/engine_review_2026_12_31.md`, and programmatically validate every relative link, `#L...` anchor, and severity count.

---

## Part 3: Consolidated Step-by-Step Audit Findings

### Step 1: Automated Baseline, Environment & Code Hygiene

#### Medium
- **S1-M1. Hardcoded non-docstring German strings remain in `engine/` outside `engine/strings.py`**
  - **Location:** `engine/` AST scan (`451` string-literal hits across `22` files, excluding `engine/strings.py`, `engine/systems/llm_grounding.py`, and `engine/parser/`), including [engine/game_state.py](../../engine/game_state.py#L741), [engine/game_state.py](../../engine/game_state.py#L1815-L1909), [engine/systems/effect_processor.py](../../engine/systems/effect_processor.py#L98-L142), [engine/systems/clocks.py](../../engine/systems/clocks.py#L275-L297), [engine/systems/narrative_tree.py](../../engine/systems/narrative_tree.py#L157-L277), [engine/systems/relationships.py](../../engine/systems/relationships.py#L279-L287), [engine/bridge.py](../../engine/bridge.py#L115), [engine/ui/config.py](../../engine/ui/config.py#L59-L138), [engine/ui/assets.py](../../engine/ui/assets.py#L79), and [engine/llm_bridge.py](../../engine/llm_bridge.py#L233), alongside validation/compiler strings in [engine/schema.py](../../engine/schema.py#L987-L2078), [engine/analysis.py](../../engine/analysis.py#L110-L1055), [engine/text_template.py](../../engine/text_template.py#L209-L1284), and [engine/narrative_dsl.py](../../engine/narrative_dsl.py#L104-L519).
  - **Impact:** Breaks strict string centralization (`engine/strings.py`) and blocks clean i18n / `language` switching for error, save/load, clipboard, and validation messages.
  - **Fix:** Centralize player-facing and diagnostic string templates in `engine/strings.py` (`Texts`), keeping `llm_grounding.py` English prompts and parser keyword tables separate.
- **S1-M2. `ruff` and `mypy` configured in `pyproject.toml` are missing from the active environment**
  - **Location:** [pyproject.toml](../../pyproject.toml#L18-L47)
  - **Impact:** `ruff` (`E, F, I, UP, B`) and strict `mypy` (`disallow_untyped_defs = true`) are declared in `[project.optional-dependencies].dev`, but `which ruff mypy` shows neither tool is installed in `/home/thorsten/miniconda3/envs/narratrix/bin`, leaving semantic type regressions undetected by local gates.
  - **Fix:** Install `ruff` and `mypy` in the `narratrix` environment (or CI) and run them alongside `unittest`.
- **S1-M3. Stale untracked legacy directories contain `.pyc` bytecode**
  - **Location:** `data/common/__pycache__/` (`.cpython-310.pyc` and `.cpython-313.pyc`), `data/chapters/__pycache__/`, and `data/__pycache__/` (untracked, ignored by `.gitignore`)
  - **Impact:** Leftover bytecode from pre-module layouts remains on disk and can shadow legacy import paths during ad-hoc tooling/script runs.
  - **Fix:** Remove obsolete `data/common/`, `data/chapters/`, and stale top-level `data/__pycache__/` artifacts from local workspaces.

#### Low
- **S1-L1. `pygame` `pkg_resources` deprecation warning on startup**
  - **Location:** [requirements.txt](../../requirements.txt#L1) (`pygame==2.6.1`)
  - **Impact:** Emits a `UserWarning: pkg_resources is deprecated as an API` on every CLI/test invocation.
  - **Fix:** Pin `setuptools<81` in environment constraints or evaluate migrating to `pygame-ce`.

#### Strengths (Step 1)
- All **290/290** unit tests, **9/9** chapter validations, and **61/61** LLM eval dry-run cases pass cleanly.
- AST audit confirms **0** missing `from __future__ import annotations`, **0** `print()` calls, **0** Python 3.11+ `typing` imports, **0** bare `except:` blocks, and **0** untyped public functions across all `47` `engine/` modules.
- `SUPPORTED_CONDITIONS` (`30/30`) and `SUPPORTED_EFFECTS` (`34/34`) have 100% runtime wiring parity; `git ls-files` has zero tracked bytecode; `engine/systems/llm_grounding.py` contains zero German prose in system prompts.

---

### Step 2: Core Contracts, Loader, Archetypes, Templates, DSL & World State

*(Cross-references: Manager init ordering crash -> **S5-H1**; `apply_transfer_state` ignoring `persist_across_chapters: False` -> **S8-H1**; lock-free LLM calls -> **S6-H1**.)*

#### High
- **S2-H1. Duplicate entity IDs inside a single layer silently overwrite each other before schema validation**
  - **Location:** [engine/story_loader.py](../../engine/story_loader.py#L176-L200) (`StoryLoader._merge_by_id`, `StoryLoader._merge_relationships`), [engine/schema.py](../../engine/schema.py#L814-L821) (`_unique_ids`)
  - **Impact:** `_merge_by_id` and `_merge_relationships` combine `copy.deepcopy(base) + copy.deepcopy(overlay)` in a single dict-keyed pass, so duplicate IDs *within* `chapter_data` (or *within* `common_data`) silently overwrite earlier entries instead of triggering `_unique_ids()` `ConfigurationError`. Additionally, `_merge_by_id` accesses `entry.get("id")` without checking `isinstance(entry, dict)`.
  - **Fix:** Validate `isinstance(entry, dict)` and reject duplicate IDs within `base` and within `overlay` separately, allowing only `overlay` entries to replace `base` entries by ID.
- **S2-H2. Exponential DAG expansion ("Billion Laughs") and unbounded recursion DoS vectors in templates and DSL macros**
  - **Location:** [engine/text_template.py](../../engine/text_template.py#L698-L756), [engine/text_template.py](../../engine/text_template.py#L938-L1032), [engine/text_template.py](../../engine/text_template.py#L1443-L1711); [engine/narrative_dsl.py](../../engine/narrative_dsl.py#L800-L945)
  - **Impact:** `MAX_SNIPPET_DEPTH = 8` and `MAX_MACRO_DEPTH = 8` with stack cycle checks block cycles, but an acyclic DAG where each level includes the next `K` times expands $O(K^8)$ times with no total expansion count or output character cap. Furthermore, `parse_inline_condition`, `_parse_template`, `_eval_ast`, and `_validate_condition` recurse without an explicit nesting limit (hitting `RecursionError` on deeply nested expressions), and `_apply_glue` scans `while "<>" in result:` in $O(N^2)$.
  - **Fix:** Enforce per-render expansion/output budgets in `render_text_template` and `_preprocess_macros`, add an explicit max nesting depth to `@if`/condition parsers, and rewrite `_apply_glue` in a single linear pass.
- **S2-H3. `GameState.clone()` mutates source `self.rng` and shares `config`; `deserialize_state` omits `logs` and stale `last_subject_id`**
  - **Location:** [engine/game_state.py](../../engine/game_state.py#L88), [engine/game_state.py](../../engine/game_state.py#L736-L743), [engine/game_state.py](../../engine/game_state.py#L1773-L1974), [engine/systems/quest_manager.py](../../engine/systems/quest_manager.py#L30)
  - **Impact:** `GameState.clone()` calls `self.rng.randrange(1 << 30)` (advancing the live game's RNG stream whenever `generate_future_matrix` or any caller clones) and passes `self.config` by reference (sharing mutable config/quest definition dicts). Meanwhile, `serialize_state()`/`deserialize_state()` wipe `self.logs.clear()` on load without persisting log history and leave `self.last_subject_id` pointing to a pre-load entity ID.
  - **Fix:** Copy RNG state cleanly (`clone.rng.setstate(self.rng.getstate())`), deep-copy mutable `config` branches in `GameState.__init__`/`clone`, reset `self.last_subject_id = None` in `deserialize_state()`, and optionally persist capped recent `logs` in savegames.
- **S2-H4. Clickable `"Ausgang"` exit affordance generates an unrecognized parser command**
  - **Location:** [engine/game_state.py](../../engine/game_state.py#L1352-L1367), [engine/strings.py](../../engine/strings.py#L14), [engine/story_loader.py](../../engine/story_loader.py#L403)
  - **Impact:** `build_affordances()` sets exit chip commands to `Texts.direction_name(direction).lower()`, which produces `"ausgang"` for `direction == "out"`. However, `StoryLoader._get_default_vocabulary()["directions"]["out"]` only lists `["raus", "draußen", "hinaus", "heraus", "herauskommen", "rauskommen"]`, so clicking the `"Ausgang"` chip produces an unknown-verb parser error.
  - **Fix:** Add `"ausgang"` (and `"out"`) to `vocabulary["directions"]["out"]` in `StoryLoader._get_default_vocabulary()`.

#### Medium
- **S2-M1. `RoomData.passive_effects` TypedDict vs runtime/validator drift**
  - **Location:** [engine/schema.py](../../engine/schema.py#L156), [engine/schema.py](../../engine/schema.py#L2911-L2930), [engine/systems/passive_effects.py](../../engine/systems/passive_effects.py#L20-L57)
  - **Impact:** `RoomData` declares `passive_effects: list[PassiveEffectData]`, yet `validate_game_config()` never validates room-level `passive_effects` and `PassiveEffectSystem.get_active_effects()` never evaluates them.
  - **Fix:** Validate and evaluate `room["passive_effects"]` for `self.game.location`, or remove the field from `RoomData`.
- **S2-M2. `merge_archetype_registries` mishandles `{"shared": {...}}`-only registries and skips unused broken archetypes**
  - **Location:** [engine/archetypes.py](../../engine/archetypes.py#L134-L178), [engine/archetypes.py](../../engine/archetypes.py#L254-L323)
  - **Impact:** `has_category_keys` checks `{"objects", "rooms", "npcs"}` without `"shared"`, nesting `"shared"`-only dicts at `registry["shared"]["shared"]` and breaking `extends` resolution; unused prototypes with broken `extends` chains are ignored until referenced.
  - **Fix:** Include `"shared"` in `has_category_keys` and validate all defined archetypes in `expand_config_archetypes`.
- **S2-M3. `validate_game_config` mutates caller dictionaries in place**
  - **Location:** [engine/schema.py](../../engine/schema.py#L1589-L2252), [engine/archetypes.py](../../engine/archetypes.py#L264-L302), [engine/narrative_dsl.py](../../engine/narrative_dsl.py#L1675-L1771)
  - **Impact:** Direct callers of `validate_game_config(config)` have archetypes/DSL expanded and `template: True` entries stripped in place—leaving dicts half-mutated if validation raises `ConfigurationError`. (`StoryLoader.load_chapter` is insulated via `copy.deepcopy`.)
  - **Fix:** Operate on `copy.deepcopy(config)` inside `validate_game_config`.
- **S2-M4. `TypedDict` vs runtime drift and incomplete `validate_game_config` field coverage**
  - **Location:** [engine/schema.py](../../engine/schema.py#L15-L97), [engine/schema.py](../../engine/schema.py#L341-L700), [engine/schema.py](../../engine/schema.py#L914-L945), [engine/schema.py](../../engine/schema.py#L2008-L2738)
  - **Impact:** `GameSnapshot` omits `room_img_fallback`; `NPCOverrideData` omits `start_time`/`end_time`/`from`/`to` (unvalidated in `_validate_npc_autonomy`); `ConditionDict` omits `values`; `EffectData` omits `text`/`outcome`/`weather`; `GameConfigData.matrix` is ignored by `validate_game_config` and `GameState`; and `validate_game_config` skips numeric bounds for `acoustic_damping`/`weight`/`capacity`, `NPC.orders` types, `NarrativeTreeData` boolean/priority types, and template checks inside `on_examine`/`on_open`/privacy/combination/`orders` effects.
  - **Fix:** Synchronize `TypedDict` definitions with runtime keys and complete validation checks across object hooks, physics fields, overrides, orders, and trees.
- **S2-M5. `text_template.py` CRLF header bug, unvalidated entity IDs in `{...}`, and missing `visited_stage`**
  - **Location:** [engine/text_template.py](../../engine/text_template.py#L397-L411), [engine/text_template.py](../../engine/text_template.py#L883-L889), [engine/text_template.py](../../engine/text_template.py#L1035-L1113)
  - **Impact:** `_scan_condition_header` checks `text[pos_after] == "\n"` when `pos_after` still points at `\r`, leaving `\r\n` in block bodies on Windows line endings; `_validate_brace_expressions` does not check `{clock:...}`/`{obj:...}`/`{room:...}` IDs, `allow_room_placeholders=False` typos, or `@include` argument names; `quest:` rejects `visited_stage` supported by `EventManager`.
  - **Fix:** Advance past `\r\n` properly, pass entity/room placeholder context into `validate_text_template`, validate `@include` arg names, and add `visited_stage` to `quest:`.
- **S2-M6. `NarrativeDSL` compiles `dsl_files` before inline `dsl` macros and orphans `:: dialogue <npc>` on state-machine NPCs**
  - **Location:** [engine/narrative_dsl.py](../../engine/narrative_dsl.py#L1630-L1773)
  - **Impact:** Macros defined in `common["dsl"]` are unavailable to chapter `.ndsl` files; `:: dialogue <npc>` without `.state` writes into `states["default"]` even when `npc["states"]` has no `"default"` key, silently orphaning the dialogue.
  - **Fix:** Collect inline macros before expanding `dsl_files`, and raise `DSLCompileError` when targeting an undeclared `"default"` state.
- **S2-M7. `GameState.is_item_combinable` lacks `self.lock`; `is_room_dark` misses `provides_light()` spill & `hidden_in` opaque containers**
  - **Location:** [engine/game_state.py](../../engine/game_state.py#L476-L510), [engine/game_state.py](../../engine/game_state.py#L905-L940)
  - **Impact:** `is_item_combinable` reads `self.combinations` and `self.knowledge` without `self.lock`. `is_room_dark` only checks `passive_effects.provides_light()` for `rid == self.location` (not BFS neighbors or hidden-inside-opaque-container cases) and skips one-way exits in `"full"`-light BFS.
  - **Fix:** Wrap `is_item_combinable` in `with self.lock:`, check `hidden_in` opacity for `provides_light()`, and evaluate `provides_light()` consistently in light-spill BFS.

#### Low
- **S2-L1. `StoryLoader` reloads `module.py` on every `discover_modules()` call and silently ignores malformed `snippets`/`vocabulary`/`language`**
  - **Location:** [engine/story_loader.py](../../engine/story_loader.py#L46-L83), [engine/story_loader.py](../../engine/story_loader.py#L203-L303)
  - **Impact:** Unconditional `importlib.reload` slows repeated lookups; non-dict `snippets`/`vocabulary` and `common` `language` are silently dropped; `exclude_npcs` leaves references inside `common` `relationships`/`dsl`.
  - **Fix:** Avoid unconditional reloads on read-only discovery, surface malformed `snippets`/`vocabulary` to `validate_game_config`, and honor `merged_settings.get("language")`.
- **S2-L2. `engine/strings.py` unused keys, hardcoded campaign prose, static locale, and masculine article assumptions**
  - **Location:** [engine/strings.py](../../engine/strings.py#L152), [engine/strings.py](../../engine/strings.py#L213-L216), [engine/strings.py](../../engine/strings.py#L425-L490)
  - **Impact:** `INV_LIST`, `INV_CLOSED_CONTAINER_LABEL`, and `NPC_DEPARTS` are unused; `LISTEN_QUIET_STATION`, `STATE_GAME_OVER_CRITICAL`, and `ORACLE_CRITICAL_STABILITY` embed station-specific prose; `OBJ_AUTO_OPEN`/`OBJ_AUTO_CLOSE` hardcode `"Der {name}..."`. (All `Texts.*.format(...)` calls across the repo have 0 placeholder mismatches.)
  - **Fix:** Prune dead keys, generalize campaign-specific system messages, and use gender-neutral phrasing.
- **S2-L3. `NarrativeDSL` `_FORBIDDEN_AT_RE` whitespace anchor and `dsl_files` path confinement**
  - **Location:** [engine/narrative_dsl.py](../../engine/narrative_dsl.py#L64-L74), [engine/narrative_dsl.py](../../engine/narrative_dsl.py#L1681-L1691)
  - **Impact:** `text@py:` passes standalone `compile_narrative_dsl` (caught later by `text_template.py` during `validate_game_config`), and `dsl_files` accepts relative/absolute paths outside the module root.
  - **Fix:** Match forbidden `@directives` regardless of leading whitespace and confine `dsl_files` within the module/project directory.

#### Strengths (Step 2)
- Strict declarative sandbox in `engine/text_template.py` and `engine/narrative_dsl.py` (`eval`/`exec`/`str.format` banned; `@py`/`@python`/`@exec`/`@eval` rejected; linear non-ReDoS regexes).
- Atomic savegame rollback in `GameState.deserialize_state()` (`#L1805-L1974`) and complete serialization/transfer of `relationships`, `clocks`, `narrative_trees`, `active_order`, `overrides`, `hidden_in`, `item_meta`, `tamper_tracker`, and `light_source` states.
- Path-scoped cycle detection and diamond inheritance support in `engine/archetypes.py` (`#L198-L220`), plus `0` `Texts.*.format(...)` placeholder mismatches across the entire repository.

---

### Step 3 & Step 4: Spatial Access, Connections, Resolver, Parsers, Dispatcher & Action Handlers

#### High
- **S3-H1. `concealed_name` breaks NPC targeting (`Resolver`, `OrderHandler`) and leaks true `ATTR_NAME` in `ActionDispatcher` disambiguation**
  - **Location:** [engine/resolver.py](../../engine/resolver.py#L148-L255), [engine/handlers/orders.py](../../engine/handlers/orders.py#L84-L128), [engine/action_dispatcher.py](../../engine/action_dispatcher.py#L105-L114)
  - **Impact:** `ExplorationHandler` and `GameState.build_affordances` display `AISystem.get_display_name(npc)` (emitting chips like `look <concealed_name>`), yet `Resolver.resolve_target`, `Resolver.find_mentioned_npc`, and `OrderHandler._find_npc_globally` only match `npc[ATTR_NAME]`, `id`, and `aliases`—causing commands and clickable chips for disguised/concealed NPCs to fail while guessing their real name succeeds and disambiguation prints `m[ATTR_NAME]`. *(See **S6-H2** for the corresponding LLM prompt leak.)*
  - **Fix:** Match against `game.ai.get_display_name(cand)` in `Resolver` and `OrderHandler`, suppress raw `ATTR_NAME` matching while an active `concealed_name` override hides identity, and display `get_display_name` in `_set_disambiguation`.
- **S3-H2. `use <item> mit <target>` bypasses private-room / owner / witness tampering detection**
  - **Location:** [engine/handlers/mechanics.py](../../engine/handlers/mechanics.py#L209-L246), [engine/systems/crafting.py](../../engine/systems/crafting.py#L43-L97)
  - **Impact:** `MechanicsHandler.use` without a separator calls `CommonHandler.check_observed_action(game, target, "use")`, but `use X mit Y` delegates straight to `game.perform_combine(...)`, skipping private-room owner/witness confrontation, relationship penalties, and suspicion clocks.
  - **Fix:** Enforce `CommonHandler.check_observed_action(game, entity, "use")` on involved target entities inside `CraftingSystem.perform_combine` / `perform_between` (or `MechanicsHandler.use` before executing matched recipes).
- **S3-H3. `Resolver.find_mentioned_npc` drops ambiguity, prioritizes inactive NPCs over active ones, and ignores darkness**
  - **Location:** [engine/resolver.py](../../engine/resolver.py#L220-L256), [engine/handlers/dialogue.py](../../engine/handlers/dialogue.py#L20-L45)
  - **Impact:** `find_mentioned_npc` returns on the first match without raising `AmbiguityError`, does not prefer `CommonHandler.is_npc_active` NPCs over dead/incapacitated ones (and includes `LOC_VOID` remote NPCs), and skips darkness checks that `talk` without arguments enforces.
  - **Fix:** Collect all matches and raise `AmbiguityError` when multiple active matches exist, prioritize active NPCs over inactive ones while excluding `LOC_VOID`, and enforce consistent darkness handling for non-`remote_comms` NPCs.
- **S3-H4. `ActionDispatcher._handle_disambiguation` corrupts reconstructed arguments when handlers pre-clean stopwords or share tokens**
  - **Location:** [engine/action_dispatcher.py](../../engine/action_dispatcher.py#L343-L370), [engine/handlers/exploration.py](../../engine/handlers/exploration.py#L227-L449), [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L113-L277), [engine/handlers/mechanics.py](../../engine/handlers/mechanics.py#L411-L1079)
  - **Impact:** Handlers that strip stopwords via `Resolver.clean_args(...)` before calling `resolve_target` produce shorter `AmbiguityError.query_words` than `disambiguation["full_args"]`, leaving dangling words after slice replacement (`new_args[idx : idx + len(ambiguous_part)]`). Also, matching only the first occurrence of `ambiguous_part[0]` replaces `item1` instead of `item2` when both share a prefix (e.g., `put rote kugel in rote kiste`).
  - **Fix:** Pass raw `args` to `Resolver.resolve_target` (or track token spans / preposition offsets when recording disambiguation).

#### Medium
- **S3-M1. Multi-channel portal vs door parity gaps in `ConnectionSystem` and `MechanicsHandler.pass_through`**
  - **Location:** [engine/systems/connections.py](../../engine/systems/connections.py#L159-L353), [engine/handlers/mechanics.py](../../engine/handlers/mechanics.py#L159-L194)
  - **Impact:** `pass_through` uses `get_portal_connection` on a single door instead of aggregating all `get_exit_doors` (bypassing secondary closed/weight-limited doors on the same exit), misses `PASS_CLOSED` on closed `linked_exit` doors without explicit `pass_items: True`, and skips `invalidate_container_weight` on the old container. In `ConnectionSystem`, `get_portal_connection` sets `clear_sight = is_see_through` even when `sight == "peek"`, ignores `acoustic_open`/`acoustic_closed` on `linked_exit` doors, and `get_connections_from` checks `elif any(mode == "full")` before `"spill"`.
  - **Fix:** Aggregate multi-door `RoomConnection` properties in `pass_through`, call `invalidate_container_weight`, and align `clear_sight`/`light_mode`/acoustic attributes between `get_portal_connection` and `get_connections_from`.
- **S3-M2. Inconsistent `is_open` default (`True` vs `False`) for `TYPE_CONTAINER`**
  - **Location:** [engine/access.py](../../engine/access.py#L36), [engine/resolver.py](../../engine/resolver.py#L93), [engine/handlers/common.py](../../engine/handlers/common.py#L37-L50), [engine/handlers/mechanics.py](../../engine/handlers/mechanics.py#L61) ([`open`](../../engine/handlers/mechanics.py#L566), [`close`](../../engine/handlers/mechanics.py#L635)), [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L604)
  - **Impact:** Containers omitting `is_open` default to open in `access`/`Resolver`/`look` (`take` works), but default to closed in `put`, `open`, `close`, `_capture_floating_liquid`, and `should_hide_closed_container_state`.
  - **Fix:** Use a single `CommonHandler.is_open_container` helper everywhere for `TYPE_CONTAINER`.
- **S3-M3. `ExplorationHandler.look` leaks non-glowing items in dark open containers; `peek` and `read` bypass `hidden_in`**
  - **Location:** [engine/handlers/exploration.py](../../engine/handlers/exploration.py#L198-L202), [engine/handlers/exploration.py](../../engine/handlers/exploration.py#L284-L286), [engine/handlers/exploration.py](../../engine/handlers/exploration.py#L341-L462), [engine/handlers/common.py](../../engine/handlers/common.py#L618-L635)
  - **Impact:** Examining a `visible_in_dark` open container/surface in pitch darkness lists non-glowing contents via `format_contents_recursive`; `peek` and `read` work while hidden inside a closed container; `read` checks raw `visible_in_dark` instead of `is_object_visible_in_dark`; and `look` skips `should_hide_closed_container_state` on `linked_exit`/`openable` objects.
  - **Fix:** Filter `format_contents_recursive` by darkness visibility, block `peek` and non-held `read` when `game.hidden_in` is set, and check `should_hide_closed_container_state` on openable portals/doors.
- **S3-M4. Container-weight invalidation missing in `drop`/`give`, `take` retains stale `level`, and `TYPE_SURFACE` take skips child checks**
  - **Location:** [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L254-L290), [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L376-L426), [engine/handlers/mechanics.py](../../engine/handlers/mechanics.py#L1122-L1168)
  - **Impact:** Removing/consuming items from inside a weighed inventory container in `drop`/`give` (and `CraftingSystem._try_craft` -> `S5-M1`) leaves stale `item_meta["weighed_exact_kg"]` caches; taking a container from `level: 2` leaves `target["level"] = 2`, causing `_break_object` in inventory to drop contents at unreachable `level: 2`; taking a movable `TYPE_SURFACE` pulls all children into inventory without checking `movable: False`, `MATTER_LIQUID`, or `check_observed_action`.
  - **Fix:** Call `invalidate_container_weight(old_loc)` on `drop`/`give`, reset `target["level"] = 0` on `take`, and validate children when taking movable surfaces.
- **S3-M5. `DialogueHandler.step` punctuation, `"gib"`/`"zeige"` interception in freeform, and order delegation bugs**
  - **Location:** [engine/handlers/dialogue.py](../../engine/handlers/dialogue.py#L165-L202), [engine/handlers/dialogue.py](../../engine/handlers/dialogue.py#L307-L320)
  - **Impact:** Trailing punctuation breaks `exit_words` (`"bye!"`), `show_notes` (`"notizen?"`), and numeric choices (`"1."`); `"gib"`/`"zeige"` prefixes hijack conversational phrases like `"gib mir einen tipp"` before topic routing; order delegation checks `npc["orders"].get("enabled")` (missing condition-enabled orders), passes `[npc[ATTR_NAME]]` instead of `[npc["id"]]`, and runs after `route_topic_via_llm`.
  - **Fix:** Strip trailing punctuation for control/index checks, delegate orders using `[npc["id"]]` and `OrderHandler.is_npc_obedient` before LLM routing, and avoid intercepting non-item `"gib"`/`"zeige"` queries.
- **S3-M6. `RuleBasedParser` vs `SpacyParser` parity gaps, `_handle_pending` swallowing commands, and `OrderHandler` multi-word gap**
  - **Location:** [engine/parser/rule_based.py](../../engine/parser/rule_based.py#L19-L73), [engine/parser/spacy_parser.py](../../engine/parser/spacy_parser.py#L118-L347), [engine/action_dispatcher.py](../../engine/action_dispatcher.py#L166-L209), [engine/handlers/orders.py](../../engine/handlers/orders.py#L173-L183), [engine/handlers/orders.py](../../engine/handlers/orders.py#L254-L270)
  - **Impact:** `RuleBasedParser` rejects `"nach norden"`, while `SpacyParser` leaves German 2nd-person pronouns/auxiliaries (`"du"`, `"kannst"`, `"dir"`) in `args` and re-attempts `spacy.load("de_core_news_md")` per instance if missing; `_handle_pending` treats `look`/`help`/`save` as `item2` for `perform_combine`; `OrderHandler.extract_addressed_order` without punctuation fails on multi-word NPC names and `_resolve_room_target` allows 1–2 char substring matches.
  - **Fix:** Align direction/filler rules across parsers, negative-cache missing spaCy models, let meta/cancel commands escape `pending_interaction`, and require `len >= 3` substrings + multi-token NPC prefix matching in `OrderHandler`.

#### Low
- **S3-L1. Minor handler edge cases and tick inconsistencies**
  - **Location:** [engine/handlers/mechanics.py](../../engine/handlers/mechanics.py#L47-L54) ([L270–L273](../../engine/handlers/mechanics.py#L270-L273), [L551–L590](../../engine/handlers/mechanics.py#L551-L590)), [engine/handlers/exploration.py](../../engine/handlers/exploration.py#L516-L767), [engine/handlers/movement.py](../../engine/handlers/movement.py#L161-L168) ([L397–L413](../../engine/handlers/movement.py#L397-L413)), [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L581-L587), [engine/handlers/system.py](../../engine/handlers/system.py#L229-L242) ([L346](../../engine/handlers/system.py#L346))
  - **Impact:** `MechanicsHandler.use` advances `tick(1)` on `USE_NOTHING_HAPPENS`; `listen` advances `tick(1)` inconsistently across branches; `put` and `_capture_floating_liquid` silently return on empty item/container args; leaving `hidden_in` omits `visible_exits`; `_climb_target` skips darkness/door checks; `open` skips `jammed: True`; `map` shows dark-visited room exits; `notes` checks `location == "inventory"` instead of `is_held_by_player`.
  - **Fix:** Normalize tick rules, log explicit error hints on empty args, check `jammed` in `open`, and align `hidden_in`/darkness/held checks.

#### Strengths (Step 3 & Step 4)
- Cycle-safe container reachability, scale ancestors, and BFS light propagation across `access.py`, `connections.py`, `common.py`, and `resolver.py`.
- `SystemHandler._save_filename` (`#L64-L82`) strictly blocks `../` path traversal and Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM*`, `LPT*`), and `SystemHandler.save` writes atomically via `NamedTemporaryFile` + `os.replace`.
- `ActionDispatcher.LOCK_FREE_HANDLERS` (`#L24-L30`) ensures `GameState.lock` is never held across LLM dialogue or disambiguation re-dispatch, and `SpacyParser._NLP_CACHE` caches loaded `de_core_news_md` pipelines across instances.

---

### Step 5: Deterministic Simulation Systems & Static Analysis

#### High
- **S5-H1. Manager initialization order crash when `auto_start` narrative trees touch `clocks` or `passive_effects`**
  - **Location:** [engine/game_state.py](../../engine/game_state.py#L144-L154), [engine/systems/narrative_tree.py](../../engine/systems/narrative_tree.py#L92-L130)
  - **Impact:** `GameState.__init__` executes `self.trees.load_definitions(...)` (which immediately starts `auto_start: True` trees and runs `start_node.on_enter`) *before* `self.clocks` and `self.passive_effects` are instantiated. Any `on_enter` payload referencing `clock_*` or `has_trait` crashes `GameState.__init__` with `AttributeError`.
  - **Fix:** Instantiate and load `self.clocks` and `self.passive_effects` before `self.trees.load_definitions(...)` (or defer `auto_start` entry execution until all managers exist).
- **S5-H2. `ClockManager` threshold re-entrancy overwrite, same-`at` suppression, retroactive firing, and missing `game_over` short-circuit**
  - **Location:** [engine/systems/clocks.py](../../engine/systems/clocks.py#L69-L214)
  - **Impact:** `_run_thresholds_and_completion` snapshots `fired = list(state.get("fired_thresholds", []))` before running `effects.process(effects)` (`#L81,L102`), so re-entrant `clock_tick`/`clock_set(..., reset_thresholds=True)` edits are overwritten by the outer loop; duplicate `on_threshold` entries sharing the same `at` value suppress the second entry; `once=True` checks `not already_fired` instead of crossing (`old_val < at_val <= new_val`), firing past thresholds when `initial > at`; and `on_time_elapsed`/`on_noise`/`on_witness` keep ticking after `game_over` or `pending_chapter_load`.
  - **Fix:** Mutate `state["fired_thresholds"]` directly (or abort the loop if state mutated/reset), track `(at_val, idx)` or mark `at_val` after processing all co-located thresholds, require crossing for `once=True`, and break on `self.game.game_over or self.game.pending_chapter_load`.
- **S5-H3. Stuck NPC recovery gaps and stale path retention in `AISystem`**
  - **Location:** [engine/systems/ai.py](../../engine/systems/ai.py#L104-L120), [engine/systems/ai.py](../../engine/systems/ai.py#L268-L287), [engine/systems/ai.py](../../engine/systems/ai.py#L352-L407), [engine/systems/ai.py](../../engine/systems/ai.py#L555-L575)
  - **Impact:** `_act_patrol` stalls permanently on an unreachable waypoint because `waypoint_index` only increments on arrival; `_apply_active_override` and `_apply_mandatory_schedule` leave stale `npc["path"]`/`target_location` active when `move_npc` returns `False`; `_finalize_or_hold_active_order` turns a mid-route blocked `move`/`goto` order into `stay` in an intermediate room; and `process_all_npcs` lacks a `game_over`/`pending_chapter_load` break guard.
  - **Fix:** Advance `waypoint_index` across reachable waypoints in `_act_patrol`, clear stale paths on failed override/mandatory moves (plus add reachable-room fallback to `_apply_mandatory_schedule`), only finalize `move`/`goto` into `stay` upon reaching `target`, and break `process_all_npcs` on `game_over` / `pending_chapter_load`.

#### Medium
- **S5-M1. `CraftingSystem._try_craft` partial-failure lack of rollback, stale container weights, and interaction matching gaps**
  - **Location:** [engine/systems/crafting.py](../../engine/systems/crafting.py#L110-L121), [engine/systems/crafting.py](../../engine/systems/crafting.py#L221-L287)
  - **Impact:** Ingredients are consumed and `result_obj` moved to `LOC_INVENTORY` before `effects.process` runs (so an `EffectProcessingError` leaves partial mutations); `invalidate_container_weight` is never called when consuming ingredients inside weighed containers; `required_count <= 0` non-resource stacks can be moved to `LOC_VOID`; `record_item_used` can pick a broken tool; and `_matches_interaction` does not verify every interacting entity matched `requested`.
  - **Fix:** Snapshot/rollback or validate effects before committing ingredient consumption, call `invalidate_container_weight`, guard `remaining <= 0`, skip broken tools in `record_item_used`, and verify bidirectional entity matching.
- **S5-M2. `EffectProcessor` lacks batch atomicity, `spawn_item` location validation, container invalidation, and `stability <= 0` halt**
  - **Location:** [engine/systems/effect_processor.py](../../engine/systems/effect_processor.py#L24-L34), [engine/systems/effect_processor.py](../../engine/systems/effect_processor.py#L211-L270), [engine/systems/effect_processor.py](../../engine/systems/effect_processor.py#L422-L448)
  - **Impact:** `process()` mutates sequentially with no rollback on mid-batch errors; `spawn_item`/`receive_item` accept nonexistent room/object locations and skip `invalidate_container_weight(prev_loc)`; `damage_stability` lets subsequent effects run after `stability <= 0`; and `clock_tick`/`clock_set` raise raw `TypeError`/`ValueError` instead of `EffectProcessingError`.
  - **Fix:** Validate `spawn_item` target locations, invalidate `prev_loc` container weights, short-circuit remaining effects on `stability <= 0`, and wrap clock integer casts in `EffectProcessingError`.
- **S5-M3. `EventManager` sound-source trigger filtering, `tolerance == 0` equality bug, unguarded casts, and payload omissions**
  - **Location:** [engine/systems/event_manager.py](../../engine/systems/event_manager.py#L69-L79), [engine/systems/event_manager.py](../../engine/systems/event_manager.py#L194-L230), [engine/systems/event_manager.py](../../engine/systems/event_manager.py#L440-L496), [engine/systems/event_manager.py](../../engine/systems/event_manager.py#L517-L563)
  - **Impact:** `get_active_sound_sources()` includes untriggered `manual`/`location` events lacking extra conditions; `_compare_numeric` uses `< tolerance` for `"=="`, failing whenever `tolerance == 0`; `float(...)` casts on `value`/`amount`/`ratio` lack `try/except`; and `emit_narrative_payload` ignores singular `"effect"` and `"quest"` aliases.
  - **Fix:** Filter `manual`/`location` triggers properly in `get_active_sound_sources`, use `<= tolerance` for `"=="`, guard numeric casts, and support `"effect"`/`"quest"` in `emit_narrative_payload`.
- **S5-M4. Terminal `narrative_tree` node `on_enter` runs before `status="completed"` and `outcome` are set**
  - **Location:** [engine/systems/narrative_tree.py](../../engine/systems/narrative_tree.py#L114-L130)
  - **Impact:** `tree_state` conditions evaluated during a terminal node's `on_enter` still see `status == "active"` and `outcome == None`.
  - **Fix:** Set terminal `status = "completed"` and `outcome` prior to running `emit_narrative_payload(on_enter)`.
- **S5-M5. `AcousticsSystem._neighbors` lets portal/acoustic overrides reduce open-air transmission**
  - **Location:** [engine/systems/acoustics.py](../../engine/systems/acoustics.py#L72-L92), [engine/systems/acoustics.py](../../engine/systems/acoustics.py#L144-L185)
  - **Impact:** A closed window (`0.1`) or acoustic edge between rooms that also share a bare open exit (`0.8`) overwrites `0.8` with `0.1` instead of taking `max(cur_tx, tx)`. Additionally, `get_audibility_through_neighbor` returns values `< 0.01`.
  - **Fix:** Keep `max(cur_tx, tx)` when merging parallel edges and enforce the `>= 0.01` audibility floor consistently.
- **S5-M6. `analysis.py` omits `clocks`/`passive_effects` from walkers and misreports `auto_start`/schedule metadata**
  - **Location:** [engine/analysis.py](../../engine/analysis.py#L23-L73), [engine/analysis.py](../../engine/analysis.py#L272-L630), [engine/analysis.py](../../engine/analysis.py#L1119), [engine/analysis.py](../../engine/analysis.py#L1220)
  - **Impact:** Static validators omit `clocks` and `passive_effects` when scanning for `load_chapter`/`quest_state`/`tree_state`/`learn`/`spawn_item`; `generate_future_matrix` relies on `clone()` (advancing source RNG, see **S2-H3**) and does `event["id"]` without fallback; `build_world_inspection` defaults `auto_start` to `False` (runtime defaults to `True`) and fabricates `raw_s + 60` for open-ended schedules.
  - **Fix:** Include `"clocks"` and `"passive_effects"` in `analysis.py` walkers, preserve RNG state across `generate_future_matrix`, and align `build_world_inspection` metadata defaults with runtime.

#### Low
- **S5-L1. Minor `AISystem` consistency gaps for `can_open_doors` and `connects_to` portals**
  - **Location:** [engine/systems/ai.py](../../engine/systems/ai.py#L473-L479), [engine/systems/ai.py](../../engine/systems/ai.py#L878-L883)
  - **Impact:** `_cond_player_near` passes `can_open_unlocked_doors=False` even when `npc["can_open_doors"]` is `True`; `_get_exit_direction` omits `connects_to` portal directions.
  - **Fix:** Forward `npc.get("can_open_doors", False)` in `_cond_player_near` and check `connections.get_connections_from` in `_get_exit_direction`.
- **S5-L2. `PassiveEffectSystem` `_evaluating` limitation and implicit `get_disguise()` ordering**
  - **Location:** [engine/systems/passive_effects.py](../../engine/systems/passive_effects.py#L22-L41), [engine/systems/passive_effects.py](../../engine/systems/passive_effects.py#L89-L94)
  - **Impact:** Cycle guard `_evaluating` silently forces nested `has_trait` inside `passive_effects` to `False`, and `get_disguise()` uses last-wins dictionary iteration order.
  - **Fix:** Document non-chaining `has_trait` semantics (or resolve via topological pass) and sort/prioritize multiple active disguises deterministically.

#### Strengths (Step 5)
- Hard recursion and cascade caps (`EventManager.MAX_TRIGGER_DEPTH = 16`, `NarrativeTreeManager.MAX_PASSES = 8`, `ClockManager.MAX_RECURSION_DEPTH = 8`, `PassiveEffectSystem._evaluating`), plus `game_over` / `pending_chapter_load` short-circuits in `EventManager`, `EffectProcessor`, and `NarrativeTreeManager`.
- Strict simulation RNG isolation via `self.game.rng` (`utils/rng.py`), exact multi-minute toggle probability math in `object_behavior.py`, and pre-bonus `transmission <= 0.01` soundproof barrier protection in `AcousticsSystem`.
- Coordinated 1-turn door-handle and footsteps approach warnings in `AISystem`, non-overlapping `RelationshipManager` bounds/attitudes, and `CraftingSystem` multi-stack resource reservation without double-counting.

---

### Step 6: LLM Integration, Grounding & Dynamic Dialogue

#### High
- **S6-H1. Post-LLM TOCTOU race in `print_dialogue`, `InventoryHandler.give`, and `InventoryHandler.show`**
  - **Location:** [engine/systems/dialogue_system.py](../../engine/systems/dialogue_system.py#L568-L619), [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L459-L468), [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L572-L582)
  - **Impact:** After releasing `game.lock` for `LLMBridge.call()`, `print_dialogue` re-acquires `game.lock` and mutates `self.last_route_info` and `self.game.log` without verifying `self.game.dialogue_active and self.game.dialogue_partner is npc and not self.game.game_over`. Likewise, `InventoryHandler.give` and `InventoryHandler.show` re-acquire `game.lock` after `print_dialogue` and run `effects.process(...)` and `tick(1)` unconditionally, risking stale mutations if a load/end-dialogue/chapter switch occurred mid-request.
  - **Fix:** Re-check `dialogue_active`, `dialogue_partner is npc`, `not game_over`, and a monotonic dialogue session counter under `game.lock` before applying post-LLM mutations.
- **S6-H2. `concealed_name` identity & description leak in `llm_grounding.py` and `relationships.py`**
  - **Location:** [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L139-L154), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L273-L285), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L329-L338), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L428), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L543); [engine/systems/relationships.py](../../engine/systems/relationships.py#L321-L327)
  - **Impact:** `llm_grounding.py` and `RelationshipManager._actor_label` read raw `other[ATTR_NAME]` (and `other["desc"]`) instead of `game.ai.get_display_name(other)`, exposing a disguised/concealed NPC's true name and appearance inside `WORLD FACTS` when another NPC discusses the room, portal view, or relationships.
  - **Fix:** Use `game.ai.get_display_name(other)` in both `llm_grounding.py` and `relationships.py`, and suppress `other["desc"]` when `display_name != other[ATTR_NAME]`.
- **S6-H3. Missing URL/SSRF & redirect validation, arbitrary `api_key_env` resolution, and unredacted URLs in `LLMBridge` logs**
  - **Location:** [engine/llm_bridge.py](../../engine/llm_bridge.py#L56-L117), [engine/llm_bridge.py](../../engine/llm_bridge.py#L165-L225), [engine/llm_bridge.py](../../engine/llm_bridge.py#L318-L385)
  - **Impact:** `resolve_providers` and `list_available_models` accept arbitrary URL schemes/hosts, allow HTTP redirects (`requests.post`/`get`), resolve any arbitrary environment variable named in `entry["api_key_env"]`, and log raw `url` / `requests` exception strings (which can leak URL credentials or `?key=...` query tokens).
  - **Fix:** Restrict provider URLs to `http`/`https`, pass `allow_redirects=False`, restrict `api_key_env` to an allowlisted prefix (e.g., `NARRATRIX_LLM_*`, `OPENAI_API_KEY`), and strip URL userinfo/query strings before logging.

#### Medium
- **S6-M1. Control-token injection not stripped from active-turn `player_text`**
  - **Location:** [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L106-L108), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L474), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L551)
  - **Impact:** Unlike `_conversation_history` (which strips `<start_of_turn>`/`<|...|>`), `_clip()` passes raw chat-template delimiters from the current turn's `player_text` straight into `user_msg`.
  - **Fix:** Strip control tokens and `<think>` tags inside `_clip` / prompt builders before inserting `player_text`.
- **S6-M2. Dark-room disguise, `remote_comms` hiding bypass, and `remote_comms` in `local_npcs` leaks in `build_world_context`**
  - **Location:** [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L273-L301), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L388-L392)
  - **Impact:** Visual `Disguised as:` traits emit in pitch-dark rooms; `player_hidden = bool(game.hidden_in) and not is_remote` leaks `player_items` and `passive_effects` during `remote_comms` calls while hiding inside a closed container; and `local_npcs` does not filter out `remote_comms` NPCs.
  - **Fix:** Suppress visual disguise in dark rooms, respect `game.hidden_in` for `player_items`/physical traits, and exclude `remote_comms: True` NPCs from `local_npcs`.
- **S6-M3. `preserves_core_facts` misses hyphenated ranges, digit-hyphen-letter codes, and hallucinated extra numbers**
  - **Location:** [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L48-L49), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L90-L103), [engine/systems/llm_grounding.py](../../engine/systems/llm_grounding.py#L529-L535)
  - **Impact:** `_NUMERIC_TOKEN` skips the second bound in `"10-12"`, `_ALNUM_CODE_TOKEN` skips `"4-B"` / `"A-12B"`, and lower-bound multiset matching allows rephrases to invent extra numbers when `core_tokens` is empty or matched.
  - **Fix:** Tokenize range bounds and digit-hyphen-alnum codes accurately, and reject ungrounded numeric/code tokens absent from `core_tokens` + `known_facts`.
- **S6-M4. Topic router lacks multi-provider `response_filter` & `<think>` stripping; unsynchronized `record_route` / `end_dialogue`**
  - **Location:** [engine/systems/dialogue_system.py](../../engine/systems/dialogue_system.py#L40-L81), [engine/systems/dialogue_system.py](../../engine/systems/dialogue_system.py#L359-L376), [engine/systems/dialogue_system.py](../../engine/systems/dialogue_system.py#L428-L447), [engine/handlers/dialogue.py](../../engine/handlers/dialogue.py#L273-L331)
  - **Impact:** `route_topic_via_llm` omits a `response_filter` for multi-provider fallback; `_parse_routed_topic` fails if `<think>...</think>` precedes the topic ID; `record_route`, `end_dialogue`, and `DialogueHandler.step`'s order extraction mutate/read dialogue state outside `game.lock`.
  - **Fix:** Pass `response_filter` in `route_topic_via_llm`, strip `_THINK_BLOCK` in `_parse_routed_topic`, and wrap `record_route`/`end_dialogue`/order lookup in `with self.game.lock:`.

#### Low
- **S6-L1. Minor LLM/dialogue edge cases**
  - **Location:** [engine/llm_bridge.py](../../engine/llm_bridge.py#L207), [engine/systems/dialogue_system.py](../../engine/systems/dialogue_system.py#L333-L349), [engine/handlers/dialogue.py](../../engine/handlers/dialogue.py#L130) ([L332](../../engine/handlers/dialogue.py#L332)), [engine/handlers/inventory.py](../../engine/handlers/inventory.py#L445)
  - **Impact:** `.strip('"')` mangles replies containing two separate quoted sentences; `hidden: True` topics without `effects` or `llm_secret: True` still enter `known_facts`; `known_facts[:12]` can drop `default`; `handle_fallback` receives lowercased input; `InventoryHandler.give` clears `_conversation_history` even mid-dialogue.
  - **Fix:** Restrict quote stripping to matched outer quotes (`_strip_matching_quotes`), exclude unrevealed `hidden: True` topics unless discovered/visible, preserve original casing in `handle_fallback`, and mirror `show`'s `not was_dialogue_active` guard in `give`.

#### Strengths (Step 6)
- Lock-free `LLMBridge.call()` execution across `ActionDispatcher`, `DialogueHandler`, and `DialogueSystem`.
- Thread-safe `_cooldown_lock` synchronizing 30s unreachable cooldowns and `reasoning_effort` 400/422 fallback caching without blocking HTTP calls.
- Strong anti-spoiler filtering (`game.knowledge` and `clocks` excluded, unmet conditions and `_entry_has_untriggered_effects` masked, `hidden: True` keys guarded in `DialogueHandler.step`), strict `user`/`assistant` alternation, and clean history resets on load/chapter transitions.

---

### Step 7: Presentation Layer, Headless Bridge, Web/Inspector Frontends & Tooling

#### High
- **S7-H1. Cross-Site WebSocket Hijacking (CSWSH) & missing `Origin` validation on state-changing bridge endpoints**
  - **Location:** [tools/web_bridge.py](../../tools/web_bridge.py#L274-L299), [tools/web_bridge.py](../../tools/web_bridge.py#L462-L598)
  - **Impact:** `_handle_websocket` upgrades any client without checking `Origin` or `Host`, while `GET /api/sessions` enumerates active session IDs. Any malicious webpage opened locally can connect to `ws://127.0.0.1:8765/ws/<session_id>`, read full snapshots, and execute commands, saves, or restarts.
  - **Fix:** Enforce same-origin `Origin` validation (matching `Host` or explicit `cors_origin`) on WebSocket upgrades and state-mutating `POST`/`DELETE` requests, and consider per-session tokens.
- **S7-H2. Arbitrary Python module import / JSON probe via unvalidated `chapter`/`module` parameter in Web Bridge & World Inspector**
  - **Location:** [tools/web_bridge.py](../../tools/web_bridge.py#L501-L526), [tools/world_inspector.py](../../tools/world_inspector.py#L53-L62), [tools/world_inspector.py](../../tools/world_inspector.py#L260-L284), [engine/story_loader.py](../../engine/story_loader.py#L155-L174)
  - **Impact:** Both `POST /api/sessions` and `GET /api/inspect?chapter=...` / `/api/watch?chapter=...` pass untrusted user strings directly to `StoryLoader.load_chapter`, which calls `open()` on `.json` paths or `importlib.import_module`/`reload` on arbitrary dotted Python module paths on `sys.path`.
  - **Fix:** Restrict `chapter`/`module` HTTP/WS inputs to an allowlist of discovered module IDs and chapter sources from `StoryLoader.discover_modules()` (or paths confined inside `data/modules/`).
- **S7-H3. WebSocket stream desynchronization on `socket.timeout` and corrupted fragmentation when control frames interleave**
  - **Location:** [tools/web_bridge.py](../../tools/web_bridge.py#L67-L129), [tools/web_bridge.py](../../tools/web_bridge.py#L329-L335)
  - **Impact:** When `socket.timeout` fires mid-frame inside `_handle_websocket`, partial header/payload bytes already read are discarded and subsequent payload bytes are parsed as a new frame header. Moreover, if a control frame (`0x8`/`0x9`/`0xA`) arrives between `FIN=0` data fragments, `read_ws_frame` returns immediately and loses `assembled_chunks`/`assembled_opcode`, breaking the following continuation frame.
  - **Fix:** Wait for readability with `selectors`/`select` before reading a frame (retrying mid-frame reads until `stop_event`), and maintain fragmentation buffers outside control-frame returns.

#### Medium
- **S7-M1. Web client inventory row click and right-click handlers are dead (`row.name` vs `row.item`)**
  - **Location:** [tools/web_static/app.js](../../tools/web_static/app.js#L591-L611), [engine/game_state.py](../../engine/game_state.py#L641-L648)
  - **Impact:** `renderInventory` reads `row.name`, whereas `GameState.build_inventory_table` outputs `"id"` and `"item"`, leaving `rawName` empty so clicking or right-clicking inventory rows never dispatches `schaue` or inserts text.
  - **Fix:** Expose a clean target name in `InventoryTableRow` or derive it from `row.item`.
- **S7-M2. Unbounded WS action thread spawning & synchronous `_broadcast` inside `_cmd_lock`**
  - **Location:** [tools/web_bridge.py](../../tools/web_bridge.py#L376-L413), [engine/bridge.py](../../engine/bridge.py#L185-L233)
  - **Impact:** Every WebSocket message spawns an unbounded daemon thread, and `NarratrixSession.execute_command` calls `_broadcast` (`sock.sendall`) while holding `self._cmd_lock`, stalling the session if any WebSocket client socket blocks.
  - **Fix:** Queue WS actions per session through a single bounded worker, and move `_broadcast` outside `with self._cmd_lock:`.
- **S7-M3. `SessionManager.create_session` builds sessions outside `_lock` and orphans evicted/busy sessions**
  - **Location:** [engine/bridge.py](../../engine/bridge.py#L474-L511)
  - **Impact:** Expensive `NarratrixSession(...)` initialization happens before acquiring `_lock` (allowing transient spikes past `max_sessions`), and evicting the oldest session drops it without checking `busy` or closing attached WS listeners.
  - **Fix:** Reserve slots under `_lock`, prefer evicting idle sessions, and close/notify evicted listeners cleanly.
- **S7-M4. `main_gui.py --web --no-venv` fails because `tools/web_bridge.py` rejects `--no-venv`**
  - **Location:** [main_gui.py](../../main_gui.py#L27-L31), [tools/web_bridge.py](../../tools/web_bridge.py#L639-L717)
  - **Impact:** Passing `--no-venv` alongside `--web` (or via `launch.py --web --no-venv`) crashes `web_bridge.parse_args` with `unrecognized arguments: --no-venv`.
  - **Fix:** Strip `--no-venv` when forwarding in `main_gui.py` or accept `--no-venv` in `tools/web_bridge.py:parse_args`.
- **S7-M5. `validator.py` omits `SyntaxError`/`AttributeError`/`TypeError`/`DSLCompileError` catches and `--export-trees` ignores `--module`**
  - **Location:** [tools/validator.py](../../tools/validator.py#L34-L43), [tools/validator.py](../../tools/validator.py#L139-L143), [tools/validator.py](../../tools/validator.py#L198-L205)
  - **Impact:** Python syntax errors in chapter modules raise unhandled tracebacks instead of formatted `❌ DATENFEHLER` exits, and `--export-trees --module <id>` silently falls back to `DEFAULT_CHAPTER`.
  - **Fix:** Catch `(SyntaxError, AttributeError, TypeError, DSLCompileError)` in `validate_integrity`/`validate_module` and resolve `args.module` for `--export-trees`.
- **S7-M6. `cli_debug.py` emits plain text in `--jsonl` mode on missing `--script`, omits try/except on `pending_chapter`, and drops fields from `--diff`**
  - **Location:** [tools/cli_debug.py](../../tools/cli_debug.py#L122-L295), [tools/cli_debug.py](../../tools/cli_debug.py#L1052-L1079), [tools/cli_debug.py](../../tools/cli_debug.py#L1321-L1324)
  - **Impact:** Missing `--script` outputs unparseable non-JSON lines in `--jsonl` mode; invalid `next_chapter` targets crash outside `try/except`; and `compute_state_diff` ignores captured `stability`, `elevation`, NPC `alive`/`incapacitated`, `clocks`, and `relationships`.
  - **Fix:** Emit JSON error records in `--jsonl` mode, wrap `pending_chapter` loads in `try/except`, and diff all captured simulation fields.
- **S7-M7. Schema drift & crash bugs in `world_editor.py` and `sim_viewer.py`**
  - **Location:** [tools/world_editor.py](../../tools/world_editor.py#L136-L460), [tools/world_editor.py](../../tools/world_editor.py#L656-L657), [tools/sim_viewer.py](../../tools/sim_viewer.py#L34-L41), [tools/sim_viewer.py](../../tools/sim_viewer.py#L104-L215)
  - **Impact:** `world_editor._save_node_props` crashes with `KeyError` on archetype-inherited entities lacking `location` and omits all Narratrix 5/6 fields (`dark`, `connects_to`, `clocks`, `relationships`, `archetypes`, etc.); `sim_viewer` lacks diagonal `_DIR_OFFSETS`, portals, and `pygame.quit()` on load failure.
  - **Fix:** Use `.get("location")` in `_save_node_props`, add diagonals/`pygame.quit()` to `sim_viewer.py`, and modernize or deprecate `world_editor.py`.

#### Low
- **S7-L1. RFC 6455 compliance gaps in `tools/web_bridge.py`**
  - **Location:** [tools/web_bridge.py](../../tools/web_bridge.py#L67-L129), [tools/web_bridge.py](../../tools/web_bridge.py#L339-L348)
  - **Impact:** `read_ws_frame` accepts unmasked client frames and fragmented/oversized (>125 byte) control frames; `_handle_websocket` sends an empty Close payload rather than echoing the peer's 2-byte status code.
  - **Fix:** Reject unmasked client frames (`1002`), validate `fin and length <= 125` on control frames, and echo close codes.
- **S7-L2. `AssetLoader` lacks path-containment verification and `.webp` extension alignment**
  - **Location:** [engine/ui/assets.py](../../engine/ui/assets.py#L46-L62), [tools/validator.py](../../tools/validator.py#L76-L83)
  - **Impact:** `AssetLoader._find_image_path` does not check `is_relative_to(directory.resolve())` (guarded separately in `bridge.py`), and omits `.webp` despite `engine/bridge.py#L30` listing `.webp`.
  - **Fix:** Enforce `is_relative_to` in `AssetLoader._find_image_path` and align extension lists.
- **S7-L3. `playtest_runner.py` & `eval_llm_dialogue.py` exit-code and offline-LLM false-pass gaps**
  - **Location:** [tools/playtest_runner.py](../../tools/playtest_runner.py#L727-L781), [tools/eval_llm_dialogue.py](../../tools/eval_llm_dialogue.py#L605-L660), [tools/eval_llm_dialogue.py](../../tools/eval_llm_dialogue.py#L816-L852)
  - **Impact:** `playtest_runner.py` always returns exit `0` even when stuck on turn 0; `eval_llm_dialogue.run_redteam_eval` treats `LLMBridge.call() == None` (offline LLM) as `""` (`0` spoiler leaks).
  - **Fix:** Track `llm_error_count` separately in `run_redteam_eval` and support non-zero exit status on stuck/offline failures.
- **S7-L4. Minor UI lifecycle & parsing nits in `main_gui.py` and `world_editor.py`**
  - **Location:** [main_gui.py](../../main_gui.py#L345-L348), [main_gui.py](../../main_gui.py#L529-L558), [main_gui.py](../../main_gui.py#L2159-L2199), [tools/world_editor.py](../../tools/world_editor.py#L277-L299)
  - **Impact:** `submit_command` leaves `self.is_processing = True` if `thread.start()` raises; `load_selected_save` switches chapter before verifying `deserialize_state` succeeds; `VIDEORESIZE` drops `FULLSCREEN`; `world_editor` ID extraction splits on `"("`, breaking names with parentheses.
  - **Fix:** Reset `is_processing` in `try/except`, validate save metadata before replacing the active chapter, preserve fullscreen flags, and store raw IDs in editor widgets.

#### Strengths (Step 7)
- Thread-safe Pygame UI (`main_gui.py`) with `_session_id` / `_ollama_probe_id` cancellation tokens, snapshot-only rendering, wrap/image caches, and cross-platform clipboard (`clip`, `pbcopy`, `wl-copy`/`xclip`/`xsel` with `DEVNULL`).
- Strict parser-command-only affordance guardrail across Pygame and `tools/web_static/app.js`; zero `innerHTML` in `web_static/app.js` and `esc(...)` escaping in `inspector_static/app.js`; strict `.resolve().is_relative_to(...)` path confinement for static files and `NarratrixSession.resolve_asset_file`.
- Clean `launch.py` auto-`.venv` bootstrapper with SHA-256 stamp verification, loop guard (`NARRATRIX_IN_VENV`), and `--no-venv`/`NARRATRIX_NO_VENV` opt-out.

---

### Step 8: Content Modules, Documentation & Test Suite Quality

#### High
- **S8-H1. Maupiti `ep1_disappearance -> ep1b_bamboo_heist` episode transfer unlocks `roy_cabin_door`**
  - **Location:** [data/modules/maupiti/common/items.py](../../data/modules/maupiti/common/items.py#L548-L563), [data/modules/maupiti/chapters/ep1b_bamboo_heist/items.py](../../data/modules/maupiti/chapters/ep1b_bamboo_heist/items.py#L19-L40), [engine/game_state.py](../../engine/game_state.py#L194-L205), [engine/game_state.py](../../engine/game_state.py#L276-L289)
  - **Impact:** `maupiti/common/items.py` marks `roy_cabin_door` with `is_locked: False, persist_across_chapters: True`, while `ep1b_bamboo_heist/items.py` overrides it with `is_locked: True, key_id: "roy_drawer_key", persist_across_chapters: False`. Because `apply_transfer_state()` copies `persisted_objects` without checking `target_obj.get("persist_across_chapters") is False`, transferring from `ep1` to `ep1b` unlocks Roy's cabin door automatically and bypasses the key/porthole puzzle.
  - **Fix:** Skip `persisted_objects` restoration in `GameState.apply_transfer_state()` whenever `target_obj.get("persist_across_chapters") is False` (or not truthy).

#### Medium
- **S8-M1. 8 stale/orphan `knowledge_notes` keys in `maupiti/common/config.py`**
  - **Location:** [data/modules/maupiti/common/config.py](../../data/modules/maupiti/common/config.py#L42-L105)
  - **Impact:** Keys `ep1_clue_teacup`, `ep1_clue_bob_timeline`, `ep1_clue_bob_contradiction`, `ep1_clue_anita_visit`, `ep1_clue_wig`, `ep1_clue_burnt_wig`, `ep2_briefed`, and `ep2_code1_decoded` are never emitted by any `learn` effect in Maupiti (for example, `ep3_code1_decoded` is used instead of `ep2_code1_decoded`).
  - **Fix:** Remove obsolete keys and align `ep2_code1_decoded` / `ep3_code1_decoded`.
- **S8-M2. Maupiti cross-chapter `name`/`desc` drift on `code_sheet_1` and `pirates_book`**
  - **Location:** [data/modules/maupiti/chapters/ep1_disappearance/items.py](../../data/modules/maupiti/chapters/ep1_disappearance/items.py#L212-L235), [data/modules/maupiti/chapters/ep1b_bamboo_heist/items.py](../../data/modules/maupiti/chapters/ep1b_bamboo_heist/items.py#L163-L185), [data/modules/maupiti/chapters/ep2_night/items.py](../../data/modules/maupiti/chapters/ep2_night/items.py#L42-L81)
  - **Impact:** `apply_transfer_state()` preserves `name`/`desc` of carried items, so picking up `code_sheet_1` or `pirates_book` in `ep1` carries the older `ep1` wording into `ep2`/`ep3`.
  - **Fix:** Unify canonical `name`/`desc`/`read_text` across chapters or centralize base items in `maupiti/common/items.py`.
- **S8-M3. Directional `acoustics` asymmetries in `deep_zero/ep1_deep_zero` and `test_lab/sandbox`**
  - **Location:** [data/modules/deep_zero/chapters/ep1_deep_zero/rooms.py](../../data/modules/deep_zero/chapters/ep1_deep_zero/rooms.py#L19-L84), [data/modules/test_lab/chapters/sandbox/rooms.py](../../data/modules/test_lab/chapters/sandbox/rooms.py#L72-L108)
  - **Impact:** One-way `acoustics` declarations (e.g., `room_inner_greenhouse` -> `room_outer_waste` at `0.7` vs `room_outer_waste` `acoustics: {}`; `soundproof_office` `0.0` vs unmirrored `briefing_anteroom`/`central_hub`) cause asymmetric attenuation and direction labels depending on which room is source vs listener.
  - **Fix:** Mirror reciprocal `acoustics` entries on both sides of each room pair.
- **S8-M4. Documentation drift in `docs/module_authoring_guide.md`: `weather` list key and nonexistent `RoomData["states"]`**
  - **Location:** [docs/module_authoring_guide.md](../../docs/module_authoring_guide.md#L154), [docs/module_authoring_guide.md](../../docs/module_authoring_guide.md#L538), [engine/schema.py](../../engine/schema.py#L1049-L1063)
  - **Impact:** Guide documents `weather | value: str | list[str]` (runtime requires `values: list[str]`) and `RoomData` `state / states` (runtime only supports `room["state"]`).
  - **Fix:** Update both table rows in `docs/module_authoring_guide.md` to match `engine/schema.py`.
- **S8-M5. Thin test coverage on `web_bridge` malformed/fragmented WS frames, HTTP error paths, session eviction, and legacy tools**
  - **Location:** [tests/test_web_bridge.py](../../tests/test_web_bridge.py#L211-L392), [tests/test_engine_core.py](../../tests/test_engine_core.py#L1191-L1235)
  - **Impact:** Fragmented continuation frames, interleaved control frames, oversized WS payloads, invalid UTF-8/JSON WS frames, `POST /api/sessions/<id>/{save,load,restart}`, `SessionManager` eviction, and `world_editor`/`sim_viewer` error paths lack unit tests.
  - **Fix:** Add negative/fuzz tests in `tests/test_web_bridge.py` and extend `sim_viewer`/`world_editor` regression tests.
- **S8-M6. Test suite runtime hotspot: repeated `StoryLoader.load_chapter` calls inside test methods**
  - **Location:** [tests/test_module_maupiti.py](../../tests/test_module_maupiti.py#L69-L72), [tests/test_engine_core.py](../../tests/test_engine_core.py#L262-L267), [tests/test_module_deep_zero.py](../../tests/test_module_deep_zero.py#L70-L74)
  - **Impact:** Even with `setUpClass` caches present, individual test methods re-invoke `StoryLoader.load_chapter` dozens of times (`8.24s` in `test_module_maupiti.py`, `6.72s` in `test_engine_core.py`, `1.98s` in `test_module_deep_zero.py`).
  - **Fix:** Deep-copy the `setUpClass` cached chapter configs instead of re-loading/re-validating per test method.

#### Low
- **S8-L1. `deep_zero` chapters define `meta["name"]` instead of `meta["title"]`**
  - **Location:** [data/modules/deep_zero/chapters/ep0_arrival/config.py](../../data/modules/deep_zero/chapters/ep0_arrival/config.py#L10-L16), [engine/bridge.py](../../engine/bridge.py#L389-L390)
  - **Impact:** `NarratrixSession.get_payload()` reads `meta.get("title")`, falling back to `"deep_zero"` instead of the episode title.
  - **Fix:** Add `"title"` to `deep_zero` chapter `meta` dicts or fall back to `meta.get("name")` in `engine/bridge.py`.
- **S8-L2. Unused image assets in `deep_zero/assets/images/`**
  - **Location:** [data/modules/deep_zero/assets/images/face_val_pain.png](../../data/modules/deep_zero/assets/images/face_val_pain.png), [face_val_stern.png](../../data/modules/deep_zero/assets/images/face_val_stern.png), [scifi_medbay.png](../../data/modules/deep_zero/assets/images/scifi_medbay.png)
  - **Impact:** Three PNG assets are unreferenced by any room, variant, or NPC state across `ep0`–`ep3`.
  - **Fix:** Wire into `val` state/dialogue variants or prune unused assets.
- **S8-L3. Redundant `"event_rusty_core_takeover"` in `deep_zero/common/events.py`**
  - **Location:** [data/modules/deep_zero/common/events.py](../../data/modules/deep_zero/common/events.py#L64-L71)
  - **Impact:** Never triggered in `ep0`/`ep1` and unconditionally overridden in `ep2`/`ep3`.
  - **Fix:** Remove from `COMMON_EVENTS` or keep episode-local definitions only.
- **S8-L4. Minor documentation omissions in `docs/module_authoring_guide.md`**
  - **Location:** [docs/module_authoring_guide.md](../../docs/module_authoring_guide.md#L131-L845)
  - **Impact:** Omits `vocabulary`, `article_dat`, `floating`, `_editor`, `stability !=`, `tree_start`/`tree_cancel`/`tree_jump`, `item_meta`/`relationships`/`clocks` in `export_transfer_state`, and `tools.cli_debug`; lists `ObjectData["climb_targets"]` despite `MovementHandler` reading `room["climb_targets"]`.
  - **Fix:** Document all missing v6 fields/effects and remove/clarify object-level `climb_targets`.

#### Strengths (Step 8)
- Programmatic check confirms **0 missing assets** across all `3` modules / `9` chapters, **0 exit asymmetries**, **0 broken `connects_to` targets**, and **0 dead `hidden` topics**.
- Strong security and regression test suites for templates/DSL (`tests/test_text_templates.py`, `tests/test_narrative_dsl.py`), LLM grounding/red-teaming (`tests/test_dialogue_llm.py`, `tests/test_llm_eval_and_playtest.py`), CLI debugging (`tests/test_cli_debug.py`), and world inspection (`tests/test_world_inspector.py`).

---

## Part 4: Prioritized Remediation Roadmap (Wave 0 – Wave 3)

### Wave 0 — Immediate Security, Protocol & Crash Fixes
1. **Harden Web Bridge & World Inspector (`S7-H1`, `S7-H2`, `S7-H3`):** Enforce same-origin `Origin` checks on WS/POST/DELETE; whitelist `chapter`/`module` parameters against `StoryLoader.discover_modules()`; fix WS `socket.timeout` and interleaved control-frame fragmentation.
2. **Harden `LLMBridge` & Template/DSL Resource Bounds (`S6-H3`, `S2-H2`):** Enforce `http`/`https` URLs, `allow_redirects=False`, restricted `api_key_env`, and redacted URL logging; add expansion/output budgets and max nesting depth to `text_template.py` and `narrative_dsl.py`.
3. **Fix `GameState.__init__` Manager Order & `ep1b` Door Transfer (`S5-H1`, `S8-H1`):** Load `clocks` and `passive_effects` before `trees.load_definitions(...)`, and honor `persist_across_chapters: False` in `apply_transfer_state()`.

### Wave 1 — High-Impact Concurrency, Resolution & Simulation Correctness
1. **Fix `concealed_name` Parity & Anti-Spoiler Leaks (`S3-H1`, `S6-H2`):** Resolve and display `game.ai.get_display_name(npc)` consistently across `Resolver`, `OrderHandler`, `ActionDispatcher`, `llm_grounding.py`, and `relationships.py`.
2. **Fix Post-LLM TOCTOU & Clock/AI State Bugs (`S6-H1`, `S5-H2`, `S5-H3`):** Re-verify `dialogue_active`/`dialogue_partner` after `LLMBridge.call()`; fix `ClockManager` threshold re-entrancy/same-`at`/retroactive/`game_over` gaps; fix `AISystem` patrol/override/mandatory/order stuck states.
3. **Fix Core Loader, Clone, Affordance & Handler Bugs (`S2-H1`, `S2-H3`, `S2-H4`, `S3-H2`, `S3-H3`, `S3-H4`):** Reject intra-layer duplicate IDs in `StoryLoader`; preserve RNG and deep-copy `config` in `GameState.clone()`; add `"ausgang"` to default `"out"` vocabulary; enforce `check_observed_action` in `use X mit Y`; fix `find_mentioned_npc` ambiguity/active priority and `ActionDispatcher` disambiguation slicing.

### Wave 2 — Medium Architectural Parity, Bridge Performance & Authoring Drift
1. **Bridge & Tooling Reliability (`S7-M1`–`S7-M7`):** Fix `web_static/app.js` `row.item` click/right-click, move WS `_broadcast` outside `_cmd_lock` with bounded action queue, fix `SessionManager` reservation/eviction, accept `--no-venv` in `web_bridge`, expand `validator.py` catches + `--export-trees --module`, align `cli_debug.py` `--jsonl`/`--diff`, and repair `world_editor.py`/`sim_viewer.py` crashes.
2. **Simulation & Handler Consistency (`S5-M1`–`S5-M6`, `S3-M1`–`S3-M6`, `S6-M1`–`S6-M4`):** Add crafting/effect rollback & container-weight invalidation; align `is_open` defaults and `ConnectionSystem` door-vs-portal rules; strip control tokens from `player_text`; tighten `preserves_core_facts` and dark-room/`remote_comms` LLM boundaries; include `clocks`/`passive_effects` in `analysis.py`.
3. **Core Schema, Template, DSL & Content Cleanup (`S2-M1`–`S2-M7`, `S8-M1`–`S8-M6`, `S1-M1`–`S1-M3`):** Resolve `RoomData.passive_effects` and TypedDict/guide drift; fix `text_template.py` CRLF & `{...}` entity validation; clean Maupiti orphan `knowledge_notes` & item drift; mirror `acoustics`; install `ruff`/`mypy` and remove stale `data/` `__pycache__` clutter; expand `test_web_bridge.py` negative WS tests and reuse `setUpClass` caches.

### Wave 3 — Low Hygiene, Grammar & Minor Polish
1. **Clean Low-Priority Edges (`S1-L1`, `S2-L1`–`S2-L3`, `S3-L1`, `S5-L1`–`S5-L2`, `S6-L1`, `S7-L1`–`S7-L4`, `S8-L1`–`S8-L4`):** Tighten RFC 6455 masking/close codes, normalize `use`/`listen` ticks, prune unused `strings.py` keys and `deep_zero` assets, add `"title"` to `deep_zero` metadata, and update minor `module_authoring_guide.md` omissions.
