# engine/handlers/common.py
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.access import _root_entity_and_location
from engine.constants import (
    ATTR_ID,
    ATTR_MATTER,
    ATTR_NAME,
    ATTR_WEIGHT,
    LOC_INVENTORY,
    LOC_VOID,
    MATTER_LIQUID,
    STATE_BROKEN,
    STATE_SABOTAGED,
    TYPE_CONTAINER,
    TYPE_SURFACE,
)
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState


class CommonHandler:
    """
    Hilfsfunktionen, die von verschiedenen Handlern (Exploration, Inventory, etc.)
    genutzt werden, um Code-Duplizierung zu vermeiden.
    """

    @staticmethod
    def is_container_open(obj: dict[str, Any]) -> bool:
        """Einheitlicher Default für offene Behälter (True, wenn is_open fehlt)."""
        if obj.get("type") == TYPE_SURFACE:
            return True
        if obj.get("type") == TYPE_CONTAINER:
            return bool(obj.get("is_open", True))
        return False

    @staticmethod
    def is_open_container(obj: dict[str, Any]) -> bool:
        """Prüft ob ein Objekt ein zugänglicher Container ist."""
        # Türen (linked_exit) werden nicht als Container zum "Reinschauen" behandelt
        if obj.get("linked_exit"):
            return False

        return CommonHandler.is_container_open(obj)

    @staticmethod
    def format_with_elevation(game: GameState, obj: dict[str, Any]) -> str:
        """Formatiert einen Objektnamen inklusive Höhenangabe."""
        obj_level = int(obj.get("level", 0))
        label = str(obj[ATTR_NAME])
        if obj_level > game.elevation:
            label += Texts.LEVEL_INFO_UP.format(level=obj_level)
        elif obj_level < game.elevation:
            label += Texts.LEVEL_INFO_DOWN.format(level=obj_level)
        return label

    @staticmethod
    def is_contained_in(game: GameState, obj: dict[str, Any], target_location: str) -> bool:
        """Prüft rekursiv, ob sich ein Objekt innerhalb einer Ziel-Location/eines Containers befindet."""
        current: dict[str, Any] = obj
        visited: set[str | None] = set()
        while True:
            current_id = current.get(ATTR_ID)
            if current_id in visited:
                return False
            visited.add(current_id)
            loc = current.get("location")
            if loc == target_location:
                return True
            if loc in game.rooms:
                return False
            parent = game.objects.get(loc)
            if not parent:
                return False
            current = parent

    @staticmethod
    def is_held_by_player(game: GameState, obj: dict[str, Any]) -> bool:
        """Prüft rekursiv, ob ein Objekt frei erreichbar im Spielerinventar liegt."""
        _, root_loc, blocked = _root_entity_and_location(game, obj)
        return root_loc == LOC_INVENTORY and not blocked

    @staticmethod
    def get_contained_weight(
        game: GameState, obj_id: str, _visited: set[str] | None = None
    ) -> float:
        """Berechnet rekursiv das Gesamtgewicht aller in ``obj_id`` enthaltenen Objekte."""
        visited = _visited if _visited is not None else set()
        if obj_id in visited:
            return 0.0
        visited.add(obj_id)

        total = 0.0
        for child in game.objects.values():
            if child.get("location") != obj_id:
                continue
            unit_weight = float(child.get(ATTR_WEIGHT, 0.0))
            count = max(0, int(child.get("count", 1))) if child.get("is_resource") else 1
            total += unit_weight * count
            child_id = child.get(ATTR_ID)
            if isinstance(child_id, str):
                total += CommonHandler.get_contained_weight(game, child_id, visited)
        return total

    @staticmethod
    def get_total_weight(game: GameState, obj: dict[str, Any]) -> float:
        """Berechnet das Eigengewicht eines Objekts plus aller rekursiv enthaltenen Objekte."""
        unit_weight = float(obj.get(ATTR_WEIGHT, 0.0))
        count = max(0, int(obj.get("count", 1))) if obj.get("is_resource") else 1
        own_weight = unit_weight * count
        obj_id = obj.get(ATTR_ID)
        if not isinstance(obj_id, str):
            return own_weight
        return own_weight + CommonHandler.get_contained_weight(game, obj_id)

    ZERO_G_EPSILON: float = 1e-6

    @staticmethod
    def get_entity_room_id(game: GameState, obj: dict[str, Any]) -> str:
        """Ermittelt den Raum, in dem ein Objekt (auch über Behälter oder Inventar) liegt."""
        _, root_loc, _ = _root_entity_and_location(game, obj)
        return game.location if root_loc == LOC_INVENTORY else root_loc

    @staticmethod
    def get_effective_gravity(game: GameState, obj: dict[str, Any] | None = None) -> float:
        """Liefert die effektive Schwerkraft (in g) für den aktuellen Raum oder ein Objekt."""
        if obj is None:
            return game.get_room_gravity(game.location)
        return game.get_room_gravity(CommonHandler.get_entity_room_id(game, obj))

    @staticmethod
    def is_zero_gravity(game: GameState, obj: dict[str, Any] | None = None) -> bool:
        """Prüft, ob Schwerelosigkeit (<= ZERO_G_EPSILON) herrscht."""
        return CommonHandler.get_effective_gravity(game, obj) <= CommonHandler.ZERO_G_EPSILON

    @staticmethod
    def release_liquids_from_container(
        game: GameState, container: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Lässt Flüssigkeiten aus einem offenen Behälter in der Schwerelosigkeit entweichen."""
        container_id = container.get(ATTR_ID)
        if not isinstance(container_id, str):
            return []
        room_id = CommonHandler.get_entity_room_id(game, container)
        level = int(container.get("level", game.elevation))
        released: list[dict[str, Any]] = []
        for obj in game.objects.values():
            if obj.get("location") == container_id and obj.get(ATTR_MATTER) == MATTER_LIQUID:
                obj["location"] = room_id
                obj["level"] = level
                obj["floating"] = True
                released.append(obj)
                if room_id == game.location:
                    game.log(
                        "alarm",
                        Texts.LIQUID_FLOAT_ESCAPE.format(
                            item=obj[ATTR_NAME], container=container[ATTR_NAME]
                        ),
                    )
        return released

    @staticmethod
    def handle_gravity_change(
        game: GameState, room_id: str, old_gravity: float, new_gravity: float
    ) -> None:
        """Verarbeitet physikalische Konsequenzen eines Schwerkraftwechsels im Raum."""
        was_zero = old_gravity <= CommonHandler.ZERO_G_EPSILON
        is_zero = new_gravity <= CommonHandler.ZERO_G_EPSILON
        if not was_zero and is_zero:
            for obj in list(game.objects.values()):
                if (
                    obj.get("type") == TYPE_CONTAINER
                    and CommonHandler.is_open_container(obj)
                    and CommonHandler.get_entity_room_id(game, obj) == room_id
                ):
                    CommonHandler.release_liquids_from_container(game, obj)
        elif was_zero and not is_zero:
            for obj in game.objects.values():
                if (
                    obj.get("location") == room_id
                    and obj.get(ATTR_MATTER) == MATTER_LIQUID
                    and obj.get("floating") is True
                ):
                    obj["location"] = LOC_VOID
                    obj["floating"] = False
                    if room_id == game.location:
                        game.log(
                            "alarm",
                            Texts.LIQUID_GRAVITY_CRASH.format(item=obj[ATTR_NAME]),
                        )

    @staticmethod
    def get_scale_measured_weight(game: GameState, scale_id: str) -> float:
        """Berechnet das unter lokaler Schwerkraft gemessene Auflagegewicht einer Waage."""
        scale_obj = game.objects.get(scale_id)
        if scale_obj is None:
            return 0.0
        gravity = CommonHandler.get_effective_gravity(game, scale_obj)
        if gravity <= CommonHandler.ZERO_G_EPSILON:
            return 0.0
        return CommonHandler.get_contained_weight(game, scale_id) * gravity

    @staticmethod
    def is_scale_operational(obj: dict[str, Any]) -> bool:
        """Prüft, ob eine Waage funktionsfähig ist (nicht defekt oder sabotiert)."""
        return bool(obj.get("is_scale")) and obj.get("state") not in {STATE_BROKEN, STATE_SABOTAGED}

    @staticmethod
    def get_scale_ancestors(game: GameState, obj_id: str | None) -> list[dict[str, Any]]:
        """Liefert alle Waagen in der Eltern-Kette beginnend bei ``obj_id``."""
        scales: list[dict[str, Any]] = []
        visited: set[str] = set()
        current_id = obj_id
        while isinstance(current_id, str) and current_id not in visited:
            visited.add(current_id)
            obj = game.objects.get(current_id)
            if not obj:
                break
            if obj.get("is_scale"):
                scales.append(obj)
            current_id = obj.get("location")
        return scales

    @staticmethod
    def log_scale_updates(game: GameState, scales: list[dict[str, Any]]) -> None:
        """Protokolliert die aktuelle Display-Anzeige für alle betroffenen Waagen."""
        seen_ids: set[str] = set()
        for scale in scales:
            scale_id = scale.get(ATTR_ID)
            if not isinstance(scale_id, str) or scale_id in seen_ids:
                continue
            seen_ids.add(scale_id)
            if not CommonHandler.is_scale_operational(scale):
                game.log(
                    "info",
                    Texts.SCALE_DISPLAY_BROKEN.format(scale=scale[ATTR_NAME]),
                )
            elif CommonHandler.is_zero_gravity(game, scale):
                game.log(
                    "info",
                    Texts.SCALE_DISPLAY_ZERO_G.format(scale=scale[ATTR_NAME]),
                )
            else:
                weight = CommonHandler.get_scale_measured_weight(game, scale_id)
                game.log(
                    "info",
                    Texts.SCALE_DISPLAY_UPDATE.format(scale=scale[ATTR_NAME], weight=weight),
                )

    @staticmethod
    def format_visible_npcs(game: GameState, room_id: str) -> list[str]:
        """Ermittelt und formatiert anwesende NPCs im Raum inklusive Höhenangaben."""
        visible_npcs: list[str] = []
        for npc in game.npcs:
            if npc.get("location") != room_id:
                continue
            npc_level = int(npc.get("level", 0))
            npc_label = npc[ATTR_NAME]
            if hasattr(game, "schedule") and game.schedule.is_npc_sleeping(npc):
                spot_id = npc.get("resting_in")
                spot = game.objects.get(spot_id) if isinstance(spot_id, str) else None
                if spot and isinstance(spot.get("rest_spot"), dict):
                    posture = str(spot["rest_spot"].get("posture", "liegt"))
                    npc_label = Texts.NPC_SLEEPING_AT_SPOT.format(
                        npc=npc_label, posture=posture, spot=spot[ATTR_NAME]
                    )
                else:
                    npc_label = Texts.NPC_SLEEPING_GENERIC.format(npc=npc_label)
            if npc_level > game.elevation:
                npc_label += Texts.LEVEL_INFO_UP.format(level=npc_level)
            elif npc_level < game.elevation:
                npc_label += Texts.LEVEL_INFO_DOWN.format(level=npc_level)
            visible_npcs.append(npc_label)
        return visible_npcs

    @staticmethod
    def format_contents_recursive(game: GameState, obj_id: str, depth: int = 0) -> str:
        """Erzeugt einen String für den Inhalt, inklusive Unter-Containern."""
        if depth > 5:
            return ""

        contents = [sub for sub in game.objects.values() if sub["location"] == obj_id]
        if not contents:
            return ""

        names: list[str] = []
        for item in contents:
            name = item[ATTR_NAME]
            if CommonHandler.is_open_container(item):
                sub_text = CommonHandler.format_contents_recursive(game, item[ATTR_ID], depth + 1)
                if sub_text:
                    name += f" ({sub_text})"
            names.append(name)
        return ", ".join(names)
