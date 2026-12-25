from __future__ import annotations

from typing import TYPE_CHECKING

from engine.access import (
    get_connecting_doors,
    get_exit_doors,
    is_directly_reachable,
    reach_error,
)
from engine.constants import (
    ATTR_CLIMBABLE,
    ATTR_ID,
    ATTR_NAME,
    FILTER_ROOM,
    STATE_BROKEN,
    TYPE_CONTAINER,
    TYPE_SCENERY,
)
from engine.resolver import AmbiguityError, ResolutionError, Resolver
from engine.schema import ObjectData
from engine.strings import Texts
from engine.handlers.common import CommonHandler

if TYPE_CHECKING:
    from engine.game_state import GameState

_CLIMB_FILLERS: frozenset[str] = frozenset(
    {"auf", "on", "in", "im", "an", "nach", "zu", "zur", "zum", "wieder", "den", "die", "das", "der", "dem"}
)
_CLIMB_UP_WORDS: frozenset[str] = frozenset({"up", "hoch", "rauf", "oben", "hinauf"})
_CLIMB_DOWN_WORDS: frozenset[str] = frozenset({"down", "runter", "ab", "unten", "hinunter", "hinab", "boden"})


class MovementHandler:
    @staticmethod
    def _list_room_items(game: GameState, room_id: str) -> None:
        visible_items: list[str] = []
        room_objects = [o for o in game.objects.values() if o['location'] == room_id]
        for door in get_connecting_doors(game, room_id):
            if door not in room_objects:
                room_objects.append(door)
        for obj in room_objects:
                if obj.get('type') == TYPE_SCENERY: continue
                
                obj_level = obj.get('level', 0)
                level_info = ""
                
                if obj_level != game.elevation:
                    if obj_level > game.elevation: level_info = Texts.LEVEL_INFO_UP.format(level=obj_level)
                    else: level_info = Texts.LEVEL_INFO_DOWN.format(level=obj_level)

                name = obj[ATTR_NAME]
                
                if obj.get('type') == TYPE_CONTAINER:
                    if obj.get('is_open'): name += Texts.CONTAINER_OPEN
                    else: name += Texts.CONTAINER_CLOSED
                
                if obj.get('is_resource') and obj.get('count', 1) > 1:
                    name = f"{obj['count']}x {name}"

                visible_items.append(f"{name}{level_info}")
        
        if visible_items:
            game.log('info', Texts.MOVE_SEE_ITEMS.format(', '.join(visible_items)))

        visible_npcs = CommonHandler.format_visible_npcs(game, room_id)
        if visible_npcs:
            game.log('character', Texts.LOOK_PERSONS.format(', '.join(visible_npcs)))

    @staticmethod
    def handle(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            exit_hide_words = {
                "raus",
                "out",
                "verlasse",
                "verlassen",
                "versteck",
                "exit",
                "heraus",
                "herauskommen",
                "rauskommen",
            }
            if any(w.lower() in exit_hide_words for w in args):
                game.hidden_in = None
                game.log('success', Texts.MOVE_LEAVE_HIDE)
                game.log('location', game.rooms[game.location][ATTR_NAME])
                desc = game.render_room_desc(game.location)
                game.log('story', desc)
                MovementHandler._list_room_items(game, game.location)
                return
            else:
                return game.log('error', Texts.MOVE_STILL_HIDDEN)

        if not args:
            return game.log('error', Texts.MOVE_NO_DEST)

        vocab_dirs = game.config.get('vocabulary', {}).get('directions', {})
        target_dir: str | None = None
        filler_preps = {"nach", "in", "gen", "richtung", "zum", "zur", "den", "dem", "der", "die", "das"}
        filtered_args = [w.lower() for w in args if w.lower() not in filler_preps]
        candidate_words = filtered_args if filtered_args else [args[0].lower()]

        for word in candidate_words:
            for canonical, synonyms in vocab_dirs.items():
                if word == canonical or word in synonyms:
                    target_dir = canonical
                    break
            if target_dir:
                break

        is_known_direction: bool = target_dir is not None
        if not target_dir:
            target_dir = candidate_words[0]
        
        room = game.rooms[game.location]
        exits = room.get('exits', {})
        
        if target_dir in exits:
            target_id = exits[target_dir]
            
            blocked = False
            blocker_name = ""
            for obj in get_exit_doors(game, game.location, target_dir):
                if not obj.get('is_open', True) and obj.get('state') != STATE_BROKEN:
                    blocked = True
                    blocker_name = obj[ATTR_NAME]
                    break
            
            if blocked:
                game.log('error', Texts.MOVE_BLOCKED.format(blocker=blocker_name))
            else:
                game.location = target_id
                game.elevation = 0 
                game.visit_room(target_id)
                
                game.log('location', game.rooms[target_id][ATTR_NAME])
                desc = game.render_room_desc(target_id)
                game.log('story', desc)
                gravity = game.get_room_gravity(target_id)
                if gravity <= CommonHandler.ZERO_G_EPSILON:
                    game.log('info', Texts.LOOK_ZERO_G)
                elif abs(gravity - 1.0) > 1e-3:
                    game.log('info', Texts.LOOK_GRAVITY_INFO.format(gravity=gravity))
                
                visible_exits = [k for k in game.rooms[target_id].get('exits', {}).keys()]
                exit_names = [Texts.direction_name(d) for d in visible_exits]
                if exit_names: game.log('info', Texts.LOOK_EXITS.format(', '.join(exit_names)))
                
                MovementHandler._list_room_items(game, target_id)
                game.tick(1) 
        elif target_dir == "down" and game.elevation > 0:
            MovementHandler.climb(game, ["down"])
        elif target_dir == "up":
            climbables = MovementHandler._find_upward_climbables(game)
            if climbables:
                MovementHandler._climb_target(game, climbables[0])
            elif CommonHandler.is_zero_gravity(game):
                MovementHandler._float_vertical(game, direction="up")
            elif game.elevation > 0:
                game.log('error', Texts.MOVE_CLIMB_ALREADY_UP)
            else:
                game.log('error', Texts.MOVE_NO_WAY.format(target=target_dir))
        else:
            if is_known_direction:
                game.log('error', Texts.MOVE_NO_WAY.format(target=Texts.direction_name(target_dir)))
                return
            try:
                climb_candidate = Resolver.resolve_target(
                    game, candidate_words, location_filter=FILTER_ROOM, verb="climb"
                )
            except ResolutionError:
                climb_candidate = None
            except AmbiguityError as err:
                climbable_candidates = [
                    c for c in err.candidates if c.get(ATTR_CLIMBABLE, False)
                ]
                if len(climbable_candidates) == 1:
                    MovementHandler._climb_target(game, climbable_candidates[0])
                    return
                if len(climbable_candidates) > 1:
                    raise AmbiguityError(climbable_candidates, err.query_words)
                climb_candidate = None
            if climb_candidate and climb_candidate.get(ATTR_CLIMBABLE, False):
                MovementHandler.climb(game, candidate_words)
            else:
                game.log('error', Texts.MOVE_NO_WAY.format(target=target_dir))

    @staticmethod
    def _room_elevation_levels(game: GameState, room_id: str) -> list[int]:
        levels: set[int] = {0}
        for obj in game.objects.values():
            if obj.get("location") != room_id:
                continue
            levels.add(int(obj.get("level", 0)))
            target_elev = obj.get("target_elevation")
            if isinstance(target_elev, (int, float)) and not isinstance(target_elev, bool):
                levels.add(int(target_elev))
        for npc in game.npcs:
            if npc.get("location") == room_id:
                levels.add(int(npc.get("level", 0)))
        return sorted(levels)

    @staticmethod
    def _float_vertical(game: GameState, direction: str) -> None:
        levels = MovementHandler._room_elevation_levels(game, game.location)
        if direction == "up":
            higher = [lvl for lvl in levels if lvl > game.elevation]
            if not higher:
                game.log('error', Texts.MOVE_CLIMB_ALREADY_UP)
                return
            game.elevation = higher[0]
            game.log('success', Texts.MOVE_FLOAT_UP.format(level=game.elevation))
        else:
            lower = [lvl for lvl in levels if lvl < game.elevation]
            new_level = lower[-1] if lower else 0
            game.elevation = new_level
            game.log('success', Texts.MOVE_FLOAT_DOWN.format(level=new_level))
        MovementHandler._list_room_items(game, game.location)
        game.tick(1)

    @staticmethod
    def _find_upward_climbables(game: GameState) -> list[ObjectData]:
        """Return reachable climbable objects leading above the player's current elevation."""
        current_room = game.rooms.get(game.location, {})
        climb_targets = current_room.get("climb_targets", {})
        candidates: list[ObjectData] = []
        for obj in game.objects.values():
            if obj.get("location") != game.location or not obj.get(ATTR_CLIMBABLE, False):
                continue
            if obj.get("state") == STATE_BROKEN:
                continue
            if not is_directly_reachable(game, obj, upward_reach=1):
                continue
            target_elev = obj.get("target_elevation")
            has_higher_elev = isinstance(target_elev, (int, float)) and target_elev > game.elevation
            dest = obj.get("destination")
            down_dest = current_room.get("exits", {}).get("down")
            is_downward_dest = bool(dest and down_dest == dest)
            has_passage = ("destination" in obj and not is_downward_dest) or obj.get(ATTR_ID) in climb_targets
            if has_higher_elev or has_passage:
                candidates.append(obj)
        candidates.sort(key=lambda obj: int(obj.get("level", 0)) > game.elevation)
        return candidates

    @staticmethod
    def _climb_target(game: GameState, target: ObjectData) -> None:
        if not is_directly_reachable(game, target, upward_reach=1):
            game.log('error', reach_error(game, target))
            return
        if not target.get(ATTR_CLIMBABLE, False):
            game.log('info', Texts.MOVE_CLIMB_CANNOT.format(target=target[ATTR_NAME]))
            return
        if target.get("state") == STATE_BROKEN:
            game.log('error', Texts.MOVE_CLIMB_BROKEN.format(target=target[ATTR_NAME]))
            return

        if 'target_elevation' in target:
            new_level = target['target_elevation']
            if new_level == game.elevation:
                game.log(
                    'info',
                    Texts.MOVE_CLIMB_ALREADY_THERE.format(
                        target=target[ATTR_NAME], level=new_level
                    ),
                )
                MovementHandler._list_room_items(game, game.location)
            else:
                game.elevation = new_level
                game.log(
                    'success',
                    Texts.MOVE_CLIMB_SUCCESS_LEVEL.format(
                        target=target[ATTR_NAME], level=new_level
                    ),
                )
                MovementHandler._list_room_items(game, game.location)
                game.tick(1)
            return

        if 'destination' in target:
            dest = target['destination']
            game.location = dest
            game.elevation = 0
            game.visit_room(dest)
            game.log('success', Texts.MOVE_CLIMB_SUCCESS_DEST.format(target=target[ATTR_NAME]))
            game.tick(1)

            game.log('location', game.rooms[dest][ATTR_NAME])
            game.log('story', game.render_room_desc(dest))
            MovementHandler._list_room_items(game, dest)
            return

        current_room = game.rooms[game.location]
        climb_targets = current_room.get('climb_targets', {})
        target_id = target[ATTR_ID]

        if target_id in climb_targets:
            dest_room_id = climb_targets[target_id]
            game.log(
                'success',
                Texts.MOVE_CLIMB_SUCCESS_PASSAGE.format(target=target[ATTR_NAME]),
            )
            game.location = dest_room_id
            game.elevation = 0
            game.visit_room(dest_room_id)
            game.tick(1)

            game.log('location', game.rooms[dest_room_id][ATTR_NAME])
            game.log('story', game.render_room_desc(dest_room_id))
            MovementHandler._list_room_items(game, dest_room_id)
        else:
            game.log(
                'success',
                Texts.MOVE_CLIMB_NO_HEIGHT.format(target=target[ATTR_NAME]),
            )

    @staticmethod
    def climb(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log('error', Texts.ERR_HIDDEN)

        if not args:
            return game.log('error', Texts.MOVE_CLIMB_WHAT)

        meaningful = [w for w in args if w.lower() not in _CLIMB_FILLERS]
        if not meaningful:
            return game.log('error', Texts.MOVE_CLIMB_WHAT)

        lowered = [w.lower() for w in meaningful]
        has_down = any(w in _CLIMB_DOWN_WORDS for w in lowered)
        has_up = any(w in _CLIMB_UP_WORDS for w in lowered)
        object_args = [
            w for w in meaningful if w.lower() not in _CLIMB_UP_WORDS and w.lower() not in _CLIMB_DOWN_WORDS
        ]

        # "Climb down" logic (mit oder ohne Nennung der Leiter)
        if has_down and (not object_args or game.elevation > 0):
            if game.elevation > 0:
                if CommonHandler.is_zero_gravity(game):
                    MovementHandler._float_vertical(game, direction="down")
                    return
                game.elevation = 0
                game.log('success', Texts.MOVE_CLIMB_DOWN)
                MovementHandler._list_room_items(game, game.location)
                game.tick(1)
            else:
                MovementHandler.handle(game, ["down"])
            return

        # "Climb up" logic ohne Zielobjekt -> Exit 'up' oder kletterbares Objekt im Raum
        if has_up and not object_args:
            if 'up' in game.rooms[game.location].get('exits', {}):
                MovementHandler.handle(game, ["up"])
                return
            climbables = MovementHandler._find_upward_climbables(game)
            if climbables:
                MovementHandler._climb_target(game, climbables[0])
            elif CommonHandler.is_zero_gravity(game):
                MovementHandler._float_vertical(game, direction="up")
            elif game.elevation > 0:
                game.log('error', Texts.MOVE_CLIMB_ALREADY_UP)
            else:
                game.log('error', Texts.MOVE_CLIMB_CANNOT_SIMPLE)
            return

        try:
            target = Resolver.resolve_target(game, object_args, location_filter=FILTER_ROOM, verb='climb')
            if not target:
                return
            MovementHandler._climb_target(game, target)
        except ResolutionError as e:
            game.log('error', str(e))
