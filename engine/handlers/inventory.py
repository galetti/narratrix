# narratrix_engine/engine/handlers/inventory.py
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.access import (
    _root_entity_and_location,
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
    LOC_INVENTORY,
    LOC_VOID,
    MATTER_LIQUID,
    STATE_BROKEN,
    TYPE_CONTAINER,
    TYPE_FIXTURE,
    TYPE_SCENERY,
    TYPE_SURFACE,
)
from engine.handlers.common import CommonHandler
from engine.resolver import AmbiguityError, ResolutionError, Resolver
from engine.schema import DialogueOptionData, NPCData, ObjectData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class InventoryHandler:

    @staticmethod
    def inventory(game: GameState, args: list[str]) -> None:
        table = game.build_inventory_table()
        if table["empty"]:
            game.log('info', Texts.INV_EMPTY)
        else:
            game.log('info', table["text"], table=table)

    @staticmethod
    def take(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log('error', Texts.ERR_HIDDEN)
        
        # Check "take X with Y"
        separators = ["mit", "with", "using"]
        sep_indices = [i for i, w in enumerate(args) if w.lower() in separators]
        
        item_words = args
        tool_words: list[str] = []
        
        if sep_indices:
            idx = sep_indices[0]
            item_words = args[:idx]
            tool_words = args[idx+1:]

        if any(w.lower() in {"all", "alles", "alle"} for w in args):
            # Alles nehmen (nur reachable, nicht bereits im Inventar)
            candidates = Resolver._collect_candidates(game, FILTER_RECURSIVE)
            object_identities = {id(obj) for obj in game.objects.values()}
            candidates = [
                obj for obj in candidates
                if id(obj) in object_identities
                and not CommonHandler.is_held_by_player(game, obj)
                and InventoryHandler._is_takeable(obj)
                and obj.get(ATTR_WEIGHT, float('inf')) < float('inf')
                and CommonHandler.get_total_weight(game, obj) < float('inf')
            ]
            taken: list[str] = []
            skipped_observed: list[dict[str, Any]] = []
            affected_scales: list[dict[str, Any]] = []
            for item in candidates:
                if item.get(ATTR_MATTER) == MATTER_LIQUID:
                    continue
                
                # Check Reach (Reichweite)
                if not is_directly_reachable(game, item, upward_reach=1):
                    continue
                if not CommonHandler.check_observed_action(game, item, "take", silent=True):
                    skipped_observed.append(item)
                    continue

                old_loc = item.get('location')
                game.invalidate_container_weight(old_loc)
                affected_scales.extend(CommonHandler.get_scale_ancestors(game, old_loc))

                if item.get('is_resource'):
                    existing = InventoryHandler._find_resource_in_inventory(game, item[ATTR_ID])
                    if existing:
                        existing['count'] = existing.get('count', 1) + item.get('count', 1)
                        item['location'] = LOC_VOID
                        game.record_item_found(existing, source_location=old_loc)
                        taken.append(f"{item.get('count',1)}x {item[ATTR_NAME]}")
                        continue
                
                item['location'] = LOC_INVENTORY
                game.record_item_found(item, source_location=old_loc)
                taken.append(item[ATTR_NAME])
                
            if taken:
                game.log('success', Texts.TAKE_ALL_SUCCESS.format(', '.join(taken)))
                CommonHandler.log_scale_updates(game, affected_scales)
                if skipped_observed:
                    game.log('info', Texts.TAKE_ALL_SKIPPED_OBSERVED)
                game.tick(len(taken))
            elif skipped_observed:
                CommonHandler.check_observed_action(game, skipped_observed[0], "take")
            elif game.is_room_dark(game.location):
                game.log('error', Texts.ACTION_TOO_DARK)
            else:
                game.log('info', Texts.TAKE_ALL_NOTHING)
            return

        clean_args = Resolver.clean_args(item_words)
        try:
            try:
                target = Resolver.resolve_target(
                    game, clean_args, location_filter=FILTER_RECURSIVE, verb='take'
                )
            except AmbiguityError as exc:
                room_candidates = [
                    c for c in exc.candidates if not CommonHandler.is_held_by_player(game, c)
                ]
                if len(room_candidates) == 1:
                    target = room_candidates[0]
                elif len(room_candidates) > 1:
                    raise AmbiguityError(room_candidates, exc.query_words) from exc
                else:
                    raise
            if target:
                if not any(target is obj for obj in game.objects.values()):
                    return game.log('error', Texts.TAKE_CANNOT_PERSON)
                if target['location'] == LOC_INVENTORY:
                    return game.log('info', Texts.TAKE_ALREADY)
                if not InventoryHandler._is_takeable(target):
                    return game.log('error', Texts.TAKE_TOO_HEAVY)
                
                # Vertikaler Check über zentrale Reichweitenlogik
                item_level = int(target.get('level', 0))
                player_level = game.elevation
                is_reachable = is_directly_reachable(game, target, upward_reach=1)
                used_reach_tool: ObjectData | None = None
                
                if not is_reachable:
                    _, root_loc, blocked_by_container = _root_entity_and_location(game, target)
                    if blocked_by_container or root_loc not in (game.location, LOC_INVENTORY):
                        game.log('error', reach_error(game, target))
                        return

                    dist = abs(item_level - player_level)
                    
                    # Tool Check
                    if tool_words:
                        try:
                            tool = Resolver.resolve_target(game, tool_words, location_filter=FILTER_INVENTORY, verb='tool')
                            if not tool:
                                game.log('error', Texts.TOOL_NOT_IN_INVENTORY)
                                return
                            if tool.get('state') == STATE_BROKEN:
                                game.log('error', Texts.TOOL_BROKEN_ERROR.format(tool=tool[ATTR_NAME]))
                                return
                            reach = int(tool.get('reach', 0))
                            if reach >= dist and is_directly_reachable(
                                game,
                                target,
                                upward_reach=max(1, reach),
                                allow_below=True,
                            ):
                                used_reach_tool = tool
                                game.log(
                                    'info',
                                    Texts.TOOL_USE_TO_REACH.format(
                                        tool=tool[ATTR_NAME], target=target[ATTR_NAME]
                                    ),
                                )
                            else:
                                game.log(
                                    'error',
                                    Texts.TOOL_NOT_LONG_ENOUGH.format(tool=tool[ATTR_NAME]),
                                )
                                return
                        except ResolutionError:
                            game.log('error', Texts.TOOL_NOT_IN_INVENTORY)
                            return
                    else:
                        # Kein Tool
                        if item_level > player_level + 1:
                            game.log(
                                'error',
                                Texts.REACH_TOO_HIGH.format(
                                    target=target[ATTR_NAME], level=item_level
                                ),
                            )
                            return
                        if item_level < player_level:
                            game.log(
                                'error',
                                Texts.REACH_TOO_LOW.format(
                                    target=target[ATTR_NAME], level=item_level
                                ),
                            )
                            return
                        game.log('error', reach_error(game, target))
                        return

                weight = CommonHandler.get_total_weight(game, target)
                if weight == float('inf') or target.get(ATTR_WEIGHT, float('inf')) == float('inf'):
                    return game.log('error', Texts.TAKE_TOO_HEAVY)
                if target.get(ATTR_MATTER) == MATTER_LIQUID:
                    if CommonHandler.is_zero_gravity(game, target):
                        return InventoryHandler._capture_floating_liquid(
                            game, target, tool_words
                        )
                    return game.log('error', Texts.TAKE_LIQUID_ERROR)

                if not CommonHandler.check_observed_action(game, target, "take"):
                    return

                old_loc = target.get('location')
                old_scales = CommonHandler.get_scale_ancestors(game, old_loc)
                game.invalidate_container_weight(old_loc)

                if target.get('is_resource'):
                    existing = InventoryHandler._find_resource_in_inventory(game, target[ATTR_ID])
                    if existing:
                        amount = target.get('count', 1)
                        existing['count'] = existing.get('count', 1) + amount
                        target['location'] = LOC_VOID
                        game.record_item_found(existing, source_location=old_loc)
                        if used_reach_tool is not None:
                            game.record_item_used(used_reach_tool, "reach")
                        game.log(
                            'success',
                            Texts.TAKE_RESOURCE_SUCCESS.format(
                                amount=amount,
                                item=target[ATTR_NAME],
                                total=existing['count'],
                            ),
                        )
                        CommonHandler.log_scale_updates(game, old_scales)
                        game.tick(1)
                        return

                old_surface_level = int(target.get('level', game.elevation))
                target['location'] = LOC_INVENTORY
                target['level'] = 0
                game.record_item_found(target, source_location=old_loc)
                if used_reach_tool is not None:
                    game.record_item_used(used_reach_tool, "reach")
                game.log('success', Texts.TAKE_SUCCESS.format(item=target[ATTR_NAME]))
                
                # Items IN target auch mitnehmen?
                if target.get('type') == TYPE_SURFACE:
                    contents = [o for o in game.objects.values() if o['location'] == target[ATTR_ID]]
                    names: list[str] = []
                    for item in contents:
                        if (
                            item.get('movable') is False
                            or item.get(ATTR_MATTER) == MATTER_LIQUID
                            or not CommonHandler.check_observed_action(game, item, "take")
                        ):
                            item['location'] = (
                                old_loc if old_loc in game.rooms else game.location
                            )
                            item['level'] = old_surface_level
                            continue
                        item['location'] = LOC_INVENTORY
                        item['level'] = 0
                        game.record_item_found(item, source_location=old_loc)
                        names.append(item[ATTR_NAME])
                    if names:
                        game.log('info', Texts.TAKE_STORED_ALSO.format(', '.join(names)))
                
                CommonHandler.log_scale_updates(game, old_scales)
                game.tick(1)
        except ResolutionError as e:
            game.log('error', str(e))

    @staticmethod
    def drop(game: GameState, args: list[str]) -> None:
        if game.hidden_in:
            return game.log('error', Texts.ERR_HIDDEN)
        
        clean_args = Resolver.clean_args(args)
        try:
            target = Resolver.resolve_target(game, clean_args, location_filter=FILTER_INVENTORY, verb='drop')
            if target:
                if target.get(ATTR_MATTER) == MATTER_LIQUID:
                    return game.log('error', Texts.TAKE_LIQUID_ERROR)
                old_loc = target.get('location')
                target['location'] = game.location
                # Item landet auf aktueller Ebene
                target['level'] = game.elevation
                game.invalidate_container_weight(old_loc)
                
                drop_msg = (
                    Texts.DROP_ZERO_G_SUCCESS.format(item=target[ATTR_NAME])
                    if CommonHandler.is_zero_gravity(game)
                    else Texts.DROP_SUCCESS.format(item=target[ATTR_NAME])
                )
                game.log('success', drop_msg)
                game.tick(1)
        except ResolutionError as e:
            game.log('error', str(e))

    @staticmethod
    def _split_item_and_npc_args(game: GameState, args: list[str]) -> tuple[list[str], list[str]]:
        separators = ("an", "to", "dem", "der")
        sep_indices = [i for i, w in enumerate(args) if w.lower() in separators]

        for idx in reversed(sep_indices):
            left = args[:idx]
            right = args[idx + 1 :]
            if left and right:
                try:
                    found = Resolver.find_mentioned_npc(game, right) is not None
                except AmbiguityError:
                    found = True
                if found:
                    return left, right

        if game.dialogue_active and game.dialogue_partner is not None:
            if len(args) >= 2:
                try:
                    found_last = Resolver.find_mentioned_npc(game, [args[-1]]) is not None
                except AmbiguityError:
                    found_last = True
                if found_last:
                    return args[:-1], [args[-1]]
            return list(args), []

        if sep_indices:
            idx = sep_indices[-1]
            return args[:idx], args[idx + 1 :]
        if len(args) >= 2:
            return args[:-1], [args[-1]]
        return [], []

    @staticmethod
    def give(game: GameState, args: list[str]) -> None:
        if any(w.lower() in {"durch", "through"} for w in args):
            from engine.handlers.mechanics import MechanicsHandler

            with game.lock:
                MechanicsHandler.pass_through(game, args)
            return
        npc: NPCData | None = None
        reaction_entry: DialogueOptionData | None = None

        with game.lock:
            if game.hidden_in:
                game.log('error', Texts.ERR_HIDDEN)
                return

            if not args:
                game.log('error', Texts.GIVE_MISSING_ARGS)
                return

            item_words, npc_words = InventoryHandler._split_item_and_npc_args(game, args)
            if not item_words:
                game.log('error', Texts.GIVE_MISSING_ARGS)
                return

            try:
                try:
                    item = Resolver.resolve_target(
                        game, item_words, location_filter=FILTER_INVENTORY, verb='give_item'
                    )
                except AmbiguityError as exc:
                    resource_ids = {
                        cand.get("resource_id")
                        for cand in exc.candidates
                        if isinstance(cand.get("resource_id"), str) and cand.get("resource_id")
                    }
                    if len(resource_ids) == 1 and len(exc.candidates) > 1 and all(
                        cand.get("resource_id") in resource_ids for cand in exc.candidates
                    ):
                        item = exc.candidates[0]
                    else:
                        raise
                if not item:
                    return
                if npc_words:
                    npc = Resolver.find_mentioned_npc(game, npc_words)
                elif game.dialogue_active and game.dialogue_partner is not None:
                    npc = game.dialogue_partner
                if not npc:
                    game.log('error', Texts.GIVE_NPC_NOT_HERE)
                    return
                if not CommonHandler.is_npc_active(npc):
                    game.log('error', Texts.TALK_NPC_INACTIVE.format(npc=npc[ATTR_NAME]))
                    return
                if not is_directly_reachable(game, npc):
                    game.log('error', reach_error(game, npc))
                    return

                was_lit = not game.is_room_dark(game.location)
                transaction = game.crafting.perform_between(item, npc, "use")
                if transaction.success:
                    game.record_item_used(item, "give")
                    game.log('success', transaction.message)
                    game.tick(1)
                    if was_lit and game.is_room_dark(game.location):
                        game.log('info', Texts.LIGHT_ROOM_NOW_DARK)
                    return
                if transaction.code != "no_recipe":
                    game.log('character', transaction.message)
                    return

                trigger_ids = [f"received_{item[ATTR_ID]}"]
                if item.get('type') == TYPE_CONTAINER:
                    contents = [
                        o for o in game.objects.values() if o['location'] == item[ATTR_ID]
                    ]
                    for c in contents:
                        trigger_ids.append(f"received_{c[ATTR_ID]}")

                current_state = npc.get('state', 'default')
                if 'states' in npc:
                    dialogue_db = npc['states'].get(current_state, {}).get('dialogue', {})
                else:
                    dialogue_db = npc.get('dialogue', {}).get(current_state, {})

                for _topic, entry in dialogue_db.items():
                    if isinstance(entry, dict) and 'condition' in entry:
                        cond = entry['condition']
                        if (
                            isinstance(cond, dict)
                            and cond.get('type') == 'knowledge'
                            and cond.get('value') in trigger_ids
                        ):
                            reaction_entry = entry
                            break
                        if isinstance(cond, str) and cond in trigger_ids:
                            reaction_entry = entry
                            break

                if not reaction_entry:
                    game.log('character', Texts.GIVE_REFUSED.format(npc=npc[ATTR_NAME]))
                    return

                game.record_item_used(item, "give")
                game.log(
                    'success',
                    Texts.GIVE_SUCCESS.format(item=item[ATTR_NAME], npc=npc[ATTR_NAME]),
                )
                def _void_recursive(entity_id: str) -> None:
                    for obj in game.objects.values():
                        if obj.get('location') == entity_id:
                            obj['location'] = LOC_VOID
                            _void_recursive(obj[ATTR_ID])

                old_loc = item.get('location')
                if item.get('is_resource'):
                    remaining = int(item.get('count', 1)) - 1
                    if remaining > 0:
                        item['count'] = remaining
                    else:
                        item['location'] = LOC_VOID
                else:
                    item['location'] = LOC_VOID
                    _void_recursive(item[ATTR_ID])
                game.invalidate_container_weight(old_loc)
                for t_id in trigger_ids:
                    game.add_knowledge(t_id)
                if was_lit and game.is_room_dark(game.location):
                    game.log('info', Texts.LIGHT_ROOM_NOW_DARK)

                was_dialogue_active = game.dialogue_active
                game.record_item_used(item, "show")
                game.dialogue_active = True
                game.dialogue_partner = npc
                if not was_dialogue_active:
                    game.dialogue_system._session_seq += 1
                expected_seq = game.dialogue_system._session_seq
                game.dialogue_system._conversation_history.clear()

                if not was_dialogue_active:
                    game.log(
                        'event',
                        Texts.DIALOGUE_HEADER.format(npc=npc[ATTR_NAME].upper()),
                    )
            except ResolutionError as e:
                game.log('error', str(e))
                return

        if npc is None or reaction_entry is None:
            return

        game.dialogue_system.print_dialogue(npc, reaction_entry)

        with game.lock:
            if (
                not game.dialogue_active
                or game.dialogue_partner is not npc
                or game.dialogue_system._session_seq != expected_seq
                or game.game_over
            ):
                return
            effects = reaction_entry.get('effects', reaction_entry.get('effect'))
            if effects:
                game.effects.process(effects, context_npc=npc)
            game.tick(1)
            if not was_dialogue_active and game.dialogue_active and game.dialogue_partner is npc:
                game.dialogue_system.show_topics(npc)

    @staticmethod
    def show(game: GameState, args: list[str]) -> None:
        npc: NPCData | None = None
        reaction_entry: DialogueOptionData | None = None
        item_name = ""
        was_dialogue_active = False

        with game.lock:
            if game.hidden_in:
                game.log('error', Texts.ERR_HIDDEN)
                return
            if not args:
                game.log('error', Texts.SHOW_MISSING_ARGS)
                return

            item_words, npc_words = InventoryHandler._split_item_and_npc_args(game, args)
            if not item_words:
                game.log('error', Texts.SHOW_MISSING_ARGS)
                return

            try:
                try:
                    item = Resolver.resolve_target(
                        game, item_words, location_filter=FILTER_INVENTORY, verb='show_item'
                    )
                except AmbiguityError as exc:
                    resource_ids = {
                        cand.get("resource_id")
                        for cand in exc.candidates
                        if isinstance(cand.get("resource_id"), str) and cand.get("resource_id")
                    }
                    if len(resource_ids) == 1 and len(exc.candidates) > 1 and all(
                        cand.get("resource_id") in resource_ids for cand in exc.candidates
                    ):
                        item = exc.candidates[0]
                    else:
                        raise
                if not item:
                    return
                item_name = str(item[ATTR_NAME])
                if npc_words:
                    npc = Resolver.find_mentioned_npc(game, npc_words)
                elif game.dialogue_active and game.dialogue_partner is not None:
                    npc = game.dialogue_partner
                if not npc:
                    game.log('error', Texts.SHOW_NPC_NOT_HERE)
                    return
                if not CommonHandler.is_npc_active(npc):
                    game.log('error', Texts.TALK_NPC_INACTIVE.format(npc=npc[ATTR_NAME]))
                    return
                if not npc.get("remote_comms", False) and not is_directly_reachable(game, npc):
                    game.log('error', reach_error(game, npc))
                    return
                if not npc.get("remote_comms", False) and game.is_room_dark(game.location):
                    game.log('error', Texts.SHOW_TOO_DARK)
                    return

                current_state = npc.get('state', 'default')
                if 'states' in npc:
                    dialogue_db = npc['states'].get(current_state, {}).get('dialogue', {})
                else:
                    dialogue_db = npc.get('dialogue', {}).get(current_state, {})

                item_id = item[ATTR_ID]
                for _topic, entry in dialogue_db.items():
                    if not isinstance(entry, dict) or 'show_item' not in entry:
                        continue
                    show_spec = entry['show_item']
                    matches_item = (
                        show_spec == item_id
                        or (isinstance(show_spec, list) and item_id in show_spec)
                    )
                    if not matches_item:
                        continue
                    if 'condition' in entry and not game.events.evaluate_condition(entry['condition']):
                        continue
                    reaction_entry = entry  # type: ignore[assignment]
                    break

                if not reaction_entry:
                    game.log(
                        'character',
                        Texts.SHOW_NO_REACTION.format(npc=npc[ATTR_NAME], item=item_name),
                    )
                    return

                was_dialogue_active = game.dialogue_active
                game.record_item_used(item, "show")
                game.dialogue_active = True
                game.dialogue_partner = npc
                if not was_dialogue_active:
                    game.dialogue_system._session_seq += 1
                    game.dialogue_system._conversation_history.clear()
                    game.log(
                        'event',
                        Texts.DIALOGUE_HEADER.format(npc=npc[ATTR_NAME].upper()),
                    )
                expected_seq = game.dialogue_system._session_seq
            except ResolutionError as e:
                game.log('error', str(e))
                return

        if npc is None or reaction_entry is None:
            return

        game.dialogue_system.print_dialogue(npc, reaction_entry, prompt_context=item_name)

        with game.lock:
            if (
                not game.dialogue_active
                or game.dialogue_partner is not npc
                or game.dialogue_system._session_seq != expected_seq
                or game.game_over
            ):
                return
            effects = reaction_entry.get('effects', reaction_entry.get('effect'))
            if effects:
                game.effects.process(effects, context_npc=npc)
            game.events.update()
            game.trees.update()
            if not was_dialogue_active and game.dialogue_active and game.dialogue_partner is npc:
                game.dialogue_system.show_topics(npc)

    @staticmethod
    def _capture_floating_liquid(
        game: GameState, target: dict[str, Any], container_words: list[str]
    ) -> None:
        if not container_words:
            game.log('error', Texts.TAKE_LIQUID_ZERO_G_HINT.format(item=target[ATTR_NAME]))
            return
        container = Resolver.resolve_target(
            game,
            Resolver.clean_args(container_words),
            location_filter=FILTER_INVENTORY,
            verb='capture_container',
        )
        if not container:
            return
        if (
            not any(container is obj for obj in game.objects.values())
            or container.get('type') != TYPE_CONTAINER
        ):
            game.log(
                'error',
                Texts.LIQUID_CAPTURE_NOT_CONTAINER.format(target=container[ATTR_NAME]),
            )
            return
        if not CommonHandler.is_open_container(container):
            game.log('error', Texts.PUT_CONTAINER_CLOSED.format(target=container[ATTR_NAME]))
            return

        added_weight = CommonHandler.get_total_weight(game, target)
        ancestor: dict[str, Any] | None = container
        visited_ancestors: set[str] = set()
        while ancestor is not None:
            anc_id = ancestor.get(ATTR_ID)
            if not isinstance(anc_id, str) or anc_id in visited_ancestors:
                break
            visited_ancestors.add(anc_id)
            current_load = CommonHandler.get_contained_weight(game, anc_id)
            explicit_cap = ancestor.get('max_weight', ancestor.get('capacity'))
            if explicit_cap is not None:
                max_capacity = float(explicit_cap)
            elif (
                ancestor.get('type') == TYPE_CONTAINER
                and float(ancestor.get(ATTR_WEIGHT, float('inf'))) < float('inf')
            ):
                max_capacity = max(10.0, float(ancestor.get(ATTR_WEIGHT, 1.0)) * 10.0)
            else:
                max_capacity = float('inf')
            if current_load + added_weight > max_capacity:
                game.log(
                    'error',
                    Texts.PUT_TOO_HEAVY_FOR_CONTAINER.format(
                        item=target[ATTR_NAME], target=ancestor[ATTR_NAME]
                    ),
                )
                return
            parent_id = ancestor.get('location')
            if not isinstance(parent_id, str) or parent_id not in game.objects:
                break
            ancestor = game.objects[parent_id]

        old_loc = target.get('location')
        old_scales = CommonHandler.get_scale_ancestors(game, old_loc)
        game.invalidate_container_weight(old_loc)
        game.invalidate_container_weight(container[ATTR_ID])
        target['location'] = container[ATTR_ID]
        target['floating'] = False
        target['level'] = container.get('level', 0)
        game.record_item_found(target, source_location=old_loc)
        game.log(
            'success',
            Texts.LIQUID_CAPTURE_SUCCESS.format(
                item=target[ATTR_NAME], container=container[ATTR_NAME]
            ),
        )
        CommonHandler.log_scale_updates(game, old_scales)
        game.tick(1)

    @staticmethod
    def _find_resource_in_inventory(game: GameState, item_id: str) -> ObjectData | None:
        target = game.objects.get(item_id)
        resource_id = target.get('resource_id', item_id) if target else item_id
        for obj in game.objects.values():
            if (
                obj['location'] == LOC_INVENTORY
                and obj.get('resource_id', obj[ATTR_ID]) == resource_id
                and obj.get('is_resource')
            ):
                return obj
        return None

    @staticmethod
    def _is_takeable(obj: dict[str, Any]) -> bool:
        if obj.get('movable') is False:
            return False
        if obj.get('movable') is True:
            return True
        if obj.get('is_scale'):
            return False
        if obj.get('linked_exit') or obj.get('connects_to'):
            return False
        return obj.get('type') not in {TYPE_FIXTURE, TYPE_SURFACE, TYPE_SCENERY}
