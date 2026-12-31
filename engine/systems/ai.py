# narratrix_engine/engine/systems/ai.py
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from engine.access import get_exit_doors
from engine.constants import (
    ATTR_ID,
    ATTR_NAME,
    LOC_VOID,
    STATE_BROKEN,
    STATE_NORMAL,
    STATE_SABOTAGED,
)
from engine.handlers.common import CommonHandler
from engine.schema import NPCData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class BTNode:
    """Basisklasse für Behavior Tree Nodes."""
    def execute(self, npc: NPCData, ai_system: AISystem) -> bool:
        return False # Fail

class Selector(BTNode):
    """Führt Kinder aus, bis eines SUCCESS (True) zurückgibt."""
    def __init__(self, children: list[BTNode]) -> None:
        self.children: list[BTNode] = children
    
    def execute(self, npc: NPCData, ai_system: AISystem) -> bool:
        for child in self.children:
            if child.execute(npc, ai_system):
                return True
        return False

class Sequence(BTNode):
    """Führt Kinder aus, solange sie SUCCESS zurückgeben."""
    def __init__(self, children: list[BTNode]) -> None:
        self.children: list[BTNode] = children
        
    def execute(self, npc: NPCData, ai_system: AISystem) -> bool:
        for child in self.children:
            if not child.execute(npc, ai_system):
                return False
        return True

class Action(BTNode):
    """Führt eine konkrete Aktion aus."""
    def __init__(self, action_func: Callable[..., bool], *args: Any) -> None:
        self.func: Callable[..., bool] = action_func
        self.args: tuple[Any, ...] = args
        
    def execute(self, npc: NPCData, ai_system: AISystem) -> bool:
        return self.func(npc, ai_system, *self.args)

class Condition(BTNode):
    """Prüft eine Bedingung."""
    def __init__(self, condition_func: Callable[..., bool], *args: Any) -> None:
        self.func: Callable[..., bool] = condition_func
        self.args: tuple[Any, ...] = args
        
    def execute(self, npc: NPCData, ai_system: AISystem) -> bool:
        return self.func(npc, ai_system, *self.args)

class AISystem:
    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self.trees: dict[str, BTNode] = {} # Cache für Behavior Trees
        self._init_default_behaviors()

    def _init_default_behaviors(self) -> None:
        self.trees['idle'] = Selector([
            Action(self._act_schedule),
            Action(self._act_idle),
        ])
        self.trees['routine'] = Action(self._act_schedule)

        # Standard-Verhalten: "Wache"
        self.trees['guard'] = Selector([
            Sequence([
                Condition(self._cond_hear_noise),
                Action(self._act_investigate_noise)
            ]),
            Sequence([
                Condition(self._cond_player_visible),
                Condition(self._cond_not_greeted),
                Action(self._act_greet_player)
            ]),
            Action(self._act_schedule),
            Action(self._act_patrol)
        ])
        
        # Standard-Verhalten: "Ängstlich"
        self.trees['fearful'] = Selector([
            Sequence([
                Condition(self._cond_player_near),
                Action(self._act_flee)
            ]),
            Action(self._act_schedule),
            Action(self._act_idle_nervous)
        ])

    def process_all_npcs(self, minutes: int = 1) -> None:
        """Wird jeden Tick aufgerufen."""
        for npc in self.game.npcs:
            if self.game.game_over or self.game.pending_chapter_load:
                break
            if not CommonHandler.is_npc_active(npc) or npc.get("location") == LOC_VOID:
                continue
            self._prepare_active_order(npc)
            self._handle_movement(npc, minutes)
            self._check_owner_tampering(npc)
            if self.game.game_over or self.game.pending_chapter_load:
                break
            if self._finalize_or_hold_active_order(npc):
                pass
            elif self._apply_active_override(npc):
                pass
            elif self._apply_mandatory_schedule(npc):
                pass
            else:
                behavior_id = npc.get('behavior_id', 'idle')
                tree = self.trees.get(behavior_id)
                if tree:
                    tree.execute(npc, self)
            self._warn_imminent_approach(npc)

    def _resolve_object_room_chain(
        self, obj: dict[str, Any]
    ) -> tuple[str | None, list[dict[str, Any]]]:
        """Ermittelt Raum und Eigentümer-Kette für ein Objekt (nur wenn direkt/offen sichtbar)."""
        chain: list[dict[str, Any]] = []
        visited: set[int] = set()
        curr: dict[str, Any] | None = obj
        while curr is not None and id(curr) not in visited:
            visited.add(id(curr))
            chain.append(curr)
            loc = curr.get("location")
            if isinstance(loc, str) and loc in self.game.rooms:
                chain.append(self.game.rooms[loc])  # type: ignore[arg-type]
                return loc, chain
            if isinstance(loc, str) and loc in self.game.objects:
                parent = self.game.objects[loc]
                if not CommonHandler.is_open_container(parent):
                    return None, []
                curr = parent  # type: ignore[assignment]
            else:
                return None, []
        return None, []

    def _check_owner_tampering(self, npc: NPCData) -> None:
        """Prüft, ob ein NPC-Eigentümer vom Spieler manipulierte/offen gelassene Objekte bemerkt."""
        if not self.game.tamper_tracker or npc.get("remote_comms", False):
            return
        npc_id = npc.get(ATTR_ID)
        room_id = npc.get("location")
        if (
            not isinstance(npc_id, str)
            or not npc_id
            or not isinstance(room_id, str)
            or room_id not in self.game.rooms
            or not hasattr(self.game, "relationships")
        ):
            return

        room_dark = self.game.is_room_dark(room_id)
        changed = False

        for obj_id, entry in list(self.game.tamper_tracker.items()):
            obj = self.game.objects.get(obj_id)
            if obj is None or obj.get("linked_exit") or obj.get("private") is False:
                continue

            obj_room_id, chain = self._resolve_object_room_chain(obj)  # type: ignore[arg-type]
            if obj_room_id != room_id:
                continue

            owner: str | None = None
            rel_impact: Any = None
            allow_cond: Any = None
            for node in chain:
                if owner is None and isinstance(node.get("owner"), str) and node["owner"].strip():
                    owner = node["owner"].strip()
                if rel_impact is None and "rel_impact" in node and node["rel_impact"] is not None:
                    rel_impact = node["rel_impact"]
                if allow_cond is None and node.get("allow_when_observed_if") is not None:
                    allow_cond = node["allow_when_observed_if"]

            if owner != npc_id or rel_impact is False:
                continue
            if allow_cond is not None and self.game.events.evaluate_condition(allow_cond):
                continue

            current = self.game.snapshot_tamper_state(obj)
            baseline = entry.get("baseline", {})
            if current == baseline:
                self.game.tamper_tracker.pop(obj_id, None)
                continue

            light_turned_off = bool(baseline.get("lit")) and not bool(current.get("lit"))
            if room_dark and not light_turned_off and not obj.get("visible_in_dark"):
                continue

            if entry.get("reported_signature") == current:
                continue

            opened = not bool(baseline.get("is_open")) and bool(current.get("is_open"))
            unlocked = bool(baseline.get("is_locked")) and not bool(current.get("is_locked"))
            broken = baseline.get("state") == STATE_NORMAL and current.get("state") in {
                STATE_BROKEN,
                STATE_SABOTAGED,
            }
            is_secret_compromised = bool(obj.get("hide_container_tag")) and (
                opened or unlocked or broken
            )

            if is_secret_compromised:
                trust_delta = -15
                suspicion_delta = 25
                tag = "tampered_secret_container"
                msg_template = Texts.OWNER_NOTICE_SECRET_OPEN
            elif broken:
                trust_delta = -15
                suspicion_delta = 25
                tag = "tampered_private_object"
                msg_template = Texts.OWNER_NOTICE_BROKEN
            elif opened:
                trust_delta = -5
                suspicion_delta = 12
                tag = "left_container_open"
                msg_template = Texts.OWNER_NOTICE_OPEN
            else:
                trust_delta = -5
                suspicion_delta = 10
                tag = "tampered_private_object"
                msg_template = Texts.OWNER_NOTICE_CHANGED

            entry["reported_signature"] = dict(current)
            self.game.relationships.modify(
                npc_id,
                trust_delta=trust_delta,
                suspicion_delta=suspicion_delta,
                add_tags=[tag],
            )
            if self.game.location == room_id:
                self.game.log(
                    "character",
                    msg_template.format(
                        npc=self.get_display_name(npc),
                        target=obj.get(ATTR_NAME, obj_id),
                    ),
                )
            changed = True

        if changed:
            self.game.events.update()
            self.game.trees.update()

    def _prepare_active_order(self, npc: NPCData) -> None:
        active = npc.get('active_order')
        if not isinstance(active, dict):
            return

        from engine.handlers.orders import OrderHandler

        order_type = active.get('type')
        obeys, _ = OrderHandler.is_npc_obedient(self.game, npc, order_type)
        if not obeys:
            npc['active_order'] = None
            npc['path'] = []
            npc['target_location'] = None
            npc['move_acc'] = 0.0
            return

        if order_type == 'follow':
            npc_loc = npc.get('location')
            if npc_loc in self.game.rooms and npc_loc != self.game.location:
                self.move_npc(npc['id'], self.game.location)

    def _finalize_or_hold_active_order(self, npc: NPCData) -> bool:
        active = npc.get('active_order')
        if not isinstance(active, dict):
            return False

        order_type = active.get('type')
        if order_type in {'move', 'goto'}:
            target = active.get('target')
            if npc.get('location') == target:
                orders_cfg = npc.get('orders')
                allowed = (
                    orders_cfg.get('allowed')
                    if isinstance(orders_cfg, dict) and 'allowed' in orders_cfg
                    else None
                )
                if allowed is None or 'stay' in allowed:
                    npc['active_order'] = {'type': 'stay'}
                else:
                    npc['active_order'] = None
            elif not npc.get('path'):
                if not (isinstance(target, str) and self.move_npc(npc['id'], target)):
                    npc['active_order'] = None
                    npc['path'] = []
                    npc['target_location'] = None
                    npc['move_acc'] = 0.0
                    return False
            return True

        if order_type in {'follow', 'stay'}:
            return True

        return False

    # --- AUTONOMY: OVERRIDES & WEIGHTED SCHEDULES ---

    @staticmethod
    def _entry_rooms(entry: dict[str, Any]) -> dict[str, float]:
        rooms = entry.get('rooms')
        if isinstance(rooms, dict) and rooms:
            return {
                str(rid): float(weight)
                for rid, weight in rooms.items()
                if float(weight) > 0.0
            }
        target = entry.get('target')
        if isinstance(target, str) and target:
            return {target: 1.0}
        return {}

    def _is_schedule_entry_active(self, entry: dict[str, Any]) -> bool:
        if 'start_time' in entry and self.game.time < int(entry['start_time']):
            return False
        if 'end_time' in entry and self.game.time >= int(entry['end_time']):
            return False
        if 'from' in entry and 'to' in entry:
            if not self.game.events.evaluate_condition(
                {'type': 'time_of_day', 'from': entry['from'], 'to': entry['to']}
            ):
                return False
        if 'condition' in entry:
            return self.game.events.evaluate_condition(entry['condition'])
        return True

    def _pick_matching_schedule(
        self, npc: NPCData, mandatory: bool
    ) -> dict[str, Any] | None:
        schedule = npc.get('schedule')
        if not isinstance(schedule, list) or not schedule:
            return None
        best_entry: dict[str, Any] | None = None
        best_priority = float('-inf')
        for entry in schedule:
            if not isinstance(entry, dict):
                continue
            if bool(entry.get('mandatory', False)) != mandatory:
                continue
            if not self._is_schedule_entry_active(entry):
                continue
            if not self._entry_rooms(entry):
                continue
            prio = float(entry.get('priority', 0.0))
            if best_entry is None or prio > best_priority:
                best_entry = entry
                best_priority = prio
        return best_entry

    def _get_active_override(self, npc: NPCData) -> dict[str, Any] | None:
        overrides = npc.get('overrides')
        if not isinstance(overrides, list) or not overrides:
            return None
        best_entry: dict[str, Any] | None = None
        best_priority = float('-inf')
        for entry in overrides:
            if not isinstance(entry, dict):
                continue
            target = entry.get('target')
            if not isinstance(target, str) or target not in self.game.rooms:
                continue
            if not self._is_schedule_entry_active(entry):
                continue
            prio = float(entry.get('priority', 50.0))
            if best_entry is None or prio > best_priority:
                best_entry = entry
                best_priority = prio
        return best_entry

    def _apply_active_override(self, npc: NPCData) -> bool:
        best_entry = self._get_active_override(npc)
        if best_entry is None:
            return False
        target_room = str(best_entry['target'])
        npc['stay_until'] = 0
        npc.pop('_pending_stay', None)  # type: ignore[misc]
        if npc.get('location') != target_room:
            if not self.move_npc(npc['id'], target_room):
                npc['path'] = []
                npc['target_location'] = None
                npc['move_acc'] = 0.0
        return True

    def _apply_mandatory_schedule(self, npc: NPCData) -> bool:
        entry = self._pick_matching_schedule(npc, mandatory=True)
        if entry is None:
            return False
        target = entry.get('target')
        if isinstance(target, str) and target in self.game.rooms:
            npc['stay_until'] = 0
            npc.pop('_pending_stay', None)  # type: ignore[misc]
            if npc.get('location') != target:
                if not self.move_npc(npc['id'], target):
                    npc['path'] = []
                    npc['target_location'] = None
                    npc['move_acc'] = 0.0
            return True

        rooms = {
            rid: w
            for rid, w in self._entry_rooms(entry).items()
            if rid in self.game.rooms
        }
        if not rooms:
            return False
        if len(rooms) == 1:
            chosen = next(iter(rooms))
            npc['stay_until'] = 0
            npc.pop('_pending_stay', None)  # type: ignore[misc]
            if npc.get('location') != chosen:
                if not self.move_npc(npc['id'], chosen):
                    npc['path'] = []
                    npc['target_location'] = None
                    npc['move_acc'] = 0.0
            return True

        if npc.get('path') and npc.get('target_location') in rooms:
            return True
        current_loc = npc.get('location')
        if current_loc in rooms and self.game.time < int(npc.get('stay_until', 0)):
            return True
        room_ids = list(rooms.keys())
        weights = [rooms[rid] for rid in room_ids]
        chosen = self.game.rng.choices(room_ids, weights=weights, k=1)[0]
        stay_minutes = max(0, int(entry.get('stay_minutes', 5)))
        if chosen == current_loc:
            npc['stay_until'] = self.game.time + stay_minutes
            return True
        if self.move_npc(npc['id'], chosen):
            npc['_pending_stay'] = stay_minutes
            return True
        fallback_rooms = sorted(
            (rid for rid in room_ids if rid != chosen),
            key=lambda rid: rooms[rid],
            reverse=True,
        )
        for fallback in fallback_rooms:
            if fallback == current_loc:
                npc['stay_until'] = self.game.time + stay_minutes
                return True
            if self.move_npc(npc['id'], fallback):
                npc['_pending_stay'] = stay_minutes
                return True
        npc['path'] = []
        npc['target_location'] = None
        npc['move_acc'] = 0.0
        return True

    def _act_schedule(self, npc: NPCData, sys: AISystem) -> bool:
        entry = sys._pick_matching_schedule(npc, mandatory=False)
        if entry is None:
            return False
        rooms = sys._entry_rooms(entry)
        valid_rooms = {rid: w for rid, w in rooms.items() if rid in sys.game.rooms}
        if not valid_rooms:
            return False

        if npc.get('path') and npc.get('target_location') in valid_rooms:
            return True

        current_loc = npc.get('location')
        if current_loc in valid_rooms and sys.game.time < int(npc.get('stay_until', 0)):
            return True

        room_ids = list(valid_rooms.keys())
        weights = [valid_rooms[rid] for rid in room_ids]
        chosen = sys.game.rng.choices(room_ids, weights=weights, k=1)[0]
        stay_minutes = max(0, int(entry.get('stay_minutes', 5)))

        if chosen == current_loc:
            npc['stay_until'] = sys.game.time + stay_minutes
            return True

        if sys.move_npc(npc['id'], chosen):
            npc['_pending_stay'] = stay_minutes
            return True

        # Fallback: andere erreichbare Räume aus der Zone in absteigender Gewichtung prüfen
        fallback_rooms = sorted(
            (rid for rid in room_ids if rid != chosen),
            key=lambda rid: valid_rooms[rid],
            reverse=True,
        )
        for fallback in fallback_rooms:
            if fallback == current_loc:
                npc['stay_until'] = sys.game.time + stay_minutes
                return True
            if sys.move_npc(npc['id'], fallback):
                npc['_pending_stay'] = stay_minutes
                return True

        npc['stay_until'] = sys.game.time + stay_minutes
        return True

    # --- CONDITIONS ---

    def _cond_player_visible(self, npc: NPCData, sys: AISystem) -> bool:
        if sys.game.hidden_in:
            return False
        npc_loc = npc.get('location')
        if sys.game.location == npc_loc:
            return not sys.game.is_room_dark(npc_loc)
        if (
            not isinstance(npc_loc, str)
            or npc_loc not in sys.game.rooms
            or sys.game.is_room_dark(sys.game.location)
        ):
            return False
        for conn in sys.game.connections.get_connections_from(npc_loc):
            if conn.kind == "portal" and conn.clear_sight and conn.target_room == sys.game.location:
                return True
        return False

    def _cond_player_near(self, npc: NPCData, sys: AISystem) -> bool:
        if sys.game.hidden_in:
            return False
        if sys.game.location == npc['location']:
            return True
        path = sys.game.pathfinder.find_path(npc['location'], sys.game.location)
        return path is not None and len(path) == 1

    def _cond_not_greeted(self, npc: NPCData, sys: AISystem) -> bool:
        return not npc.get('has_greeted', False)

    def _cond_hear_noise(self, npc: NPCData, sys: AISystem) -> bool:
        return npc.get('memory', {}).get('last_noise_loc') is not None

    # --- ACTIONS ---

    def _act_idle(self, npc: NPCData, sys: AISystem) -> bool:
        return True

    def _act_greet_player(self, npc: NPCData, sys: AISystem) -> bool:
        # Sicherheitscheck: Nur grüßen, wenn Spieler da ist oder durch klares Portal sichtbar
        if sys.game.location == npc['location']:
            if not sys.game.is_room_dark(npc['location']):
                sys.game.log('character', Texts.NPC_NODS.format(npc=sys.get_display_name(npc)))
                npc['has_greeted'] = True
        elif self._cond_player_visible(npc, sys):
            npc_room = sys.game.rooms.get(npc['location'], {})
            room_name = npc_room.get(ATTR_NAME, npc['location'])
            sys.game.log(
                'character',
                Texts.NPC_SPOTS_THROUGH_PORTAL.format(
                    npc=sys.get_display_name(npc), room=room_name
                ),
            )
            npc['has_greeted'] = True
        return True

    def _act_idle_nervous(self, npc: NPCData, sys: AISystem) -> bool:
        if (
            sys.game.location == npc['location']
            and not sys.game.is_room_dark(npc['location'])
            and sys.game.rng.random() < 0.1
        ):
            sys.game.log('character', Texts.NPC_NERVOUS.format(npc=sys.get_display_name(npc)))
        return True

    def _act_flee(self, npc: NPCData, sys: AISystem) -> bool:
        current = npc['location']
        player_loc = sys.game.location
        if current not in sys.game.rooms:
            return False
        can_open = bool(npc.get('can_open_doors', False))
        neighbors = sys.game.connections.get_passable_neighbors(
            current, can_open_unlocked_doors=can_open
        )
        best_exit = next(
            (target for target, _dir, _portal in neighbors if target != player_loc),
            None,
        )
        if best_exit:
            return sys.move_npc(npc['id'], best_exit)
        return False

    def _act_patrol(self, npc: NPCData, sys: AISystem) -> bool:
        waypoints = npc.get('waypoints', [])
        if not waypoints:
            return False
        if npc.get('target_location') and npc.get('path'):
            return True
        if npc.get('target_location') and not npc.get('path'):
            npc['target_location'] = None

        n_wp = len(waypoints)
        idx = int(npc.get('waypoint_index', 0)) % n_wp
        for offset in range(n_wp):
            cand_idx = (idx + offset) % n_wp
            target = waypoints[cand_idx]
            if npc['location'] == target:
                next_idx = (cand_idx + 1) % n_wp
                next_target = waypoints[next_idx]
                if next_target != target and sys.move_npc(npc['id'], next_target):
                    npc['waypoint_index'] = next_idx
                    return True
                continue
            if sys.move_npc(npc['id'], target):
                npc['waypoint_index'] = cand_idx
                return True
        npc['waypoint_index'] = (idx + 1) % n_wp
        return False

    def _act_investigate_noise(self, npc: NPCData, sys: AISystem) -> bool:
        target = npc.get('memory', {}).get('last_noise_loc')
        if not target:
            return False

        if npc['location'] == target:
            if sys.game.location == npc['location'] and not sys.game.is_room_dark(npc['location']):
                sys.game.log('character', Texts.NPC_SEARCHING.format(npc=sys.get_display_name(npc)))
            npc['memory']['last_noise_loc'] = None
            return True

        if not sys.move_npc(npc['id'], target):
            npc['memory']['last_noise_loc'] = None
            return False
        return True

    # --- MOVEMENT LOGIC ---

    def move_npc(self, npc_id: str, target_room_id: str, instant: bool = False) -> bool:
        npc = self._find_npc(npc_id)
        if not npc or target_room_id not in self.game.rooms:
            return False

        if instant:
            npc['location'] = target_room_id
            npc['level'] = 0
            npc['path'] = []
            npc['target_location'] = None
            return True

        start_room = npc.get('location')
        if start_room == target_room_id:
            npc['path'] = []
            npc['target_location'] = None
            return True

        if npc.get('target_location') == target_room_id and npc.get('path'):
            return True

        path = self.game.pathfinder.find_path(
            start_room,
            target_room_id,
            can_open_unlocked_doors=bool(npc.get('can_open_doors', False)),
        )
        if path:
            npc['path'] = path
            npc['target_location'] = target_room_id
            if 'move_acc' not in npc:
                npc['move_acc'] = 0.0
            return True
        return False

    @staticmethod
    def _find_closed_unlocked_blocker(
        game: GameState,
        old_room_id: str,
        chosen_dir: str | None,
        portal_obj: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        """Liefert eine geschlossene, unverschlossene Tür/Luke auf der Kante (falls vorhanden)."""
        if portal_obj is not None:
            if (
                portal_obj.get("openable", False)
                and not portal_obj.get("is_open", True)
                and not portal_obj.get("is_locked", False)
            ):
                return portal_obj
            return None
        if chosen_dir:
            for door in get_exit_doors(game, old_room_id, chosen_dir):
                if not door.get("is_open", True) and not door.get("is_locked", False):
                    return door
        return None

    def _warn_imminent_approach(self, npc: NPCData) -> None:
        """Warnt den Spieler über Schritte oder Sichtkontakt, wenn ein NPC seinen Raum ansteuert."""
        player_loc = self.game.location
        adj_room = npc.get("location")
        path = npc.get("path")
        active_order = npc.get("active_order")
        if (
            npc.get("remote_comms", False)
            or not isinstance(adj_room, str)
            or adj_room not in self.game.rooms
            or adj_room == player_loc
            or not isinstance(path, list)
            or not path
            or player_loc not in path[:3]
            or npc.get("_door_prewarn_id")
            or (
                isinstance(active_order, dict)
                and active_order.get("type") in {"follow", "move", "goto"}
            )
        ):
            if not npc.get("_door_prewarn_id"):
                npc.pop("_approach_warn_sig", None)  # type: ignore[misc]
            return

        # Vorschlag B: Sichtkontakt durch ein clear_sight-Portal (auch 2-3 Schritte entfernt)
        if not self.game.hidden_in and not self.game.is_room_dark(adj_room):
            for conn in self.game.connections.get_connections_from(player_loc):
                if (
                    conn.kind == "portal"
                    and conn.clear_sight
                    and conn.target_room == adj_room
                    and conn.portal_obj is not None
                ):
                    sig = ("sight", adj_room, player_loc)
                    if npc.get("_approach_warn_sig") != sig:
                        npc["_approach_warn_sig"] = sig  # type: ignore[typeddict-unknown-key]
                        self.game.log(
                            "event",
                            Texts.NPC_APPROACH_PORTAL_SIGHT.format(
                                portal=conn.portal_obj[ATTR_NAME],
                                npc=self.get_display_name(npc),
                            ),
                        )
                    return

        # Vorschlag A: Hörbare Schritte aus dem direkt angrenzenden Raum (1 Schritt vor Eintritt)
        if path[0] != player_loc:
            prev_sig = npc.get("_approach_warn_sig")
            if isinstance(prev_sig, tuple) and len(prev_sig) >= 2 and prev_sig[1] != adj_room:
                npc.pop("_approach_warn_sig", None)  # type: ignore[misc]
            return

        vol, direction = self.game.acoustics.get_audibility_info(
            adj_room, player_loc, use_player_tools=False
        )
        if vol >= 0.15:
            sig = ("sound", adj_room, player_loc)
            if npc.get("_approach_warn_sig") != sig:
                npc["_approach_warn_sig"] = sig  # type: ignore[typeddict-unknown-key]
                if direction:
                    dir_txt = direction[0].upper() + direction[1:]
                    self.game.log(
                        "event",
                        Texts.NPC_APPROACH_FOOTSTEPS_DIR.format(direction=dir_txt),
                    )
                else:
                    self.game.log("event", Texts.NPC_APPROACH_FOOTSTEPS_GENERIC)

    def _handle_movement(self, npc: NPCData, minutes: int) -> None:
        path = npc.get('path')
        if not path:
            npc.pop("_door_prewarn_id", None)  # type: ignore[misc]
            return

        can_open = bool(npc.get('can_open_doors', False))
        speed = npc.get('speed', 1.0)
        current_acc = npc.get('move_acc', 0.0) + (speed * minutes)
        
        steps_taken = 0
        while current_acc >= 1.0 and path:
            next_room_id = path.pop(0)
            old_room_id = npc['location']
            if old_room_id not in self.game.rooms:
                npc['path'] = []
                npc['target_location'] = None
                npc['move_acc'] = 0.0
                npc.pop("_door_prewarn_id", None)  # type: ignore[misc]
                return
            matching_edges = [
                edge
                for edge in self.game.connections.get_passable_neighbors(
                    old_room_id,
                    respect_blockers=True,
                    can_open_unlocked_doors=can_open,
                )
                if edge[0] == next_room_id
            ]
            if not matching_edges:
                npc['path'] = []
                npc['target_location'] = None
                npc['move_acc'] = 0.0
                npc.pop("_door_prewarn_id", None)  # type: ignore[misc]
                return

            _, chosen_dir, portal_obj = matching_edges[0]
            blocker = (
                self._find_closed_unlocked_blocker(self.game, old_room_id, chosen_dir, portal_obj)
                if can_open
                else None
            )
            if blocker is not None and next_room_id == self.game.location:
                blocker_id = str(blocker.get(ATTR_ID) or blocker.get(ATTR_NAME, ""))
                if npc.get("_door_prewarn_id") != blocker_id:
                    npc["_door_prewarn_id"] = blocker_id  # type: ignore[typeddict-unknown-key]
                    path.insert(0, next_room_id)
                    npc["move_acc"] = max(0.0, current_acc - 1.0)
                    self.game.log(
                        "event",
                        Texts.NPC_DOOR_HANDLE_WARNING.format(door=blocker[ATTR_NAME]),
                    )
                    return
                npc.pop("_door_prewarn_id", None)  # type: ignore[misc]
            else:
                npc.pop("_door_prewarn_id", None)  # type: ignore[misc]

            if can_open:
                if portal_obj is not None:
                    if (
                        portal_obj.get('openable', False)
                        and not portal_obj.get('is_open', True)
                        and not portal_obj.get('is_locked', False)
                    ):
                        portal_obj['is_open'] = True
                        if (
                            (old_room_id == self.game.location or next_room_id == self.game.location)
                            and not self.game.is_room_dark(self.game.location)
                        ):
                            self.game.log(
                                'character',
                                Texts.NPC_OPENS_DOOR.format(
                                    npc=self.get_display_name(npc), door=portal_obj[ATTR_NAME]
                                ),
                            )
                elif chosen_dir:
                    for door in get_exit_doors(self.game, old_room_id, chosen_dir):
                        if not door.get('is_open', True) and not door.get('is_locked', False):
                            door['is_open'] = True
                            if (
                                (old_room_id == self.game.location or next_room_id == self.game.location)
                                and not self.game.is_room_dark(self.game.location)
                            ):
                                self.game.log(
                                    'character',
                                    Texts.NPC_OPENS_DOOR.format(
                                        npc=self.get_display_name(npc), door=door[ATTR_NAME]
                                    ),
                                )
            if portal_obj is not None:
                portal_conn = self.game.connections.build_portal_connection(old_room_id, portal_obj)
                if not portal_conn or not portal_conn.passable:
                    npc['path'] = []
                    npc['target_location'] = None
                    npc['move_acc'] = 0.0
                    npc.pop("_door_prewarn_id", None)  # type: ignore[misc]
                    return
            elif chosen_dir and not self.game.pathfinder._is_exit_passable(
                old_room_id, chosen_dir, can_open_unlocked=False
            ):
                npc['path'] = []
                npc['target_location'] = None
                npc['move_acc'] = 0.0
                npc.pop("_door_prewarn_id", None)  # type: ignore[misc]
                return
            
            npc['location'] = next_room_id
            npc['level'] = 0
            current_acc -= 1.0
            steps_taken += 1
            
            self._broadcast_movement(npc, old_room_id, next_room_id)
            if (
                self.game.dialogue_active
                and self.game.dialogue_partner is npc
                and next_room_id != self.game.location
            ):
                self.game.dialogue_system.end_dialogue(reason=Texts.EFFECT_PARTNER_LEFT)
            
        npc['move_acc'] = current_acc
        
        if not path and steps_taken > 0:
            npc['target_location'] = None
            npc['move_acc'] = 0.0
            if '_pending_stay' in npc:
                pending_stay = max(0, int(npc.pop('_pending_stay', 0)))  # type: ignore[misc]
                npc['stay_until'] = self.game.time + pending_stay

    def get_display_name(self, npc: NPCData) -> str:
        """Gibt den Anzeigenamen zurück (respektiert concealed_name auf aktiven Overrides)."""
        best_entry = self._get_active_override(npc)
        if best_entry is not None:
            cname = best_entry.get('concealed_name')
            if isinstance(cname, str) and cname.strip():
                return cname.strip()
        return str(npc[ATTR_NAME])

    def _broadcast_movement(self, npc: NPCData, old_room: str, new_room: str) -> None:
        player_loc = self.game.location
        npc_name = self.get_display_name(npc)

        if player_loc == old_room:
            if self.game.is_room_dark(player_loc):
                self.game.log('character', Texts.NPC_MOVES_IN_DARK)
            else:
                direction = self._get_exit_direction(old_room, new_room)
                dir_text = Texts.AI_DIR_TO.format(direction=direction) if direction else ""
                self.game.log('character', Texts.NPC_LEAVES.format(npc=npc_name, direction=dir_text))
        elif player_loc == new_room:
            if self.game.is_room_dark(player_loc):
                self.game.log('character', Texts.NPC_MOVES_IN_DARK)
            else:
                direction = self._get_exit_direction(new_room, old_room)
                dir_text = Texts.AI_DIR_FROM.format(direction=direction) if direction else ""
                self.game.log('character', Texts.NPC_ENTERS.format(npc=npc_name, direction=dir_text))

    def _get_exit_direction(self, source_id: str, target_id: str) -> str | None:
        room = self.game.rooms.get(source_id)
        if not room:
            return None
        for direction, dest in room.get('exits', {}).items():
            if dest == target_id:
                return Texts.direction_name(direction, long_form=True)
        return None

    def _find_npc(self, identifier: str) -> NPCData | None:
        return next((n for n in self.game.npcs if n.get('id') == identifier or n.get('name') == identifier), None)
    
    def notify_noise(self, origin_id: str, volume: float) -> None:
        source_volume = max(0.0, float(volume))
        if origin_id == self.game.location and hasattr(self.game, "passive_effects"):
            source_volume *= self.game.passive_effects.get_noise_multiplier()
        if hasattr(self.game, "clocks"):
            self.game.clocks.on_noise(origin_id, source_volume)
        for npc in self.game.npcs:
            if not CommonHandler.is_npc_active(npc) or npc.get('location') == LOC_VOID:
                continue
            if npc.get('behavior_id') != 'guard':
                continue
            propagated, _ = self.game.acoustics.get_audibility_info(
                origin_id, npc['location'], use_player_tools=False
            )
            threshold = 0.2
            if hasattr(self.game, "relationships"):
                rel = self.game.relationships.get(str(npc.get("id", "")))
                if float(rel.get("suspicion", 0)) >= 60.0 or rel.get("attitude") == "hostile":
                    threshold = 0.12
            if propagated * source_volume > threshold:
                if 'memory' not in npc:
                    npc['memory'] = {}
                npc['memory']['last_noise_loc'] = origin_id
