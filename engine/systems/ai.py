# narratrix_engine/engine/systems/ai.py
from __future__ import annotations

import random
from typing import TYPE_CHECKING, Any, Callable

from engine.access import get_exit_doors
from engine.constants import ATTR_NAME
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
            npc.pop('_effective_speed', None)  # type: ignore[misc]
            appt_info = self.game.schedule.get_active_appointment_for_npc(npc)
            if appt_info is not None:
                appt, eta, start_abs, _ = appt_info
                has_order = isinstance(npc.get('active_order'), dict)
                if not has_order or not self.game.schedule.can_player_override_appointment(appt):
                    if has_order:
                        npc['active_order'] = None
                        npc['path'] = []
                        npc['target_location'] = None
                        npc['move_acc'] = 0.0
                    target_room = str(appt['room'])
                    if npc.get('location') != target_room:
                        if eta is not None and (self.game.time + eta) > start_abs:
                            base_spd = max(0.1, float(npc.get('speed', 1.0)))
                            hurry = float(npc.get('hurry_speed', max(1.6, base_spd * 1.5)))
                            npc['_effective_speed'] = hurry  # type: ignore[typeddict-unknown-key]
                        if npc.get('target_location') != target_room:
                            self.game.schedule.leave_spot(npc)
                            npc['current_activity'] = None
                            if self.game.location == npc.get('location'):
                                self.game.log(
                                    'character',
                                    Texts.NPC_DEPARTS_APPOINTMENT.format(npc=npc[ATTR_NAME]),
                                )
                            self.move_npc(npc['id'], target_room)
                        self._handle_movement(npc, minutes)
                    else:
                        self.game.schedule.leave_spot(npc)
                        npc['current_activity'] = str(appt.get('activity', 'meeting'))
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
            target_room = (
                self.game.player_transit['to']
                if isinstance(self.game.player_transit, dict)
                else self.game.location
            )
            if npc_loc in self.game.rooms and npc_loc != target_room:
                self.move_npc(npc['id'], target_room)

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
        if 'condition' in entry:
            return self.game.events.evaluate_condition(entry['condition'])
        return True

    def _pick_matching_schedule(
        self, npc: NPCData, mandatory: bool
    ) -> dict[str, Any] | None:
        schedule = self.game.schedule.get_effective_schedule(npc)
        if not schedule:
            return None
        best_entry: dict[str, Any] | None = None
        best_priority = float('-inf')
        for idx, entry in enumerate(schedule):
            if not isinstance(entry, dict):
                continue
            if bool(entry.get('mandatory', False)) != mandatory:
                continue
            if not self.game.schedule.is_entry_active(npc, entry):
                continue
            rooms, _ = self.game.schedule.resolve_entry_targets(npc, entry)
            if not rooms and entry.get('activity') != 'search':
                continue
            prio = float(entry.get('priority', 0.0))
            if best_entry is None or prio > best_priority:
                best_entry = dict(entry)
                best_entry.setdefault('_slot_key', str(entry.get('id') or idx))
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
            self.game.schedule.leave_spot(npc)
            npc['current_activity'] = None
            self.move_npc(npc['id'], target_room)
        return True

    def _apply_mandatory_schedule(self, npc: NPCData) -> bool:
        entry = self._pick_matching_schedule(npc, mandatory=True)
        if entry is None:
            return False
        rooms, spot_id = self.game.schedule.resolve_entry_targets(npc, entry)
        target = next(iter(rooms)) if len(rooms) == 1 else None
        if not target:
            if not rooms:
                return False
            target = max(rooms.items(), key=lambda kv: kv[1])[0]
        if target not in self.game.rooms:
            return False
        npc['stay_until'] = 0
        npc.pop('_pending_stay', None)  # type: ignore[misc]
        if npc.get('location') != target:
            self.game.schedule.leave_spot(npc)
            npc['current_activity'] = None
            self.move_npc(npc['id'], target)
        else:
            self.game.schedule.apply_activity(npc, entry, spot_id=spot_id)
        return True

    def _act_schedule(self, npc: NPCData, sys: AISystem) -> bool:
        entry = sys._pick_matching_schedule(npc, mandatory=False)
        if entry is None:
            sys.game.schedule.apply_activity(npc, None)
            return False
        if entry.get('activity') == 'search':
            return sys.game.schedule.execute_search(npc, entry)

        rooms, spot_id = sys.game.schedule.resolve_entry_targets(npc, entry)
        valid_rooms = {rid: w for rid, w in rooms.items() if rid in sys.game.rooms}
        if not valid_rooms:
            return False

        if npc.get('path') and npc.get('target_location') in valid_rooms:
            return True

        current_loc = npc.get('location')
        is_clock_slot = isinstance(entry.get('start_time'), str)
        if current_loc in valid_rooms and (
            is_clock_slot or sys.game.time < int(npc.get('stay_until', 0))
        ):
            chosen_slot = sys.game.schedule.pick_slot_target(
                npc, entry, valid_rooms, str(entry.get('_slot_key', ''))
            )
            if not is_clock_slot or chosen_slot == current_loc:
                sys.game.schedule.apply_activity(npc, entry, spot_id=spot_id)
                return True

        chosen = sys.game.schedule.pick_slot_target(
            npc, entry, valid_rooms, str(entry.get('_slot_key', ''))
        )
        stay_minutes = max(0, int(entry.get('stay_minutes', 5)))

        if chosen == current_loc:
            npc['stay_until'] = sys.game.time + stay_minutes
            sys.game.schedule.apply_activity(npc, entry, spot_id=spot_id)
            return True

        sys.game.schedule.leave_spot(npc)
        npc['current_activity'] = None
        if sys.move_npc(npc['id'], chosen):
            npc['_pending_stay'] = stay_minutes
            return True

        # Fallback: andere erreichbare Räume aus der Zone in absteigender Gewichtung prüfen
        fallback_rooms = sorted(
            (rid for rid in room_ids if rid != chosen)
            if (room_ids := list(valid_rooms.keys()))
            else (),
            key=lambda rid: valid_rooms[rid],
            reverse=True,
        )
        for fallback in fallback_rooms:
            if fallback == current_loc:
                npc['stay_until'] = sys.game.time + stay_minutes
                sys.game.schedule.apply_activity(npc, entry, spot_id=spot_id)
                return True
            if sys.move_npc(npc['id'], fallback):
                npc['_pending_stay'] = stay_minutes
                return True

        npc['stay_until'] = sys.game.time + stay_minutes
        return True

    # --- CONDITIONS ---

    def _cond_player_visible(self, npc: NPCData, sys: AISystem) -> bool:
        if sys.game.schedule.is_npc_sleeping(npc):
            return False
        return sys.game.location == npc['location']

    def _cond_player_near(self, npc: NPCData, sys: AISystem) -> bool:
        if sys.game.location == npc['location']: return True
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
            if target != player_loc and sys.game.pathfinder._is_exit_passable(
                current, direction, actor=npc
            ):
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

        path = self.game.pathfinder.find_path(start_room, target_room_id, actor=npc)
        if path:
            npc['path'] = path
            npc['target_location'] = target_room_id
            if 'move_acc' not in npc:
                npc['move_acc'] = 0.0
            npc.pop('_opened_doors', None)  # type: ignore[misc]
            npc.pop('_step_cost', None)  # type: ignore[misc]
            
            if self.game.location == start_room:
                first_step = path[0]
                direction = self._get_exit_direction(start_room, first_step)
                dir_str = Texts.AI_DIR_TO.format(direction=direction) if direction else ""
                self.game.log('character', Texts.NPC_DEPARTS.format(npc=npc[ATTR_NAME], direction=dir_str))
            return True
        return False

    def _handle_movement(self, npc: NPCData, minutes: int) -> None:
        path = npc.get('path')
        if not path:
            return

        speed = max(0.1, float(npc.get('_effective_speed') or npc.get('speed', 1.0)))
        current_acc = float(npc.get('move_acc', 0.0)) + float(minutes)
        steps_taken = 0

        while path:
            next_room_id = path[0]
            old_room_id = npc['location']
            if old_room_id not in self.game.rooms:
                npc['path'] = []
                npc['target_location'] = None
                npc['move_acc'] = 0.0
                npc.pop('_opened_doors', None)  # type: ignore[misc]
                npc.pop('_step_cost', None)  # type: ignore[misc]
                return

            exits = self.game.rooms[old_room_id].get('exits', {})
            best_dir: str | None = None
            best_cost: float | None = None
            for dir_key, dest in exits.items():
                if dest != next_room_id:
                    continue
                cost = self.game.pathfinder._exit_traversal_cost(
                    old_room_id, dir_key, respect_blockers=True, actor=npc, speed=speed
                )
                if cost is not None and (best_cost is None or cost < best_cost):
                    best_cost = cost
                    best_dir = dir_key

            if best_dir is None or best_cost is None:
                npc['path'] = []
                npc['target_location'] = None
                npc['move_acc'] = 0.0
                npc.pop('_opened_doors', None)  # type: ignore[misc]
                npc.pop('_step_cost', None)  # type: ignore[misc]
                return

            opened_doors = npc.setdefault('_opened_doors', [])  # type: ignore[misc]
            opened_ids = {entry[0] for entry in opened_doors if isinstance(entry, (list, tuple))}
            doors = get_exit_doors(self.game, old_room_id, best_dir)
            door_extra = 0
            for door in doors:
                door_id = str(door.get('id', ''))
                if not door.get('is_open', True):
                    passable, extra = self.game.pathfinder.can_npc_pass_door(npc, door)
                    if not passable:
                        npc['path'] = []
                        npc['target_location'] = None
                        npc['move_acc'] = 0.0
                        npc.pop('_opened_doors', None)  # type: ignore[misc]
                        npc.pop('_step_cost', None)  # type: ignore[misc]
                        return
                    was_locked = bool(door.get('is_locked', False))
                    door['is_locked'] = False
                    door['is_open'] = True
                    self.game.bump_topology_rev()
                    if door_id and door_id not in opened_ids:
                        opened_doors.append((door_id, was_locked))
                        opened_ids.add(door_id)
                    if self.game.location in {old_room_id, next_room_id}:
                        self.game.log(
                            'character',
                            Texts.NPC_OPENS_DOOR.format(
                                npc=npc[ATTR_NAME], door=door[ATTR_NAME]
                            ),
                        )
                    self.notify_noise(old_room_id, 0.3, ignore_npc_id=str(npc.get('id', '')))
                    current_acc -= float(extra)

            base_edge_time = self.game.pathfinder.get_edge_time(old_room_id, best_dir)
            step_cost = base_edge_time / speed
            npc['_step_cost'] = step_cost  # type: ignore[typeddict-unknown-key]

            if current_acc < step_cost:
                break

            path.pop(0)
            current_acc -= step_cost
            npc['location'] = next_room_id
            npc['level'] = 0
            npc['_last_step'] = (self.game.time, old_room_id, next_room_id)  # type: ignore[typeddict-unknown-key]
            steps_taken += 1

            pending_close = npc.pop('_opened_doors', [])  # type: ignore[misc]
            for door_id, was_locked in pending_close:
                door_obj = self.game.objects.get(door_id)
                if not door_obj:
                    continue
                if was_locked or npc.get('closes_doors', False):
                    door_obj['is_open'] = False
                    if was_locked:
                        door_obj['is_locked'] = True
                    self.game.bump_topology_rev()
                    if self.game.location in {old_room_id, next_room_id}:
                        self.game.log(
                            'character',
                            Texts.NPC_CLOSES_DOOR.format(
                                npc=npc[ATTR_NAME], door=door_obj[ATTR_NAME]
                            ),
                        )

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
            npc.pop('_step_cost', None)  # type: ignore[misc]
            if '_pending_stay' in npc:
                pending_stay = max(0, int(npc.pop('_pending_stay', 0)))  # type: ignore[misc]
                npc['stay_until'] = self.game.time + pending_stay

    def _broadcast_movement(self, npc: NPCData, old_room: str, new_room: str) -> None:
        player_loc = self.game.location
        npc_name = npc[ATTR_NAME]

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
    
    def notify_noise(
        self, origin_id: str, volume: float, *, ignore_npc_id: str | None = None
    ) -> None:
        source_volume = max(0.0, float(volume))
        for npc in self.game.npcs:
            if ignore_npc_id and npc.get('id') == ignore_npc_id:
                continue
            npc_loc = npc.get('location')
            if not isinstance(npc_loc, str) or npc_loc not in self.game.rooms:
                continue
            propagated, _ = self.game.acoustics.get_audibility_info(
                origin_id, npc_loc, use_player_tools=False
            )
            heard = propagated * source_volume
            if self.game.schedule.is_npc_sleeping(npc):
                act_def = self.game.schedule.get_activity_def(npc.get('current_activity'))
                wake_threshold = float(act_def.get('wake_threshold', 0.35))
                if heard > wake_threshold:
                    self.game.schedule.wake_npc(npc, by_player=False, reason='noise')
            if npc.get('behavior_id') != 'guard':
                continue
            if heard > 0.2:
                if 'memory' not in npc:
                    npc['memory'] = {}
                npc['memory']['last_noise_loc'] = origin_id
