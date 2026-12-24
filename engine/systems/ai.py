# narratrix_engine/engine/systems/ai.py
from __future__ import annotations

import random
from typing import TYPE_CHECKING, Any, Callable

from engine.access import get_exit_doors
from engine.constants import ATTR_NAME, LOC_VOID
from engine.handlers.common import CommonHandler
from engine.strings import Texts
from engine.schema import NPCData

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
            if not CommonHandler.is_npc_active(npc) or npc.get("location") == LOC_VOID:
                continue
            self._prepare_active_order(npc)
            self._handle_movement(npc, minutes)
            if self._finalize_or_hold_active_order(npc):
                continue
            if self._apply_active_override(npc):
                continue
            if self._apply_mandatory_schedule(npc):
                continue

            behavior_id = npc.get('behavior_id', 'idle')
            tree = self.trees.get(behavior_id)
            
            if tree:
                tree.execute(npc, self)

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
            if npc.get('location') == active.get('target') or not npc.get('path'):
                npc['active_order'] = {'type': 'stay'}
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

    def _apply_active_override(self, npc: NPCData) -> bool:
        overrides = npc.get('overrides')
        if not isinstance(overrides, list) or not overrides:
            return False
        best_entry: dict[str, Any] | None = None
        best_priority = float('-inf')
        for entry in overrides:
            if not isinstance(entry, dict):
                continue
            target = entry.get('target')
            if not isinstance(target, str) or target not in self.game.rooms:
                continue
            if not self.game.events.evaluate_condition(entry.get('condition')):
                continue
            prio = float(entry.get('priority', 50.0))
            if best_entry is None or prio > best_priority:
                best_entry = entry
                best_priority = prio
        if best_entry is None:
            return False
        target_room = str(best_entry['target'])
        npc['stay_until'] = 0
        npc.pop('_pending_stay', None)  # type: ignore[misc]
        if npc.get('location') != target_room:
            self.move_npc(npc['id'], target_room)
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
                self.move_npc(npc['id'], target)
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
                self.move_npc(npc['id'], chosen)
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
        return sys.game.location == npc['location'] and not sys.game.hidden_in

    def _cond_player_near(self, npc: NPCData, sys: AISystem) -> bool:
        if sys.game.location == npc['location']:
            return not sys.game.hidden_in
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
        # Sicherheitscheck: Nur grüßen, wenn Spieler da ist
        if sys.game.location == npc['location']:
            sys.game.log('character', Texts.NPC_NODS.format(npc=npc[ATTR_NAME]))
            npc['has_greeted'] = True
        return True

    def _act_idle_nervous(self, npc: NPCData, sys: AISystem) -> bool:
        if sys.game.location == npc['location'] and sys.game.rng.random() < 0.1:
            sys.game.log('character', Texts.NPC_NERVOUS.format(npc=npc[ATTR_NAME]))
        return True

    def _act_flee(self, npc: NPCData, sys: AISystem) -> bool:
        current = npc['location']
        player_loc = sys.game.location
        room = sys.game.rooms.get(current)
        if not room:
            return False
        best_exit = None
        for direction, target in room.get('exits', {}).items():
            if target != player_loc and sys.game.pathfinder._is_exit_passable(current, direction):
                best_exit = target
                break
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

        idx = int(npc.get('waypoint_index', 0)) % len(waypoints)
        npc['waypoint_index'] = idx
        target = waypoints[idx]

        if npc['location'] == target:
            idx = (idx + 1) % len(waypoints)
            npc['waypoint_index'] = idx
            target = waypoints[idx]

        return sys.move_npc(npc['id'], target)

    def _act_investigate_noise(self, npc: NPCData, sys: AISystem) -> bool:
        target = npc.get('memory', {}).get('last_noise_loc')
        if not target:
            return False

        if npc['location'] == target:
            if sys.game.location == npc['location']:
                sys.game.log('character', Texts.NPC_SEARCHING.format(npc=npc[ATTR_NAME]))
            npc['memory']['last_noise_loc'] = None
            return True

        if not sys.move_npc(npc['id'], target):
            npc['memory']['last_noise_loc'] = None
            return False
        return True

    # --- MOVEMENT LOGIC ---

    def move_npc(self, npc_id: str, target_room_id: str, instant: bool = False) -> bool:
        npc = self._find_npc(npc_id)
        if not npc or target_room_id not in self.game.rooms: return False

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

    def _handle_movement(self, npc: NPCData, minutes: int) -> None:
        path = npc.get('path')
        if not path: return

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
                return
            exits = self.game.rooms[old_room_id].get('exits', {})
            matching_dirs = [
                key
                for key, value in exits.items()
                if value == next_room_id
                and self.game.pathfinder._is_exit_passable(
                    old_room_id, key, can_open_unlocked=can_open
                )
            ]
            if not matching_dirs:
                npc['path'] = []
                npc['target_location'] = None
                npc['move_acc'] = 0.0
                return
            if can_open:
                for door in get_exit_doors(self.game, old_room_id, matching_dirs[0]):
                    if not door.get('is_open', True) and not door.get('is_locked', False):
                        door['is_open'] = True
                        if old_room_id == self.game.location or next_room_id == self.game.location:
                            self.game.log(
                                'character',
                                Texts.NPC_OPENS_DOOR.format(
                                    npc=npc[ATTR_NAME], door=door[ATTR_NAME]
                                ),
                            )
            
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
        overrides = npc.get('overrides')
        if isinstance(overrides, list) and overrides:
            best_name: str | None = None
            best_priority = float('-inf')
            for entry in overrides:
                if not isinstance(entry, dict):
                    continue
                cname = entry.get('concealed_name')
                if not isinstance(cname, str) or not cname.strip():
                    continue
                if not self._is_schedule_entry_active(entry):
                    continue
                prio = float(entry.get('priority', 50.0))
                if best_name is None or prio > best_priority:
                    best_name = cname.strip()
                    best_priority = prio
            if best_name is not None:
                return best_name
        return str(npc[ATTR_NAME])

    def _broadcast_movement(self, npc: NPCData, old_room: str, new_room: str) -> None:
        player_loc = self.game.location
        npc_name = self.get_display_name(npc)

        if player_loc == old_room:
            direction = self._get_exit_direction(old_room, new_room)
            dir_text = Texts.AI_DIR_TO.format(direction=direction) if direction else ""
            self.game.log('character', Texts.NPC_LEAVES.format(npc=npc_name, direction=dir_text))
        elif player_loc == new_room:
            direction = self._get_exit_direction(new_room, old_room)
            dir_text = Texts.AI_DIR_FROM.format(direction=direction) if direction else ""
            self.game.log('character', Texts.NPC_ENTERS.format(npc=npc_name, direction=dir_text))

    def _get_exit_direction(self, source_id: str, target_id: str) -> str | None:
        room = self.game.rooms.get(source_id)
        if not room: return None
        for direction, dest in room.get('exits', {}).items():
            if dest == target_id: return Texts.direction_name(direction, long_form=True)
        return None

    def _find_npc(self, identifier: str) -> NPCData | None:
        return next((n for n in self.game.npcs if n.get('id') == identifier or n.get('name') == identifier), None)
    
    def notify_noise(self, origin_id: str, volume: float) -> None:
        source_volume = max(0.0, float(volume))
        for npc in self.game.npcs:
            if not CommonHandler.is_npc_active(npc) or npc.get('location') == LOC_VOID:
                continue
            if npc.get('behavior_id') != 'guard':
                continue
            propagated, _ = self.game.acoustics.get_audibility_info(
                origin_id, npc['location'], use_player_tools=False
            )
            if propagated * source_volume > 0.2:
                if 'memory' not in npc:
                    npc['memory'] = {}
                npc['memory']['last_noise_loc'] = origin_id
