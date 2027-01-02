from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.access import (
    get_connecting_doors,
    get_connecting_portals,
    get_door_target_room,
    get_portal_target_room,
    is_directly_reachable,
    reach_error,
)
from engine.constants import (
    ATTR_ID,
    ATTR_MATTER,
    ATTR_NAME,
    ATTR_TEMP,
    ATTR_WEIGHT,
    FILTER_INVENTORY,
    FILTER_RECURSIVE,
    FILTER_ROOM,
    MATTER_LIQUID,
    STATE_BROKEN,
    STATE_SABOTAGED,
    TYPE_CONTAINER,
    TYPE_FIXTURE,
    TYPE_ITEM,
    TYPE_SCENERY,
    TYPE_SURFACE,
)
from engine.handlers.common import CommonHandler
from engine.resolver import ResolutionError, Resolver
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


_LOOK_AROUND_WORDS: frozenset[str] = frozenset(
    {"um", "umher", "herum", "around", "hier", "dich", "mich", "sich"}
)


class ExplorationHandler:
    
    @staticmethod
    def hide(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log('info', Texts.HIDE_ALREADY)
            
        reflexive = {"dich", "mich", "sich"}
        stripped_args = [w for w in args if w.lower() not in reflexive]
        clean_args = Resolver.clean_args(stripped_args)
        try:
            target = Resolver.resolve_target(game, clean_args, location_filter=FILTER_ROOM, verb='hide')
            
            if target:
                if target.get('linked_exit'):
                    return game.log('error', Texts.HIDE_ERROR_TYPE)
                if target.get('state') == STATE_BROKEN:
                    return game.log('error', Texts.HIDE_ERROR_BROKEN.format(target=target[ATTR_NAME]))
                is_hiding_spot = target.get('hiding_spot') is True
                if not is_hiding_spot and target.get('type') != TYPE_CONTAINER:
                    return game.log('error', Texts.HIDE_ERROR_TYPE)
                if not is_directly_reachable(game, target):
                    return game.log('error', reach_error(game, target))

                if not is_hiding_spot:
                    # Check Size via Weight heuristic (Objekte unter 100kg sind meist zu klein zum Verstecken)
                    if target.get(ATTR_WEIGHT, 0) < 100 and target.get(ATTR_WEIGHT, 0) != float('inf'):
                        return game.log('error', Texts.HIDE_ERROR_SIZE)

                if target.get('type') == TYPE_CONTAINER and not CommonHandler.is_container_open(target):
                    return game.log('error', Texts.HIDE_ERROR_CLOSED)

                game.hidden_in = target[ATTR_ID]
                msg = (
                    Texts.HIDE_SPOT_SUCCESS.format(target=target[ATTR_NAME])
                    if is_hiding_spot
                    else Texts.HIDE_SUCCESS.format(target=target[ATTR_NAME])
                )
                game.log('success', msg)
                
        except ResolutionError as e:
            game.log('error', str(e))

    @staticmethod
    def look(game: GameState, args: list[str]) -> None:
        # Wenn versteckt, sieht man nur eingeschränkt
        if game.hidden_in:
            container = game.objects.get(game.hidden_in)
            if container:
                game.log('info', Texts.LOOK_HIDDEN_IN.format(container[ATTR_NAME]))

            if game.is_room_dark(game.location):
                game.log('story', Texts.LOOK_DARK_ROOM_DEFAULT)
                return

            # Eingeschränkter Blick in den Raum
            visible_npcs = [
                game.ai.get_display_name(n)
                for n in game.npcs
                if n['location'] == game.location and n.get('alive') is not False
            ]
            if visible_npcs: 
                game.log('character', Texts.HIDE_SEE_NPCS.format(', '.join(visible_npcs)))
            else: 
                game.log('info', Texts.LOOK_EMPTY)
            return

        room = game.get_room(game.location)
        if not room:
            game.log('error', Texts.LOOK_ROOM_NOT_FOUND)
            return

        if args and all(w.lower() in _LOOK_AROUND_WORDS for w in args):
            args = []

        if not args:
            # Raum-Name und Beschreibung
            game.log('location', room.get(ATTR_NAME, Texts.UNKNOWN_ROOM))
            game.log('story', game.render_room_desc(game.location))

            gravity = game.get_room_gravity(game.location)
            if gravity <= CommonHandler.ZERO_G_EPSILON:
                game.log('info', Texts.LOOK_ZERO_G)
            elif abs(gravity - 1.0) > 1e-3:
                game.log('info', Texts.LOOK_GRAVITY_INFO.format(gravity=gravity))

            if game.is_room_dark(game.location):
                visible_exits = game.get_visible_exits(game.location)
                if visible_exits:
                    exit_names = [Texts.direction_name(d) for d in visible_exits]
                    game.log('info', Texts.LOOK_EXITS.format(', '.join(exit_names)))
                else:
                    game.log('info', Texts.LOOK_DARK_NO_EXITS)

                dark_visible: list[str] = []
                local_objects = [o for o in game.objects.values() if o['location'] == game.location]
                for door in get_connecting_doors(game, game.location):
                    if door not in local_objects:
                        local_objects.append(door)
                for portal in get_connecting_portals(game, game.location):
                    if portal not in local_objects:
                        local_objects.append(portal)
                for obj in local_objects:
                    if game.connections.is_object_visible_in_dark(obj, game.location):
                        label = CommonHandler.format_with_elevation(game, obj)
                        if game.is_object_emitting_light(obj):
                            label += Texts.LIGHT_TAG_LIT
                        dark_visible.append(label)
                if dark_visible:
                    game.log('info', Texts.LOOK_GROUND.format(', '.join(dark_visible)))
                return
            
            # Ausgänge anzeigen
            visible_exits = game.get_visible_exits(game.location)
            if visible_exits:
                exit_names = [Texts.direction_name(d) for d in visible_exits]
                game.log('info', Texts.LOOK_EXITS.format(', '.join(exit_names)))
            else: 
                game.log('info', Texts.LOOK_NO_EXITS)

            # Objekte im Raum anzeigen
            visible_objs: list[str] = []
            local_objects = [o for o in game.objects.values() if o['location'] == game.location]
            for door in get_connecting_doors(game, game.location):
                if door not in local_objects:
                    local_objects.append(door)
            for portal in get_connecting_portals(game, game.location):
                if portal not in local_objects:
                    local_objects.append(portal)
            
            for obj in local_objects:
                if CommonHandler.is_open_container(obj):
                    content_str = CommonHandler.format_contents_recursive(game, obj[ATTR_ID])
                    if content_str:
                        msg = (
                            Texts.LOOK_ON_SURFACE.format(
                                name=CommonHandler.format_surface_dative(obj),
                                content=content_str,
                            )
                            if obj.get('type') == TYPE_SURFACE
                            else Texts.LOOK_IN_OPEN.format(
                                container=CommonHandler.format_open_container_dative(obj),
                                content=content_str,
                            )
                        )
                        game.log('info', msg)
                    else:
                        msg = (
                            Texts.LOOK_NOTHING_ON.format(
                                name=CommonHandler.format_surface_dative(obj)
                            )
                            if obj.get('type') == TYPE_SURFACE
                            else Texts.LOOK_NOTHING_IN.format(
                                container=CommonHandler.format_open_container_dative(obj)
                            )
                        )
                        game.log('info', msg)
                
                # Türen/Schotts extra anzeigen (Status)
                elif obj.get('linked_exit') or (obj.get('connects_to') and obj.get('openable')):
                    if not CommonHandler.should_hide_closed_container_state(obj):
                        state = Texts.LOOK_OPEN if obj.get('is_open', True) else Texts.LOOK_CLOSED
                        door_label = CommonHandler.format_with_elevation(game, obj)
                        game.log('info', Texts.LOOK_DOOR_STATUS.format(name=door_label, state=state))
                    elif obj.get('type') != TYPE_SCENERY:
                        door_label = CommonHandler.format_with_elevation(game, obj)
                        if game.is_object_emitting_light(obj):
                            door_label += Texts.LIGHT_TAG_LIT
                        visible_objs.append(door_label)

                # Geschlossene Nicht-Tür-Container anzeigen
                elif obj.get('type') == TYPE_CONTAINER:
                    label = CommonHandler.format_with_elevation(game, obj)
                    if not CommonHandler.should_hide_closed_container_state(obj):
                        state_tag = (
                            Texts.STATE_TAG_LOCKED if obj.get('is_locked') else Texts.STATE_TAG_CLOSED
                        )
                        label += state_tag
                    if game.is_object_emitting_light(obj):
                        label += Texts.LIGHT_TAG_LIT
                    visible_objs.append(label)

                # Normale Items, Fixtures & nicht-scenery Portale
                elif (
                    obj.get('type') in (TYPE_ITEM, TYPE_FIXTURE)
                    or (obj.get('connects_to') and obj.get('type') != TYPE_SCENERY)
                    or (not obj.get('type') and obj.get(ATTR_WEIGHT, float('inf')) < float('inf'))
                ):
                    label = CommonHandler.format_with_elevation(game, obj)
                    if obj.get('is_resource') and obj.get('count', 1) > 1:
                        label = f"{obj['count']}x {label}"
                    if game.is_object_emitting_light(obj):
                        label += Texts.LIGHT_TAG_LIT
                    visible_objs.append(label)
            
            if visible_objs: 
                game.log('info', Texts.LOOK_GROUND.format(', '.join(visible_objs)))
            
            # NPCs anzeigen (inkl. Höhen-Info)
            visible_npcs = CommonHandler.format_visible_npcs(game, game.location)
            if visible_npcs: 
                game.log('character', Texts.LOOK_PERSONS.format(', '.join(visible_npcs)))
            return

        # Gezieltes Anschauen ("schaue kiste" / "schaue durch fenster")
        is_peek_intent = any(w.lower() in {"durch", "through"} for w in args)
        clean_args = Resolver.clean_args(args)
        try:
            target = Resolver.resolve_target(game, clean_args, location_filter=FILTER_RECURSIVE, verb='look')
            if target:
                can_see_target = (
                    not game.is_room_dark(game.location)
                    or game.connections.is_object_visible_in_dark(target, game.location)
                )
                if not can_see_target:
                    game.log('error', Texts.LOOK_TOO_DARK)
                    return
                if is_peek_intent:
                    ExplorationHandler._peek_through(game, target, implicit=False)
                    return
                desc = game.render_object_desc(target)
                status: list[str] = []
                
                # Temperatur Info
                temp = target.get(ATTR_TEMP, 20)
                if temp > 50:
                    status.append(Texts.LOOK_HOT)
                elif temp > 30:
                    status.append(Texts.LOOK_WARM)
                elif temp < 5:
                    status.append(Texts.LOOK_COLD)
                
                # Aggregatszustand
                if target.get(ATTR_MATTER) == MATTER_LIQUID:
                    if target.get("floating") or (
                        CommonHandler.is_zero_gravity(game, target)
                        and target.get("location") in game.rooms
                    ):
                        status.append(Texts.LOOK_LIQUID_FLOATING)
                    else:
                        status.append(Texts.LOOK_LIQUID)

                # Waagen-Display
                if target.get('is_scale'):
                    if not CommonHandler.is_scale_operational(target):
                        status.append(Texts.LOOK_SCALE_DISPLAY_BROKEN)
                    elif CommonHandler.is_zero_gravity(game, target):
                        status.append(Texts.LOOK_SCALE_DISPLAY_ZERO_G)
                    else:
                        total_weight = CommonHandler.get_scale_measured_weight(
                            game, target[ATTR_ID]
                        )
                        custom_fmt = target.get("scale_display_fmt")
                        if isinstance(custom_fmt, str) and custom_fmt:
                            try:
                                status.append(custom_fmt.format(scale=target[ATTR_NAME], weight=total_weight))
                            except (KeyError, ValueError, IndexError):
                                status.append(Texts.LOOK_SCALE_DISPLAY.format(total_weight))
                        else:
                            status.append(Texts.LOOK_SCALE_DISPLAY.format(total_weight))

                # Container Status
                if target.get('type') in [TYPE_CONTAINER, TYPE_SURFACE]:
                    if target.get('type') == TYPE_CONTAINER and target.get('is_locked'):
                        if not CommonHandler.should_hide_closed_container_state(target):
                            status.append(Texts.LOOK_LOCKED)
                    elif CommonHandler.is_open_container(target):
                        content_str = CommonHandler.format_contents_recursive(
                            game,
                            target[ATTR_ID],
                            only_visible_in_dark=game.is_room_dark(game.location),
                        )
                        if content_str:
                            status.append(Texts.LOOK_CONTENT.format(content_str))
                        else:
                            status.append(Texts.LOOK_EMPTY_CONTAINER)
                    elif target.get('type') == TYPE_CONTAINER:
                        if not CommonHandler.should_hide_closed_container_state(target):
                            if target.get('linked_exit'):
                                status.append(Texts.LOOK_OPEN if target.get('is_open') else Texts.LOOK_CLOSED)
                            else:
                                status.append(Texts.LOOK_CLOSED)
                elif target.get("openable"):
                    if not CommonHandler.should_hide_closed_container_state(target):
                        status.append(Texts.LOOK_OPEN if target.get("is_open") else Texts.LOOK_CLOSED)
                
                # Lichtquellen-Status
                if target.get("light_source"):
                    fuel = target.get("fuel")
                    if game.is_object_emitting_light(target):
                        status.append(Texts.LOOK_LIGHT_ON)
                        if fuel is not None:
                            status.append(Texts.LOOK_LIGHT_FUEL.format(fuel=float(fuel)))
                    elif fuel is not None and float(fuel) <= 0.0:
                        status.append(Texts.LOOK_LIGHT_EMPTY)
                    else:
                        status.append(Texts.LOOK_LIGHT_OFF)

                # Defekte / Sabotage
                if target.get('state') == STATE_SABOTAGED:
                    status.append(Texts.LOOK_SABOTAGED)
                if target.get('state') == STATE_BROKEN:
                    status.append(Texts.LOOK_BROKEN)
                
                if status:
                    desc += " " + " ".join(status)
                game.log('story', desc)
                on_examine = target.get("on_examine")
                if on_examine:
                    if not game._suppress_undo_record:
                        game.push_undo_snapshot()
                    game.effects.process(on_examine)
                    game.events.update()
                    game.trees.update()
                if target.get("connects_to") and target.get("sight", "peek") is not False:
                    ExplorationHandler._peek_through(game, target, implicit=True)
        except ResolutionError as e:
            game.log('error', str(e))

    @staticmethod
    def peek(game: GameState, args: list[str]) -> None:
        """Blickt durch ein Fenster, Loch oder eine Öffnung in einen angrenzenden Raum."""
        if game.hidden_in:
            hide_obj = game.objects.get(game.hidden_in)
            if (
                hide_obj is not None
                and hide_obj.get("type") == TYPE_CONTAINER
                and not CommonHandler.is_container_open(hide_obj)
                and not hide_obj.get("transparent", False)
            ):
                game.log("error", Texts.ERR_HIDDEN)
                return
        clean_args = Resolver.clean_args(args)
        if not clean_args:
            game.log("error", Texts.PEEK_MISSING_TARGET)
            return
        try:
            target = Resolver.resolve_target(
                game, clean_args, location_filter=FILTER_RECURSIVE, verb="peek"
            )
            if not target:
                return
            can_see_target = (
                not game.is_room_dark(game.location)
                or game.connections.is_object_visible_in_dark(target, game.location)
            )
            if not can_see_target:
                game.log("error", Texts.LOOK_TOO_DARK)
                return
            ExplorationHandler._peek_through(game, target, implicit=False)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def _peek_through(
        game: GameState, target: dict[str, Any], *, implicit: bool = False
    ) -> None:
        if not is_directly_reachable(game, target):
            if not implicit:
                game.log("error", reach_error(game, target))
            return
        conn = game.connections.get_portal_connection(game.location, target)
        if conn is None:
            if not implicit:
                game.log("info", Texts.PEEK_NOT_PORTAL.format(target=target[ATTR_NAME]))
            return
        if not conn.can_peek:
            blocked_msg = target.get("view_blocked_msg")
            if isinstance(blocked_msg, str) and blocked_msg:
                game.log("info", blocked_msg)
            else:
                game.log("info", Texts.PEEK_BLOCKED.format(target=target[ATTR_NAME]))
            return

        target_room_id = conn.target_room
        target_room = game.rooms.get(target_room_id)
        if not target_room:
            return
        intro = target.get("look_through_desc")
        if isinstance(intro, str) and intro:
            game.log("info", intro)
        else:
            game.log(
                "info",
                Texts.PEEK_HEADER.format(
                    target=target[ATTR_NAME],
                    room=target_room.get(ATTR_NAME, target_room_id),
                ),
            )
        game.log("story", game.render_room_desc(target_room_id, for_remote_view=True))

        target_is_dark = game.is_room_dark(target_room_id)
        remote_objs = [o for o in game.objects.values() if o.get("location") == target_room_id]
        for door in get_connecting_doors(game, target_room_id):
            if door not in remote_objs:
                remote_objs.append(door)
        for portal in get_connecting_portals(game, target_room_id):
            if portal not in remote_objs:
                remote_objs.append(portal)

        visible_items: list[str] = []
        for obj in remote_objs:
            if obj is target or obj.get("type") == TYPE_SCENERY:
                continue
            if target_is_dark and not game.connections.is_object_visible_in_dark(
                obj, target_room_id
            ):
                continue
            label = str(obj[ATTR_NAME])
            if obj.get("type") == TYPE_CONTAINER:
                if obj.get("is_open"):
                    label += Texts.CONTAINER_OPEN
                elif not CommonHandler.should_hide_closed_container_state(obj):
                    label += Texts.CONTAINER_CLOSED
            if game.is_object_emitting_light(obj):
                label += Texts.LIGHT_TAG_LIT
            visible_items.append(label)

        if visible_items:
            game.log("info", Texts.PEEK_SEE_ITEMS.format(items=", ".join(visible_items)))

        if not target_is_dark:
            visible_npcs = [
                game.ai.get_display_name(npc)
                for npc in game.npcs
                if npc.get("location") == target_room_id and npc.get("alive") is not False
            ]
            if visible_npcs:
                game.log("character", Texts.PEEK_SEE_NPCS.format(npcs=", ".join(visible_npcs)))

        on_peek = target.get("on_peek")
        if on_peek:
            game.effects.process(on_peek)
            game.events.update()
            game.trees.update()

    @staticmethod
    def read(game: GameState, args: list[str]) -> None:
        """Liest einen Gegenstand (mit optionalem openable- und read_text-Support)."""
        clean_args = Resolver.clean_args(args)
        if not clean_args:
            game.log("error", Texts.READ_MISSING_TARGET)
            return
        try:
            target = Resolver.resolve_target(
                game, clean_args, location_filter=FILTER_RECURSIVE, verb="read"
            )
            if not target:
                return
            if not is_directly_reachable(game, target):
                game.log("error", reach_error(game, target))
                return
            if game.hidden_in and not CommonHandler.is_held_by_player(game, target):
                game.log("error", Texts.ERR_HIDDEN)
                return
            if game.is_room_dark(game.location) and not game.connections.is_object_visible_in_dark(
                target, game.location
            ):
                game.log("error", Texts.READ_TOO_DARK)
                return
            read_text = target.get("read_text")
            if read_text:
                if (
                    target.get("openable") or target.get("type") == TYPE_CONTAINER
                ) and not target.get("is_open", True):
                    game.log("info", Texts.READ_CLOSED.format(target=target[ATTR_NAME]))
                    return
                game.log("story", str(read_text))
                on_read = target.get("on_read")
                if on_read:
                    game.effects.process(on_read)
                    game.events.update()
                    game.trees.update()
                game.record_item_used(target, "read")
                return
            ExplorationHandler.look(game, args)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def _effective_tool_acoustic_boost(game: GameState, obj: dict[str, Any]) -> float:
        """Return an item's effective acoustic_boost including its active passive_effects."""
        if obj.get("state") in {STATE_BROKEN, STATE_SABOTAGED}:
            return 0.0
        best = max(0.0, float(obj.get("acoustic_boost", 0.0)))
        entries = obj.get("passive_effects")
        if isinstance(entries, list):
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                if entry.get("require_lit") and not game.is_object_emitting_light(obj):
                    continue
                cond = entry.get("condition")
                if cond is not None and not game.events.evaluate_condition(cond):
                    continue
                p_boost = entry.get("acoustic_boost")
                if isinstance(p_boost, (int, float)) and not isinstance(p_boost, bool):
                    best = max(best, float(p_boost))
        return max(0.0, min(1.0, best))

    @staticmethod
    def _volume_through_neighbor(
        game: GameState,
        source_id: str,
        listener_id: str,
        target_neighbor_id: str,
        tool_bonus: float = 0.0,
    ) -> float:
        return game.acoustics.get_audibility_through_neighbor(
            source_id,
            listener_id,
            target_neighbor_id,
            tool_bonus=tool_bonus,
        )

    @staticmethod
    def listen(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            container = game.objects.get(game.hidden_in)
            if container:
                game.log("info", Texts.LISTEN_FROM_HIDE.format(container=container[ATTR_NAME]))

        # 1. Prüfen auf Werkzeug ("mit <item>")
        tool_words: list[str] = []
        target_words: list[str] = []
        lower_args = [w.lower() for w in args]

        if "mit" in lower_args:
            mit_idx = lower_args.index("mit")
            if mit_idx == 0:
                sep_idx = -1
                for s_i, word in enumerate(lower_args[1:], start=1):
                    if word in {"an", "gegen", "durch", "bei"}:
                        sep_idx = s_i
                        break
                if sep_idx != -1:
                    tool_words = args[1:sep_idx]
                    target_words = args[sep_idx + 1 :]
                else:
                    tool_words = args[1:]
            else:
                target_words = args[:mit_idx]
                tool_words = args[mit_idx + 1 :]
        else:
            target_words = args

        used_tool: dict[str, Any] | None = None
        if tool_words:
            try:
                used_tool = Resolver.resolve_target(
                    game, tool_words, location_filter=FILTER_INVENTORY, verb="listen_tool"
                )
            except ResolutionError as exc:
                game.log("error", str(exc))
                return

        inventory_boost_tool = next(
            (
                obj
                for obj in game.objects.values()
                if ExplorationHandler._effective_tool_acoustic_boost(game, obj) > 0.0
                and CommonHandler.is_held_by_player(game, obj)
            ),
            None,
        )

        clean_target = Resolver.clean_args(target_words)
        if clean_target:
            try:
                target = Resolver.resolve_target(
                    game,
                    clean_target,
                    location_filter=FILTER_RECURSIVE,
                    verb="listen_target",
                    respect_darkness=False,
                )
                if not target:
                    return
                if not is_directly_reachable(game, target):
                    game.log("error", reach_error(game, target))
                    return

                target_room_id = (
                    get_door_target_room(game, target, game.location)
                    or get_portal_target_room(game, target, game.location)
                )

                if used_tool or (
                    inventory_boost_tool
                    and not tool_words
                    and (target.get("linked_exit") or target.get("connects_to"))
                ):
                    active_tool = used_tool if used_tool is not None else inventory_boost_tool
                    assert active_tool is not None
                    if active_tool.get("state") == STATE_BROKEN:
                        game.log("error", Texts.TOOL_BROKEN_ERROR.format(tool=active_tool[ATTR_NAME]))
                        return
                    item_boost = ExplorationHandler._effective_tool_acoustic_boost(game, active_tool)
                    passive_boost = (
                        game.passive_effects.get_acoustic_boost()
                        if hasattr(game, "passive_effects")
                        else 0.0
                    )
                    effective_boost = max(item_boost, passive_boost)
                    if effective_boost <= 0.0:
                        game.log(
                            "info",
                            Texts.LISTEN_TOOL_NO_BOOST.format(
                                tool=active_tool[ATTR_NAME], target=target[ATTR_NAME]
                            ),
                        )
                        return

                    if target_room_id:
                        game.record_item_used(active_tool, "listen")
                        tool_bonus = effective_boost
                        best_vol = 0.0
                        best_event = None
                        for ev in game.events.get_active_sound_sources():
                            vol = ExplorationHandler._volume_through_neighbor(
                                game,
                                ev["origin_id"],
                                game.location,
                                target_room_id,
                                tool_bonus=tool_bonus,
                            ) * max(0.0, float(ev.get("volume", 1.0)))
                            if vol > best_vol:
                                best_vol = vol
                                best_event = ev

                        if best_vol >= 0.3 and best_event:
                            game.log(
                                "success",
                                Texts.LISTEN_CLEAR_VOICES.format(
                                    tool=active_tool[ATTR_NAME],
                                    target=target[ATTR_NAME],
                                    message=game.render_text(str(best_event["sound_msg"])),
                                ),
                            )
                            source_event = (
                                next(
                                    (e for e in game.events.events if e.get("id") == best_event.get("id")),
                                    None,
                                )
                                if best_event.get("id")
                                else None
                            )
                            if source_event is not None:
                                can_trigger = not source_event.get("triggered") or source_event.get("repeat", False)
                                if can_trigger:
                                    source_event["triggered"] = True
                                    source_event["last_triggered_at"] = game.time
                                    if source_event.get("listen_effects"):
                                        game.effects.process(source_event["listen_effects"])
                                    if source_event.get("effects"):
                                        game.effects.process(source_event["effects"])
                            elif best_event.get("listen_effects") or best_event.get("effects"):
                                if best_event.get("listen_effects"):
                                    game.effects.process(best_event["listen_effects"])
                                if best_event.get("effects"):
                                    game.effects.process(best_event["effects"])
                            game.tick(1)
                            return
                        elif best_vol > 0.0:
                            game.log(
                                "info",
                                Texts.LISTEN_MUFFLED.format(
                                    tool=active_tool[ATTR_NAME], target=target[ATTR_NAME]
                                ),
                            )
                            return
                        else:
                            game.log(
                                "info",
                                Texts.LISTEN_ABSOLUTE_SILENCE.format(
                                    tool=active_tool[ATTR_NAME], target=target[ATTR_NAME]
                                ),
                            )
                            return

                if target_room_id:
                    best_vol = 0.0
                    for ev in game.events.get_active_sound_sources():
                        vol = ExplorationHandler._volume_through_neighbor(
                            game,
                            ev["origin_id"],
                            game.location,
                            target_room_id,
                            tool_bonus=0.0,
                        ) * max(0.0, float(ev.get("volume", 1.0)))
                        if vol > best_vol:
                            best_vol = vol

                    if best_vol > 0.05:
                        hint = (
                            Texts.LISTEN_DOOR_MUFFLED_NO_TOOL
                            if inventory_boost_tool is None
                            else Texts.LISTEN_DOOR_MUFFLED_WITH_TOOL.format(
                                tool=inventory_boost_tool[ATTR_NAME]
                            )
                        )
                        game.log(
                            "info",
                            Texts.LISTEN_DOOR_MURMURS.format(
                                target=target[ATTR_NAME], hint=hint
                            ),
                        )
                        return
                    else:
                        game.log(
                            "info",
                            Texts.LISTEN_DOOR_SILENCE.format(target=target[ATTR_NAME]),
                        )
                        return

                game.log(
                    "info",
                    Texts.LISTEN_DOOR_NOTHING.format(target=target[ATTR_NAME]),
                )
                return
            except ResolutionError as exc:
                game.log("error", str(exc))
                return

        audible_count = 0
        heard_sound_keys: set[tuple[Any, Any, Any]] = set()
        for event in game.events.get_active_sound_sources():
            origin = event["origin_id"]
            vol, direction = game.acoustics.get_audibility_info(
                origin, game.location, use_player_tools=False
            )
            heard_volume = min(1.0, vol * float(event.get("volume", 1.0)))
            if heard_volume > 0.05:
                audible_count += 1
                heard_sound_keys.add((event.get("id"), origin, event.get("sound_msg")))
                prefix = (
                    Texts.LISTEN_PREFIX_QUIET
                    if heard_volume < 0.3
                    else (Texts.LISTEN_PREFIX_LOUD if heard_volume > 0.8 else "")
                )
                use_muffled = bool(event.get("muffled_msg")) and (
                    heard_volume < 0.3
                    or (bool(event.get("listen_effects")) and origin != game.location)
                )
                sound_text = game.render_text(
                    str(event["muffled_msg"]) if use_muffled else str(event["sound_msg"])
                )
                dir_txt = direction[0].upper() + direction[1:] if direction else Texts.LISTEN_SOMEWHERE
                game.log(
                    "event",
                    Texts.LISTEN_HEAR_SOUND.format(
                        direction=dir_txt, prefix=prefix, sound=sound_text
                    ),
                )

        if audible_count == 0:
            custom_silence = game.config.get("settings", {}).get("ambient_silence_text")
            silence_msg = (
                custom_silence
                if isinstance(custom_silence, str) and custom_silence
                else Texts.LISTEN_QUIET_DEFAULT
            )
            game.log("info", silence_msg)
        prev_suppressed = game.events._suppressed_sound_keys
        game.events._suppressed_sound_keys = prev_suppressed | heard_sound_keys
        try:
            game.tick(1)
        finally:
            game.events._suppressed_sound_keys = prev_suppressed
