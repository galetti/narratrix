from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.access import (
    is_connecting_door,
    is_connecting_portal,
    is_directly_reachable,
    reach_error,
)
from engine.constants import (
    ATTR_ID,
    ATTR_MATTER,
    ATTR_NAME,
    ATTR_WEIGHT,
    FILTER_INVENTORY,
    FILTER_RECURSIVE,
    FILTER_ROOM,
    LOC_INVENTORY,
    LOC_VOID,
    MATTER_LIQUID,
    STATE_BROKEN,
    STATE_NORMAL,
    STATE_SABOTAGED,
    TYPE_CONTAINER,
    TYPE_FIXTURE,
    TYPE_SURFACE,
)
from engine.handlers.common import CommonHandler
from engine.resolver import ResolutionError, Resolver
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState
    from engine.schema import ObjectData


class MechanicsHandler:
    @staticmethod
    def put(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        if any(word.lower() in {"durch", "through"} for word in args):
            MechanicsHandler.pass_through(game, args)
            return
        separators = {"in", "into", "auf", "on", "an"}
        index = next((i for i, word in enumerate(args) if word.lower() in separators), None)
        if index is None:
            return game.log("error", Texts.PUT_MISSING_PREP)

        try:
            item = Resolver.resolve_target(
                game, args[:index], location_filter=FILTER_INVENTORY, verb="put_item"
            )
            target = Resolver.resolve_target(
                game, args[index + 1 :], location_filter=FILTER_RECURSIVE, verb="put_container"
            )
            if not item or not target:
                return
            if item not in game.objects.values():
                return game.log("error", Texts.PUT_ONLY_OBJECTS)
            if item[ATTR_ID] == target[ATTR_ID]:
                return game.log("error", Texts.PUT_PHYSICALLY_IMPOSSIBLE)
            if not is_directly_reachable(game, target):
                return game.log("error", reach_error(game, target))
            if target.get("type") not in {TYPE_CONTAINER, TYPE_SURFACE} or target.get("linked_exit"):
                return game.log("error", Texts.PUT_CANNOT_PLACE.format(target=target[ATTR_NAME]))
            if target.get("type") == TYPE_CONTAINER and not CommonHandler.is_open_container(target):
                return game.log("error", Texts.PUT_CONTAINER_CLOSED.format(target=target[ATTR_NAME]))
            if item.get(ATTR_MATTER) == MATTER_LIQUID and target.get("type") != TYPE_CONTAINER:
                return game.log(
                    "error",
                    Texts.PUT_LIQUID_ON_SURFACE.format(target=target[ATTR_NAME]),
                )
            if target.get(ATTR_MATTER) == MATTER_LIQUID:
                return game.log(
                    "error",
                    Texts.PUT_CANNOT_PLACE.format(target=target[ATTR_NAME]),
                )
            if CommonHandler.is_contained_in(game, target, item[ATTR_ID]):
                return game.log("error", Texts.PUT_CYCLIC_CONTAINER)

            item_weight = CommonHandler.get_total_weight(game, item)
            already_inside = CommonHandler.is_contained_in(game, item, target[ATTR_ID])
            added_weight = 0.0 if already_inside else item_weight

            ancestor: dict[str, Any] | None = target
            visited_ancestors: set[str] = set()
            while ancestor is not None:
                anc_id = ancestor.get(ATTR_ID)
                if not isinstance(anc_id, str) or anc_id in visited_ancestors:
                    break
                visited_ancestors.add(anc_id)
                current_load = CommonHandler.get_contained_weight(game, anc_id)
                explicit_cap = ancestor.get("max_weight", ancestor.get("capacity"))
                if explicit_cap is not None:
                    max_capacity = float(explicit_cap)
                elif (
                    ancestor.get("type") == TYPE_CONTAINER
                    and float(ancestor.get(ATTR_WEIGHT, float("inf"))) < float("inf")
                ):
                    max_capacity = max(10.0, float(ancestor.get(ATTR_WEIGHT, 1.0)) * 10.0)
                else:
                    max_capacity = float("inf")

                if current_load + added_weight > max_capacity:
                    return game.log(
                        "error",
                        Texts.PUT_TOO_HEAVY_FOR_CONTAINER.format(
                            item=item[ATTR_NAME], target=ancestor[ATTR_NAME]
                        ),
                    )
                if already_inside:
                    break
                parent_id = ancestor.get("location")
                if not isinstance(parent_id, str) or parent_id not in game.objects:
                    break
                if CommonHandler.is_contained_in(game, item, parent_id):
                    break
                ancestor = game.objects[parent_id]

            old_loc = item.get("location")
            old_scales = CommonHandler.get_scale_ancestors(game, old_loc)
            item["location"] = target[ATTR_ID]
            item["level"] = target.get("level", 0)
            game.invalidate_container_weight(old_loc)
            game.invalidate_container_weight(target[ATTR_ID])
            game.log(
                "success",
                Texts.PUT_SUCCESS.format(item=item[ATTR_NAME], target=target[ATTR_NAME]),
            )
            new_scales = CommonHandler.get_scale_ancestors(game, target[ATTR_ID])
            if any(
                CommonHandler.is_scale_operational(s) and not CommonHandler.is_zero_gravity(game, s)
                for s in new_scales
            ):
                game.record_item_used(item, "scale")
            CommonHandler.log_scale_updates(game, old_scales + new_scales)
            game.tick(1)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def pass_through(game: GameState, args: list[str]) -> None:
        """Reicht oder wirft einen tragbaren Gegenstand durch ein passierbares Portal in einen anderen Raum."""
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)

        lower = [w.lower() for w in args]
        index = next((i for i, w in enumerate(lower) if w in {"durch", "through"}), None)
        if index is None:
            index = next((i for i, w in enumerate(lower) if w in {"in", "ins", "into"}), None)
        if index is None or index == 0 or index >= len(args) - 1:
            return game.log("error", Texts.PASS_MISSING_ARGS)

        portal_words = args[index + 1 :]
        if len(portal_words) >= 2 and portal_words[-1].lower() in {"durch", "hindurch"}:
            portal_words = portal_words[:-1]
        try:
            item = Resolver.resolve_target(
                game, args[:index], location_filter=FILTER_INVENTORY, verb="pass_item"
            )
            portal = Resolver.resolve_target(
                game, portal_words, location_filter=FILTER_ROOM, verb="pass_portal"
            )
            if not item or not portal:
                return
            if item not in game.objects.values():
                return game.log("error", Texts.PASS_ONLY_OBJECTS)
            if item.get(ATTR_MATTER) == MATTER_LIQUID:
                return game.log("error", Texts.PASS_LIQUID_ERROR)
            if not is_directly_reachable(game, portal):
                return game.log("error", reach_error(game, portal))

            conn = None
            if portal.get("linked_exit"):
                for candidate in game.connections.get_connections_from(game.location):
                    if candidate.kind == "exit" and portal in candidate.doors:
                        conn = candidate
                        break
            if conn is None:
                conn = game.connections.get_portal_connection(game.location, portal)
            if conn is None:
                return game.log("error", Texts.PASS_CANNOT.format(target=portal[ATTR_NAME]))
            if not conn.can_pass_items:
                if (
                    portal.get("pass_items") is True
                    or (portal.get("linked_exit") and portal.get("pass_items") is not False)
                ) and not conn.passable:
                    return game.log("error", Texts.PASS_CLOSED.format(target=portal[ATTR_NAME]))
                return game.log("error", Texts.PASS_CANNOT.format(target=portal[ATTR_NAME]))

            item_weight = CommonHandler.get_total_weight(game, item)
            if item_weight > conn.max_pass_weight:
                return game.log(
                    "error",
                    Texts.PASS_TOO_HEAVY.format(
                        item=item[ATTR_NAME], target=portal[ATTR_NAME]
                    ),
                )

            was_lit = not game.is_room_dark(game.location)
            old_loc = item.get("location")
            old_scales = CommonHandler.get_scale_ancestors(game, old_loc)
            item["location"] = conn.target_room
            item["level"] = 0
            game.invalidate_container_weight(old_loc)
            target_room = game.rooms.get(conn.target_room, {})
            game.log(
                "success",
                Texts.PASS_SUCCESS.format(
                    item=item[ATTR_NAME],
                    target=portal[ATTR_NAME],
                    room=target_room.get(ATTR_NAME, conn.target_room),
                ),
            )
            CommonHandler.log_scale_updates(game, old_scales)
            game.ai.notify_noise(conn.target_room, 0.4)
            game.tick(1)
            MechanicsHandler._handle_light_transition(game, False, was_lit)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def use(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        separators = {"mit", "with", "an", "on", "in"}
        indices = [i for i, word in enumerate(args) if word.lower() in separators]

        if indices:
            index = indices[-1]
            first_words, second_words = args[:index], args[index + 1 :]
            was_dark = game.is_room_dark(game.location)
            result = game.perform_combine(
                " ".join(first_words),
                " ".join(second_words),
                verb="use",
                log_success_before_effects=True,
            )
            if result.success:
                game.tick(2)
                if was_dark and not game.is_room_dark(game.location):
                    from engine.handlers.exploration import ExplorationHandler
                    ExplorationHandler.look(game, [])
                return
            if result.code == "blocked":
                return
            if result.code == "not_reachable":
                return game.log("error", result.message)

            if result.code in {"no_recipe", "not_found"}:
                if MechanicsHandler._try_reach_tool(
                    game, first_words, second_words
                ):
                    return
            game.log("info", result.message)
            return

        try:
            target = Resolver.resolve_target(
                game, args, location_filter=FILTER_RECURSIVE, verb="use"
            )
            if not target:
                return
            if not is_directly_reachable(game, target):
                return game.log("error", reach_error(game, target))
            if not CommonHandler.check_observed_action(game, target, "use"):
                return
            if target.get("light_source") and target.get("switchable") is not False:
                is_on = bool(target.get("lit"))
                MechanicsHandler._set_switchable_state(game, target, turn_on=not is_on)
                return
            if (
                target.get("switchable") is True
                or target.get("on_turn_on")
                or target.get("on_turn_off")
            ):
                is_on = target.get("state") == "on"
                MechanicsHandler._set_switchable_state(game, target, turn_on=not is_on)
                return
            if target.get("type") == TYPE_FIXTURE or target.get("usable", False):
                if target.get("state") in {"on", "off"}:
                    game.record_player_tamper(target)
                    target["state"] = "on" if target["state"] == "off" else "off"
                    game.prune_restored_tamper(target)
                    game.log(
                        "success",
                        Texts.USE_STATE_TOGGLED.format(
                            target=target[ATTR_NAME], state=target["state"]
                        ),
                    )
                else:
                    game.log(
                        "info",
                        Texts.USE_NOTHING_HAPPENS.format(target=target[ATTR_NAME]),
                    )
                game.tick(1)
            else:
                game.pending_interaction = {"verb": "use", "args": args}
                game.log(
                    "info",
                    Texts.USE_ASK_WHAT_WITH.format(target=target[ATTR_NAME]),
                )
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def _strip_switch_particles(args: list[str], particles: frozenset[str], leading: frozenset[str]) -> list[str]:
        stripped = list(args)
        while stripped and stripped[-1].lower() in particles:
            stripped.pop()
        if len(stripped) >= 2 and stripped[0].lower() in leading:
            stripped.pop(0)
        return stripped

    @staticmethod
    def _set_switchable_state(game: GameState, target: dict[str, Any], *, turn_on: bool) -> None:
        if not is_directly_reachable(game, target):
            game.log("error", reach_error(game, target))
            return
        if not CommonHandler.check_observed_action(game, target, "use"):
            return
        if target.get("state") in {STATE_BROKEN, STATE_SABOTAGED}:
            game.log("error", Texts.LIGHT_BROKEN.format(target=target[ATTR_NAME]))
            return

        if target.get("light_source"):
            if target.get("switchable") is False:
                game.log("info", Texts.LIGHT_NOT_SWITCHABLE.format(target=target[ATTR_NAME]))
                return
            if turn_on:
                fuel = target.get("fuel")
                if fuel is not None and float(fuel) <= 0.0:
                    game.log("error", Texts.LIGHT_NO_FUEL.format(target=target[ATTR_NAME]))
                    return
                if target.get("lit"):
                    game.log("info", Texts.LIGHT_ALREADY_ON.format(target=target[ATTR_NAME]))
                    return
                was_dark = game.is_room_dark(game.location)
                game.record_player_tamper(target)
                target["lit"] = True
                game.prune_restored_tamper(target)
                game.record_item_used(target, "turn_on")
                game.log("success", Texts.LIGHT_TURNED_ON.format(target=target[ATTR_NAME]))
                if target.get("on_turn_on"):
                    game.effects.process(target["on_turn_on"])
                game.tick(1)
                if was_dark and not game.is_room_dark(game.location):
                    from engine.handlers.exploration import ExplorationHandler
                    ExplorationHandler.look(game, [])
            else:
                if not target.get("lit"):
                    game.log("info", Texts.LIGHT_ALREADY_OFF.format(target=target[ATTR_NAME]))
                    return
                was_lit = not game.is_room_dark(game.location)
                game.record_player_tamper(target)
                target["lit"] = False
                game.prune_restored_tamper(target)
                game.log("success", Texts.LIGHT_TURNED_OFF.format(target=target[ATTR_NAME]))
                if target.get("on_turn_off"):
                    game.effects.process(target["on_turn_off"])
                game.tick(1)
                if was_lit and game.is_room_dark(game.location):
                    game.log("info", Texts.LIGHT_ROOM_NOW_DARK)
            return

        if (
            target.get("switchable") is True
            or target.get("state") in {"on", "off"}
            or target.get("on_turn_on")
            or target.get("on_turn_off")
        ):
            currently_on = target.get("state") == "on"
            if turn_on:
                if currently_on:
                    game.log("info", Texts.SWITCH_ALREADY_ON.format(target=target[ATTR_NAME]))
                    return
                was_dark = game.is_room_dark(game.location)
                game.record_player_tamper(target)
                target["state"] = "on"
                game.prune_restored_tamper(target)
                game.record_item_used(target, "turn_on")
                game.log("success", Texts.SWITCH_TURNED_ON.format(target=target[ATTR_NAME]))
                if target.get("on_turn_on"):
                    game.effects.process(target["on_turn_on"])
                game.tick(1)
                if was_dark and not game.is_room_dark(game.location):
                    from engine.handlers.exploration import ExplorationHandler
                    ExplorationHandler.look(game, [])
            else:
                if not currently_on:
                    game.log("info", Texts.SWITCH_ALREADY_OFF.format(target=target[ATTR_NAME]))
                    return
                was_lit = not game.is_room_dark(game.location)
                game.record_player_tamper(target)
                target["state"] = "off"
                game.prune_restored_tamper(target)
                game.log("success", Texts.SWITCH_TURNED_OFF.format(target=target[ATTR_NAME]))
                if target.get("on_turn_off"):
                    game.effects.process(target["on_turn_off"])
                game.tick(1)
                if was_lit and game.is_room_dark(game.location):
                    game.log("info", Texts.LIGHT_ROOM_NOW_DARK)
            return

        game.log("info", Texts.TURN_NOT_SWITCHABLE.format(target=target[ATTR_NAME]))

    @staticmethod
    def _handle_light_transition(game: GameState, was_dark: bool, was_lit: bool) -> None:
        if was_dark and not game.is_room_dark(game.location):
            from engine.handlers.exploration import ExplorationHandler

            ExplorationHandler.look(game, [])
        elif was_lit and game.is_room_dark(game.location):
            game.log("info", Texts.LIGHT_ROOM_NOW_DARK)

    @staticmethod
    def turn_on(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        stripped = MechanicsHandler._strip_switch_particles(
            args, frozenset({"an", "ein", "on"}), frozenset({"an", "on"})
        )
        if any(w.lower() in {"mit", "with"} for w in stripped):
            MechanicsHandler.use(game, stripped)
            return
        clean_args = Resolver.clean_args(stripped)
        if not clean_args:
            return game.log("error", Texts.TURN_ON_MISSING_TARGET)
        try:
            target = Resolver.resolve_target(
                game, clean_args, location_filter=FILTER_RECURSIVE, verb="turn_on"
            )
            if target:
                MechanicsHandler._set_switchable_state(game, target, turn_on=True)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def turn_off(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        stripped = MechanicsHandler._strip_switch_particles(
            args, frozenset({"aus", "ab", "off"}), frozenset({"aus", "ab", "off"})
        )
        clean_args = Resolver.clean_args(stripped)
        if not clean_args:
            return game.log("error", Texts.TURN_OFF_MISSING_TARGET)
        try:
            target = Resolver.resolve_target(
                game, clean_args, location_filter=FILTER_RECURSIVE, verb="turn_off"
            )
            if target:
                MechanicsHandler._set_switchable_state(game, target, turn_on=False)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def switch(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        lower = [w.lower() for w in args]
        if not lower:
            return game.log("error", Texts.SWITCH_MISSING_TARGET)
        if lower[-1] == "um":
            args = args[:-1]
            lower = lower[:-1]
            if not lower:
                return game.log("error", Texts.SWITCH_MISSING_TARGET)
        off_particles = {"aus", "ab", "off"}
        on_particles = {"ein", "an", "on"}
        if lower[-1] in off_particles:
            return MechanicsHandler.turn_off(game, args[:-1])
        if len(lower) >= 2 and lower[0] in off_particles:
            return MechanicsHandler.turn_off(game, args[1:])
        if lower[-1] in on_particles:
            return MechanicsHandler.turn_on(game, args[:-1])
        if len(lower) >= 2 and lower[0] in {"an", "on"}:
            return MechanicsHandler.turn_on(game, args[1:])

        clean_args = Resolver.clean_args(args)
        if not clean_args:
            return game.log("error", Texts.SWITCH_MISSING_TARGET)
        try:
            target = Resolver.resolve_target(
                game, clean_args, location_filter=FILTER_RECURSIVE, verb="switch"
            )
            if not target:
                return
            if target.get("light_source"):
                is_on = bool(target.get("lit"))
            else:
                is_on = target.get("state") == "on"
            MechanicsHandler._set_switchable_state(game, target, turn_on=not is_on)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def play(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        clean_args = Resolver.clean_args(args)
        if not clean_args:
            return game.log("error", Texts.PLAY_MISSING_TARGET)
        try:
            target = Resolver.resolve_target(
                game, clean_args, location_filter=FILTER_RECURSIVE, verb="play"
            )
            if not target:
                return
            if not is_directly_reachable(game, target):
                return game.log("error", reach_error(game, target))
            if not (target.get("playable") or target.get("play_text")):
                return game.log(
                    "info",
                    Texts.PLAY_NOT_PLAYABLE.format(target=target[ATTR_NAME]),
                )
            if target.get("state") in {STATE_BROKEN, STATE_SABOTAGED}:
                return game.log(
                    "error",
                    Texts.PLAY_BROKEN.format(target=target[ATTR_NAME]),
                )

            game.log(
                "story",
                str(
                    target.get("play_text")
                    or Texts.PLAY_DEFAULT.format(target=target[ATTR_NAME])
                ),
            )
            present_npcs = [
                npc
                for npc in game.npcs
                if npc.get("location") == game.location and not npc.get("remote_comms")
            ]
            if present_npcs and target.get("play_audience_text"):
                raw_audience = str(target["play_audience_text"])
                try:
                    audience_msg = raw_audience.format(
                        npc=present_npcs[0][ATTR_NAME],
                        target=target[ATTR_NAME],
                    )
                except KeyError:
                    audience_msg = raw_audience
                game.log("info", audience_msg)

            if target.get("play_noise") and getattr(game, "ai", None) is not None:
                game.ai.notify_noise(game.location, float(target["play_noise"]))
            on_play = target.get("on_play")
            if on_play:
                game.effects.process(on_play)
            game.record_item_used(target, "play")
            game.tick(1)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def _format_locked_msg(target: ObjectData) -> str:
        locked_msg = target.get("locked_msg")
        if isinstance(locked_msg, str) and locked_msg:
            try:
                return locked_msg.format(target=target[ATTR_NAME])
            except KeyError:
                return locked_msg
        return Texts.OPEN_LOCKED.format(target=target[ATTR_NAME])

    @staticmethod
    def open(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        try:
            target = Resolver.resolve_target(
                game, args, location_filter=FILTER_RECURSIVE, verb="open"
            )
            if not target:
                return
            is_door = bool(target.get("linked_exit"))
            is_openable = bool(target.get("openable"))
            if target.get("type") != TYPE_CONTAINER and not is_door and not is_openable:
                if target.get("is_locked", False):
                    return game.log("error", MechanicsHandler._format_locked_msg(target))
                return game.log("error", Texts.OPEN_NOT_CONTAINER)
            if not is_directly_reachable(game, target):
                return game.log("error", reach_error(game, target))
            is_container_open = (
                CommonHandler.is_open_container(target)
                if target.get("type") == TYPE_CONTAINER and not is_door
                else bool(target.get("is_open", False))
            )
            if is_container_open:
                return game.log(
                    "info",
                    Texts.OPEN_ALREADY_OPEN.format(target=target[ATTR_NAME]),
                )
            if not CommonHandler.check_observed_action(game, target, "open"):
                return
            game.record_player_tamper(target)
            if target.get("is_locked", False):
                key_id = target.get("key_id")
                key = game.objects.get(key_id) if isinstance(key_id, str) else None
                if not key or not CommonHandler.is_held_by_player(game, key):
                    game.prune_restored_tamper(target)
                    return game.log("error", MechanicsHandler._format_locked_msg(target))
                target["is_locked"] = False
                game.record_item_used(key, "unlock")
                game.log(
                    "info",
                    Texts.OPEN_UNLOCK_WITH_KEY.format(
                        target=target[ATTR_NAME], key=key[ATTR_NAME]
                    ),
                )

            was_dark = game.is_room_dark(game.location)
            target["is_open"] = True
            game.prune_restored_tamper(target)
            game.log("success", Texts.OPEN_SUCCESS.format(target=target[ATTR_NAME]))
            if CommonHandler.is_zero_gravity(game, target):
                CommonHandler.release_liquids_from_container(game, target)
            if target.get("type") == TYPE_CONTAINER:
                is_dark = game.is_room_dark(game.location)
                contents = [
                    obj[ATTR_NAME]
                    for obj in game.objects.values()
                    if obj.get("location") == target[ATTR_ID]
                    and (
                        not is_dark
                        or game.connections.is_object_visible_in_dark(obj, game.location)
                    )
                ]
                if contents:
                    game.log("info", Texts.OPEN_CONTAINS.format(', '.join(contents)))
            on_open = target.get("on_open")
            if on_open:
                game.effects.process(on_open)
            game.tick(1)
            if was_dark and not game.is_room_dark(game.location):
                from engine.handlers.exploration import ExplorationHandler
                ExplorationHandler.look(game, [])
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def close(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        try:
            target = Resolver.resolve_target(
                game, args, location_filter=FILTER_RECURSIVE, verb="close"
            )
            if not target:
                return
            if (
                target.get("type") != TYPE_CONTAINER
                and not target.get("linked_exit")
                and not target.get("openable")
            ):
                return game.log("error", Texts.CLOSE_NOT_CONTAINER)
            if not is_directly_reachable(game, target):
                return game.log("error", reach_error(game, target))
            is_open_now = (
                CommonHandler.is_open_container(target)
                if target.get("type") == TYPE_CONTAINER and not target.get("linked_exit")
                else bool(target.get("is_open", False))
            )
            if not is_open_now:
                return game.log(
                    "info",
                    Texts.CLOSE_ALREADY_CLOSED.format(target=target[ATTR_NAME]),
                )
            if target.get("jammed"):
                return game.log(
                    "error",
                    Texts.CLOSE_JAMMED.format(target=target[ATTR_NAME]),
                )
            was_lit = not game.is_room_dark(game.location)
            game.record_player_tamper(target)
            target["is_open"] = False
            game.prune_restored_tamper(target)
            game.log("success", Texts.CLOSE_SUCCESS.format(target=target[ATTR_NAME]))
            game.tick(1)
            if was_lit and game.is_room_dark(game.location):
                game.log("info", Texts.LIGHT_ROOM_NOW_DARK)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def break_(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        separators = {"mit", "with", "in", "using", "an", "gegen"}
        index = next((i for i, word in enumerate(args) if word.lower() in separators), None)
        target_words = args if index is None else args[:index]
        tool_words = [] if index is None else args[index + 1 :]
        separator = "" if index is None else args[index].lower()

        try:
            target = Resolver.resolve_target(
                game, target_words, location_filter=FILTER_RECURSIVE, verb="break_target"
            )
            if not target:
                return
            if not is_directly_reachable(game, target):
                return game.log("error", reach_error(game, target))
            if target.get("state") == STATE_BROKEN:
                return game.log("info", Texts.BREAK_ALREADY_BROKEN.format(target=target[ATTR_NAME]))

            target_is_npc = target in game.npcs
            target_is_door = bool(target.get("linked_exit"))
            if not target_is_npc and not CommonHandler.check_observed_action(game, target, "break"):
                return
            was_dark = game.is_room_dark(game.location)
            was_lit = not was_dark

            if tool_words:
                tool_filter = (
                    FILTER_RECURSIVE if separator in {"in", "an", "gegen"} else FILTER_INVENTORY
                )
                tool = Resolver.resolve_target(
                    game, tool_words, location_filter=tool_filter, verb="break_tool"
                )
                if not tool:
                    return
                if not is_directly_reachable(game, tool):
                    return game.log("error", reach_error(game, tool))
                if tool is target or tool.get(ATTR_ID) == target.get(ATTR_ID):
                    return game.log("error", Texts.PUT_PHYSICALLY_IMPOSSIBLE)
                if tool.get("state") == STATE_BROKEN:
                    return game.log(
                        "error", Texts.TOOL_BROKEN_ERROR.format(tool=tool[ATTR_NAME])
                    )

                result = game.perform_combine(
                    " ".join(target_words),
                    " ".join(tool_words),
                    verb="break",
                    log_success_before_effects=True,
                )
                if result.success:
                    game.ai.notify_noise(game.location, float(target.get("break_noise", 0.9)))
                    game.tick(1)
                    MechanicsHandler._handle_light_transition(game, was_dark, was_lit)
                    return
                if result.code == "not_reachable":
                    return game.log("error", result.message)

                if target_is_npc or target_is_door:
                    if tool in game.objects.values() and tool.get("fragile", False):
                        MechanicsHandler._break_object(game, tool)
                        game.log(
                            "info",
                            Texts.BREAK_TOOL_SHATTERED.format(
                                tool=tool[ATTR_NAME], target=target[ATTR_NAME]
                            ),
                        )
                        game.ai.notify_noise(game.location, float(tool.get("break_noise", 0.8)))
                        game.tick(1)
                        MechanicsHandler._handle_light_transition(game, was_dark, was_lit)
                    else:
                        game.log(
                            "info",
                            Texts.BREAK_TOOL_NOT_STRONG.format(
                                tool=tool[ATTR_NAME], target=target[ATTR_NAME]
                            ),
                        )
                    return

                tool_damage = float(tool.get("damage", 0))
                target_toughness = float(target.get("toughness", float("inf")))
                if target.get("fragile", False) or tool_damage >= target_toughness:
                    MechanicsHandler._break_object(game, target)
                    game.record_item_used(tool, "break")
                    game.log(
                        "success",
                        Texts.BREAK_WITH_TOOL_SUCCESS.format(
                            tool=tool[ATTR_NAME], target=target[ATTR_NAME]
                        ),
                    )
                    game.ai.notify_noise(game.location, float(target.get("break_noise", 0.9)))
                    game.tick(1)
                    MechanicsHandler._handle_light_transition(game, was_dark, was_lit)
                elif tool in game.objects.values() and tool.get("fragile", False):
                    MechanicsHandler._break_object(game, tool)
                    game.log(
                        "info",
                        Texts.BREAK_TOOL_SHATTERED.format(
                            tool=tool[ATTR_NAME], target=target[ATTR_NAME]
                        ),
                    )
                    game.ai.notify_noise(game.location, float(tool.get("break_noise", 0.8)))
                    game.tick(1)
                    MechanicsHandler._handle_light_transition(game, was_dark, was_lit)
                else:
                    game.log(
                        "info",
                        Texts.BREAK_TOOL_NOT_STRONG.format(
                            tool=tool[ATTR_NAME], target=target[ATTR_NAME]
                        ),
                    )
                return

            if target_is_npc or target_is_door:
                game.log("info", Texts.BREAK_NEED_TOOL)
                return

            if target.get("fragile", False) or target.get("toughness", float("inf")) == 0:
                MechanicsHandler._break_object(game, target)
                game.log(
                    "success",
                    Texts.BREAK_BARE_HANDS_SUCCESS.format(target=target[ATTR_NAME]),
                )
                game.ai.notify_noise(game.location, float(target.get("break_noise", 0.5)))
                game.tick(1)
                MechanicsHandler._handle_light_transition(game, was_dark, was_lit)
            else:
                game.log("info", Texts.BREAK_NEED_TOOL)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def fix(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        separators = {"mit", "with", "using"}
        index = next((i for i, word in enumerate(args) if word.lower() in separators), None)
        target_words = args if index is None else args[:index]
        tool_words = [] if index is None else args[index + 1 :]
        try:
            target = Resolver.resolve_target(
                game, target_words, location_filter=FILTER_RECURSIVE, verb="fix"
            )
            if not target:
                return
            if not is_directly_reachable(game, target):
                return game.log("error", reach_error(game, target))
            if target.get("state") == STATE_SABOTAGED:
                return game.log("info", Texts.FIX_SABOTAGED_HINT)
            if target.get("state") != STATE_BROKEN:
                return game.log(
                    "info",
                    Texts.FIX_NOT_BROKEN.format(target=target[ATTR_NAME]),
                )

            used_tool: dict[str, Any] | None = None
            if tool_words:
                tool = Resolver.resolve_target(
                    game, tool_words, location_filter=FILTER_INVENTORY, verb="fix_tool"
                )
                if not tool:
                    return
                if tool.get("state") == STATE_BROKEN:
                    return game.log(
                        "error", Texts.TOOL_BROKEN_ERROR.format(tool=tool[ATTR_NAME])
                    )
                if tool.get("is_tool"):
                    used_tool = tool
            else:
                used_tool = next(
                    (
                        obj
                        for obj in game.objects.values()
                        if obj.get("is_tool")
                        and obj.get("state") != STATE_BROKEN
                        and CommonHandler.is_held_by_player(game, obj)
                    ),
                    None,
                )
            if used_tool is None:
                return game.log("error", Texts.FIX_NEED_TOOL)

            game.record_item_used(used_tool, "fix")
            game.record_player_tamper(target)
            target["state"] = STATE_NORMAL
            game.prune_restored_tamper(target)
            target["name"] = (
                target["name"]
                .removesuffix(Texts.BROKEN_SUFFIX)
                .removeprefix(Texts.BROKEN_PREFIX)
            )
            if "_orig_desc" in target:
                target["desc"] = target.pop("_orig_desc")
            game.log("success", Texts.FIX_SUCCESS.format(target=target[ATTR_NAME]))
            game.tick(5)
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def wait(game: GameState, args: list[str]) -> None:
        lower_args = [w.lower() for w in args]
        if lower_args and lower_args[0] in {"bis", "until"}:
            clock_start = game.config.get("meta", {}).get("clock_start_minutes")
            if not isinstance(clock_start, int) or isinstance(clock_start, bool) or clock_start < 0:
                game.log("error", Texts.WAIT_NO_CLOCK)
                return
            if len(args) < 2:
                game.log("error", Texts.WAIT_INVALID_TIME)
                return
            raw_time = args[1].strip()
            target_min: int | None = None
            if ":" in raw_time:
                parts = raw_time.split(":", 1)
                if parts[0].isdigit() and parts[1].isdigit():
                    h, m = int(parts[0]), int(parts[1])
                    if (0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0):
                        target_min = (h * 60 + m) % 1440
            elif raw_time.isdigit() and len(raw_time) in {3, 4}:
                h, m = int(raw_time[:-2]), int(raw_time[-2:])
                if (0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0):
                    target_min = (h * 60 + m) % 1440
            if target_min is None:
                game.log("error", Texts.WAIT_INVALID_TIME)
                return

            cur_min = (clock_start + game.time) % 1440
            delta = (target_min - cur_min) % 1440
            if delta == 0:
                game.log("info", Texts.WAIT_ALREADY_TIME.format(time=game.format_time_display()))
                return
            delta = min(720, delta)
            interrupted, elapsed = MechanicsHandler._step_wait(game, delta, interrupt_on_event=True)
            time_str = game.format_time_display()
            if interrupted:
                game.log("info", Texts.WAIT_INTERRUPTED.format(minutes=elapsed, time=time_str))
            else:
                game.log("info", Texts.WAIT_UNTIL_DONE.format(time=time_str, minutes=elapsed))
            return

        minutes = 10
        if args and args[0].isdigit():
            minutes = max(1, min(60, int(args[0])))
        game.log("info", Texts.WAIT_MINUTES.format(minutes=minutes))
        MechanicsHandler._step_wait(game, minutes, interrupt_on_event=False)

    @staticmethod
    def _step_wait(
        game: GameState, minutes: int, *, interrupt_on_event: bool
    ) -> tuple[bool, int]:
        elapsed = 0
        for _ in range(minutes):
            if game.game_over or game.pending_chapter_load:
                return True, elapsed
            log_before = len(game.logs)
            npcs_before = {
                n.get("id") for n in game.npcs if n.get("location") == game.location
            }
            game.tick(1)
            elapsed += 1
            if game.game_over or game.pending_chapter_load:
                return True, elapsed
            if interrupt_on_event:
                npcs_after = {
                    n.get("id") for n in game.npcs if n.get("location") == game.location
                }
                new_logs = game.logs[log_before:]
                has_notable_log = any(
                    entry.get("type") in {"event", "alarm"} for entry in new_logs
                )
                if has_notable_log or (npcs_after - npcs_before):
                    return True, elapsed
        return False, elapsed

    @staticmethod
    def _try_reach_tool(
        game: GameState, first_words: list[str], second_words: list[str]
    ) -> bool:
        try:
            first = Resolver.resolve_target(game, first_words, location_filter=FILTER_RECURSIVE)
            second = Resolver.resolve_target(game, second_words, location_filter=FILTER_RECURSIVE)
        except ResolutionError:
            return False
        if not first or not second:
            return False
        if first.get("is_tool") and first.get("reach", 0) > 0:
            tool, target, target_words, tool_words = first, second, second_words, first_words
        elif second.get("is_tool") and second.get("reach", 0) > 0:
            tool, target, target_words, tool_words = second, first, first_words, second_words
        else:
            return False
        if not CommonHandler.is_held_by_player(game, tool) or tool.get("state") == STATE_BROKEN:
            return False
        from engine.handlers.inventory import InventoryHandler

        game.log(
            "info",
            Texts.TRY_TAKE_WITH_TOOL.format(
                target=target[ATTR_NAME], tool=tool[ATTR_NAME]
            ),
        )
        InventoryHandler.take(game, target_words + ["mit"] + tool_words)
        return True

    @staticmethod
    def _check_heftable(game: GameState, target: dict[str, Any]) -> bool:
        if not any(target is obj for obj in game.objects.values()):
            game.log("error", Texts.WEIGH_ONLY_OBJECTS)
            return False
        if not is_directly_reachable(game, target):
            game.log("error", reach_error(game, target))
            return False
        if target.get(ATTR_MATTER) == MATTER_LIQUID:
            game.log("error", Texts.WEIGH_LIQUID.format(item=target[ATTR_NAME]))
            return False

        from engine.handlers.inventory import InventoryHandler

        if (
            not InventoryHandler._is_takeable(target)
            or target.get(ATTR_WEIGHT, float("inf")) == float("inf")
            or CommonHandler.get_total_weight(game, target) == float("inf")
        ):
            game.log("error", Texts.WEIGH_TOO_HEAVY.format(item=target[ATTR_NAME]))
            return False
        return True

    @staticmethod
    def _feel_label_for_item(
        game: GameState, target: dict[str, Any], gravity: float
    ) -> str:
        hint = target.get("weight_hint")
        if isinstance(hint, str):
            stripped_hint = hint.strip()
            if stripped_hint and len(stripped_hint) <= 16:
                return stripped_hint
        felt_weight = CommonHandler.get_total_weight(game, target) * gravity
        if felt_weight < 0.25:
            return Texts.INV_WEIGHT_FEEL_FEATHER
        if felt_weight < 1.0:
            return Texts.INV_WEIGHT_FEEL_LIGHT
        if felt_weight < 3.0:
            return Texts.INV_WEIGHT_FEEL_MEDIUM
        if felt_weight < 10.0:
            return Texts.INV_WEIGHT_FEEL_HEAVY
        return Texts.INV_WEIGHT_FEEL_VERY_HEAVY

    @staticmethod
    def weigh(game: GameState, args: list[str]) -> None:
        """Schätzt das gefühlte Gewicht eines Objekts in der Hand oder vergleicht zwei Objekte."""
        if game.hidden_in:
            return game.log("error", Texts.ERR_HIDDEN)
        if not args:
            return game.log("error", Texts.WEIGH_MISSING_TARGET)

        scale_preps = {"auf", "on", "in", "into"}
        scale_idx = next((i for i, word in enumerate(args) if word.lower() in scale_preps), None)
        try:
            if scale_idx is not None:
                first_words = Resolver.clean_args(args[:scale_idx])
                second_words = Resolver.clean_args(args[scale_idx + 1 :])
                if not first_words or not second_words:
                    return game.log("error", Texts.WEIGH_MISSING_TARGET)
                first = Resolver.resolve_target(
                    game, first_words, location_filter=FILTER_RECURSIVE, verb="weigh"
                )
                second = Resolver.resolve_target(
                    game, second_words, location_filter=FILTER_RECURSIVE, verb="weigh"
                )
                if not first or not second:
                    return
                if second.get("is_scale"):
                    return game.log(
                        "info",
                        Texts.WEIGH_USE_PUT_FOR_SCALE.format(
                            item=first[ATTR_NAME], scale=second[ATTR_NAME]
                        ),
                    )
                return game.log("error", Texts.WEIGH_MISSING_TARGET)

            gravity = game.get_room_gravity(game.location)
            if gravity <= CommonHandler.ZERO_G_EPSILON:
                return game.log("info", Texts.WEIGH_ZERO_G)

            compare_seps = {"gegen", "und", "mit", "versus", "vs", "and", "with", "against"}
            comp_idx = next((i for i, word in enumerate(args) if word.lower() in compare_seps), None)
            if comp_idx is not None:
                first_words = Resolver.clean_args(args[:comp_idx])
                second_words = Resolver.clean_args(args[comp_idx + 1 :])
                if not first_words or not second_words:
                    return game.log("error", Texts.WEIGH_MISSING_TARGET)
                first = Resolver.resolve_target(
                    game, first_words, location_filter=FILTER_RECURSIVE, verb="weigh"
                )
                second = Resolver.resolve_target(
                    game, second_words, location_filter=FILTER_RECURSIVE, verb="weigh"
                )
                if not first or not second:
                    return
                if not MechanicsHandler._check_heftable(game, first):
                    return
                if not MechanicsHandler._check_heftable(game, second):
                    return
                if first[ATTR_ID] == second[ATTR_ID]:
                    return game.log("info", Texts.WEIGH_COMPARE_SAME)

                w1 = CommonHandler.get_total_weight(game, first) * gravity
                w2 = CommonHandler.get_total_weight(game, second) * gravity
                game.record_item_hand_weighed(
                    first, MechanicsHandler._feel_label_for_item(game, first, gravity)
                )
                game.record_item_hand_weighed(
                    second, MechanicsHandler._feel_label_for_item(game, second, gravity)
                )
                tolerance = max(0.05, 0.05 * max(w1, w2))
                if abs(w1 - w2) <= tolerance:
                    return game.log(
                        "info",
                        Texts.WEIGH_COMPARE_EQUAL.format(
                            a=first[ATTR_NAME], b=second[ATTR_NAME]
                        ),
                    )
                if w1 > w2:
                    return game.log(
                        "info",
                        Texts.WEIGH_COMPARE_HEAVIER.format(
                            heavier=first[ATTR_NAME], lighter=second[ATTR_NAME]
                        ),
                    )
                return game.log(
                    "info",
                    Texts.WEIGH_COMPARE_HEAVIER.format(
                        heavier=second[ATTR_NAME], lighter=first[ATTR_NAME]
                    ),
                )

            clean_args = Resolver.clean_args(args)
            if not clean_args:
                return game.log("error", Texts.WEIGH_MISSING_TARGET)
            target = Resolver.resolve_target(
                game, clean_args, location_filter=FILTER_RECURSIVE, verb="weigh"
            )
            if not target:
                return
            if not MechanicsHandler._check_heftable(game, target):
                return

            game.record_item_hand_weighed(
                target, MechanicsHandler._feel_label_for_item(game, target, gravity)
            )
            hint = target.get("weight_hint")
            if isinstance(hint, str) and hint.strip():
                return game.log("info", hint)

            felt_weight = CommonHandler.get_total_weight(game, target) * gravity
            if felt_weight < 0.25:
                template = Texts.WEIGH_FEEL_FEATHER
            elif felt_weight < 1.0:
                template = Texts.WEIGH_FEEL_LIGHT
            elif felt_weight < 3.0:
                template = Texts.WEIGH_FEEL_MEDIUM
            elif felt_weight < 10.0:
                template = Texts.WEIGH_FEEL_HEAVY
            else:
                template = Texts.WEIGH_FEEL_VERY_HEAVY
            game.log("info", template.format(item=target[ATTR_NAME]))
        except ResolutionError as exc:
            game.log("error", str(exc))

    @staticmethod
    def _break_object(game: GameState, target: dict[str, Any]) -> None:
        old_scales = CommonHandler.get_scale_ancestors(game, target.get("location"))
        if target.get("is_scale") and target not in old_scales:
            old_scales.append(target)

        game.record_player_tamper(target)
        MechanicsHandler._mark_broken(target)
        room_id = CommonHandler.get_entity_room_id(game, target)
        level = (
            game.elevation
            if target.get("location") == LOC_INVENTORY
            else int(target.get("level", game.elevation))
        )
        target_id = target.get(ATTR_ID)

        if (
            isinstance(target_id, str)
            and target.get("type") == TYPE_CONTAINER
            and not target.get("linked_exit")
        ):
            target["is_locked"] = False
            target["is_open"] = True
            if CommonHandler.is_zero_gravity(game, target):
                CommonHandler.release_liquids_from_container(game, target)
            else:
                for obj in game.objects.values():
                    if (
                        obj.get("location") == target_id
                        and obj.get(ATTR_MATTER) == MATTER_LIQUID
                    ):
                        obj["location"] = LOC_VOID
                        obj["floating"] = False
                        if room_id == game.location:
                            game.log(
                                "info",
                                Texts.BREAK_LIQUID_SPILLED.format(
                                    item=obj[ATTR_NAME], container=target[ATTR_NAME]
                                ),
                            )

            released_names: list[str] = []
            for obj in game.objects.values():
                if obj.get("location") == target_id:
                    obj["location"] = room_id
                    obj["level"] = level
                    released_names.append(obj[ATTR_NAME])
            if released_names and room_id == game.location:
                game.log(
                    "info",
                    Texts.BREAK_CONTAINER_CONTENTS.format(
                        container=target[ATTR_NAME], contents=", ".join(released_names)
                    ),
                )

        drop_room_id = (
            game.location
            if room_id != game.location
            and (
                is_connecting_portal(game, target, game.location)
                or is_connecting_door(game, target, game.location)
            )
            else room_id
        )
        drop_level = (
            game.elevation
            if drop_room_id == game.location and room_id != game.location
            else level
        )
        drop_names: list[str] = []
        for drop_id in target.get("break_drops", []):
            drop_obj = game.objects.get(drop_id)
            if drop_obj is not None and drop_obj.get("location") == LOC_VOID:
                drop_obj["location"] = drop_room_id
                drop_obj["level"] = drop_level
                drop_names.append(drop_obj[ATTR_NAME])
        if drop_names and drop_room_id == game.location:
            game.log(
                "info",
                Texts.BREAK_DROPS_SPAWNED.format(
                    target=target[ATTR_NAME], drops=", ".join(drop_names)
                ),
            )

        CommonHandler.log_scale_updates(game, old_scales)

    @staticmethod
    def _mark_broken(target: dict[str, Any]) -> None:
        target.setdefault("_orig_desc", target.get("desc", ""))
        target["state"] = STATE_BROKEN
        if target.get("lit"):
            target["lit"] = False
        if not target["name"].endswith(Texts.BROKEN_SUFFIX):
            target["name"] = f"{target['name']}{Texts.BROKEN_SUFFIX}"
        target["desc"] = Texts.BROKEN_DESC

