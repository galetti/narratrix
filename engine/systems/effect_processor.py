from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.constants import ATTR_NAME, LOC_INVENTORY, LOC_VOID, STATE_BROKEN, STATE_SABOTAGED
from engine.handlers.common import CommonHandler
from engine.schema import ACTOR_PLAYER, SUPPORTED_EFFECTS, EffectData, NPCData, ObjectData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class EffectProcessingError(ValueError):
    """Raised when content asks the engine to execute an invalid effect."""


class EffectProcessor:
    """Central, strict processor for all state-changing content effects."""

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game

    def process(
        self,
        effects_data: EffectData | list[EffectData] | None,
        context_npc: NPCData | None = None,
    ) -> None:
        if not effects_data:
            return
        effects = effects_data if isinstance(effects_data, list) else [effects_data]
        for effect in effects:
            if self.game.game_over or self.game.pending_chapter_load:
                break
            self._execute_single_effect(effect, context_npc)
            if isinstance(effect, dict) and effect.get("type") == "damage_stability" and self.game.stability <= 0:
                break

    def _execute_single_effect(
        self, effect: EffectData | Any, context_npc: NPCData | None
    ) -> None:
        if not isinstance(effect, dict):
            raise EffectProcessingError(Texts.ERR_EFFECT_NOT_DICT)
        effect_type = effect.get("type")
        if effect_type not in SUPPORTED_EFFECTS:
            raise EffectProcessingError(
                Texts.ERR_EFFECT_UNKNOWN_TYPE.format(effect_type=effect_type)
            )

        if effect_type in {"move_npc", "teleport_npc"}:
            npc_id = effect.get("npc") or (context_npc and context_npc.get("id"))
            room_id = effect.get("room") or effect.get("target")
            npc = self._find_npc(npc_id)
            if not npc or room_id not in self.game.rooms:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NPC_OR_ROOM_INVALID.format(
                        effect_type=effect_type, npc_id=npc_id, room_id=room_id
                    )
                )
            self.game.ai.move_npc(npc["id"], room_id, instant=effect_type == "teleport_npc")
            partner = self.game.dialogue_partner
            if (
                effect_type == "teleport_npc"
                and self.game.dialogue_active
                and partner
                and partner.get("id") == npc["id"]
                and room_id != self.game.location
            ):
                self.game.dialogue_system.end_dialogue(reason=Texts.EFFECT_PARTNER_LEFT)
            return

        if effect_type in {"move_player", "teleport_player"}:
            room_id = effect.get("room") or effect.get("target")
            if not room_id or room_id not in self.game.rooms:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_ROOM_INVALID.format(
                        effect_type=effect_type, room_id=room_id
                    )
                )
            if room_id != self.game.location:
                self.game.previous_location = self.game.location
            self.game.location = room_id
            self.game.elevation = 0
            self.game.hidden_in = None
            self.game.visit_room(room_id)
            if self.game.dialogue_active:
                self.game.dialogue_system.end_dialogue(reason=Texts.EFFECT_LEFT_LOCATION)
            room = self.game.rooms[room_id]
            self.game.log("location", room.get(ATTR_NAME, room_id))
            self.game.log("story", self.game.render_room_desc(room_id))
            return

        if effect_type in {"set_state", "set_npc_state"}:
            npc_id = effect.get("npc") or (context_npc and context_npc.get("id"))
            target = self._find_npc(npc_id)
            if not target:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NPC_STATE_MISSING.format(npc_id=npc_id)
                )
            self.game.set_npc_state(target, effect.get("value"))
            if target.get("location") == self.game.location:
                self.game.log("info", Texts.EFFECT_NPC_CHANGED.format(name=target["name"]))
            return

        if effect_type == "learn":
            fact = effect.get("fact") or effect.get("value")
            if not fact:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NEED_FACT.format(effect_type="learn")
                )
            was_new = self.game.add_knowledge(fact)
            show_knowledge = bool(
                self.game.config.get(
                    "show_knowledge_notifications",
                    self.game.config.get("settings", {}).get("show_knowledge_notifications", False),
                )
            )
            if was_new and show_knowledge and not fact.startswith("task_"):
                self.game.log("success", Texts.EFFECT_KNOWLEDGE_GAINED.format(fact=fact))
            return

        if effect_type == "forget":
            fact = effect.get("fact") or effect.get("value")
            if not fact:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NEED_FACT.format(effect_type="forget")
                )
            self.game.remove_knowledge(fact)
            return

        if effect_type == "update_room":
            room_id = effect.get("room") or effect.get("target")
            if not isinstance(room_id, str) or room_id not in self.game.rooms:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_ROOM_MISSING.format(
                        room_id=room_id, effect_type="update_room"
                    )
                )
            updates = effect.get("updates")
            if not isinstance(updates, dict):
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NEED_UPDATES_DICT.format(effect_type="update_room")
                )
            safe_updates = {k: v for k, v in updates.items() if k != "id"}
            self.game.rooms[room_id].update(safe_updates)  # type: ignore[typeddict-item]
            return

        if effect_type == "set_room_state":
            raw_room = effect.get("room") or effect.get("target")
            room_id = raw_room if isinstance(raw_room, str) and raw_room else self.game.location
            if room_id not in self.game.rooms:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_ROOM_MISSING.format(
                        room_id=room_id, effect_type="set_room_state"
                    )
                )
            state_val = effect.get("value", effect.get("state"))
            if not isinstance(state_val, str) or not state_val:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NEED_NONEMPTY_VALUE.format(
                        effect_type="set_room_state"
                    )
                )
            self.game.rooms[room_id]["state"] = state_val
            return

        if effect_type == "set_weather":
            weather_val = effect.get("value", effect.get("weather"))
            if not isinstance(weather_val, str) or not weather_val:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NEED_NONEMPTY_VALUE.format(effect_type="set_weather")
                )
            self.game.weather = weather_val
            return

        if effect_type == "set_room_dark":
            raw_val = effect.get("value")
            if not isinstance(raw_val, bool):
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NEED_BOOL_VALUE.format(effect_type="set_room_dark")
                )
            raw_room = effect.get("room") or effect.get("target")
            if raw_room == "all":
                for room_data in self.game.rooms.values():
                    room_data["dark"] = raw_val
                return
            room_id = raw_room if isinstance(raw_room, str) and raw_room else self.game.location
            if room_id not in self.game.rooms:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_ROOM_MISSING.format(
                        room_id=room_id, effect_type="set_room_dark"
                    )
                )
            self.game.rooms[room_id]["dark"] = raw_val
            return

        if effect_type == "set_light":
            target_id = effect.get("target") or effect.get("item") or effect.get("id")
            target_obj = self._find_object(target_id)
            if not target_obj:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_OBJ_MISSING.format(
                        obj_id=target_id, effect_type="set_light"
                    )
                )
            light_val = effect.get("value") if "value" in effect else effect.get("lit")
            if not isinstance(light_val, bool):
                raise EffectProcessingError(Texts.ERR_EFFECT_SET_LIGHT_BOOL)
            if "fuel" in effect:
                fuel_val = effect.get("fuel")
                if (
                    not isinstance(fuel_val, (int, float))
                    or isinstance(fuel_val, bool)
                    or float(fuel_val) < 0.0
                ):
                    raise EffectProcessingError(Texts.ERR_EFFECT_SET_LIGHT_FUEL)
                max_fuel = target_obj.get("max_fuel")
                if (
                    isinstance(max_fuel, (int, float))
                    and not isinstance(max_fuel, bool)
                    and float(max_fuel) >= 0.0
                ):
                    fuel_val = min(float(fuel_val), float(max_fuel))
                target_obj["fuel"] = fuel_val
            if light_val and (
                target_obj.get("state") in {STATE_BROKEN, STATE_SABOTAGED}
                or (
                    target_obj.get("fuel") is not None
                    and float(target_obj.get("fuel", 0)) <= 0.0
                )
            ):
                target_obj["lit"] = False
            else:
                target_obj["lit"] = light_val
            return

        if effect_type in {"spawn_item", "receive_item"}:
            item_id = effect.get("item") or effect.get("item_id")
            obj = self._find_object(item_id)
            if not obj:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_ITEM_MISSING.format(item_id=item_id)
                )
            prev_loc = obj.get("location")
            location = effect.get("location", LOC_INVENTORY)
            valid_npc_ids = {
                n.get("id") for n in self.game.npcs if isinstance(n.get("id"), str)
            }
            if not isinstance(location, str) or (
                location not in {LOC_INVENTORY, LOC_VOID}
                and location not in self.game.rooms
                and location not in self.game.objects
                and location not in valid_npc_ids
            ):
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_SPAWN_LOCATION_INVALID.format(
                        effect_type=effect_type, location=location
                    )
                )
            obj["location"] = location
            if prev_loc != location and isinstance(prev_loc, str):
                self.game.invalidate_container_weight(prev_loc)
            if location in self.game.objects:
                self.game.invalidate_container_weight(location)
            if location == LOC_INVENTORY or CommonHandler.is_held_by_player(self.game, obj):
                src_loc = (
                    prev_loc
                    if isinstance(prev_loc, str)
                    and (prev_loc in self.game.rooms or prev_loc in self.game.objects)
                    else self.game.location
                )
                self.game.record_item_found(obj, source_location=src_loc)
            if location == LOC_INVENTORY and prev_loc != LOC_INVENTORY:
                self.game.log("success", Texts.EFFECT_ITEM_RECEIVED.format(name=obj["name"]))
            return

        if effect_type == "update_object":
            target_id = effect.get("target")
            target_obj = self._find_object(target_id)
            target_npc = None if target_obj else self._find_npc(target_id)
            if not target_obj and not target_npc:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_TARGET_MISSING.format(target_id=target_id)
                )
            updates = effect.get("updates")
            if not isinstance(updates, dict):
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_NEED_UPDATES_DICT.format(effect_type="update_object")
                )
            safe_updates = {k: v for k, v in updates.items() if k != "id"}
            if target_npc is not None:
                if "state" in safe_updates:
                    new_state = safe_updates.pop("state")
                    self.game.set_npc_state(target_npc, new_state)
                target_npc.update(safe_updates)  # type: ignore[typeddict-item]
                partner = self.game.dialogue_partner
                if self.game.dialogue_active and partner is target_npc:
                    if (
                        target_npc.get("location") != self.game.location
                        or target_npc.get("alive") is False
                        or target_npc.get("incapacitated") is True
                    ):
                        self.game.dialogue_system.end_dialogue(reason=Texts.EFFECT_PARTNER_LEFT)
            elif target_obj is not None:
                target_obj.update(safe_updates)  # type: ignore[typeddict-item]
            return

        if effect_type == "damage_stability":
            raw_amount = effect.get("value", 0)
            if not isinstance(raw_amount, (int, float)) or isinstance(raw_amount, bool):
                raise EffectProcessingError(Texts.ERR_EFFECT_DAMAGE_STABILITY_NUM)
            amount = float(raw_amount)
            if amount > 0 and hasattr(self.game, "passive_effects"):
                amount *= self.game.passive_effects.get_stability_damage_multiplier()
            self.game.stability -= amount
            if amount > 0:
                show_stab = bool(self.game.config.get("settings", {}).get("show_stability", True))
                template = Texts.EFFECT_STABILITY_DROP if show_stab else Texts.EFFECT_CONDITION_DROP
                self.game.log("alarm", template.format(amount=amount))
            return

        if effect_type == "advance_time":
            raw_val = effect.get("value", effect.get("minutes"))
            if not isinstance(raw_val, int) or isinstance(raw_val, bool) or raw_val <= 0:
                raise EffectProcessingError(Texts.ERR_EFFECT_ADVANCE_TIME_VALUE)
            self.game.time += raw_val
            return

        if effect_type == "set_gravity":
            raw_value = effect.get("value")
            if (
                not isinstance(raw_value, (int, float))
                or isinstance(raw_value, bool)
                or float(raw_value) < 0.0
            ):
                raise EffectProcessingError(Texts.ERR_EFFECT_SET_GRAVITY_NUM)
            new_gravity = float(raw_value)
            target_room = effect.get("room")
            if target_room == "all":
                for rid, room_data in self.game.rooms.items():
                    old_gravity = self.game.get_room_gravity(rid)
                    room_data["gravity"] = new_gravity
                    CommonHandler.handle_gravity_change(self.game, rid, old_gravity, new_gravity)
                return
            room_id = (
                target_room
                if isinstance(target_room, str) and target_room
                else self.game.location
            )
            if room_id not in self.game.rooms:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_ROOM_MISSING.format(
                        room_id=room_id, effect_type="set_gravity"
                    )
                )
            old_gravity = self.game.get_room_gravity(room_id)
            self.game.rooms[room_id]["gravity"] = new_gravity
            CommonHandler.handle_gravity_change(self.game, room_id, old_gravity, new_gravity)
            return

        if effect_type == "game_over":
            reason = self.game.render_text(
                str(effect.get("reason", Texts.GAME_OVER_DEFAULT)),
                context_npc=context_npc,
            )
            self.game.log("alarm", reason)
            self.game.game_over = True
            if self.game.dialogue_active:
                self.game.dialogue_system.end_dialogue()
            return

        if effect_type == "trigger_event":
            event_id = effect.get("id")
            if not event_id or not self.game.events.trigger_event_by_id(event_id):
                # A one-shot event that already ran is a valid no-op.
                if not event_id or not self.game.events.has_event(event_id):
                    raise EffectProcessingError(
                        Texts.ERR_EFFECT_EVENT_MISSING.format(event_id=event_id)
                    )
            return

        if effect_type == "message":
            message = effect.get("message") or effect.get("text")
            if not message:
                raise EffectProcessingError(Texts.ERR_EFFECT_MESSAGE_NEED_TEXT)
            self.game.log(
                effect.get("log_type", "info"),
                self.game.render_text(str(message), context_npc=context_npc),
            )
            return

        if effect_type == "quest_start":
            quest_id = effect.get("id") or effect.get("quest")
            if quest_id:
                self.game.quests.start_quest(quest_id)
            return

        if effect_type == "quest_update":
            payload = effect.get("quest_update", effect)
            quest_id = payload.get("id") or payload.get("quest")
            if "stage" not in payload or not quest_id:
                raise EffectProcessingError(Texts.ERR_EFFECT_QUEST_UPDATE_NEED_STAGE)
            self.game.quests.update_quest(quest_id, payload["stage"])
            return

        if effect_type == "quest_complete":
            quest_id = effect.get("id") or effect.get("quest")
            if quest_id:
                self.game.quests.complete_quest(
                    quest_id, outcome=effect.get("outcome")
                )
            return

        if effect_type == "quest_fail":
            quest_id = effect.get("id") or effect.get("quest")
            if quest_id:
                self.game.quests.fail_quest(
                    quest_id, outcome=effect.get("outcome")
                )
            return

        if effect_type == "tree_start":
            tree_id = effect.get("tree") or effect.get("id")
            if tree_id:
                self.game.trees.start_tree(tree_id)
            return

        if effect_type == "tree_cancel":
            tree_id = effect.get("tree") or effect.get("id")
            if tree_id:
                self.game.trees.cancel_tree(tree_id)
            return

        if effect_type == "tree_jump":
            tree_id = effect.get("tree") or effect.get("id")
            node_id = effect.get("node") or effect.get("target")
            if not tree_id or not node_id:
                raise EffectProcessingError(Texts.ERR_EFFECT_TREE_JUMP_NEED_ARGS)
            self.game.trees.jump_to_node(tree_id, node_id)
            return

        if effect_type == "load_chapter":
            target = effect.get("chapter") or effect.get("target")
            if not target:
                raise EffectProcessingError(Texts.ERR_EFFECT_LOAD_CHAPTER_NEED_TARGET)
            self.game.pending_chapter_load = target
            if self.game.dialogue_active:
                self.game.dialogue_system.end_dialogue()
            return

        if effect_type == "modify_rel":
            src = (
                effect.get("source")
                or effect.get("npc")
                or (context_npc.get("id") if context_npc else None)
            )
            tgt = effect.get("target") or ACTOR_PLAYER
            if not isinstance(src, str) or not src or not isinstance(tgt, str) or not tgt:
                raise EffectProcessingError(Texts.ERR_EFFECT_MODIFY_REL_ACTORS)
            if src == tgt:
                raise EffectProcessingError(Texts.ERR_EFFECT_MODIFY_REL_SAME_ACTOR)
            self.game.relationships.modify(
                src,
                tgt,
                trust_delta=float(effect.get("trust_delta") or 0.0),
                trust_set=(
                    float(effect["trust_set"])
                    if "trust_set" in effect and effect.get("trust_set") is not None
                    else None
                ),
                suspicion_delta=float(effect.get("suspicion_delta") or 0.0),
                suspicion_set=(
                    float(effect["suspicion_set"])
                    if "suspicion_set" in effect and effect.get("suspicion_set") is not None
                    else None
                ),
                attitude=(
                    str(effect["attitude"])
                    if "attitude" in effect and effect.get("attitude") is not None
                    else None
                ),
                add_tags=list(effect.get("add_tags") or []) or None,
                remove_tags=list(effect.get("remove_tags") or []) or None,
                symmetric=bool(effect.get("symmetric", False)),
            )
            return

        if effect_type in {"clock_tick", "clock_set", "clock_start", "clock_stop"}:
            clock_id = effect.get("clock") or effect.get("id")
            if not isinstance(clock_id, str) or clock_id not in self.game.clocks.definitions:
                raise EffectProcessingError(
                    Texts.ERR_EFFECT_CLOCK_MISSING.format(
                        effect_type=effect_type, clock_id=clock_id
                    )
                )
            if effect_type == "clock_tick":
                raw_delta = effect.get("delta", 1)
                if isinstance(raw_delta, bool):
                    raise EffectProcessingError(
                        Texts.ERR_EFFECT_CLOCK_NEED_INT.format(
                            effect_type="clock_tick", field="delta"
                        )
                    )
                try:
                    delta = int(raw_delta)
                except (TypeError, ValueError) as exc:
                    raise EffectProcessingError(
                        Texts.ERR_EFFECT_CLOCK_NEED_INT.format(
                            effect_type="clock_tick", field="delta"
                        )
                    ) from exc
                activate = bool(effect.get("activate", False))
                self.game.clocks.tick(clock_id, delta=delta, activate=activate)
            elif effect_type == "clock_set":
                raw_val = effect.get("value", 0)
                if isinstance(raw_val, bool):
                    raise EffectProcessingError(
                        Texts.ERR_EFFECT_CLOCK_NEED_INT.format(
                            effect_type="clock_set", field="value"
                        )
                    )
                try:
                    val = int(raw_val)
                except (TypeError, ValueError) as exc:
                    raise EffectProcessingError(
                        Texts.ERR_EFFECT_CLOCK_NEED_INT.format(
                            effect_type="clock_set", field="value"
                        )
                    ) from exc
                active_opt = (
                    bool(effect["active"])
                    if "active" in effect and effect.get("active") is not None
                    else None
                )
                reset_thr = bool(effect.get("reset_thresholds", False))
                self.game.clocks.set_value(
                    clock_id,
                    val,
                    active=active_opt,
                    reset_thresholds=reset_thr,
                )
            elif effect_type == "clock_start":
                self.game.clocks.set_active(clock_id, True)
            elif effect_type == "clock_stop":
                self.game.clocks.set_active(clock_id, False)
            return

    def _find_object(self, identifier: str | None) -> ObjectData | None:
        if not identifier:
            return None
        if identifier in self.game.objects:
            return self.game.objects[identifier]
        return next(
            (obj for obj in self.game.objects.values() if obj.get("id") == identifier),
            None,
        )

    def _find_npc(self, identifier: str | None) -> NPCData | None:
        if not identifier:
            return None
        return next(
            (
                npc
                for npc in self.game.npcs
                if npc.get("id") == identifier or npc.get("name") == identifier
            ),
            None,
        )
