# Narratrix 6.0 — QS & Code Audit Report (Lighting & ConnectionSystem)

- **Date:** 2026-12-26
- **Repository:** `narratrix` (working tree post-Lighting & `ConnectionSystem` feature implementation)
- **Runtime Audited:** Python `3.10.19` (`/home/thorsten/miniconda3/envs/narratrix/bin/python`)
- **Audit Scope:** Full 8-step read-only evaluation across `engine/`, `main_gui.py`, `tools/`, `data/`, `docs/`, `tests/`, and `launch.py`

---

## Executive Summary

Narratrix 6.0 maintains clean separation between the simulation core (`engine/`), declarative chapter modules (`data/modules/`), optional NLP/LLM adapters, developer tools (`tools/`), and headless-capable GUI/regression suites. All **217/217 unit tests** and all **3 module validations (`deep_zero`, `maupiti`, `test_lab`)** pass on the baseline.

This audit evaluates the full codebase with special emphasis on the newly added **Lighting & Darkness** subsystem and the unified **Multi-Channel `ConnectionSystem`** (`connects_to` portals, windows, peepholes, item passing, AI sightlines, minimap edges, and LLM grounding). It identifies **0 Critical Blockers**, **11 High**, **14 Medium**, and **10 Low** unique findings.

### Baseline Gate Status

| Check / Gate | Command | Result | Notes |
| :--- | :--- | :---: | :--- |
| **Unit Test Suite** | `SDL_VIDEODRIVER=dummy python -m unittest discover tests` | **217 / 217 Passed** | Ran in `22.74s`; includes `test_lighting.py` (8), `test_connections.py` (6), and AST hygiene gate. |
| **Module Integrity Validator** | `python -m tools.validator --all` | **9 / 9 Chapters Passed** | Validates `deep_zero` (4), `maupiti` (4), and `test_lab` (1). |
| **AST & Engine Hygiene** | `test_codebase_hygiene_and_type_annotations` + AST scan | **Passed** | `0` missing `from __future__ import annotations`, `0` `print()` in `engine/`, `0` Python 3.11+ `typing` imports, `0` bare `except:`. |
| **Schema ↔ Runtime Parity** | `SUPPORTED_CONDITIONS` / `SUPPORTED_EFFECTS` scan | **Passed** | `26 / 26` conditions wired in `event_manager.py`; `29 / 29` effects wired in `effect_processor.py`. |
| **Git Index & Prompt Hygiene** | `git ls-files` + `llm_grounding.py` scan | **Passed** | `0` tracked `.pyc`/`__pycache__` files; `0` German prose in LLM system prompts. |

### Deduplicated Severity Summary (35 Unique Findings)

Cross-cutting issues are assigned one primary owner section and cross-referenced elsewhere so no finding is double-counted.

| Audit Scope | Blocker | High | Medium | Low | Total |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Step 1:** Automated Baseline & Code Hygiene | 0 | 0 | 0 | 0 | **0** |
| **Step 2:** Core Contracts, Loader & World State | 0 | 1 | 2 | 2 | **5** |
| **Step 3 & 4:** Access, Resolver, Parsers, Dispatcher & Handlers | 0 | 5 | 4 | 3 | **12** |
| **Step 5:** Deterministic Simulation Systems & Analysis | 0 | 4 | 4 | 2 | **10** |
| **Step 6:** LLM Integration, Grounding & Dialogue | 0 | 0 | 2 | 1 | **3** |
| **Step 7:** GUI Architecture, UI Helpers & Tooling | 0 | 0 | 1 | 1 | **2** |
| **Step 8:** Config, Authoring Docs & Test Coverage | 0 | 1 | 1 | 1 | **3** |
| **Total Unique Findings** | **0** | **11** | **14** | **10** | **35** |

---

## Part 1: Logical Breakdown of the Codebase

| # | Architectural Piece | Primary Files |
| :-: | :--- | :--- |
| **1** | **Core Contracts, Loader & State** | [constants.py](../../engine/constants.py), [schema.py](../../engine/schema.py), [strings.py](../../engine/strings.py), [story_loader.py](../../engine/story_loader.py), [game_state.py](../../engine/game_state.py) |
| **2** | **Spatial Access, Portals & Resolution** | [access.py](../../engine/access.py), [connections.py](../../engine/systems/connections.py), [resolver.py](../../engine/resolver.py) |
| **3** | **Parsing & Command Dispatch** | [rule_based.py](../../engine/parser/rule_based.py), [spacy_parser.py](../../engine/parser/spacy_parser.py), [action_dispatcher.py](../../engine/action_dispatcher.py) |
| **4** | **Player Action Handlers** | [common.py](../../engine/handlers/common.py), [exploration.py](../../engine/handlers/exploration.py), [movement.py](../../engine/handlers/movement.py), [inventory.py](../../engine/handlers/inventory.py), [mechanics.py](../../engine/handlers/mechanics.py), [dialogue.py](../../engine/handlers/dialogue.py), [orders.py](../../engine/handlers/orders.py), [system.py](../../engine/handlers/system.py) |
| **5** | **Simulation Systems & Analysis** | [acoustics.py](../../engine/systems/acoustics.py), [pathfinder.py](../../engine/systems/pathfinder.py), [ai.py](../../engine/systems/ai.py), [event_manager.py](../../engine/systems/event_manager.py), [effect_processor.py](../../engine/systems/effect_processor.py), [quest_manager.py](../../engine/systems/quest_manager.py), [narrative_tree.py](../../engine/systems/narrative_tree.py), [crafting.py](../../engine/systems/crafting.py), [object_behavior.py](../../engine/systems/object_behavior.py), [analysis.py](../../engine/analysis.py), [rng.py](../../utils/rng.py) |
| **6** | **LLM Grounding & Dialogue** | [llm_bridge.py](../../engine/llm_bridge.py), [llm_grounding.py](../../engine/systems/llm_grounding.py), [dialogue_system.py](../../engine/systems/dialogue_system.py) |
| **7** | **GUI, Theming & Tooling** | [main_gui.py](../../main_gui.py), [theme.py](../../engine/theme.py), [config.py](../../engine/ui/config.py), [rich_text.py](../../engine/ui/rich_text.py), [assets.py](../../engine/ui/assets.py), [minimap.py](../../engine/ui/minimap.py), [validator.py](../../tools/validator.py), [cli_debug.py](../../tools/cli_debug.py), [launch.py](../../launch.py) |
| **8** | **Content, Docs & Tests** | [config.json](../../data/config.json), [module_authoring_guide.md](../../docs/module_authoring_guide.md), `data/modules/**`, [test_lighting.py](../../tests/test_lighting.py), [test_connections.py](../../tests/test_connections.py), [test_gui.py](../../tests/test_gui.py), [test_engine_core.py](../../tests/test_engine_core.py) |

---

## Part 2: 8-Step Evaluation Plan

1. **Step 1:** Run full unit tests, module/quest-graph validator, AST hygiene, string centralization, and Git index checks.
2. **Step 2:** Audit core schemas, loader merging, lighting rules, darkness persistence, and `GameSnapshot` export.
3. **Step 3 & 4:** Audit reachability, dark-room resolution, German NLP/Rule parsers, command dispatch, and all player handlers.
4. **Step 5:** Audit `ConnectionSystem`, `AcousticsSystem`, `Pathfinder`, `AISystem`, `EventManager`, `EffectProcessor`, `QuestManager`, `NarrativeTreeManager`, `CraftingSystem`, `ObjectBehaviorSystem`, and `analysis.py`.
5. **Step 6:** Audit `LLMBridge`, `llm_grounding.py`, and `DialogueSystem` for lock-freedom, prompt hygiene, and fact leakage.
6. **Step 7:** Audit Pygame GUI rendering, dark overlays, minimap layout/drawing, `validator.py`, `cli_debug.py`, and `launch.py`.
7. **Step 8:** Audit `data/config.json`, `docs/module_authoring_guide.md`, and regression test quality/coverage.

---

## Part 3: Step-by-Step Findings

### Step 1: Automated Baseline & Code Hygiene
- **Findings:** None (`0` Blocker, `0` High, `0` Medium, `0` Low). All automated baseline gates passed.

### Step 2: Core Contracts, Loader & World State

- **[High] `S2-H1` — Portal vs. door channel parity, one-way `light_spill: "full"`, and `get_visible_exits` door `light_spill` gap**
  - **Location:** [connections.py](../../engine/systems/connections.py#L294-L342), [game_state.py](../../engine/game_state.py#L466-L533)
  - **Details:** `ConnectionSystem.get_connections_from()` hardcodes `light_mode="spill"` and `can_pass_items=passable` for `kind == "exit"` doors, ignoring per-door `light_spill`, `sight`, `pass_items`, and `max_pass_weight` that `get_portal_connection()` honors. Meanwhile, `GameState.is_room_dark()` only checks incoming `get_connections_to(rid)` (`light_mode == "full"`), so a one-way `light_spill: "full"` skylight placed inside a dark room fails to illuminate it, and `get_visible_exits()` ignores `light_spill: False/"none"` on `linked_exit` doors.
  - **Fix:** Propagate per-door `sight`, `light_spill`, `pass_items`, and `max_pass_weight` in `get_connections_from()`, check outgoing `kind == "portal"` `light_mode == "full"` connections alongside `get_connections_to()` in `is_room_dark()`, and consult `ConnectionSystem` in `get_visible_exits()`.

- **[Medium] `S2-M1` — Schema validation parity gaps (`tree_state`, `time_of_day`, `gravity.room`, `RoomData.climb_targets`)**
  - **Location:** [schema.py](../../engine/schema.py#L974-L992), [schema.py](../../engine/schema.py#L1051-L1076), [schema.py](../../engine/schema.py#L1212-L1250)
  - **Details:** `tree_state` does not validate `tree`/`node` against `raw_trees`; `time_of_day` does not validate `from`/`to` via `_is_valid_hhmm`; `gravity.room` checks `valid_locations` (allowing objects/`"void"`) instead of `room_ids`; `RoomData.climb_targets` keys/values are unvalidated.
  - **Fix:** Add `raw_trees` to `cond_refs`, validate HH:MM strings in `time_of_day`, restrict `gravity.room` to `room_ids`, and validate `RoomData.climb_targets`.

- **[Medium] `S2-M2` — `_visible_minimap_rooms()` uses `is_open` default `False` instead of `True`**
  - **Location:** [game_state.py](../../engine/game_state.py#L788-L793)
  - **Details:** Doors omitting `is_open` default to `True` in `get_visible_exits()`, `MovementHandler`, and `ConnectionSystem`, but default to `False` in `_visible_minimap_rooms()`.
  - **Fix:** Change `d.get("is_open", False)` to `d.get("is_open", True)`.

- **[Low] `S2-L1` — Episode transfer omits `_orig_desc` on carried items and explicit `room["dark"]` overrides**
  - **Location:** [game_state.py](../../engine/game_state.py#L170-L248)
  - **Details:** `apply_transfer_state()` copies `_orig_desc` for `persisted_objects` but omits it from carried `inventory_objects`; `export_transfer_state()` also omits `room["dark"]` overrides.
  - **Fix:** Add `"_orig_desc"` to the carried `inventory_objects` transfer field tuple.

- **[Low] `S2-L2` — `is_room_dark()` per-path `frozenset` traversal & `get_connections_to()` room scan**
  - **Location:** [game_state.py](../../engine/game_state.py#L466-L482), [connections.py](../../engine/systems/connections.py#L380-L391)
  - **Details:** `is_room_dark()` recurses with per-path `frozenset` copies and calls `get_connections_to()`, which scans all rooms × all exits/portals per call.
  - **Fix:** Use a single iterative/memoized `visited: set[str]` BFS in `is_room_dark()`.

- **Strengths (Step 2):** Strict `from __future__ import annotations` and Python 3.10 typing compliance, atomic save/load v2 with quest/tree rollback and `previous_location` persistence, and containment-aware lighting in `_light_reaches_room()`.

---

### Step 3 & 4: Access, Resolver, Parsers, Dispatcher & Handlers

- **[High] `S3-H1` — Dark-room softlock & invisibility of `linked_exit` doors**
  - **Location:** [resolver.py](../../engine/resolver.py#L119-L130), [exploration.py](../../engine/handlers/exploration.py#L135-L144), [movement.py](../../engine/handlers/movement.py#L52-L58)
  - **Details:** Dark-room object filtering checks `o.get('connects_to')` + `is_portal_lit_from_beyond()`, omitting `o.get('linked_exit')` doors lit from beyond or leading to `previous_location`. A closed transparent door to a lit room—or a door closed behind the player in a dark room—cannot be opened or inspected (`ACTION_TOO_DARK`), causing a potential retreat softlock.
  - **Fix:** Centralize `ConnectionSystem.is_object_visible_in_dark(obj, room_id)` covering `visible_in_dark`, `connects_to`/`linked_exit` lit from beyond, and portals/doors leading to `previous_location`, and call it uniformly across `Resolver`, `ExplorationHandler`, `MovementHandler`, and `llm_grounding.py`.

- **[High] `S3-H2` — Unhandled `AmbiguityError` in `ActionDispatcher._handle_pending`**
  - **Location:** [action_dispatcher.py](../../engine/action_dispatcher.py#L124-L126), [action_dispatcher.py](../../engine/action_dispatcher.py#L177-L195)
  - **Details:** When the second target in a two-step `use` interaction is ambiguous, `game.perform_combine()` raises `AmbiguityError` uncaught inside `_handle_pending`, crashing dispatch and leaving `game.pending_interaction` wedged. Also lacks cancel words and dark->lit auto-`look`.
  - **Fix:** Support cancel words, catch `AmbiguityError` to clear `pending_interaction` and transition cleanly to `_set_disambiguation()`, and trigger `ExplorationHandler.look()` on dark->lit transitions.

- **[High] `S3-H3` — German parser conflicts: `"reiche"` & separable `"mach ... an/aus/auf/zu"`**
  - **Location:** [spacy_parser.py](../../engine/parser/spacy_parser.py#L47-L65), [spacy_parser.py](../../engine/parser/spacy_parser.py#L244-L261), [story_loader.py](../../engine/story_loader.py#L362-L364)
  - **Details:** `"reiche"` maps to `throw` in `story_loader.py:362` (`RuleBasedParser`) but `give` in `SpacyParser.VERB_MAP:47` (and `"pass"` is missing from `SpacyParser`). Meanwhile, `"mach das licht aus"` / `"mache lampe an"` lemmatize to `"machen"`, which fuzzy-matches `"zumachen"` (`0.857 >= 0.8`) and dispatches `close`.
  - **Fix:** Map `"reiche"` consistently to `give` and forward `"durch"`/`"through"` in `InventoryHandler.give` to `MechanicsHandler.pass_through`; add `"pass": "throw"` to `SpacyParser.VERB_MAP`; handle separable `"mach"`/`"mache"`/`"machen"` particles (`an`/`ein`/`aus`/`ab`/`auf`/`zu`) before fuzzy verb matching in both parsers.

- **[High] `S4-H1` — `InventoryHandler._is_takeable()` allows picking up `connects_to` portals**
  - **Location:** [inventory.py](../../engine/handlers/inventory.py#L673-L682)
  - **Details:** `_is_takeable` rejects `linked_exit` doors but omits `connects_to`, letting players pick up finite-weight non-fixture portals.
  - **Fix:** Add `if obj.get('connects_to'): return False`.

- **[High] `S4-H2` — Missing reachability check on portal movement & lit `look` omitting directional portals**
  - **Location:** [movement.py](../../engine/handlers/movement.py#L179-L216), [exploration.py](../../engine/handlers/exploration.py#L148-L153)
  - **Details:** Traversing a `connects_to` portal (`gehe durch`, directional move, `retreat`) skips `is_directly_reachable()`, allowing floor-level players to enter elevated hatches. In lit rooms, `ExplorationHandler.look` reads `room.get('exits', {})` instead of `game.get_visible_exits()`, omitting passable directional portals.
  - **Fix:** Check `is_directly_reachable(game, portal)` before entering via portals and use `game.get_visible_exits(game.location)` in lit `look`.

- **[Medium] `S3-M1` — `Resolver.resolve_target` computes dead `known_terms` (`RESOLVE_NOT_HERE` unreachable)**
  - **Location:** [resolver.py](../../engine/resolver.py#L211-L260)
  - **Details:** `known_terms` is built across all entities but never queried when `local_terms` fuzzy matching fails, making `RESOLVE_NOT_HERE` / `RESOLVE_NOT_IN_INV` dead branches and misreporting out-of-room objects as `RESOLVE_UNKNOWN`.
  - **Fix:** Check `known_terms` (exact or fuzzy) before falling back to `RESOLVE_UNKNOWN`.

- **[Medium] `S4-M1` — `MovementHandler.climb` lacks `connects_to` portal support & `"gehe durch <non-portal>"` message**
  - **Location:** [movement.py](../../engine/handlers/movement.py#L179-L216), [movement.py](../../engine/handlers/movement.py#L469-L522)
  - **Details:** `"klettere durch das fenster"` fails because `"durch"` is not handled in `climb`; `"gehe durch tisch"` falls through to `target_dir = "durch"`, printing `"Nach 'durch' führt kein Weg."`.
  - **Fix:** Delegate `"durch"`/`"through"` targets with `connects_to`/`linked_exit` in `climb` to `MovementHandler.handle`, and log `MOVE_PORTAL_IMPASSABLE` when a `"durch"` target is not a portal/door.

- **[Medium] `S4-M2` — Lighting/portal handler ergonomics & missing darkness-transition notifications**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L130-L189), [mechanics.py](../../engine/handlers/mechanics.py#L363-L432), [mechanics.py](../../engine/handlers/mechanics.py#L551-L705), [inventory.py](../../engine/handlers/inventory.py#L424-L441)
  - **Details:** `open` prints unseen `OPEN_CONTAINS` in dark rooms; `break_`, `pass_through`, and `give` omit `was_dark`/`was_lit` transition logs/auto-`look`; `turn_on` omits `"mit"` delegation; `switch` omits trailing `"um"`; `pass_through` rejects postposition `"durch"`/`"hindurch"`.
  - **Fix:** Filter dark-room `OPEN_CONTAINS` to `visible_in_dark`, track `was_dark`/`was_lit` in `break_`/`pass_through`/`give`, delegate `"mit"` in `turn_on` to `use`, strip `"um"` in `switch`, and accept trailing `"durch"`/`"hindurch"` in `pass_through`.

- **[Medium] `S4-M3` — `OrderHandler` directional `move` ignores directional `connects_to` portals**
  - **Location:** [orders.py](../../engine/handlers/orders.py#L420-L455)
  - **Details:** `bot, geh <dir>` checks only `room["exits"]` and rejects directional `connects_to` portals that `goto` traverses via `Pathfinder`.
  - **Fix:** Fall back to `game.connections.get_directional_portal(current_loc, direction)`.

- **[Low] `S4-L1` — Inconsistent `is_open` default for `TYPE_CONTAINER` across handlers**
  - **Location:** [mechanics.py](../../engine/handlers/mechanics.py#L60), [inventory.py](../../engine/handlers/inventory.py#L579), [exploration.py](../../engine/handlers/exploration.py#L290)
  - **Details:** Containers omitting `is_open` default to `True` in `CommonHandler.is_container_open()`/Resolver but `False` in `put`/`open`/`close`; `look <door>` omits open/closed status on `TYPE_FIXTURE` doors without `openable: True`.
  - **Fix:** Use `CommonHandler.is_container_open()` consistently and include `linked_exit` in `look` status tags.

- **[Low] `S4-L2` — `climb` room-entry ordering, `retreat` closed portal message, and `break_drops` on far-side portals**
  - **Location:** [movement.py](../../engine/handlers/movement.py#L129-L137), [movement.py](../../engine/handlers/movement.py#L409-L460), [mechanics.py](../../engine/handlers/mechanics.py#L1027-L1084)
  - **Details:** `_climb_target` ticks before printing destination description and skips gravity info; `retreat` logs `MOVE_CANNOT_RETREAT` when a portal back is closed instead of `MOVE_BLOCKED`; breaking a two-way portal from the far side spawns `break_drops` silently in the origin room.
  - **Fix:** Reuse `_enter_room()` in `_climb_target`, detect closed portals to `prev` in `retreat`, and drop `break_drops` into `game.location` when breaking a connecting portal/door.

- **[Low] `S4-L3` — `SystemHandler.map` omits directional portals & in-dialogue punctuation stripping**
  - **Location:** [system.py](../../engine/handlers/system.py#L213-L263), [dialogue.py](../../engine/handlers/dialogue.py#L173-L179)
  - **Details:** Text `map` omits passable directional `connects_to` portals; in-dialogue `gib`/`zeige` retains trailing punctuation like `"brief!"`.
  - **Fix:** Include passable directional portals in `SystemHandler.map` and strip `".,!?;:"` from `give_args`/`show_args` in `DialogueHandler.step`.

- **Strengths (Step 3 & 4):** Lock-free LLM dispatch (`LOCK_FREE_HANDLERS`), atomic saves with Windows reserved-name protection, clean `listen` darkness bypass (`respect_darkness=False`), and witness suspension in pitch-dark rooms.

---

### Step 5: Deterministic Simulation Systems & Static Analysis

- **[High] `S5-H1` — NPCs with `can_open_doors=True` phase through closed non-openable `connects_to` portals**
  - **Location:** [connections.py](../../engine/systems/connections.py#L166-L168), [ai.py](../../engine/systems/ai.py#L501-L530)
  - **Details:** `build_portal_connection()` sets `passable_if_unlocked = passable or (not is_locked)` without requiring `obj.get("openable", False)`, so `_handle_movement()` skips opening non-openable portals yet moves the NPC across them anyway.
  - **Fix:** Require `bool(obj.get("openable", False))` in `passable_if_unlocked` and verify passability in `_handle_movement()` before moving.

- **[High] `S5-H2` — `AcousticsSystem._neighbors()` precedence bug between `exit`, `portal`, and `room["acoustics"]`**
  - **Location:** [acoustics.py](../../engine/systems/acoustics.py#L159-L195)
  - **Details:** `"portal"` stores `has_door=False`, so a lower-transmission static `room["acoustics"]` entry overwrites an opened/smashed portal's `tx=0.9` down to `0.2`, while a closed door (`has_door=True`) blocks parallel high-transmission `room["acoustics"]` vents.
  - **Fix:** Track bare doorless exits (`is_bare_exit`) separately so static `room["acoustics"]` overrides bare exits and otherwise uses `max(tx)` alongside dynamic doors/portals.

- **[High] `S5-H3` — `CraftingSystem._try_craft()` double-consumes already-voided stacks on overlapping identifiers**
  - **Location:** [crafting.py](../../engine/systems/crafting.py#L213-L226)
  - **Details:** The mutation loop neither skips `LOC_VOID` stacks nor zeroes `count` when moving a depleted resource to `LOC_VOID`, letting a second ingredient entry re-consume the same object.
  - **Fix:** Skip `entity.get("location") == LOC_VOID` and set `entity["count"] = 0` when fully consuming a stack to `LOC_VOID`.

- **[High] `S5-H4` — Dark-room & `concealed_name` identity leaks in `AISystem`, hidden `look`, and bare `talk`**
  - **Location:** [ai.py](../../engine/systems/ai.py#L362-L428), [ai.py](../../engine/systems/ai.py#L510-L527), [exploration.py](../../engine/handlers/exploration.py#L85-L99), [dialogue.py](../../engine/handlers/dialogue.py#L24-L28)
  - **Details:** `AISystem` formats raw `npc[ATTR_NAME]` (ignoring `get_display_name()` and room darkness) in `NPC_OPENS_DOOR`, `NPC_NODS`, `NPC_NERVOUS`, and `NPC_SEARCHING`; hidden `look` prints `HIDE_SEE_NPCS` in pitch darkness; bare `rede` auto-targets unseen or inactive NPCs in dark rooms. *(Cross-ref `S7-M1` / `main_gui.py` & `game_state.py:760` for dark-room `dialogue_img` fallback.)*
  - **Fix:** Use `get_display_name()` consistently in `AISystem`, suppress/mask visual AI logs in dark rooms, gate hidden `look` NPC list on `not is_room_dark()`, and filter active NPCs / skip bare auto-targeting when dark in `DialogueHandler.talk`.

- **[Medium] `S5-M1` — `CraftingSystem` dark-room error masking, unseen stations, broken tools, and `items`-less over-matching**
  - **Location:** [crafting.py](../../engine/systems/crafting.py#L38-L44), [crafting.py](../../engine/systems/crafting.py#L110-L158), [crafting.py](../../engine/systems/crafting.py#L265-L290)
  - **Details:** `_find_obj_or_npc_by_name()` swallows dark-room `ResolutionError` into `CRAFT_NOT_FOUND`; `_try_craft()` allows invisible room stations in pitch darkness and broken/sabotaged tools; `_matches_interaction` on `items`-less recipes returns `any(...)`, matching unrelated objects.
  - **Fix:** Preserve dark-room resolution errors, reject non-visible room stations when dark, reject broken/sabotaged tools, and require all interacting entities to match `relevant` in `items`-less recipes (when non-empty).

- **[Medium] `S5-M2` — `AISystem` order decay, fearful fleeing, and `get_display_name()` override divergence**
  - **Location:** [ai.py](../../engine/systems/ai.py#L120-L154), [ai.py](../../engine/systems/ai.py#L210-L235), [ai.py](../../engine/systems/ai.py#L345-L396), [ai.py](../../engine/systems/ai.py#L551-L571)
  - **Details:** Completed `move`/`goto` orders convert to `'stay'` and self-cancel on the next tick if `'stay'` isn't in `orders.allowed`; `_cond_player_near` ignores `hidden_in` in adjacent rooms and `_act_flee` ignores `can_open_doors`/portals; `get_display_name()` cannot unmask lower-priority concealed overrides.
  - **Fix:** Only hold `'stay'` if allowed (else clear `active_order`), check `hidden_in` in `_cond_player_near`, use `connections.get_passable_neighbors` in `_act_flee`, and pick the single highest-priority active override in `get_display_name()`.

- **[Medium] `S5-M3` — `EventManager.get_active_sound_sources()` trigger gaps & `EffectProcessor` `move_npc`/`set_light` edge cases**
  - **Location:** [event_manager.py](../../engine/systems/event_manager.py#L504-L530), [effect_processor.py](../../engine/systems/effect_processor.py#L46-L63), [effect_processor.py](../../engine/systems/effect_processor.py#L159-L178)
  - **Details:** `get_active_sound_sources()` ignores `trigger_time` on `"time"` events, `conditions` on `"complex"` events, and `trees.current_tree_id` for `time_in_node`; `EffectProcessor` ends dialogue prematurely on non-instant `move_npc` and lets `set_light` set `lit=True` beyond `max_fuel` or at `fuel=0`/broken.
  - **Fix:** Respect `trigger_time`/`conditions`/`current_tree_id` in `get_active_sound_sources()`; validate `_find_npc` and only end dialogue immediately on `teleport_npc` in `EffectProcessor`; cap `set_light` `fuel` by `max_fuel` and prevent `lit=True` when `fuel <= 0` or broken.

- **[Medium] `S5-M4` — `NarrativeTreeManager` terminal `on_enter` ordering & `analysis.py` unguarded `int()` / missing hooks**
  - **Location:** [narrative_tree.py](../../engine/systems/narrative_tree.py#L122-L187), [analysis.py](../../engine/analysis.py#L155-L208), [analysis.py](../../engine/analysis.py#L318-L342)
  - **Details:** `_enter_node()` marks `status="completed"` *after* `on_enter` without checking if `on_enter` jumped/cancelled; `start_tree`/`jump_to_node` lack uniform `exclusive_with` enforcement; `validate_quest_state_graph` has unguarded `int()` calls on malformed configs; `_collect_external_producers` skips `rooms`/`objects` hooks and recipe `result`/`spawn_item`.
  - **Fix:** Guard terminal assignment in `_enter_node()`, enforce `exclusive_with` in `start_tree`/`jump_to_node`, reuse validated `int` values in `analysis.py`, and walk `rooms`/`objects` + recipe results in `_collect_external_producers()`.

- **[Low] `S5-L1` — `ObjectBehaviorSystem` broken-object toggling, `OPPOSITE_DIRECTIONS` `"out"`, and dead `_calculate_exit_transmission()`**
  - **Location:** [object_behavior.py](../../engine/systems/object_behavior.py#L31-L57), [connections.py](../../engine/systems/connections.py#L23-L33), [acoustics.py](../../engine/systems/acoustics.py#L215-L224)
  - **Details:** `ObjectBehaviorSystem` toggles `STATE_BROKEN` objects, omits `is_connecting_portal` feedback, and skips Zero-G liquid release; `AcousticsSystem._calculate_exit_transmission()` is unused dead code; `get_directional_portal` returns the first match regardless of passability.
  - **Fix:** Skip `STATE_BROKEN` and support `is_connecting_portal`/Zero-G in `ObjectBehaviorSystem`; remove `_calculate_exit_transmission()`; prefer passable portals in `get_directional_portal()`.

- **[Low] `S5-L2` — `QuestManager.complete_quest` asymmetric exclusivity, `Pathfinder.get_direction_to`, and `analysis.py` tree cycles**
  - **Location:** [quest_manager.py](../../engine/systems/quest_manager.py#L167-L170), [pathfinder.py](../../engine/systems/pathfinder.py#L62-L75), [analysis.py](../../engine/analysis.py#L372-L383)
  - **Details:** `complete_quest()` only fails one-directional `exclusive_with` peers; `get_direction_to()` checks raw `exits` before `get_passable_neighbors()`; `validate_narrative_trees()` omits intra-tree no-exit cycle detection.
  - **Fix:** Share `_exclusive_peers()` in `QuestManager`, check `get_passable_neighbors()` first in `get_direction_to()`, and add terminal-reachability checks to `validate_narrative_trees()`.

- **Strengths (Step 5):** Unified frozen `RoomConnection` abstraction, Dijkstra-style acoustic propagation with storm damping, recursion/cycle guards in `EventManager` and `NarrativeTreeManager`, and non-mutating `generate_future_matrix()` simulation.

---

### Step 6: LLM Integration, Grounding & Dialogue

- **[Medium] `S6-M1` — `build_world_context()` dark-room `portal_views` leak, missing `for_remote_view=True`, and stale `_room_desc`**
  - **Location:** [llm_grounding.py](../../engine/systems/llm_grounding.py#L137-L148), [llm_grounding.py](../../engine/systems/llm_grounding.py#L316-L343)
  - **Details:** `portal_views` in dark rooms leaks unlit dark-to-dark portals (`light_mode="spill"`) and omits `visible_in_dark: True` portals with `light_mode="none"`; `render_room_desc(room_id)` omits `for_remote_view=True` (leaking `hidden_in` to `remote_comms` NPCs), while lit rooms use static `_room_desc` instead of `desc_variants`/`desc_addons`.
  - **Fix:** Filter dark `portal_views` with `game.connections.is_object_visible_in_dark()` and call `game.render_room_desc(room_id, for_remote_view=True)` for both dark and lit rooms.

- **[Medium] `S6-M2` — `_STATE_MUTATING_EFFECTS` omits `"set_gravity"`**
  - **Location:** [dialogue_system.py](../../engine/systems/dialogue_system.py#L25-L53)
  - **Details:** Manual `frozenset` omits `"set_gravity"` from `SUPPORTED_EFFECTS`.
  - **Fix:** Derive `_STATE_MUTATING_EFFECTS = frozenset(SUPPORTED_EFFECTS - {"learn", "message"})` directly from `engine.schema`.

- **[Low] `S6-L1` — `LLMBridge.check_availability()` lacks `api_key` / `fallback_api_key` parameters**
  - **Location:** [llm_bridge.py](../../engine/llm_bridge.py#L270-L294)
  - **Details:** Unlike `call()` and `list_available_models()`, `check_availability()` cannot forward explicit API keys to `resolve_providers()`.
  - **Fix:** Add optional `api_key: str | None = None` and `fallback_api_key: str | None = None` kwargs.

- **Strengths (Step 6):** Lock-free `LLMBridge.call` architecture (`LOCK_FREE_HANDLERS` + re-checking `dialogue_partner is npc`), strictly English system prompts with central target-language injection, and robust provider cooldowns + numeric fact guardrails.

---

### Step 7: GUI Architecture, UI Helpers & Tooling

- **[Medium] `S7-M1` — Validator `dark_desc`/`dark_img` gaps, GUI dark-room fallback/header clipping, and `cli_debug` lighting observability**
  - **Location:** [validator.py](../../tools/validator.py#L57-L100), [main_gui.py](../../main_gui.py#L557-L573), [main_gui.py](../../main_gui.py#L1039-L1147), [game_state.py](../../engine/game_state.py#L760), [cli_debug.py](../../tools/cli_debug.py#L95-L175)
  - **Details:**
    - `validator.py` omits `{placeholder}` checks on `room["dark_desc"]` and asset existence checks on `room["dark_img"]` (and always appends extensions).
    - `GameState.get_snapshot()` falls back `"dialogue_img": partner_img or partner_name or "???"` in dark rooms, and missing `dark_img` files collapse `main_gui.py`'s dark overlay; Cinematic Mode `header_h = max(108, int(h * 0.16))` clips Row 4 (`ANWESEND`/`ZIEL`) when badges wrap at `1024×768`; `time_text` isn't passed through `_truncate_to_width()`.
    - `cli_debug.py` crashes on bad `:chapter` paths, leaves `elevation`/`dialogue_active` stale in `:tp`, and omits `lit`/`fuel`/`room_is_dark`/`connects_to` portals in `--diff` and `:room`.
  - **Fix:** Extend `validator.py` checks; emit `"???"` for hidden dark-room portraits and fall back to lit `room["img"]` + `_draw_dark_overlay` when `dark_img` is missing on disk; raise Cinematic `header_h` floor to `max(140, int(h * 0.19))` and truncate `time_text`; harden `:chapter`/`:tp`/`--diff`/`:room` in `cli_debug.py`.

- **[Low] `S7-L1` — Dead `_scaled_img_cache`, narrow `ai_setup` buttons, minimap `is_dark`/islands, `cli_debug` ANSI transcript, and `launch.py` Ctrl+C**
  - **Location:** [main_gui.py](../../main_gui.py#L109), [main_gui.py](../../main_gui.py#L2046-L2088), [minimap.py](../../engine/ui/minimap.py#L118-L132), [cli_debug.py](../../tools/cli_debug.py#L1263-L1265), [launch.py](../../launch.py#L194-L200)
  - **Details:** `_scaled_img_cache` is unused; `ai_setup` `back_rect` shrinks at `640px`; `minimap.py` drops `is_dark` and treats portal-only rooms as layout islands; `cli_debug --transcript` writes ANSI color escapes; `launch.py` `main()` lacks `KeyboardInterrupt -> SystemExit(130)`.
  - **Fix:** Populate `_scaled_img_cache`, size `ai_setup` buttons proportionally, preserve `is_dark` in `minimap.py`, strip ANSI in `--transcript`, and handle `KeyboardInterrupt` in `launch.py`.

- **Strengths (Step 7):** Side-effect-free `launch.py` bootstrap before `import pygame`, hang-free Linux clipboard (`DEVNULL`), nearest-neighbor pixel-art scaling, and `(session_id, request_id)` worker thread guards.

---

### Step 8: Config, Authoring Docs & Test Coverage

- **[High] `S8-H1` — Vacuous headless GUI tests (`GameGUI(game)`) & unmocked live OS clipboard write**
  - **Location:** [test_lighting.py](../../tests/test_lighting.py#L570-L586), [test_connections.py](../../tests/test_connections.py#L395-L405), [test_gui.py](../../tests/test_gui.py#L528-L534)
  - **Details:** `test_lighting.py` and `test_connections.py` instantiate `GameGUI(game)` (binding `game` to `module_id` with `show_start_menu=True`), so `gui.draw()` only draws the start menu and never exercises `_draw_dark_overlay` or dashed minimap sightlines. `test_gui.py:528-534` calls live `copy_to_clipboard()` without mocking, overwriting the host clipboard.
  - **Fix:** Use `GameGUI(show_start_menu=False)`, assign `gui.game = game` and `gui.assets.set_base_dir(tmpdir)`, assert `gui.menu_state is None` and real scene rendering; mock `subprocess.run`/`pygame.scrap` in `test_clipboard_copy_mechanism`.

- **[Medium] `S8-M1` — Docs & config parity gaps (`scale_display_fmt`, `outdoor` tags, `max_fuel`, `config.json` vs `ui/config.py`)**
  - **Location:** [module_authoring_guide.md](../../docs/module_authoring_guide.md#L145-L251), [game_state.py](../../engine/game_state.py#L462), [config.json](../../data/config.json#L11-L20), [config.py](../../engine/ui/config.py#L30-L40)
  - **Details:** Docs cite `{name}/{weight}` for `scale_display_fmt` instead of runtime `{scale}/{weight}`; `is_room_naturally_dark()` ignores `"outdoor"`/`"outside"` tags despite docs; `max_fuel` is documented/validated but unused in runtime; `ui/config.py` defaults `localhost:1234` instead of `127.0.0.1:11434`.
  - **Fix:** Support `"outdoor"`/`"outside"` tags in `is_room_naturally_dark()`, enforce `max_fuel` cap in `set_light`, align `ui/config.py` default URL/flags, and update `module_authoring_guide.md` (`{scale}/{weight}`, `back`/`zurück`, `gehe durch`, `sight: True`, `set_room_dark.target`).

- **[Low] `S8-L1` — Global state cleanup in tests & module-level `pygame` imports in new tests**
  - **Location:** [test_gui.py](../../tests/test_gui.py#L513-L526), [test_dialogue_llm.py](../../tests/test_dialogue_llm.py#L365-L401), [test_lighting.py](../../tests/test_lighting.py#L10), [test_connections.py](../../tests/test_connections.py#L9)
  - **Details:** `test_theme_presets_and_customization` mutates active theme without resetting; `LLMBridge.reset_cooldowns()` isn't in `addCleanup`; `test_lighting.py` and `test_connections.py` import `pygame` at module top level.
  - **Fix:** Use `addCleanup` for theme/cooldown resets and move `import pygame` inside the GUI test methods.

- **Strengths (Step 8):** Automated AST code-hygiene gate (`test_engine_core.py:557`), strict `tempfile.TemporaryDirectory()` isolation, and thorough LLM mocking.

---

## Part 4: Remediation Roadmap

- **Wave 1 (High Severity — `S2-H1`, `S3-H1`, `S3-H2`, `S3-H3`, `S4-H1`, `S4-H2`, `S5-H1`, `S5-H2`, `S5-H3`, `S5-H4`, `S8-H1`):** Resolve all dark-room softlock/leak gaps, portal/door channel parity, NPC portal phasing, acoustic precedence, `_is_takeable`/portal reachability, German parser conflicts (`reiche`, `mach ...`), pending-use ambiguity, crafting double-consumption, and vacuous GUI/clipboard tests.
- **Wave 2 (Medium & Low Hardening — `S2-M1..L2`, `S3-M1..S4-L3`, `S5-M1..L2`, `S6-M1..L1`, `S7-M1..L1`, `S8-M1..L1`):** Close schema/validator/CLI-debug gaps, GUI header clipping & image caching, LLM grounding remote-view parity, crafting/AI/tree/analysis edge cases, and authoring-guide parity.

---

## Remediation Execution Log (Wave 1 & Wave 2)

All **11 High**, **14 Medium**, and **10 Low** audit findings (`35 / 35`) have been addressed across engine, GUI, CLI/validator tools, documentation, and test suites:

- **Wave 1 (`S2-H1`, `S3-H1`, `S3-H2`, `S3-H3`, `S4-H1`, `S4-H2`, `S5-H1`, `S5-H2`, `S5-H3`, `S5-H4`, `S8-H1`) — Fixed:**
  - Door vs. portal parity (`sight`, `light_spill`, `pass_items`, `max_pass_weight`), cyclic/one-way `is_room_dark()`, and portal-aware `get_visible_exits()` in [connections.py](../../engine/systems/connections.py) and [game_state.py](../../engine/game_state.py).
  - Centralized `is_object_visible_in_dark()` across `Resolver`, `ExplorationHandler`, `MovementHandler`, and `llm_grounding.py`, plus `ACTION_TOO_DARK` masking on hidden `look`, bare `talk`, AI broadcasts (`NPC_MOVES_IN_DARK` / `get_display_name()`), and GUI dark-room portrait hiding (`"???"`).
  - `ActionDispatcher._handle_pending` cancel & `AmbiguityError -> _set_disambiguation()` recovery, `SpacyParser`/`RuleBasedParser` `"reiche"` (`give` -> `pass_through`) and separable `"mach ... an/aus/auf/zu"` handling, `_is_takeable()` blocking `connects_to`, portal `is_directly_reachable()`, `passable_if_unlocked` requiring `openable: True` + NPC post-open guard, `AcousticsSystem._neighbors()` `max(tx)` precedence, `CraftingSystem._try_craft()` `LOC_VOID`/`count=0` guard, real `GameGUI(show_start_menu=False)` draw tests, and mocked `test_clipboard_copy_mechanism`.
- **Wave 2 (`S2-M1..L2`, `S3-M1..S4-L3`, `S5-M1..L2`, `S6-M1..L1`, `S7-M1..L1`, `S8-M1..L1`) — Fixed:**
  - Handler ergonomics & transitions (`mechanics.py` `open`/`break_`/`turn_on`/`switch`/`pass_through`/`_break_object`, `inventory.py` `give`, `movement.py` `climb`/`retreat`/`handle`, `orders.py` directional portal moves, `dialogue.py` punctuation stripping, `system.py` `map`).
  - Simulation & schema hardening (`crafting.py` dark stations/broken tools/`_matches_interaction`, `ai.py` order decay/fleeing/`concealed_name`, `event_manager.py` sound-source triggers + `current_tree_id`, `effect_processor.py` `set_light` `max_fuel`/broken guard & `teleport_npc`, `narrative_tree.py` & `quest_manager.py` exclusivity/terminal guards, `object_behavior.py` broken/Zero-G/portal feedback, `analysis.py` cycle/producer checks, `schema.py` `time_of_day`/`gravity.room`/`climb_targets`, `resolver.py` exact `known_terms` lookup).
  - LLM/GUI/tooling/docs parity (`llm_grounding.py`, `dialogue_system.py`, `llm_bridge.py`, `engine/ui/config.py`, `engine/ui/minimap.py`, `main_gui.py`, `tools/validator.py`, `tools/cli_debug.py`, `launch.py`, and [module_authoring_guide.md](../module_authoring_guide.md)).
  - Note on `S5-M3` & `S2-M1`: `EventManager.get_active_sound_sources()` retains `"manual"` events (like `ep1_anita_room_whisper` and minimap sound fixtures) so authored listen-only sources continue working while respecting `trigger_time`, `complex` conditions, and `trees.current_tree_id`; static `tree_state.node` validation remains in `analysis.validate_narrative_trees()` rather than `schema.validate_game_config()` per existing validator tests.

