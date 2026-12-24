from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.constants import ATTR_NAME, LOC_INVENTORY
from engine.handlers.common import CommonHandler
from engine.schema import SUPPORTED_EFFECTS, EffectData, NPCData, ObjectData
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

    def _execute_single_effect(
        self, effect: EffectData | Any, context_npc: NPCData | None
    ) -> None:
        if not isinstance(effect, dict):
            raise EffectProcessingError("Effekt muss ein Dict sein.")
        effect_type = effect.get("type")
        if effect_type not in SUPPORTED_EFFECTS:
            raise EffectProcessingError(f"Unbekannter Effekttyp '{effect_type}'.")

        if effect_type in {"move_npc", "teleport_npc"}:
            npc_id = effect.get("npc") or (context_npc and context_npc.get("id"))
            room_id = effect.get("room") or effect.get("target")
            if not npc_id or room_id not in self.game.rooms:
                raise EffectProcessingError(
                    f"{effect_type}: NPC '{npc_id}' oder Raum '{room_id}' ungültig."
                )
            self.game.ai.move_npc(npc_id, room_id, instant=effect_type == "teleport_npc")
            partner = self.game.dialogue_partner
            if (
                self.game.dialogue_active
                and partner
                and partner.get("id") == npc_id
                and room_id != self.game.location
            ):
                self.game.dialogue_system.end_dialogue(reason=Texts.EFFECT_PARTNER_LEFT)
            return

        if effect_type in {"move_player", "teleport_player"}:
            room_id = effect.get("room") or effect.get("target")
            if not room_id or room_id not in self.game.rooms:
                raise EffectProcessingError(
                    f"{effect_type}: Raum '{room_id}' ungültig."
                )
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
                raise EffectProcessingError(f"NPC '{npc_id}' für Zustandswechsel fehlt.")
            self.game.set_npc_state(target, effect.get("value"))
            if target.get("location") == self.game.location:
                self.game.log("info", Texts.EFFECT_NPC_CHANGED.format(name=target["name"]))
            return

        if effect_type == "learn":
            fact = effect.get("fact") or effect.get("value")
            if not fact:
                raise EffectProcessingError("learn benötigt 'fact'.")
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
                raise EffectProcessingError("forget benötigt 'fact'.")
            self.game.remove_knowledge(fact)
            return

        if effect_type == "update_room":
            room_id = effect.get("room") or effect.get("target")
            if not isinstance(room_id, str) or room_id not in self.game.rooms:
                raise EffectProcessingError(f"Raum '{room_id}' für update_room fehlt.")
            updates = effect.get("updates")
            if not isinstance(updates, dict):
                raise EffectProcessingError("update_room benötigt ein 'updates'-Dict.")
            safe_updates = {k: v for k, v in updates.items() if k != "id"}
            self.game.rooms[room_id].update(safe_updates)  # type: ignore[typeddict-item]
            return

        if effect_type == "set_room_state":
            raw_room = effect.get("room") or effect.get("target")
            room_id = raw_room if isinstance(raw_room, str) and raw_room else self.game.location
            if room_id not in self.game.rooms:
                raise EffectProcessingError(f"Raum '{room_id}' für set_room_state fehlt.")
            state_val = effect.get("value", effect.get("state"))
            if not isinstance(state_val, str) or not state_val:
                raise EffectProcessingError("set_room_state benötigt nicht-leeres 'value'.")
            self.game.rooms[room_id]["state"] = state_val
            return

        if effect_type == "set_weather":
            weather_val = effect.get("value", effect.get("weather"))
            if not isinstance(weather_val, str) or not weather_val:
                raise EffectProcessingError("set_weather benötigt nicht-leeres 'value'.")
            self.game.weather = weather_val
            return

        if effect_type in {"spawn_item", "receive_item"}:
            item_id = effect.get("item") or effect.get("item_id")
            obj = self._find_object(item_id)
            if not obj:
                raise EffectProcessingError(f"Item '{item_id}' nicht gefunden.")
            location = effect.get("location", LOC_INVENTORY)
            obj["location"] = location
            if location == LOC_INVENTORY:
                self.game.log("success", Texts.EFFECT_ITEM_RECEIVED.format(name=obj["name"]))
            return

        if effect_type == "update_object":
            target_id = effect.get("target")
            target_obj = self._find_object(target_id)
            target_npc = None if target_obj else self._find_npc(target_id)
            if not target_obj and not target_npc:
                raise EffectProcessingError(f"Objekt/NPC '{target_id}' für Update fehlt.")
            updates = effect.get("updates")
            if not isinstance(updates, dict):
                raise EffectProcessingError("update_object benötigt ein 'updates'-Dict.")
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
            amount = float(effect.get("value", 0))
            self.game.stability -= amount
            if amount > 0:
                show_stab = bool(self.game.config.get("settings", {}).get("show_stability", True))
                template = Texts.EFFECT_STABILITY_DROP if show_stab else Texts.EFFECT_CONDITION_DROP
                self.game.log("alarm", template.format(amount=amount))
            return

        if effect_type == "set_gravity":
            raw_value = effect.get("value")
            if (
                not isinstance(raw_value, (int, float))
                or isinstance(raw_value, bool)
                or float(raw_value) < 0.0
            ):
                raise EffectProcessingError("set_gravity benötigt einen numerischen Wert >= 0.")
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
                raise EffectProcessingError(f"Raum '{room_id}' für set_gravity fehlt.")
            old_gravity = self.game.get_room_gravity(room_id)
            self.game.rooms[room_id]["gravity"] = new_gravity
            CommonHandler.handle_gravity_change(self.game, room_id, old_gravity, new_gravity)
            return

        if effect_type == "game_over":
            reason = effect.get("reason", Texts.GAME_OVER_DEFAULT)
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
                    raise EffectProcessingError(f"Event '{event_id}' nicht gefunden.")
            return

        if effect_type == "message":
            message = effect.get("message") or effect.get("text")
            if not message:
                raise EffectProcessingError("message benötigt Text.")
            self.game.log(effect.get("log_type", "info"), message)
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
                raise EffectProcessingError("quest_update benötigt 'stage'.")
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
                raise EffectProcessingError("tree_jump benötigt 'tree' und 'node'.")
            self.game.trees.jump_to_node(tree_id, node_id)
            return

        if effect_type == "load_chapter":
            target = effect.get("chapter") or effect.get("target")
            if not target:
                raise EffectProcessingError("load_chapter benötigt ein Ziel.")
            self.game.pending_chapter_load = target
            if self.game.dialogue_active:
                self.game.dialogue_system.end_dialogue()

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
