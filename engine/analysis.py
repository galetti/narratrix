from __future__ import annotations

from collections import deque
import hashlib
from typing import TYPE_CHECKING, Any, TypedDict

from engine.constants import ATTR_NAME, LOC_VOID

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

    for section in ("events", "narrative_matrix", "combinations", "npcs", "rooms", "objects"):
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

    for section in ("events", "narrative_matrix", "combinations", "npcs", "narrative_trees", "rooms", "objects"):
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

    for section in ("events", "narrative_matrix", "combinations", "npcs", "narrative_trees", "rooms", "objects"):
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

    for section in ("events", "narrative_matrix", "combinations", "npcs", "narrative_trees", "rooms", "objects"):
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
