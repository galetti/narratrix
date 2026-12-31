from __future__ import annotations

from typing import TYPE_CHECKING

from engine.access import (
    get_connecting_doors,
    get_connecting_portals,
    get_door_direction,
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
from engine.handlers.common import CommonHandler
from engine.resolver import AmbiguityError, ResolutionError, Resolver
from engine.schema import ObjectData
from engine.strings import Texts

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
        is_dark = game.is_room_dark(room_id)
        room_objects = [o for o in game.objects.values() if o['location'] == room_id]
        for door in get_connecting_doors(game, room_id):
            if door not in room_objects:
                room_objects.append(door)
        for portal in get_connecting_portals(game, room_id):
            if portal not in room_objects:
                room_objects.append(portal)
        for obj in room_objects:
                if obj.get('type') == TYPE_SCENERY:
                    continue
                if is_dark and not game.connections.is_object_visible_in_dark(obj, room_id):
                    continue
                
                obj_level = obj.get('level', 0)
                level_info = ""
                
                if obj_level != game.elevation:
                    if obj_level > game.elevation:
                        level_info = Texts.LEVEL_INFO_UP.format(level=obj_level)
                    else:
                        level_info = Texts.LEVEL_INFO_DOWN.format(level=obj_level)

                name = obj[ATTR_NAME]
                
                if obj.get('type') == TYPE_CONTAINER:
                    if obj.get('is_open'):
                        name += Texts.CONTAINER_OPEN
                    elif not CommonHandler.should_hide_closed_container_state(obj):
                        name += Texts.CONTAINER_CLOSED
                
                if obj.get('is_resource') and obj.get('count', 1) > 1:
                    name = f"{obj['count']}x {name}"

                if game.is_object_emitting_light(obj):
                    name += Texts.LIGHT_TAG_LIT

                visible_items.append(f"{name}{level_info}")
        
        if visible_items:
            game.log('info', Texts.MOVE_SEE_ITEMS.format(', '.join(visible_items)))

        if not is_dark:
            visible_npcs = CommonHandler.format_visible_npcs(game, room_id)
            if visible_npcs:
                game.log('character', Texts.LOOK_PERSONS.format(', '.join(visible_npcs)))

    @staticmethod
    def _enter_room(game: GameState, target_id: str) -> None:
        if target_id != game.location:
            game.previous_location = game.location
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

        visible_exits = game.get_visible_exits(target_id)
        exit_names = [Texts.direction_name(d) for d in visible_exits]
        if exit_names:
            game.log('info', Texts.LOOK_EXITS.format(', '.join(exit_names)))
        elif game.is_room_dark(target_id):
            game.log('info', Texts.LOOK_DARK_NO_EXITS)

        MovementHandler._list_room_items(game, target_id)
        game.tick(1)

    @staticmethod
    def retreat(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log('error', Texts.MOVE_STILL_HIDDEN)
        prev = game.previous_location
        if not prev:
            return game.log('error', Texts.MOVE_CANNOT_RETREAT)
        exits = game.rooms.get(game.location, {}).get('exits', {})
        back_dir = next((d for d, dest in exits.items() if dest == prev), None)
        if back_dir:
            MovementHandler.handle(game, [back_dir])
            return
        portal_back = next(
            (
                conn
                for conn in game.connections.get_connections_from(game.location)
                if conn.kind == "portal" and conn.passable and conn.target_room == prev
            ),
            None,
        )
        if portal_back:
            if portal_back.portal_obj is not None and not is_directly_reachable(
                game, portal_back.portal_obj
            ):
                game.log('error', reach_error(game, portal_back.portal_obj))
                return
            MovementHandler._enter_room(game, prev)
            return
        closed_portal_back = next(
            (
                conn
                for conn in game.connections.get_connections_from(game.location)
                if conn.kind == "portal"
                and conn.target_room == prev
                and conn.portal_obj is not None
                and conn.portal_obj.get("passable") in (True, "open")
                and not conn.portal_obj.get("is_open", True)
            ),
            None,
        )
        if closed_portal_back and closed_portal_back.portal_obj is not None:
            game.log(
                'error',
                Texts.MOVE_BLOCKED.format(blocker=closed_portal_back.portal_obj[ATTR_NAME]),
            )
            return
        game.log('error', Texts.MOVE_CANNOT_RETREAT)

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

        if candidate_words in (["zurück"], ["zurueck"], ["back"], ["retreat"]):
            MovementHandler.retreat(game, [])
            return

        if any(w.lower() in {"durch", "through"} for w in args):
            portal_words = [
                w for w in candidate_words if w.lower() not in {"durch", "through"}
            ]
            if portal_words:
                try:
                    portal = Resolver.resolve_target(
                        game, portal_words, location_filter=FILTER_ROOM, verb="move"
                    )
                    if portal:
                        if portal.get("linked_exit"):
                            door_dir = get_door_direction(game, portal, game.location)
                            if door_dir:
                                MovementHandler.handle(game, [door_dir])
                                return
                        if portal.get("connects_to"):
                            conn = game.connections.get_portal_connection(game.location, portal)
                            if conn is not None:
                                if not is_directly_reachable(game, portal):
                                    game.log("error", reach_error(game, portal))
                                    return
                                if game.is_room_dark(game.location) and not (
                                    conn.target_room == game.previous_location
                                    or (
                                        conn.light_mode in {"spill", "full"}
                                        and not game.is_room_dark(conn.target_room)
                                    )
                                ):
                                    game.log("error", Texts.MOVE_TOO_DARK)
                                    return
                                if conn.passable:
                                    MovementHandler._enter_room(game, conn.target_room)
                                    return
                                if portal.get("passable") in (True, "open") and not portal.get("is_open", True):
                                    game.log("error", Texts.MOVE_BLOCKED.format(blocker=portal[ATTR_NAME]))
                                    return
                                game.log("error", Texts.MOVE_PORTAL_IMPASSABLE.format(target=portal[ATTR_NAME]))
                                return
                        game.log("error", Texts.MOVE_PORTAL_IMPASSABLE.format(target=portal[ATTR_NAME]))
                        return
                except ResolutionError as exc:
                    game.log("error", str(exc))
                    return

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
            if game.is_room_dark(game.location) and target_dir not in game.get_visible_exits(game.location):
                visible_exits = game.get_visible_exits(game.location)
                retreat_dir = next(
                    (d for d in visible_exits if exits.get(d) == game.previous_location),
                    None,
                )
                if retreat_dir:
                    game.log(
                        'error',
                        Texts.MOVE_TOO_DARK_RETREAT.format(
                            direction=Texts.direction_name(retreat_dir)
                        ),
                    )
                else:
                    game.log('error', Texts.MOVE_TOO_DARK)
                return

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
                MovementHandler._enter_room(game, target_id)
        else:
            directional_portal = game.connections.get_directional_portal(game.location, target_dir)
            if directional_portal is not None:
                portal_obj, conn = directional_portal
                if not is_directly_reachable(game, portal_obj):
                    game.log("error", reach_error(game, portal_obj))
                    return
                if game.is_room_dark(game.location) and not (
                    conn.target_room == game.previous_location
                    or (
                        conn.light_mode in {"spill", "full"}
                        and not game.is_room_dark(conn.target_room)
                    )
                ):
                    game.log("error", Texts.MOVE_TOO_DARK)
                    return
                if conn.passable:
                    MovementHandler._enter_room(game, conn.target_room)
                    return
                if portal_obj.get("passable") in (True, "open") and not portal_obj.get("is_open", True):
                    game.log("error", Texts.MOVE_BLOCKED.format(blocker=portal_obj[ATTR_NAME]))
                    return
                game.log("error", Texts.MOVE_PORTAL_IMPASSABLE.format(target=portal_obj[ATTR_NAME]))
                return
            if target_dir == "down" and game.elevation > 0:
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
                        raise AmbiguityError(climbable_candidates, err.query_words) from err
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
        is_dark = game.is_room_dark(game.location)
        for obj in game.objects.values():
            if obj.get("location") != game.location or not obj.get(ATTR_CLIMBABLE, False):
                continue
            if is_dark and not obj.get("visible_in_dark"):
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
            game.log('success', Texts.MOVE_CLIMB_SUCCESS_DEST.format(target=target[ATTR_NAME]))
            MovementHandler._enter_room(game, dest)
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
            MovementHandler._enter_room(game, dest_room_id)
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

        if any(w.lower() in {"durch", "through"} for w in args):
            MovementHandler.handle(game, args)
            return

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

    @staticmethod
    def stand_up(game: GameState, args: list[str]) -> None:
        """Steht aus einem Versteck auf oder bestätigt im Stehen eine klare Statusmeldung."""
        if game.hidden_in:
            MovementHandler.handle(game, ["raus"])
            return
        game.log("info", Texts.MOVE_ALREADY_STANDING)
