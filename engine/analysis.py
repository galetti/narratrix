from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING, Any, TypedDict

from engine.constants import ATTR_NAME

if TYPE_CHECKING:
    from engine.game_state import GameState


class RoomSimulationSnapshot(TypedDict):
    npcs: list[str]
    events: list[str]


class TimelineSnapshot(TypedDict):
    time: int
    rooms: dict[str, RoomSimulationSnapshot]


def generate_future_matrix(
    initial_state: GameState,
    minutes_to_simulate: int = 60,
    step_size: int = 5,
) -> list[TimelineSnapshot]:
    """Simulate a cloned state without mutating the live game."""

    if minutes_to_simulate <= 0 or step_size <= 0:
        return []
    simulation = initial_state.clone()
    timeline: list[TimelineSnapshot] = []
    remaining = minutes_to_simulate

    while remaining > 0:
        if simulation.game_over or simulation.pending_chapter_load:
            break
        chunk = min(step_size, remaining)
        remaining -= chunk
        previous_time = simulation.time
        for _ in range(chunk):
            simulation.tick(1)
            if simulation.game_over or simulation.pending_chapter_load:
                break
        snapshot: TimelineSnapshot = {
            "time": simulation.time,
            "rooms": {
                room_id: {"npcs": [], "events": []}
                for room_id in simulation.rooms
            },
        }

        for npc in simulation.npcs:
            location = npc.get("location")
            if location in snapshot["rooms"]:
                snapshot["rooms"][location]["npcs"].append(npc[ATTR_NAME])

        for event in simulation.events.events:
            triggered_at = event.get("last_triggered_at")
            if triggered_at is None or not (previous_time < triggered_at <= simulation.time):
                continue
            origin = event.get("origin_id")
            if origin in snapshot["rooms"]:
                snapshot["rooms"][origin]["events"].append(
                    event.get("title", event["id"])
                )
        timeline.append(snapshot)

    return timeline


def _reachable_stages(
    start_stage: int, transitions: dict[int, list[int]]
) -> set[int]:
    visited: set[int] = {start_stage}
    queue: deque[int] = deque([start_stage])
    while queue:
        current = queue.popleft()
        for nxt in transitions.get(current, []):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return visited


def _can_reach_any(
    start_stage: int, targets: set[int], transitions: dict[int, list[int]]
) -> bool:
    return bool(_reachable_stages(start_stage, transitions) & targets)


def validate_quest_state_graph(config: dict[str, Any]) -> list[str]:
    """Statically analyze quest state-trees, transitions, and condition references.

    Returns a list of human-readable diagnostic issues (empty if clean).
    """
    issues: list[str] = []
    quests: dict[str, dict[str, Any]] = config.get("quests", {})
    reachable_by_quest: dict[str, set[int]] = {}

    for quest_id, quest in quests.items():
        try:
            stages: dict[int, str] = {
                int(k): str(v) for k, v in quest.get("stages", {}).items()
            }
        except (TypeError, ValueError):
            issues.append(f"Quest '{quest_id}': Ungültige Stage-ID in stages.")
            continue
        if not stages:
            issues.append(f"Quest '{quest_id}': Keine Stages definiert.")
            continue

        try:
            start_stage = int(quest.get("start_stage", min(stages)))
        except (TypeError, ValueError):
            issues.append(f"Quest '{quest_id}': Ungültige start_stage.")
            continue
        if start_stage not in stages:
            issues.append(f"Quest '{quest_id}': Start-Stage {start_stage} fehlt.")
            continue

        if "completion_stage" in quest:
            try:
                comp_stage = int(quest["completion_stage"])
                if comp_stage not in stages:
                    issues.append(
                        f"Quest '{quest_id}': completion_stage {comp_stage} fehlt in stages."
                    )
            except (TypeError, ValueError):
                issues.append(f"Quest '{quest_id}': Ungültige completion_stage.")

        raw_transitions = quest.get("transitions")
        if isinstance(raw_transitions, dict):
            try:
                transitions: dict[int, list[int]] = {
                    int(src): [int(dst) for dst in dsts]
                    for src, dsts in raw_transitions.items()
                }
            except (TypeError, ValueError):
                issues.append(f"Quest '{quest_id}': Ungültige Stage-ID in transitions.")
                continue
            for src, dsts in transitions.items():
                if src not in stages:
                    issues.append(
                        f"Quest '{quest_id}': Quell-Stage {src} in transitions fehlt in stages."
                    )
                for dst in dsts:
                    if dst not in stages:
                        issues.append(
                            f"Quest '{quest_id}': Ziel-Stage {dst} in transitions fehlt in stages."
                        )
            reachable = _reachable_stages(start_stage, transitions)
            if "completion_stage" in quest:
                reachable.add(int(quest["completion_stage"]))
            reachable_by_quest[quest_id] = reachable

            unreachable = sorted(set(stages) - reachable)
            if unreachable:
                issues.append(
                    f"Quest '{quest_id}': Nicht erreichbare Stages ab Stage {start_stage}: {unreachable}."
                )

            terminal_stages = {
                stage for stage in reachable if not transitions.get(stage)
            }
            if "completion_stage" in quest:
                terminal_stages.add(int(quest["completion_stage"]))

            for stage in sorted(reachable):
                if not _can_reach_any(stage, terminal_stages, transitions):
                    issues.append(
                        f"Quest '{quest_id}': Stage {stage} liegt in einer Endlosschleife ohne erreichbaren Ausgang."
                    )
        else:
            reachable_by_quest[quest_id] = set(stages)

        for other_id in quest.get("exclusive_with", []):
            if other_id == quest_id:
                issues.append(f"Quest '{quest_id}': Darf nicht mit sich selbst exklusiv sein.")
                continue
            other_quest = quests.get(other_id)
            if not other_quest:
                issues.append(
                    f"Quest '{quest_id}': exclusive_with verweist auf unbekannte Quest '{other_id}'."
                )
            elif quest_id not in other_quest.get("exclusive_with", []):
                issues.append(
                    f"Quest '{quest_id}': Asymmetrische exclusive_with-Beziehung mit '{other_id}'."
                )

    def check_condition(condition: Any, context: str) -> None:
        if not isinstance(condition, dict):
            return
        cond_type = condition.get("type")
        if cond_type in {"all", "any", "complex"}:
            for idx, sub in enumerate(condition.get("conditions", [])):
                check_condition(sub, f"{context}.conditions[{idx}]")
            return
        if cond_type == "quest_state":
            quest_id = condition.get("quest")
            if not isinstance(quest_id, str) or quest_id not in quests:
                issues.append(
                    f"{context}: quest_state verweist auf unbekannte Quest '{quest_id}'."
                )
                return
            quest = quests[quest_id]
            stages = {int(k) for k in quest.get("stages", {})}
            reachable = reachable_by_quest.get(quest_id, stages)
            for key in ("stage", "visited_stage"):
                if key in condition:
                    target_stage = int(condition[key])
                    if target_stage not in stages:
                        issues.append(
                            f"{context}: Quest '{quest_id}' hat keine Stage {target_stage}."
                        )
                    elif target_stage not in reachable:
                        issues.append(
                            f"{context}: Quest '{quest_id}' Stage {target_stage} ist laut transitions unerreichbar."
                        )
            if "outcome" in condition and "outcomes" in quest:
                outcome = condition["outcome"]
                if outcome not in quest["outcomes"]:
                    issues.append(
                        f"{context}: Quest '{quest_id}' definiert kein Outcome '{outcome}'."
                    )

    def walk(node: Any, context: str) -> None:
        if isinstance(node, dict):
            if "condition" in node:
                check_condition(node["condition"], context)
            if "conditions" in node and isinstance(node["conditions"], list):
                for idx, sub in enumerate(node["conditions"]):
                    check_condition(sub, f"{context}.conditions[{idx}]")
            for key, value in node.items():
                if key not in {"condition", "conditions"}:
                    walk(value, f"{context}.{key}")
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                walk(item, f"{context}[{idx}]")

    walk(config.get("events", []), "events")
    walk(config.get("narrative_matrix", []), "narrative_matrix")
    walk(config.get("combinations", []), "combinations")
    walk(config.get("npcs", []), "npcs")

    return issues


def validate_schedules(config: dict[str, Any]) -> list[str]:
    """Check appointments for overlaps/reachability and rest_spots for overbooking."""
    from engine.game_state import GameState

    errors: list[str] = []
    simulation = GameState(config, silent=True)

    # 1. Überlappende Termine pro NPC + Erreichbarkeit im Raumgraphen
    appointments = simulation.schedule.appointments
    windows: list[tuple[dict[str, Any], int, int]] = []
    for appt in appointments:
        start_abs, end_abs = simulation.schedule.get_appointment_window(appt)
        windows.append((appt, start_abs, end_abs))
        target_room = appt.get("room")
        for npc_id in appt.get("npcs", []):
            npc = next((n for n in simulation.npcs if n.get("id") == npc_id), None)
            if npc and npc.get("location") in simulation.rooms and isinstance(target_room, str):
                path = simulation.pathfinder.find_path(
                    npc.get("location"), target_room, respect_blockers=False
                )
                if path is None:
                    errors.append(
                        f"Termin '{appt.get('id')}': Zielraum '{target_room}' ist für NPC '{npc_id}' nicht erreichbar."
                    )

    for i, (appt_a, start_a, end_a) in enumerate(windows):
        npcs_a = set(appt_a.get("npcs", []))
        for appt_b, start_b, end_b in windows[i + 1 :]:
            shared = npcs_a.intersection(appt_b.get("npcs", []))
            if shared and start_a < end_b and start_b < end_a:
                errors.append(
                    f"Termine '{appt_a.get('id')}' und '{appt_b.get('id')}' überlappen sich für {sorted(shared)}."
                )

    # 2. Schlafplatz-Kapazitäten (rest_spot) gegen gleichzeitige Schlaf-Slots prüfen
    spot_sleepers: dict[str, list[str]] = {}
    for npc in simulation.npcs:
        npc_id = str(npc.get("id", ""))
        for entry in simulation.schedule.get_effective_schedule(npc):
            if entry.get("activity") != "sleep":
                continue
            spot_ref = entry.get("spot")
            if not isinstance(spot_ref, str) or not spot_ref:
                continue
            spot_id = simulation.schedule.resolve_home_ref(npc, spot_ref)
            if spot_id in simulation.objects:
                spot_sleepers.setdefault(spot_id, [])
                if npc_id and npc_id not in spot_sleepers[spot_id]:
                    spot_sleepers[spot_id].append(npc_id)

    for spot_id, sleepers in spot_sleepers.items():
        rest_cfg = simulation.objects[spot_id].get("rest_spot")
        if not isinstance(rest_cfg, dict):
            continue
        cap = max(1, int(rest_cfg.get("capacity", 1)))
        if len(sleepers) > cap:
            errors.append(
                f"Schlafplatz '{spot_id}' überbucht: {len(sleepers)} NPCs ({sleepers}) bei Kapazität {cap}."
            )

    return errors


def simulate_timeline(
    config: dict[str, Any],
    *,
    seed: int = 42,
    minutes: int = 1440,
    npc_id: str | None = None,
) -> list[dict[str, Any]]:
    """Simulate `minutes` and record NPC location/activity/resting transitions."""
    from engine.game_state import GameState

    sim = GameState(config, silent=True)
    sim.rng.seed(seed)
    tracked_npcs = [
        n for n in sim.npcs if npc_id is None or n.get("id") == npc_id
    ]
    last_state: dict[str, tuple[Any, Any, Any]] = {}
    timeline: list[dict[str, Any]] = []

    def _record_changes() -> None:
        for npc in tracked_npcs:
            nid = str(npc.get("id", ""))
            cur = (npc.get("location"), npc.get("current_activity"), npc.get("resting_in"))
            if last_state.get(nid) != cur:
                last_state[nid] = cur
                timeline.append(
                    {
                        "time": sim.time,
                        "day": sim.clock.day,
                        "hhmm": sim.clock.hhmm,
                        "npc_id": nid,
                        "location": cur[0],
                        "activity": cur[1],
                        "resting_in": cur[2],
                    }
                )

    _record_changes()
    for _ in range(max(0, int(minutes))):
        sim.tick(1)
        _record_changes()
    return timeline
