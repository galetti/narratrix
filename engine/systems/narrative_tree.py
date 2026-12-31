from __future__ import annotations

import copy
from collections import deque
from typing import TYPE_CHECKING, Any

from engine.schema import (
    ConditionSpec,
    NarrativeBranchData,
    NarrativeNodeData,
    NarrativeTreeData,
    NarrativeTreeStateData,
)
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


def collect_referenced_trees(condition: ConditionSpec | Any) -> set[str]:
    """Extract all tree IDs referenced via 'tree_state' inside a condition tree."""
    refs: set[str] = set()
    if isinstance(condition, dict):
        if condition.get("type") == "tree_state":
            tree_id = condition.get("tree") or condition.get("id")
            if isinstance(tree_id, str) and tree_id:
                refs.add(tree_id)
        for sub in condition.get("conditions", []):
            if isinstance(sub, dict):
                refs.update(collect_referenced_trees(sub))
    return refs


class NarrativeTreeManager:
    """Manages branching narrative state trees with dependency-ordered evaluation."""

    MAX_PASSES: int = 8
    VALID_STATUSES: set[str] = {"inactive", "active", "completed", "cancelled"}

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.definitions: dict[str, NarrativeTreeData] = {}
        self.states: dict[str, NarrativeTreeStateData] = {}
        self.current_tree_id: str | None = None
        self._eval_order: list[str] = []

    @staticmethod
    def _default_state() -> NarrativeTreeStateData:
        return {
            "status": "inactive",
            "active_node": None,
            "entered_at": 0,
            "outcome": None,
            "history": [],
            "choices": [],
        }

    def _compute_eval_order(self) -> list[str]:
        """Compute topological evaluation order from depends_on and tree_state refs."""
        tree_ids = list(self.definitions)
        if not tree_ids:
            return []

        deps: dict[str, set[str]] = {tid: set() for tid in tree_ids}
        dependents: dict[str, list[str]] = {tid: [] for tid in tree_ids}

        for tid, tree_def in self.definitions.items():
            for dep in tree_def.get("depends_on", []):
                if dep in self.definitions and dep != tid:
                    deps[tid].add(dep)
            for node_def in tree_def.get("nodes", {}).values():
                for branch in node_def.get("branches", []):
                    for ref_tid in collect_referenced_trees(branch.get("condition")):
                        if ref_tid in self.definitions and ref_tid != tid:
                            deps[tid].add(ref_tid)

        in_degree: dict[str, int] = {tid: len(deps[tid]) for tid in tree_ids}
        for tid, dep_set in deps.items():
            for dep in dep_set:
                dependents[dep].append(tid)

        queue: deque[str] = deque(tid for tid in tree_ids if in_degree[tid] == 0)
        order: list[str] = []
        while queue:
            current = queue.popleft()
            order.append(current)
            for child in dependents[current]:
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    queue.append(child)

        # Deterministic fallback for any remaining cyclic entries
        if len(order) < len(tree_ids):
            seen = set(order)
            for tid in tree_ids:
                if tid not in seen:
                    order.append(tid)
        return order

    def load_definitions(
        self,
        trees_data: dict[str, NarrativeTreeData],
        transfer_trees: dict[str, NarrativeTreeStateData] | None = None,
    ) -> None:
        self.definitions = copy.deepcopy(trees_data)
        self.states = {tid: self._default_state() for tid in self.definitions}
        if transfer_trees:
            reset_clock = self.game.config.get("meta", {}).get("clock_start_minutes") is not None
            for tid, state in transfer_trees.items():
                if isinstance(tid, str) and isinstance(state, dict):
                    copied = copy.deepcopy(state)
                    if reset_clock and copied.get("status") == "active":
                        copied["entered_at"] = int(self.game.time)
                    self.states[tid] = copied
        self._eval_order = self._compute_eval_order()

        for tid in self._eval_order:
            tree_def = self.definitions[tid]
            if tree_def.get("auto_start", True):
                if self.states[tid].get("status", "inactive") == "inactive":
                    self.start_tree(tid)

    def _enter_node(self, tree_id: str, node_id: str) -> None:
        tree_def = self.definitions[tree_id]
        nodes = tree_def.get("nodes", {})
        node_def: NarrativeNodeData = nodes[node_id]
        state = self.states[tree_id]
        state["active_node"] = node_id
        state["entered_at"] = self.game.time
        history = list(state.get("history", []))
        if not history or history[-1] != node_id:
            history.append(node_id)
        state["history"] = history

        if node_def.get("terminal") and state.get("status") == "active":
            state["status"] = "completed"
            if "outcome" in node_def:
                state["outcome"] = node_def["outcome"]

        on_enter = node_def.get("on_enter")
        if isinstance(on_enter, dict):
            self.game.events.emit_narrative_payload(on_enter)

    def _cancel_exclusive_peers(self, tree_id: str) -> None:
        definition = self.definitions[tree_id]
        exclusive_peers = set(definition.get("exclusive_with", []))
        for other_id, other_def in self.definitions.items():
            if tree_id in other_def.get("exclusive_with", []):
                exclusive_peers.add(other_id)
        for other_id in exclusive_peers:
            other_state = self.states.get(other_id)
            if other_state and other_state.get("status") == "active":
                self.cancel_tree(other_id)

    def start_tree(self, tree_id: str) -> bool:
        definition = self.definitions.get(tree_id)
        if not definition:
            raise ValueError(Texts.ERR_TREE_UNDEFINED.format(tree_id=tree_id))
        state = self.states.setdefault(tree_id, self._default_state())
        if state.get("status") != "inactive":
            return False

        self._cancel_exclusive_peers(tree_id)

        start_node = definition["start_node"]
        state["status"] = "active"
        state["outcome"] = None
        state["history"] = []
        state["choices"] = []
        self._enter_node(tree_id, start_node)
        return True

    def cancel_tree(self, tree_id: str) -> bool:
        state = self.states.get(tree_id)
        if not state or state.get("status") != "active":
            return False
        state["status"] = "cancelled"
        return True

    def jump_to_node(self, tree_id: str, node_id: str) -> bool:
        definition = self.definitions.get(tree_id)
        if not definition:
            raise ValueError(Texts.ERR_TREE_UNDEFINED.format(tree_id=tree_id))
        if node_id not in definition.get("nodes", {}):
            raise ValueError(
                Texts.ERR_TREE_NODE_MISSING.format(tree_id=tree_id, node_id=node_id)
            )
        state = self.states.setdefault(tree_id, self._default_state())
        if state.get("status") in {"completed", "cancelled"}:
            return False
        if state.get("status") == "inactive":
            self._cancel_exclusive_peers(tree_id)
        state["status"] = "active"
        self._enter_node(tree_id, node_id)
        return True

    def get_time_in_node(self, tree_id: str | None = None) -> int:
        target_id = tree_id or self.current_tree_id
        if not target_id:
            return 0
        state = self.states.get(target_id)
        if not state or state.get("status") != "active":
            return 0
        return max(0, int(self.game.time) - int(state.get("entered_at", 0)))

    def update(self) -> None:
        if not self.definitions:
            return
        for _ in range(self.MAX_PASSES):
            changed = False
            for tree_id in self._eval_order:
                if self.game.game_over or self.game.pending_chapter_load:
                    return
                state = self.states.get(tree_id)
                if not state or state.get("status") != "active":
                    continue
                active_node_id = state.get("active_node")
                if not active_node_id:
                    continue
                node_def = self.definitions[tree_id].get("nodes", {}).get(active_node_id)
                if not node_def or node_def.get("terminal"):
                    continue

                branches: list[NarrativeBranchData] = list(node_def.get("branches", []))
                if not branches:
                    continue
                sorted_branches = sorted(
                    branches,
                    key=lambda b: int(b.get("priority", 0)),
                    reverse=True,
                )

                matched_branch: NarrativeBranchData | None = None
                self.current_tree_id = tree_id
                try:
                    for branch in sorted_branches:
                        cond = branch.get("condition")
                        if cond is None or self.game.events.evaluate_condition(cond):
                            matched_branch = branch
                            break
                finally:
                    self.current_tree_id = None

                if matched_branch is None:
                    continue

                branch_id = matched_branch.get("id")
                if isinstance(branch_id, str) and branch_id:
                    choices = list(state.get("choices", []))
                    choices.append(branch_id)
                    state["choices"] = choices

                self.game.events.emit_narrative_payload(dict(matched_branch))
                if (
                    state.get("status") == "active"
                    and state.get("active_node") == active_node_id
                ):
                    self._enter_node(tree_id, matched_branch["to"])
                changed = True
            if not changed:
                break

    def serialize(self) -> dict[str, NarrativeTreeStateData]:
        return copy.deepcopy(self.states)

    def validate_serialized(self, raw: Any) -> dict[str, NarrativeTreeStateData]:
        if not isinstance(raw, dict):
            raise ValueError(Texts.ERR_SAVE_FIELD_INVALID.format(field="trees"))
        validated: dict[str, NarrativeTreeStateData] = {
            tid: self._default_state() for tid in self.definitions
        }
        for tid, entry in raw.items():
            if not isinstance(tid, str) or not isinstance(entry, dict):
                raise ValueError(Texts.ERR_TREE_SAVE_ENTRY_INVALID.format(tree_id=tid))
            status = entry.get("status", "inactive")
            if status not in self.VALID_STATUSES:
                raise ValueError(
                    Texts.ERR_TREE_SAVE_STATUS_INVALID.format(tree_id=tid, status=status)
                )
            active_node = entry.get("active_node")
            if active_node is not None and not isinstance(active_node, str):
                raise ValueError(
                    Texts.ERR_TREE_SAVE_ACTIVE_NODE_INVALID.format(tree_id=tid)
                )
            if (
                tid in self.definitions
                and active_node is not None
                and active_node not in self.definitions[tid].get("nodes", {})
            ):
                raise ValueError(
                    Texts.ERR_TREE_SAVE_NODE_MISSING.format(
                        tree_id=tid, node_id=active_node
                    )
                )
            history = entry.get("history", [])
            choices = entry.get("choices", [])
            if not isinstance(history, list) or not isinstance(choices, list):
                raise ValueError(Texts.ERR_TREE_SAVE_HISTORY_INVALID.format(tree_id=tid))
            entered_at = entry.get("entered_at", 0)
            if (
                not isinstance(entered_at, int)
                or isinstance(entered_at, bool)
                or entered_at < 0
            ):
                raise ValueError(
                    Texts.ERR_TREE_SAVE_ENTERED_AT_INVALID.format(tree_id=tid)
                )
            if tid in self.definitions:
                valid_nodes = self.definitions[tid].get("nodes", {})
                if any(not isinstance(item, str) or item not in valid_nodes for item in history):
                    raise ValueError(
                        Texts.ERR_TREE_SAVE_HISTORY_NODE_UNKNOWN.format(tree_id=tid)
                    )
            validated[tid] = {
                "status": str(status),
                "active_node": active_node,
                "entered_at": entered_at,
                "outcome": entry.get("outcome"),
                "history": [str(item) for item in history],
                "choices": [str(item) for item in choices],
            }
        return validated

    def load_save_data(self, validated: dict[str, NarrativeTreeStateData]) -> None:
        self.states = copy.deepcopy(validated)

    def export_transfer_trees(self) -> dict[str, NarrativeTreeStateData]:
        exported: dict[str, NarrativeTreeStateData] = {}
        for tid, state in self.states.items():
            tree_def = self.definitions.get(tid)
            if tree_def is None:
                # Preserve carried-over trees from earlier chapters
                exported[tid] = copy.deepcopy(state)
            elif tree_def.get("carry_over", False):
                exported[tid] = copy.deepcopy(state)
        return exported
