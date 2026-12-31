from __future__ import annotations

import hashlib
import math
from collections import deque
from typing import TYPE_CHECKING, Any, TypedDict

from engine.constants import ATTR_NAME, LOC_VOID
from engine.systems.connections import OPPOSITE_DIRECTIONS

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
                    event.get("title") or event.get("id") or "event"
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
                try:
                    reachable.add(int(quest["completion_stage"]))
                except (TypeError, ValueError):
                    pass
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
                try:
                    terminal_stages.add(int(quest["completion_stage"]))
                except (TypeError, ValueError):
                    pass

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
            quest_id = condition.get("quest") or condition.get("id")
            if not isinstance(quest_id, str) or quest_id not in quests:
                issues.append(
                    f"{context}: quest_state verweist auf unbekannte Quest '{quest_id}'."
                )
                return
            quest = quests[quest_id]
            try:
                stages = {int(k) for k in quest.get("stages", {})}
            except (TypeError, ValueError):
                return
            reachable = reachable_by_quest.get(quest_id, stages)
            for key in ("stage", "visited_stage"):
                if key in condition:
                    try:
                        target_stage = int(condition[key])
                    except (TypeError, ValueError):
                        issues.append(
                            f"{context}: Quest '{quest_id}' hat ungültige Stage '{condition[key]}' in '{key}'."
                        )
                        continue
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
    walk(config.get("narrative_trees", {}), "narrative_trees")
    walk(config.get("rooms", {}), "rooms")
    walk(config.get("objects", {}), "objects")
    walk(config.get("clocks", {}), "clocks")
    walk(config.get("passive_effects", []), "passive_effects")

    return issues


def _collect_tree_refs_in_condition(condition: Any) -> set[str]:
    refs: set[str] = set()
    if isinstance(condition, dict):
        if condition.get("type") == "tree_state":
            tid = condition.get("tree") or condition.get("id")
            if isinstance(tid, str) and tid:
                refs.add(tid)
        for sub in condition.get("conditions", []):
            refs.update(_collect_tree_refs_in_condition(sub))
    return refs


def _extract_produced_from_payload(payload: Any) -> tuple[set[str], set[str]]:
    facts: set[str] = set()
    items: set[str] = set()
    if not isinstance(payload, dict):
        return facts, items
    effects = payload.get("effects", payload.get("effect", []))
    if not isinstance(effects, list):
        effects = [effects]
    for eff in effects:
        if not isinstance(eff, dict):
            continue
        etype = eff.get("type")
        if etype == "learn":
            val = eff.get("fact") or eff.get("value")
            if isinstance(val, str) and val:
                facts.add(val)
        elif etype in {"spawn_item", "receive_item"}:
            item_id = eff.get("item") or eff.get("item_id")
            if isinstance(item_id, str) and item_id:
                items.add(item_id)
    return facts, items


def _extract_required_positive(condition: Any) -> tuple[set[str], set[str]]:
    facts: set[str] = set()
    items: set[str] = set()
    if not isinstance(condition, dict) or condition.get("not"):
        return facts, items
    ctype = condition.get("type")
    if ctype == "knowledge":
        val = condition.get("value")
        if isinstance(val, str) and val:
            facts.add(val)
    elif ctype == "inventory":
        val = condition.get("item") or condition.get("value")
        if isinstance(val, str) and val:
            items.add(val)
    elif ctype in {"all", "complex"}:
        if ctype == "complex" and str(condition.get("operator", "AND")).upper() != "AND":
            return facts, items
        for sub in condition.get("conditions", []):
            sf, si = _extract_required_positive(sub)
            facts.update(sf)
            items.update(si)
    return facts, items


def _collect_external_producers(config: dict[str, Any], skip_tree_id: str) -> tuple[set[str], set[str]]:
    ext_facts: set[str] = set()
    ext_items: set[str] = set()

    def walk_payloads(node: Any) -> None:
        if isinstance(node, dict):
            f, i = _extract_produced_from_payload(node)
            ext_facts.update(f)
            ext_items.update(i)
            for val in node.values():
                walk_payloads(val)
        elif isinstance(node, list):
            for item in node:
                walk_payloads(item)

    for obj_id, obj in config.get("objects", {}).items():
        if isinstance(obj, dict) and obj.get("location") not in {None, "", LOC_VOID}:
            ext_items.add(obj_id)

    for recipe in config.get("combinations", []):
        if isinstance(recipe, dict):
            res_id = recipe.get("result") or recipe.get("spawn_item")
            if isinstance(res_id, str) and res_id:
                ext_items.add(res_id)

    for section in ("events", "narrative_matrix", "combinations", "npcs", "rooms", "objects", "clocks", "passive_effects"):
        walk_payloads(config.get(section, []))
    for tid, tdef in config.get("narrative_trees", {}).items():
        if tid != skip_tree_id:
            walk_payloads(tdef)
    return ext_facts, ext_items


def validate_narrative_trees(config: dict[str, Any]) -> list[str]:
    """Statically analyze narrative_trees for reachability, dead-ends, cycles, and exclusivity deadlocks."""
    issues: list[str] = []
    trees: dict[str, dict[str, Any]] = config.get("narrative_trees", {})
    if not isinstance(trees, dict):
        return ["'narrative_trees' muss ein Dict sein."]

    all_nodes_by_tree: dict[str, set[str]] = {}
    all_branches_by_tree: dict[str, set[str]] = {}
    all_outcomes_by_tree: dict[str, set[str]] = {}
    dep_graph: dict[str, set[str]] = {tid: set() for tid in trees}

    for tree_id, tree_def in trees.items():
        nodes = tree_def.get("nodes", {})
        if not isinstance(nodes, dict) or not nodes:
            issues.append(f"Ereignisbaum '{tree_id}': Keine Knoten definiert.")
            continue
        all_nodes_by_tree[tree_id] = set(nodes)
        branch_ids: set[str] = set()
        outcomes: set[str] = set()

        start_node = tree_def.get("start_node")
        if start_node not in nodes:
            issues.append(f"Ereignisbaum '{tree_id}': Startknoten '{start_node}' fehlt.")
            continue

        # 1. Reachability BFS & Dead-End Check
        visited: set[str] = {start_node}
        queue: deque[str] = deque([start_node])
        while queue:
            curr = queue.popleft()
            node_def = nodes[curr]
            branches = node_def.get("branches", [])
            if not node_def.get("terminal") and not branches:
                issues.append(
                    f"Ereignisbaum '{tree_id}': Nicht-terminaler Knoten '{curr}' ist eine Sackgasse (keine branches)."
                )
            for branch in branches:
                target = branch.get("to")
                if target in nodes and target not in visited:
                    visited.add(target)
                    queue.append(target)

        unreachable = sorted(set(nodes) - visited)
        if unreachable:
            issues.append(
                f"Ereignisbaum '{tree_id}': Unerreichbare Knoten ab '{start_node}': {unreachable}."
            )

        tree_transitions = {
            nid: [
                str(b.get("to"))
                for b in nodes[nid].get("branches", [])
                if b.get("to") in nodes
            ]
            for nid in visited
        }
        terminal_nodes = {nid for nid in visited if nodes[nid].get("terminal")}
        if terminal_nodes:
            for nid in sorted(visited):
                if not _can_reach_any(nid, terminal_nodes, tree_transitions):
                    issues.append(
                        f"Ereignisbaum '{tree_id}': Knoten '{nid}' führt in eine Endlosschleife ohne terminalen Ausgang."
                    )

        for node_def in nodes.values():
            if isinstance(node_def.get("outcome"), str):
                outcomes.add(node_def["outcome"])
            for branch in node_def.get("branches", []):
                bid = branch.get("id")
                if isinstance(bid, str) and bid:
                    branch_ids.add(bid)
                for ref_tid in _collect_tree_refs_in_condition(branch.get("condition")):
                    if ref_tid in trees and ref_tid != tree_id:
                        dep_graph[tree_id].add(ref_tid)

        for dep in tree_def.get("depends_on", []):
            if dep in trees and dep != tree_id:
                dep_graph[tree_id].add(dep)

        all_branches_by_tree[tree_id] = branch_ids
        all_outcomes_by_tree[tree_id] = outcomes

        # 2. Producer <-> Consumer Exclusivity Check within this tree
        ext_facts, ext_items = _collect_external_producers(config, tree_id)
        tree_facts: set[str] = set()
        tree_items: set[str] = set()
        for ndef in nodes.values():
            f, i = _extract_produced_from_payload(ndef.get("on_enter"))
            tree_facts.update(f)
            tree_items.update(i)
            for br in ndef.get("branches", []):
                bf, bi = _extract_produced_from_payload(br)
                tree_facts.update(bf)
                tree_items.update(bi)

        # Compute facts/items producible along at least one path from start_node to each node
        reach_facts: dict[str, set[str]] = {nid: set() for nid in nodes}
        reach_items: dict[str, set[str]] = {nid: set() for nid in nodes}
        sf, si = _extract_produced_from_payload(nodes[start_node].get("on_enter"))
        reach_facts[start_node].update(sf)
        reach_items[start_node].update(si)

        changed = True
        while changed:
            changed = False
            for nid, ndef in nodes.items():
                if nid not in visited:
                    continue
                for br in ndef.get("branches", []):
                    target = br.get("to")
                    if target not in nodes:
                        continue
                    bf, bi = _extract_produced_from_payload(br)
                    tf, ti = _extract_produced_from_payload(nodes[target].get("on_enter"))
                    new_f = reach_facts[nid] | bf | tf
                    new_i = reach_items[nid] | bi | ti
                    if not new_f.issubset(reach_facts[target]) or not new_i.issubset(reach_items[target]):
                        reach_facts[target].update(new_f)
                        reach_items[target].update(new_i)
                        changed = True

        for nid in visited:
            for b_idx, br in enumerate(nodes[nid].get("branches", [])):
                req_f, req_i = _extract_required_positive(br.get("condition"))
                avail_f = ext_facts | reach_facts[nid]
                avail_i = ext_items | reach_items[nid]
                for fact in sorted(req_f):
                    if fact in tree_facts and fact not in avail_f:
                        issues.append(
                            f"Ereignisbaum '{tree_id}' Knoten '{nid}' Branch '{br.get('id', b_idx)}': "
                            f"Benötigtes Wissen '{fact}' wird nur in einem exklusiven Alternativzweig erzeugt."
                        )
                for item_id in sorted(req_i):
                    if item_id in tree_items and item_id not in avail_i:
                        issues.append(
                            f"Ereignisbaum '{tree_id}' Knoten '{nid}' Branch '{br.get('id', b_idx)}': "
                            f"Benötigtes Item '{item_id}' wird nur in einem exklusiven Alternativzweig erzeugt."
                        )

    # 3. Tree-to-tree dependency cycle check (0=unvisited, 1=visiting, 2=done)
    color: dict[str, int] = {tid: 0 for tid in trees}

    def dfs_cycle(tid: str, stack: list[str]) -> None:
        color[tid] = 1
        for dep in sorted(dep_graph.get(tid, ())):
            if color.get(dep) == 1:
                cycle = " -> ".join(stack[stack.index(dep):] + [dep])
                issues.append(f"Zirkuläre Baum-Abhängigkeit erkannt: {cycle}.")
            elif color.get(dep) == 0:
                dfs_cycle(dep, stack + [dep])
        color[tid] = 2

    for tid in sorted(trees):
        if color[tid] == 0:
            dfs_cycle(tid, [tid])

    # 4. tree_state reference validation across chapter sections
    def check_tree_condition(condition: Any, context: str) -> None:
        if not isinstance(condition, dict):
            return
        ctype = condition.get("type")
        if ctype in {"all", "any", "complex"}:
            for idx, sub in enumerate(condition.get("conditions", [])):
                check_tree_condition(sub, f"{context}.conditions[{idx}]")
            return
        if ctype == "tree_state":
            tid = condition.get("tree") or condition.get("id")
            if not isinstance(tid, str) or tid not in trees:
                return  # May reference a carried-over tree from a previous episode
            for n_key in ("node", "visited_node"):
                if n_key in condition and condition[n_key] not in all_nodes_by_tree.get(tid, set()):
                    issues.append(
                        f"{context}: tree_state verweist auf unbekannten Knoten '{condition[n_key]}' in Baum '{tid}'."
                    )
            if "visited_branch" in condition and condition["visited_branch"] not in all_branches_by_tree.get(tid, set()):
                issues.append(
                    f"{context}: tree_state verweist auf unbekannten Branch '{condition['visited_branch']}' in Baum '{tid}'."
                )
            if "outcome" in condition and condition["outcome"] not in all_outcomes_by_tree.get(tid, set()):
                issues.append(
                    f"{context}: tree_state verweist auf unbekanntes Outcome '{condition['outcome']}' in Baum '{tid}'."
                )

    def walk_conditions(node: Any, context: str) -> None:
        if isinstance(node, dict):
            if "condition" in node:
                check_tree_condition(node["condition"], context)
            if "conditions" in node and isinstance(node["conditions"], list):
                for idx, sub in enumerate(node["conditions"]):
                    check_tree_condition(sub, f"{context}.conditions[{idx}]")
            for key, val in node.items():
                if key not in {"condition", "conditions"}:
                    walk_conditions(val, f"{context}.{key}")
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                walk_conditions(item, f"{context}[{idx}]")

    for section in ("events", "narrative_matrix", "combinations", "npcs", "narrative_trees", "rooms", "objects", "clocks", "passive_effects"):
        walk_conditions(config.get(section, {}), section)

    return issues


def export_narrative_trees_mermaid(config: dict[str, Any]) -> str:
    """Export all narrative_trees of a chapter as a Mermaid flowchart TD diagram."""
    trees: dict[str, dict[str, Any]] = config.get("narrative_trees", {})
    if not isinstance(trees, dict) or not trees:
        return "flowchart TD\n    empty[\"Keine narrative_trees definiert\"]"

    lines: list[str] = ["flowchart TD"]
    for tree_id, tree_def in trees.items():
        title = str(tree_def.get("title", tree_id)).replace('"', "'")
        lines.append(f'    subgraph {tree_id}["{title}"]')
        nodes = tree_def.get("nodes", {})
        for node_id, node_def in nodes.items():
            nid = f"{tree_id}__{node_id}"
            label = node_id
            if node_def.get("terminal"):
                outcome = node_def.get("outcome")
                label = f"{node_id} (END: {outcome})" if outcome else f"{node_id} (END)"
            lines.append(f'        {nid}["{label}"]')
        for node_id, node_def in nodes.items():
            src = f"{tree_id}__{node_id}"
            for idx, branch in enumerate(node_def.get("branches", [])):
                dst = f"{tree_id}__{branch.get('to')}"
                b_label = str(branch.get("id", f"branch_{idx}")).replace('"', "'")
                lines.append(f'        {src} -->|"{b_label}"| {dst}')
        lines.append("    end")

    for tree_id, tree_def in trees.items():
        start_node = tree_def.get("start_node")
        if not start_node:
            continue
        for dep in tree_def.get("depends_on", []):
            if dep in trees:
                dep_start = trees[dep].get("start_node")
                if dep_start:
                    lines.append(f"    {dep}__{dep_start} -. depends_on .-> {tree_id}__{start_node}")

    return "\n".join(lines)


def _extract_load_chapter_targets(config: dict[str, Any]) -> list[tuple[str, Any]]:
    """Collect (context, target) pairs for all load_chapter effects in a chapter config."""
    targets: list[tuple[str, Any]] = []

    def walk(node: Any, context: str) -> None:
        if isinstance(node, dict):
            if node.get("type") == "load_chapter":
                target = node.get("chapter") if "chapter" in node else node.get("target")
                targets.append((context, target))
            for key, val in node.items():
                walk(val, f"{context}.{key}")
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                walk(item, f"{context}[{idx}]")

    for section in ("events", "narrative_matrix", "combinations", "npcs", "narrative_trees", "rooms", "objects", "clocks", "passive_effects"):
        if section in config:
            walk(config[section], section)
    return targets


def _collect_tree_state_conditions(config: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Collect (context, condition_dict) pairs for all tree_state conditions in a chapter config."""
    collected: list[tuple[str, dict[str, Any]]] = []

    def inspect_condition(cond: Any, context: str) -> None:
        if not isinstance(cond, dict):
            return
        ctype = cond.get("type")
        if ctype in {"all", "any", "complex"}:
            for idx, sub in enumerate(cond.get("conditions", [])):
                inspect_condition(sub, f"{context}.conditions[{idx}]")
            return
        if ctype == "tree_state":
            collected.append((context, cond))

    def walk(node: Any, context: str) -> None:
        if isinstance(node, dict):
            if "condition" in node:
                inspect_condition(node["condition"], f"{context}.condition")
            if "conditions" in node and isinstance(node["conditions"], list):
                for idx, sub in enumerate(node["conditions"]):
                    inspect_condition(sub, f"{context}.conditions[{idx}]")
            for key, val in node.items():
                if key not in {"condition", "conditions"}:
                    walk(val, f"{context}.{key}")
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                walk(item, f"{context}[{idx}]")

    for section in ("events", "narrative_matrix", "combinations", "npcs", "narrative_trees", "rooms", "objects", "clocks", "passive_effects"):
        if section in config:
            walk(config[section], section)
    return collected


def validate_module_chapter_graph(
    start_chapter: str,
    chapters: dict[str, dict[str, Any]],
) -> list[str]:
    """Validate chapter reachability, load_chapter targets, and cross-chapter tree_state refs."""
    if start_chapter not in chapters:
        return [
            f"Modul-Kapitelgraph: Startkapitel '{start_chapter}' ist nicht in chapters registriert."
        ]

    issues: list[str] = []
    edges: dict[str, set[str]] = {cid: set() for cid in chapters}

    for cid, cfg in chapters.items():
        for ctx, target in _extract_load_chapter_targets(cfg):
            if not isinstance(target, str) or not target or target not in chapters:
                issues.append(
                    f"Kapitel '{cid}' ({ctx}): load_chapter verweist auf nicht im Modul registriertes Kapitel '{target}'."
                )
            else:
                edges[cid].add(target)

    # Reachability BFS from start_chapter
    visited: set[str] = {start_chapter}
    queue: deque[str] = deque([start_chapter])
    while queue:
        curr = queue.popleft()
        for nxt in sorted(edges.get(curr, ())):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    for cid in sorted(set(chapters) - visited):
        issues.append(
            f"Modul-Kapitelgraph: Kapitel '{cid}' ist ab Startkapitel '{start_chapter}' nicht über load_chapter erreichbar."
        )

    # Compute ancestor chapters for every reachable chapter
    ancestors: dict[str, set[str]] = {cid: set() for cid in visited}
    changed = True
    while changed:
        changed = False
        for src in visited:
            for dst in edges.get(src, ()):
                if dst in visited:
                    new_anc = (ancestors[src] | {src}) - {dst}
                    if not new_anc.issubset(ancestors[dst]):
                        ancestors[dst].update(new_anc)
                        changed = True

    local_trees: dict[str, dict[str, Any]] = {
        cid: (cfg.get("narrative_trees") if isinstance(cfg.get("narrative_trees"), dict) else {})
        for cid, cfg in chapters.items()
    }

    for cid in sorted(visited):
        for ctx, cond in _collect_tree_state_conditions(chapters[cid]):
            tid = cond.get("tree") or cond.get("id")
            if not isinstance(tid, str) or not tid:
                continue
            if tid in local_trees[cid]:
                continue

            defining_ancestors = [
                anc for anc in sorted(ancestors[cid]) if tid in local_trees[anc]
            ]
            if not defining_ancestors:
                issues.append(
                    f"Kapitel '{cid}' ({ctx}): tree_state verweist auf unbekannten Baum '{tid}' "
                    f"(weder lokal noch in einem Vorgängerkapitel definiert)."
                )
                continue

            carry_defs = [
                local_trees[anc][tid]
                for anc in defining_ancestors
                if local_trees[anc][tid].get("carry_over") is True
            ]
            if not carry_defs:
                issues.append(
                    f"Kapitel '{cid}' ({ctx}): tree_state verweist auf Vorgänger-Baum '{tid}', "
                    f"aber dort fehlt 'carry_over': True."
                )
                continue

            valid_nodes: set[str] = set()
            valid_branches: set[str] = set()
            valid_outcomes: set[str] = set()
            for tdef in carry_defs:
                nodes = tdef.get("nodes", {})
                if isinstance(nodes, dict):
                    valid_nodes.update(nodes.keys())
                    for ndef in nodes.values():
                        if isinstance(ndef, dict):
                            if isinstance(ndef.get("outcome"), str):
                                valid_outcomes.add(ndef["outcome"])
                            for br in ndef.get("branches", []):
                                if isinstance(br, dict) and isinstance(br.get("id"), str) and br["id"]:
                                    valid_branches.add(br["id"])

            for n_key in ("node", "visited_node"):
                if n_key in cond and cond[n_key] not in valid_nodes:
                    issues.append(
                        f"Kapitel '{cid}' ({ctx}): tree_state verweist auf unbekannten Knoten "
                        f"'{cond[n_key]}' in Vorgänger-Baum '{tid}'."
                    )
            if "visited_branch" in cond and cond["visited_branch"] not in valid_branches:
                issues.append(
                    f"Kapitel '{cid}' ({ctx}): tree_state verweist auf unbekannten Branch "
                    f"'{cond['visited_branch']}' in Vorgänger-Baum '{tid}'."
                )
            if "outcome" in cond and cond["outcome"] not in valid_outcomes:
                issues.append(
                    f"Kapitel '{cid}' ({ctx}): tree_state verweist auf unbekanntes Outcome "
                    f"'{cond['outcome']}' in Vorgänger-Baum '{tid}'."
                )

    return issues


def export_module_chapter_graph_mermaid(
    start_chapter: str,
    chapters: dict[str, dict[str, Any]],
) -> str:
    """Export module chapters and load_chapter transitions as a Mermaid flowchart TD diagram."""
    if not chapters:
        return 'flowchart TD\n    empty["Keine Kapitel definiert"]'

    edges: dict[str, list[str]] = {cid: [] for cid in chapters}
    for cid, cfg in chapters.items():
        seen: set[str] = set()
        for _, target in _extract_load_chapter_targets(cfg):
            if isinstance(target, str) and target and target not in seen:
                seen.add(target)
                edges[cid].append(target)

    node_ids: dict[str, str] = {
        cid: f"ch_{idx}" for idx, cid in enumerate(chapters)
    }

    lines: list[str] = ["flowchart TD"]
    for cid, cfg in chapters.items():
        nid = node_ids[cid]
        meta = cfg.get("meta", {}) if isinstance(cfg, dict) else {}
        fallback_title = cid.rsplit(".", 2)[-2] if "." in cid else cid
        title = str(meta.get("name") or fallback_title).replace('"', "'")
        tags: list[str] = []
        if cid == start_chapter:
            tags.append("START")
        if not edges[cid]:
            tags.append("END")
        label = f"{title} ({', '.join(tags)})" if tags else title
        lines.append(f'    {nid}["{label}"]')

    for cid, targets in edges.items():
        src = node_ids[cid]
        for target in targets:
            dst = node_ids.get(target)
            if dst is None:
                safe_t = target.replace('"', "'")
                digest = hashlib.sha1(target.encode("utf-8")).hexdigest()[:8]
                dst = f"missing_{digest}"
                lines.append(f'    {dst}["MISSING: {safe_t}"]')
            lines.append(f"    {src} -->|load_chapter| {dst}")

    return "\n".join(lines)


_INSPECT_DIR_OFFSETS: dict[str, tuple[int, int, int]] = {
    "north": (0, -1, 0),
    "south": (0, 1, 0),
    "east": (1, 0, 0),
    "west": (-1, 0, 0),
    "northeast": (1, -1, 0),
    "northwest": (-1, -1, 0),
    "southeast": (1, 1, 0),
    "southwest": (-1, 1, 0),
    "up": (0, 0, 1),
    "down": (0, 0, -1),
    "out": (1, 0, 0),
    "in": (-1, 0, 0),
}


def _summarize_condition(cond: Any) -> str:
    if cond is None:
        return ""
    if isinstance(cond, str):
        return f"knows:{cond}"
    if not isinstance(cond, dict):
        return str(cond)

    ctype = str(cond.get("type", "?"))
    neg = "NOT " if cond.get("not") else ""
    if ctype in {"all", "any", "complex"}:
        joiner = " OR " if (ctype == "any" or str(cond.get("operator", "AND")).upper() == "OR") else " AND "
        parts = [_summarize_condition(sub) for sub in cond.get("conditions", [])]
        inner = joiner.join(p for p in parts if p)
        return f"{neg}({inner})" if neg else inner
    if ctype == "knowledge":
        return f"{neg}knows:{cond.get('value')}"
    if ctype == "location":
        return f"{neg}in:{cond.get('value')}"
    if ctype == "room_dark":
        room = cond.get("room")
        val = cond.get("value", True)
        prefix = f"dark:{room}" if room else "dark"
        return f"{neg}{prefix}={val}"
    if ctype == "weather":
        return f"{neg}weather:{cond.get('value', cond.get('values'))}"
    if ctype == "inventory":
        return f"{neg}has:{cond.get('item') or cond.get('value')}"
    if ctype == "has_trait":
        return f"{neg}trait:{cond.get('trait') or cond.get('value')}"
    if ctype == "rel_value":
        src = cond.get("source") or cond.get("npc")
        tgt = cond.get("target", "player")
        pair = src if tgt == "player" else f"{src}->{tgt}"
        if cond.get("metric"):
            return f"{neg}rel:{pair}.{cond['metric']} {cond.get('op', '>=')} {cond.get('value')}"
        if cond.get("attitude"):
            return f"{neg}rel:{pair}.attitude={cond['attitude']}"
        if cond.get("tag"):
            return f"{neg}rel:{pair}.tag:{cond['tag']}"
    if ctype == "clock_state":
        cid = cond.get("clock") or cond.get("id")
        if "value" in cond:
            return f"{neg}clock:{cid} {cond.get('op', '>=')} {cond.get('value')}"
        if "ratio" in cond:
            return f"{neg}clock:{cid}.ratio {cond.get('op', '>=')} {cond.get('ratio')}"
        if "completed" in cond:
            return f"{neg}clock:{cid}.completed={cond['completed']}"
        if "active" in cond:
            return f"{neg}clock:{cid}.active={cond['active']}"
    if ctype == "time_in_node":
        return f"{neg}time_in_node {cond.get('op', '>=')} {cond.get('value')}"
    if ctype == "time_of_day":
        if cond.get("phase"):
            return f"{neg}phase:{cond['phase']}"
        return f"{neg}time:{cond.get('from')}-{cond.get('to')}"
    if ctype == "quest_state":
        qid = cond.get("quest") or cond.get("id")
        detail = cond.get("stage") if "stage" in cond else cond.get("status", "active")
        return f"{neg}quest:{qid}={detail}"
    if ctype == "npc_location":
        return f"{neg}npc_at:{cond.get('npc')}@{cond.get('location')}"
    if ctype == "npc_state":
        return f"{neg}npc_state:{cond.get('npc')}={cond.get('state')}"
    if ctype == "object_state":
        target = cond.get("item") or cond.get("id")
        keys = [k for k in ("state", "is_open", "is_locked", "lit") if k in cond]
        details = ",".join(f"{k}={cond[k]}" for k in keys)
        return f"{neg}obj:{target}({details})"
    if ctype == "dialogue_active":
        return f"{neg}dialogue_active={cond.get('value', True)}"
    return f"{neg}{ctype}"


def _format_minute_label(total_minutes: int | None, base_minutes: int | None) -> str:
    if total_minutes is None:
        return ""
    if base_minutes is not None:
        day_min = total_minutes % 1440
        return f"{day_min // 60:02d}:{day_min % 60:02d}"
    return f"T+{total_minutes}m"


def _parse_hhmm_minutes(raw: Any) -> int | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return int(raw) % 1440
    if not isinstance(raw, str) or ":" not in raw:
        return None
    parts = raw.strip().split(":", 1)
    try:
        hours = int(parts[0])
        minutes = int(parts[1])
    except ValueError:
        return None
    if hours == 24 and minutes == 0:
        return 1440
    if 0 <= hours < 24 and 0 <= minutes < 60:
        return hours * 60 + minutes
    return None


def _compute_room_layout(game: GameState) -> dict[str, list[float]]:
    """Compute deterministic 3D coordinates for every room in the chapter."""
    rooms = game.rooms
    coords_map: dict[str, list[float]] = {}
    occupied: set[tuple[int, int, int]] = set()

    for rid, room in rooms.items():
        raw_coords = room.get("coords")
        if (
            isinstance(raw_coords, (list, tuple))
            and len(raw_coords) >= 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in raw_coords[:3])
        ):
            x = float(raw_coords[0])
            y = float(raw_coords[1])
            z = float(raw_coords[2]) if len(raw_coords) >= 3 else 0.0
            coords_map[rid] = [x, y, z]
            occupied.add((round(x), round(y), round(z)))

    def claim_free(rx: int, ry: int, rz: int) -> list[float]:
        if (rx, ry, rz) not in occupied:
            occupied.add((rx, ry, rz))
            return [float(rx), float(ry), float(rz)]
        radius = 1
        while True:
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    cand = (rx + dx, ry + dy, rz)
                    if cand not in occupied:
                        occupied.add(cand)
                        return [float(cand[0]), float(cand[1]), float(cand[2])]
            radius += 1

    start_room = str(game.config.get("meta", {}).get("start_room") or game.location)
    queue: deque[str] = deque()
    if start_room in rooms:
        if start_room not in coords_map:
            coords_map[start_room] = claim_free(0, 0, 0)
        queue.append(start_room)

    while queue:
        cur = queue.popleft()
        cx, cy, cz = coords_map[cur]
        neighbors: list[tuple[str | None, str]] = [
            (direction, target)
            for direction, target in rooms[cur].get("exits", {}).items()
            if target in rooms
        ]
        if hasattr(game, "connections"):
            for conn in game.connections.get_connections_from(cur):
                if conn.target_room in rooms:
                    neighbors.append((conn.direction, conn.target_room))
        for direction, target in neighbors:
            if target in coords_map:
                continue
            dx, dy, dz = _INSPECT_DIR_OFFSETS.get(str(direction or "").lower(), (1, 1, 0))
            coords_map[target] = claim_free(round(cx) + dx, round(cy) + dy, round(cz) + dz)
            queue.append(target)

    # Disconnected components
    max_y = max((c[1] for c in coords_map.values()), default=0.0)
    extra_idx = 0
    for rid in rooms:
        if rid in coords_map:
            continue
        col = extra_idx % 5
        row = extra_idx // 5
        coords_map[rid] = claim_free(col, round(max_y) + 2 + row, 0)
        extra_idx += 1

    return coords_map


def build_world_inspection(
    config: dict[str, Any],
    *,
    chapter_source: str = "",
    simulate_minutes: int = 0,
    step_size: int = 10,
) -> dict[str, Any]:
    """Build a JSON-serializable structural and systemic snapshot of a validated chapter config."""
    from engine.game_state import GameState

    game = GameState(config, silent=True)
    meta = config.get("meta", {}) if isinstance(config.get("meta"), dict) else {}
    clock_start = meta.get("clock_start_minutes")
    base_min: int | None = (
        int(clock_start)
        if isinstance(clock_start, int) and not isinstance(clock_start, bool) and clock_start >= 0
        else None
    )

    quest_issues = validate_quest_state_graph(config)
    tree_issues = validate_narrative_trees(config)
    exit_asymmetry: list[dict[str, str]] = []
    for rid, rdata in game.rooms.items():
        for direction, target in rdata.get("exits", {}).items():
            if target not in game.rooms:
                continue
            target_exits = game.rooms[target].get("exits", {})
            opp = OPPOSITE_DIRECTIONS.get(direction)
            has_back = rid in target_exits.values()
            if not has_back or (opp and opp in target_exits and target_exits[opp] != rid):
                exit_asymmetry.append(
                    {
                        "source": rid,
                        "direction": direction,
                        "target": target,
                        "note": (
                            f"Ausgang '{direction}' -> '{target}' ohne passenden Rückweg im Zielraum."
                        ),
                    }
                )

    layout = _compute_room_layout(game)
    room_npcs: dict[str, list[dict[str, str]]] = {rid: [] for rid in game.rooms}
    for npc in game.npcs:
        n_loc = str(npc.get("location", ""))
        if n_loc in room_npcs:
            room_npcs[n_loc].append(
                {
                    "id": str(npc.get("id", "")),
                    "name": str(npc.get(ATTR_NAME, npc.get("id", ""))),
                    "state": str(npc.get("state", "default")),
                }
            )

    room_objects: dict[str, list[dict[str, str]]] = {rid: [] for rid in game.rooms}
    for oid, obj in game.objects.items():
        o_loc = str(obj.get("location", ""))
        if o_loc in room_objects:
            room_objects[o_loc].append(
                {
                    "id": oid,
                    "name": str(obj.get(ATTR_NAME, oid)),
                    "type": str(obj.get("type", "item")),
                }
            )

    start_room = str(meta.get("start_room") or game.location)
    room_nodes: list[dict[str, Any]] = []
    for rid, rdata in game.rooms.items():
        room_nodes.append(
            {
                "id": rid,
                "name": str(rdata.get(ATTR_NAME, rid)),
                "coords": layout.get(rid, [0.0, 0.0, 0.0]),
                "dark": bool(rdata.get("dark", False)),
                "dark_at_night": bool(rdata.get("dark_at_night", False)),
                "outdoor": bool(rdata.get("outdoor", False)),
                "gravity": float(game.get_room_gravity(rid)),
                "private": bool(rdata.get("private", False)),
                "owner": rdata.get("owner"),
                "is_start": rid == start_room,
                "npcs": room_npcs.get(rid, []),
                "objects": room_objects.get(rid, []),
                "object_count": len(room_objects.get(rid, [])),
            }
        )

    channel_edges: list[dict[str, Any]] = []
    for rid in game.rooms:
        for conn in game.connections.get_connections_from(rid):
            max_w = conn.max_pass_weight
            channel_edges.append(
                {
                    "source": conn.source_room,
                    "target": conn.target_room,
                    "kind": conn.kind,
                    "direction": conn.direction,
                    "direction_text": conn.direction_text,
                    "passable": bool(conn.passable),
                    "passable_if_unlocked": bool(conn.passable_if_unlocked),
                    "can_peek": bool(conn.can_peek),
                    "clear_sight": bool(conn.clear_sight),
                    "light_mode": conn.light_mode,
                    "acoustic_transmission": round(float(conn.acoustic_transmission), 3),
                    "can_pass_items": bool(conn.can_pass_items),
                    "max_pass_weight": max_w if math.isfinite(max_w) else None,
                    "portal_id": conn.portal_obj.get("id") if conn.portal_obj else None,
                    "portal_name": conn.portal_obj.get(ATTR_NAME) if conn.portal_obj else None,
                    "doors": [
                        str(d.get(ATTR_NAME, d.get("id", "?"))) for d in conn.doors
                    ],
                }
            )

    trees_out: list[dict[str, Any]] = []
    raw_trees = config.get("narrative_trees", {})
    if isinstance(raw_trees, dict):
        for tid, tdef in raw_trees.items():
            nodes_list: list[dict[str, Any]] = []
            for nid, ndef in tdef.get("nodes", {}).items():
                on_enter = ndef.get("on_enter") if isinstance(ndef.get("on_enter"), dict) else {}
                on_enter_effs = on_enter.get("effects", [])
                if not isinstance(on_enter_effs, list):
                    on_enter_effs = [on_enter_effs] if on_enter_effs else []
                branches_out: list[dict[str, Any]] = []
                for b_idx, br in enumerate(ndef.get("branches", [])):
                    br_effs = br.get("effects", [])
                    if not isinstance(br_effs, list):
                        br_effs = [br_effs] if br_effs else []
                    branches_out.append(
                        {
                            "id": str(br.get("id") or f"{nid}_to_{br.get('to')}_{b_idx}"),
                            "to": str(br.get("to", "")),
                            "priority": int(br.get("priority", 0)),
                            "condition_summary": _summarize_condition(br.get("condition")),
                            "message": str(br.get("message") or ""),
                            "sound_msg": str(br.get("sound_msg") or ""),
                            "effects_count": len(br_effs),
                        }
                    )
                nodes_list.append(
                    {
                        "id": nid,
                        "desc": str(ndef.get("desc") or ""),
                        "terminal": bool(ndef.get("terminal", False)),
                        "outcome": ndef.get("outcome"),
                        "on_enter_summary": str(
                            on_enter.get("message") or on_enter.get("description") or ""
                        ),
                        "on_enter_effects_count": len(on_enter_effs),
                        "branches": branches_out,
                    }
                )
            trees_out.append(
                {
                    "id": tid,
                    "title": str(tdef.get("title") or tid),
                    "desc": str(tdef.get("desc") or ""),
                    "start_node": str(tdef.get("start_node") or ""),
                    "auto_start": bool(tdef.get("auto_start", True)),
                    "carry_over": bool(tdef.get("carry_over", False)),
                    "depends_on": list(tdef.get("depends_on") or []),
                    "exclusive_with": list(tdef.get("exclusive_with") or []),
                    "nodes": nodes_list,
                }
            )

    quests_out: list[dict[str, Any]] = []
    raw_quests = config.get("quests", {})
    if isinstance(raw_quests, dict):
        for qid, qdef in raw_quests.items():
            raw_stages = qdef.get("stages", {})
            stages_list = [
                {"stage": int(k), "text": str(v)}
                for k, v in sorted(raw_stages.items(), key=lambda kv: int(kv[0]))
            ]
            trans_list: list[dict[str, int]] = []
            raw_trans = qdef.get("transitions", {})
            if isinstance(raw_trans, dict):
                for src_k, dsts in raw_trans.items():
                    for dst_v in dsts or []:
                        trans_list.append({"from": int(src_k), "to": int(dst_v)})
            quests_out.append(
                {
                    "id": qid,
                    "title": str(qdef.get("title") or qid),
                    "desc": str(qdef.get("desc") or ""),
                    "start_stage": int(
                        qdef.get("start_stage", stages_list[0]["stage"] if stages_list else 0)
                    ),
                    "completion_stage": qdef.get("completion_stage"),
                    "stages": stages_list,
                    "transitions": trans_list,
                    "outcomes": dict(qdef.get("outcomes") or {}),
                    "exclusive_with": list(qdef.get("exclusive_with") or []),
                }
            )

    npc_timelines: list[dict[str, Any]] = []
    for npc in game.npcs:
        sched_entries: list[dict[str, Any]] = []
        for s_idx, entry in enumerate(npc.get("schedule", []) or []):
            if not isinstance(entry, dict):
                continue
            start_min: int | None = None
            end_min: int | None = None
            from_label = ""
            to_label = ""
            if "from" in entry and "to" in entry:
                start_min = _parse_hhmm_minutes(entry.get("from"))
                end_min = _parse_hhmm_minutes(entry.get("to"))
                from_label = str(entry.get("from"))
                to_label = str(entry.get("to"))
            elif "start_time" in entry or "end_time" in entry:
                raw_s = int(entry.get("start_time", 0))
                has_end = "end_time" in entry and entry.get("end_time") is not None
                raw_e = int(entry["end_time"]) if has_end else None
                if base_min is not None:
                    start_min = (base_min + raw_s) % 1440
                    from_label = _format_minute_label(base_min + raw_s, base_min)
                    if raw_e is not None:
                        end_min = (base_min + raw_e) % 1440
                        if end_min == 0 and raw_e > raw_s:
                            end_min = 1440
                        to_label = _format_minute_label(base_min + raw_e, base_min)
                else:
                    start_min = raw_s
                    from_label = f"T+{raw_s}m"
                    if raw_e is not None:
                        end_min = raw_e
                        to_label = f"T+{raw_e}m"
            else:
                from_label = "Immer"
                to_label = ""

            sched_entries.append(
                {
                    "id": str(entry.get("id") or f"sched_{s_idx}"),
                    "start_min": start_min,
                    "end_min": end_min,
                    "from_label": from_label,
                    "to_label": to_label,
                    "target": entry.get("target"),
                    "rooms": dict(entry.get("rooms") or {}),
                    "mandatory": bool(entry.get("mandatory", False)),
                    "priority": float(entry.get("priority", 0)),
                    "stay_minutes": entry.get("stay_minutes"),
                    "condition_summary": _summarize_condition(entry.get("condition")),
                }
            )

        overrides_out: list[dict[str, Any]] = []
        for o_idx, ov in enumerate(npc.get("overrides", []) or []):
            if not isinstance(ov, dict):
                continue
            overrides_out.append(
                {
                    "id": str(ov.get("id") or f"override_{o_idx}"),
                    "target": str(ov.get("target", "")),
                    "priority": float(ov.get("priority", 0)),
                    "condition_summary": _summarize_condition(ov.get("condition")),
                }
            )

        npc_timelines.append(
            {
                "id": str(npc.get("id", "")),
                "name": str(npc.get(ATTR_NAME, npc.get("id", ""))),
                "location": str(npc.get("location", "")),
                "state": str(npc.get("state", "default")),
                "behavior_id": str(npc.get("behavior_id", "static")),
                "remote_comms": bool(npc.get("remote_comms", False)),
                "speed": float(npc.get("speed", 1.0)),
                "schedule": sched_entries,
                "overrides": overrides_out,
            }
        )

    rels_out: list[dict[str, Any]] = []
    if hasattr(game, "relationships"):
        for (src, tgt), rec in sorted(game.relationships.relations.items()):
            rels_out.append(
                {
                    "source": src,
                    "target": tgt,
                    "trust": rec.get("trust", 0),
                    "suspicion": rec.get("suspicion", 0),
                    "attitude": rec.get("attitude", "neutral"),
                    "tags": list(rec.get("tags") or []),
                    "carry_over": bool(rec.get("carry_over", True)),
                }
            )

    clocks_out: list[dict[str, Any]] = []
    if hasattr(game, "clocks"):
        for cid, cdef in game.clocks.definitions.items():
            c_state = game.clocks.states.get(cid, {})
            clocks_out.append(
                {
                    "id": cid,
                    "title": str(cdef.get("title") or cid),
                    "desc": str(cdef.get("desc") or ""),
                    "initial": int(c_state.get("current", cdef.get("initial", 0))),
                    "max": int(cdef.get("max", 4)),
                    "active": bool(c_state.get("active", cdef.get("active", True))),
                    "carry_over": bool(cdef.get("carry_over", False)),
                    "tick_on_time": cdef.get("tick_on_time"),
                    "tick_on_noise": cdef.get("tick_on_noise"),
                    "tick_on_witness": cdef.get("tick_on_witness"),
                    "thresholds": [
                        {
                            "at": int(t.get("at", 0)),
                            "message": str(t.get("message") or ""),
                        }
                        for t in (cdef.get("on_threshold") or [])
                        if isinstance(t, dict)
                    ],
                }
            )

    simulation_trace: list[dict[str, Any]] = []
    if simulate_minutes > 0:
        bounded_min = min(int(simulate_minutes), 240)
        bounded_step = max(1, int(step_size))
        for snap in generate_future_matrix(game, minutes_to_simulate=bounded_min, step_size=bounded_step):
            simulation_trace.append(
                {
                    "time": snap["time"],
                    "time_label": _format_minute_label(
                        (base_min + snap["time"]) if base_min is not None else snap["time"],
                        base_min,
                    ),
                    "rooms": snap["rooms"],
                }
            )

    return {
        "ok": True,
        "meta": {
            "chapter_source": chapter_source,
            "module_id": config.get("module_id"),
            "id": meta.get("id", ""),
            "name": meta.get("name", chapter_source or "Narratrix Chapter"),
            "start_room": start_room,
            "clock_start_minutes": base_min,
            "weather": game.weather,
        },
        "summary": {
            "rooms": len(room_nodes),
            "edges": len(channel_edges),
            "objects": len(game.objects),
            "npcs": len(game.npcs),
            "events": len(game.events.events),
            "recipes": len(config.get("combinations", [])),
            "quests": len(quests_out),
            "narrative_trees": len(trees_out),
            "clocks": len(clocks_out),
            "relationships": len(rels_out),
            "snippets": len(config.get("snippets") or {}),
        },
        "diagnostics": {
            "quest_issues": quest_issues,
            "tree_issues": tree_issues,
            "exit_asymmetry": exit_asymmetry,
            "error_count": len(quest_issues) + len(tree_issues),
        },
        "room_graph": {
            "nodes": room_nodes,
            "edges": channel_edges,
        },
        "narrative_trees": trees_out,
        "narrative_trees_mermaid": export_narrative_trees_mermaid(config),
        "quests": quests_out,
        "npc_timelines": npc_timelines,
        "simulation": simulation_trace,
        "systemics": {
            "relationships": rels_out,
            "clocks": clocks_out,
        },
    }
