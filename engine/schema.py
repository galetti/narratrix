"""Validation helpers for Narratrix chapter data.

The runtime deliberately uses plain dictionaries for author-friendly content,
but all modules share this single contract. Invalid references are rejected
while a chapter is loaded instead of failing much later during play.
"""

from __future__ import annotations

from typing import Any, Iterable, TypedDict

from engine.constants import LOC_INVENTORY, LOC_VOID
from engine.systems.clock import parse_absolute_time, parse_hhmm


class ConditionDict(TypedDict, total=False):
    type: str
    value: Any
    item: str
    location: str
    npc: str
    state: str
    is_open: bool
    is_locked: bool
    quest: str
    status: str
    stage: int | str
    op: str
    id: str
    order: str
    room: str
    tolerance: float
    # "not" is a reserved keyword in class syntax, accessed via dict syntax at runtime


ConditionSpec = str | dict[str, Any]


class EffectData(TypedDict, total=False):
    type: str
    npc: str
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
    log_type: str
    quest: str
    stage: int | str
    quest_update: dict[str, Any]
    chapter: str


class AcousticConnectionData(TypedDict, total=False):
    transmission: float
    direction_text: str


class EditorPositionData(TypedDict, total=False):
    x: float
    y: float
    z: int


class RoomData(TypedDict, total=False):
    id: str
    name: str
    desc: str
    img: str
    exits: dict[str, str]
    exit_times: dict[str, int]
    acoustics: dict[str, float | AcousticConnectionData]
    climb_targets: dict[str, str]
    tags: list[str]
    visited: bool
    state: str
    gravity: float
    _editor: EditorPositionData


class ObjectBehaviorData(TypedDict, total=False):
    type: str
    chance: float


class RestSpotData(TypedDict, total=False):
    capacity: int
    owner: str
    quality: float
    posture: str


class ObjectData(TypedDict, total=False):
    id: str
    name: str
    desc: str
    aliases: list[str]
    location: str
    type: str
    state: str
    weight: float
    temp: float
    matter: str
    level: int
    climbable: bool
    target_elevation: int
    destination: str
    is_open: bool
    is_locked: bool
    key_id: str
    access: list[str]
    linked_exit: str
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
    is_scale: bool
    is_resource: bool
    resource_id: str
    count: int
    behavior: ObjectBehaviorData
    locked_msg: str
    jammed: bool
    weight_hint: str
    floating: bool
    break_drops: list[str]
    break_noise: float
    rest_spot: RestSpotData
    _orig_desc: str


class DialogueOptionData(TypedDict, total=False):
    label: str
    text: str
    condition: ConditionSpec
    effect: EffectData | list[EffectData]
    effects: EffectData | list[EffectData]
    hidden: bool
    keywords: list[str]


DialogueEntry = str | DialogueOptionData


class NPCStateDefinition(TypedDict, total=False):
    behavior: dict[str, Any]
    visuals: dict[str, Any]
    dialogue: dict[str, DialogueEntry]


class NPCMemoryData(TypedDict, total=False):
    last_noise_loc: str | None
    last_seen_player: dict[str, Any] | None


class NPCCustomOrderData(TypedDict, total=False):
    aliases: list[str]
    condition: ConditionSpec
    message: str
    refuse_msg: str
    time_cost: int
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
    custom_orders: dict[str, NPCCustomOrderData]


class NPCActiveOrderData(TypedDict, total=False):
    type: str
    target: str | None


class NPCScheduleEntryData(TypedDict, total=False):
    id: str
    start_time: int | str
    end_time: int | str
    condition: ConditionSpec
    rooms: dict[str, float]
    target: str
    spot: str
    activity: str
    days: list[int]
    roll_once: bool
    stay_minutes: int
    mandatory: bool
    priority: float


class NPCOverrideData(TypedDict, total=False):
    id: str
    condition: ConditionSpec
    target: str
    priority: float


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
    remote_comms: bool
    closes_doors: bool
    rank: str
    answers_to: list[str]
    shift: str
    hurry_speed: float
    img: str
    dialogue: dict[str, dict[str, DialogueEntry]]
    orders: NPCOrderConfigData
    active_order: NPCActiveOrderData | None
    routine: str
    home: dict[str, str]
    schedule: list[NPCScheduleEntryData]
    overrides: list[NPCOverrideData]
    current_activity: str | None
    resting_in: str | None
    schedule_state: dict[str, Any]
    stay_until: int
    _pending_stay: int
    _state_managed_keys: list[str]
    _state_base_values: dict[str, Any]
    _state_missing_keys: list[str]


EntityData = ObjectData | NPCData | dict[str, Any]


class EventData(TypedDict, total=False):
    id: str
    trigger: str
    trigger_time: int
    at: str
    shift: str
    npc: str
    kind: str
    appointment_id: str
    phase: str
    repeat: bool | str
    interrupt: str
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


class RecipeData(TypedDict, total=False):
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
    effect: EffectData | list[EffectData]
    effects: EffectData | list[EffectData]


class LogEntry(TypedDict):
    type: str
    text: str
    turn: int


class GameSnapshot(TypedDict, total=False):
    time: int
    clock: dict[str, Any]
    stability: float
    game_over: bool
    pending_chapter_load: str | None
    location: str
    room_name: str
    room_img: str
    dialogue_active: bool
    dialogue_header: str
    dialogue_img: str
    logs: list[LogEntry]
    elevation: int
    present_npcs: list[str]
    present_npc_imgs: list[str]
    exits: list[str]
    active_quest_info: str | None
    minimap_enabled: bool
    minimap_position: str
    minimap_data: dict[str, Any]


class MinimapConfigData(TypedDict, total=False):
    enabled: bool
    position: str


class ClockShiftData(TypedDict, total=False):
    id: str
    name: str
    start: str
    end: str


class ClockPhaseData(TypedDict, total=False):
    id: str
    name: str
    start: str
    end: str


class ClockConfigData(TypedDict, total=False):
    start: str | int
    calendar: str
    shifts: list[ClockShiftData]
    phases: list[ClockPhaseData]


class PlayerConfigData(TypedDict, total=False):
    rank: str
    shift: str


class VocabularyData(TypedDict, total=False):
    verbs: dict[str, list[str]]
    directions: dict[str, list[str]]
    skip_words: list[str]


class AppointmentOnLateData(TypedDict, total=False):
    policy: str
    event: str


class AppointmentData(TypedDict, total=False):
    id: str
    at: str
    until: str
    duration: int
    room: str
    npcs: list[str]
    activity: str
    authority: str
    locked: bool
    buffer: int
    condition: ConditionSpec
    on_late: AppointmentOnLateData


class ModuleConfigData(TypedDict, total=False):
    id: str
    title: str
    description: str
    start_chapter: str
    chapters: list[str]
    theme: str | dict[str, Any]
    common_module: str | None
    asset_dir: str | None
    minimap: bool | MinimapConfigData
    clock: ClockConfigData
    time_costs: dict[str, int]
    player: PlayerConfigData
    ranks: dict[str, int]
    appointments: list[AppointmentData]


class GameConfigData(TypedDict, total=False):
    meta: dict[str, Any]
    settings: dict[str, Any]
    theme: str | dict[str, Any]
    common_module: str | None
    asset_dir: str | None
    module_id: str | None
    minimap: bool | MinimapConfigData
    clock: ClockConfigData
    time_costs: dict[str, int]
    player: PlayerConfigData
    ranks: dict[str, int]
    appointments: list[AppointmentData]
    routines: dict[str, list[NPCScheduleEntryData]]
    activities: dict[str, dict[str, Any]]
    ranks: dict[str, int]
    appointments: list[AppointmentData]
    vocabulary: VocabularyData
    rooms: dict[str, RoomData]
    objects: dict[str, ObjectData]
    npcs: list[NPCData]
    combinations: list[RecipeData]
    narrative_matrix: list[EventData]
    matrix: list[EventData]
    events: list[EventData]
    quests: dict[str, QuestDefinitionData]
    links: list[dict[str, str]]
    language: str
    use_llm_dialogue: bool
    llm_url: str | None
    llm_model: str | None
    llm_api_key: str | None
    llm_fallback_url: str | None
    llm_fallback_model: str | None
    llm_fallback_api_key: str | None
    llm_providers: list[dict[str, Any]] | None


SUPPORTED_TRIGGERS: set[str] = {
    "time",
    "clock",
    "shift_change",
    "encounter",
    "appointment",
    "location",
    "condition",
    "complex",
    "manual",
}
SUPPORTED_CONDITIONS: set[str] = {
    "knowledge",
    "location",
    "item_location",
    "object_state",
    "scale_weight",
    "npc_state",
    "npc_location",
    "npc_order",
    "npc_saw_player",
    "player_saw_npc",
    "npc_activity",
    "player_rank",
    "quest_state",
    "stability",
    "gravity",
    "event_triggered",
    "inventory",
    "time_between",
    "day",
    "shift",
    "player_on_shift",
    "all",
    "any",
    "complex",
}
VALID_SCALE_WEIGHT_OPS: set[str] = {"==", ">=", "<=", ">", "<"}
SUPPORTED_EFFECTS: set[str] = {
    "move_npc",
    "teleport_npc",
    "move_player",
    "teleport_player",
    "set_state",
    "set_npc_state",
    "learn",
    "spawn_item",
    "receive_item",
    "update_object",
    "damage_stability",
    "set_gravity",
    "set_player_rank",
    "game_over",
    "trigger_event",
    "message",
    "quest_start",
    "quest_update",
    "quest_complete",
    "quest_fail",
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


def _is_valid_schedule_time_str(val: str) -> bool:
    text = val.strip()
    if text.lower().startswith(("shift_start", "shift_end")):
        rest = text[len("shift_start") :] if text.lower().startswith("shift_start") else text[len("shift_end") :]
        rest = rest.strip()
        if not rest:
            return True
        if rest[0] not in {"+", "-"}:
            return False
        try:
            parse_hhmm(rest[1:].strip(), allow_24=True)
            return True
        except ValueError:
            return False
    try:
        parse_hhmm(text, allow_24=True)
        return True
    except ValueError:
        return False


def _validate_schedule_entries(
    schedule: Any,
    room_ids: set[str],
    cond_refs: dict[str, Any],
    context_prefix: str,
    *,
    home: dict[str, str] | None = None,
    allow_placeholders: bool = False,
) -> None:
    _require(
        isinstance(schedule, list),
        f"{context_prefix}: schedule muss eine Liste sein.",
    )
    object_ids = cond_refs.get("object_ids", set())
    for idx, entry in enumerate(schedule):
        ctx = f"{context_prefix}[{idx}]"
        _require(isinstance(entry, dict), f"{ctx}: Eintrag muss ein Dict sein.")
        rooms = entry.get("rooms")
        target = entry.get("target")
        spot = entry.get("spot")
        activity = entry.get("activity")
        _require(
            rooms is not None or target is not None or spot is not None or activity == "search",
            f"{ctx}: Eintrag benötigt 'rooms', 'target' oder 'spot'.",
        )

        def _check_room_ref(ref: str, label: str) -> None:
            if ref.startswith("@"):
                key = ref[1:]
                _require(bool(key), f"{ctx}: Leerer Platzhalter '@' in '{label}'.")
                if home is not None:
                    _require(
                        key in home and home[key] in room_ids,
                        f"{ctx}: Platzhalter '{ref}' in '{label}' fehlt in npc['home'] oder zeigt auf keinen Raum.",
                    )
                elif not allow_placeholders:
                    _require(False, f"{ctx}: Platzhalter '{ref}' in '{label}' ohne npc['home'].")
            else:
                _require(
                    ref in room_ids,
                    f"{ctx}: Unbekannter Zielraum '{ref}' in '{label}'.",
                )

        if rooms is not None:
            _require(
                isinstance(rooms, dict) and bool(rooms),
                f"{ctx}: 'rooms' muss ein nicht-leeres Dict sein.",
            )
            for room_key, weight in rooms.items():
                _require(isinstance(room_key, str), f"{ctx}: Raum-Schlüssel muss ein String sein.")
                _check_room_ref(room_key, "rooms")
                _require(
                    isinstance(weight, (int, float))
                    and not isinstance(weight, bool)
                    and weight > 0,
                    f"{ctx}: Gewicht für Raum '{room_key}' muss eine Zahl > 0 sein.",
                )
        if target is not None:
            _require(isinstance(target, str) and bool(target), f"{ctx}: 'target' muss String sein.")
            _check_room_ref(target, "target")
        if spot is not None:
            _require(isinstance(spot, str) and bool(spot), f"{ctx}: 'spot' muss String sein.")
            if spot.startswith("@"):
                key = spot[1:]
                _require(bool(key), f"{ctx}: Leerer Platzhalter '@' in 'spot'.")
                if home is not None:
                    _require(
                        key in home and home[key] in object_ids,
                        f"{ctx}: Platzhalter '{spot}' in 'spot' fehlt in npc['home'] oder zeigt auf kein Objekt.",
                    )
                elif not allow_placeholders:
                    _require(False, f"{ctx}: Platzhalter '{spot}' in 'spot' ohne npc['home'].")
            else:
                _require(
                    spot in object_ids,
                    f"{ctx}: Unbekannter Schlaf-/Ruheplatz '{spot}' in 'spot'.",
                )

        start_t = entry.get("start_time")
        end_t = entry.get("end_time")
        if "start_time" in entry:
            if isinstance(start_t, str):
                _require(
                    _is_valid_schedule_time_str(start_t),
                    f"{ctx}: Ungültige 'start_time' ('{start_t}').",
                )
            else:
                _require(
                    isinstance(start_t, int) and not isinstance(start_t, bool) and start_t >= 0,
                    f"{ctx}: 'start_time' muss eine Ganzzahl >= 0 oder Zeitstring sein.",
                )
        if "end_time" in entry:
            if isinstance(end_t, str):
                _require(
                    _is_valid_schedule_time_str(end_t),
                    f"{ctx}: Ungültige 'end_time' ('{end_t}').",
                )
            else:
                _require(
                    isinstance(end_t, int) and not isinstance(end_t, bool) and end_t >= 0,
                    f"{ctx}: 'end_time' muss eine Ganzzahl >= 0 oder Zeitstring sein.",
                )
        if "start_time" in entry and "end_time" in entry:
            if isinstance(start_t, int) and isinstance(end_t, int):
                _require(
                    end_t > start_t,
                    f"{ctx}: 'end_time' muss größer als 'start_time' sein.",
                )
            elif type(start_t) is not type(end_t):
                _require(False, f"{ctx}: 'start_time' und 'end_time' müssen denselben Typ (int oder str) haben.")
        if "days" in entry:
            days = entry["days"]
            _require(
                isinstance(days, list)
                and bool(days)
                and all(isinstance(d, int) and not isinstance(d, bool) and d >= 1 for d in days),
                f"{ctx}: 'days' muss eine Liste von Ganzzahlen >= 1 sein.",
            )
        if "roll_once" in entry:
            _require(
                isinstance(entry["roll_once"], bool),
                f"{ctx}: 'roll_once' muss ein Boolean sein.",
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


def _validate_npc_autonomy(
    npc_id: str,
    container: dict[str, Any],
    room_ids: set[str],
    cond_refs: dict[str, Any],
    context_prefix: str,
) -> None:
    if "schedule" in container:
        home = container.get("home")
        _validate_schedule_entries(
            container["schedule"],
            room_ids,
            cond_refs,
            f"{context_prefix}.schedule",
            home=home if isinstance(home, dict) else None,
            allow_placeholders=isinstance(home, dict),
        )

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
        _require(
            condition.get("item") in (object_ids | npc_ids),
            f"{context}: Bedingung 'object_state' verweist auf unbekanntes Ziel '{condition.get('item')}'.",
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
                condition.get("room") in valid_locations,
                f"{context}: Bedingung 'gravity' verweist auf unbekannten Raum '{condition.get('room')}'.",
            )
    elif condition_type == "time_between":
        start_spec = condition.get("from", condition.get("start"))
        end_spec = condition.get("to", condition.get("end"))
        _require(
            start_spec is not None and end_spec is not None,
            f"{context}: Bedingung 'time_between' benötigt 'from' und 'to'.",
        )
        for label, raw_spec in (("from", start_spec), ("to", end_spec)):
            if isinstance(raw_spec, int) and not isinstance(raw_spec, bool):
                _require(raw_spec >= 0, f"{context}: 'time_between.{label}' muss >= 0 sein.")
            elif isinstance(raw_spec, str):
                try:
                    parse_hhmm(raw_spec, allow_24=True)
                except ValueError as exc:
                    raise ConfigurationError(
                        f"{context}: Ungültige Zeit in 'time_between.{label}': {exc}"
                    ) from exc
            else:
                raise ConfigurationError(
                    f"{context}: 'time_between.{label}' muss HH:MM oder int sein."
                )
    elif condition_type == "day":
        val = condition.get("value")
        _require(
            isinstance(val, int) and not isinstance(val, bool) and val >= 1,
            f"{context}: Bedingung 'day' benötigt eine Ganzzahl 'value' >= 1.",
        )
        if "op" in condition:
            _require(
                condition.get("op") in {"<", "<=", ">", ">=", "==", "!="},
                f"{context}: Bedingung 'day' hat ungültigen Operator '{condition.get('op')}'.",
            )
    elif condition_type == "shift":
        val = condition.get("value")
        shift_ids = refs.get("shift_ids", set())
        if isinstance(val, list):
            _require(
                bool(val) and all(isinstance(s, str) and bool(s) for s in val),
                f"{context}: Bedingung 'shift' benötigt nicht-leere String-Liste.",
            )
            if shift_ids:
                for s in val:
                    _require(
                        s in shift_ids,
                        f"{context}: Bedingung 'shift' verweist auf unbekannte Schicht '{s}'.",
                    )
        else:
            _require(
                isinstance(val, str) and bool(val),
                f"{context}: Bedingung 'shift' benötigt einen Schicht-Namen in 'value'.",
            )
            if shift_ids:
                _require(
                    val in shift_ids,
                    f"{context}: Bedingung 'shift' verweist auf unbekannte Schicht '{val}'.",
                )
    elif condition_type in {"npc_saw_player", "player_saw_npc", "npc_activity"}:
        npc_ref = condition.get("npc")
        _require(
            isinstance(npc_ref, str) and npc_ref in npc_ids,
            f"{context}: Bedingung '{condition_type}' verweist auf unbekannten NPC '{npc_ref}'.",
        )
        if condition_type != "npc_activity" and "within_minutes" in condition:
            within = condition.get("within_minutes")
            _require(
                isinstance(within, int) and not isinstance(within, bool) and within >= 0,
                f"{context}: '{condition_type}.within_minutes' muss eine Ganzzahl >= 0 sein.",
            )
    elif condition_type == "player_rank":
        _require("value" in condition, f"{context}: Bedingung 'player_rank' benötigt 'value'.")
        if "op" in condition:
            _require(
                condition.get("op") in {"<", "<=", ">", ">=", "==", "!="},
                f"{context}: Bedingung 'player_rank' hat ungültigen Operator '{condition.get('op')}'.",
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
    if effect_type == "set_gravity":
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


def validate_game_config(config: dict[str, Any]) -> dict[str, Any]:
    """Validate and return a normalized runtime configuration."""

    _require(isinstance(config, dict), "Konfiguration muss ein Dict sein.")
    rooms = config.get("rooms")
    objects = config.get("objects")
    npcs = config.get("npcs")
    _require(isinstance(rooms, dict) and rooms, "Kapitel benötigt mindestens einen Raum.")
    _require(isinstance(objects, dict), "'objects' muss ein Dict sein.")
    _require(isinstance(npcs, list), "'npcs' muss eine Liste sein.")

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
        for direction, target in room.get("exits", {}).items():
            _require(target in room_ids, f"Raum '{room_id}': Exit '{direction}' -> '{target}' fehlt.")
        if "exit_times" in room:
            exit_times = room["exit_times"]
            _require(isinstance(exit_times, dict), f"Raum '{room_id}': 'exit_times' muss Dict sein.")
            for dir_key, minutes in exit_times.items():
                _require(
                    dir_key in room.get("exits", {}),
                    f"Raum '{room_id}': exit_times['{dir_key}'] gehört zu keinem Exit.",
                )
                _require(
                    isinstance(minutes, int) and not isinstance(minutes, bool) and minutes >= 1,
                    f"Raum '{room_id}': exit_times['{dir_key}'] muss eine Ganzzahl >= 1 sein.",
                )
        acoustics = room.get("acoustics")
        if acoustics is not None:
            _require(isinstance(acoustics, dict), f"Raum '{room_id}': acoustics muss Dict sein.")
            for target_room in acoustics:
                _require(
                    target_room in room_ids,
                    f"Raum '{room_id}': Akustik-Ziel '{target_room}' fehlt.",
                )

    object_ids = set(objects)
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
        if "access" in obj:
            acc = obj["access"]
            _require(
                isinstance(acc, list) and all(isinstance(a, str) and bool(a) for a in acc),
                f"Objekt '{object_id}': 'access' muss eine Liste von Strings sein.",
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
        if "rest_spot" in obj:
            rest = obj["rest_spot"]
            _require(isinstance(rest, dict), f"Objekt '{object_id}': rest_spot muss ein Dict sein.")
            if "capacity" in rest:
                cap = rest["capacity"]
                _require(
                    isinstance(cap, int) and not isinstance(cap, bool) and cap >= 1,
                    f"Objekt '{object_id}': rest_spot.capacity muss >= 1 sein.",
                )
            if "quality" in rest:
                qual = rest["quality"]
                _require(
                    isinstance(qual, (int, float)) and not isinstance(qual, bool) and qual > 0,
                    f"Objekt '{object_id}': rest_spot.quality muss > 0 sein.",
                )
            if "owner" in rest and rest["owner"] is not None:
                _require(
                    isinstance(rest["owner"], str) and rest["owner"] in npc_ids,
                    f"Objekt '{object_id}': rest_spot.owner '{rest['owner']}' fehlt.",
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
        if "closes_doors" in npc:
            _require(
                isinstance(npc["closes_doors"], bool),
                f"NPC '{npc['id']}': 'closes_doors' muss ein Boolean sein.",
            )
        if "home" in npc:
            home = npc["home"]
            _require(isinstance(home, dict), f"NPC '{npc['id']}': 'home' muss ein Dict sein.")
            for hkey, hval in home.items():
                _require(
                    isinstance(hkey, str) and isinstance(hval, str) and hval in (room_ids | object_ids),
                    f"NPC '{npc['id']}': home['{hkey}'] = '{hval}' verweist auf unbekannten Raum/Objekt.",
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

    shift_ids: set[str] = set()
    raw_clock = config.get("clock")
    if raw_clock is not None:
        _require(isinstance(raw_clock, dict), "'clock' muss ein Dict sein.")
        cal = raw_clock.get("calendar", "solar")
        _require(
            cal in {"solar", "shifts"},
            f"'clock.calendar' muss 'solar' oder 'shifts' sein (erhalten: '{cal}').",
        )
        if "start" in raw_clock and raw_clock["start"] is not None:
            start_spec = raw_clock["start"]
            if not (isinstance(start_spec, str) and start_spec.strip().lower() == "continue"):
                try:
                    parse_absolute_time(start_spec)
                except ValueError as exc:
                    raise ConfigurationError(f"'clock.start' ungültig: {exc}") from exc
        if "shifts" in raw_clock:
            raw_shifts = raw_clock["shifts"]
            _require(isinstance(raw_shifts, list), "'clock.shifts' muss eine Liste sein.")
            for idx, entry in enumerate(raw_shifts):
                ctx = f"clock.shifts[{idx}]"
                _require(isinstance(entry, dict), f"{ctx}: Eintrag muss ein Dict sein.")
                sid = entry.get("id")
                _require(isinstance(sid, str) and bool(sid), f"{ctx}: Ungültige Schicht-ID.")
                _require(sid not in shift_ids, f"{ctx}: Doppelte Schicht-ID '{sid}'.")
                shift_ids.add(sid)
                try:
                    parse_hhmm(str(entry.get("start", "")), allow_24=False)
                    parse_hhmm(str(entry.get("end", "")), allow_24=True)
                except ValueError as exc:
                    raise ConfigurationError(f"{ctx}: Ungültige Zeitspanne: {exc}") from exc
        if "phases" in raw_clock:
            raw_phases = raw_clock["phases"]
            _require(isinstance(raw_phases, list), "'clock.phases' muss eine Liste sein.")
            phase_ids: set[str] = set()
            for idx, entry in enumerate(raw_phases):
                ctx = f"clock.phases[{idx}]"
                _require(isinstance(entry, dict), f"{ctx}: Eintrag muss ein Dict sein.")
                pid = entry.get("id")
                _require(isinstance(pid, str) and bool(pid), f"{ctx}: Ungültige Phasen-ID.")
                _require(pid not in phase_ids, f"{ctx}: Doppelte Phasen-ID '{pid}'.")
                phase_ids.add(pid)
                try:
                    parse_hhmm(str(entry.get("start", "")), allow_24=False)
                    parse_hhmm(str(entry.get("end", "")), allow_24=True)
                except ValueError as exc:
                    raise ConfigurationError(f"{ctx}: Ungültige Zeitspanne: {exc}") from exc

    raw_time_costs = config.get("time_costs")
    if raw_time_costs is not None:
        _require(isinstance(raw_time_costs, dict), "'time_costs' muss ein Dict sein.")
        for key, val in raw_time_costs.items():
            _require(
                isinstance(key, str)
                and isinstance(val, int)
                and not isinstance(val, bool)
                and val >= 0,
                f"'time_costs.{key}' muss eine Ganzzahl >= 0 sein.",
            )

    raw_ranks = config.get("ranks")
    rank_ids: set[str] = set()
    if raw_ranks is not None:
        _require(isinstance(raw_ranks, dict), "'ranks' muss ein Dict sein.")
        for rname, rlevel in raw_ranks.items():
            _require(
                isinstance(rname, str)
                and bool(rname)
                and isinstance(rlevel, int)
                and not isinstance(rlevel, bool),
                f"'ranks.{rname}' muss eine Ganzzahl sein.",
            )
            rank_ids.add(rname)

    raw_player = config.get("player")
    if raw_player is not None:
        _require(isinstance(raw_player, dict), "'player' muss ein Dict sein.")
        if "shift" in raw_player and raw_player["shift"] is not None:
            p_shift = raw_player["shift"]
            _require(isinstance(p_shift, str) and bool(p_shift), "'player.shift' muss ein String sein.")
            if shift_ids:
                _require(
                    p_shift in shift_ids,
                    f"'player.shift' verweist auf unbekannte Schicht '{p_shift}'.",
                )
        if "rank" in raw_player and raw_player["rank"] is not None:
            p_rank = raw_player["rank"]
            _require(isinstance(p_rank, str) and bool(p_rank), "'player.rank' muss ein String sein.")
            if rank_ids:
                _require(
                    p_rank in rank_ids,
                    f"'player.rank' verweist auf unbekannten Rang '{p_rank}'.",
                )

    raw_appointments = config.get("appointments", [])
    _require(isinstance(raw_appointments, list), "'appointments' muss eine Liste sein.")
    appointment_ids = _unique_ids(raw_appointments, "Termin") if raw_appointments else set()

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
        "shift_ids": shift_ids,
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
        if "interrupt" in event:
            _require(
                event["interrupt"] in {"always", "if_perceived", "never"},
                f"Event '{event_id}': Ungültiges interrupt '{event['interrupt']}'.",
            )
        if trigger == "clock":
            at_spec = event.get("at")
            _require(
                isinstance(at_spec, str) and bool(at_spec.strip()),
                f"Event '{event_id}': Trigger 'clock' benötigt 'at'.",
            )
            try:
                parse_absolute_time(at_spec)
            except ValueError as exc:
                raise ConfigurationError(
                    f"Event '{event_id}': Ungültiges 'at' ('{at_spec}'): {exc}"
                ) from exc
            if "repeat" in event:
                rep = event["repeat"]
                _require(
                    isinstance(rep, bool) or rep == "daily",
                    f"Event '{event_id}': 'repeat' muss bool oder 'daily' sein.",
                )
        if trigger == "shift_change":
            if "shift" in event and event["shift"] is not None:
                s_ref = event["shift"]
                _require(
                    isinstance(s_ref, str) and bool(s_ref),
                    f"Event '{event_id}': 'shift' muss ein String sein.",
                )
                if shift_ids:
                    _require(
                        s_ref in shift_ids,
                        f"Event '{event_id}': Unbekannte Schicht '{s_ref}'.",
                    )
        if trigger == "appointment":
            appt_ref = event.get("appointment_id") or event.get("appointment")
            _require(
                isinstance(appt_ref, str) and appt_ref in appointment_ids,
                f"Event '{event_id}': Unbekannter Termin '{appt_ref}' in appointment.",
            )
            if "phase" in event:
                _require(
                    event["phase"] in {"start", "all_present", "end", "missed"},
                    f"Event '{event_id}': Ungültige appointment-phase '{event['phase']}'.",
                )
        if trigger == "encounter":
            if "npc" in event and event["npc"] is not None:
                _require(
                    event["npc"] in npc_ids,
                    f"Event '{event_id}': Unbekannter NPC '{event['npc']}' in encounter.",
                )
            if "kind" in event:
                _require(
                    event["kind"] in {"any", "cross", "follow", "same_room"},
                    f"Event '{event_id}': Ungültiges encounter-kind '{event['kind']}'.",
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

    for appt in raw_appointments:
        appt_id = appt["id"]
        ctx = f"Termin '{appt_id}'"
        _require("at" in appt, f"{ctx}: benötigt 'at'.")
        try:
            parse_absolute_time(appt["at"])
        except ValueError as exc:
            raise ConfigurationError(f"{ctx}: Ungültiges 'at' ('{appt.get('at')}'): {exc}") from exc
        if "until" in appt and appt["until"] is not None:
            try:
                parse_absolute_time(appt["until"])
            except ValueError as exc:
                raise ConfigurationError(f"{ctx}: Ungültiges 'until' ('{appt.get('until')}'): {exc}") from exc
        _require(appt.get("room") in room_ids, f"{ctx}: Zielraum '{appt.get('room')}' fehlt.")
        appt_npcs = appt.get("npcs")
        _require(
            isinstance(appt_npcs, list) and bool(appt_npcs) and all(n in npc_ids for n in appt_npcs),
            f"{ctx}: 'npcs' muss eine nicht-leere Liste gültiger NPC-IDs sein.",
        )
        if "authority" in appt and appt["authority"] is not None and rank_ids:
            _require(
                appt["authority"] in rank_ids,
                f"{ctx}: Unbekannte authority '{appt['authority']}'.",
            )
        if "condition" in appt:
            _validate_condition(appt["condition"], ctx, refs=cond_refs)
        if "on_late" in appt:
            on_late = appt["on_late"]
            _require(isinstance(on_late, dict), f"{ctx}: 'on_late' muss ein Dict sein.")
            if "policy" in on_late:
                _require(
                    on_late["policy"] in {"reroute_then_event", "wait", "event"},
                    f"{ctx}: Ungültige on_late-Policy '{on_late['policy']}'.",
                )
            if "event" in on_late and on_late["event"] is not None:
                _require(
                    on_late["event"] in event_ids,
                    f"{ctx}: on_late.event '{on_late['event']}' fehlt.",
                )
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
            _validate_effect(effect, f"{context} Effekt #{effect_index}")

    meta = config.setdefault("meta", {})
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
        elif effect_type == "learn":
            fact_val = effect.get("fact") or effect.get("value")
            _require(
                isinstance(fact_val, str) and bool(fact_val),
                f"{context}: 'learn' benötigt 'fact' oder 'value'.",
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
            except (TypeError, ValueError):
                raise ConfigurationError(f"{context}: Quest-Stage fehlt.")
            _require(stage in quests[quest_id]["stages"], f"{context}: Quest-Stage {stage} fehlt.")

    def walk_content(node: Any, context: str) -> None:
        if isinstance(node, dict):
            if "condition" in node:
                _validate_condition(node["condition"], context, refs=cond_refs)
            for key in ("effect", "effects"):
                if key in node:
                    effects_to_check = node[key]
                    if not isinstance(effects_to_check, list):
                        effects_to_check = [effects_to_check]
                    for effect_index, effect in enumerate(effects_to_check):
                        _validate_effect(effect, f"{context} Effekt #{effect_index}")
                        validate_effect_references(
                            effect, f"{context} Effekt #{effect_index}", has_context_npc=True
                        )
            for key, value in node.items():
                if key not in {"effect", "effects", "condition"}:
                    walk_content(value, f"{context}.{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk_content(value, f"{context}[{index}]")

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
    raw_routines = config.get("routines")
    if raw_routines is not None:
        _require(isinstance(raw_routines, dict), "'routines' muss ein Dict sein.")
        for rname, rslots in raw_routines.items():
            _validate_schedule_entries(
                rslots,
                room_ids,
                cond_refs,
                f"routines['{rname}']",
                home=None,
                allow_placeholders=True,
            )
    for npc in npcs:
        if "routine" in npc and npc["routine"] is not None:
            rref = npc["routine"]
            _require(
                isinstance(rref, str) and isinstance(raw_routines, dict) and rref in raw_routines,
                f"NPC '{npc['id']}': Unbekannte Routine '{rref}'.",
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
        walk_content(npc.get("dialogue", {}), f"NPC '{npc['id']}'.dialogue")
        walk_content(npc.get("states", {}), f"NPC '{npc['id']}'.states")
        if "orders" in npc:
            orders_cfg = npc["orders"]
            _require(isinstance(orders_cfg, dict), f"NPC '{npc['id']}'.orders muss ein Dict sein.")
            if "allowed" in orders_cfg:
                allowed = orders_cfg["allowed"]
                _require(
                    isinstance(allowed, list) and all(isinstance(a, str) for a in allowed),
                    f"NPC '{npc['id']}'.orders.allowed muss eine Liste von Strings sein.",
                )
            walk_content(orders_cfg, f"NPC '{npc['id']}'.orders")

    return config
