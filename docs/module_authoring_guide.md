# Narratrix 6.0 — Module & Chapter Authoring Guide

This guide is the complete reference for authoring standalone game modules, campaigns, and chapters in **Narratrix 6.0**. All chapter data is purely declarative Python (or JSON exported by `tools.world_editor`) and is strictly validated on load against [`engine/schema.py`](../engine/schema.py).

---

## 1. Module Directory Layout

Modules live under `data/modules/<module_id>/` and are auto-discovered by `StoryLoader.discover_modules()` via their `module.py` manifest.

```text
data/modules/<module_id>/
├── __init__.py
├── module.py                  # MODULE_CONFIG manifest (required)
├── assets/
│   └── images/                # Room & NPC portrait images (.png/.jpg)
├── common/                    # Optional shared layer across chapters
│   ├── __init__.py
│   ├── config.py              # COMMON_CONFIG
│   ├── rooms.py
│   ├── items.py
│   ├── npcs.py
│   └── events.py
└── chapters/
    ├── __init__.py
    └── <chapter_id>/
        ├── __init__.py
        ├── config.py          # CHAPTER_CONFIG (required)
        ├── rooms.py
        ├── items.py
        ├── npcs.py
        └── events.py
```

### `module.py` (`MODULE_CONFIG`)

```python
from __future__ import annotations

from typing import Any

MODULE_CONFIG: dict[str, Any] = {
    "id": "my_campaign",
    "title": "My Campaign",
    "description": "Short summary shown in the start menu.",
    "start_chapter": "data.modules.my_campaign.chapters.ep1_intro.config",
    "chapters": [
        "data.modules.my_campaign.chapters.ep1_intro.config",
    ],
    "theme": "default",  # Preset name or custom dict
    "common_module": "data.modules.my_campaign.common.config",  # Or None for isolated modules
    "asset_dir": "data/modules/my_campaign/assets/images",
    "minimap": {"enabled": True, "position": "left_of_graphic"},  # Optional auto-drawing minimap (Default: False / disabled; can also be overridden per chapter)
    "ui_mode": "classic",  # Optional: "classic" (top scene header) or "cinematic" (50% text left, 50% graphics/minimap right)
    "settings": {
        "language": "de",
        "genre": "mystery",                   # Optional genre context for LLM grounding
        "dialogue_mode": "menu",              # "menu" (default), "hybrid", or "freeform" (hides numbered options unless always_visible=True)
        "weather": "clear",                   # Optional initial weather state (e.g. "clear", "windy", "rain", "storm", "cyclone")
        "show_stability": True,               # Set False for non-sci-fi modules without hull/station stability
        "allow_oracle": True,                 # Set False to disable the debug `oracle`/`orakel` command
        "llm_share_quests": True,             # Set False to keep unreleased quest stages out of NPC LLM context
        "llm_share_hidden_inventory": True,   # Set False to hide carried secrets unless visible_when_carried=True
        "inventory_combinable_hint": "discovered",  # "discovered" (default, blueprint/combinable_hint only), "all", or "off"
        "inventory_show_weight": "auto",      # "auto" (default: shown when chapter has scales or item was weighed), True, or False
        "show_affordances": True,             # Clickable parser chips in GameSnapshot["affordances"] & Pygame GUI (F3 toggles at runtime)
        "ambient_silence_text": "...",        # Optional custom silence text for `lausche` / HUD ambient sensor
        "map_header": "SEKTIONEN",            # Optional custom minimap header label
    },
}
```

### `chapters/<chapter_id>/config.py` (`CHAPTER_CONFIG`)

```python
from __future__ import annotations

from typing import Any

from .events import EVENTS, QUESTS
from .items import COMBINATIONS, ITEMS
from .npcs import NPCS
from .rooms import ROOMS

CHAPTER_CONFIG: dict[str, Any] = {
    "meta": {
        "title": "Episode 1: Arrival",
        "start_room": "airlock",
        "intro": "You wake up to a blinking warning light...",
        "language": "de",  # Default NPC/LLM target language ("de" or "en")
        # "clock_start_minutes": 600,  # Optional start clock (e.g. 600 = 10:00) for HH:MM HUD display
    },
    "settings": {
        "language": "de",
        # "outdoor_dark_at_night": True,  # Optional: auto-darkens outdoor rooms during time_of_day 'dark' (18:30-06:00)
    },
    # Optional: "knowledge_notes": {"fact_id": "Human-readable clue shown by `notizen`."} (merged module -> common -> chapter)
    # Optional per-chapter overrides:
    # "theme": "emerald",
    # "common_module": None,
    # "asset_dir": "data/modules/my_campaign/assets/images",
    # "exclude_npcs": ["deceased_npc_id"],  # Excludes common NPCs from this chapter before validation/spawning
    "rooms": ROOMS,
    "objects": ITEMS,
    "npcs": NPCS,
    "combinations": COMBINATIONS,
    "narrative_matrix": EVENTS,
    "events": [],
    "quests": QUESTS,
    "links": [
        # Connects a common-layer room to a chapter room tagged with "entry_dock"
        # {"from_common": "hub", "dir": "north", "to_chapter_tag": "entry_dock", "reverse_dir": "south"},
    ],
}
```

### How `common/` Merging Works
- If `common_module` is set (either on `CHAPTER_CONFIG` or inherited from `MODULE_CONFIG`), `StoryLoader` loads `COMMON_CONFIG` first and merges chapter data on top.
- `rooms` and `objects` merge by dictionary key; `npcs`, `narrative_matrix`, and `events` merge by `id` (chapter entries replace common entries with the same `id`).
- `combinations` are concatenated, and `quests` and `narrative_trees` merge by key.
- `links` resolve `to_chapter_tag` against `room["tags"]` and wire `exits` (and `reverse_dir` if specified).
- **Episode event isolation:** `StoryLoader` records `common_event_ids` from `common_module`. When chaining chapters via `load_chapter`, only triggered common-layer event IDs are carried over—chapter-local event IDs remain isolated per chapter. `settings` dictionaries from `module.py`, `common`, and `chapter` are merged recursively (chapter overrides common overrides module), and `exclude_npcs` removes listed common NPCs before schema validation.

---

## 2. Theming & Assets

- **Theme presets** (`engine/theme.py`): `"default"`, `"cyan"`, `"amber"`, `"emerald"`, `"crimson"`.
- **Custom themes**: Pass a dict with partial overrides (RGB tuples `(r, g, b)` or hex strings `"#112233"`) for keys such as `color_bg`, `color_panel`, `color_ui_border`, `color_text`, `color_text_dim`, `color_accent`, `color_accent_dim`, `color_alert`, `color_dialogue_border`, `color_selection`.
- **Images**: Place images in `asset_dir` and reference them by filename stem (without extension) or relative name in `room["img"]` and `npc["img"]`. Missing images are handled gracefully—the ambiance header shrinks dynamically. **Style & Resolution**: **Pixel Art** is the foundational visual style, and image dimensions must **not exceed 256×256 pixels**. Character/NPC portraits (`npc["img"]`) **must** always be created as PNGs with a transparent background (RGBA alpha channel) so they composite cleanly over room illustrations.

---

## 3. Rooms (`rooms.py`)

Dictionary keys **must** match `room["id"]`. Every exit target must exist in `rooms` (after common/link merging).

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `str` | Required. Must equal the dict key. |
| `name` | `str` | Required. Display name of the room. |
| `desc` | `str` | Room description. Supports `{object_id}` and `{room_id}` dynamic placeholders (automatically appends `[OFFEN]`/`[VERSCHLOSSEN]`/`[DEFEKT]`/`[SABOTIERT]`). |
| `exits` | `dict[str, str]` | Mapping of canonical direction -> target `room_id`. Canonical directions: `north`, `south`, `east`, `west`, `up`, `down`, `out`, `northeast`, `northwest`, `southeast`, `southwest`. |
| `acoustics` | `dict[str, float \| dict]` | Optional per-direction sound transmission (`0.0`–`1.0`) or `{"transmission": 0.1, "direction_text": "..."}` (e.g. for `up`/`down` ceiling/floor sound). |
| `climb_targets` | `dict[str, str]` | Optional mapping `object_id -> target_room_id` when climbing a fixture leads to another room. |
| `tags` | `list[str]` | Tags used by `links` (`to_chapter_tag`). |
| `gravity` | `float` | Optional room gravity in `g` (`>= 0.0`, default `1.0`). `0.0` disables normal scales and hand-weighing. |
| `outdoor` | `bool` | Optional flag (`True` for exterior/outdoor rooms) to distinguish outdoor vs. indoor rooms on the minimap and apply `0.5×` storm/cyclone outdoor acoustic damping (also recognized via `"outdoor"`/`"outside"` in `tags`). |
| `dark` | `bool` | Optional room darkness override (`True` = pitch-dark without an active light source; `False` = explicitly lit even at night, overriding `dark_at_night` and `settings.outdoor_dark_at_night`). |
| `dark_at_night` | `bool` | Optional flag making the room naturally dark during `time_of_day` phase `"dark"` (18:30–06:00) unless an active light source illuminates it. |
| `dark_desc` | `str` | Optional custom description shown instead of `desc` while the room is pitch-dark. |
| `dark_img` | `str` | Optional custom scene image key shown instead of `img` while the room is pitch-dark (if omitted, the GUI applies a dark overlay). |
| `img` | `str` | Optional scene image key. |
| `state` | `str` | Optional room state key (persisted across chapters by room ID) queried via the `room_state` condition and `set_room_state` effect. |
| `passive_effects` | `list[dict]` | Condition-gated passive traits / status effects active while in this room (`trait`, `disguise_as`, `scent`, `llm_note`, `stability_damage_multiplier`, `acoustic_boost`, `provides_light`). |
| `desc_variants` | `list[dict]` | Condition-gated base description overrides (`{"condition": ..., "text": ..., "priority": ...}`). Highest-priority matching variant replaces `desc`. |
| `desc_addons` | `list[dict]` | Condition-gated narrative sentences (`{"condition": ..., "text": ..., "priority": ...}`) appended dynamically after `desc`/`desc_variants` (e.g. weather, broken fixtures, time-of-day lighting). |
| `img_variants` | `list[dict]` | Condition-gated scene image overrides (`{"condition": ..., "img": ..., "priority": ...}`). Highest-priority matching entry overrides `img`. |
| `owner` / `private` | `str` / `bool` | Marks a room (and containers/items inside it, unless overridden) as private/owned by `npc_id`. Active witnesses in the same room block `take`/`open`/`break` (`restricted_actions`), trigger bespoke owner confrontations (`owner_caught_msg` / `on_owner_caught` / NPC `caught_stealing` & `caught_snooping`) or witness messages (`witness_block_msg` / `on_witness_caught`), unless `allow_when_observed_if` evaluates to `True`. Optional `rel_impact` / `clock_impact` (`bool`, default `True`) control automatic relationship/clock penalties. |

> [!IMPORTANT]
> Every concrete object, fixture, or environmental detail mentioned in a room's `desc` (ladders, vents, consoles, doors, tables, beds, rocks) **must** exist as a real entry in `objects` (`items.py`) with intuitive `aliases` so players can at least inspect it with `schaue`. Use `TYPE_SCENERY` (`"scenery"`) for purely atmospheric details (hidden from the ground item list, but inspectable) and `"fixture"` / `"container"` / `"surface"` for interactive elements. Likewise, an object's own `desc` must **not** introduce unmodeled takeable sub-items (e.g. tools, candles, coffee pots) or statically claim movable items are permanently sitting on/in it.

---

## 4. Objects, Doors, Elevation & Physics (`items.py`)

Dictionary keys **must** match `obj["id"]`. Valid `location` values are any `room_id`, another `object_id` (nested inside a container/surface), `"inventory"`, or `"void"`.

### Core Object Fields

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `id` | `str` | — | Required. Must equal the dict key. |
| `name` | `str` | — | Required. Display name. |
| `aliases` | `list[str]` | `[]` | Alternative names/nouns the resolver matches. |
| `location` | `str` | — | Required. `room_id`, parent `object_id`, `"inventory"`, or `"void"`. |
| `type` | `str` | `"item"` | `"item"`, `"container"`, `"surface"`, `"fixture"` (fixed interactive), or `"scenery"` (hidden from ground item list). |
| `desc` | `str` | — | Inspection text (`schaue <obj>`). |
| `desc_variants` | `list[dict]` | `[]` | Condition-gated inspection description overrides (`{"condition", "text", "priority"}`). |
| `desc_addons` | `list[dict]` | `[]` | Condition-gated extra inspection paragraphs (`{"condition", "text", "priority"}`). |
| `hide_container_tag` | `bool` | `False` | Hides closed/locked container indicators (`[GESCHLOSSEN]`/`[VERSCHLOSSEN]`, `(geschlossen)`, `Geschlossen.`/`Verschlossen.`, and portal open affordances) across room descriptions, room listings, `untersuche`, and inventory while closed; reveals state and contents once opened. |
| `persist_across_chapters` | `bool` | `False` | Preserves this object's state (`is_open`, `is_locked`, `state`, `desc`, `location`, etc.) across `load_chapter` transitions. |
| `combinable_hint` | `bool` | — | Optional anti-spoiler override for the `Kombinierbar` column in `inventar` (`True` marks combinable even without a learned blueprint; `False` hides it even when `"all"` is active). |
| `visible_when_carried` | `bool` | `True` (unless `llm_share_hidden_inventory: False`) | Explicitly marks carried items as visible to NPCs in LLM dialogue grounding when hidden-inventory privacy is enabled. |
| `on_examine` / `on_read` / `on_open` / `on_play` / `on_turn_on` / `on_turn_off` | `EffectData \| list[EffectData]` | — | Declarative action hook effects fired automatically when the player examines, reads, opens, plays, turns on, or turns off the object. |
| `light_source` | `bool` | `False` | Marks an object as a light source (portable flashlight, lantern, candle, room lamp). Illuminates its current room unless inside an opaque closed container (`transparent: False`). |
| `lit` | `bool` | `False` | Whether the light source is currently emitting light (`turn_on`/`turn_off`/`switch`/`use`). Preserved across saves and chapter transfers. |
| `switchable` | `bool` | `True` (for `light_source`) | Allows `turn_on`/`turn_off`/`switch`/`use` on the object (set `False` on `light_source` items that must be lit via crafting recipes like match + torch; set `True` on wall switches/consoles). |
| `fuel` / `max_fuel` / `fuel_warn_at` | `int \| float` | `None` | Optional remaining burn/battery minutes (`fuel` decrements on `tick()` while `lit: True` and extinguishes at `0`; `fuel_warn_at` logs a flicker warning once when crossed). |
| `visible_in_dark` | `bool` | `False` | Keeps the object visible and targetable even in a pitch-dark room (e.g., glowing LED light switch or luminous display). |
| `owner` / `private` / `restricted_actions` | `str` / `bool` / `list[str]` | inherits | Per-object observation protection overriding room settings (`"take"`, `"open"`, `"break"`, `"use"`). Set `private: False` to exempt a public fixture; supports `witness_block_msg`, `owner_caught_msg`, `on_owner_caught`, `on_witness_caught`, `allow_when_observed_if`, `rel_impact`, `clock_impact`. |
| `state` | `str` | `"normal"` | `"normal"`, `"sabotaged"`, or `"broken"`. |
| `weight` | `float` | `inf` (omitted) | Weight in kg (nested containers sum recursively via `get_total_weight`). Omitting `weight` prevents `take`. |
| `weight_hint` | `str` | — | Optional custom qualitative hint returned by `wiege <obj>` instead of generic weight tiers. |
| `max_weight` / `capacity` | `float` | — | Optional weight limit for containers/surfaces. |
| `matter` | `str` | `"solid"` | `"solid"`, `"liquid"`, or `"gas"`. Liquids cannot be taken bare-handed or placed on surfaces. |
| `temp` | `float` | `20` | Temperature in °C (cools/warms toward 20 °C on ticks). |
| `hot` | `bool` | `False` | Marks hot objects. |

### Elevation, Climbing & Tools

| Field | Type | Description |
| :--- | :--- | :--- |
| `level` | `int` | Elevation level (`0` = floor). Objects with `level != player.elevation` require climbing or a tool with `reach`. |
| `climbable` | `bool` | Allows `klettere <obj>` / `klettere hoch`. |
| `target_elevation` | `int` | Sets `game.elevation` when climbed within the same room. |
| `destination` | `str` | Target `room_id` if climbing moves the player to another room. |
| `is_tool` | `bool` | Marks object as a tool. |
| `reach` | `int` | Elevation reach bonus for taking distant objects (e.g. a grabber with `reach: 2`). |

### Two-Way Doors, Acoustics & Autonomy

| Field | Type | Description |
| :--- | :--- | :--- |
| `linked_exit` | `str` | Direction from `obj["location"]` (e.g. `"north"`). Automatically makes the door reachable, openable, lockable, sound-damping, and pathfinding-aware from **both** connected rooms. |
| `transparent` | `bool` | Allows minimap line-of-sight through a closed door/window, and allows light from a lit `light_source` inside a closed container (or through a closed doorway) to illuminate the room. |
| `is_open` | `bool` | Whether a container, door, or `openable` item is open. |
| `openable` | `bool` | Allows `öffne`/`schließe` on non-container items (e.g. sealed letters). |
| `open_desc` | `str` | Optional description shown by `untersuche` once an `openable` item is open. |
| `read_text` | `str` | Text shown by `lies`/`lese`/`read`. If `openable` (or `TYPE_CONTAINER`) and `is_open` is `False`, reading prompts the player to open it first; items without `read_text` fall back to `look`. |
| `playable` | `bool` | Marks an object (e.g. a musical instrument) as playable via `spiele`/`spiel`/`play` (also triggers optional `on_play` effects). |
| `play_text` | `str` | Narrative text shown when playing the object. |
| `play_audience_text` | `str` | Optional reaction text logged when at least one physical NPC is in the same room (supports `{npc}` and `{target}` placeholders). |
| `play_noise` | `float` | Optional acoustic noise level (`>= 0`) emitted to `AISystem.notify_noise()` when played. |
| `is_locked` | `bool` | Whether a container or door is locked. |
| `key_id` | `str` | `object_id` of the key required to unlock. |
| `locked_msg` | `str` | Custom message when the player tries to open a locked door/container. |
| `jammed` | `bool` | Prevents closing if `True`. |
| `acoustic_damping` | `float` | Transmission multiplier when closed (`0.0` = soundproof, `0.2` = standard closed door). |
| `acoustic_boost` | `float` | Listening amplification bonus when used as a tool (e.g. `lausche an tür mit glas`). |
| `behavior` | `dict` | Autonomous object behavior, e.g. `{"type": "random_open_close", "chance": 20}`. |

### Multi-Channel Room Connections & Portals (`connects_to`)

Windows, wall holes, peepholes, grates, shutters, and skylights connect rooms without requiring walkable `exits` via `ConnectionSystem` (`engine/systems/connections.py`):

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `connects_to` | `str` | — | Target `room_id` connected by this portal object (`fixture` or `scenery`). |
| `two_way` | `bool` | `True` | If `True`, accessible, inspectable, and acoustically active from both rooms (`False` = one-way peephole from `location` → `connects_to`). |
| `direction` | `str` | — | Optional canonical compass/vertical direction (`"north"`, `"up"`, etc.) from `location` to `connects_to` (automatically reversed from the far side). |
| `sight` | `bool \| str` | `"peek"` | `"peek"` (explicit `schaue durch <obj>` / `spähe durch <obj>` / `schaue <obj>`), `"clear"` (or `True`, which normalizes to `"clear"`: also exposes NPCs on minimap & cross-room AI sightlines), or `False`. Respects `is_open` / `transparent` / `STATE_BROKEN`. |
| `passable` | `bool \| str` | `False` | `False` (non-enterable), `True` / `"open"` (walkable when open or broken via direction or `gehe durch <portal>` / `back` / `zurück`), `"broken_only"`, or `"always"`. |
| `broken_passable` | `bool` | `False` | Allows walking (and `Pathfinder` routing) through a broken `passable: False` portal (e.g. a smashed window). |
| `light_spill` | `bool \| str` | `"spill"` | `"none"`/`False`, `"spill"`/`True` (shows exit/window glow from a dark room into a lit room), or `"full"` (open/transparent portal illuminates an adjacent dark room when the far side is lit). |
| `acoustic_open` / `acoustic_closed` | `float` | `0.9` / `0.2` | Sound transmission (`0.0–1.0`) when open/broken vs. closed (works with `lausche an <obj>` and ambient events). |
| `pass_items` / `max_pass_weight` | `bool \| str` / `float` | `False` / `inf` | Enables `wirf` / `schiebe` / `lege <item> durch <portal>` (`"always"` allows passing even when closed, e.g. mail slots; `max_pass_weight` caps total item kg). |
| `view_blocked_msg` / `look_through_desc` | `str` | — | Custom message when sight is blocked (e.g. closed shutter) or custom header when peeking through. |
| `on_peek` | `EffectData \| list[EffectData]` | — | Declarative effects executed when peeking through the portal. |

### Resources, Scales & Gravity

- **Stackable resources**: Give each stack a unique `id` (e.g. `scrap_1`, `scrap_2`) and a shared `"resource_id": "scrap_metal"`, `"is_resource": True`, `"count": 2`. Empty stacks (`count == 0`) contribute `0.0 kg`.
- **Income & containers**: Additional money/currency stacks can share `"resource_id": "dollars"` and start inside containers (`"type": "container"`, `"is_open": False`, `"is_locked": False`). The player opens the container, takes the stack, and resource recipes/conditions treat all such stacks as one pooled amount. This keeps bribes and shops funded without a separate wallet system; `"resource"` conditions sum the pool. `give` first tries matching transaction recipes (consuming their declared `ingredients`); only the legacy `received_<item>` gift fallback decrements a resource stack by one unit.
- **Scales (`is_scale: True`)**: Set `"is_scale": True` and `"type": "surface"` (or `"container"`); combine with `"scale_weight"` event conditions. Scales are immovable by default (unless `"movable": True`), report live display updates on `put`/`take` (optionally formatted via `"scale_display_fmt"` using `{scale}`/`{weight}`, e.g. for antique beam balances), and stop working when `state` is `"broken"` or `"sabotaged"` or when room `gravity == 0.0` (measured weight equals `mass * room.gravity`).
- **Qualitative Hand-Weighing (`wiege`/`weigh`)**: Estimates a liftable object's felt weight (`mass * gravity`, or custom `weight_hint`) or compares two objects (`wiege A gegen B`). Exact measurements require `lege <item> auf <waage>`.
- **Tabular Inventory (`inventar`/`i`)**: Displays held items in a 5-column table (`Item`, `Fundort`, `Gewicht`, `Kombinierbar`, `Eingesetzt`) plus `GameSnapshot["inventory_table"]`. Discovery room, tiered weight (`—` → qualitative feel via `wiege` → exact kg via single-item `is_scale` measurement), discovered combinability (`settings.inventory_combinable_hint`), and usage state persist in `item_meta` across Save/Load v2 and episode transfers.
- **Clickable Parser Affordances (`GameSnapshot["affordances"]`)**: Dynamically exposes safe, spoiler-free clickable chips for visible exits, NPCs, closed doors/portals, visible room objects (`schaue <item>`), unlocked dialogue topics, disambiguation choices, and utility commands (`schaue`, `inventar`, `notizen`, `lausche`, `warte`). Left-clicking a chip submits its regular German parser command; right-clicking inserts its entity/command text into the input line (disable via `settings.show_affordances = False` or toggle in the GUI with `F3`).
- **Systemic Gravity & Zero-G**: Rooms default to `"gravity": 1.0` and can be changed via `set_gravity`. At `gravity == 0.0`, all unblocked elevations in the room are directly reachable (`hoch`/`runter` float between levels), `drop` leaves items floating, and `MATTER_LIQUID` objects in open containers escape into the room (`floating: True`)—players can recapture them via `fange <liquid> mit <open_container>`, whereas restoring gravity while a liquid is floating permanently destroys it (`LOC_VOID`).

```python
{
    "id": "zero_g_calibration_lock",
    "trigger": "condition",
    "condition": {"type": "scale_weight", "item": "precision_scale", "op": ">=", "value": 2.0},
    "effects": [{"type": "set_gravity", "room": "lab_bay", "value": 0.0}],
}
```

### Durability & Destruction

| Field | Type | Description |
| :--- | :--- | :--- |
| `damage` | `int` | Tool breaking strength against `toughness`. |
| `toughness` | `int` | Resistance to generic `break_` (default `inf`; `0` breaks bare-handed). |
| `fragile` | `bool` | Breaks bare-handed; also shatters if used as a tool against a tougher target, door, or NPC. |
| `break_drops` | `list[str]` | Object IDs in `LOC_VOID` spawned into the room when the object breaks. |
| `break_noise` | `float` | Acoustic alert volume emitted via `AcousticsSystem` to nearby `guard` NPCs (default `0.9` with tool / `0.5` bare-handed). |
| `usable` / `movable` | `bool` | Overrides usability or takeability (`movable: True` allows taking scales/surfaces). |
| `hiding_spot` | `bool` | Allows `verstecke` / `hide` behind/under this object even if it is a `fixture` or under 100 kg (disabled when `STATE_BROKEN`). |

- Breaking a container unlocks/opens it and spills its contents into the room (liquids spill to `LOC_VOID` in `>0g` or float in `0g`).
- `fix` restores the original description (`_orig_desc`) alongside `state = "normal"`.
- `STATE_BROKEN` disables tools (repair, `reach`, `acoustic_boost`), `climbable` fixtures, and scales.

---

## 5. NPCs, States, AI, Dialogues & Orders (`npcs.py`)

`NPCS` is a `list[NPCData]`. Every NPC must have a unique `id`, `name`, and valid `location` (a `room_id`, or `LOC_VOID` if `remote_comms: True`).

### Core & AI Fields

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `str` | Unique NPC ID. |
| `name` | `str` | Display name. |
| `aliases` | `list[str]` | Aliases for dialogue, resolver, and orders. |
| `location` | `str` | Starting `room_id` (or `LOC_VOID` for `remote_comms: True` or conditionally spawned NPCs). |
| `level` | `int` | Elevation level (`0` by default). |
| `behavior_id` | `str` | Built-in behavior tree: `"idle"`, `"routine"` (runs weighted `schedule`), `"guard"` (investigates noise, greets, runs `schedule` or `waypoints`), or `"fearful"` (flees when player is near, else `schedule` / nervous idle). |
| `speed` | `float` | Rooms moved per minute (`1.0` default). |
| `can_open_doors` | `bool` | If `True`, pathfinding and autonomous movement treat unlocked closed doors as passable and automatically open them when traversing. |
| `alive` / `incapacitated` | `bool` | Runtime or state lifecycle flags (`True`/`False`). When `alive is False` or `incapacitated is True`, AI movement pauses, `talk`/`give`/`order` refuse interaction, and `alive: False` hides the NPC from room presence. |
| `waypoints` | `list[str]` | Room IDs for `"guard"` patrol. |
| `schedule` | `list[dict]` | Weighted activity zones & mandatory appointments (`rooms` / `target`, `start_time`/`end_time` in minutes OR `"from"`/`"to"` as `"HH:MM"` strings, `condition`, `stay_minutes`, `mandatory`, `priority`). |
| `overrides` | `list[dict]` | Condition-triggered mandatory overrides (`condition`, `target`, `priority`, optional `concealed_name`) that take precedence over schedules and reactive AI. `concealed_name` masks the NPC's name in room movement broadcasts, room presence (`look`/room entry/GUI HUD), and hidden-spot sightlines (and omits the portrait in GUI snapshots) while the override is active. |
| `remote_comms` | `bool` | If `True` (with `location: LOC_VOID`), NPC is reachable via `talk` from anywhere without appearing in physical room NPC lists. |
| `personality` | `str` | English character description for LLM dialogue grounding. For onboard AIs/robots, phrase as a telemetry/operations interface (avoid phrasing that triggers `"As an AI..."` refusals). |
| `knowledge` | `list[str]` | Optional compact list of immutable character background facts exposed in LLM dialogue grounding (`build_world_context()`). |
| `img` | `str` | Portrait image key (must be a PNG with transparent background). |

### Weighted Schedules & Situation Overrides

`AISystem.process_all_npcs()` evaluates NPC autonomy in strict priority order:
`active_order` (player order) → `overrides` (e.g. sector alarm) → `schedule` with `mandatory: True` → Behavior Tree (reactive AI → weighted `schedule` → `waypoints`/`idle`). Once an override or mandatory window ends, the NPC automatically returns to its normal routine.

- **Stealth Approach Pre-Warnings (`AISystem`):** When an NPC approaches the player's current room, the engine emits up to three automatic warning cues so players searching private spaces have fair reaction time:
  1. **1-Tick Door-Handle Pre-Warning:** If the NPC tries to enter `game.location` through a closed, unlocked door or `openable` portal, entry pauses for 1 tick and logs `NPC_DOOR_HANDLE_WARNING` before opening the door and entering on the next tick (other rooms are not delayed).
  2. **Audible Footsteps:** When an NPC is 1 step away (`path[0] == game.location`) and `AcousticsSystem` transmission reaches `>= 0.15`, directional footsteps (`NPC_APPROACH_FOOTSTEPS_*`) are logged once.
  3. **Visual Sight through `clear_sight` Portals:** When a visible NPC (`player` not hidden, adjacent room lit) is within 3 steps (`game.location in path[:3]`) and visible from `game.location` via a `clear_sight` portal, `NPC_APPROACH_PORTAL_SIGHT` is logged (respecting `concealed_name`).

```python
"schedule": [
    {
        "id": "briefing",
        "from": "10:00",  # Or integer offsets: "start_time": 10, "end_time": 20
        "to": "10:20",
        "target": "briefing_room",
        "mandatory": True,
        "priority": 10,
    },
    {
        "id": "shift_routine",
        "rooms": {"lab": 70, "corridor": 20, "cantina": 10},
        "stay_minutes": 5,
    },
],
"overrides": [
    {
        "id": "sector_c_alarm",
        "condition": {"type": "knowledge", "value": "alarm_sector_c"},
        "target": "sector_c",
        "priority": 100,
    },
],
```

### `states` Hydration & `dialogue`

Use `initial_state` + `states` to swap `behavior`, `visuals`, and `dialogue` cleanly via `set_npc_state`:

```python
{
    "id": "rusty",
    "name": "Rusty (MK-1 Bot)",
    "aliases": ["rusty", "bot"],
    "location": "workshop",
    "initial_state": "malfunction",
    "state": "malfunction",
    "states": {
        "malfunction": {
            "visuals": {"desc": "His status light blinks red."},
            "behavior": {"behavior_id": "idle"},
            "dialogue": {
                "greeting": "BEEP. NAVIGATION OFF-LINE.",
                "default": "SYSTEM CRITICAL.",
            },
        },
        "repaired": {
            "visuals": {"desc": "His status light glows steady green."},
            "behavior": {"behavior_id": "idle"},
            "dialogue": {
                "greeting": "Rusty online. Ready for instructions.",
                "status": {
                    "label": "Report status",
                    "text": "All actuators nominal.",
                    "condition": "rusty_ai_linked",
                    "effect": {"type": "learn", "fact": "rusty_checked"},
                    # Optional: "hidden": True (hides from numbered options)
                    # Optional: "always_visible": True (keeps numbered option visible even in settings.dialogue_mode="freeform", e.g. structured closing interrogations)
                    # Optional: "intent": "Short English summary for the LLM semantic topic router"
                    # Optional: "keywords": ["word1", "word2"] (triggers hidden/visible option via free-text keyword match; umlauts ä/ö/ü/ß normalize automatically)
                    # Optional: "show_item": "item_id" (or list of item IDs; triggers on `zeige <item> [npc]`, also usable directly in active dialogue)
                    # Optional: "llm_secret": True (withholds fact from NPC LLM knowledge prompt)
                    # Optional: "transaction": "recipe_id" (executes a COMBINATIONS recipe when chosen)
                    # Special reserved dialogue keys: "caught_stealing" and "caught_snooping" (hidden from menus/router; triggered when this NPC catches the player taking/opening their private property, supporting {target} and {npc})
                    # Optional conditional greeting list per dialogue state: "greetings": [{"priority": 10, "condition": ..., "text": "..."}] (highest-priority matching entry overrides static "greeting")
                },
            },
        },
    },
}
```

### NPC Order System (`orders`)

Players can issue direct orders using natural phrasing:
- `"<npc>, go north!"` / `"<npc>: geh nach norden"` / `"<npc> n"`
- `"<npc>, go to <room_name>"`
- `"<npc>, follow me."` / `"<npc>, folge mir"`
- `"<npc>, stay here"` / `"<npc>, bleib hier"`
- `"<npc>, dismiss"` / `"<npc>, weitermachen"`
- `"befiehl <npc> <order>"` / `"order <npc> <order>"`

By default, NPCs **refuse** orders. To make an NPC obey—always, when repaired/AI-linked, or only during a specific quest—add an `orders` block (top-level or inside `states.<state>.behavior`):

```python
"orders": {
    # Optional explicit toggle (defaults to True if "condition" or "custom_orders" is set)
    "enabled": True,
    # Optional condition evaluated on every order AND every tick while following
    "condition": {
        "type": "all",
        "conditions": [
            {"type": "npc_state", "npc": "rusty", "state": "repaired"},
            "rusty_ai_linked",
        ],
    },
    # Optional allow-list of built-in order types: "move", "goto", "follow", "stay", "dismiss"
    "allowed": ["move", "goto", "follow", "stay", "dismiss"],
    # Allow ordering from another room (e.g. via station comms)
    "remote": True,
    # Optional custom feedback templates ({npc}, {direction}, {room}, {order})
    "accept_msg": "{npc} beeps affirmatively.",
    "refuse_msg": "{npc} does not respond to commands.",
    "blocked_msg": "{npc} reports the path is blocked.",
    # Optional declarative custom orders
    "custom_orders": {
        "scan": {
            "aliases": ["scanne", "scannen"],
            "condition": {"type": "quest_state", "quest": "sector_sweep", "status": "active"},
            "message": "{npc} sweeps the room with its sensors.",
            "refuse_msg": "{npc} has no active scan mission.",
            "effects": {"type": "learn", "fact": "sector_scanned"},
        }
    },
}
```

> [!TIP]
> If an NPC is following the player under a `quest_state` condition, `AISystem` automatically clears `active_order` as soon as the quest completes or fails.

### LLM Dialogue & Provider Fallback Configuration

LLM dialogue is optional and strictly grounded via `engine/systems/llm_grounding.py` (the simulation remains authoritative; invalid replies fall back to authored text). Configure providers in `data/config.json` (`system`), on `CHAPTER_CONFIG`, or via environment variables:

| Config Key | Env Var | Description |
| :--- | :--- | :--- |
| `use_llm_dialogue` | — | Enables LLM rephrasing/free-reply (`llm_enabled` in `data/config.json`). |
| `llm_url` | `NARRATRIX_LLM_URL` | Primary OpenAI-compatible `/v1/chat/completions` URL. |
| `llm_model` | `NARRATRIX_LLM_MODEL` | Primary model name (default: `gemma4:12b`). |
| `llm_api_key` | `NARRATRIX_LLM_API_KEY` | Optional Bearer token for the primary provider. |
| `llm_fallback_url` | `NARRATRIX_LLM_FALLBACK_URL` | Optional secondary provider URL. |
| `llm_fallback_model` | `NARRATRIX_LLM_FALLBACK_MODEL` | Model name for the secondary provider. |
| `llm_fallback_api_key` | `NARRATRIX_LLM_FALLBACK_KEY` / `NARRATRIX_LLM_FALLBACK_API_KEY` | Optional Bearer token for the secondary provider. |
| `llm_providers` | — | Ordered list of `{"url", "model", "api_key", "api_key_env"}` provider dicts. |

Failing providers enter a short per-`(url, model)` cooldown (`30s`) so subsequent turns fall back immediately without blocking the GUI.

- **Freeform Dialogue & Two-Stage Topic Router:** Set `settings.dialogue_mode` to `"freeform"` to hide numbered `[1]/[2]` prompts (except structured options marked `"always_visible": True`) and prompt players with natural questioning, `zeige <item>`, or `notizen` (driven by optional merged `knowledge_notes` mapping `fact_id -> prose`). On free input, `DialogueHandler.step` first runs deterministic exact-key / longest-keyword matching across all unlocked topics and—when no keyword matches in `"freeform"` or `"hybrid"` mode with `use_llm_dialogue=True`—invokes `DialogueSystem.route_topic_via_llm` (using `"intent"`/`"label"` descriptions) to trigger the matching topic and its `effects` authoritatively. Topics with `transaction` or untriggered state-mutating/`learn` effects are withheld from `_known_facts_for_npc()` so free LLM chat cannot spoil unlearned secrets without running their effects.

---

## 6. Crafting & Combinations (`items.py`)

`COMBINATIONS` is a list of recipes. **Important:** `verb` **must** be `"use"` or `"break"` (synonyms like *reparieren*, *anwenden*, *schlagen* are mapped automatically by the dispatcher).

```python
COMBINATIONS = [
    {
        "id": "repair_chip",               # Optional stable ID for dialogue transactions
        "verb": "use",
        "items": ["broken_chip", "soldering_iron"],
        "ingredients": {"wire": 1},        # Consumed from inventory
        "tools": ["soldering_iron"],       # Required in inventory, not consumed
        "station": "workbench",            # Required reachable object in room
        "blueprint": "knows_chip_repair",  # Required knowledge fact
        "result": "repaired_chip",         # Existing object moved to inventory
        "condition": {"type": "knowledge", "value": "repaired_once", "not": True},
        "message": "You solder the broken traces back together.",
        "refusal": "You lack the parts to repair the chip.",  # Optional failure text
        "effects": [{"type": "learn", "fact": "repaired_once"}],
    }
]
```

> **Dialogue transactions / bribes:** A recipe may target an NPC in `items` and consume a
> resource (e.g. `"items": ["dollars", "bob"]`, `"ingredients": {"dollars": 25}`).
> Reference the recipe by its `id` in a dialogue option via `"transaction": "bribe_bob"`;
> when the player selects the option, `CraftingSystem.perform_recipe` runs the recipe,
> consumes the resource and applies the effects. If the recipe fails, `refusal` (or the
> default crafting message) is shown and the option's text/effects are skipped.
> The `give` command also tries matching `use` recipes before the legacy
> `received_<item>` gift reaction, so `gib dollars an bob` and the menu option share the
> same logic. Keep bribes optional and repeatable unless a `condition` intentionally
> gates them; never make a required clue depend solely on a paid transaction.

---

## 7. Events, Conditions & Effects (`events.py`)

### Event Structure
Events live in `narrative_matrix` or `events`. Supported `trigger` types:
- `"time"`: fires when `game.time >= trigger_time`
- `"location"`: fires when `game.location == event["location"]` (or `value`)
- `"condition"`: fires when `condition` evaluates to `True`
- `"complex"`: fires when `conditions` combined with `operator` (`"AND"` / `"OR"`) evaluate to `True`
- `"manual"`: only fires via `{"type": "trigger_event", "id": "..."}`

Additional fields:
- `repeat: bool` (at most once per turn), `condition` (extra guard on `time`/`location` triggers)
- `origin_id: str`, `sound_msg: str`, `muffled_msg: str`, `volume: float` (acoustic propagation to adjacent rooms & `listen_effects`; `lausche` / `listen` evaluates active sound sources from both `narrative_matrix` events and active `narrative_trees` branches)
- `description`, `title`, `message`, `quest_start`, `quest_update`, `quest_complete`, `effects`
- Timed wait: `warte <N>` advances one minute at a time and `warte bis HH:MM` advances minute-by-minute toward the target clock time, interrupting immediately if a new log message, dialogue change, or state transition occurs.

### Supported Conditions (`SUPPORTED_CONDITIONS`)

Any condition dict also supports `"not": True`. A bare string `"my_fact"` is shorthand for `{"type": "knowledge", "value": "my_fact"}`.

| `type` | Required / Optional Keys | Meaning |
| :--- | :--- | :--- |
| `"knowledge"` | `value: str` | Player knows `value`. |
| `"location"` | `value: str` | Player is in `room_id`. |
| `"item_location"` | `item: str`, `location: str` | Object is at `location`. |
| `"inventory"` | `item: str` (alias: `value`) | Shorthand for `item` in `"inventory"`. |
| `"resource"` | `item` / `resource` / `id: str`, `amount: int \| float`, optional `op` (`"==" \| ">=" \| "<=" \| ">" \| "<"`) | Sums matching inventory stacks by object id or `resource_id` and compares the total against `amount` (default `op=">="`). Use for affordability gates. |
| `"hidden"` | Optional `value` or `item` (`object_id`) | True if player is hidden (or hidden in that specific object). |
| `"dialogue_active"` | Optional `value: bool` (default `True`) | True if a conversation with an NPC is currently active (e.g. `{"type": "dialogue_active", "not": True}` to defer events until dialogue ends). |
| `"object_state"` | `item` (or `id`), optional `state`, `is_open`, `is_locked`, `lit` | Matches object properties (falls back to NPC lookup if ID is an NPC). |
| `"scale_weight"` | `item` / `id` / `target` / `container`, `value: float`, optional `op` (`"==" \| ">=" \| "<=" \| ">" \| "<"`), `tolerance: float` | Compares measured weight (`mass * room.gravity`) on an operational non-zero-G scale against `value` (default `op="=="`, `tolerance=0.001` kg). |
| `"gravity"` | `value: float`, optional `room: str`, `op` (`"==" \| ">=" \| "<=" \| ">" \| "<"`), `tolerance: float` | Compares room gravity (default current room) against `value`. |
| `"npc_state"` | `npc: str`, `state: str` | NPC's `state` equals `state`. |
| `"npc_location"` | `npc: str`, `location: str` | NPC is in `location`. |
| `"npc_order"` | `npc: str`, `order: str \| None` | NPC's `active_order["type"]` equals `order`. |
| `"room_state"` | `room: str` (alias: `target`), `state: str` (alias: `value`) | Matches `rooms[room]["state"] == state`. |
| `"room_dark"` | Optional `room: str` (defaults to current room), optional `value: bool` (default `True`) | True if `game.is_room_dark(room) == value` (takes both natural darkness and active light sources into account). |
| `"weather"` | `value: str` or `values: list[str]` | Matches `game.weather` against `value` (or any entry in `values`). |
| `"quest_state"` | `quest: str` (alias: `id`), optional `status`, `stage`, `outcome`, `visited_stage` | Matches quest state/history. |
| `"stability"` | `value: float`, `op: "<" \| "<=" \| ">" \| ">=" \| "=="` | Compares `game.stability`. |
| `"event_triggered"` | `id: str` (alias: `event`) | Event has already triggered. |
| `"npc_with_player"` | `npc: str` | NPC is in the same room as the player. |
| `"npcs_together"` | `npcs: list[str]` | All listed NPCs are currently in the same valid room. |
| `"rel_value"` | `source` (or `npc`), optional `target` (default `"player"`), and any of `metric` (`"trust"`/`"suspicion"`) + `value`/`op`, `attitude`, `attitudes: list[str]`, `tag: str` | Evaluates the `RelationshipManager` record between `source` and `target`. |
| `"clock_state"` | `clock` (or `id`), and at least one of `value` + `op`, `ratio` (`0.0..1.0`) + `op`, `completed: bool`, `active: bool` | Evaluates the progression clock state (`current`, normalized `ratio`, `completed`, `active`). |
| `"has_trait"` | `trait: str` (or `value: str`) | True if any carried intact item's or active global `passive_effects` entry exposes `trait`. |
| `"all"` / `"any"` | `conditions: list[ConditionSpec]` | Recursive `AND` / `OR` tree. |
| `"complex"` | `conditions: list[ConditionSpec]`, `operator: "AND" \| "OR"` | Recursive boolean group. |

### Supported Effects (`SUPPORTED_EFFECTS`)

| `type` | Keys | Behavior |
| :--- | :--- | :--- |
| `"move_npc"` / `"teleport_npc"` | `npc`, `room` (or `target`) | Pathfinds (`move_npc`) or moves instantly (`teleport_npc`). |
| `"move_player"` / `"teleport_player"` | `room` (or `target`) | Moves player to room and logs room description. |
| `"set_state"` / `"set_npc_state"` | `npc`, `value` | Transitions NPC to `states[value]`. |
| `"learn"` | `fact` (alias: `value`) | Adds `fact` to `game.knowledge` (logs `(Wissen erhalten: ...)` only if `show_knowledge_notifications` is `True` in `data/config.json` -> `system` or chapter `settings`, default `False`). |
| `"forget"` | `fact` (alias: `value`) | Removes `fact` from `game.knowledge`. |
| `"spawn_item"` / `"receive_item"` | `item` (or `item_id`), optional `location` (default `"inventory"`) | Moves existing item to `location`. |
| `"update_object"` | `target`, `updates: dict` | Merges `updates` into an object or NPC dict (ends active dialogue if NPC moves, dies, or becomes incapacitated). |
| `"update_room"` | `room` (or `target`), `updates: dict` | Merges `updates` into `rooms[room]` (e.g. `desc`, `img`, `state`, `exits`, `outdoor`). |
| `"set_room_state"` | `room` (or `target`), `value: str` | Sets `rooms[room]["state"] = value`. |
| `"set_room_dark"` | Optional `room` (`room_id` or `"all"`, defaults to current room), `value: bool` | Sets `rooms[room]["dark"] = value` (e.g. for power outages or restored room lighting). |
| `"set_light"` | `target` (or `item`/`id`), `value: bool` (or `lit: bool`), optional `fuel: float` | Turns a light source on/off (stays `False` if broken, sabotaged, or empty) and optionally refills/sets its `fuel` (clamped to `max_fuel` when defined). |
| `"set_weather"` | `value: str` | Updates global `game.weather` (storm/cyclone weather applies `0.5×` outdoor acoustic damping). |
| `"damage_stability"` | `value: float` | Subtracts from `game.stability`. |
| `"advance_time"` | `value: int` (alias: `minutes`) | Advances `game.time` by a positive integer number of minutes (e.g. overnight sleep transitions). |
| `"set_gravity"` | `value: float`, optional `room: str \| "all"` | Sets room gravity (`>= 0.0`) for `room` (default current room) or `"all"`. |
| `"game_over"` | `reason: str` | Logs alarm and sets `game.game_over = True`. |
| `"trigger_event"` | `id: str` | Executes a manual/other event by ID. |
| `"message"` | `message: str` (alias: `text`), optional `log_type` (default `"info"`) | Logs a message. |
| `"quest_start"` | `id` (or `quest`) | Starts quest at `start_stage`. |
| `"quest_update"` | `id`/`quest` + `stage: int` (or `quest_update: {id, stage}`) | Advances quest stage. |
| `"quest_complete"` / `"quest_fail"` | `id` (or `quest`), optional `outcome: str` | Completes or fails quest. |
| `"modify_rel"` | `source` (or `npc`, defaults to `context_npc` in NPC hooks), optional `target` (default `"player"`), plus `trust_delta`/`trust_set`, `suspicion_delta`/`suspicion_set`, `attitude`, `add_tags`, `remove_tags`, `symmetric: bool` | Updates the relationship between two actors (`trust` clamped to `-100..100`, `suspicion` to `0..100`), derives `attitude` automatically when omitted, and supports symmetric updates. |
| `"clock_tick"` | `clock` (or `id`), optional `delta: int` (default `1`), optional `activate: bool` | Advances or rewinds a plot clock and fires crossed thresholds / `on_complete`. |
| `"clock_set"` | `clock` (or `id`), `value: int >= 0`, optional `active: bool`, optional `reset_thresholds: bool` | Sets a plot clock directly (clamped to `[0, max]`), optionally resetting crossed threshold flags. |
| `"clock_start"` / `"clock_stop"` | `clock` (or `id`) | Enables or pauses automatic ticks (`tick_on_time`, `tick_on_noise`, `tick_on_witness`) for that clock. |
| `"load_chapter"` | `chapter` (or `target`) | Queues transition to the next chapter module path. |

### First-Class Relationships (`relationships`)
Modules/chapters can declare top-level `"relationships"` (merged by `(source, target)` across `common` and chapter layers):

```python
RELATIONSHIPS = [
    {
        "source": "maguy",
        "target": "player",          # optional; defaults to "player"
        "trust": 25,                 # -100..100 (default 0)
        "suspicion": 0,              # 0..100 (default 0)
        "attitude": "friendly",      # hostile | wary | neutral | friendly | allied
        "tags": ["client"],
        "symmetric": False,          # True mirrors the record onto (target, source)
        "carry_over": True,          # Transfers across load_chapter (default True)
    }
]
```

- **Systemic Coupling:**
  - `CommonHandler.check_observed_action()` automatically reduces trust and raises suspicion when an owner (`caught_stealing` / `caught_snooping` / `caught_vandalism`) or witness (`witnessed_snooping`) catches the player (opt out per object/room with `"rel_impact": False`).
  - `AISystem._check_owner_tampering()` automatically penalizes the room/object owner when they enter or remain in a room where the player left owned containers open or changed object states (`is_open`, `is_locked`, `state`, `lit`) without restoring them first: regular container left open (`trust -5`, `suspicion +12`, tag `left_container_open`), other state changes (`trust -5`, `suspicion +10`, tag `tampered_private_object`), broken/sabotaged object (`trust -15`, `suspicion +25`, tag `tampered_private_object`), and compromised secret `hide_container_tag: True` container (`trust -15`, `suspicion +25`, tag `tampered_secret_container`). Closing/restoring the object before the owner sees it avoids suspicion; `rel_impact: False` and `private: False` opt out cleanly, and `tamper_tracker` is persisted in Save/Load v2.
  - `NPCData["orders"]` supports `"min_trust"`, `"max_suspicion"`, and `"forbid_attitudes"` (defaults to forbidding `"hostile"`); `AISystem` automatically cancels an `active_order` if obedience fails.
  - `guard` NPCs become more alert to faint noises when `suspicion >= 60` or `attitude == "hostile"` (threshold `0.12` instead of `0.20`).
  - `llm_grounding.build_world_context()` injects active non-neutral relationships under `"Relationships:"` in English.
  - Saved atomically in Save/Load v2 (backward compatible with older saves without `"relationships"`) and transferred across episodes when `carry_over: True`.

### Plot Clocks (`clocks`)
Chapters and common modules can define top-level `clocks` (`dict[clock_id, ClockDefinitionData]`) for escalation, countdown, or investigation progress meters:

```python
CLOCKS = {
    "island_suspicion": {
        "title": "Misstrauen auf Maupiti",
        "max": 6,
        "initial": 0,
        "active": True,
        "carry_over": True,         # Preserve clock progress across load_chapter
        "tick_on_witness": 1,       # Auto-tick whenever caught by an owner/witness
        # Optional: "tick_on_time": 10, "tick_on_noise": 1, "noise_min_volume": 0.4, "noise_rooms": [...]
        # Optional: "condition": {...}
        "on_threshold": [
            {"at": 3, "message": "Rumors start spreading.", "once": True},
        ],
        "complete_message": "Everyone suspects you.",
        "on_complete": [{"type": "modify_rel", "npc": "bruce", "suspicion_delta": 15}],
    }
}
```

- **Automatic Coupling:** `tick_on_time` accumulates elapsed minutes cleanly across `GameState.tick()`, `tick_on_noise` listens to `AISystem.notify_noise()`, and `tick_on_witness` triggers via `CommonHandler.check_observed_action()` (opt out per object/room via `"clock_impact": False`).
- **Persistence:** Clock states (`current`, `active`, `completed`, `fired_thresholds`, `time_acc`) are saved atomically in Save/Load v2 (backward compatible with saves lacking `"clocks"`) and transferred across `load_chapter` when `carry_over: True`.

### Declarative Prototypes & Presets (`archetypes` / `extends` / `template: True`)
Rooms, objects, and NPCs can inherit defaults from built-in presets or module/chapter `"archetypes"` via `"extends": "<name>"` or `"extends": ["<base_a>", "<base_b>"]` (expanded automatically by `StoryLoader` and `validate_game_config()` before reference validation):

- **Built-in Object Archetypes:** `oil_lantern`, `flashlight`, `glass_window`, `wooden_door`, `heavy_door`, `porthole`, `locked_cabinet`, `open_surface`, `hiding_spot`, `listening_tool`, `scale`, `readable_note`.
- **Built-in Room & NPC Archetypes:** `outdoor_room`, `dark_interior`, `zero_g_room`, `routine_npc`, `guard_npc`, `remote_ai`.
- **Custom Presets & Templates:** Define `"archetypes": {"objects": {...}, "rooms": {...}, "npcs": {...}}` in `COMMON_CONFIG` or `CHAPTER_CONFIG` (chapter overrides common), or mark any local entry with `"template": True` to use it as a reusable prototype without spawning it at runtime. Nested dicts (e.g. `orders`) merge recursively; `"extends"` and `"template"` are stripped after expansion.

### Passive Traits & Status Effects (`passive_effects`)
Carried non-broken/non-sabotaged items and top-level `config["passive_effects"]` (merged by `id` across common/chapter layers) can declare continuous passive modifiers evaluated live by `PassiveEffectSystem`:

```python
"passive_effects": [
    {
        "trait": "smells_of_kerosene",          # checkable via {"type": "has_trait", "trait": "..."}
        "condition": {"type": "room_dark", "not": True},  # optional gate
        "require_lit": False,                   # True requires item to be actively lit
        "noise_multiplier": 0.5,                # scales player-room AISystem.notify_noise volume (0..3)
        "acoustic_boost": 0.45,                 # passive AcousticsSystem listening boost (0..1)
        "stability_damage_multiplier": 0.5,     # scales positive damage_stability amounts (0..3)
        "provides_light": False,                # illuminates current room without regular fuel drain
        "disguise_as": "a harbor sailor",       # exposed to local NPCs in LLM grounding
        "scent": "sharp lamp kerosene",         # exposed in LLM grounding
        "llm_note": "Scent clings to coat.",    # custom English note for LLM grounding
    }
]
```

---

## 8. Branching Quests & Episode Chaining

### Branching Quests (`QUESTS`)
Quest stage keys are integers. Non-linear quests can declare `transitions`, `outcomes`, and `exclusive_with`:

```python
QUESTS = {
    "reactor_choice": {
        "title": "Core Stabilization",
        "desc": "Decide how to stabilize the core.",
        "stages": {
            1: "Investigate the cooling manifold",
            2: "Reroute auxiliary power",
            3: "Vent plasma safely",
        },
        "start_stage": 1,
        "transitions": {1: [2, 3]},
        "outcomes": {
            "aux_power": "Stabilized via auxiliary grid.",
            "plasma_vent": "Stabilized via emergency vent.",
        },
        "exclusive_with": [],
    }
}
```

Use `validate_quest_state_graph(config)` from `engine/analysis.py` to statically verify there are no unreachable stages, dead-end loops, or asymmetric `exclusive_with` links.

### Narrative Trees (`narrative_trees`)
In addition to flat `narrative_matrix` events and journal `quests`, chapters can define **branching event trees** (`narrative_trees`) for mutually exclusive decisions, timed fallbacks, and multi-episode consequences:

```python
NARRATIVE_TREES = {
    "ep1_roy_breakin": {
        "title": "Der Einbruch in Maries Zimmer",
        "start_node": "idle",
        "auto_start": True,
        "carry_over": True,          # Persist state across load_chapter
        "depends_on": [],            # Optional topological ordering
        "exclusive_with": [],        # Optional mutually exclusive trees
        "nodes": {
            "idle": {
                "branches": [
                    {
                        "id": "start_approach",
                        "priority": 100,
                        "to": "approaching",
                        "condition": {"type": "knowledge", "value": "clue_found"},
                        "message": "Schritte nähern sich.",
                        "effects": [{"type": "learn", "fact": "intruder_near"}],
                    }
                ],
            },
            "approaching": {
                "branches": [
                    {
                        "id": "timeout",
                        "priority": 10,
                        "to": "resolved",
                        "condition": {"type": "time_in_node", "op": ">=", "value": 15},
                    }
                ],
            },
            "resolved": {
                "terminal": True,
                "outcome": "timed_out",
                "on_enter": {"message": "Die Situation ist geklärt."},
            },
        },
    }
}
```

- **Tree & Proximity Conditions:**
  - `tree_state`: `{"type": "tree_state", "tree": "ep1_roy_breakin", "node": "...", "visited_node": "...", "visited_branch": "...", "outcome": "...", "status": "completed"}` (also works across episodes for `carry_over: True` trees).
  - `time_of_day`: `{"type": "time_of_day", "phase": "night"}` (`morning`, `afternoon`, `evening`, `night`, `day`, `dark`) or `{"type": "time_of_day", "from": "18:30", "to": "06:00"}` (supports midnight wrap-around).
  - `time_in_node`: `{"type": "time_in_node", "op": ">=", "value": 10}` (optional `"tree": "..."`; defaults to the currently evaluated tree).
  - `npc_with_player`: `{"type": "npc_with_player", "npc": "bob"}`
  - `npcs_together`: `{"type": "npcs_together", "npcs": ["bob", "roy"]}`
- **Tree Effects:** `tree_start`, `tree_cancel`, `tree_jump` (e.g. `{"type": "tree_jump", "tree": "...", "node": "..."}`).
- **Static Validation & Mermaid Export:** `python -m tools.validator --all` automatically checks reachability, non-terminal dead-ends, dependency cycles, `tree_state` references, and exclusive-branch producer/consumer deadlocks. Visualize trees via:
  ```bash
  python -m tools.validator --export-trees data.modules.maupiti.chapters.ep1_disappearance.config
  ```

### Episode Chaining (`load_chapter`)
When a `load_chapter` effect triggers, `GameState.export_transfer_state()` transfers:
- All carried inventory items (including nested contents)
- `knowledge`
- `time` and `stability` (`time` resets to `0` if the target chapter defines `meta.clock_start_minutes`, so each clock-based episode starts at its configured `clock_start_minutes`)
- `fired_common_event_ids` (only event IDs declared in `common_module`; chapter-local IDs stay isolated)
- `persisted_objects` (full state of any item with `persist_across_chapters: True`)
- `room_states` (per-room `state` overrides) and `weather`
- `trees` (`carry_over: True` narrative trees, automatically shifting `entered_at` when switching to a chapter with `meta.clock_start_minutes`)
- `recent_logs` (the last 5 log entries for seamless narrative continuity)

`load_chapter` works as a regular effect in events, dialogues, combinations, and `narrative_trees` branches, enabling linear campaigns, optional side-chapters, and multiple ending chapters. Running `python -m tools.validator --all` (or `--module <id>`) automatically validates the module-level chapter graph (reachability from `start_chapter`, valid `load_chapter` targets, and cross-chapter `tree_state` references against `carry_over: True` ancestor trees). Visualize a module's chapter graph via:
```bash
python -m tools.validator --module deep_zero --export-chapters
```

> [!WARNING]
> Prefix episode-specific knowledge flags (e.g. `ep1_quest_started`, `ep2_quest_started`) so flags from Episode 1 do not accidentally satisfy conditions in Episode 2.

### Inline Text Logic & Parameterized Snippets (`text_template` / `snippets`)
Narratrix supports lightweight declarative inline templates across room descriptions (`desc`, `dark_desc`, `desc_variants`, `desc_addons`), object descriptions, NPC dialogue prose (`greeting`, `greetings`, `default`, topics), events/`narrative_trees` (`description`, `message`, `sound_msg`, `muffled_msg`), `message`/`game_over` effects, and clock threshold/completion messages.

> [!IMPORTANT]
> Templates are strictly declarative (`engine/text_template.py`). Arbitrary Python directives such as `@py:`, `@endpy`, `@python`, `@exec`, or `@eval` are rejected at load/validation time.

- **Conditional blocks (`@if` / `@elif` / `@else` / `@endif`):**
  - Inline: `"@if weather:rain: Es regnet.@elif dark: Stockdunkel.@else: Alles ruhig.@endif"`
  - Multi-line (standalone directive lines consume their own trailing newline):
    ```text
    Vorwort.
    @if knows:seen_ledger and not dark:
    Du erkennst die Handschrift sofort.
    @else:
    Ohne Hinweise sagt dir der Raum wenig.
    @endif
    ```
  - **Supported declarative predicates** (combinable via `and`, `or`, `not` / `!`, parentheses `(...)`):
    `knows:<fact>`, `has:<item>`, `trait:<trait>`, `dark` / `dark:<room>`, `weather:<val>`, `location:<room>` (`in:<room>`), `room_state:<state>` / `room_state:<room>.<state>`, `item_at:<item>@<loc>`, `obj:<id>.<is_open|is_locked|lit|state> [==|!= val]`, `npc_state:<npc>.<state>`, `npc_at:<npc>@<room>`, `npc_here:<npc>`, `quest:<id>.<status|stage>`, `tree:<id>.<node>` / `tree:<id>.status == <val>`, `event:<id>`, `phase:<morning|afternoon|evening|night|day|dark>`, `hidden`, `stability <op> <num>`, `gravity[:room] <op> <num>`, `resource:<item> [<op> <num>]`, `rel:<src>[->tgt].<trust|suspicion|attitude|tag:<tag>> ...`, `clock:<id> <op> <num>` / `clock:<id>.<active|completed|ratio>`, `param:<name> [==|!= val]`.
- **Expressions (`{expr}`):** `{time}`, `{turn}`, `{weather}`, `{room}`, `{room_name}`, `{stability}`, `{npc}`, `{npc_name:<id>}`, `{obj:<id>}`, `{obj_name:<id>}`, `{item:<id>}`, `{room:<id>}`, `{resource:<id>}`, `{rel:<src>[->tgt].<trust|suspicion|attitude>}`, `{clock:<id>[.max|.ratio]}`, `{snippet:<name>(k="v")}` (plus bare `{object_id}`/`{room_id}` placeholders in room texts).
- **Glue (`<>`):** Joins adjacent lines across whitespace/newlines while keeping a single space when written next to `<>` on the non-newline side (e.g., `"Satz 1. <>\nSatz 2."` -> `"Satz 1. Satz 2."`, `"Wort<>\nende"` -> `"Wortende"`).
- **Reusable `snippets` (Common + Chapter merge):** Define `snippets` in `common/config.py` or chapter configs as plain strings or `{"text": "...", "defaults": {"tone": "neutral"}}`, invoke with `@include name(tone="ruhig")` or `{snippet:name(tone="ruhig")}`, and let `validate_game_config()` catch syntax errors, unknown predicates, missing snippets, or include cycles automatically.

### Optional Dialogue & Narrative-Tree DSL (`engine/narrative_dsl.py` / `.ndsl`)
For prose-heavy NPC dialogues and multi-stage `narrative_trees`, authors can optionally write Bardic-inspired declarative text blocks via per-NPC `dialogue_dsl` (`str` or `{state: dsl}`), chapter/common `dsl` strings, `narrative_trees_dsl`, or external `.ndsl` files referenced in `dsl_files`. Everything compiles strictly into canonical `schema.py` dicts prior to `validate_game_config()` and remains 100% compatible with `tools.validator` and save/load persistence.

```text
:: macro island_tip(topic_id, label="Tipp")
  + {topic_id} "{label}" keywords="tipp, hinweis":
    Halte am Pier die Augen offen.
    > learn heard_{topic_id}

:: dialogue bob.default
  greeting: Ahoi, Detektiv!
  greeting priority=25 if rel:bob.trust >= 25: Willkommen zurück ({time})!
  default: Gerade nicht.
  @include island_tip(topic_id="pier_hint", label="Tipp zum Pier")
  * secret_key "Ersatzschlüssel" if rel:bob.trust >= 10:
    Nimm diesen Schlüssel mit.
    > receive_item brass_key
    > rel bob trust +15 attitude=friendly

:: tree ep1_patrol title="Rundgang" auto_start carry_over
  :: node idle
    -> alerted id=spot priority=100 if knows:alarm and not in:saloon
      message: Schritte nähern sich!
      > clock suspicion +1
  :: node alerted terminal outcome="caught"
    on_enter:
      message: Du wurdest entdeckt.
```

- **Sticky (`+`) vs. one-time (`*`) topics:** `+` stays repeatable; `*` automatically adds a `knowledge` guard + `learn` effect so the option disappears permanently after selection and persists cleanly in saves.
- **Declarative effects (`> ...`):** Supports `learn`, `forget`, `rel`, `clock`, `quest`, `tree`, `state`/`set_state`, `room_state`, `weather`, `room_dark`, `light`, `move_npc`/`teleport_npc`, `move_player`/`teleport_player`, `receive_item`/`spawn_item`, `update_object`, `update_room`, `trigger_event`, `damage_stability`, `advance_time`, `load_chapter`, `message`, `game_over`. `@py:`/`@python`/`@exec` blocks are strictly rejected.

---

## 9. Validation, Tools & Testing Checklist

1. **Validate schema & references**:
   ```bash
   python -m tools.validator --all
   python -m tools.validator --module my_campaign
   python -m tools.validator data.modules.my_campaign.chapters.ep1_intro.config
   ```
2. **Visual, debug & simulation tools**:
   - `python -m tools.world_editor` — Edit JSON chapters (edits core fields and preserves existing v6+ fields on roundtrip).
   - `python -m tools.world_inspector` — Launch the local Live-World & Graph Inspector (`http://127.0.0.1:8780/`) with live file-change reload across `ConnectionSystem` room channels (exits, portals, sight, acoustics, light), `narrative_trees`, `quests`, NPC `schedule`/future timelines, `relationships`, and `clocks` (or use `--export-json <path>` headless).
   - `python -m tools.playtest_runner` — Blind headless playtester (supports episode transitions via `load_chapter`, `--llm`/`--no-llm`, `--transcript out.jsonl` telemetry, and autonomous `--auto-player --max-turns 80`).
   - `python -m tools.eval_llm_dialogue` — Standalone LLM benchmark (`--suite all|router|redteam|rewrite`, `--dry-run`) measuring freeform router accuracy, anti-spoiler guardrails, and rewrite latency/fallback rates.
   - `python -m tools.sim_viewer` — Inspect simulation state.
   - `python -m tools.web_bridge` (or `python main_gui.py --web`) — Launch the headless JSON/WebSocket bridge (`engine/bridge.py`) with its lightweight browser client (`tools/web_static/`), automatically surfacing module themes, scene/portrait assets, SVG minimap, tabular inventory, and clickable parser affordances.
   - In-game debug command `oracle` (aliases: `orakel`, `hack`) — Displays current time, stability, active quests, pending timed events, NPC states/locations, and sabotage warnings.
   - Disambiguation cancel words can be customized via `vocabulary.system_commands.cancel` (default: `["stop"]`).
3. **Add automated tests (`tests/test_module_<id>.py` / `tests/test_engine_core.py`)**:
   - Register the chapter in `test_chapters_validate_and_intro_is_loaded` and `validate_quest_state_graph`.
   - Add a deterministic end-to-end playthrough test using real player commands (`RuleBasedParser` / `ActionDispatcher`).
   - For multi-episode campaigns, add a chained integration test covering `export_transfer_state` / `apply_transfer_state`.
   - Run the full suite before committing (`.git/hooks/pre-commit` enforces this automatically):
     ```bash
     python -m unittest discover tests
     ```
