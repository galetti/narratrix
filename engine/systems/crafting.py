from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from engine.access import _root_entity_and_location, is_directly_reachable, reach_error
from engine.constants import (
    ATTR_NAME,
    FILTER_RECURSIVE,
    LOC_INVENTORY,
    LOC_VOID,
    STATE_BROKEN,
    STATE_SABOTAGED,
)
from engine.resolver import AmbiguityError, ResolutionError, Resolver
from engine.schema import EntityData, ObjectData, RecipeData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


@dataclass(frozen=True)
class CraftResult:
    success: bool
    message: str
    code: str = "ok"

    def __str__(self) -> str:
        return self.message


class CraftingSystem:
    def __init__(self, game: GameState) -> None:
        self.game: GameState = game

    @staticmethod
    def _identifiers(entity: EntityData) -> set[str]:
        return {
            value
            for value in (entity.get("id"), entity.get("resource_id"))
            if isinstance(value, str) and value
        }

    def _check_observed_entities(
        self, entities: Sequence[EntityData], verb: str
    ) -> bool:
        from engine.handlers.common import CommonHandler

        for entity in entities:
            entity_id = entity.get("id")
            if isinstance(entity_id, str) and self.game.objects.get(entity_id) is entity:
                if not CommonHandler.check_observed_action(self.game, entity, verb):
                    return False
        return True

    def perform_combine(
        self,
        item1_name: str,
        item2_name: str,
        verb: str = "use",
        *,
        log_success_before_effects: bool = False,
    ) -> CraftResult:
        item1, err1 = self._resolve_combine_entity(item1_name)
        if err1:
            return CraftResult(False, err1, "not_found")
        item2, err2 = self._resolve_combine_entity(item2_name)
        if err2:
            return CraftResult(False, err2, "not_found")
        if not item1 or not item2:
            return CraftResult(False, Texts.CRAFT_NOT_FOUND, "not_found")

        for entity in (item1, item2):
            if not is_directly_reachable(self.game, entity):
                return CraftResult(False, reach_error(self.game, entity), "not_reachable")

        possible = [
            recipe
            for recipe in self.game.combinations
            if recipe.get("verb", "use") == verb
            and self._matches_interaction(recipe, (item1, item2))
        ]
        if not possible:
            return CraftResult(False, Texts.CRAFT_NO_RECIPE, "no_recipe")
        if not self._check_observed_entities((item1, item2), verb):
            return CraftResult(False, "", "blocked")

        failures: list[CraftResult] = []
        for recipe in possible:
            result = self._try_craft(
                recipe,
                (item1, item2),
                log_success_before_effects=log_success_before_effects,
            )
            if result.success:
                return result
            failures.append(result)
        return failures[0] if failures else CraftResult(False, Texts.CRAFT_FAILED, "failed")

    def perform_between(
        self,
        first: EntityData,
        second: EntityData,
        verb: str = "use",
    ) -> CraftResult:
        """Führt ein Rezept zwischen zwei bereits aufgelösten Entitäten aus."""
        for entity in (first, second):
            if not is_directly_reachable(self.game, entity):
                return CraftResult(False, reach_error(self.game, entity), "not_reachable")
        possible = [
            recipe
            for recipe in self.game.combinations
            if recipe.get("verb", "use") == verb
            and self._matches_interaction(recipe, (first, second))
        ]
        if not possible:
            return CraftResult(False, Texts.CRAFT_NO_RECIPE, "no_recipe")
        if not self._check_observed_entities((first, second), verb):
            return CraftResult(False, "", "blocked")
        failures: list[CraftResult] = []
        for recipe in possible:
            result = self._try_craft(recipe, (first, second))
            if result.success:
                return result
            failures.append(result)
        return failures[0] if failures else CraftResult(False, Texts.CRAFT_FAILED, "failed")

    def perform_recipe(
        self,
        recipe_id: str,
        context_npc: EntityData | None = None,
        *,
        log_success_before_effects: bool = False,
    ) -> CraftResult:
        """Führt ein Rezept anhand seiner deklarativen ID aus (z. B. Dialog-Transaktion)."""
        recipe = next(
            (
                entry
                for entry in self.game.combinations
                if entry.get("id") == recipe_id
            ),
            None,
        )
        if recipe is None:
            return CraftResult(False, Texts.CRAFT_NO_RECIPE, "no_recipe")
        interacting: list[EntityData] = [context_npc] if context_npc is not None else []
        return self._try_craft(
            recipe,
            interacting,
            log_success_before_effects=log_success_before_effects,
        )

    def _matches_interaction(
        self, recipe: RecipeData, entities: Sequence[EntityData]
    ) -> bool:
        requested = set(recipe.get("items", []))
        identifiers = [self._identifiers(entity) for entity in entities]
        if requested:
            return (
                all(any(item_id in values for values in identifiers) for item_id in requested)
                and all(bool(values & requested) for values in identifiers)
            )

        station = recipe.get("station")
        ingredients = set(recipe.get("ingredients", {}))
        tools = set(recipe.get("tools", []))
        relevant = ingredients | tools | ({station} if station else set())
        return bool(relevant) and all(bool(values & relevant) for values in identifiers)

    def _try_craft(
        self,
        recipe: RecipeData,
        interacting_items: Sequence[EntityData],
        *,
        log_success_before_effects: bool = False,
    ) -> CraftResult:
        if "condition" in recipe and not self.game.events.evaluate_condition(
            recipe["condition"]
        ):
            return CraftResult(
                False,
                recipe.get("refusal") or Texts.CRAFT_CONDITION_FAILED,
                "condition",
            )

        station_id = recipe.get("station")
        if station_id:
            station = self._find_entity_by_identifier(station_id)
            if not station or not is_directly_reachable(self.game, station):
                return CraftResult(
                    False,
                    Texts.CRAFT_STATION_UNREACHABLE.format(station=station_id),
                    "station",
                )
            if (
                station.get("location") == self.game.location
                and self.game.is_room_dark(self.game.location)
                and not self.game.connections.is_object_visible_in_dark(
                    station, self.game.location
                )
            ):
                return CraftResult(False, Texts.ACTION_TOO_DARK, "station")

        blueprint = recipe.get("blueprint")
        if blueprint and blueprint not in self.game.knowledge:
            return CraftResult(False, Texts.CRAFT_MISSING_BLUEPRINT, "blueprint")

        for tool_id in recipe.get("tools", []):
            tool_candidates = self._inventory_entities(tool_id)
            working_tool = next(
                (
                    candidate
                    for candidate in tool_candidates
                    if candidate.get("state") not in {STATE_BROKEN, STATE_SABOTAGED}
                ),
                None,
            )
            if not working_tool:
                if tool_candidates:
                    return CraftResult(
                        False,
                        Texts.TOOL_BROKEN_ERROR.format(tool=tool_candidates[0][ATTR_NAME]),
                        "tool",
                    )
                return CraftResult(
                    False,
                    Texts.CRAFT_MISSING_TOOL.format(tool=tool_id),
                    "tool",
                )

        result_id = recipe.get("result") or recipe.get("spawn_item")
        result_obj: ObjectData | None = None
        if result_id:
            result_obj = self.game.objects.get(result_id)
            if not result_obj:
                raise ValueError(
                    Texts.ERR_CRAFT_RESULT_MISSING.format(result_id=result_id)
                )
            if result_obj.get("location") != LOC_VOID:
                return CraftResult(
                    False,
                    Texts.CRAFT_RESULT_EXISTS.format(name=result_obj[ATTR_NAME]),
                    "result_exists",
                )

        ingredient_plan: dict[str, tuple[int, list[ObjectData]]] = {}
        remaining_by_obj: dict[str, int] = {}
        missing: list[str] = []
        for ingredient_id, required_count in recipe.get("ingredients", {}).items():
            stacks = [
                entity
                for entity in self._inventory_entities(ingredient_id)
                if not any(
                    child.get("location") == entity.get("id")
                    for child in self.game.objects.values()
                )
            ]
            available = 0
            for entity in stacks:
                obj_id = entity["id"]
                if obj_id not in remaining_by_obj:
                    remaining_by_obj[obj_id] = (
                        int(entity.get("count", 1)) if entity.get("is_resource") else 1
                    )
                available += remaining_by_obj[obj_id]
            if available < required_count:
                missing.append(f"{required_count}x {ingredient_id}")
            else:
                to_reserve = required_count
                for entity in stacks:
                    obj_id = entity["id"]
                    take_amt = min(to_reserve, remaining_by_obj[obj_id])
                    remaining_by_obj[obj_id] -= take_amt
                    to_reserve -= take_amt
                    if to_reserve == 0:
                        break
            ingredient_plan[ingredient_id] = (required_count, stacks)
        if missing:
            return CraftResult(
                False,
                recipe.get("refusal")
                or Texts.CRAFT_MISSING_INGREDIENTS.format(missing=", ".join(missing)),
                "ingredients",
            )

        # Validation is complete; all following mutations form one atomic action.
        touched_stacks: list[ObjectData] = []
        touched_snapshots: list[tuple[ObjectData, Any, Any]] = []
        old_result_loc = result_obj.get("location") if result_obj else None
        for _, (required_count, stacks) in ingredient_plan.items():
            remaining = required_count
            for entity in stacks:
                if remaining <= 0:
                    break
                if entity.get("location") == LOC_VOID:
                    continue
                available = int(entity.get("count", 1)) if entity.get("is_resource") else 1
                if available <= 0:
                    continue
                consumed = min(remaining, available)
                remaining -= consumed
                old_loc = entity.get("location")
                touched_stacks.append(entity)
                touched_snapshots.append(
                    (
                        entity,
                        old_loc,
                        entity.get("count") if "count" in entity else None,
                    )
                )
                if entity.get("is_resource") and consumed < available:
                    entity["count"] = available - consumed
                else:
                    if entity.get("is_resource"):
                        entity["count"] = 0
                    entity["location"] = LOC_VOID
                self.game.invalidate_container_weight(old_loc)

        object_values = set(id(obj) for obj in self.game.objects.values())
        for entity in interacting_items:
            if id(entity) in object_values:
                self.game.record_item_used(entity, "craft")
        for stack in touched_stacks:
            self.game.record_item_used(stack, "craft")
        for tool_id in recipe.get("tools", []):
            tool_obj = next(
                (
                    cand
                    for cand in self._inventory_entities(tool_id)
                    if cand.get("state") not in {STATE_BROKEN, STATE_SABOTAGED}
                ),
                None,
            )
            if tool_obj is not None:
                self.game.record_item_used(tool_obj, "craft")

        result_name = None
        if result_id and result_obj:
            result_obj["location"] = LOC_INVENTORY
            self.game.record_item_found(result_obj, source_location=self.game.location)
            result_name = result_obj[ATTR_NAME]

        effects = recipe.get("effects", recipe.get("effect"))
        pre_effect_log_idx = len(self.game.logs)
        if effects:
            effect_list = effects if isinstance(effects, list) else [effects]
            tamper_targets: list[ObjectData] = []
            for eff in effect_list:
                if not isinstance(eff, dict) or eff.get("type") != "update_object":
                    continue
                updates = eff.get("updates")
                target_id = eff.get("target")
                if (
                    isinstance(updates, dict)
                    and isinstance(target_id, str)
                    and any(k in updates for k in self.game._TAMPER_FIELDS)
                    and target_id in self.game.objects
                ):
                    target_obj = self.game.objects[target_id]
                    self.game.record_player_tamper(target_obj)
                    tamper_targets.append(target_obj)
            context_npc = next(
                (entity for entity in interacting_items if entity in self.game.npcs),
                None,
            )
            try:
                self.game.effects.process(effects, context_npc)  # type: ignore[arg-type]
            except Exception:
                for stack, orig_loc, orig_count in touched_snapshots:
                    stack["location"] = orig_loc
                    if orig_count is not None:
                        stack["count"] = orig_count
                    self.game.invalidate_container_weight(orig_loc)
                if result_id and result_obj and old_result_loc is not None:
                    result_obj["location"] = old_result_loc
                raise
            for target_obj in tamper_targets:
                self.game.prune_restored_tamper(target_obj)

        message = recipe.get("message")
        if not message and result_name:
            message = Texts.CRAFT_SUCCESS_DEFAULT.format(name=result_name)
        final_message = message or Texts.CRAFT_ACTION_DONE
        if log_success_before_effects and not self.game.silent:
            with self.game.lock:
                self.game.logs.insert(
                    pre_effect_log_idx,
                    {"type": "success", "text": str(final_message), "turn": self.game.time},
                )
        return CraftResult(True, final_message)

    def _inventory_entities(self, identifier: str) -> list[ObjectData]:
        results: list[ObjectData] = []
        for entity in self.game.objects.values():
            if identifier not in self._identifiers(entity):
                continue
            _, root_loc, blocked = _root_entity_and_location(self.game, entity)
            if root_loc == LOC_INVENTORY and not blocked:
                results.append(entity)
        return results

    def _find_entity_by_identifier(self, identifier: str) -> dict[str, Any] | None:
        for entity in list(self.game.objects.values()) + list(self.game.npcs):
            if identifier in self._identifiers(entity):
                return entity  # type: ignore[return-value]
        return None

    def _resolve_combine_entity(
        self, name: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        raw_words = name.split()
        words = Resolver.clean_args(raw_words) or raw_words
        if not words:
            return None, None
        try:
            return (
                Resolver.resolve_target(
                    self.game, words, location_filter=FILTER_RECURSIVE, verb="craft"
                ),
                None,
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
                for cand in exc.candidates:
                    _, root_loc, blocked = _root_entity_and_location(self.game, cand)
                    if root_loc == LOC_INVENTORY and not blocked:
                        return cand, None
                return exc.candidates[0], None
            raise
        except ResolutionError as exc:
            msg = str(exc)
            if msg == Texts.ACTION_TOO_DARK:
                return None, msg
            return None, None
