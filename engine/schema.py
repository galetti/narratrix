"""Validation helpers for Narratrix chapter data.

The runtime deliberately uses plain dictionaries for author-friendly content,
but all modules share this single contract. Invalid references are rejected
while a chapter is loaded instead of failing much later during play.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable
from typing import Any, TypedDict

from engine.archetypes import expand_config_archetypes
from engine.constants import LOC_INVENTORY, LOC_VOID


class ConditionDict(TypedDict, total=False):
    type: str
    value: Any
    values: list[str]
    item: str
    location: str
    npc: str
    npcs: list[str]
    state: str
    is_open: bool
    is_locked: bool
    lit: bool
    quest: str
    status: str
    stage: int | str
    visited_stage: int | str
    outcome: str
    event: str
    resource: str
    amount: float
    count: float
    op: str
    id: str
    order: str
    room: str
    target: str
    container: str
    tolerance: float
    tree: str
    node: str
    visited_node: str
    visited_branch: str
    phase: str
    clock: str
    completed: bool
    active: bool
    ratio: float
    trait: str
    source: str
    metric: str
    attitude: str
    attitudes: list[str]
    tag: str
    conditions: list[Any]
    operator: str
    # "not" and "from" are reserved keywords in class syntax, accessed via dict syntax at runtime


ConditionSpec = str | dict[str, Any]


class EffectData(TypedDict, total=False):
    type: str
    npc: str
    source: str
    room: str
    target: str
    value: Any
    fact: str
    item: str
    item_id: str
    location: str
    updates: dict[str, Any]
    reason: str
    id: str
    message: str
    text: str
    outcome: str
    weather: str
    log_type: str
    quest: str
    stage: int | str
    quest_update: dict[str, Any]
    chapter: str
    lit: bool
    fuel: int | float
    trust_delta: int | float
    trust_set: int | float
    suspicion_delta: int | float
    suspicion_set: int | float
    attitude: str
    add_tags: list[str]
    remove_tags: list[str]
    symmetric: bool
    clock: str
    delta: int
    activate: bool
    active: bool
    reset_thresholds: bool


class AcousticConnectionData(TypedDict, total=False):
    transmission: float
    direction_text: str


class EditorPositionData(TypedDict, total=False):
    x: float
    y: float
    z: int


class DescriptionVariantData(TypedDict, total=False):
    condition: ConditionSpec
    text: str
    priority: int


class DescriptionAddonData(TypedDict, total=False):
    condition: ConditionSpec
    text: str


class ImageVariantData(TypedDict, total=False):
    condition: ConditionSpec
    img: str
    priority: int


class RoomData(TypedDict, total=False):
    id: str
    name: str
    desc: str
    desc_variants: list[DescriptionVariantData]
    desc_addons: list[DescriptionAddonData]
    img: str
    img_variants: list[ImageVariantData]
    exits: dict[str, str]
    acoustics: dict[str, float | AcousticConnectionData]
    climb_targets: dict[str, str]
    tags: list[str]
    visited: bool
    state: str
    gravity: float
    outdoor: bool
    dark: bool
    dark_at_night: bool
    dark_desc: str
    dark_img: str
    owner: str
    private: bool
    restricted_actions: list[str]
    witness_block_msg: str
    owner_caught_msg: str
    on_owner_caught: EffectData | list[EffectData]
    on_witness_caught: EffectData | list[EffectData]
    allow_when_observed_if: ConditionSpec
    rel_impact: bool
    clock_impact: bool
    passive_effects: list[PassiveEffectData]
    extends: str | list[str]
    template: bool
    _editor: EditorPositionData


class ObjectBehaviorData(TypedDict, total=False):
    type: str
    chance: float


class PassiveEffectData(TypedDict, total=False):
    id: str
    trait: str
    condition: ConditionSpec
    require_lit: bool
    noise_multiplier: float
    acoustic_boost: float
    stability_damage_multiplier: float
    disguise_as: str
    scent: str
    llm_note: str
    provides_light: bool


class ObjectData(TypedDict, total=False):
    id: str
    name: str
    desc: str
    desc_variants: list[DescriptionVariantData]
    desc_addons: list[DescriptionAddonData]
    aliases: list[str]
    location: str
    type: str
    state: str
    weight: float
    temp: float
    matter: str
    level: int
    climbable: bool
    climb_targets: dict[str, str | int]
    target_elevation: int
    destination: str
    is_open: bool
    openable: bool
    open_desc: str
    read_text: str
    playable: bool
    play_text: str
    play_audience_text: str
    play_noise: float
    is_locked: bool
    key_id: str
    linked_exit: str
    connects_to: str
    two_way: bool
    direction: str
    passable: bool | str
    broken_passable: bool
    sight: bool | str
    light_spill: bool | str
    acoustic_open: float
    acoustic_closed: float
    pass_items: bool | str
    max_pass_weight: float
    view_blocked_msg: str
    look_through_desc: str
    transparent: bool
    acoustic_damping: float
    acoustic_boost: float
    is_tool: bool
    reach: int
    damage: int
    toughness: int
    fragile: bool
    hot: bool
    usable: bool
    movable: bool
    light_source: bool
    lit: bool
    switchable: bool
    fuel: int | float
    max_fuel: int | float
    fuel_warn_at: int | float
    visible_in_dark: bool
    max_weight: float
    capacity: float
    is_scale: bool
    scale_display_fmt: str
    is_resource: bool
    resource_id: str
    count: int
    behavior: ObjectBehaviorData
    locked_msg: str
    jammed: bool
    weight_hint: str
    article_dat: str
    floating: bool
    break_drops: list[str]
    break_noise: float
    hiding_spot: bool
    hide_container_tag: bool
    visible_when_carried: bool
    persist_across_chapters: bool
    combinable_hint: bool
    on_examine: EffectData | list[EffectData]
    on_read: EffectData | list[EffectData]
    on_open: EffectData | list[EffectData]
    on_play: EffectData | list[EffectData]
    on_turn_on: EffectData | list[EffectData]
    on_turn_off: EffectData | list[EffectData]
    on_peek: EffectData | list[EffectData]
    owner: str
    private: bool
    restricted_actions: list[str]
    witness_block_msg: str
    owner_caught_msg: str
    on_owner_caught: EffectData | list[EffectData]
    on_witness_caught: EffectData | list[EffectData]
    allow_when_observed_if: ConditionSpec
    rel_impact: bool
    clock_impact: bool
    passive_effects: list[PassiveEffectData]
    extends: str | list[str]
    template: bool
    _orig_desc: str


class DialogueOptionData(TypedDict, total=False):
    label: str
    text: str
    condition: ConditionSpec
    effect: EffectData | list[EffectData]
    effects: EffectData | list[EffectData]
    hidden: bool
    keywords: list[str]
    transaction: str
    show_item: str | list[str]
    llm_secret: bool
    always_visible: bool
    intent: str


class DialogueGreetingData(TypedDict, total=False):
    text: str
    condition: ConditionSpec
    priority: int | float


DialogueEntry = str | DialogueOptionData


class NPCStateDefinition(TypedDict, total=False):
    behavior: dict[str, Any]
    visuals: dict[str, Any]
    dialogue: dict[str, DialogueEntry | list[DialogueGreetingData]]


class NPCMemoryData(TypedDict, total=False):
    last_noise_loc: str | None


class NPCCustomOrderData(TypedDict, total=False):
    aliases: list[str]
    condition: ConditionSpec
    message: str
    refuse_msg: str
    effects: EffectData | list[EffectData]
    effect: EffectData | list[EffectData]


class NPCOrderConfigData(TypedDict, total=False):
    enabled: bool
    condition: ConditionSpec
    allowed: list[str]
    remote: bool
    accept_msg: str
    refuse_msg: str
    blocked_msg: str
    min_trust: int | float
    max_suspicion: int | float
    forbid_attitudes: list[str]
    custom_orders: dict[str, NPCCustomOrderData]


class RelationshipData(TypedDict, total=False):
    source: str
    target: str
    trust: int | float
    suspicion: int | float
    attitude: str
    tags: list[str]
    symmetric: bool
    carry_over: bool


class ClockThresholdData(TypedDict, total=False):
    at: int
    message: str
    text: str
    outcome: str
    weather: str
    log_type: str
    effects: EffectData | list[EffectData]
    effect: EffectData | list[EffectData]
    once: bool


class ClockDefinitionData(TypedDict, total=False):
    title: str
    desc: str
    max: int
    initial: int
    active: bool
    carry_over: bool
    visible: bool
    tick_on_time: int
    tick_on_noise: int
    noise_min_volume: float
    noise_rooms: list[str]
    tick_on_witness: int
    condition: ConditionSpec
    on_threshold: list[ClockThresholdData]
    on_complete: EffectData | list[EffectData]
    complete_message: str


class ClockStateData(TypedDict, total=False):
    current: int
    active: bool
    completed: bool
    fired_thresholds: list[int]
    time_acc: int


class NPCActiveOrderData(TypedDict, total=False):
    type: str
    target: str | None


class NPCScheduleEntryData(TypedDict, total=False):
    id: str
    start_time: int
    end_time: int
    condition: ConditionSpec
    rooms: dict[str, float]
    target: str
    stay_minutes: int
    mandatory: bool
    priority: float
    # "from" and "to" (HH:MM strings) are supported and accessed via dict syntax at runtime


class NPCOverrideData(TypedDict, total=False):
    id: str
    condition: ConditionSpec
    target: str
    priority: float
    concealed_name: str
    start_time: int
    end_time: int
    # "from" and "to" (HH:MM strings) are supported and accessed via dict syntax at runtime


class NPCData(TypedDict, total=False):
    id: str
    name: str
    desc: str
    aliases: list[str]
    location: str
    level: int
    state: str
    initial_state: str
    states: dict[str, NPCStateDefinition]
    behavior_id: str
    speed: float
    waypoints: list[str]
    waypoint_index: int
    path: list[str]
    target_location: str | None
    move_acc: float
    has_greeted: bool
    memory: NPCMemoryData
    toughness: int
    personality: str
    knowledge: list[str]
    remote_comms: bool
    can_open_doors: bool
    alive: bool
    incapacitated: bool
    img: str
    dialogue: dict[str, dict[str, DialogueEntry | list[DialogueGreetingData]]]
    dialogue_dsl: str | dict[str, str]
    orders: NPCOrderConfigData
    active_order: NPCActiveOrderData | None
    schedule: list[NPCScheduleEntryData]
    overrides: list[NPCOverrideData]
    stay_until: int
    extends: str | list[str]
    template: bool
    _pending_stay: int
    _state_managed_keys: list[str]
    _state_base_values: dict[str, Any]
    _state_missing_keys: list[str]


EntityData = ObjectData | NPCData | dict[str, Any]


class EventData(TypedDict, total=False):
    id: str
    trigger: str
    trigger_time: int
    repeat: bool
    triggered: bool
    last_triggered_at: int | None
    location: str
    value: str
    origin_id: str
    title: str
    description: str
    sound_msg: str
    muffled_msg: str
    volume: float
    message: str
    condition: ConditionSpec
    conditions: list[ConditionSpec]
    operator: str
    quest_start: str
    quest_update: dict[str, Any]
    quest_complete: str
    effects: EffectData | list[EffectData]
    listen_effects: EffectData | list[EffectData]


class QuestDefinitionData(TypedDict, total=False):
    title: str
    desc: str
    stages: dict[int, str]
    start_stage: int
    completion_stage: int
    transitions: dict[int, list[int]]
    outcomes: dict[str, str]
    exclusive_with: list[str]


class QuestStateData(TypedDict, total=False):
    status: str
    stage: int | None
    outcome: str | None
    history: list[int]


class ActiveQuestInfo(TypedDict):
    id: str
    title: str
    stage: int | None
    stage_desc: str


class NarrativePayloadData(TypedDict, total=False):
    title: str
    description: str
    sound_msg: str
    muffled_msg: str
    volume: float
    origin_id: str
    message: str
    quest_start: str
    quest_update: dict[str, Any]
    quest_complete: str
    effects: EffectData | list[EffectData]


class NarrativeBranchData(NarrativePayloadData, total=False):
    id: str
    to: str
    priority: int
    condition: ConditionSpec


class NarrativeNodeData(TypedDict, total=False):
    desc: str
    terminal: bool
    outcome: str
    on_enter: NarrativePayloadData
    branches: list[NarrativeBranchData]


class NarrativeTreeData(TypedDict, total=False):
    title: str
    desc: str
    start_node: str
    auto_start: bool
    carry_over: bool
    depends_on: list[str]
    exclusive_with: list[str]
    nodes: dict[str, NarrativeNodeData]


class NarrativeTreeStateData(TypedDict, total=False):
    status: str
    active_node: str | None
    entered_at: int
    outcome: str | None
    history: list[str]
    choices: list[str]


class RecipeData(TypedDict, total=False):
    id: str
    verb: str
    items: list[str]
    ingredients: dict[str, int]
    tools: list[str]
    station: str
    blueprint: str
    result: str
    spawn_item: str
    condition: ConditionSpec
    message: str
    refusal: str
    effect: EffectData | list[EffectData]
    effects: EffectData | list[EffectData]


class ItemMetaData(TypedDict, total=False):
    found_room_id: str | None
    found_room_name: str
    found_in_container: str | None
    weighed_hand: bool
    hand_feel: str | None
    weighed_exact_kg: float | None
    ever_used: bool
    used_actions: list[str]


class InventoryTableColumn(TypedDict):
    key: str
    label: str
    align: str


class InventoryTableRow(TypedDict, total=False):
    id: str
    item: str
    raw_name: str
    found_at: str
    weight: str
    combinable: str
    used: str
    ever_used: bool
    is_lit: bool


class InventoryTableData(TypedDict):
    title: str
    empty: bool
    columns: list[InventoryTableColumn]
    rows: list[InventoryTableRow]
    text: str


class SnippetData(TypedDict, total=False):
    text: str
    defaults: dict[str, str]


class _LogEntryBase(TypedDict):
    type: str
    text: str
    turn: int


class LogEntry(_LogEntryBase, total=False):
    table: InventoryTableData


class AffordanceChip(TypedDict, total=False):
    id: str
    label: str
    command: str
    kind: str
    insert_text: str
    hint: str


class AffordancesData(TypedDict):
    enabled: bool
    mode: str
    chips: list[AffordanceChip]


class GameSnapshot(TypedDict, total=False):
    time: int
    time_display: str
    weather: str
    stability: float
    show_stability: bool
    game_over: bool
    pending_chapter_load: str | None
    location: str
    room_name: str
    room_img: str
    room_img_fallback: str
    dialogue_active: bool
    dialogue_header: str
    dialogue_img: str
    logs: list[LogEntry]
    elevation: int
    present_npcs: list[str]
    present_npc_imgs: list[str]
    room_is_dark: bool
    room_has_dark_img: bool
    exits: list[str]
    active_quest_info: str | None
    minimap_enabled: bool
    minimap_position: str
    minimap_data: dict[str, Any]
    ui_mode: str
    inventory_table: InventoryTableData
    affordances: AffordancesData


class MinimapConfigData(TypedDict, total=False):
    enabled: bool
    position: str


class VocabularyData(TypedDict, total=False):
    verbs: dict[str, list[str]]
    directions: dict[str, list[str]]
    skip_words: list[str]
    system_commands: dict[str, list[str]]


class ModuleConfigData(TypedDict, total=False):
    id: str
    title: str
    description: str
    start_chapter: str
    chapters: list[str]
    theme: str | dict[str, Any]
    settings: dict[str, Any]
    knowledge_notes: dict[str, str]
    common_module: str | None
    asset_dir: str | None
    minimap: bool | MinimapConfigData
    ui_mode: str


class GameConfigData(TypedDict, total=False):
    meta: dict[str, Any]
    settings: dict[str, Any]
    knowledge_notes: dict[str, str]
    theme: str | dict[str, Any]
    common_module: str | None
    asset_dir: str | None
    module_id: str | None
    minimap: bool | MinimapConfigData
    ui_mode: str
    vocabulary: VocabularyData
    archetypes: dict[str, Any]
    rooms: dict[str, RoomData]
    objects: dict[str, ObjectData]
    npcs: list[NPCData]
    relationships: list[RelationshipData]
    clocks: dict[str, ClockDefinitionData]
    passive_effects: list[PassiveEffectData]
    exclude_npcs: list[str]
    combinations: list[RecipeData]
    narrative_matrix: list[EventData]
    matrix: list[EventData]
    events: list[EventData]
    common_event_ids: list[str]
    quests: dict[str, QuestDefinitionData]
    narrative_trees: dict[str, NarrativeTreeData]
    snippets: dict[str, str | SnippetData]
    dsl: str | list[str]
    dsl_files: list[str]
    narrative_trees_dsl: str | list[str]
    links: list[dict[str, str]]
    language: str
    show_knowledge_notifications: bool
    use_llm_dialogue: bool
    llm_url: str | None
    llm_model: str | None
    llm_api_key: str | None
    llm_fallback_url: str | None
    llm_fallback_model: str | None
    llm_fallback_api_key: str | None
    llm_providers: list[dict[str, Any]] | None


SUPPORTED_UI_MODES: set[str] = {"classic", "cinematic"}
SUPPORTED_TRIGGERS: set[str] = {"time", "location", "condition", "complex", "manual"}
SUPPORTED_CONDITIONS: set[str] = {
    "knowledge",
    "location",
    "room_state",
    "room_dark",
    "weather",
    "item_location",
    "object_state",
    "scale_weight",
    "npc_state",
    "npc_location",
    "npc_order",
    "quest_state",
    "stability",
    "gravity",
    "event_triggered",
    "inventory",
    "resource",
    "hidden",
    "dialogue_active",
    "tree_state",
    "time_of_day",
    "time_in_node",
    "npc_with_player",
    "npcs_together",
    "rel_value",
    "clock_state",
    "has_trait",
    "all",
    "any",
    "complex",
}
ACTOR_PLAYER: str = "player"
VALID_ATTITUDES: set[str] = {"hostile", "wary", "neutral", "friendly", "allied"}
VALID_REL_METRICS: set[str] = {"trust", "suspicion"}
VALID_SCALE_WEIGHT_OPS: set[str] = {"==", ">=", "<=", ">", "<"}
VALID_TIME_PHASES: set[str] = {"morning", "afternoon", "evening", "night", "day", "dark"}
VALID_RESTRICTED_ACTIONS: set[str] = {"take", "open", "break", "use"}
SUPPORTED_EFFECTS: set[str] = {
    "move_npc",
    "teleport_npc",
    "move_player",
    "teleport_player",
    "set_state",
    "set_npc_state",
    "update_room",
    "set_room_state",
    "set_room_dark",
    "set_light",
    "set_weather",
    "learn",
    "forget",
    "spawn_item",
    "receive_item",
    "update_object",
    "modify_rel",
    "clock_tick",
    "clock_set",
    "clock_start",
    "clock_stop",
    "damage_stability",
    "advance_time",
    "set_gravity",
    "game_over",
    "trigger_event",
    "message",
    "quest_start",
    "quest_update",
    "quest_complete",
    "quest_fail",
    "tree_start",
    "tree_cancel",
    "tree_jump",
    "load_chapter",
}


class ConfigurationError(ValueError):
    """Raised when chapter data violates the shared engine contract."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ConfigurationError(message)


def _unique_ids(entries: Iterable[dict[str, Any]], label: str) -> set[str]:
    ids: set[str] = set()
    for entry in entries:
        entry_id = entry.get("id")
        _require(isinstance(entry_id, str) and entry_id, f"{label} ohne gültige ID.")
        _require(entry_id not in ids, f"Doppelte {label}-ID '{entry_id}'.")
        ids.add(entry_id)
    return ids


def _is_valid_hhmm(value: Any) -> bool:
    if not isinstance(value, str) or ":" not in value:
        return False
    parts = value.strip().split(":", 1)
    if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
        return False
    hours = int(parts[0])
    minutes = int(parts[1])
    if hours == 24 and minutes == 0:
        return True
    return 0 <= hours < 24 and 0 <= minutes < 60


def _validate_npc_autonomy(
    npc_id: str,
    container: dict[str, Any],
    room_ids: set[str],
    cond_refs: dict[str, Any],
    context_prefix: str,
) -> None:
    if "schedule" in container:
        schedule = container["schedule"]
        _require(
            isinstance(schedule, list),
            f"{context_prefix}: schedule muss eine Liste sein.",
        )
        for idx, entry in enumerate(schedule):
            ctx = f"{context_prefix}.schedule[{idx}]"
            _require(isinstance(entry, dict), f"{ctx}: Eintrag muss ein Dict sein.")
            rooms = entry.get("rooms")
            target = entry.get("target")
            _require(
                rooms is not None or target is not None,
                f"{ctx}: Eintrag benötigt 'rooms' oder 'target'.",
            )
            if rooms is not None:
                _require(
                    isinstance(rooms, dict) and bool(rooms),
                    f"{ctx}: 'rooms' muss ein nicht-leeres Dict sein.",
                )
                for room_key, weight in rooms.items():
                    _require(
                        room_key in room_ids,
                        f"{ctx}: Unbekannter Zielraum '{room_key}' in 'rooms'.",
                    )
                    _require(
                        isinstance(weight, (int, float))
                        and not isinstance(weight, bool)
                        and weight > 0,
                        f"{ctx}: Gewicht für Raum '{room_key}' muss eine Zahl > 0 sein.",
                    )
            if target is not None:
                _require(
                    isinstance(target, str) and target in room_ids,
                    f"{ctx}: Unbekannter Zielraum '{target}' in 'target'.",
                )
            start_t = entry.get("start_time")
            end_t = entry.get("end_time")
            if "start_time" in entry:
                _require(
                    isinstance(start_t, int) and not isinstance(start_t, bool) and start_t >= 0,
                    f"{ctx}: 'start_time' muss eine Ganzzahl >= 0 sein.",
                )
            if "end_time" in entry:
                _require(
                    isinstance(end_t, int) and not isinstance(end_t, bool) and end_t >= 0,
                    f"{ctx}: 'end_time' muss eine Ganzzahl >= 0 sein.",
                )
            if "start_time" in entry and "end_time" in entry:
                _require(
                    int(end_t) > int(start_t),  # type: ignore[arg-type]
                    f"{ctx}: 'end_time' muss größer als 'start_time' sein.",
                )
            if "from" in entry or "to" in entry:
                _require(
                    "from" in entry and "to" in entry,
                    f"{ctx}: 'from' und 'to' müssen paarweise angegeben werden.",
                )
                _require(
                    _is_valid_hhmm(entry.get("from")) and _is_valid_hhmm(entry.get("to")),
                    f"{ctx}: 'from' und 'to' müssen gültige HH:MM-Zeitstrings sein.",
                )
            if "stay_minutes" in entry:
                stay = entry["stay_minutes"]
                _require(
                    isinstance(stay, int) and not isinstance(stay, bool) and stay >= 0,
                    f"{ctx}: 'stay_minutes' muss eine Ganzzahl >= 0 sein.",
                )
            if "mandatory" in entry:
                _require(
                    isinstance(entry["mandatory"], bool),
                    f"{ctx}: 'mandatory' muss ein Boolean sein.",
                )
            if "priority" in entry:
                prio = entry["priority"]
                _require(
                    isinstance(prio, (int, float)) and not isinstance(prio, bool),
                    f"{ctx}: 'priority' muss eine Zahl sein.",
                )
            if "condition" in entry:
                _validate_condition(entry["condition"], ctx, refs=cond_refs)

    if "overrides" in container:
        overrides = container["overrides"]
        _require(
            isinstance(overrides, list),
            f"{context_prefix}: overrides muss eine Liste sein.",
        )
        for idx, entry in enumerate(overrides):
            ctx = f"{context_prefix}.overrides[{idx}]"
            _require(isinstance(entry, dict), f"{ctx}: Eintrag muss ein Dict sein.")
            _require(
                "condition" in entry,
                f"{ctx}: Override benötigt 'condition'.",
            )
            _validate_condition(entry["condition"], ctx, refs=cond_refs)
            target = entry.get("target")
            _require(
                isinstance(target, str) and target in room_ids,
                f"{ctx}: Override verweist auf unbekannten Zielraum '{target}'.",
            )
            if "priority" in entry:
                prio = entry["priority"]
                _require(
                    isinstance(prio, (int, float)) and not isinstance(prio, bool),
                    f"{ctx}: 'priority' muss eine Zahl sein.",
                )
            if "concealed_name" in entry:
                cname = entry["concealed_name"]
                _require(
                    isinstance(cname, str) and bool(cname.strip()),
                    f"{ctx}: 'concealed_name' muss ein nicht-leerer String sein.",
                )
            start_t = entry.get("start_time")
            end_t = entry.get("end_time")
            if "start_time" in entry:
                _require(
                    isinstance(start_t, int) and not isinstance(start_t, bool) and start_t >= 0,
                    f"{ctx}: 'start_time' muss eine Ganzzahl >= 0 sein.",
                )
            if "end_time" in entry:
                _require(
                    isinstance(end_t, int) and not isinstance(end_t, bool) and end_t >= 0,
                    f"{ctx}: 'end_time' muss eine Ganzzahl >= 0 sein.",
                )
            if "start_time" in entry and "end_time" in entry:
                _require(
                    int(end_t) > int(start_t),  # type: ignore[arg-type]
                    f"{ctx}: 'end_time' muss größer als 'start_time' sein.",
                )
            if "from" in entry or "to" in entry:
                _require(
                    "from" in entry and "to" in entry,
                    f"{ctx}: 'from' und 'to' müssen paarweise angegeben werden.",
                )
                _require(
                    _is_valid_hhmm(entry.get("from")) and _is_valid_hhmm(entry.get("to")),
                    f"{ctx}: 'from' und 'to' müssen gültige HH:MM-Zeitstrings sein.",
                )


def _validate_condition(
    condition: Any,
    context: str,
    refs: dict[str, Any] | None = None,
) -> None:
    if isinstance(condition, str):
        _require(bool(condition), f"{context}: Leere Wissensbedingung.")
        return
    _require(isinstance(condition, dict), f"{context}: Bedingung muss String oder Dict sein.")
    condition_type = condition.get("type")
    _require(
        condition_type in SUPPORTED_CONDITIONS,
        f"{context}: Unbekannter Bedingungstyp '{condition_type}'.",
    )
    if condition_type in {"all", "any", "complex"}:
        if condition_type == "complex" and "operator" in condition:
            operator = condition.get("operator")
            _require(
                isinstance(operator, str) and operator.upper() in {"AND", "OR"},
                f"{context}: Ungültiger Operator '{operator}'.",
            )
        sub_conditions = condition.get("conditions")
        _require(
            isinstance(sub_conditions, list) and bool(sub_conditions),
            f"{context}: Zusammengesetzte Bedingung benötigt 'conditions'.",
        )
        for index, sub in enumerate(sub_conditions):
            _validate_condition(sub, f"{context}.conditions[{index}]", refs=refs)
        return

    if refs is None:
        return

    room_ids: set[str] = refs["room_ids"]
    object_ids: set[str] = refs["object_ids"]
    valid_locations: set[str] = refs["valid_locations"]
    known_entity_ids: set[str] = refs["known_entity_ids"]
    npc_ids: set[str] = refs["npc_ids"]
    quests: dict[str, Any] = refs["quests"]
    event_ids: set[str] = refs["event_ids"]

    if condition_type == "location":
        _require(
            condition.get("value") in room_ids,
            f"{context}: Bedingung 'location' verweist auf unbekannten Raum '{condition.get('value')}'.",
        )
    elif condition_type == "room_state":
        room_ref = condition.get("room")
        if room_ref is not None:
            _require(
                isinstance(room_ref, str) and room_ref in room_ids,
                f"{context}: Bedingung 'room_state' verweist auf unbekannten Raum '{room_ref}'.",
            )
        state_val = condition.get("state", condition.get("value"))
        _require(
            isinstance(state_val, str) and bool(state_val),
            f"{context}: Bedingung 'room_state' benötigt nicht-leeres 'state' oder 'value'.",
        )
    elif condition_type == "room_dark":
        room_ref = condition.get("room")
        if room_ref is not None:
            _require(
                isinstance(room_ref, str) and room_ref in room_ids,
                f"{context}: Bedingung 'room_dark' verweist auf unbekannten Raum '{room_ref}'.",
            )
        if "value" in condition:
            _require(
                isinstance(condition.get("value"), bool),
                f"{context}: Bedingung 'room_dark' benötigt 'value' als Boolean.",
            )
    elif condition_type == "weather":
        values = condition.get("values")
        if values is not None:
            _require(
                isinstance(values, list)
                and bool(values)
                and all(isinstance(v, str) and bool(v) for v in values),
                f"{context}: Bedingung 'weather' benötigt eine nicht-leere String-Liste 'values'.",
            )
        else:
            val = condition.get("value")
            _require(
                isinstance(val, str) and bool(val),
                f"{context}: Bedingung 'weather' benötigt nicht-leeres 'value' oder 'values'.",
            )
    elif condition_type == "item_location":
        _require(
            condition.get("item") in object_ids,
            f"{context}: Bedingung 'item_location' verweist auf unbekanntes Objekt '{condition.get('item')}'.",
        )
        _require(
            condition.get("location") in valid_locations,
            f"{context}: Bedingung 'item_location' hat ungültige Location '{condition.get('location')}'.",
        )
    elif condition_type == "object_state":
        item_ref = condition.get("item") or condition.get("id")
        _require(
            item_ref in (object_ids | npc_ids),
            f"{context}: Bedingung 'object_state' verweist auf unbekanntes Ziel '{item_ref}'.",
        )
        if "lit" in condition:
            _require(
                isinstance(condition.get("lit"), bool),
                f"{context}: Bedingung 'object_state' benötigt 'lit' als Boolean.",
            )
    elif condition_type == "scale_weight":
        target = (
            condition.get("item")
            or condition.get("id")
            or condition.get("target")
            or condition.get("container")
        )
        _require(
            target in object_ids,
            f"{context}: Bedingung 'scale_weight' verweist auf unbekanntes Objekt '{target}'.",
        )
        value = condition.get("value")
        _require(
            "value" in condition and isinstance(value, (int, float)) and not isinstance(value, bool),
            f"{context}: Bedingung 'scale_weight' benötigt einen numerischen Wert 'value'.",
        )
        if "op" in condition:
            _require(
                condition.get("op") in VALID_SCALE_WEIGHT_OPS,
                f"{context}: Bedingung 'scale_weight' hat ungültigen Operator '{condition.get('op')}'.",
            )
        if "tolerance" in condition:
            tolerance = condition.get("tolerance")
            _require(
                isinstance(tolerance, (int, float))
                and not isinstance(tolerance, bool)
                and tolerance >= 0,
                f"{context}: Bedingung 'scale_weight' hat ungültige Toleranz '{tolerance}'.",
            )
    elif condition_type == "quest_state":
        quest_id = condition.get("quest") or condition.get("id")
        _require(
            quest_id in quests,
            f"{context}: Bedingung 'quest_state' verweist auf unbekannte Quest '{quest_id}'.",
        )
    elif condition_type == "event_triggered":
        event_ref = condition.get("event") or condition.get("id")
        _require(
            event_ref in event_ids,
            f"{context}: Bedingung 'event_triggered' verweist auf unbekanntes Event '{event_ref}'.",
        )
    elif condition_type == "inventory":
        item_ref = condition.get("item") or condition.get("value")
        _require(
            item_ref in known_entity_ids,
            f"{context}: Bedingung 'inventory' verweist auf unbekanntes Item '{item_ref}'.",
        )
    elif condition_type == "resource":
        item_ref = (
            condition.get("item")
            or condition.get("resource")
            or condition.get("id")
            or condition.get("value")
        )
        _require(
            item_ref in known_entity_ids,
            f"{context}: Bedingung 'resource' verweist auf unbekannte Ressource '{item_ref}'.",
        )
        amount = condition.get("amount", condition.get("count"))
        _require(
            isinstance(amount, (int, float)) and not isinstance(amount, bool) and amount >= 0,
            f"{context}: Bedingung 'resource' benötigt eine numerische Menge 'amount'.",
        )
        if "op" in condition:
            _require(
                condition.get("op") in VALID_SCALE_WEIGHT_OPS,
                f"{context}: Bedingung 'resource' hat ungültigen Operator '{condition.get('op')}'.",
            )
        if "tolerance" in condition:
            tolerance = condition.get("tolerance")
            _require(
                isinstance(tolerance, (int, float))
                and not isinstance(tolerance, bool)
                and tolerance >= 0,
                f"{context}: Bedingung 'resource' hat ungültige Toleranz '{tolerance}'.",
            )
    elif condition_type == "hidden":
        item_ref = condition.get("value") or condition.get("item")
        if item_ref is not None:
            _require(
                isinstance(item_ref, str) and item_ref in object_ids,
                f"{context}: Bedingung 'hidden' verweist auf unbekanntes Objekt '{item_ref}'.",
            )
    elif condition_type == "dialogue_active":
        if "value" in condition:
            _require(
                isinstance(condition.get("value"), bool),
                f"{context}: Bedingung 'dialogue_active' benötigt 'value' als Boolean.",
            )
    elif condition_type == "tree_state":
        tree_ref = condition.get("tree") or condition.get("id")
        _require(
            isinstance(tree_ref, str) and bool(tree_ref),
            f"{context}: Bedingung 'tree_state' benötigt gültige 'tree'-ID.",
        )
    elif condition_type == "time_of_day":
        phase = condition.get("phase")
        if phase is not None:
            _require(
                isinstance(phase, str) and phase in VALID_TIME_PHASES,
                f"{context}: Bedingung 'time_of_day' hat unbekannte Phase '{phase}'.",
            )
        else:
            _require(
                "from" in condition and "to" in condition,
                f"{context}: Bedingung 'time_of_day' benötigt 'phase' oder 'from'/'to'.",
            )
            for bound_key in ("from", "to"):
                bound_val = condition.get(bound_key)
                _require(
                    _is_valid_hhmm(bound_val)
                    or (isinstance(bound_val, int) and not isinstance(bound_val, bool)),
                    f"{context}: Bedingung 'time_of_day.{bound_key}' hat ungültige Zeitangabe '{bound_val}'.",
                )
    elif condition_type == "time_in_node":
        value = condition.get("value")
        _require(
            "value" in condition and isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0,
            f"{context}: Bedingung 'time_in_node' benötigt nicht-negativen Wert 'value'.",
        )
        if "op" in condition:
            _require(
                condition.get("op") in VALID_SCALE_WEIGHT_OPS,
                f"{context}: Bedingung 'time_in_node' hat ungültigen Operator '{condition.get('op')}'.",
            )
    elif condition_type == "npc_state":
        npc_ref = condition.get("npc")
        _require(
            isinstance(npc_ref, str) and npc_ref in npc_ids,
            f"{context}: Bedingung 'npc_state' verweist auf unbekannten NPC '{npc_ref}'.",
        )
        _require(
            isinstance(condition.get("state"), str) and bool(condition.get("state")),
            f"{context}: Bedingung 'npc_state' benötigt nicht-leeres 'state'.",
        )
    elif condition_type == "npc_location":
        npc_ref = condition.get("npc")
        _require(
            isinstance(npc_ref, str) and npc_ref in npc_ids,
            f"{context}: Bedingung 'npc_location' verweist auf unbekannten NPC '{npc_ref}'.",
        )
        _require(
            condition.get("location") in (room_ids | {LOC_VOID}),
            f"{context}: Bedingung 'npc_location' hat ungültige Location '{condition.get('location')}'.",
        )
    elif condition_type == "npc_order":
        npc_ref = condition.get("npc")
        _require(
            isinstance(npc_ref, str) and npc_ref in npc_ids,
            f"{context}: Bedingung 'npc_order' verweist auf unbekannten NPC '{npc_ref}'.",
        )
        order_val = condition.get("order")
        _require(
            order_val is None or (isinstance(order_val, str) and bool(order_val)),
            f"{context}: Bedingung 'npc_order' benötigt 'order' als String oder None.",
        )
    elif condition_type == "npc_with_player":
        npc_ref = condition.get("npc")
        _require(
            isinstance(npc_ref, str) and npc_ref in npc_ids,
            f"{context}: Bedingung 'npc_with_player' verweist auf unbekannten NPC '{npc_ref}'.",
        )
    elif condition_type == "npcs_together":
        npc_list = condition.get("npcs")
        _require(
            isinstance(npc_list, list) and len(npc_list) >= 2 and all(isinstance(n, str) and n in npc_ids for n in npc_list),
            f"{context}: Bedingung 'npcs_together' benötigt mindestens 2 gültige NPC-IDs.",
        )
    elif condition_type == "stability" and "op" in condition:
        _require(
            condition.get("op") in {"<", "<=", ">", ">=", "==", "!="},
            f"{context}: Bedingung 'stability' hat ungültigen Operator '{condition.get('op')}'.",
        )
    elif condition_type == "gravity":
        value = condition.get("value")
        _require(
            "value" in condition
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
            and value >= 0,
            f"{context}: Bedingung 'gravity' benötigt einen numerischen Wert 'value' >= 0.",
        )
        if "op" in condition:
            _require(
                condition.get("op") in VALID_SCALE_WEIGHT_OPS,
                f"{context}: Bedingung 'gravity' hat ungültigen Operator '{condition.get('op')}'.",
            )
        if "tolerance" in condition:
            tolerance = condition.get("tolerance")
            _require(
                isinstance(tolerance, (int, float))
                and not isinstance(tolerance, bool)
                and tolerance >= 0,
                f"{context}: Bedingung 'gravity' hat ungültige Toleranz '{tolerance}'.",
            )
        if "room" in condition:
            _require(
                condition.get("room") in room_ids,
                f"{context}: Bedingung 'gravity' verweist auf unbekannten Raum '{condition.get('room')}'.",
            )
    elif condition_type == "rel_value":
        src_actor = condition.get("source") or condition.get("npc")
        tgt_actor = condition.get("target") or ACTOR_PLAYER
        _require(
            isinstance(src_actor, str) and bool(src_actor),
            f"{context}: Bedingung 'rel_value' benötigt 'source' oder 'npc'.",
        )
        _require(
            isinstance(tgt_actor, str) and bool(tgt_actor),
            f"{context}: Bedingung 'rel_value' benötigt gültiges 'target'.",
        )
        _require(
            src_actor != tgt_actor,
            f"{context}: Bedingung 'rel_value': 'source' und 'target' dürfen nicht identisch sein.",
        )
        if refs is not None:
            valid_actors = refs["npc_ids"] | {ACTOR_PLAYER}
            _require(
                src_actor in valid_actors,
                f"{context}: Bedingung 'rel_value' verweist auf unbekannten Akteur '{src_actor}'.",
            )
            _require(
                tgt_actor in valid_actors,
                f"{context}: Bedingung 'rel_value' verweist auf unbekannten Ziel-Akteur '{tgt_actor}'.",
            )
        has_metric = "metric" in condition and condition.get("metric") is not None
        has_att = "attitude" in condition and condition.get("attitude") is not None
        has_atts = "attitudes" in condition and condition.get("attitudes") is not None
        has_tag = "tag" in condition and condition.get("tag") is not None
        _require(
            has_metric or has_att or has_atts or has_tag,
            f"{context}: Bedingung 'rel_value' benötigt mindestens 'metric', 'attitude', 'attitudes' oder 'tag'.",
        )
        if has_metric:
            _require(
                condition.get("metric") in VALID_REL_METRICS,
                f"{context}: Bedingung 'rel_value' hat ungültige Metrik '{condition.get('metric')}'.",
            )
            val = condition.get("value")
            _require(
                isinstance(val, (int, float)) and not isinstance(val, bool),
                f"{context}: Bedingung 'rel_value' benötigt numerischen Wert 'value'.",
            )
            if "op" in condition:
                _require(
                    condition.get("op") in VALID_SCALE_WEIGHT_OPS,
                    f"{context}: Bedingung 'rel_value' hat ungültigen Operator '{condition.get('op')}'.",
                )
        if has_att:
            _require(
                condition.get("attitude") in VALID_ATTITUDES,
                f"{context}: Bedingung 'rel_value' hat ungültige Attitude '{condition.get('attitude')}'.",
            )
        if has_atts:
            atts = condition.get("attitudes")
            _require(
                isinstance(atts, list)
                and bool(atts)
                and all(isinstance(a, str) and a in VALID_ATTITUDES for a in atts),
                f"{context}: Bedingung 'rel_value.attitudes' enthält ungültige Einträge.",
            )
        if has_tag:
            tag = condition.get("tag")
            _require(
                isinstance(tag, str) and bool(tag.strip()),
                f"{context}: Bedingung 'rel_value.tag' muss ein nicht-leerer String sein.",
            )
    elif condition_type == "clock_state":
        clock_id = condition.get("clock") or condition.get("id")
        _require(
            isinstance(clock_id, str) and bool(clock_id.strip()),
            f"{context}: Bedingung 'clock_state' benötigt 'clock'.",
        )
        if refs is not None and "clock_ids" in refs:
            _require(
                clock_id in refs["clock_ids"],
                f"{context}: Bedingung 'clock_state' verweist auf unbekannte Clock '{clock_id}'.",
            )
        has_check = any(
            k in condition and condition.get(k) is not None
            for k in ("value", "completed", "active", "ratio")
        )
        _require(
            has_check,
            f"{context}: Bedingung 'clock_state' benötigt 'value', 'ratio', 'completed' oder 'active'.",
        )
        if "value" in condition and condition.get("value") is not None:
            val = condition.get("value")
            _require(
                isinstance(val, (int, float)) and not isinstance(val, bool) and float(val) >= 0.0,
                f"{context}: Bedingung 'clock_state.value' muss >= 0 sein.",
            )
        if "ratio" in condition and condition.get("ratio") is not None:
            ratio = condition.get("ratio")
            _require(
                isinstance(ratio, (int, float)) and not isinstance(ratio, bool) and 0.0 <= float(ratio) <= 1.0,
                f"{context}: Bedingung 'clock_state.ratio' muss zwischen 0.0 und 1.0 liegen.",
            )
        if "op" in condition:
            _require(
                condition.get("op") in VALID_SCALE_WEIGHT_OPS,
                f"{context}: Bedingung 'clock_state' hat ungültigen Operator '{condition.get('op')}'.",
            )
        for bool_k in ("completed", "active"):
            if bool_k in condition and condition.get(bool_k) is not None:
                _require(
                    isinstance(condition.get(bool_k), bool),
                    f"{context}: Bedingung 'clock_state.{bool_k}' muss ein Boolean sein.",
                )
    elif condition_type == "has_trait":
        trait_val = condition.get("trait") or condition.get("value")
        _require(
            isinstance(trait_val, str) and bool(trait_val.strip()),
            f"{context}: Bedingung 'has_trait' benötigt nicht-leeres 'trait' oder 'value'.",
        )


def _validate_effect(
    effect: Any,
    context: str,
    room_ids: set[str] | None = None,
) -> None:
    _require(isinstance(effect, dict), f"{context}: Effekt muss ein Dict sein.")
    effect_type = effect.get("type")
    _require(
        effect_type in SUPPORTED_EFFECTS,
        f"{context}: Unbekannter Effekttyp '{effect_type}'.",
    )
    if effect_type == "damage_stability" and "value" in effect:
        val = effect.get("value")
        _require(
            isinstance(val, (int, float)) and not isinstance(val, bool),
            f"{context}: Effekt 'damage_stability' benötigt einen numerischen Wert 'value'.",
        )
    elif effect_type == "advance_time":
        val = effect.get("value", effect.get("minutes"))
        _require(
            isinstance(val, int) and not isinstance(val, bool) and val > 0,
            f"{context}: Effekt 'advance_time' benötigt eine positive ganze Zahl 'value'.",
        )
    elif effect_type == "set_gravity":
        value = effect.get("value")
        _require(
            "value" in effect
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
            and value >= 0,
            f"{context}: Effekt 'set_gravity' benötigt einen numerischen Wert 'value' >= 0.",
        )
        if "room" in effect and effect.get("room") != "all" and room_ids is not None:
            _require(
                effect.get("room") in room_ids,
                f"{context}: Effekt 'set_gravity' verweist auf unbekannten Raum '{effect.get('room')}'.",
            )
    elif effect_type == "update_room":
        room_ref = effect.get("room") or effect.get("target")
        if room_ids is not None:
            _require(
                isinstance(room_ref, str) and room_ref in room_ids,
                f"{context}: Effekt 'update_room' verweist auf unbekannten Raum '{room_ref}'.",
            )
        _require(
            isinstance(effect.get("updates"), dict),
            f"{context}: Effekt 'update_room' benötigt ein 'updates'-Dict.",
        )
    elif effect_type == "set_room_state":
        room_ref = effect.get("room") or effect.get("target")
        if room_ref is not None and room_ids is not None:
            _require(
                isinstance(room_ref, str) and room_ref in room_ids,
                f"{context}: Effekt 'set_room_state' verweist auf unbekannten Raum '{room_ref}'.",
            )
        state_val = effect.get("value", effect.get("state"))
        _require(
            isinstance(state_val, str) and bool(state_val),
            f"{context}: Effekt 'set_room_state' benötigt nicht-leeres 'value'.",
        )
    elif effect_type == "modify_rel":
        has_change = any(
            field in effect and effect.get(field) is not None
            for field in (
                "trust_delta",
                "trust_set",
                "suspicion_delta",
                "suspicion_set",
                "attitude",
                "add_tags",
                "remove_tags",
            )
        )
        _require(
            has_change,
            f"{context}: Effekt 'modify_rel' benötigt mindestens ein Änderungsfeld.",
        )
        for num_key in ("trust_delta", "trust_set", "suspicion_delta", "suspicion_set"):
            if num_key in effect and effect.get(num_key) is not None:
                n_val = effect.get(num_key)
                _require(
                    isinstance(n_val, (int, float)) and not isinstance(n_val, bool),
                    f"{context}: Effekt 'modify_rel.{num_key}' muss numerisch sein.",
                )
        if "trust_set" in effect and effect.get("trust_set") is not None:
            _require(
                -100.0 <= float(effect["trust_set"]) <= 100.0,
                f"{context}: Effekt 'modify_rel.trust_set' muss zwischen -100 und 100 liegen.",
            )
        if "suspicion_set" in effect and effect.get("suspicion_set") is not None:
            _require(
                0.0 <= float(effect["suspicion_set"]) <= 100.0,
                f"{context}: Effekt 'modify_rel.suspicion_set' muss zwischen 0 und 100 liegen.",
            )
        if "attitude" in effect and effect.get("attitude") is not None:
            _require(
                effect.get("attitude") in VALID_ATTITUDES,
                f"{context}: Effekt 'modify_rel' hat ungültige Attitude '{effect.get('attitude')}'.",
            )
        for tag_key in ("add_tags", "remove_tags"):
            if tag_key in effect and effect.get(tag_key) is not None:
                t_list = effect.get(tag_key)
                _require(
                    isinstance(t_list, list)
                    and all(isinstance(t, str) and bool(t.strip()) for t in t_list),
                    f"{context}: Effekt 'modify_rel.{tag_key}' muss eine Liste nicht-leerer Strings sein.",
                )
        if "symmetric" in effect:
            _require(
                isinstance(effect.get("symmetric"), bool),
                f"{context}: Effekt 'modify_rel.symmetric' muss ein Boolean sein.",
            )
    elif effect_type == "set_weather":
        weather_val = effect.get("value", effect.get("weather"))
        _require(
            isinstance(weather_val, str) and bool(weather_val),
            f"{context}: Effekt 'set_weather' benötigt nicht-leeres 'value'.",
        )
    elif effect_type == "set_room_dark":
        _require(
            isinstance(effect.get("value"), bool),
            f"{context}: Effekt 'set_room_dark' benötigt 'value' als Boolean.",
        )
        room_ref = effect.get("room") or effect.get("target")
        if room_ref is not None and room_ref != "all" and room_ids is not None:
            _require(
                isinstance(room_ref, str) and room_ref in room_ids,
                f"{context}: Effekt 'set_room_dark' verweist auf unbekannten Raum '{room_ref}'.",
            )
    elif effect_type == "set_light":
        light_val = effect.get("value") if "value" in effect else effect.get("lit")
        _require(
            isinstance(light_val, bool),
            f"{context}: Effekt 'set_light' benötigt 'value' oder 'lit' als Boolean.",
        )
        if "fuel" in effect:
            fuel_val = effect.get("fuel")
            _require(
                isinstance(fuel_val, (int, float))
                and not isinstance(fuel_val, bool)
                and fuel_val >= 0,
                f"{context}: Effekt 'set_light' benötigt numerisches 'fuel' >= 0.",
            )
    elif effect_type == "forget":
        fact_val = effect.get("fact") or effect.get("value")
        _require(
            isinstance(fact_val, str) and bool(fact_val),
            f"{context}: Effekt 'forget' benötigt 'fact' oder 'value'.",
        )
    elif effect_type in {"clock_tick", "clock_set", "clock_start", "clock_stop"}:
        clock_id = effect.get("clock") or effect.get("id")
        _require(
            isinstance(clock_id, str) and bool(clock_id.strip()),
            f"{context}: Effekt '{effect_type}' benötigt 'clock'.",
        )
        if effect_type == "clock_tick":
            if "delta" in effect and effect.get("delta") is not None:
                d_val = effect.get("delta")
                _require(
                    isinstance(d_val, int) and not isinstance(d_val, bool),
                    f"{context}: Effekt 'clock_tick.delta' muss eine Ganzzahl sein.",
                )
            if "activate" in effect:
                _require(
                    isinstance(effect.get("activate"), bool),
                    f"{context}: Effekt 'clock_tick.activate' muss ein Boolean sein.",
                )
        elif effect_type == "clock_set":
            v_val = effect.get("value")
            _require(
                isinstance(v_val, int) and not isinstance(v_val, bool) and v_val >= 0,
                f"{context}: Effekt 'clock_set.value' muss eine Ganzzahl >= 0 sein.",
            )
            if "active" in effect and effect.get("active") is not None:
                _require(
                    isinstance(effect.get("active"), bool),
                    f"{context}: Effekt 'clock_set.active' muss ein Boolean sein.",
                )
            if "reset_thresholds" in effect:
                _require(
                    isinstance(effect.get("reset_thresholds"), bool),
                    f"{context}: Effekt 'clock_set.reset_thresholds' muss ein Boolean sein.",
                )


def validate_game_config(config: dict[str, Any]) -> dict[str, Any]:
    """Validate and return a normalized runtime configuration."""

    _require(isinstance(config, dict), "Konfiguration muss ein Dict sein.")
    config = copy.deepcopy(config)
    rooms = config.get("rooms")
    objects = config.get("objects")
    npcs = config.get("npcs")
    _require(isinstance(rooms, dict) and rooms, "Kapitel benötigt mindestens einen Raum.")
    _require(isinstance(objects, dict), "'objects' muss ein Dict sein.")
    _require(isinstance(npcs, list), "'npcs' muss eine Liste sein.")
    expand_config_archetypes(config)
    from engine.narrative_dsl import DSLCompileError, expand_config_dsl

    try:
        expand_config_dsl(config)
    except DSLCompileError as exc:
        raise ConfigurationError(str(exc)) from exc
    rooms = config.get("rooms")
    objects = config.get("objects")
    npcs = config.get("npcs")
    _require(isinstance(rooms, dict) and rooms, "Kapitel benötigt mindestens einen Raum.")
    if "ui_mode" in config and config["ui_mode"] is not None:
        ui_mode = config["ui_mode"]
        _require(
            isinstance(ui_mode, str) and ui_mode in SUPPORTED_UI_MODES,
            f"Ungültiger 'ui_mode': {ui_mode!r} (erlaubt: {sorted(SUPPORTED_UI_MODES)}).",
        )
    settings_cfg = config.get("settings")
    if settings_cfg is not None:
        _require(isinstance(settings_cfg, dict), "'settings' muss ein Dict sein.")
        if "dialogue_mode" in settings_cfg and settings_cfg["dialogue_mode"] is not None:
            d_mode = settings_cfg["dialogue_mode"]
            _require(
                isinstance(d_mode, str) and d_mode in {"menu", "hybrid", "freeform"},
                f"Ungültiger 'settings.dialogue_mode': {d_mode!r} (erlaubt: 'menu', 'hybrid', 'freeform').",
            )
        if "outdoor_dark_at_night" in settings_cfg and settings_cfg["outdoor_dark_at_night"] is not None:
            _require(
                isinstance(settings_cfg["outdoor_dark_at_night"], bool),
                "'settings.outdoor_dark_at_night' muss ein Boolean sein.",
            )
        if "show_affordances" in settings_cfg and settings_cfg["show_affordances"] is not None:
            _require(
                isinstance(settings_cfg["show_affordances"], bool),
                "'settings.show_affordances' muss ein Boolean sein.",
            )
        if (
            "inventory_combinable_hint" in settings_cfg
            and settings_cfg["inventory_combinable_hint"] is not None
        ):
            hint_mode = settings_cfg["inventory_combinable_hint"]
            _require(
                isinstance(hint_mode, str) and hint_mode in {"discovered", "all", "off"},
                f"Ungültiger 'settings.inventory_combinable_hint': {hint_mode!r} "
                "(erlaubt: 'discovered', 'all', 'off').",
            )
        if "inventory_show_weight" in settings_cfg and settings_cfg["inventory_show_weight"] is not None:
            show_w = settings_cfg["inventory_show_weight"]
            _require(
                isinstance(show_w, bool) or show_w == "auto",
                f"Ungültiger 'settings.inventory_show_weight': {show_w!r} "
                "(erlaubt: bool oder 'auto').",
            )
    knowledge_notes = config.get("knowledge_notes")
    if knowledge_notes is not None:
        _require(isinstance(knowledge_notes, dict), "'knowledge_notes' muss ein Dict sein.")
        for note_fact, note_text in knowledge_notes.items():
            _require(
                isinstance(note_fact, str) and bool(note_fact) and isinstance(note_text, str),
                "Alle Einträge in 'knowledge_notes' müssen String -> String sein.",
            )

    room_ids = set(rooms)
    for room_id, room in rooms.items():
        _require(isinstance(room, dict), f"Raum '{room_id}' muss ein Dict sein.")
        _require(room.get("id") == room_id, f"Raum-Schlüssel und ID weichen ab: '{room_id}'.")
        _require(bool(room.get("name")), f"Raum '{room_id}' hat keinen Namen.")
        _require(isinstance(room.get("exits", {}), dict), f"Raum '{room_id}': exits muss Dict sein.")
        if "gravity" in room:
            grav = room.get("gravity")
            _require(
                isinstance(grav, (int, float)) and not isinstance(grav, bool) and grav >= 0,
                f"Raum '{room_id}': 'gravity' muss eine Zahl >= 0 sein.",
            )
        if "outdoor" in room:
            _require(
                isinstance(room.get("outdoor"), bool),
                f"Raum '{room_id}': 'outdoor' muss ein Boolean sein.",
            )
        for bool_room_field in ("dark", "dark_at_night"):
            if bool_room_field in room:
                _require(
                    isinstance(room.get(bool_room_field), bool),
                    f"Raum '{room_id}': '{bool_room_field}' muss ein Boolean sein.",
                )
        for text_room_field in ("dark_desc", "dark_img"):
            if text_room_field in room and room[text_room_field] is not None:
                _require(
                    isinstance(room[text_room_field], str) and bool(room[text_room_field]),
                    f"Raum '{room_id}': '{text_room_field}' muss ein nicht-leerer String sein.",
                )
        for direction, target in room.get("exits", {}).items():
            _require(target in room_ids, f"Raum '{room_id}': Exit '{direction}' -> '{target}' fehlt.")
        acoustics = room.get("acoustics")
        if acoustics is not None:
            _require(isinstance(acoustics, dict), f"Raum '{room_id}': acoustics muss Dict sein.")
            for target_room in acoustics:
                _require(
                    target_room in room_ids,
                    f"Raum '{room_id}': Akustik-Ziel '{target_room}' fehlt.",
                )

    object_ids = set(objects)
    for room_id, room in rooms.items():
        if "climb_targets" in room and room["climb_targets"] is not None:
            climb_targets = room["climb_targets"]
            _require(
                isinstance(climb_targets, dict),
                f"Raum '{room_id}': 'climb_targets' muss ein Dict sein.",
            )
            for climb_obj_id, target_room in climb_targets.items():
                _require(
                    climb_obj_id in object_ids,
                    f"Raum '{room_id}': climb_targets verweist auf unbekanntes Objekt '{climb_obj_id}'.",
                )
                _require(
                    target_room in room_ids,
                    f"Raum '{room_id}': climb_targets['{climb_obj_id}'] verweist auf unbekannten Raum '{target_room}'.",
                )

    resource_ids: set[str] = set()
    for object_id, obj in objects.items():
        _require(isinstance(obj, dict), f"Objekt '{object_id}' muss ein Dict sein.")
        _require(obj.get("id") == object_id, f"Objekt-Schlüssel und ID weichen ab: '{object_id}'.")
        _require(bool(obj.get("name")), f"Objekt '{object_id}' hat keinen Namen.")
        _require(
            obj.get("location") != object_id,
            f"Objekt '{object_id}' darf nicht in sich selbst liegen.",
        )
        if obj.get("resource_id"):
            resource_ids.add(obj["resource_id"])
    for object_id in objects:
        seen_chain: set[str] = set()
        curr_id: Any = object_id
        while isinstance(curr_id, str) and curr_id in objects:
            if curr_id in seen_chain:
                raise ConfigurationError(
                    f"Objekt '{object_id}' ist Teil eines Behälter-Zyklus."
                )
            seen_chain.add(curr_id)
            curr_id = objects[curr_id].get("location")

    npc_ids = _unique_ids(npcs, "NPC")
    valid_locations = room_ids | object_ids | {LOC_INVENTORY, LOC_VOID}
    for object_id, obj in objects.items():
        _require(
            obj.get("location") in valid_locations,
            f"Objekt '{object_id}' hat ungültige Location '{obj.get('location')}'.",
        )
        if obj.get("key_id"):
            _require(
                obj["key_id"] in object_ids,
                f"Objekt '{object_id}': key_id '{obj['key_id']}' fehlt.",
            )
        if "linked_exit" in obj and obj["linked_exit"] is not None:
            _require(
                isinstance(obj["linked_exit"], str) and bool(obj["linked_exit"]),
                f"Objekt '{object_id}': linked_exit muss ein nicht-leerer String sein.",
            )
            if obj.get("location") in room_ids:
                _require(
                    obj["linked_exit"] in rooms[obj["location"]].get("exits", {}),
                    f"Objekt '{object_id}': linked_exit '{obj['linked_exit']}' existiert nicht in Raum '{obj['location']}'.",
                )
        if "connects_to" in obj and obj["connects_to"] is not None:
            target_room = obj["connects_to"]
            _require(
                isinstance(target_room, str) and target_room in room_ids,
                f"Objekt '{object_id}': connects_to '{target_room}' fehlt in rooms.",
            )
            if obj.get("location") in room_ids:
                _require(
                    target_room != obj.get("location"),
                    f"Objekt '{object_id}': connects_to darf nicht auf den eigenen Raum '{target_room}' zeigen.",
                )
        if "direction" in obj and obj["direction"] is not None:
            valid_dirs = {
                "north", "south", "east", "west", "up", "down", "out",
                "northeast", "northwest", "southeast", "southwest",
            }
            _require(
                isinstance(obj["direction"], str) and obj["direction"] in valid_dirs,
                f"Objekt '{object_id}': ungültige direction '{obj['direction']}'.",
            )
        if "passable" in obj and obj["passable"] is not None:
            pass_val = obj["passable"]
            _require(
                isinstance(pass_val, bool)
                or (isinstance(pass_val, str) and pass_val in {"open", "broken_only", "always"}),
                f"Objekt '{object_id}': 'passable' muss bool oder 'open'/'broken_only'/'always' sein.",
            )
        if "sight" in obj and obj["sight"] is not None:
            sight_val = obj["sight"]
            _require(
                isinstance(sight_val, bool)
                or (isinstance(sight_val, str) and sight_val in {"peek", "clear"}),
                f"Objekt '{object_id}': 'sight' muss bool oder 'peek'/'clear' sein.",
            )
        if "light_spill" in obj and obj["light_spill"] is not None:
            spill_val = obj["light_spill"]
            _require(
                isinstance(spill_val, bool)
                or (isinstance(spill_val, str) and spill_val in {"none", "spill", "full"}),
                f"Objekt '{object_id}': 'light_spill' muss bool oder 'none'/'spill'/'full' sein.",
            )
        for acoustic_key in ("acoustic_open", "acoustic_closed", "acoustic_damping", "acoustic_boost"):
            if acoustic_key in obj and obj[acoustic_key] is not None:
                a_val = obj[acoustic_key]
                _require(
                    isinstance(a_val, (int, float))
                    and not isinstance(a_val, bool)
                    and 0.0 <= float(a_val) <= 1.0,
                    f"Objekt '{object_id}': '{acoustic_key}' muss zwischen 0.0 und 1.0 liegen.",
                )
        if "pass_items" in obj and obj["pass_items"] is not None:
            pi_val = obj["pass_items"]
            _require(
                isinstance(pi_val, bool) or pi_val == "always",
                f"Objekt '{object_id}': 'pass_items' muss bool oder 'always' sein.",
            )
        if "max_pass_weight" in obj and obj["max_pass_weight"] is not None:
            mw_val = obj["max_pass_weight"]
            _require(
                isinstance(mw_val, (int, float))
                and not isinstance(mw_val, bool)
                and float(mw_val) >= 0.0,
                f"Objekt '{object_id}': 'max_pass_weight' muss eine Zahl >= 0 sein.",
            )
        for bool_prop in ("openable", "playable"):
            if bool_prop in obj:
                _require(
                    isinstance(obj[bool_prop], bool),
                    f"Objekt '{object_id}': '{bool_prop}' muss ein Boolean sein.",
                )
        for text_field in (
            "open_desc",
            "read_text",
            "play_text",
            "play_audience_text",
            "scale_display_fmt",
            "view_blocked_msg",
            "look_through_desc",
        ):
            if text_field in obj and obj[text_field] is not None:
                _require(
                    isinstance(obj[text_field], str) and bool(obj[text_field]),
                    f"Objekt '{object_id}': '{text_field}' muss ein nicht-leerer String sein.",
                )
        if "play_noise" in obj and obj["play_noise"] is not None:
            _require(
                isinstance(obj["play_noise"], (int, float))
                and not isinstance(obj["play_noise"], bool)
                and float(obj["play_noise"]) >= 0.0,
                f"Objekt '{object_id}': 'play_noise' muss eine Zahl >= 0 sein.",
            )
        if obj.get("destination"):
            _require(
                obj["destination"] in room_ids,
                f"Objekt '{object_id}': destination '{obj['destination']}' fehlt.",
            )
        if isinstance(obj.get("climb_targets"), dict):
            for dir_key, climb_target in obj["climb_targets"].items():
                _require(
                    (isinstance(climb_target, int) and not isinstance(climb_target, bool))
                    or climb_target in room_ids,
                    f"Objekt '{object_id}': climb_targets['{dir_key}'] ungültig ('{climb_target}').",
                )
        if "break_drops" in obj:
            drops = obj["break_drops"]
            _require(
                isinstance(drops, list) and all(isinstance(d, str) and d in object_ids for d in drops),
                f"Objekt '{object_id}': break_drops muss eine Liste gültiger Objekt-IDs sein.",
            )
        if "break_noise" in obj:
            noise = obj["break_noise"]
            _require(
                isinstance(noise, (int, float)) and not isinstance(noise, bool) and noise >= 0,
                f"Objekt '{object_id}': break_noise muss eine Zahl >= 0 sein.",
            )
        for bool_field in (
            "hiding_spot",
            "hide_container_tag",
            "visible_when_carried",
            "persist_across_chapters",
            "combinable_hint",
            "light_source",
            "lit",
            "switchable",
            "visible_in_dark",
            "two_way",
            "broken_passable",
        ):
            if bool_field in obj:
                _require(
                    isinstance(obj[bool_field], bool),
                    f"Objekt '{object_id}': {bool_field} muss ein Boolean sein.",
                )
        if "fuel" in obj and obj["fuel"] is not None:
            fuel_val = obj["fuel"]
            _require(
                isinstance(fuel_val, (int, float))
                and not isinstance(fuel_val, bool)
                and fuel_val >= 0,
                f"Objekt '{object_id}': 'fuel' muss eine Zahl >= 0 sein.",
            )
        if "max_fuel" in obj and obj["max_fuel"] is not None:
            max_fuel_val = obj["max_fuel"]
            _require(
                isinstance(max_fuel_val, (int, float))
                and not isinstance(max_fuel_val, bool)
                and max_fuel_val > 0,
                f"Objekt '{object_id}': 'max_fuel' muss eine Zahl > 0 sein.",
            )
        if "fuel_warn_at" in obj and obj["fuel_warn_at"] is not None:
            warn_val = obj["fuel_warn_at"]
            _require(
                isinstance(warn_val, (int, float))
                and not isinstance(warn_val, bool)
                and warn_val >= 0,
                f"Objekt '{object_id}': 'fuel_warn_at' muss eine Zahl >= 0 sein.",
            )

    for npc in npcs:
        _require(
            isinstance(npc.get("name"), str) and bool(npc.get("name")),
            f"NPC '{npc['id']}' hat keinen Namen.",
        )
        npc_loc = npc.get("location")
        _require(
            npc_loc in room_ids or npc_loc == LOC_VOID,
            f"NPC '{npc['id']}' hat ungültige Location '{npc_loc}'.",
        )
        states = npc.get("states")
        if isinstance(states, dict) and states:
            init_state = npc.get("initial_state", npc.get("state"))
            _require(
                init_state in states,
                f"NPC '{npc['id']}': Initial-Zustand '{init_state}' fehlt in states.",
            )
        if isinstance(npc.get("waypoints"), list):
            for wp in npc["waypoints"]:
                _require(
                    wp in room_ids,
                    f"NPC '{npc['id']}': Waypoint '{wp}' fehlt.",
                )

    quests = config.get("quests", {})
    _require(isinstance(quests, dict), "'quests' muss ein Dict sein.")
    for quest_id, quest in quests.items():
        _require(isinstance(quest, dict), f"Quest '{quest_id}' muss ein Dict sein.")
        stages = quest.get("stages", {})
        _require(isinstance(stages, dict) and stages, f"Quest '{quest_id}' benötigt Stages.")
        normalized_stages: dict[int, str] = {}
        for stage, description in stages.items():
            try:
                normalized_stage = int(stage)
            except (TypeError, ValueError) as exc:
                raise ConfigurationError(
                    f"Quest '{quest_id}' hat ungültige Stage '{stage}'."
                ) from exc
            normalized_stages[normalized_stage] = str(description)
        quest["stages"] = normalized_stages
        if "transitions" in quest:
            raw_transitions = quest["transitions"]
            _require(
                isinstance(raw_transitions, dict),
                f"Quest '{quest_id}': transitions muss ein Dict sein.",
            )
            normalized_transitions: dict[int, list[int]] = {}
            for src, targets in raw_transitions.items():
                try:
                    src_stage = int(src)
                except (TypeError, ValueError) as exc:
                    raise ConfigurationError(
                        f"Quest '{quest_id}': Ungültige Quell-Stage '{src}' in transitions."
                    ) from exc
                _require(
                    src_stage in normalized_stages,
                    f"Quest '{quest_id}': Quell-Stage {src_stage} in transitions existiert nicht.",
                )
                _require(
                    isinstance(targets, list),
                    f"Quest '{quest_id}': Übergänge für Stage {src_stage} müssen eine Liste sein.",
                )
                norm_targets: list[int] = []
                for dst in targets:
                    try:
                        dst_stage = int(dst)
                    except (TypeError, ValueError) as exc:
                        raise ConfigurationError(
                            f"Quest '{quest_id}': Ungültige Ziel-Stage '{dst}' in transitions."
                        ) from exc
                    _require(
                        dst_stage in normalized_stages,
                        f"Quest '{quest_id}': Ziel-Stage {dst_stage} in transitions existiert nicht.",
                    )
                    norm_targets.append(dst_stage)
                normalized_transitions[src_stage] = norm_targets
            quest["transitions"] = normalized_transitions
        if "start_stage" in quest:
            try:
                start_stage = int(quest["start_stage"])
            except (TypeError, ValueError) as exc:
                raise ConfigurationError(
                    f"Quest '{quest_id}': start_stage '{quest['start_stage']}' ungültig."
                ) from exc
            _require(
                start_stage in normalized_stages,
                f"Quest '{quest_id}': start_stage {start_stage} existiert nicht.",
            )
        if "completion_stage" in quest:
            try:
                completion_stage = int(quest["completion_stage"])
            except (TypeError, ValueError) as exc:
                raise ConfigurationError(
                    f"Quest '{quest_id}': completion_stage '{quest['completion_stage']}' ungültig."
                ) from exc
            _require(
                completion_stage in normalized_stages,
                f"Quest '{quest_id}': completion_stage {completion_stage} existiert nicht.",
            )
        if "outcomes" in quest:
            _require(
                isinstance(quest["outcomes"], dict)
                and bool(quest["outcomes"])
                and all(isinstance(k, str) and bool(k) for k in quest["outcomes"]),
                f"Quest '{quest_id}': outcomes muss ein nicht-leeres String-Dict sein.",
            )
        if "exclusive_with" in quest:
            excl = quest["exclusive_with"]
            _require(
                isinstance(excl, list) and all(isinstance(q, str) for q in excl),
                f"Quest '{quest_id}': exclusive_with muss eine Liste von Quest-IDs sein.",
            )
    for quest_id, quest in quests.items():
        for other_id in quest.get("exclusive_with", []):
            _require(
                other_id in quests and other_id != quest_id,
                f"Quest '{quest_id}': Ungültige exclusive_with-Referenz '{other_id}'.",
            )

    raw_trees = config.get("narrative_trees", {})
    _require(isinstance(raw_trees, dict), "'narrative_trees' muss ein Dict sein.")
    for tree_id, tree_def in raw_trees.items():
        _require(isinstance(tree_id, str) and bool(tree_id), "Ereignisbaum ohne gültige ID.")
        _require(isinstance(tree_def, dict), f"Ereignisbaum '{tree_id}' muss ein Dict sein.")
        nodes = tree_def.get("nodes")
        _require(isinstance(nodes, dict) and bool(nodes), f"Ereignisbaum '{tree_id}': nodes fehlen.")
        start_node = tree_def.get("start_node")
        _require(
            isinstance(start_node, str) and start_node in nodes,
            f"Ereignisbaum '{tree_id}': start_node '{start_node}' fehlt in nodes.",
        )
        for bool_tree_key in ("auto_start", "carry_over"):
            if bool_tree_key in tree_def:
                _require(
                    isinstance(tree_def[bool_tree_key], bool),
                    f"Ereignisbaum '{tree_id}': '{bool_tree_key}' muss ein Boolean sein.",
                )
        for dep_key in ("depends_on", "exclusive_with"):
            if dep_key in tree_def:
                dep_list = tree_def[dep_key]
                _require(
                    isinstance(dep_list, list) and all(isinstance(d, str) for d in dep_list),
                    f"Ereignisbaum '{tree_id}': {dep_key} muss eine Liste von Baum-IDs sein.",
                )
        for node_id, node_def in nodes.items():
            _require(isinstance(node_id, str) and bool(node_id), f"Ereignisbaum '{tree_id}': ungültige Knoten-ID.")
            _require(isinstance(node_def, dict), f"Ereignisbaum '{tree_id}' Knoten '{node_id}' muss Dict sein.")
            if "terminal" in node_def:
                _require(
                    isinstance(node_def["terminal"], bool),
                    f"Ereignisbaum '{tree_id}' Knoten '{node_id}': 'terminal' muss ein Boolean sein.",
                )
            branches = node_def.get("branches", [])
            _require(isinstance(branches, list), f"Ereignisbaum '{tree_id}' Knoten '{node_id}': branches muss Liste sein.")
            for b_idx, branch in enumerate(branches):
                _require(isinstance(branch, dict), f"Ereignisbaum '{tree_id}' Knoten '{node_id}' Branch #{b_idx} muss Dict sein.")
                if "priority" in branch and branch["priority"] is not None:
                    b_prio = branch["priority"]
                    _require(
                        isinstance(b_prio, (int, float)) and not isinstance(b_prio, bool),
                        f"Ereignisbaum '{tree_id}' Knoten '{node_id}' Branch #{b_idx}: 'priority' muss eine Zahl sein.",
                    )
                target = branch.get("to")
                _require(
                    isinstance(target, str) and target in nodes,
                    f"Ereignisbaum '{tree_id}' Knoten '{node_id}' Branch #{b_idx}: Zielknoten '{target}' fehlt.",
                )
    for tree_id, tree_def in raw_trees.items():
        for dep_id in tree_def.get("depends_on", []):
            _require(
                dep_id in raw_trees and dep_id != tree_id,
                f"Ereignisbaum '{tree_id}': Ungültige depends_on-Referenz '{dep_id}'.",
            )
        for excl_id in tree_def.get("exclusive_with", []):
            _require(
                excl_id in raw_trees and excl_id != tree_id,
                f"Ereignisbaum '{tree_id}': Ungültige exclusive_with-Referenz '{excl_id}'.",
            )

    raw_clocks = config.get("clocks", {})
    _require(isinstance(raw_clocks, dict), "'clocks' muss ein Dict sein.")
    clock_ids: set[str] = set()
    for clock_id, clock_def in raw_clocks.items():
        _require(isinstance(clock_id, str) and bool(clock_id.strip()), "Clock ohne gültige ID.")
        _require(isinstance(clock_def, dict), f"Clock '{clock_id}' muss ein Dict sein.")
        c_max = clock_def.get("max")
        _require(
            isinstance(c_max, int) and not isinstance(c_max, bool) and c_max >= 1,
            f"Clock '{clock_id}': 'max' muss eine Ganzzahl >= 1 sein.",
        )
        if "initial" in clock_def:
            c_init = clock_def.get("initial")
            _require(
                isinstance(c_init, int)
                and not isinstance(c_init, bool)
                and 0 <= c_init <= c_max,
                f"Clock '{clock_id}': 'initial' muss zwischen 0 und {c_max} liegen.",
            )
        for bool_ck in ("active", "carry_over", "visible"):
            if bool_ck in clock_def:
                _require(
                    isinstance(clock_def.get(bool_ck), bool),
                    f"Clock '{clock_id}': '{bool_ck}' muss ein Boolean sein.",
                )
        for tick_ck in ("tick_on_time", "tick_on_noise", "tick_on_witness"):
            if tick_ck in clock_def and clock_def.get(tick_ck) is not None:
                t_val = clock_def.get(tick_ck)
                _require(
                    isinstance(t_val, int) and not isinstance(t_val, bool) and t_val >= 1,
                    f"Clock '{clock_id}': '{tick_ck}' muss eine Ganzzahl >= 1 sein.",
                )
        if "noise_min_volume" in clock_def and clock_def.get("noise_min_volume") is not None:
            nmv = clock_def.get("noise_min_volume")
            _require(
                isinstance(nmv, (int, float))
                and not isinstance(nmv, bool)
                and 0.0 <= float(nmv) <= 1.0,
                f"Clock '{clock_id}': 'noise_min_volume' muss zwischen 0.0 und 1.0 liegen.",
            )
        if "noise_rooms" in clock_def and clock_def.get("noise_rooms") is not None:
            n_rooms = clock_def.get("noise_rooms")
            _require(
                isinstance(n_rooms, list)
                and bool(n_rooms)
                and all(isinstance(r, str) and r in room_ids for r in n_rooms),
                f"Clock '{clock_id}': 'noise_rooms' enthält unbekannte Räume.",
            )
        clock_ids.add(clock_id)

    raw_matrix = config.get("narrative_matrix", [])
    raw_events = config.get("events", [])
    _require(isinstance(raw_matrix, list), "'narrative_matrix' muss eine Liste sein.")
    _require(isinstance(raw_events, list), "'events' muss eine Liste sein.")
    events = list(raw_matrix) + list(raw_events)
    event_ids = _unique_ids(events, "Event")
    known_entity_ids = object_ids | npc_ids | resource_ids
    cond_refs: dict[str, Any] = {
        "room_ids": room_ids,
        "object_ids": object_ids,
        "valid_locations": valid_locations,
        "known_entity_ids": known_entity_ids,
        "npc_ids": npc_ids,
        "quests": quests,
        "event_ids": event_ids,
        "clock_ids": clock_ids,
    }

    for event in events:
        event_id = event["id"]
        trigger = event.get("trigger", "manual")
        _require(trigger in SUPPORTED_TRIGGERS, f"Event '{event_id}': Trigger '{trigger}' unbekannt.")
        if "origin_id" in event:
            _require(
                event["origin_id"] in room_ids,
                f"Event '{event_id}': Origin '{event['origin_id']}' fehlt.",
            )
        if trigger == "location":
            target = event.get("location", event.get("value"))
            _require(target in room_ids, f"Event '{event_id}': Zielraum '{target}' fehlt.")
        if trigger == "condition":
            _validate_condition(event.get("condition"), f"Event '{event_id}'", refs=cond_refs)
        elif "condition" in event:
            _validate_condition(event["condition"], f"Event '{event_id}'", refs=cond_refs)
        if trigger == "complex":
            conditions = event.get("conditions")
            _require(isinstance(conditions, list) and conditions, f"Event '{event_id}': conditions fehlen.")
            for index, condition in enumerate(conditions):
                _validate_condition(condition, f"Event '{event_id}' Bedingung #{index}", refs=cond_refs)
        if "quest_start" in event:
            _require(
                event["quest_start"] in quests,
                f"Event '{event_id}': quest_start '{event['quest_start']}' fehlt.",
            )
        if "quest_complete" in event:
            _require(
                event["quest_complete"] in quests,
                f"Event '{event_id}': quest_complete '{event['quest_complete']}' fehlt.",
            )
        if "quest_update" in event:
            q_payload = event["quest_update"]
            _require(
                isinstance(q_payload, dict) and q_payload.get("id") in quests,
                f"Event '{event_id}': quest_update verweist auf fehlende Quest.",
            )
            try:
                q_stage = int(q_payload.get("stage"))
            except (TypeError, ValueError) as exc:
                raise ConfigurationError(f"Event '{event_id}': quest_update Stage ungültig.") from exc
            _require(
                q_stage in quests[q_payload["id"]]["stages"],
                f"Event '{event_id}': quest_update Stage {q_stage} fehlt.",
            )
        for key in ("effects", "listen_effects"):
            effects = event.get(key, [])
            if not isinstance(effects, list):
                effects = [effects]
            for index, effect in enumerate(effects):
                _validate_effect(effect, f"Event '{event_id}' {key} #{index}", room_ids=room_ids)

    combinations = config.get("combinations", [])
    _require(isinstance(combinations, list), "'combinations' muss eine Liste sein.")
    for index, recipe in enumerate(combinations):
        context = f"Rezept #{index}"
        _require(isinstance(recipe, dict), f"{context} muss ein Dict sein.")
        _require(recipe.get("verb", "use") in {"use", "break"}, f"{context}: Verb unbekannt.")
        ingredients = recipe.get("ingredients", {})
        _require(isinstance(ingredients, dict), f"{context}: ingredients muss Dict sein.")
        for ingredient, count in ingredients.items():
            _require(ingredient in known_entity_ids, f"{context}: Zutat '{ingredient}' fehlt.")
            _require(isinstance(count, int) and count > 0, f"{context}: Menge für '{ingredient}' ungültig.")
        for tool_id in recipe.get("tools", []):
            _require(tool_id in known_entity_ids, f"{context}: Werkzeug '{tool_id}' fehlt.")
        if recipe.get("station"):
            _require(recipe["station"] in known_entity_ids, f"{context}: Station fehlt.")
        if recipe.get("result"):
            _require(recipe["result"] in object_ids, f"{context}: Ergebnis '{recipe['result']}' fehlt.")
        if recipe.get("spawn_item"):
            _require(recipe["spawn_item"] in object_ids, f"{context}: spawn_item '{recipe['spawn_item']}' fehlt.")
        for item_id in recipe.get("items", []):
            _require(item_id in known_entity_ids, f"{context}: Interaktionsziel '{item_id}' fehlt.")
        if "condition" in recipe:
            _validate_condition(recipe["condition"], context, refs=cond_refs)
        effects = recipe.get("effects", recipe.get("effect", []))
        if not isinstance(effects, list):
            effects = [effects]
        for effect_index, effect in enumerate(effects):
            _validate_effect(effect, f"{context} Effekt #{effect_index}", room_ids=room_ids)

    recipe_ids: set[str] = set()
    for recipe_index, recipe in enumerate(combinations):
        recipe_id = recipe.get("id")
        if recipe_id is None:
            continue
        _require(
            isinstance(recipe_id, str) and bool(recipe_id),
            f"Rezept #{recipe_index}: 'id' muss ein nicht-leerer String sein.",
        )
        _require(
            recipe_id not in recipe_ids,
            f"Rezept #{recipe_index}: Doppelte Rezept-ID '{recipe_id}'.",
        )
        recipe_ids.add(recipe_id)

    meta = config.setdefault("meta", {})
    if "clock_start_minutes" in meta and meta["clock_start_minutes"] is not None:
        clock_start = meta["clock_start_minutes"]
        _require(
            isinstance(clock_start, int) and not isinstance(clock_start, bool) and clock_start >= 0,
            "meta.clock_start_minutes muss eine ganze Zahl >= 0 sein.",
        )
    start_room = meta.get("start_room")
    _require(start_room in room_ids, f"Start-Raum '{start_room}' fehlt.")

    def validate_effect_references(
        effect: dict[str, Any], context: str, *, has_context_npc: bool = False
    ) -> None:
        effect_type = effect.get("type")
        if effect_type in {"move_npc", "teleport_npc"}:
            _require(effect.get("npc") in npc_ids, f"{context}: NPC fehlt.")
            target = effect.get("room") or effect.get("target")
            _require(target in room_ids, f"{context}: Zielraum '{target}' fehlt.")
        elif effect_type in {"move_player", "teleport_player"}:
            target = effect.get("room") or effect.get("target")
            _require(target in room_ids, f"{context}: Zielraum '{target}' fehlt.")
        elif effect_type in {"set_state", "set_npc_state"}:
            _require(
                isinstance(effect.get("value"), str) and bool(effect.get("value")),
                f"{context}: '{effect_type}' benötigt nicht-leeres 'value'.",
            )
            if effect.get("npc"):
                _require(effect["npc"] in npc_ids, f"{context}: NPC '{effect['npc']}' fehlt.")
            else:
                _require(
                    has_context_npc,
                    f"{context}: '{effect_type}' benötigt 'npc' außerhalb von NPC-Dialogen.",
                )
        elif effect_type == "learn" or effect_type == "forget":
            fact_val = effect.get("fact") or effect.get("value")
            _require(
                isinstance(fact_val, str) and bool(fact_val),
                f"{context}: '{effect_type}' benötigt 'fact' oder 'value'.",
            )
        elif effect_type == "update_room":
            room_ref = effect.get("room") or effect.get("target")
            _require(
                isinstance(room_ref, str) and room_ref in room_ids,
                f"{context}: 'update_room' verweist auf unbekannten Raum '{room_ref}'.",
            )
            _require(
                isinstance(effect.get("updates"), dict),
                f"{context}: 'update_room' benötigt 'updates'-Dict.",
            )
        elif effect_type == "set_room_state":
            room_ref = effect.get("room") or effect.get("target")
            if room_ref is not None:
                _require(
                    isinstance(room_ref, str) and room_ref in room_ids,
                    f"{context}: 'set_room_state' verweist auf unbekannten Raum '{room_ref}'.",
                )
            state_val = effect.get("value", effect.get("state"))
            _require(
                isinstance(state_val, str) and bool(state_val),
                f"{context}: 'set_room_state' benötigt nicht-leeres 'value'.",
            )
        elif effect_type == "set_weather":
            weather_val = effect.get("value", effect.get("weather"))
            _require(
                isinstance(weather_val, str) and bool(weather_val),
                f"{context}: 'set_weather' benötigt nicht-leeres 'value'.",
            )
        elif effect_type == "set_room_dark":
            _require(
                isinstance(effect.get("value"), bool),
                f"{context}: 'set_room_dark' benötigt 'value' als Boolean.",
            )
            room_ref = effect.get("room") or effect.get("target")
            if room_ref is not None and room_ref != "all":
                _require(
                    isinstance(room_ref, str) and room_ref in room_ids,
                    f"{context}: 'set_room_dark' verweist auf unbekannten Raum '{room_ref}'.",
                )
        elif effect_type == "set_light":
            target_id = effect.get("target") or effect.get("item") or effect.get("id")
            _require(
                target_id in object_ids,
                f"{context}: 'set_light' verweist auf unbekanntes Objekt '{target_id}'.",
            )
            light_val = effect.get("value") if "value" in effect else effect.get("lit")
            _require(
                isinstance(light_val, bool),
                f"{context}: 'set_light' benötigt 'value' oder 'lit' als Boolean.",
            )
        elif effect_type in {"spawn_item", "receive_item"}:
            item_id = effect.get("item") or effect.get("item_id")
            _require(item_id in object_ids, f"{context}: Item '{item_id}' fehlt.")
            if effect_type == "spawn_item" and effect.get("location") is not None:
                _require(
                    effect.get("location") in valid_locations,
                    f"{context}: spawn_item Location '{effect.get('location')}' ungültig.",
                )
        elif effect_type == "update_object":
            _require(
                effect.get("target") in object_ids | npc_ids,
                f"{context}: Update-Ziel '{effect.get('target')}' fehlt.",
            )
            _require(
                isinstance(effect.get("updates"), dict),
                f"{context}: 'update_object' benötigt 'updates'-Dict.",
            )
        elif effect_type == "modify_rel":
            valid_actors = npc_ids | {ACTOR_PLAYER}
            src_actor = effect.get("source") or effect.get("npc")
            if src_actor is not None:
                _require(
                    isinstance(src_actor, str) and src_actor in valid_actors,
                    f"{context}: 'modify_rel' verweist auf unbekannten Akteur '{src_actor}'.",
                )
            else:
                _require(
                    has_context_npc,
                    f"{context}: 'modify_rel' benötigt 'source' oder 'npc' außerhalb von NPC-Kontexten.",
                )
            tgt_actor = effect.get("target") or ACTOR_PLAYER
            _require(
                isinstance(tgt_actor, str) and tgt_actor in valid_actors,
                f"{context}: 'modify_rel' verweist auf unbekannten Ziel-Akteur '{tgt_actor}'.",
            )
            if src_actor is not None:
                _require(
                    src_actor != tgt_actor,
                    f"{context}: 'modify_rel': 'source' und 'target' dürfen nicht identisch sein.",
                )
        elif effect_type in {"clock_tick", "clock_set", "clock_start", "clock_stop"}:
            c_ref = effect.get("clock") or effect.get("id")
            _require(
                isinstance(c_ref, str) and c_ref in clock_ids,
                f"{context}: '{effect_type}' verweist auf unbekannte Clock '{c_ref}'.",
            )
        elif effect_type == "message":
            msg_val = effect.get("message") or effect.get("text")
            _require(
                isinstance(msg_val, str) and bool(msg_val),
                f"{context}: 'message' benötigt Text.",
            )
        elif effect_type == "load_chapter":
            chap_val = effect.get("chapter") or effect.get("target")
            _require(
                isinstance(chap_val, str) and bool(chap_val),
                f"{context}: 'load_chapter' benötigt Zielkapitel.",
            )
        elif effect_type == "trigger_event":
            _require(effect.get("id") in event_ids, f"{context}: Event '{effect.get('id')}' fehlt.")
        elif effect_type in {"quest_start", "quest_complete", "quest_fail"}:
            quest_id = effect.get("id") or effect.get("quest")
            _require(quest_id in quests, f"{context}: Quest '{quest_id}' fehlt.")
        elif effect_type == "quest_update":
            payload = effect.get("quest_update", effect)
            quest_id = payload.get("id") or payload.get("quest")
            _require(quest_id in quests, f"{context}: Quest '{quest_id}' fehlt.")
            try:
                stage = int(payload.get("stage"))
            except (TypeError, ValueError) as exc:
                raise ConfigurationError(f"{context}: Quest-Stage fehlt.") from exc
            _require(stage in quests[quest_id]["stages"], f"{context}: Quest-Stage {stage} fehlt.")
        elif effect_type in {"tree_start", "tree_cancel"}:
            tree_id = effect.get("tree") or effect.get("id")
            _require(tree_id in raw_trees, f"{context}: Ereignisbaum '{tree_id}' fehlt.")
        elif effect_type == "tree_jump":
            tree_id = effect.get("tree") or effect.get("id")
            node_id = effect.get("node") or effect.get("target")
            _require(tree_id in raw_trees, f"{context}: Ereignisbaum '{tree_id}' fehlt.")
            _require(
                isinstance(node_id, str) and node_id in raw_trees[tree_id]["nodes"],
                f"{context}: Ereignisbaum '{tree_id}' Knoten '{node_id}' fehlt.",
            )

    def walk_content(node: Any, context: str, *, has_context_npc: bool = False) -> None:
        if isinstance(node, dict):
            if "show_item" in node:
                show_val = node["show_item"]
                if isinstance(show_val, str):
                    _require(
                        show_val in object_ids,
                        f"{context}: show_item verweist auf unbekanntes Objekt '{show_val}'.",
                    )
                elif isinstance(show_val, list):
                    _require(
                        bool(show_val) and all(isinstance(s, str) and s in object_ids for s in show_val),
                        f"{context}: show_item-Liste enthält ungültige Objekt-ID.",
                    )
                else:
                    raise ConfigurationError(f"{context}: show_item muss String oder String-Liste sein.")
            if "always_visible" in node:
                _require(
                    isinstance(node["always_visible"], bool),
                    f"{context}: 'always_visible' muss ein Boolean sein.",
                )
            if "intent" in node:
                _require(
                    isinstance(node["intent"], str),
                    f"{context}: 'intent' muss ein String sein.",
                )
            if "condition" in node:
                _validate_condition(node["condition"], context, refs=cond_refs)
            if "transaction" in node:
                transaction_id = node["transaction"]
                _require(
                    isinstance(transaction_id, str) and transaction_id in recipe_ids,
                    f"{context}: Unbekannte Transaktions-Rezept-ID '{transaction_id}'.",
                )
            for key in ("effect", "effects"):
                if key in node:
                    effects_to_check = node[key]
                    if not isinstance(effects_to_check, list):
                        effects_to_check = [effects_to_check]
                    for effect_index, effect in enumerate(effects_to_check):
                        _validate_effect(
                            effect,
                            f"{context} Effekt #{effect_index}",
                            room_ids=room_ids,
                        )
                        validate_effect_references(
                            effect,
                            f"{context} Effekt #{effect_index}",
                            has_context_npc=has_context_npc,
                        )
            for key, value in node.items():
                if key not in {"effect", "effects", "condition"}:
                    walk_content(value, f"{context}.{key}", has_context_npc=has_context_npc)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk_content(value, f"{context}[{index}]", has_context_npc=has_context_npc)

    def validate_narrative_payload(payload: dict[str, Any], ctx: str) -> None:
        if "origin_id" in payload:
            _require(
                payload["origin_id"] in room_ids,
                f"{ctx}: Origin '{payload['origin_id']}' fehlt.",
            )
        if "quest_start" in payload:
            _require(
                payload["quest_start"] in quests,
                f"{ctx}: quest_start '{payload['quest_start']}' fehlt.",
            )
        if "quest_complete" in payload:
            _require(
                payload["quest_complete"] in quests,
                f"{ctx}: quest_complete '{payload['quest_complete']}' fehlt.",
            )
        if "quest_update" in payload:
            q_payload = payload["quest_update"]
            _require(
                isinstance(q_payload, dict) and q_payload.get("id") in quests,
                f"{ctx}: quest_update verweist auf fehlende Quest.",
            )
            try:
                q_stage = int(q_payload.get("stage"))
            except (TypeError, ValueError) as exc:
                raise ConfigurationError(f"{ctx}: quest_update Stage ungültig.") from exc
            _require(
                q_stage in quests[q_payload["id"]]["stages"],
                f"{ctx}: quest_update Stage {q_stage} fehlt.",
            )

    for tree_id, tree_def in raw_trees.items():
        for node_id, node_def in tree_def.get("nodes", {}).items():
            on_enter = node_def.get("on_enter")
            if isinstance(on_enter, dict):
                on_enter_ctx = f"Ereignisbaum '{tree_id}' Knoten '{node_id}'.on_enter"
                validate_narrative_payload(on_enter, on_enter_ctx)
                walk_content(on_enter, on_enter_ctx, has_context_npc=False)
            for b_idx, branch in enumerate(node_def.get("branches", [])):
                b_ctx = f"Ereignisbaum '{tree_id}' Knoten '{node_id}' Branch #{b_idx}"
                validate_narrative_payload(branch, b_ctx)
                walk_content(branch, b_ctx, has_context_npc=False)

    for event in events:
        for key in ("effects", "listen_effects"):
            effects = event.get(key, [])
            if not isinstance(effects, list):
                effects = [effects]
            for effect_index, effect in enumerate(effects):
                validate_effect_references(
                    effect, f"Event '{event['id']}' {key} #{effect_index}"
                )
    for recipe_index, recipe in enumerate(combinations):
        effects = recipe.get("effects", recipe.get("effect", []))
        if not isinstance(effects, list):
            effects = [effects]
        for effect_index, effect in enumerate(effects):
            validate_effect_references(
                effect, f"Rezept #{recipe_index} Effekt #{effect_index}"
            )
    def _validate_desc_entries(entries: Any, ctx: str, *, field_name: str, is_img: bool = False) -> None:
        _require(isinstance(entries, list), f"{ctx}.{field_name} muss eine Liste sein.")
        value_key = "img" if is_img else "text"
        for idx, entry in enumerate(entries):
            e_ctx = f"{ctx}.{field_name}[{idx}]"
            _require(isinstance(entry, dict), f"{e_ctx}: Eintrag muss ein Dict sein.")
            _require("condition" in entry, f"{e_ctx}: Eintrag benötigt 'condition'.")
            _validate_condition(entry["condition"], e_ctx, refs=cond_refs)
            _require(
                isinstance(entry.get(value_key), str) and bool(entry.get(value_key)),
                f"{e_ctx}: Eintrag benötigt nicht-leeren String '{value_key}'.",
            )
            if "priority" in entry:
                prio = entry["priority"]
                _require(
                    isinstance(prio, (int, float)) and not isinstance(prio, bool),
                    f"{e_ctx}: 'priority' muss eine Zahl sein.",
                )

    def _validate_privacy_fields(entity: dict[str, Any], ctx: str) -> None:
        if "owner" in entity and entity["owner"] is not None:
            _require(
                isinstance(entity["owner"], str) and bool(entity["owner"].strip()),
                f"{ctx}: 'owner' muss ein nicht-leerer String sein.",
            )
        if "private" in entity:
            _require(isinstance(entity["private"], bool), f"{ctx}: 'private' muss ein Boolean sein.")
        if "restricted_actions" in entity:
            actions = entity["restricted_actions"]
            _require(
                isinstance(actions, list)
                and all(isinstance(act, str) and act in VALID_RESTRICTED_ACTIONS for act in actions),
                f"{ctx}: 'restricted_actions' darf nur Werte aus {sorted(VALID_RESTRICTED_ACTIONS)} enthalten.",
            )
        for msg_key in ("witness_block_msg", "owner_caught_msg"):
            if msg_key in entity and entity[msg_key] is not None:
                _require(isinstance(entity[msg_key], str), f"{ctx}: '{msg_key}' muss ein String sein.")
        if "allow_when_observed_if" in entity and entity["allow_when_observed_if"] is not None:
            _validate_condition(entity["allow_when_observed_if"], f"{ctx}.allow_when_observed_if", refs=cond_refs)
        for bool_privacy_key in ("rel_impact", "clock_impact"):
            if bool_privacy_key in entity and entity[bool_privacy_key] is not None:
                _require(
                    isinstance(entity[bool_privacy_key], bool),
                    f"{ctx}: '{bool_privacy_key}' muss ein Boolean sein.",
                )
        for hook_key in ("on_owner_caught", "on_witness_caught"):
            if hook_key in entity and entity[hook_key] is not None:
                hook_effects = entity[hook_key]
                if not isinstance(hook_effects, list):
                    hook_effects = [hook_effects]
                for effect_index, effect in enumerate(hook_effects):
                    h_ctx = f"{ctx}.{hook_key} #{effect_index}"
                    _validate_effect(effect, h_ctx, room_ids=room_ids)
                    validate_effect_references(effect, h_ctx, has_context_npc=True)

    for room_id, room in rooms.items():
        if "desc_variants" in room:
            _validate_desc_entries(room["desc_variants"], f"Raum '{room_id}'", field_name="desc_variants")
        if "desc_addons" in room:
            _validate_desc_entries(room["desc_addons"], f"Raum '{room_id}'", field_name="desc_addons")
        if "img_variants" in room:
            _validate_desc_entries(room["img_variants"], f"Raum '{room_id}'", field_name="img_variants", is_img=True)
        _validate_privacy_fields(room, f"Raum '{room_id}'")

    for object_id, obj in objects.items():
        if "desc_variants" in obj:
            _validate_desc_entries(obj["desc_variants"], f"Objekt '{object_id}'", field_name="desc_variants")
        if "desc_addons" in obj:
            _validate_desc_entries(obj["desc_addons"], f"Objekt '{object_id}'", field_name="desc_addons")
        _validate_privacy_fields(obj, f"Objekt '{object_id}'")
        for hook_key in ("on_examine", "on_read", "on_open", "on_play", "on_turn_on", "on_turn_off", "on_peek"):
            if hook_key in obj and obj[hook_key] is not None:
                hook_effects = obj[hook_key]
                if not isinstance(hook_effects, list):
                    hook_effects = [hook_effects]
                for effect_index, effect in enumerate(hook_effects):
                    h_ctx = f"Objekt '{object_id}'.{hook_key} #{effect_index}"
                    _validate_effect(effect, h_ctx, room_ids=room_ids)
                    validate_effect_references(effect, h_ctx, has_context_npc=False)

    for npc in npcs:
        if "knowledge" in npc and npc["knowledge"] is not None:
            npc_knowledge = npc["knowledge"]
            _require(
                isinstance(npc_knowledge, list)
                and all(isinstance(fact, str) and bool(fact.strip()) for fact in npc_knowledge),
                f"NPC '{npc['id']}'.knowledge muss eine Liste nicht-leerer Strings sein.",
            )
        dialogue_states: list[tuple[str, dict[str, Any]]] = []
        raw_dlg = npc.get("dialogue")
        if isinstance(raw_dlg, dict):
            for st_name, st_db in raw_dlg.items():
                if isinstance(st_db, dict):
                    dialogue_states.append((f"NPC '{npc['id']}'.dialogue['{st_name}']", st_db))
        states_dict = npc.get("states")
        if isinstance(states_dict, dict):
            for state_name, state_def in states_dict.items():
                if isinstance(state_def, dict) and isinstance(state_def.get("dialogue"), dict):
                    dialogue_states.append(
                        (f"NPC '{npc['id']}'.states['{state_name}'].dialogue", state_def["dialogue"])
                    )
        for d_ctx, d_db in dialogue_states:
            if "greetings" in d_db and d_db["greetings"] is not None:
                raw_greetings = d_db["greetings"]
                _require(
                    isinstance(raw_greetings, list),
                    f"{d_ctx}.greetings muss eine Liste sein.",
                )
                for g_idx, g_entry in enumerate(raw_greetings):
                    g_ctx = f"{d_ctx}.greetings[{g_idx}]"
                    _require(isinstance(g_entry, dict), f"{g_ctx}: Eintrag muss ein Dict sein.")
                    _require(
                        isinstance(g_entry.get("text"), str) and bool(g_entry["text"].strip()),
                        f"{g_ctx}: Eintrag benötigt nicht-leeren String 'text'.",
                    )
                    if "condition" in g_entry:
                        _validate_condition(g_entry["condition"], g_ctx, refs=cond_refs)
                    if "priority" in g_entry:
                        prio = g_entry["priority"]
                        _require(
                            isinstance(prio, (int, float)) and not isinstance(prio, bool),
                            f"{g_ctx}: 'priority' muss eine Zahl sein.",
                        )
        _validate_npc_autonomy(npc["id"], npc, room_ids, cond_refs, f"NPC '{npc['id']}'")
        states_dict = npc.get("states")
        if isinstance(states_dict, dict):
            for state_name, state_def in states_dict.items():
                if isinstance(state_def, dict) and isinstance(state_def.get("behavior"), dict):
                    _validate_npc_autonomy(
                        npc["id"],
                        state_def["behavior"],
                        room_ids,
                        cond_refs,
                        f"NPC '{npc['id']}'.states['{state_name}'].behavior",
                    )
        walk_content(npc.get("dialogue", {}), f"NPC '{npc['id']}'.dialogue", has_context_npc=True)
        walk_content(npc.get("states", {}), f"NPC '{npc['id']}'.states", has_context_npc=True)
        if "orders" in npc:
            orders_cfg = npc["orders"]
            _require(isinstance(orders_cfg, dict), f"NPC '{npc['id']}'.orders muss ein Dict sein.")
            for bool_ord_key in ("enabled", "remote"):
                if bool_ord_key in orders_cfg and orders_cfg[bool_ord_key] is not None:
                    _require(
                        isinstance(orders_cfg[bool_ord_key], bool),
                        f"NPC '{npc['id']}'.orders.{bool_ord_key} muss ein Boolean sein.",
                    )
            if "allowed" in orders_cfg:
                allowed = orders_cfg["allowed"]
                _require(
                    isinstance(allowed, list) and all(isinstance(a, str) for a in allowed),
                    f"NPC '{npc['id']}'.orders.allowed muss eine Liste von Strings sein.",
                )
            if "min_trust" in orders_cfg and orders_cfg["min_trust"] is not None:
                mt = orders_cfg["min_trust"]
                _require(
                    isinstance(mt, (int, float)) and not isinstance(mt, bool) and -100 <= float(mt) <= 100,
                    f"NPC '{npc['id']}'.orders.min_trust muss zwischen -100 und 100 liegen.",
                )
            if "max_suspicion" in orders_cfg and orders_cfg["max_suspicion"] is not None:
                ms = orders_cfg["max_suspicion"]
                _require(
                    isinstance(ms, (int, float)) and not isinstance(ms, bool) and 0 <= float(ms) <= 100,
                    f"NPC '{npc['id']}'.orders.max_suspicion muss zwischen 0 und 100 liegen.",
                )
            if "forbid_attitudes" in orders_cfg and orders_cfg["forbid_attitudes"] is not None:
                fa = orders_cfg["forbid_attitudes"]
                _require(
                    isinstance(fa, list) and all(isinstance(a, str) and a in VALID_ATTITUDES for a in fa),
                    f"NPC '{npc['id']}'.orders.forbid_attitudes enthält ungültige Einträge.",
                )
            walk_content(orders_cfg, f"NPC '{npc['id']}'.orders", has_context_npc=True)

    raw_rels = config.get("relationships", [])
    _require(isinstance(raw_rels, list), "'relationships' muss eine Liste sein.")
    valid_rel_actors = npc_ids | {ACTOR_PLAYER}
    for r_idx, rel in enumerate(raw_rels):
        r_ctx = f"relationships[{r_idx}]"
        _require(isinstance(rel, dict), f"{r_ctx}: Eintrag muss ein Dict sein.")
        src = rel.get("source")
        tgt = rel.get("target", ACTOR_PLAYER)
        _require(
            isinstance(src, str) and src in valid_rel_actors,
            f"{r_ctx}: Unbekannter Akteur 'source' ('{src}').",
        )
        _require(
            isinstance(tgt, str) and tgt in valid_rel_actors,
            f"{r_ctx}: Unbekannter Ziel-Akteur 'target' ('{tgt}').",
        )
        _require(src != tgt, f"{r_ctx}: 'source' und 'target' dürfen nicht identisch sein ('{src}').")
        if "trust" in rel and rel["trust"] is not None:
            tr = rel["trust"]
            _require(
                isinstance(tr, (int, float)) and not isinstance(tr, bool) and -100 <= float(tr) <= 100,
                f"{r_ctx}: 'trust' muss zwischen -100 und 100 liegen.",
            )
        if "suspicion" in rel and rel["suspicion"] is not None:
            sp = rel["suspicion"]
            _require(
                isinstance(sp, (int, float)) and not isinstance(sp, bool) and 0 <= float(sp) <= 100,
                f"{r_ctx}: 'suspicion' muss zwischen 0 und 100 liegen.",
            )
        if "attitude" in rel and rel["attitude"] is not None:
            _require(
                rel["attitude"] in VALID_ATTITUDES,
                f"{r_ctx}: Ungültige Attitude '{rel['attitude']}'.",
            )
        if "tags" in rel and rel["tags"] is not None:
            tags = rel["tags"]
            _require(
                isinstance(tags, list) and all(isinstance(t, str) and bool(t.strip()) for t in tags),
                f"{r_ctx}: 'tags' muss eine Liste nicht-leerer Strings sein.",
            )
        for bool_rel_key in ("symmetric", "carry_over"):
            if bool_rel_key in rel:
                _require(
                    isinstance(rel[bool_rel_key], bool),
                    f"{r_ctx}: '{bool_rel_key}' muss ein Boolean sein.",
                )

    for clock_id, clock_def in raw_clocks.items():
        c_ctx = f"Clock '{clock_id}'"
        c_max = int(clock_def["max"])
        if "condition" in clock_def:
            _validate_condition(clock_def["condition"], c_ctx, refs=cond_refs)
        if "on_threshold" in clock_def and clock_def["on_threshold"] is not None:
            thresholds = clock_def["on_threshold"]
            _require(isinstance(thresholds, list), f"{c_ctx}.on_threshold muss eine Liste sein.")
            for t_idx, t_entry in enumerate(thresholds):
                t_ctx = f"{c_ctx}.on_threshold[{t_idx}]"
                _require(isinstance(t_entry, dict), f"{t_ctx}: Eintrag muss ein Dict sein.")
                at_val = t_entry.get("at")
                _require(
                    isinstance(at_val, int) and not isinstance(at_val, bool) and 1 <= at_val <= c_max,
                    f"{t_ctx}: 'at' muss eine Ganzzahl zwischen 1 und {c_max} sein.",
                )
                if "once" in t_entry:
                    _require(
                        isinstance(t_entry["once"], bool),
                        f"{t_ctx}: 'once' muss ein Boolean sein.",
                    )
                if "message" in t_entry and t_entry["message"] is not None:
                    _require(
                        isinstance(t_entry["message"], str),
                        f"{t_ctx}: 'message' muss ein String sein.",
                    )
                for eff_key in ("effects", "effect"):
                    if eff_key in t_entry and t_entry[eff_key] is not None:
                        eff_list = t_entry[eff_key]
                        if not isinstance(eff_list, list):
                            eff_list = [eff_list]
                        for e_idx, eff in enumerate(eff_list):
                            _validate_effect(eff, f"{t_ctx} #{e_idx}", room_ids=room_ids)
                            validate_effect_references(eff, f"{t_ctx} #{e_idx}", has_context_npc=False)
        if "on_complete" in clock_def and clock_def["on_complete"] is not None:
            comp_list = clock_def["on_complete"]
            if not isinstance(comp_list, list):
                comp_list = [comp_list]
            for e_idx, eff in enumerate(comp_list):
                _validate_effect(eff, f"{c_ctx}.on_complete #{e_idx}", room_ids=room_ids)
                validate_effect_references(eff, f"{c_ctx}.on_complete #{e_idx}", has_context_npc=False)

    def _validate_passive_effect_list(
        entries: Any, ctx: str, *, require_id: bool
    ) -> None:
        _require(isinstance(entries, list), f"{ctx}: passive_effects muss eine Liste sein.")
        seen_ids: set[str] = set()
        modifier_keys = (
            "trait",
            "noise_multiplier",
            "acoustic_boost",
            "stability_damage_multiplier",
            "disguise_as",
            "scent",
            "llm_note",
            "provides_light",
        )
        for p_idx, p_entry in enumerate(entries):
            p_ctx = f"{ctx}[{p_idx}]"
            _require(isinstance(p_entry, dict), f"{p_ctx}: Eintrag muss ein Dict sein.")
            pe_id = p_entry.get("id")
            if require_id or ("id" in p_entry and pe_id is not None):
                _require(
                    isinstance(pe_id, str) and bool(pe_id.strip()),
                    f"{p_ctx}: 'id' muss ein nicht-leerer String sein.",
                )
                if require_id:
                    _require(pe_id not in seen_ids, f"{p_ctx}: Doppelte PassiveEffect-ID '{pe_id}'.")
                    seen_ids.add(pe_id)
            _require(
                any(k in p_entry and p_entry.get(k) is not None for k in modifier_keys),
                f"{p_ctx}: Benötigt mindestens ein Trait- oder Modifikator-Feld.",
            )
            for str_k in ("trait", "disguise_as", "scent", "llm_note"):
                if str_k in p_entry and p_entry.get(str_k) is not None:
                    val_s = p_entry.get(str_k)
                    _require(
                        isinstance(val_s, str) and bool(val_s.strip()),
                        f"{p_ctx}: '{str_k}' muss ein nicht-leerer String sein.",
                    )
            for bool_k in ("require_lit", "provides_light"):
                if bool_k in p_entry:
                    _require(
                        isinstance(p_entry.get(bool_k), bool),
                        f"{p_ctx}: '{bool_k}' muss ein Boolean sein.",
                    )
            for nonneg_k in ("noise_multiplier", "stability_damage_multiplier"):
                if nonneg_k in p_entry and p_entry.get(nonneg_k) is not None:
                    num_v = p_entry.get(nonneg_k)
                    _require(
                        isinstance(num_v, (int, float))
                        and not isinstance(num_v, bool)
                        and float(num_v) >= 0.0,
                        f"{p_ctx}: '{nonneg_k}' muss eine Zahl >= 0 sein.",
                    )
            if "acoustic_boost" in p_entry and p_entry.get("acoustic_boost") is not None:
                ab = p_entry.get("acoustic_boost")
                _require(
                    isinstance(ab, (int, float))
                    and not isinstance(ab, bool)
                    and 0.0 <= float(ab) <= 1.0,
                    f"{p_ctx}: 'acoustic_boost' muss zwischen 0.0 und 1.0 liegen.",
                )
            if "condition" in p_entry and p_entry.get("condition") is not None:
                _validate_condition(p_entry["condition"], p_ctx, refs=cond_refs)

    for object_id, obj in objects.items():
        if "passive_effects" in obj and obj["passive_effects"] is not None:
            _validate_passive_effect_list(
                obj["passive_effects"],
                f"Objekt '{object_id}'.passive_effects",
                require_id=False,
            )

    for room_id, room in rooms.items():
        if "passive_effects" in room and room["passive_effects"] is not None:
            _validate_passive_effect_list(
                room["passive_effects"],
                f"Raum '{room_id}'.passive_effects",
                require_id=False,
            )

    if "passive_effects" in config and config["passive_effects"] is not None:
        _validate_passive_effect_list(
            config["passive_effects"],
            "passive_effects",
            require_id=True,
        )

    from engine.text_template import (
        TemplateSyntaxError,
        validate_snippet_registry,
        validate_text_template,
    )

    raw_snippets = config.get("snippets")
    snippets_map: dict[str, Any] = {}
    if raw_snippets is not None:
        _require(isinstance(raw_snippets, dict), "'snippets' muss ein Dict sein.")
        snippets_map = raw_snippets
        try:
            validate_snippet_registry(
                snippets_map,
                condition_validator=lambda cond, c_ctx: _validate_condition(
                    cond, c_ctx, refs=cond_refs
                ),
            )
        except TemplateSyntaxError as exc:
            raise ConfigurationError(str(exc)) from exc

    def _check_template(text_val: Any, tmpl_ctx: str) -> None:
        if not isinstance(text_val, str) or (
            "@" not in text_val and "{" not in text_val and "<>" not in text_val
        ):
            return
        try:
            validate_text_template(
                text_val,
                snippets=snippets_map,
                context=tmpl_ctx,
                condition_validator=lambda cond, c_ctx: _validate_condition(
                    cond, c_ctx, refs=cond_refs
                ),
            )
        except TemplateSyntaxError as exc:
            raise ConfigurationError(f"{tmpl_ctx}: {exc}") from exc

    def _check_effect_templates(eff_data: Any, eff_ctx: str) -> None:
        if not eff_data:
            return
        eff_list = eff_data if isinstance(eff_data, list) else [eff_data]
        for e_idx, eff in enumerate(eff_list):
            if not isinstance(eff, dict):
                continue
            if eff.get("type") == "message":
                _check_template(
                    eff.get("message") or eff.get("text"),
                    f"{eff_ctx}.effect[{e_idx}].message",
                )
            elif eff.get("type") == "game_over":
                _check_template(
                    eff.get("reason"),
                    f"{eff_ctx}.effect[{e_idx}].reason",
                )

    _check_template(meta.get("intro"), "meta.intro")

    for room_id, room in rooms.items():
        _check_template(room.get("desc"), f"Raum '{room_id}'.desc")
        _check_template(room.get("dark_desc"), f"Raum '{room_id}'.dark_desc")
        for field_name in ("desc_variants", "desc_addons"):
            for idx, entry in enumerate(room.get(field_name, [])):
                if isinstance(entry, dict):
                    _check_template(
                        entry.get("text"), f"Raum '{room_id}'.{field_name}[{idx}]"
                    )

    for object_id, obj in objects.items():
        _check_template(obj.get("desc"), f"Objekt '{object_id}'.desc")
        _check_template(obj.get("open_desc"), f"Objekt '{object_id}'.open_desc")
        for field_name in ("desc_variants", "desc_addons"):
            for idx, entry in enumerate(obj.get(field_name, [])):
                if isinstance(entry, dict):
                    _check_template(
                        entry.get("text"), f"Objekt '{object_id}'.{field_name}[{idx}]"
                    )

    for npc in npcs:
        npc_dlg_dbs: list[tuple[str, dict[str, Any]]] = []
        raw_dlg = npc.get("dialogue")
        if isinstance(raw_dlg, dict):
            for st_name, st_db in raw_dlg.items():
                if isinstance(st_db, dict):
                    npc_dlg_dbs.append((f"NPC '{npc['id']}'.dialogue['{st_name}']", st_db))
        states_map = npc.get("states")
        if isinstance(states_map, dict):
            for st_name, st_def in states_map.items():
                if isinstance(st_def, dict) and isinstance(st_def.get("dialogue"), dict):
                    npc_dlg_dbs.append(
                        (f"NPC '{npc['id']}'.states['{st_name}'].dialogue", st_def["dialogue"])
                    )
        for d_ctx, d_db in npc_dlg_dbs:
            for key, entry in d_db.items():
                if key == "greetings" and isinstance(entry, list):
                    for g_idx, g_entry in enumerate(entry):
                        if isinstance(g_entry, dict):
                            _check_template(
                                g_entry.get("text"), f"{d_ctx}.greetings[{g_idx}]"
                            )
                elif isinstance(entry, str):
                    _check_template(entry, f"{d_ctx}.{key}")
                elif isinstance(entry, dict):
                    _check_template(entry.get("text"), f"{d_ctx}.{key}.text")
                    _check_effect_templates(
                        entry.get("effects", entry.get("effect")), f"{d_ctx}.{key}"
                    )

    for ev in events:
        ev_ctx = f"Event '{ev.get('id', '?')}'"
        for msg_k in ("description", "message", "sound_msg", "muffled_msg"):
            _check_template(ev.get(msg_k), f"{ev_ctx}.{msg_k}")
        _check_effect_templates(ev.get("effects"), ev_ctx)
        _check_effect_templates(ev.get("listen_effects"), f"{ev_ctx}.listen_effects")

    for tree_id, tree_def in raw_trees.items():
        for node_id, node_def in tree_def.get("nodes", {}).items():
            on_enter = node_def.get("on_enter")
            if isinstance(on_enter, dict):
                n_ctx = f"Tree '{tree_id}.{node_id}'.on_enter"
                for msg_k in ("description", "message", "sound_msg", "muffled_msg"):
                    _check_template(on_enter.get(msg_k), f"{n_ctx}.{msg_k}")
                _check_effect_templates(on_enter.get("effects"), n_ctx)
            for b_idx, branch in enumerate(node_def.get("branches", [])):
                b_ctx = f"Tree '{tree_id}.{node_id}' Branch #{b_idx}"
                for msg_k in ("description", "message", "sound_msg", "muffled_msg"):
                    _check_template(branch.get(msg_k), f"{b_ctx}.{msg_k}")
                _check_effect_templates(branch.get("effects"), b_ctx)

    for clock_id, clock_def in raw_clocks.items():
        c_ctx = f"Clock '{clock_id}'"
        _check_template(clock_def.get("complete_message"), f"{c_ctx}.complete_message")
        for t_idx, t_entry in enumerate(clock_def.get("on_threshold") or []):
            if isinstance(t_entry, dict):
                _check_template(t_entry.get("message"), f"{c_ctx}.on_threshold[{t_idx}].message")
                _check_effect_templates(
                    t_entry.get("effects", t_entry.get("effect")),
                    f"{c_ctx}.on_threshold[{t_idx}]",
                )
        _check_effect_templates(clock_def.get("on_complete"), f"{c_ctx}.on_complete")

    return config
