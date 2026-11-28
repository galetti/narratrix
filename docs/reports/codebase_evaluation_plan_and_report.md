# Narratrix 6.0 — Codebase Breakdown, Evaluation Plan & Audit Report

- **Date:** 2026-11-28
- **Repository / Commit:** `narratrix` (`neutron` @ `7156400`)
- **Runtime Audited:** Python `3.10.19` (`/home/thorsten/miniconda3/envs/narratrix/bin/python`)
- **Codebase Size:** `14,706` lines of Python across `engine/`, `data/`, `tools/`, `tests/`, `utils/`, and `main_gui.py`
- **Audit Mode:** Read-only full evaluation across all 8 steps (no application source code modified)

---

## Executive Summary

Narratrix 6.0 has a clean modular separation between authoritative simulation logic (`engine/`), declarative module content (`data/modules/`), optional NLP/LLM adapters, authoring tools (`tools/`), and headless-capable GUI/regression tests. All **63/63 unit tests** and **4/4 chapter validations** pass on the current commit.

However, a deep bottom-up evaluation reveals **6 Critical Blockers** and significant structural, security/concurrency, simulation-fidelity, tooling, and content bugs that are currently masked by optimistic test flows or default configuration:

### Baseline Gate Status

| Check / Gate | Command | Result | Notes |
| :--- | :--- | :---: | :--- |
| **Unit Test Suite** | `SDL_VIDEODRIVER=dummy python -m unittest discover -v tests` | **63 / 63 Passed** | Ran in `67.09s`; emits `pygame.pkgdata` `pkg_resources` deprecation warning. |
| **Module Integrity Validator** | `python -m tools.validator --all` | **4 / 4 Chapters Passed** | Validates `deep_zero` (`ep1`–`ep3`) and `test_lab` (`sandbox`), but omits `validate_quest_state_graph`. |
| **AST Code Hygiene (`engine/`)** | Custom AST scan + `test_codebase_hygiene_and_type_annotations` | **Passed (with gaps)** | `0` missing `from __future__` (non-`__init__`), `0` `print()` in `engine/`, `0` Python 3.11+ `typing` imports, `0` untyped funcs in `engine/`; non-docstring German strings remain in `engine/`. |
| **Static Linters (`ruff`, `mypy`)** | `which ruff mypy` | **Not Installed** | Configured in [pyproject.toml](../../pyproject.toml#L35-L47) (`py39`), missing from active conda env. |
| **Git Index & Workspace Hygiene** | `git ls-files` + directory scan | **Index Clean / Legacy Clutter** | Zero `.pyc`/`__pycache__` tracked in Git, but untracked stale `data/chapters/`, `data/common/`, `data/assets/images/` retain old `.pyc` files. |

### Deduplicated Severity Summary (114 Unique Findings)

Cross-cutting findings observed in multiple steps are assigned one primary home and cross-referenced in secondary steps so no defect is double-counted.

| Audit Scope | Blocker | High | Medium | Low | Total |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Step 1:** Automated Baseline, Environment & Code Hygiene | 0 | 0 | 3 | 2 | **5** |
| **Step 2:** Core Contracts, Configuration, Loader & World State | 0 | 5 | 5 | 2 | **12** |
| **Step 3 & 4:** Spatial Access, Resolver, Parsers, Dispatcher & Handlers | 3 | 8 | 8 | 3 | **22** |
| **Step 5:** Deterministic Simulation Systems & Static Analysis | 2 | 7 | 7 | 5 | **21** |
| **Step 6:** LLM Integration, Grounding & Dynamic Dialogue | 1 | 5 | 8 | 3 | **17** |
| **Step 7:** GUI Architecture, Theming, UI Helpers & Authoring Tools | 0 | 9 | 8 | 7 | **24** |
| **Step 8:** Content Modules & Test Suite Coverage | 0 | 7 | 4 | 2 | **13** |
| **Total Unique Findings** | **6** | **41** | **43** | **24** | **114** |

### Top 6 Critical Blockers

1. **B1 (`S6-B1` — UI Freeze / `RLock` Deadlock Across LLM Calls):** `ActionDispatcher.dispatch` and `DialogueHandler.step` hold `GameState.lock` (`RLock`) across `talk`/`give` → `DialogueSystem.print_dialogue` → blocking `LLMBridge.call()` (up to 30s+ per provider), freezing the Pygame main thread on `game.get_snapshot()`. ([dialogue_system.py](../../engine/systems/dialogue_system.py#L197-L276), [action_dispatcher.py](../../engine/action_dispatcher.py#L67-L84))
2. **B2 (`S3-B1` — Item Black-Hole via `put` on `TYPE_FIXTURE`):** `MechanicsHandler.put` allows putting items into/onto `TYPE_FIXTURE`, but `Resolver` and `ExplorationHandler.look` only traverse `TYPE_CONTAINER`/`TYPE_SURFACE`, permanently soft-locking items. ([mechanics.py](../../engine/handlers/mechanics.py#L56-L90), [resolver.py](../../engine/resolver.py#L67))
3. **B3 (`S3-B2` — Soundproof Door Bypass in `listen`):** `ExplorationHandler._volume_through_neighbor` skips the `transmission <= 0.01` guard before adding `tool_bonus`, letting players listen straight through sealed `0.0`-damping doors with an amplifying tool. ([exploration.py](../../engine/handlers/exploration.py#L192-L211))
4. **B4 (`S3-B3` — Unchecked `break_` Destroys NPCs/Locked Doors or Voids Them):** `MechanicsHandler.break_` defaults `damage=1 >= toughness=1`, allowing any item to break any NPC/door/fixture, and `separator == "in"` deletes targets (including locked doors and NPCs) to `LOC_VOID`. ([mechanics.py](../../engine/handlers/mechanics.py#L254-L313))
5. **B5 (`S5-B1` — Unbounded Recursive `trigger_event` Loop):** `EventManager.trigger_event_by_id` lacks active-event cycle detection and `last_triggered_at` guards, causing `RecursionError` on self-triggering or cyclic repeatable events. ([event_manager.py](../../engine/systems/event_manager.py#L39-L46), [effect_processor.py](../../engine/systems/effect_processor.py#L130-L136))
6. **B6 (`S5-B2` — Multi-Stack `resource_id` Crafting Broken):** `CraftingSystem._find_obj_or_npc_by_name` catches and suppresses `AmbiguityError`, failing multi-stack `resource_id` recipes with `CRAFT_NOT_FOUND` and disabling `benutze X mit Y` disambiguation. ([crafting.py](../../engine/systems/crafting.py#L38-L45), [crafting.py](../../engine/systems/crafting.py#L194-L200))

---

## Part 1: Logical Breakdown of the Codebase (9 Architectural Pieces)

| # | Architectural Piece | Approximate LOC | Files & Core Responsibilities |
| :-: | :--- | :---: | :--- |
| **1** | **Core Contracts, Configuration & World State** | `~1,805` | [constants.py](../../engine/constants.py) (46), [schema.py](../../engine/schema.py) (654), [strings.py](../../engine/strings.py) (349), [story_loader.py](../../engine/story_loader.py) (316), [game_state.py](../../engine/game_state.py) (440). Authoritative `TypedDict` schema & validator, centralized `Texts`, module/chapter loader, state container, `RLock`, save/load v2, episode transfer, `GameSnapshot` export. |
| **2** | **Spatial Rules, Reachability & Entity Resolution** | `~386` | [access.py](../../engine/access.py) (167), [resolver.py](../../engine/resolver.py) (219). Recursive container reachability (`_root_entity_and_location`), elevation checks, two-way `linked_exit` doors, fuzzy/alias object & NPC matching, ambiguity raising. |
| **3** | **Input Parsing & Command Dispatch** | `~531` | [rule_based.py](../../engine/parser/rule_based.py) (90), [spacy_parser.py](../../engine/parser/spacy_parser.py) (224), [action_dispatcher.py](../../engine/action_dispatcher.py) (217). Fallback & `de_core_news_md` German parsers, pending interaction / disambiguation state machines, verb normalization & routing. |
| **4** | **Action Handlers — Player Interaction Layer** | `~1,923` | [common.py](../../engine/handlers/common.py) (130), [exploration.py](../../engine/handlers/exploration.py) (418), [movement.py](../../engine/handlers/movement.py) (286), [inventory.py](../../engine/handlers/inventory.py) (343), [mechanics.py](../../engine/handlers/mechanics.py) (415), [dialogue.py](../../engine/handlers/dialogue.py) (87), [system.py](../../engine/handlers/system.py) (244). Verb execution, container physics, doors, crafting dispatch, dialogue steps, save/load/map/oracle. |
| **5** | **Deterministic Simulation Systems & Static Analysis** | `~1,680` | [event_manager.py](../../engine/systems/event_manager.py) (239), [effect_processor.py](../../engine/systems/effect_processor.py) (201), [quest_manager.py](../../engine/systems/quest_manager.py) (260), [crafting.py](../../engine/systems/crafting.py) (200), [acoustics.py](../../engine/systems/acoustics.py) (152), [pathfinder.py](../../engine/systems/pathfinder.py) (64), [ai.py](../../engine/systems/ai.py) (291), [object_behavior.py](../../engine/systems/object_behavior.py) (52), [analysis.py](../../engine/analysis.py) (201), [rng.py](../../utils/rng.py) (20). |
| **6** | **LLM Integration, Grounding & Dynamic Dialogue** | `~930` | [llm_bridge.py](../../engine/llm_bridge.py) (333), [llm_grounding.py](../../engine/systems/llm_grounding.py) (308), [dialogue_system.py](../../engine/systems/dialogue_system.py) (289). OpenAI-compatible multi-provider client, Ollama discovery, English system prompts, live world/quest context, numeric/meta guardrails, dialogue state machine. |
| **7** | **Presentation Layer — GUI, Theming & UI Helpers** | `~1,969` | [main_gui.py](../../main_gui.py) (1,434), [theme.py](../../engine/theme.py) (197), [config.py](../../engine/ui/config.py) (123), [rich_text.py](../../engine/ui/rich_text.py) (123), [assets.py](../../engine/ui/assets.py) (79), [__init__.py](../../engine/ui/__init__.py) (13). Pygame desktop UI, start menu, adaptive header, rich-text wrapping, mouse selection, clipboard, module assets/themes. |
| **8** | **Content Modules & Runtime Data** | `~2,557` | [data/config.json](../../data/config.json), `data/modules/deep_zero/` (`module.py`, `common/`, `ep1_deep_zero`, `ep2_habitat_sector`, `ep3_reactor_core`, `assets/`), `data/modules/test_lab/` (`module.py`, `sandbox`, `assets/`). |
| **9** | **Tooling, Quality Gates & Test Suite** | `~2,761` | [validator.py](../../tools/validator.py) (110), [sim_viewer.py](../../tools/sim_viewer.py) (166), [world_editor.py](../../tools/world_editor.py) (711), [test_engine.py](../../tests/test_engine.py) (685), [test_systems.py](../../tests/test_systems.py) (1,089), [minimal_chapter.json](../../tests/fixtures/minimal_chapter.json), [pyproject.toml](../../pyproject.toml), [requirements.txt](../../requirements.txt), `.git/hooks/pre-commit`. |

---

## Part 2: Repeatable 8-Step Evaluation Plan

Use this checklist to re-audit the codebase after fixes or major feature changes:

1. **Step 1 — Automated Baseline, Environment & Code Hygiene**
   - *Scope:* Whole repository, [pyproject.toml](../../pyproject.toml), [tests/](../../tests/), `.git/hooks/pre-commit`.
   - *Verify:* Run full test suite (`SDL_VIDEODRIVER=dummy python -m unittest discover -v tests`), run `python -m tools.validator --all`, scan AST for `from __future__ import annotations`, Python 3.11+ `typing` imports, `print()` in `engine/`, untyped functions, hardcoded German strings outside `engine/strings.py`, and untracked/legacy directory clutter.
2. **Step 2 — Core Contracts, Configuration, Loader & World State**
   - *Scope:* [constants.py](../../engine/constants.py), [schema.py](../../engine/schema.py), [strings.py](../../engine/strings.py), [story_loader.py](../../engine/story_loader.py), [game_state.py](../../engine/game_state.py).
   - *Verify:* Audit schema completeness vs runtime usage, module discovery/isolation (`common_module`), deep-copy safety, `GameState.lock` thread safety, save/load atomicity, episode transfer fidelity (`export_transfer_state`/`apply_transfer_state`), and `Texts` i18n/grammar consistency.
3. **Step 3 — Spatial Access, Resolver, Parsers & Dispatcher**
   - *Scope:* [access.py](../../engine/access.py), [resolver.py](../../engine/resolver.py), [rule_based.py](../../engine/parser/rule_based.py), [spacy_parser.py](../../engine/parser/spacy_parser.py), [action_dispatcher.py](../../engine/action_dispatcher.py).
   - *Verify:* Parser feature parity (shortcuts, hyphenation, climb prepositions, disambiguation, pending interactions), `Resolver` invariants (`FILTER_ROOM`/`FILTER_RECURSIVE`, NPCs, two-way doors, `remote_comms`), and recursive/cyclic containment + elevation bounds.
4. **Step 4 — Action Handlers & Physics Consistency**
   - *Scope:* `engine/handlers/*.py`.
   - *Verify:* Audit every verb for reachability, elevation, lock/door, container, and inventory bypasses; verify nested weight math, capacity/liquid rules, and tick/error consistency.
5. **Step 5 — Simulation Systems & Static Analysis**
   - *Scope:* `engine/systems/{event_manager,effect_processor,quest_manager,crafting,acoustics,pathfinder,ai,object_behavior}.py`, [analysis.py](../../engine/analysis.py), [utils/rng.py](../../utils/rng.py).
   - *Verify:* Event recursion guards, `game_over`/`load_chapter` short-circuits, effect/crafting atomicity, quest transition/exclusivity/validator parity, acoustic attenuation & direction symmetry, AI pathing/guard/flee recovery, and `generate_future_matrix` fidelity/RNG isolation.
6. **Step 6 — LLM Integration, Grounding & Dynamic Dialogue**
   - *Scope:* [llm_bridge.py](../../engine/llm_bridge.py), [llm_grounding.py](../../engine/systems/llm_grounding.py), [dialogue_system.py](../../engine/systems/dialogue_system.py).
   - *Verify:* Lock-free HTTP execution, malformed response handling, cooldown/fallback chain, strict `user`/`assistant` role alternation, prompt injection isolation, English prompt discipline, `sanitize_reply` false positives/negatives, and `preserves_core_facts` numeric/code fidelity.
7. **Step 7 — GUI Architecture, Theming, UI Helpers & Authoring Tools**
   - *Scope:* [main_gui.py](../../main_gui.py), [theme.py](../../engine/theme.py), `engine/ui/*.py`, `tools/*.py`.
   - *Verify:* Worker/probe thread cancellation tokens, render caching & clipping, resize/layout bounds, cross-platform clipboard (`clip.exe`, `wl-copy`/`xclip`/`xsel`, `tkinter`), `RichTextRenderer` wrapping, `Theme`/`AssetLoader` safety, and `world_editor.py`/`sim_viewer.py`/`validator.py` schema parity.
8. **Step 8 — Content Modules & Test Suite Coverage**
   - *Scope:* `data/config.json`, `data/modules/**`, [tests/test_engine.py](../../tests/test_engine.py), [tests/test_systems.py](../../tests/test_systems.py).
   - *Verify:* Room-description-to-object backing, puzzle solvability without sequence breaks, dialogue topic reachability, `acoustics` and asset linkage across chapters, episode-scoped flags, false-green/cheating tests, and subsystem coverage gaps.

---

## Part 3: Consolidated Step-by-Step Audit Findings

### Step 1: Automated Baseline, Environment & Code Hygiene

#### Medium
- **S1-M1. Untracked legacy directories (`data/chapters/`, `data/common/`, `data/assets/`) contain stale `.pyc` bytecode**
  - **Location:** `data/chapters/`, `data/common/`, `data/assets/images/` (untracked, ignored by `.gitignore`)
  - **Impact:** After migrating chapters into `data/modules/`, leftover `__pycache__/*.cpython-310.pyc` and `.cpython-313.pyc` files remain under `data/chapters/` and `data/common/`. Python imports from empty directories containing `__pycache__` can resolve stale bytecode-only modules if an old import path is referenced.
  - **Fix:** Remove the stale empty legacy directories and cached `.pyc` files from local workspaces (while keeping `data/modules/` as the sole content tree).
- **S1-M2. `pyproject.toml` Python 3.9 version drift and missing dev linters (`ruff`, `mypy`)**
  - **Location:** [pyproject.toml](../../pyproject.toml#L10-L47) (`requires-python = ">=3.9"`, `target-version = "py39"`, `python_version = "3.9"`)
  - **Impact:** Runtime requires Python 3.10 and uses Python 3.10+ `X | Y` unions in runtime aliases (`schema.py:32,133,175`). Neither `ruff` nor `mypy` is installed in the `narratrix` conda environment, leaving semantic type errors and lint rules unverified.
  - **Fix:** Align `pyproject.toml` to Python `3.10` (`>=3.10`, `py310`, `"3.10"`) and install/run `ruff` and `mypy` in dev/CI.
- **S1-M3. Hardcoded non-docstring German strings remain inside `engine/` outside `engine/strings.py`**
  - **Location:** [game_state.py](../../engine/game_state.py#L206), [game_state.py](../../engine/game_state.py#L382-L394), [access.py](../../engine/access.py#L164), [exploration.py](../../engine/handlers/exploration.py#L83), [system.py](../../engine/handlers/system.py#L94-L163), [ai.py](../../engine/systems/ai.py#L214-L270), [effect_processor.py](../../engine/systems/effect_processor.py#L38-L178), [quest_manager.py](../../engine/systems/quest_manager.py#L37-L127), [crafting.py](../../engine/systems/crafting.py#L117), [schema.py](../../engine/schema.py#L365-L557), [analysis.py](../../engine/analysis.py#L96-L179)
  - **Impact:** Violates string centralization (`engine/strings.py`) and central `language` switching. Examples directly surfaced to players include `ai.py:214,266,270` (`f" nach {direction}"` / `f" aus {direction}"` -> `"aus Oben"`), `exploration.py:83` (`"Unbekannt"`), `access.py:164` (`"Das Ziel"`), `effect_processor.py:125` (`"Game Over"`), and simulation exceptions logged via `Texts.STATE_SIM_ERROR`.
  - **Fix:** Move player-facing strings and logged simulation error templates into `engine/strings.py` (`Texts`), preserving exact wording expected by `tests/test_systems.py`.

#### Low
- **S1-L1. Slow unit test execution (`67.09s` for 63 tests)**
  - **Location:** [tests/test_engine.py](../../tests/test_engine.py), [spacy_parser.py](../../engine/parser/spacy_parser.py#L99-L123)
  - **Impact:** Multiple tests independently instantiate `SpacyParser`, reloading `de_core_news_md` repeatedly and slowing down the `.git/hooks/pre-commit` gatekeeper.
  - **Fix:** Cache the loaded spaCy `Language` pipeline at module/process level in `SpacyParser` (or share read-only pipeline instances across tests).
- **S1-L2. `pygame` `pkg_resources` deprecation warning on startup**
  - **Location:** Runtime import of `pygame==2.6.1` ([requirements.txt](../../requirements.txt#L1))
  - **Impact:** Emits a `UserWarning: pkg_resources is deprecated as an API` (slated for removal after 2025-11-30) on every CLI/test run.
  - **Fix:** Track upstream `pygame-ce` migration or pin `setuptools<81` explicitly in environment constraints.

#### Strengths (Step 1)
- All **63/63** unit tests and **4/4** chapter integrity checks pass under `.git/hooks/pre-commit`.
- Git index is completely clean of bytecode; all non-`__init__` modules declare `from __future__ import annotations`; zero `print()` calls, zero Python 3.11+ `typing` imports, and zero untyped functions exist in `engine/`.

---

### Step 2: Core Contracts, Configuration, Loader & World State

*(Cross-reference: Blocker **B1 (`S6-B1`)** — `RLock` held across blocking LLM calls spans [game_state.py](../../engine/game_state.py#L54) and Step 6.)*

#### High
- **S2-H1. `GameState.deserialize_state` mutates `self` non-atomically and leaves corrupt/stale state on error or load**
  - **Location:** [game_state.py](../../engine/game_state.py#L374-L440), [quest_manager.py](../../engine/systems/quest_manager.py#L228-L260)
  - **Impact:** (1) `self.rooms`, `self.objects`, `self.npcs`, and scalars are overwritten *before* `_prepare_npc_state` and `quests.load_save_data` validation—a failure leaves `self` half-mutated while returning `False`. (2) Non-dict `rooms`/`objects`/`quests` or non-list `npcs`/`events` raise uncaught `AttributeError`. (3) Current-session triggered events absent from `saved_events` keep `triggered=True`. (4) `dialogue_system._conversation_history` and `self.logs` (including HUD-scanned acoustic entries) are never cleared on load. (5) `hidden_in` is not validated against `new_objects`.
  - **Fix:** Validate types and stage all structures into local variables first, committing atomically at the end; reset missing events to `triggered=False, last_triggered_at=None`; reset `_conversation_history` and `logs`; validate `hidden_in in new_objects`.
- **S2-H2. `DialogueOptionData["effects"]` (plural) is declared and validated by `schema.py` but silently ignored at runtime**
  - **Location:** [schema.py](../../engine/schema.py#L128-L129), [schema.py](../../engine/schema.py#L616-L625), [dialogue_system.py](../../engine/systems/dialogue_system.py#L80-L81), [inventory.py](../../engine/handlers/inventory.py#L317-L318)
  - **Impact:** Authors using `"effects"` (plural) on dialogue options pass chapter validation without warning, yet `DialogueSystem.handle_selection` and `InventoryHandler.give` only check `'effect' in entry`, silently dropping quest updates/rewards.
  - **Fix:** Read `entry.get("effects", entry.get("effect"))` in both `handle_selection` and `InventoryHandler.give`, matching `CraftingSystem._try_craft`.
- **S2-H3. `validate_game_config` leaves runtime-fatal references and payloads unvalidated**
  - **Location:** [schema.py](../../engine/schema.py#L371-L654) (`_validate_condition`, `validate_game_config`, `validate_effect_references`)
  - **Impact:** Violates load-time validation contract: unvalidated fields crash mid-game or soft-lock chapters: recipe `spawn_item`; NPC `name`, `initial_state`/`state`, `waypoints`; top-level event `quest_start`/`quest_update`/`quest_complete`; quest `start_stage`/`completion_stage` & empty `outcomes: {}`; climb `destination` & `climb_targets`; `key_id`, `linked_exit`, `acoustics`, self-nested `location`; effect payloads (`learn`, `update_object`, `message`, `load_chapter`, `spawn_item` location, `set_state`/`set_npc_state` value, asymmetric `npc` checks for dialogue vs events); condition payloads (`location`, `item_location`, `object_state`, `scale_weight`, `quest_state`, `event_triggered`, `inventory`, `stability.op`, `complex.operator`); and raw `TypeError`/`AttributeError` when `narrative_matrix`/`events` are non-lists. *(Note: `common/npcs.py` intentionally checks `rusty` across ep2/ep3, so missing-NPC `npc_state` refs should emit warnings rather than hard errors.)*
  - **Fix:** Validate all referenced IDs, stages, fields, and list/dict types in `validate_game_config` (passing `has_context_npc` context into `validate_effect_references`), and invoke `validate_quest_state_graph`.
- **S2-H4. Public `GameState` mutators and readers lack `self.lock` synchronization**
  - **Location:** [game_state.py](../../engine/game_state.py#L180-L196), [game_state.py](../../engine/game_state.py#L198-L226), [game_state.py](../../engine/game_state.py#L292-L310); callers [main_gui.py](../../main_gui.py#L291), [rule_based.py](../../engine/parser/rule_based.py#L26), [spacy_parser.py](../../engine/parser/spacy_parser.py#L125)
  - **Impact:** `set_npc_state`, `visit_room`, `render_room_desc`, `add_knowledge`, `perform_combine`, `find_path`, `get_direction_to`, and `clone` read/mutate state unlocked. Concurrent `get_snapshot()` calls can read half-hydrated NPCs (`_hydrate_npc` pops managed keys before re-adding) or hit `RuntimeError: dictionary changed size during iteration`. `main_gui.py:291` reads `game_over` unlocked, and `main_gui.py:421-429` has a check-then-act TOCTOU gap.
  - **Fix:** Guard all public `GameState` readers/mutators with `with self.lock:`; read `game_over` from `get_snapshot()` in `main_gui.py`; inspect pending/disambiguation state atomically under lock.
- **S2-H5. Episode transfer (`export_transfer_state` / `apply_transfer_state`) drops campaign state and causes cross-episode regressions**
  - **Location:** [game_state.py](../../engine/game_state.py#L83-L143), [common/events.py](../../data/modules/deep_zero/common/events.py#L9-L14), [main_gui.py](../../main_gui.py#L455-L461)
  - **Impact:** Across `ep1 → ep2 → ep3`: (1) `time` carries over cumulatively while events reset `triggered=False`, so `evt_global_ambience` (`trigger_time: 100`) re-fires immediately on entering ep2 and ep3. (2) Dropped starting items (e.g., `parents_photo`, `tool_omni`) respawn from the next episode's standalone `LOC_INVENTORY` defaults. (3) `logs` are not carried over, so `main_gui.py:update()` wipes Sato's/Vance's farewell & reward messages on the very next 33ms frame. (4) Completed quests, `core_ai` state (causing `evt_core_glitch_stability` re-fire), and broken item `name`/`desc`/`jammed` flags are lost. (5) `apply_transfer_state` runs *after* the `ATTR_TEMP`/`ATTR_MATTER` `setdefault` loop, and ID collisions with target fixtures blindly pull fixtures into inventory.
  - **Fix:** Carry `fired_common_event_ids`, quest history/common NPC states, and recent transition logs in `transfer_state`; suppress standalone default items when transferring; apply defaults after transfer and guard ID collisions.

#### Medium
- **S2-M1. `StoryLoader` module-isolation and loading bugs**
  - **Location:** [story_loader.py](../../engine/story_loader.py#L55-L124), [story_loader.py](../../engine/story_loader.py#L168-L255)
  - **Impact:** (1) Explicitly configured broken `common_module` swallows `ImportError` even when `raise_on_error=True`. (2) `_infer_module_meta` fails on filesystem JSON paths inside `data/modules/<id>/`, losing `theme`/`asset_dir`/`common_module`, and `os.path.isfile` misroutes `.py` file paths to `json.load()`. (3) Directory name vs `MODULE_CONFIG["id"]` mismatch silently breaks metadata lookup, and duplicate module IDs overwrite each other. (4) Overriding a common `matrix` event in chapter `events` (or vice versa) causes duplicate-ID `ConfigurationError` because both lists merge separately. (5) Authored chapter `vocabulary` and top-level `language` are unconditionally overwritten, malformed `links` drop silently, and `discover_modules()` calls `importlib.reload()` on every lookup while skipping `.rooms`/`.items`/`.npcs`/`.events` submodules.
  - **Fix:** Propagate `ImportError` for explicit `common_module`; infer parent module from resolved paths for `.json` chapters; index modules consistently and reject duplicate IDs; deduplicate across merged `matrix`/`events`; merge chapter `vocabulary`; raise `ConfigurationError` on malformed `links`; avoid unconditional `importlib.reload()`.
- **S2-M2. Shared mutable `config` / `quests.definitions` across `GameState` & `GameState.clone()`, plus in-place mutation in `validate_game_config`**
  - **Location:** [game_state.py](../../engine/game_state.py#L52), [game_state.py](../../engine/game_state.py#L98), [game_state.py](../../engine/game_state.py#L187-L192), [schema.py](../../engine/schema.py#L459-L574)
  - **Impact:** Live `GameState` and `GameState.clone()` share the same `config` and `quests.definitions` dict references; `validate_game_config` mutates caller dicts in-place.
  - **Fix:** Deep-copy mutable config branches in `GameState.__init__`/`clone()`, and normalize on a copy in `validate_game_config`.
- **S2-M3. `_clean_npc_for_save` wipes runtime `update_object` overrides to state-managed NPC fields on Save/Load**
  - **Location:** [game_state.py](../../engine/game_state.py#L151-L178), [game_state.py](../../engine/game_state.py#L337-L350), [game_state.py](../../engine/game_state.py#L419-L420)
  - **Impact:** `_clean_npc_for_save` resets all `_state_managed_keys` (`desc`, `img`, `personality`, `behavior_id`) to `_state_base_values`; loading restores static state templates and erases any runtime `update_object` edits on those NPC keys.
  - **Fix:** Track explicit runtime overrides per NPC and re-apply them after `_hydrate_npc`.
- **S2-M4. `TypedDict` definitions in `engine/schema.py` diverge from actual runtime keys**
  - **Location:** [schema.py](../../engine/schema.py#L15-L54), [schema.py](../../engine/schema.py#L86-L122), [schema.py](../../engine/schema.py#L250-L272), [game_state.py](../../engine/game_state.py#L277)
  - **Impact:** `ConditionDict` omits `conditions`, `operator`, `outcome`, `visited_stage`; `EffectData` omits `outcome`; `ObjectData` omits `max_weight`, `capacity`; `VocabularyData` omits `system_commands`; `get_snapshot()` returns `None` if `room["img"]` is explicitly `None`, violating `GameSnapshot["room_img"]: str`.
  - **Fix:** Update the `TypedDict` definitions to cover all runtime keys and coerce `room.get("img") or "???"`.
- **S2-M5. `engine/strings.py` ignores `game.config["language"]` and hardcodes campaign-specific text & German gender articles**
  - **Location:** [strings.py](../../engine/strings.py#L7-L349)
  - **Impact:** (1) `Texts` has no locale support, breaking `game.config["language"] = "en"`. (2) Core strings hardcode puzzle/sci-fi specifics (`LISTEN_CLEAR_VOICES`: *"am Boden des Glases"*, *"zwei Stimmen"*; `LISTEN_DOOR_MUFFLED_*`: *"Verstärkerglas"*; `LISTEN_QUIET_STATION`; `EFFECT_STABILITY_DROP`; `STATE_GAME_OVER_CRITICAL`). (3) Hardcoded masculine/neuter articles (`"Auf dem {name}"`, `"Im offenen {name}"`, `"Der {name}..."`) produce broken grammar for feminine/plural entities. (4) `STATE_TAG_CLOSED = " [VERSCHLOSSEN]"` is printed for unlocked closed containers, and `LOOK_DOOR_STATUS` + `LOOK_OPEN`/`LOOK_CLOSED` produces `"(Offen.)"`.
  - **Fix:** Add locale-keyed lookup on `Texts`, generalize listening/stability templates, use gender-neutral phrasing, separate `STATE_TAG_CLOSED` (`[GESCHLOSSEN]`) from `STATE_TAG_LOCKED` (`[VERSCHLOSSEN]`), and remove trailing periods from inline status labels.

#### Low
- **S2-L1. Minor `engine/strings.py` hygiene and completeness issues**
  - **Location:** [strings.py](../../engine/strings.py#L4), [strings.py](../../engine/strings.py#L52-L166), [strings.py](../../engine/strings.py#L319-L346)
  - **Impact:** Unused `Any` import; duplicate `SOMEWHERE`/`LISTEN_SOMEWHERE` and `CONTAINER_CLOSED`/`INV_CLOSED_CONTAINER_LABEL`; unformatted `{stability}` float in `ORACLE_TIME_STABILITY`; 19 positional `{}` templates; `HELP_TEXT` lists `e` instead of `o` and omits `lausche`, `rede`, `gib`, `repariere`, `warte`, `drop`, `oracle`.
  - **Fix:** Clean unused imports/duplicates, format `{stability:g}`, convert positional placeholders to named fields, and update `HELP_TEXT`.
- **S2-L2. Dead symbols and minor serialization/loader nits**
  - **Location:** [constants.py](../../engine/constants.py#L19-L46), [game_state.py](../../engine/game_state.py#L63), [game_state.py](../../engine/game_state.py#L120-L134), [game_state.py](../../engine/game_state.py#L370), [story_loader.py](../../engine/story_loader.py#L60-L108)
  - **Impact:** Unused constants (`MATTER_GAS`, `ACOUSTIC_THIN_WALL`, `ACOUSTIC_SOLID_WALL`, `ACOUSTIC_SOUNDPROOF`); dead `GameState.last_subject_id`; non-JSON `set` in `export_transfer_state["knowledge"]`; unguarded `old_item["id"]`; full event definitions duplicated into save JSON instead of `{id, triggered, last_triggered_at}`; ignored return value of `importlib.reload`.
  - **Fix:** Prune dead symbols, serialize `knowledge` as `sorted(...)`, slim saved events to state fields, and guard missing keys.

#### Strengths (Step 2)
- All `225` `Texts` keys in `engine/strings.py` are actively used with matching `.format()` placeholders.
- `StoryLoader.load_chapter` cleanly isolates `test_lab` (`common_module: None`) and deep-copies merged collections so chapter definitions are never mutated during gameplay.
- Save v2 enforces chapter identity guards (`allow_chapter_mismatch`), and `get_snapshot()` bundles HUD state under a single lock acquisition.

---

### Step 3 & Step 4: Spatial Access, Resolver, Parsers, Dispatcher & Action Handlers

#### Blockers
- **B2 (`S3-B1`). `put <item> in/auf <TYPE_FIXTURE>` permanently black-holes items (chapter soft-lock)**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L56-L90) (`MechanicsHandler.put`), [resolver.py](../../engine/resolver.py#L67) (`Resolver._collect_candidates`), [common.py](../../engine/handlers/common.py#L32-L36), [exploration.py](../../engine/handlers/exploration.py#L102-L169)
  - **Impact:** `put` permits `TYPE_FIXTURE`, moving `item["location"] = target[ATTR_ID]`, whereas `Resolver` and `ExplorationHandler.look` only recurse into `TYPE_CONTAINER`/`TYPE_SURFACE`. Any item placed onto a fixture vanishes permanently and soft-locks quests.
  - **Fix:** Restrict `MechanicsHandler.put` to `{TYPE_CONTAINER, TYPE_SURFACE}` (excluding `linked_exit` doors).
- **B3 (`S3-B2`). `ExplorationHandler._volume_through_neighbor` bypasses `acoustic_damping == 0.0` soundproof doors**
  - **Location:** [exploration.py](../../engine/handlers/exploration.py#L192-L211), [exploration.py](../../engine/handlers/exploration.py#L295-L335) vs [acoustics.py](../../engine/systems/acoustics.py#L42-L52)
  - **Impact:** `_volume_through_neighbor` reads private `acoustics._neighbors` and applies `tool_bonus` (`0.45`) without checking `transmission <= 0.01`, allowing `lausche an schallschutztür mit glas` (`0.0 + 0.45 = 0.45 >= 0.3`) to hear through sealed soundproof doors, trigger `listen_effects`/`effects`, and bypass the `test_lab` door-wedge puzzle.
  - **Fix:** Replace private calls with a public `AcousticsSystem.get_audibility_through_neighbor` enforcing `if transmission <= 0.01: return 0.0`.
- **B4 (`S3-B3`). `MechanicsHandler.break_` destroys any NPC, locked door, or fixture — or deletes them into `LOC_VOID`**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L254-L313) (`MechanicsHandler.break_`, `_mark_broken`)
  - **Impact:** (1) `FILTER_RECURSIVE` resolves NPCs, doors, and fixtures, and `tool.get("damage", 1) >= target.get("toughness", 1)` allows any inventory item (e.g., `parents_photo`) to break any NPC/door/fixture (`npc["state"] = "broken"` also breaks save hydration). (2) `separator == "in"` (`tool.state == "on"` or `hot=True`) unconditionally sets `target["location"] = LOC_VOID`, letting players delete locked doors or NPCs into limbo. Self-breaking (`target is tool`) is also unguarded.
  - **Fix:** Reject NPCs, `linked_exit` doors, and `target is tool` in generic `break_`; default `damage=0` and `toughness=float("inf")` (or require `breakable=True`); restrict or remove the ad-hoc `separator == "in"` void rule in favor of declarative recipes.

#### High
- **S3-H1. `MovementHandler.climb` / `_climb_target` omit `is_directly_reachable` (elevation bypass)**
  - **Location:** [movement.py](../../engine/handlers/movement.py#L141-L235), [movement.py](../../engine/handlers/movement.py#L280-L284)
  - **Impact:** Direct `klettere <target>` and `betrete <climbable>` call `_climb_target` without `is_directly_reachable(game, target, upward_reach=1)`. In `ep1_deep_zero`, players can climb `maintenance_shaft` (`level: 2`) straight from floor `elevation == 0`, bypassing `ladder`.
  - **Fix:** Enforce `is_directly_reachable(game, target, upward_reach=1)` at entry of `_climb_target`.
- **S3-H2. Missing `Resolver.clean_args` across Mechanics, Give, Take-tool, Listen-tool, Talk, and Crafting breaks German articles**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L42-L385), [inventory.py](../../engine/handlers/inventory.py#L154-L274), [exploration.py](../../engine/handlers/exploration.py#L247), [dialogue.py](../../engine/handlers/dialogue.py#L19), [crafting.py](../../engine/systems/crafting.py#L196)
  - **Impact:** Natural German inputs (`"öffne die tür"`, `"benutze die zange mit dem ventil"`, `"gib den schlüssel an den arzt"`, `"sprich mit dem arzt"`) fail object/NPC resolution.
  - **Fix:** Strip `vocabulary["skip_words"]` / articles centrally in `Resolver.resolve_target` and `Resolver.find_mentioned_npc` (with raw fallback if stripping empties args).
- **S3-H3. `MechanicsHandler.use` overwrites `STATE_SABOTAGED` / `STATE_BROKEN` / custom states on `TYPE_FIXTURE`**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L136-L144)
  - **Impact:** `target["state"] = "on" if target["state"] == "off" else "off"` clears `STATE_SABOTAGED` on `sabotaged_relay` in `test_lab` simply via `benutze relais`, bypassing `fix`.
  - **Fix:** Restrict toggling strictly to `target.get("state") in {"on", "off"}`.
- **S3-H4. `CommonHandler.is_held_by_player` ignores closed/locked intermediate containers**
  - **Location:** [common.py](../../engine/handlers/common.py#L39-L61), [mechanics.py](../../engine/handlers/mechanics.py#L182-L360)
  - **Impact:** `is_held_by_player` uses `is_contained_in` without checking `is_open`, so keys/tools inside a closed/locked carried container still unlock doors (`open`) and repair items (`fix`), contradicting `CraftingSystem`.
  - **Fix:** Implement `is_held_by_player` via `_root_entity_and_location(game, obj)` requiring `root_loc == LOC_INVENTORY and not blocked`.
- **S3-H5. Closed non-door containers vanish from `ExplorationHandler.look`, and containers/surfaces/doors omit elevation tags**
  - **Location:** [exploration.py](../../engine/handlers/exploration.py#L101-L136)
  - **Impact:** Closed non-door `TYPE_CONTAINER`s (e.g., `resonance_vault`) disappear from `schaue`, and containers, surfaces, and doors lack `LEVEL_INFO_UP`/`LEVEL_INFO_DOWN` tags.
  - **Fix:** Add a closed non-door container branch in `look` and format elevation tags uniformly via a shared helper with `MovementHandler._list_room_items`.
- **S3-H6. `hide` and `listen` omit reachability checks; `hide` and `put` allow entering/storing items inside `linked_exit` doors**
  - **Location:** [exploration.py](../../engine/handlers/exploration.py#L42-L56), [exploration.py](../../engine/handlers/exploration.py#L267-L381), [mechanics.py](../../engine/handlers/mechanics.py#L56-L59), [resolver.py](../../engine/resolver.py#L67-L75)
  - **Impact:** Players can hide in unreachable containers or open two-way doors, listen at doors across incompatible elevation levels, and store items inside open `linked_exit` doors (invisible in `look`, reachable from both rooms).
  - **Fix:** Add `is_directly_reachable` checks in `hide` and `listen`; reject `linked_exit` doors in `hide`, `put`, and `Resolver` container recursion.
- **S3-H7. Parser parity regressions between `SpacyParser` and `RuleBasedParser`**
  - **Location:** [spacy_parser.py](../../engine/parser/spacy_parser.py#L28-L92), [spacy_parser.py](../../engine/parser/spacy_parser.py#L125-L220), [rule_based.py](../../engine/parser/rule_based.py#L17-L89), [movement.py](../../engine/handlers/movement.py#L68)
  - **Impact:** (1) `SpacyParser.VERB_MAP` maps `"steigen"`/`"kriechen"` to `"move"`, breaking `"steige auf leiter"` and `"krieche in schrank"` (which work in `RuleBasedParser`). (2) First-token-wins matches noun aliases like `"karte"` before `VERB`/`ROOT` (`"die karte nehmen"` dispatches `map` instead of `take karte`). (3) `SpacyParser` keeps raw arg casing (`"gehe Raus"` fails), while `RuleBasedParser` fails `"hinaus"` and strips standalone `"?"` help. (4) `SpacyParser` fails punctuated `"stop!"`/`"rot."` in disambiguation/pending and supports ~17 verb lemmas and 4 fillers missing from `StoryLoader._get_default_vocabulary()`.
  - **Fix:** Unify synonyms/fillers in `vocabulary`, resolve `VERB`/`ROOT` before noun command words in `SpacyParser`, normalize arg casing/punctuation/canonical `"out"`, and preserve `"?"`.
- **S3-H8. `SystemHandler.load` crashes with uncaught `AttributeError` on non-dict JSON; `save` has unguarded `makedirs` and non-atomic writes**
  - **Location:** [system.py](../../engine/handlers/system.py#L67-L125)
  - **Impact:** Loading a JSON file containing `[]`, `null`, or a string crashes `deserialize_state` with uncaught `AttributeError`; `os.makedirs` sits outside `save()`'s `try/except`; direct `open(..., 'w')` risks truncating saves on error; `_save_filename` permits Windows reserved device stems (`CON`, `NUL`, `PRN`, `COM1`–`9`, `LPT1`–`9`).
  - **Fix:** Validate `isinstance(data, dict)` before `deserialize_state`, wrap `makedirs` in `try/except`, write atomically via temp file + `os.replace`, and block Windows reserved stems.

#### Medium
- **S3-M1. `InventoryHandler.take` defects (`take all`, reach-tool level mismatch, `TYPE_SURFACE`, `movable: False`)**
  - **Location:** [inventory.py](../../engine/handlers/inventory.py#L92-L164), [inventory.py](../../engine/handlers/inventory.py#L227-L233), [inventory.py](../../engine/handlers/inventory.py#L338-L343)
  - **Impact:** `take all` pulls items out of the player's own open inventory containers and checks raw `ATTR_WEIGHT` instead of `get_total_weight`; reach-tool `take` checks `target['level']` instead of `top_entity['level']` and allows `reach=0` items to act as reach tools on stale levels; taking a movable surface moves non-takeable/liquid items into inventory; `movable: False` on items/containers is ignored.
  - **Fix:** Skip `is_held_by_player` items in `take all`, use `get_total_weight`, require `reach > 0` + `top_entity` level, filter movable surface contents, and honor `movable is False`.
- **S3-M2. Container physics gaps in `MechanicsHandler.put` & `InventoryHandler.drop`**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L60-L88), [inventory.py](../../engine/handlers/inventory.py#L239-L252)
  - **Impact:** `put` omits ancestor container `max_weight`/`capacity` checks, double-counts weight when moving from child container `B` to parent `A`, allows solid items onto `MATTER_LIQUID`, and fails fallback when `max_weight: None`; `drop` lets liquids in containers be dropped onto the floor.
  - **Fix:** Check ancestor capacities up to common ancestor, subtract moved item weight if already inside `target`, block liquid targets in `put` and liquid drops in `drop`, and guard `explicit_cap is None`.
- **S3-M3. Conflicting `is_open` defaults (`True` vs `False`) across engine modules**
  - **Location:** `True` default: [access.py](../../engine/access.py#L36), [resolver.py](../../engine/resolver.py#L72), [common.py](../../engine/handlers/common.py#L34), [exploration.py](../../engine/handlers/exploration.py#L52), [movement.py](../../engine/handlers/movement.py#L108) vs `False` default: [mechanics.py](../../engine/handlers/mechanics.py#L58), [exploration.py](../../engine/handlers/exploration.py#L121), [game_state.py](../../engine/game_state.py#L218)
  - **Impact:** Containers/doors omitting `is_open` are treated simultaneously as open by reachability/movement/resolver and closed by `put`/`open`/`close`/`look`.
  - **Fix:** Centralize one `CommonHandler.is_container_open(obj)` helper and/or enforce explicit `is_open` in `validate_game_config`.
- **S3-M4. `Resolver` & `ActionDispatcher` resolution and disambiguation defects**
  - **Location:** [resolver.py](../../engine/resolver.py#L54-L219), [action_dispatcher.py](../../engine/action_dispatcher.py#L112-L205) *(cross-refs B6 in Step 5)*
  - **Impact:** Slow-path fuzzy match runs over unordered global `known_terms` before local `candidates` and lacks exact-match priority; `find_mentioned_npc` matches substrings first (`"Claire"` shadows exact alias `"ai"`) and `normalize_term` keeps periods (`"dr sato"` fails `"Dr. Sato"`); `_handle_disambiguation` skips `normalize_term`, lacks exact-match priority, uses fragile slice indexes when `clean_args` shortened args, and reads unused `vocabulary.system_commands.cancel`; `_handle_pending` lacks cancellation and `_try_reach_tool`.
  - **Fix:** Match local candidates before sorted global terms with exact-first precedence, strip periods in `normalize_term`, normalize & prioritize exact matches in `_handle_disambiguation`, and wire consistent cancellation.
- **S3-M5. `DialogueHandler.talk` and `InventoryHandler.give` consistency and state defects**
  - **Location:** [dialogue.py](../../engine/handlers/dialogue.py#L18-L34), [inventory.py](../../engine/handlers/inventory.py#L255-L322) *(cross-refs S2-H2 & S6-M6)*
  - **Impact:** `talk` works while `hidden_in` and falls back to `local[0]` even when the player named an absent NPC (`"rede mit Batman"`); `give` uses `upward_reach=1` while opening dialogue (`upward_reach=0`) without showing topics, breaks on German dative (`"gib dem arzt das foto"`), and only voids direct container children (orphaning grandchildren).
  - **Fix:** Block non-remote `talk` while hidden, only auto-pick `local[0]` when `not clean_args`, align `give` elevation (`upward_reach=0`) & delegate dialogue start to `DialogueSystem`, parse dative word order, and void descendants recursively.
- **S3-M6. `ExplorationHandler.listen` misses nested boost tools, ignores `event["volume"]`, and re-triggers effects**
  - **Location:** [exploration.py](../../engine/handlers/exploration.py#L254-L355)
  - **Impact:** Boost tools inside open carried bags are ignored; door-listening omits `ev.get("volume", 1.0)`; non-repeatable `listen_effects`/`effects` fire infinitely without setting `best_event["triggered"]`.
  - **Fix:** Use `is_held_by_player` for boost tools, multiply by `ev.get("volume", 1.0)`, and enforce `triggered`/`repeat` checks.
- **S3-M7. Silent no-ops when required target argument is missing across 9 handlers**
  - **Location:** [resolver.py](../../engine/resolver.py#L115-L116), [exploration.py](../../engine/handlers/exploration.py#L44), [inventory.py](../../engine/handlers/inventory.py#L131-L273), [mechanics.py](../../engine/handlers/mechanics.py#L48-L339)
  - **Impact:** Bare commands like `"öffne"`, `"nimm"`, `"benutze"`, `"ablegen"`, `"zerstöre"`, `"repariere"`, `"verstecke"`, `"gib schlüssel"` return silently with zero feedback.
  - **Fix:** Emit specific missing-argument hints from `Texts` whenever cleaned target words are empty.
- **S3-M8. `MovementHandler` elevation, climb-passage, and preposition inconsistencies**
  - **Location:** [movement.py](../../engine/handlers/movement.py#L22-L26), [movement.py](../../engine/handlers/movement.py#L84-L129), [movement.py](../../engine/handlers/movement.py#L199-L230)
  - **Impact:** Ground exits succeed even when `game.elevation > 0`; climb `destination` omits room validation, exit listing, and calls `game.tick(1)` *before* logging the new room; `"gehe auf leiter"` and `"klettere auf eine leiter"` fail due to incomplete `filler_preps`/`_CLIMB_FILLERS`.
  - **Fix:** Share one room-transition helper (validate room, log room/exits/items, then `tick(1)`), unify fillers, and clarify/enforce ground-exit elevation rules.

#### Low
- **S3-L1. English canonical leakage in `map`, `MOVE_NO_WAY`, and fixture states**
  - **Location:** [system.py](../../engine/handlers/system.py#L199), [movement.py](../../engine/handlers/movement.py#L139-L150), [mechanics.py](../../engine/handlers/mechanics.py#L142) *(cross-refs S1-M3)*
  - **Impact:** `direction[0].upper()` renders `"E"` on the German map and collides `north`/`northeast`/`northwest` → `"N"`; `MOVE_NO_WAY` prints raw `"north"`; `use` logs raw `"on"`/`"off"`.
  - **Fix:** Localize direction codes (`N/O/S/W/NO/NW/SO/SW`), direction names via `Texts.direction_name`, and state tags.
- **S3-L2. Ad-hoc flags and heuristics (`jammed`, `weight < 100`, `break_` `"an"`/`"gegen"`)**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L232-L265), [exploration.py](../../engine/handlers/exploration.py#L49)
  - **Impact:** `jammed` hardcodes a wedge-specific message; `break_` `"an"`/`"gegen"` forces `FILTER_INVENTORY` on the target wall (`"zerstöre glas gegen wand"`); `hide` relies on `weight < 100` instead of a declarative flag.
  - **Fix:** Generalize `close_blocked_msg`, route `"an"`/`"gegen"` to `FILTER_ROOM` in `break_`, and introduce an explicit `hideable` attribute.
- **S3-L3. Edge-case crashes, minor asymmetry, tick inconsistencies & duplication**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L186-L188), [mechanics.py](../../engine/handlers/mechanics.py#L374-L375), [dialogue.py](../../engine/handlers/dialogue.py#L71-L72), [access.py](../../engine/access.py#L102-L115), [common.py](../../engine/handlers/common.py#L113-L130)
  - **Impact:** `str.isdigit()` accepts `"²"` → `ValueError` in `int()`; `locked_msg.format` only catches `KeyError`; `get_door_target_room` omits the `exits.values()` check present in `is_connecting_door`; `format_contents_recursive` uses depth limit `5` instead of `visited`; `hide`/unhide/muffled `listen` advance `0` ticks while clear/ambient `listen` & no-op `use` advance `1` tick; room+door collection and dialogue DB lookup are duplicated; `vocabulary["skip_words"]` is unused.
  - **Fix:** Use `isascii() and isdigit()`, broaden format error guard, unify `get_door_target_room` and shared room+door/dialogue helpers, use `visited` set, and standardize tick increments.

#### Strengths (Steps 3 & 4)
- Cycle-safe containment (`visited` sets) prevents infinite loops in `_root_entity_and_location`, `is_contained_in`, `get_contained_weight`, and `Resolver._collect_candidates`.
- Nested container weight calculations (`get_contained_weight`/`get_total_weight`) operate consistently across `put` and weighing scales.
- `_save_filename` strictly enforces `re.fullmatch(r"[A-Za-z0-9_-]{1,64}", stem)` to prevent path traversal, and `SpacyParser` degrades cleanly to `RuleBasedParser` when spaCy or its model is absent.

---

### Step 5: Deterministic Simulation Systems & Static Analysis

#### Blockers
- **B5 (`S5-B1`). Unbounded recursive `trigger_event` loop on repeatable events (`RecursionError`)**
  - **Location:** [event_manager.py](../../engine/systems/event_manager.py#L39-L46), [event_manager.py](../../engine/systems/event_manager.py#L186-L239), [effect_processor.py](../../engine/systems/effect_processor.py#L130-L136)
  - **Impact:** `trigger_event_by_id` never checks `last_triggered_at == game.time` or active recursion stack; self-triggering or cyclic (`A -> B -> A`) repeatable events crash with `RecursionError` outside `tick()` or burn ~1,000 duplicate mutations inside `tick()`.
  - **Fix:** Track `_active_events: set[str]` and `MAX_TRIGGER_DEPTH` in `EventManager._execute_event` with `try/finally` cleanup.
- **B6 (`S5-B2`). Multi-stack `resource_id` crafting broken by swallowed `AmbiguityError`**
  - **Location:** [crafting.py](../../engine/systems/crafting.py#L38-L45), [crafting.py](../../engine/systems/crafting.py#L194-L200)
  - **Impact:** `_find_obj_or_npc_by_name` catches `AmbiguityError` and returns `None`, breaking any craft where two stacks share a `resource_id`/name (`CRAFT_NOT_FOUND`) and suppressing `use` disambiguation prompts.
  - **Fix:** If all `AmbiguityError.candidates` share a single `resource_id`, pick a reachable inventory stack deterministically; otherwise re-raise `AmbiguityError`, and pass `Resolver.clean_args(name.split())`.

#### High
- **S5-H1. No `game_over` / `pending_chapter_load` short-circuit in Effect & Event loops**
  - **Location:** [effect_processor.py](../../engine/systems/effect_processor.py#L23-L32), [effect_processor.py](../../engine/systems/effect_processor.py#L124-L180), [event_manager.py](../../engine/systems/event_manager.py#L27-L38)
  - **Impact:** Subsequent effects/events continue mutating state, overwriting `pending_chapter_load`, or firing post-mortem events after `game_over` or `load_chapter`, and active dialogues remain open.
  - **Fix:** Stop iterating immediately when `game.game_over or game.pending_chapter_load`, and end active dialogues upon either transition.
- **S5-H2. Non-atomic effect execution & broken crafting side-effect ordering**
  - **Location:** [effect_processor.py](../../engine/systems/effect_processor.py#L23-L32), [crafting.py](../../engine/systems/crafting.py#L143-L168), [event_manager.py](../../engine/systems/event_manager.py#L186-L239)
  - **Impact:** A failed mid-chain effect leaves earlier mutations committed; `CraftingSystem._try_craft` consumes ingredients, runs `effects` (so `effects` cannot inspect `result_obj` in inventory and `move_player` room logs print before the craft message), and spawns `result_obj` last (destroying ingredients if `effects` fails); `EventManager._execute_event` sets `triggered=True` and mutates quests before `effects.process()` succeeds.
  - **Fix:** Add `EffectProcessor.validate_batch` pre-validation (or transactional rollback), move `result_obj` spawn ahead of `effects`, and log craft confirmation before room-transition effects.
- **S5-H3. Double-counting overlapping ingredients & orphaned container contents in Crafting**
  - **Location:** [crafting.py](../../engine/systems/crafting.py#L125-L155)
  - **Impact:** Recipes listing both an item's `id` and `resource_id` satisfy both from the same entity with `count=1`; consuming a non-empty container sets `location = LOC_VOID` and strands carried items in void limbo.
  - **Fix:** Track remaining available counts per entity `id` across the planning pass, and evacuate or reject non-empty container ingredients.
- **S5-H4. `AcousticsSystem` reversed final-hop direction & `ACOUSTIC_OPEN_AIR` overriding explicit room `acoustics`**
  - **Location:** [acoustics.py](../../engine/systems/acoustics.py#L41-L59), [acoustics.py](../../engine/systems/acoustics.py#L102-L127)
  - **Impact:** (1) `get_audibility_info` traverses forward edges in `_max_transmission`, then uses reverse edges `self._neighbors(listener_room_id)` for the final hop—causing asymmetric `acoustics` links to carry sound **backwards**. (2) Bare exits initialize `ACOUSTIC_OPEN_AIR = 0.9` first and line 121 only updates if `transmission > 0.9`, silently discarding **all** authored room `acoustics` entries `<= 0.8` across `ep1`/`ep2`/`ep3`/`test_lab`.
  - **Fix:** Traverse inbound edges consistently for the listener hop while taking listener `direction_text`, and allow explicit `room["acoustics"]` overrides on open exits without bypassing closed doors.
- **S5-H5. Guard AI paralysis on unreachable noise & `_act_flee` ignoring closed doors**
  - **Location:** [ai.py](../../engine/systems/ai.py#L138-L152), [ai.py](../../engine/systems/ai.py#L170-L184)
  - **Impact:** `_act_investigate_noise` ignores `move_npc == False` and leaves `last_noise_loc` set, permanently freezing `"guard"` NPCs whenever noise crosses a locked door; `_act_flee` selects exits without checking `_is_exit_passable` or `move_npc` result.
  - **Fix:** Clear `last_noise_loc` and return `False` when `move_npc` returns `False`; filter `_act_flee` candidates with `_is_exit_passable` and propagate `move_npc`'s return value.
- **S5-H6. Static quest validator (`validate_quest_state_graph`) gaps & crashes on malformed values**
  - **Location:** [analysis.py](../../engine/analysis.py#L84-L201)
  - **Impact:** Never verifies `transitions` keys/targets or `completion_stage` exist in `stages`; ignores self-exclusive `exclusive_with: ["q1"]`; skips `exclusive_with` on invalid quests; crashes with uncaught `ValueError`/`TypeError` on non-int stages; ignores invalid `status`, `outcome` when `outcomes` is missing, and event `effects` / `quest_*` shortcuts.
  - **Fix:** Check all stage/status/outcome/transition/effect references and wrap integer casts in structured diagnostic errors.
- **S5-H7. `generate_future_matrix` tick divergence, step overshoot & global RNG leakage**
  - **Location:** [analysis.py](../../engine/analysis.py#L22-L61), [rng.py](../../utils/rng.py#L3-L20), [ai.py](../../engine/systems/ai.py#L132)
  - **Impact:** `tick(step_size)` overshoots when `minutes_to_simulate % step_size != 0`, diverges from 1-minute ticks (repeatable events, AI patrols, object toggles), ignores `game_over`/`pending_chapter_load`, and mutates Python's global `random` state used by live gameplay.
  - **Fix:** Give `GameState` an isolated `random.Random` instance; clamp remaining minutes per step, step minute-by-minute while aggregating step logs, and stop on `game_over`/`pending_chapter_load`.

#### Medium
- **S5-M1. `EventManager` condition-tree edge cases & inverted errors under `"not": True`**
  - **Location:** [event_manager.py](../../engine/systems/event_manager.py#L58-L184)
  - **Impact:** Unknown operators silently behave as `OR` and non-string operators raise `AttributeError`; unknown `condition_type`, empty `conditions: []`, and unsupported `stability` operators (e.g., `"!="`) evaluate `False` and flip to `True` under `"not": True`; vacuous `object_state` returns `True`; uncaught `int`/`float` casts crash; `inventory` condition ignores items inside open carried bags.
  - **Fix:** Restrict operators to `AND`/`OR`, add `"!="` stability, require valid predicates, do not invert error fallbacks under `not`, guard casts, and check `CommonHandler.is_held_by_player`.
- **S5-M2. `EffectProcessor` missing state resets & validation inconsistencies**
  - **Location:** [effect_processor.py](../../engine/systems/effect_processor.py#L43-L173)
  - **Impact:** `move_player`/`teleport_player` leaves `hidden_in` pointing to old-room containers; `move_npc` ignores missing NPCs, blocked paths, and event-triggered movement of `dialogue_partner`; `spawn_item` omits location validation; `update_object` mutates NPC `"state"` directly without `set_npc_state` and allows overwriting `"id"`; `quest_start`/`quest_complete`/`quest_fail` silently no-op on missing IDs.
  - **Fix:** Clear `hidden_in` on player move, validate NPC/location/quest targets, end dialogue when `dialogue_partner` moves, and route NPC `"state"` edits via `set_npc_state`.
- **S5-M3. `QuestManager` edge cases (`completion_stage`, asymmetric `exclusive_with`, save restore)**
  - **Location:** [quest_manager.py](../../engine/systems/quest_manager.py#L29-L161), [quest_manager.py](../../engine/systems/quest_manager.py#L228-L260)
  - **Impact:** `complete_quest` accepts invalid `completion_stage`; `exclusive_with` only reads outgoing links and mutates before failing peers; `load_save_data` allows `active` quests with `stage=None` or stale metadata on `inactive` quests; `_validate_outcome` ignores unknown outcomes when `"outcomes"` is omitted; `load_definitions` retains prior `states`.
  - **Fix:** Validate `completion_stage` in `stages`, enforce symmetric exclusivity, normalize save states, reject non-`None` outcomes without `"outcomes"`, and reset `self.states` on `load_definitions`.
- **S5-M4. `ObjectBehaviorSystem` two-way door asymmetry, lock/jam/void bypass & broken toggle/RNG math**
  - **Location:** [object_behavior.py](../../engine/systems/object_behavior.py#L30-L52), [rng.py](../../utils/rng.py#L18-L20)
  - **Impact:** Adjacent-room players across `linked_exit` doors miss behavior messages; locked, jammed, or `LOC_VOID` objects still toggle; multi-minute toggle uses "at least once" instead of odd-parity probability; `rng.chance(0.5)` returns `False` 100% of the time due to `randint(1, 100) <= percent`.
  - **Fix:** Check `is_connecting_door` for log visibility, skip locked/jammed/void objects, fix parity formula `((1 - (1 - 2*p)**m) / 2) * 100`, and use `random.random() * 100.0 < percent`.
- **S5-M5. `AcousticsSystem` non-monotonic tool cliff, inventory blindness & door default mismatch**
  - **Location:** [acoustics.py](../../engine/systems/acoustics.py#L49-L152)
  - **Impact:** `transmission < 0.5` causes `0.49` to boost to `0.94` while `0.50` drops to `0.50`; `_player_tool_bonus` skips open carried bags; `obj.get("is_open")` defaults closed while `Pathfinder`/`MovementHandler` default open; unclamped transmissions `> 1.0` break Dijkstra; parallel exits overwrite each other.
  - **Fix:** Use monotonic capped boost, check `_root_entity_and_location`, unify `is_open` default, clamp `[0.0, 1.0]`, and keep `max` parallel exit.
- **S5-M6. `AISystem` state-change `IndexError`, movement/dialogue bugs & noise memory leaks**
  - **Location:** [ai.py](../../engine/systems/ai.py#L131-L291)
  - **Impact:** `_act_patrol` crashes with `IndexError` when `set_npc_state` shortens `waypoints` and stalls if `target_location` is set with empty `path`; `move_npc` when already in `target_room_id` leaves old `path` active; `_handle_movement` fails to end dialogue when an NPC walks away, risks `KeyError` on void rooms, and fails on blocked first parallel exit; `_act_idle_nervous` consumes RNG even when player is elsewhere; `notify_noise` writes `last_noise_loc` to `"idle"`/`"disabled"` NPCs.
  - **Fix:** Modulo-clamp `waypoint_index`, clear path when already at target, end dialogue when partner leaves, check `any(...)` parallel exits, guard room check before RNG, and filter `notify_noise` by investigating behaviors.
- **S5-M7. `CraftingSystem` over-broad no-`items` matching, unvalidated `spawn_item` & first-match `station`**
  - **Location:** [crafting.py](../../engine/systems/crafting.py#L67-L117), [crafting.py](../../engine/systems/crafting.py#L188-L192)
  - **Impact:** Recipes omitting `"items"` match pairs where only one entity is relevant; `"spawn_item"` bypasses `schema.py`; `_find_entity_by_identifier` checks only the first matching `station` entity.
  - **Fix:** Require both interacting entities in `relevant` when `items` is omitted, validate `spawn_item`, and check `any(...)` reachable stations.
*(Cross-reference: Hardcoded German movement prepositions & simulation exception strings in `ai.py`, `effect_processor.py`, `quest_manager.py`, `crafting.py`, and `analysis.py` are tracked under **S1-M3**.)*

#### Low
- **S5-L1. `Pathfinder` $O(V^2)$ / $O(E \cdot |O|)$ cost & `get_direction_to` edge cases** ([pathfinder.py](../../engine/systems/pathfinder.py#L17-L64)) — Uses list copies in queue and rescans all objects per edge; `get_direction_to` returns `Texts.HERE` on void `start_room == target_room` and ignores parallel passability.
- **S5-L2. `CraftingSystem` raw IDs in error messages & failure prioritization** ([crafting.py](../../engine/systems/crafting.py#L60-L134)) — Interpolates `ingredient_id`/`tool_id`/`station_id` instead of `ATTR_NAME`, and always surfaces `failures[0]` instead of ranking actionable failures.
- **S5-L3. `AcousticsSystem` premature `0.01` attenuation cutoff & hop-limit pruning** ([acoustics.py](../../engine/systems/acoustics.py#L59-L96)) — Drops faint propagation before applying `volume > 1.0` sources and prunes equal-room shorter paths at `max_propagation_distance`.
- **S5-L4. `generate_future_matrix` visibility & `GameState.clone()` fidelity gaps** ([analysis.py](../../engine/analysis.py#L31-L58), [game_state.py](../../engine/game_state.py#L98-L435)) — Omits global non-origin events, delays `t=0` events under `silent=True`, and `clone()` drops runtime NPC overrides/dynamic events.
- **S5-L5. `utils/rng.py` `pick()` rejects non-`list` sequences** ([rng.py](../../utils/rng.py#L9-L15)) — Fails silently on tuples; accept `Sequence[T]` (excluding `str`/`bytes`).

#### Strengths (Step 5)
- Behavior tree nodes (`Selector`/`Sequence`/`Action`/`Condition`) remain stateless and safely reusable across NPCs.
- `Pathfinder` and `AcousticsSystem` consistently share `engine.access.get_exit_doors` for two-way doors, and `AcousticsSystem` prevents routing back through the listener room.
- `QuestManager` tracks non-duplicate stage history and cleanly enforces active-only transitions.

---

### Step 6: LLM Integration, Grounding & Dynamic Dialogue

#### Blockers
- **B1 (`S6-B1`). UI Deadlock / Freeze During LLM Network Calls Because `RLock` Remains Held Across `start_dialogue` and `give`**
  - **Location:** [dialogue_system.py](../../engine/systems/dialogue_system.py#L31-L44), [dialogue_system.py](../../engine/systems/dialogue_system.py#L197-L276), [action_dispatcher.py](../../engine/action_dispatcher.py#L67-L84), [dialogue.py](../../engine/handlers/dialogue.py#L39-L63), [inventory.py](../../engine/handlers/inventory.py#L308-L315), [main_gui.py](../../main_gui.py#L472)
  - **Impact:** `GameState.lock` (`RLock`) is acquired at recursion depth 1 in `ActionDispatcher.dispatch` (and `DialogueHandler.step`). Calling `print_dialogue` enters and exits `lock` at depth `2 -> 1`, so **`game.lock` remains held across the entire blocking `LLMBridge.call()`** (up to 32s–64s+). The GUI main thread immediately blocks on `self.game.get_snapshot()`, freezing rendering, spinner animation, and window close under default `llm_enabled: true`.
  - **Fix:** Release `game.lock` before calling `DialogueSystem.print_dialogue` from `talk` and `give` (splitting handlers into locked prep, unlocked LLM call, locked post-effects, or returning a pending dialogue call to run after `dispatch` exits `with game.lock:`).

#### High
- **S6-H1. `LLMBridge._post_completion` converts JSON `content: null` into literal `"None"` & crashes on unexpected JSON shapes**
  - **Location:** [llm_bridge.py](../../engine/llm_bridge.py#L155-L168)
  - **Impact:** `str(choices[0]["message"]["content"])` converts JSON `null` to `"None"`, bypassing fallback and printing `"None"` in-game; non-dict JSON bodies or non-dict `choices[0]`/`message` raise uncaught `AttributeError`/`TypeError`, killing the worker thread.
  - **Fix:** Validate `dict`/`list`/`str` types explicitly before extraction, return `None` when `content` is not a non-empty string, and catch `(AttributeError, TypeError)` safely.
- **S6-H2. Cooldown circuit-breaker bypassed in single-provider (default) mode, when all providers are down, and keyed only by `url`**
  - **Location:** [llm_bridge.py](../../engine/llm_bridge.py#L29), [llm_bridge.py](../../engine/llm_bridge.py#L158-L167), [llm_bridge.py](../../engine/llm_bridge.py#L208-L218)
  - **Impact:** Default `data/config.json` has `len(chain) == 1`, bypassing the `if len(chain) > 1:` cooldown check completely; when all providers are cooled down, `if healthy:` falls back to retrying all dead servers; keying by `url` alone shares/clears cooldowns across different models on the same host.
  - **Fix:** Key `_unreachable_until` by `(url, model)` under a lock, filter `chain` unconditionally, fast-return `None` when no provider is healthy, and reset cooldowns when switching AI models in `main_gui.py`.
- **S6-H3. `DialogueSystem._record_history_turn` breaks `user`/`assistant` alternation (Gemma HTTP 400 risk) & bypasses turn-1 injection defenses**
  - **Location:** [dialogue_system.py](../../engine/systems/dialogue_system.py#L43), [dialogue_system.py](../../engine/systems/dialogue_system.py#L167-L182), [llm_bridge.py](../../engine/llm_bridge.py#L187-L194)
  - **Impact:** Greetings and `give` reactions append lone `assistant` turns, yielding `[system, assistant, user]` or consecutive `assistant` messages rejected with HTTP 400 by strict Jinja chat templates (`gemma4:12b`). Furthermore, `_record_history_turn` stores raw unclipped, multiline `user_text` without stripping chat-template control tokens (`<end_of_turn>`, `<|im_end|>`), bypassing turn-1 prompt-injection bounds on turn 2+.
  - **Fix:** Enforce paired/alternating `(user, assistant)` history turns (keep greetings in context or pair safely), and sanitize/clip/frame stored `user_text` and `assistant_text`.
- **S6-H4. `sanitize_reply` substring marker checks cause false positives on normal dialogue and `C.O.R.E.` replies**
  - **Location:** [llm_grounding.py](../../engine/systems/llm_grounding.py#L46-L57), [llm_grounding.py](../../engine/systems/llm_grounding.py#L296-L298)
  - **Impact:** Unbounded substring checks match `"was an air leak"` (`"as an ai"`), `"als Kind"`/`"als Kiste"` (`"als ki"`), and reject valid `C.O.R.E.` in-universe self-references, while missing `"ich bin eine ki"`, `"i'm an ai"`, and `<start_of_turn>`/`<end_of_turn>`.
  - **Fix:** Use word-boundary refusal regexes, detect template tokens, and allow in-universe AI phrasing when not paired with refusal boilerplate.
- **S6-H5. `preserves_core_facts` misses corrupted numbers/units/codes & falsely rejects German decimals**
  - **Location:** [llm_grounding.py](../../engine/systems/llm_grounding.py#L44), [llm_grounding.py](../../engine/systems/llm_grounding.py#L306-L308)
  - **Impact:** `_DIGIT_GROUP` (`\d+`) matches `"1"` inside `"10"`/`"21"`, splits `"1.50"` into `["1", "50"]` (passing `"150 kg"` while rejecting `"1,5 kg"`), ignores swapped codes (`"4B"` -> `"4A"`), units (`kg` -> `g`), signs (`-98.4`), multiplicity, and extra invented numbers.
  - **Fix:** Extract normalized numeric/unit multisets (normalizing `,`/`.` and trailing fractional zeros) and alphanumeric codes (`4B`, `MK-1`) with boundaries, rejecting missing or newly fabricated numeric tokens.

#### Medium
- **S6-M1. `build_world_context` leaks German tags into English prompt & breaks room text while hidden** — [llm_grounding.py](../../engine/systems/llm_grounding.py#L87-L94), [llm_grounding.py](../../engine/systems/llm_grounding.py#L173-L175): Uses German `Texts.direction_name` and `render_room_desc` (`[OFFEN]`, German elevation note), deletes `{obj_id}` placeholders instead of resolving them when `game.hidden_in` is set, and still tells the NPC `"the player"` and carried items are visible while hidden.
- **S6-M2. `build_world_context` omits two-way doors, nested visible items, object states/levels, destination rooms & duplicates local NPCs for `remote_comms`** — [llm_grounding.py](../../engine/systems/llm_grounding.py#L129-L213): `objects_here`/`player_items` skip `get_connecting_doors` and open-container contents; objects omit `broken`/`sabotaged`/`level`; `remote_targets` includes NPCs already listed locally; completed/failed quest outcomes are omitted.
- **S6-M3. `LLMBridge.resolve_providers` drops `api_url`/`model`/`api_key` (including GUI override) when `llm_providers` is set & mishandles empty env vars** — [llm_bridge.py](../../engine/llm_bridge.py#L37-L122): Explicit `model` selection in the GUI start menu is ignored if `llm_providers` is configured; exported empty env vars override defaults to `""`.
- **S6-M4. `LLMBridge.list_available_models` & `_build_ollama_tags_url` edge cases** — [llm_bridge.py](../../engine/llm_bridge.py#L263-L333): Non-JSON HTTP 200 or empty `/v1/models` returns `(True, [])` prematurely without checking `/api/tags`; `_build_ollama_tags_url` strips reverse-proxy base paths; `_build_models_url` leaves trailing slashes.
- **S6-M5. `sanitize_reply` truncation breaks on `"Dr. "` abbreviations & quote/prefix ordering corrupts text** — [llm_grounding.py](../../engine/systems/llm_grounding.py#L291-L303): `max(cut.rfind(". "), ...)` truncates `"Dr. Thorne ..."` to `"Dr."`; stripping `npc_name:` before outer quotes fails on `"Dr. Sato: ..."`; asymmetric `.strip(...)` drops legitimate trailing single/closing quotes.
- **S6-M6. `InventoryHandler.give` & `GameState.deserialize_state` leak previous NPC `_conversation_history`** — [inventory.py](../../engine/handlers/inventory.py#L308-L315), [game_state.py](../../engine/game_state.py#L416-L417): Switching partner via `give` or loading a save retains prior conversation history.
- **S6-M7. Missing post-lock state validation in `DialogueSystem` & redundant double validation** — [dialogue_system.py](../../engine/systems/dialogue_system.py#L76-L108), [dialogue_system.py](../../engine/systems/dialogue_system.py#L230-L289): `handle_selection`/`handle_fallback` apply effects and log even if `dialogue_partner` changed while unlocked; `resolve_providers` and `_validate_llm_reply` execute twice per call.
- **S6-M8. `_known_facts_for_npc` omits `default` guidance hints & disabled NPCs are sent to LLM** — [dialogue_system.py](../../engine/systems/dialogue_system.py#L163-L165), [dialogue_system.py](../../engine/systems/dialogue_system.py#L203-L275): `"waiting"` NPCs lacking topics lose their authored `default` hints in LLM free-text mode, while `"disabled"` bots (e.g. shut-down Rusty) hold LLM conversations.

#### Low
- **S6-L1. Unbounded total prompt/history token budget** ([llm_grounding.py](../../engine/systems/llm_grounding.py#L29-L33), [llm_grounding.py](../../engine/systems/llm_grounding.py#L239)) — `personality` is unclipped and there is no cumulative cap across `WORLD FACTS` + 8 history turns.
- **S6-L2. `LLMBridge` URL logging hygiene, silent `ConnectionError` & stale `check_availability`** ([llm_bridge.py](../../engine/llm_bridge.py#L160-L167), [llm_bridge.py](../../engine/llm_bridge.py#L232-L260)) — Query params/userinfo in URLs log unredacted; `ConnectionError` leaves zero debug logs; unused `check_availability` lacks API keys and `/api/tags`.
- **S6-L3. Minor `DialogueSystem` & `DialogueHandler` ergonomics** ([dialogue_system.py](../../engine/systems/dialogue_system.py#L257-L286), [dialogue.py](../../engine/handlers/dialogue.py#L38-L82)) — `DIALOGUE_THINKING` permanently pollutes log exports even when offline; empty-text `default` dicts skip `DIALOGUE_CONFUSED`; `DialogueHandler.step` lowercases nouns before LLM free-text and substring topic matching (`"ablauf"` contains `"lauf"`) hijacks free-text questions.

#### Strengths (Step 6)
- Strict authoritative simulation boundary: the LLM cannot emit or invoke game effects, mutate state, or see hidden player `knowledge` / locked or `hidden: True` dialogue topics.
- API keys pass only in `Authorization` headers (supporting env vars) and are excluded from save files.
- Multi-stage provider fallback (`primary -> fallback -> deterministic`) integrates `response_filter` validation cleanly and grounds `remote_comms` NPCs to `game.location`.

---

### Step 7: GUI Architecture, Theming, UI Helpers & Authoring Tools

#### High
- **S7-H1. `main_gui.py` command worker race conditions, cross-chapter state corruption & silent thread crashes**
  - **Location:** [main_gui.py](../../main_gui.py#L185-L209), [main_gui.py](../../main_gui.py#L291), [main_gui.py](../../main_gui.py#L414-L437)
  - **Impact:** `submit_command` does not reject overlapping workers, binds `self.game`/`self.parser` dynamically across chapter loads, `load_game_chapter` resets `is_processing=False` without draining stale `"DONE"` tokens from `result_queue`, and `worker()` only catches 4 exception types (leaving `AttributeError`/`IndexError`/`OSError` uncaught).
  - **Fix:** Guard `if self.is_processing: return`, bind local `(game, parser, session_id)` into `worker()`, tag queue completions with `session_id`, widen catch to `Exception` with error logging, and read `game_over` from `get_snapshot()`.
- **S7-H2. Ollama model-probe race hijacks menu navigation & can freeze `"ai_checking"`**
  - **Location:** [main_gui.py](../../main_gui.py#L446-L453), [main_gui.py](../../main_gui.py#L889-L917)
  - **Impact:** Cancelling `"ai_checking"` via `ESC` does not discard the in-flight probe; up to 4s later, `_apply_ollama_check_result` yanks the user from `"main"`/`"load_game"` back to `"ai_setup"`. Furthermore, `start_ollama_check`'s worker has no `try/except`, risking an infinite `"ai_checking"` spinner.
  - **Fix:** Tag probes with an incrementing `_ollama_probe_id`, wrap worker in `try/except Exception`, and ignore stale or cancelled results.
- **S7-H3. Cross-platform clipboard bugs: Linux `xclip` 1s UI hang, Tkinter X11 false positive, Windows mojibake / `UnicodeEncodeError` crash**
  - **Location:** [engine/ui/config.py](../../engine/ui/config.py#L61-L110) (`copy_to_clipboard`)
  - **Impact:** (1) On Linux, `capture_output=True` holds stdout/stderr pipes open on `xclip`'s background owner child, causing a guaranteed 1s freeze and `TimeoutExpired` failure. (2) Tkinter `root.destroy()` immediately drops X11 selection ownership while returning `True`. (3) On Windows, `clip` with `text=True` encodes cp1252 against OEM cp850 (corrupting umlauts) and crashes on unencodable Unicode (`UnicodeEncodeError` uncaught).
  - **Fix:** Use `stdout=DEVNULL, stderr=DEVNULL` on Linux (gating `wl-copy` on `WAYLAND_DISPLAY`), encode `"utf-16"` bytes on Windows catching `ValueError`, add `pbcopy` on macOS, and remove the transient Tkinter X11 false-positive path.
- **S7-H4. `RichTextRenderer.parse_and_wrap` corrupts punctuation spacing around tags, deletes `<...>` text, strips indentation & mis-wraps oversized words**
  - **Location:** [rich_text.py](../../engine/ui/rich_text.py#L39), [rich_text.py](../../engine/ui/rich_text.py#L65-L119)
  - **Impact:** `"Wort (<accent>Test</accent>)"` renders/copies as `"Wort ( Test )"`; `<Enter>` or `<a/b>` tokens are silently deleted and `</foo>` corrupts `color_stack`; leading/multiple spaces get `"raw": ""` (dropping indentation); oversized words emit empty `[]` lines and overflow `max_width`.
  - **Fix:** Preserve whitespace tokens explicitly (`re.findall(r"\S+|\s+", part)`), match strict known tags (rendering unknown `<...>` literally), preserve raw spaces, and add character-level wrapping fallback.
- **S7-H5. `tools/world_editor.py`: Global `<Delete>`/`<Up>`/`<Down>` bindings cause accidental room deletion during text editing**
  - **Location:** [world_editor.py](../../tools/world_editor.py#L146-L148)
  - **Impact:** Pressing `Delete` while editing `prop_name`/`prop_desc`/`prop_id` deletes the entire room without confirmation; `Up`/`Down` changes the Z-deck.
  - **Fix:** Scope canvas hotkeys to `self.canvas` (or ignore text/entry widgets) and add delete confirmation.
- **S7-H6. `tools/world_editor.py`: Silent data loss of v6.0 chapter fields & cross-file `extra_data` contamination**
  - **Location:** [world_editor.py](../../tools/world_editor.py#L33-L38), [world_editor.py](../../tools/world_editor.py#L170-L222)
  - **Impact:** Saving drops `theme`, `asset_dir`, `common_module`, `settings`, `links`, `matrix`, `vocabulary`, and `module_id`; opening a file that omits `quests`/`events`/`combinations`/`narrative_matrix` retains the previous file's data; `selected_node` is not reset on load.
  - **Fix:** Preserve arbitrary top-level config keys cleanly reset per file load, reset `selected_node`, and validate via `validate_game_config`.
- **S7-H7. `tools/world_editor.py`: Canvas right-click panning desynchronizes hit-testing, dragging & room placement**
  - **Location:** [world_editor.py](../../tools/world_editor.py#L528-L566)
  - **Impact:** `_on_canvas_pan` uses `scan_mark`/`scan_dragto` while click/drag handlers use widget `event.x`/`event.y` without `canvasx`/`canvasy`, breaking selection and placement after panning.
  - **Fix:** Convert coordinates via `canvasx`/`canvasy` or pan via `offset_x`/`offset_y` + `_redraw()`.
- **S7-H8. `tools/sim_viewer.py`: Default `"deep_zero"` module renders completely stacked at `(400, 300)` & Z-levels are ignored**
  - **Location:** [sim_viewer.py](../../tools/sim_viewer.py#L40-L42), [sim_viewer.py](../../tools/sim_viewer.py#L92-L110) *(also explains missing `_editor` coords in `deep_zero`)*
  - **Impact:** `deep_zero` chapters lack `_editor` coordinates, stacking every room and edge onto one pixel; `test_lab` multi-Z decks (`central_hub`, `upper_deck`, `lower_deck`) also overlap identically.
  - **Fix:** Add an automatic BFS/grid fallback layout from `exits` when `_editor` is missing, plus Z-level filtering or projection.
- **S7-H9. `tools/validator.py`: Missing quest state-graph validation (`validate_quest_state_graph`)**
  - **Location:** [validator.py](../../tools/validator.py#L23-L68)
  - **Impact:** Broken quest graphs (unreachable stages, infinite loops, asymmetric `exclusive_with`, invalid `quest_state` refs) pass `validator.py --all` with exit code `0`.
  - **Fix:** Call `validate_quest_state_graph(config)` inside `validate_integrity()` and fail on errors.

#### Medium
- **S7-M1. `main_gui.py` log clipping bleed, selection clamping, double `"> > "` copy prefix & button/menu overlaps** — [main_gui.py](../../main_gui.py#L244-L315), [main_gui.py](../../main_gui.py#L572-L791), [main_gui.py](../../main_gui.py#L1254-L1296): Missing `set_clip(rect)` bleeds logs into header; clamped `my` selects lines when clicking header/input; copying prepends `"> "` twice and leaks markup tags while dropping `"error"` logs; `available_text_width` isn't clipped and `btn_x` double-counts `rect.x`; narrow windows compute negative menu button widths.
- **S7-M2. `main_gui.py` per-frame full log re-wrapping & uncached `smoothscale()` on 6–7 MB PNGs** — [main_gui.py](../../main_gui.py#L594), [main_gui.py](../../main_gui.py#L745-L792): Re-scales multi-megapixel room/portrait images and re-wraps the entire log history at 30 FPS.
- **S7-M3. `main_gui.py` save-load from start menu forces LLM off, double-loads chapter & mutates state on failure** — [main_gui.py](../../main_gui.py#L925-L964): Calls `StoryLoader.load_chapter` twice, overrides `llm_enabled_override = False`, and commits global theme/assets/`self.game` before verifying `deserialize_state(data)`.
- **S7-M4. `main_gui.py` UI responsiveness, stale acoustic HUD, abrupt `sys.exit(1)` & `VIDEORESIZE` edge cases** — [main_gui.py](../../main_gui.py#L157-L336), [main_gui.py](../../main_gui.py#L666-L673): Blocks `Ctrl+C`/scroll during `is_processing`; scans all history for 7 German acoustic substrings so HUD indicator never clears and breaks in `"en"`; calls `sys.exit(1)` without `pygame.quit()`; resize drops fullscreen and lacks minimum bounds.
- **S7-M5. `engine/theme.py` global mutable state, unvalidated overrides & `"color_panel"` naming mismatch** — [theme.py](../../engine/theme.py#L12-L197): Mutating 25 module globals leaks across tests/callers; `_parse_color` crashes on invalid hex or out-of-range channels; `"color_panel"` vs `COLOR_PANEL_BG` mismatch ignores overrides; `cursor_blink_speed=0` causes `ZeroDivisionError` in `main_gui.py:838`.
- **S7-M6. `engine/ui/assets.py` eager `mkdir()` & `.convert_alpha()` crash without video mode** — [assets.py](../../engine/ui/assets.py#L36-L72): Creates empty directories or fails with `PermissionError` on read-only installs; crashes if called before display init; fails when `img_id` already has a file extension.
- **S7-M7. `tools/world_editor.py` severe v3.0→v6.0 schema drift, rename bugs & broken entity workflows** — [world_editor.py](../../tools/world_editor.py#L14-L699): Cannot edit modern attributes (`linked_exit`, `locked_msg`, `remote_comms`, `states`, `acoustics`, `climb_targets`, `data/modules/`); room rename omits `_rebuild_links()`, allows empty ID, and leaves orphaned event/waypoint/exit refs; cancelling `+ Item`/`+ NPC` keeps dummy entries; deleting a container orphans children; unclamped zoom hits 0pt font jump.
- **S7-M8. `tools/validator.py` & `tools/sim_viewer.py` direct execution `ModuleNotFoundError` & validation/viewer gaps** — [validator.py](../../tools/validator.py#L7-L106), [sim_viewer.py](../../tools/sim_viewer.py#L7-L86): Running `python tools/*.py` directly fails import resolution; `validator.py` omits `{placeholder}` checks, `load_chapter` targets, `theme`, `acoustics`, `waypoints`, `key_id`, `linked_exit`; `sim_viewer.py` opens Pygame before loading data, ignores click-to-seek on slider, and crashes (`IndexError`) on empty timelines.

#### Low
- **S7-L1.** Dead `show_all_logs_in_main` (`F1`) toggle in [main_gui.py](../../main_gui.py#L118) (assigned, never read).
- **S7-L2.** Module-level import-time `load_system_config()` side effects in [main_gui.py](../../main_gui.py#L41-L44).
- **S7-L3.** Default `llm_url` drift (`http://localhost:1234/v1/chat/completions` in [engine/ui/config.py](../../engine/ui/config.py#L33) vs `127.0.0.1:11434` in `LLMBridge` & `data/config.json`) + uncaught `AttributeError` on non-dict `config.json`.
- **S7-L4.** Static `RichTextRenderer.color_map` snapshotted once at `__init__` ([rich_text.py](../../engine/ui/rich_text.py#L24-L38)).
- **S7-L5.** Emoji glyphs (`🛡`, `🔊`, `🤫`, `👤`, `🎯`, `📋`) risk tofu rendering under Linux `SDL_ttf` ([main_gui.py](../../main_gui.py#L632-L722)).
- **S7-L6.** Hardcoded German UI strings in [main_gui.py](../../main_gui.py#L1109-L1384) ignore `config["game"]["language"]`.
- **S7-L7.** Unused `COL_NODE_ACTIVE` and missing CLI options (`--minutes`, `--step`) in [sim_viewer.py](../../tools/sim_viewer.py#L16).

#### `main_gui.py` Refactoring Blueprint (1,434 LOC → Focused Modules)
Extract `GameGUI`'s 6 mixed responsibilities into `engine/ui/`:
1. `engine/ui/session_controller.py` (~180 LOC): `GameState`/parser lifecycle, chapter loading/transfer, serialized `CommandRunner` + `OllamaProbeRunner` with `session_id`/`request_id` cancellation tokens.
2. `engine/ui/start_menu.py` (~300 LOC): `main` / `ai_checking` / `ai_setup` / `load_game` views and events.
3. `engine/ui/scene_header.py` (~180 LOC): Adaptive Ambiance Deck, cached scaled surfaces, badges, exits, acoustic/NPC/quest strips, clipped copy button.
4. `engine/ui/log_pane.py` (~180 LOC): Cached wrapped rows, `set_clip`-guarded rendering, bounded selection, scrollbar, clean clipboard serialization.
5. `engine/ui/input_bar.py` (~110 LOC): Input buffer, cursor blink, command history, editing shortcuts.
6. `main_gui.py` (~180 LOC): CLI args, display/event loop, overlay orchestration, injected `Theme`.

#### Strengths (Step 7)
- Headless testability via `SDL_VIDEODRIVER=dummy` covers start menu flows, save loading, theme switching, and rendering in CI.
- Module-scoped `asset_dir` and `theme` plumbing cleanly adapt UI palettes and images per chapter/module.
- The adaptive header avoids placeholder boxes when room images are omitted.

---

### Step 8: Content Modules & Test Suite Coverage

#### High
- **S8-H1. Episode 3 finale puzzle completely skippable in 3 commands + quest state bugs**
  - **Location:** [ep3_reactor_core/items.py](../../data/modules/deep_zero/chapters/ep3_reactor_core/items.py#L192-L204), [ep3_reactor_core/events.py](../../data/modules/deep_zero/chapters/ep3_reactor_core/events.py#L67-L94)
  - **Impact:** `COMBINATIONS[1]` (`use tool_omni control_console`) does not require `core_cooled`, allowing immediate victory in 3 commands (`o`, `benutze omni mit konsole`) while skipping gloves, security gate, chip, cryo canister, ladder, and cooling manifold. Solving before talking to Sato leaves `reactor_overdrive` `"inactive"` through victory, and cooling after stabilizing regresses stage `3 -> 2`.
  - **Fix:** Gate `COMBINATIONS[1]` on `all([core_cooled, not core_stabilized])`, add monotonic `transitions` + `quest_start` safety, and add negative tests.
- **S8-H2. Episode 2 double puzzle bypass: Elevation bypass (`level: 1` reachable from floor) & `pressure_valve` skippable**
  - **Location:** [ep2_habitat_sector/items.py](../../data/modules/deep_zero/chapters/ep2_habitat_sector/items.py#L184-L249), [ep2_habitat_sector/events.py](../../data/modules/deep_zero/chapters/ep2_habitat_sector/events.py#L63-L82)
  - **Impact:** `steam_pipe` and `pressure_valve` sit at `level: 1`, which `is_directly_reachable` (`upward_reach=1`) reaches directly from floor `elevation: 0` without climbing `catwalk_ladder`. Additionally, `sealant_tape + steam_pipe` omits `valve_calibrated` and unconditionally resolves `dr_vance -> relieved`, skipping `pressure_valve` and allowing stage `2 -> 1` regression.
  - **Fix:** Raise catwalk/pipe/valve elevation to `2`, gate `"relieved"` via a condition event on `all([valve_calibrated, steam_fixed])`, add monotonic `transitions`, and assert ground-level rejection in tests.
- **S8-H3. Unreachable authored dialogue topics in all four chapters (`solution` in Ep1–Ep3 + `sabotage_report` in `test_lab`)**
  - **Location:** [ep1_deep_zero/npcs.py](../../data/modules/deep_zero/chapters/ep1_deep_zero/npcs.py#L19-L35), [ep2_habitat_sector/npcs.py](../../data/modules/deep_zero/chapters/ep2_habitat_sector/npcs.py#L20-L43), [ep3_reactor_core/npcs.py](../../data/modules/deep_zero/chapters/ep3_reactor_core/npcs.py#L19-L44), [sandbox/npcs.py](../../data/modules/test_lab/chapters/sandbox/npcs.py#L147-L155)
  - **Impact:** In `ep1`/`ep2`/`ep3`, picking `"problem"` simultaneously learns `ep{1,2,3}_quest_started` and switches the NPC to `"waiting"`, stranding the `"solution"` topic (containing key puzzle guidance) unreachable in the prior state. In `test_lab`, `evaluator_droid`'s `sabotage_report` sets `"hidden": True`, which `DialogueSystem.get_visible_topics` skips regardless of `sabotage_plan_uncovered`.
  - **Fix:** Move `solution` topics into `"waiting"` (or delay state transition until `solution`), and remove `"hidden": True` from `sabotage_report`.
- **S8-H4. Content-side inverted `direction_text` strings & closed-door-bypassing `acoustics` entries in `rooms.py`**
  - **Location:** [ep1_deep_zero/rooms.py](../../data/modules/deep_zero/chapters/ep1_deep_zero/rooms.py#L19-L64), [ep2_habitat_sector/rooms.py](../../data/modules/deep_zero/chapters/ep2_habitat_sector/rooms.py#L19-L74), [ep3_reactor_core/rooms.py](../../data/modules/deep_zero/chapters/ep3_reactor_core/rooms.py#L22-L75), [sandbox/rooms.py](../../data/modules/test_lab/chapters/sandbox/rooms.py#L25-L102) *(engine root cause cross-referenced to **S5-H4**)*
  - **Impact:** `ep2` (`living_commons -> crew_cabin_thorne`: `0.4`) and `ep3` (`reactor_bridge -> coolant_depot`: `0.5`) specify `acoustics` values exceeding `ACOUSTIC_CLOSED_DOOR = 0.2`, bypassing closed doors; `ep2/rooms.py:73` (`hydroponics_bay`) and `ep3/rooms.py:74` (`reactor_chamber`) invert `direction_text` relative to listener perspective (saying `"hinter der Biosphären-Tür"` / `"aus dem Reaktorkern"` when listening *from* those rooms).
  - **Fix:** Remove exit-duplicating `acoustics` entries or align them with wall-vs-door semantics, and fix the two inverted `direction_text` labels.
- **S8-H5. E2E tests bypass dialogue/constraints & multiple unit tests pass without exercising claimed behavior**
  - **Location:** [tests/test_engine.py](../../tests/test_engine.py#L89-L98), [tests/test_engine.py](../../tests/test_engine.py#L270-L621), [tests/test_systems.py](../../tests/test_systems.py#L108-L178), [tests/test_systems.py](../../tests/test_systems.py#L695-L705)
  - **Impact:** E2E tests trigger quests/rewards via raw internal events and teleportation (masking S8-H1, S8-H2, S8-H3); `test_player_tool_bonus_amplifies_faint_sound` tests open-air exits (`0.9`) with `assertGreaterEqual` where tool boost never runs; `test_parser_handles_short_direction_and_hyphenated_commands` parses zero hyphenated commands under `silent=True`; `test_pending_interaction_and_disambiguation_forwarding` never tests `disambiguation`; `test_mutually_exclusive_quests_auto_fail_and_block` skips blocking check; `test_state_graph_validator_on_chapters_and_broken_graphs` checks only `ep0`.
  - **Fix:** Drive E2E walkthroughs via real commands/dialogue/negative assertions, assert `assertGreater` across a closed door for acoustic boost, test real hyphenated commands, and complete missing assertions across all 4 chapters.
- **S8-H6. Headless GUI & clipboard tests depend on real OS clipboard, spawn unjoined threads & leak `SDL_VIDEODRIVER`**
  - **Location:** [tests/test_systems.py](../../tests/test_systems.py#L944-L1085)
  - **Impact:** `test_headless_game_gui_lifecycle_and_selection` fails in pure headless Linux environments lacking X11/Wayland/Tk and mutates developer clipboards; `GameGUI` tests spawn unjoined `"look"` worker threads before `pygame.quit()`; `os.environ["SDL_VIDEODRIVER"]` leaks globally.
  - **Fix:** Mock `copy_to_clipboard` in GUI tests (testing platform commands via mocked `subprocess.run`), await `result_queue` `"DONE"`, use `patch.dict(os.environ, ...)`, and wrap `pygame.quit()` in `try/finally`.
- **S8-H7. Critical test coverage gaps across core engine subsystems, schema contract, guard AI & tools**
  - **Location:** [tests/test_engine.py](../../tests/test_engine.py), [tests/test_systems.py](../../tests/test_systems.py)
  - **Impact:** Zero coverage for: `ActionDispatcher._handle_disambiguation`, `Resolver` errors/ambiguity/fuzzy matching, the entire `guard` AI tree (`_act_patrol`, `notify_noise`, `_act_investigate_noise`, `_act_greet_player`), 44 of ~45 `validate_game_config` rules, `DialogueHandler` topic selection/exit/non-LLM fallback, `close`/`wait`/`drop`/`take all`/`save`/`load`/`oracle`/`journal`/`help`/`fix` on `STATE_SABOTAGED`, crafting failure codes (`blueprint`/`tools`/`result_exists`/`station`), `tools/validator.py`, `tools/sim_viewer.py`, `tools/world_editor.py`, and `utils/rng.py`.
  - **Fix:** Add targeted unit and negative-contract suites covering each missing subsystem and tool.

#### Medium
- **S8-M1. Room-description-to-object inconsistencies, mis-typed doors (`TYPE_FIXTURE`), stale text & shaft climb bypass** — [ep1/rooms.py](../../data/modules/deep_zero/chapters/ep1_deep_zero/rooms.py#L56-L63), [ep2/rooms.py](../../data/modules/deep_zero/chapters/ep2_habitat_sector/rooms.py#L30-L73), [ep2/items.py](../../data/modules/deep_zero/chapters/ep2_habitat_sector/items.py#L50-L59), [ep2/items.py](../../data/modules/deep_zero/chapters/ep2_habitat_sector/items.py#L146-L154), [ep3/items.py](../../data/modules/deep_zero/chapters/ep3_reactor_core/items.py#L62-L71), [ep3/rooms.py](../../data/modules/deep_zero/chapters/ep3_reactor_core/rooms.py#L50), [sandbox/items.py](../../data/modules/test_lab/chapters/sandbox/items.py#L372), [sandbox/rooms.py](../../data/modules/test_lab/chapters/sandbox/rooms.py#L91-L94): Missing bulkhead objects in `ep1` and `ep2`, missing climbable `Trittleiter` in `test_lab` `upper_deck`, `airlock_door` and `radiation_blast_door` typed `TYPE_FIXTURE` (cannot be closed), `locker` described as magnetically locked while `is_open: True`, static `{cryo_canister}` in `coolant_depot` after pickup, stale `maintenance_shaft` desc post-shutdown + climb bypass from floor.
- **S8-M2. `test_lab` eavesdropping passive auto-spoiler, unreachable recipe & `core_calibration` regression** — [sandbox/events.py](../../data/modules/test_lab/chapters/sandbox/events.py#L87-L169), [sandbox/items.py](../../data/modules/test_lab/chapters/sandbox/items.py#L437-L547): Carrying `amplifying_glass` triggers passive sabotage eavesdropping in `central_hub` (`use_player_tools=True` default in `EventManager._execute_event`), bypassing `listen` & `investigate_sabotage`; `COMBINATIONS[8]` (`amplifying_glass + soundproof_door` open) is unreachable after `anteroom_door` locks; `core_calibration` lacks `transitions` so out-of-order steps regress stages.
- **S8-M3. `C.O.R.E.` cross-episode narrative leakage & 9 of 12 authored `deep_zero` assets unlinked** — [common/npcs.py](../../data/modules/deep_zero/common/npcs.py#L70-L99), `data/modules/deep_zero/assets/images/`: `core_ai`'s `mission` & `status` statically leak ep2/ep3 NPCs/crises into ep1 and post-stabilization ep3; `face_aris_tired.png`, `face_aris_alert.png`, `face_val_stern.png`, and all 6 `scifi_*.png` room backgrounds exist on disk without being linked in `ep1`–`ep3`.
- **S8-M4. `test_codebase_hygiene_and_type_annotations` `.venv/` footgun & missing checks** — [tests/test_engine.py](../../tests/test_engine.py#L642-L681): Does not exclude `.venv`/`venv`/`env`/`build`/`dist` (failing if a local venv exists), and does not enforce `from __future__ import annotations`, forbidden Python 3.11+ `typing` imports, or German-string centralization.

#### Low
- **S8-L1. Non-consumed single-use items, stale post-puzzle descriptions, contradictory Ep3 quest init & missing bot personas** — `sealant_tape` & `cryo_canister` lack `"ingredients"` consumption; `information_screen`/`control_console` keep critical warning text after completion; `ep3` `event_quest_start` starts `reactor_overdrive` at stage `0` and immediately jumps to `1`; `rusty`, `scrubber`, `aegis`, and all `test_lab` bots omit `"personality"`; 5 progression flags omit episode prefixes.
- **S8-L2. Shared uncopied config dicts in `NarratrixEngineTests` & minor brittle test patterns** — [tests/test_engine.py](../../tests/test_engine.py#L40-L58), [tests/test_systems.py](../../tests/test_systems.py#L224-L427): Shared `cls.ep0`–`cls.ep3` passed without `deepcopy`; intro checked only on `ep1`; positional `npcs[0]` and `logs[-2]` assertions.

#### Strengths (Step 8)
- `test_lab` and `deep_zero` modules are cleanly isolated and backed by chained `ep1 → ep2 → ep3` and asset-isolation tests.
- `C.O.R.E.` (`common/npcs.py`) uses `remote_comms: True`, telemetry-style `personality` safe against AI meta-refusals, and valid `face_ai_calm`/`face_ai_glitch` portraits.
- `tests/test_systems.py` includes thorough stress tests for nested container physics, cyclic nesting, symmetric two-way doors, branching quest graphs, and the 3-stage LLM fallback chain.

---

## Part 4: Prioritized Remediation Roadmap

### Wave 0 (P0) — Blockers & Critical Gameplay Breaks
*Goal: Eliminate UI deadlocks, item/NPC destruction bugs, infinite recursion, broken crafting, and skippable campaign finales.*

| ID | Target | Work Summary | Effort | Verification |
| :--- | :--- | :--- | :---: | :--- |
| **W0-1** | `engine/action_dispatcher.py`, `handlers/{dialogue,inventory}.py`, `systems/dialogue_system.py` | **Fix B1:** Release `game.lock` before `print_dialogue` in `talk`/`give`; assert lock is not held before `LLMBridge.call`. | **M** | Threaded GUI/LLM test verifying `get_snapshot()` does not block while LLM HTTP call sleeps. |
| **W0-2** | `engine/handlers/mechanics.py` | **Fix B2 & B4:** Disallow `TYPE_FIXTURE`/`linked_exit` in `put`; block NPCs, doors, self-targets, and unchecked `in -> LOC_VOID` in `break_`; set safe default `damage=0`/`toughness=inf`. | **S** | Unit tests for `put` onto fixture rejection and `break_` safety on NPCs/doors. |
| **W0-3** | `engine/handlers/exploration.py`, `engine/systems/acoustics.py` | **Fix B3:** Route `_volume_through_neighbor` through public `AcousticsSystem.get_audibility_through_neighbor` enforcing `transmission > 0.01` before `tool_bonus`. | **S** | Test `lausche an schallschutztür mit glas` returns silence (`0.0`). |
| **W0-4** | `engine/systems/{event_manager,crafting}.py` | **Fix B5 & B6:** Add cycle/depth guard in `EventManager._execute_event`; resolve `AmbiguityError` for shared `resource_id` stacks (re-raise otherwise) in `CraftingSystem`. | **S** | Regression tests for cyclic repeatable events and multi-stack `resource_id` crafting. |
| **W0-5** | `data/modules/deep_zero/chapters/ep{1,2,3}*/`, `test_lab/.../npcs.py` | **Fix S8-H1, S8-H2, S8-H3:** Gate Ep3 `control_console` on `core_cooled`; raise Ep2 catwalk/pipe/valve to `level: 2` + gate on `valve_calibrated`; move `solution` topics into `"waiting"` and unhide `sabotage_report`. | **M** | Remove E2E test shortcuts and verify negative precondition + real dialogue paths pass. |

### Wave 1 (P1) — Concurrency, Persistence, Schema, LLM & UI Safety
*Goal: Harden thread safety, atomic save/load, contract validation, clipboard, and LLM guardrails.*

| ID | Target | Work Summary | Effort | Verification |
| :--- | :--- | :--- | :---: | :--- |
| **W1-1** | `engine/game_state.py`, `handlers/system.py` | **Fix S2-H1, S2-H4, S3-H8:** Make `deserialize_state` atomic + reset events/`_conversation_history`/`logs`; lock public `GameState` mutators/readers; handle non-dict save JSON + atomic save write. | **M** | Corrupt-save rollback test, concurrent snapshot stress test, non-dict JSON load test. |
| **W1-2** | `engine/schema.py`, `tools/validator.py`, `dialogue_system.py`, `inventory.py` | **Fix S2-H2, S2-H3, S7-H9:** Support `"effects"` in dialogue; complete `validate_game_config` runtime ref/payload checks; wire `validate_quest_state_graph` into `validator.py --all`. | **L** | Negative schema contract test matrix + `validator --all` passing with graph checks. |
| **W1-3** | `main_gui.py`, `engine/ui/config.py` | **Fix S7-H1, S7-H2, S7-H3:** Add `(session_id, request_id)` tokens to worker/Ollama probes; fix Linux `xclip` `DEVNULL` hang, Windows UTF-16 `clip`, and X11 Tkinter false positive. | **M** | Mocked `subprocess.run` clipboard tests (Linux/Win/macOS) + cancellation race tests. |
| **W1-4** | `engine/llm_bridge.py`, `engine/systems/{llm_grounding,dialogue_system}.py` | **Fix S6-H1..H5, S6-M5..M8:** Guard `content: null` & JSON types; fix single-provider/`(url, model)` cooldowns; enforce `user`/`assistant` role alternation & history sanitization; fix `sanitize_reply` word-boundary regexes + `"Dr. "` truncation + normalized `preserves_core_facts`. | **L** | Comprehensive unit tests for `null` content, Gemma alternation, `"was an air leak"`/`"als Kiste"`, and `"1,5 kg"`/`"150 kg"` cases. |

### Wave 2 (P2) — Simulation Fidelity, Parser Parity & Physics
*Goal: Align simulation physics, acoustics, AI behavior, RNG determinism, parsers, and episode transfer.*

| ID | Target | Work Summary | Effort | Verification |
| :--- | :--- | :--- | :---: | :--- |
| **W2-1** | `engine/systems/acoustics.py`, `data/modules/.../rooms.py` | **Fix S5-H4, S5-M5, S8-H4:** Fix listener hop direction & `acoustics` overrides over `ACOUSTIC_OPEN_AIR`; fix monotonic `tool_bonus`; fix inverted `direction_text` strings & door/wall entries. | **M** | Asymmetric/symmetric acoustic matrix tests + `assertGreater` tool boost test. |
| **W2-2** | `engine/systems/{ai,effect_processor,quest_manager,object_behavior}.py`, `engine/analysis.py`, `utils/rng.py` | **Fix S5-H1..H3, S5-H5..H7, S5-M1..M4, S5-M6:** Short-circuit `game_over`/`load_chapter`; pre-validate effect/craft atomicity; clear blocked guard noise & filter flee doors; fix `validate_quest_state_graph`, `generate_future_matrix` 1-min stepping, isolated `GameState.rng`, and `rng.chance`. | **L** | Guard AI patrol/noise tests, deterministic simulation clone test, and `rng.chance(0.5)` distribution check. |
| **W2-3** | `engine/parser/{spacy_parser,rule_based}.py`, `engine/resolver.py`, `engine/handlers/*.py` | **Fix S3-H1..H7, S3-M1..M8:** Unify parser vocab/VERBS/casing/`"?"`; centralize `Resolver.clean_args` & local-first matching; fix `climb` reachability, `use` state overwrite, `is_held_by_player`, `look` closed containers, `take all`, `put` ancestor physics, and unified `is_open` default. | **L** | Cross-parser parity matrix (`SpacyParser` vs `RuleBasedParser`) + disambiguation/container physics suite. |
| **W2-4** | `engine/ui/rich_text.py`, `engine/game_state.py`, `engine/story_loader.py` | **Fix S7-H4, S2-H5, S2-M1..M3:** Rewrite `RichTextRenderer` whitespace/tag preservation; fix episode transfer event/item/log continuity; harden `StoryLoader` JSON/module inference & `discover_modules`. | **M** | Rich-text punctuation/indentation tests + full `ep1 -> ep2 -> ep3` dropped-item/timed-event transfer tests. |

### Wave 3 (P3) — Architecture, Tooling, Assets & Test Hardening
*Goal: Eliminate technical debt, modernize authoring tools, wire authored assets, and close coverage gaps.*

| ID | Target | Work Summary | Effort | Verification |
| :--- | :--- | :--- | :---: | :--- |
| **W3-1** | `main_gui.py`, `engine/theme.py`, `engine/ui/*.py` | **Fix S7-M1..M6:** Split `main_gui.py` into 6 focused `engine/ui/` modules; add `set_clip`, image/log caching, immutable `Theme` dataclass, and read-only `AssetLoader`. | **L** | Headless GUI resize, clip, theme, and selection tests without OS clipboard side effects. |
| **W3-2** | `tools/{world_editor,sim_viewer,validator}.py` | **Fix S7-H5..H8, S7-M7..M8:** Fix editor `<Delete>` focus guard, v6.0 preservation, canvas panning & schema fields; add `sim_viewer` BFS/grid fallback & Z-levels; add `{placeholder}` checks to `validator.py`. | **L** | Round-trip editor load/save test on v6.0 JSON chapter + `sim_viewer`/`validator` smoke tests. |
| **W3-3** | `data/modules/deep_zero/`, `engine/strings.py`, `pyproject.toml`, `tests/` | **Fix S8-M1..M4, S8-H5..H7, S1-M1..M3, S2-M5:** Wire `deep_zero` portraits & `scifi_*.png` backgrounds; scope `C.O.R.E.` topics; localize/generalize `Texts` (`language: "en"` support); close handler/AI/schema test gaps; bump `pyproject.toml` to Python `3.10`; clean stale `data/chapters/`/`data/common/`. | **L** | Full test suite + `validator --all` + `ruff`/`mypy` clean pass across Python 3.10. |
