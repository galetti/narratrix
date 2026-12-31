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
    def should_hide_closed_container_state(obj: dict[str, Any]) -> bool:
        """True, wenn ein geschlossener/verschlossener Behälter-Status verborgen bleiben soll (z. B. Geheimverstecke)."""
        if not obj.get("hide_container_tag"):
            return False
        if obj.get("type") == TYPE_CONTAINER and not obj.get("linked_exit"):
            return not CommonHandler.is_container_open(obj)
        return not bool(obj.get("is_open", False))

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
    def format_surface_dative(obj: dict[str, Any]) -> str:
        """Liefert den Ablage-Namen im korrekten deutschen Dativ (ohne doppelten Artikel)."""
        name = str(obj.get(ATTR_NAME, "")).strip()
        if not name:
            return ""
        explicit = obj.get("article_dat")
        if isinstance(explicit, str):
            art = explicit.strip()
            return f"{art} {name}".strip() if art else name

        words = name.split()
        if (
            len(words) >= 2
            and words[0].lower().endswith(("s", "'", "’"))
            and words[0].lower() not in {"das", "des", "dieses", "ein", "eine"}
        ):
            return name

        fem_suffixes = (
            "waage",
            "bank",
            "kommode",
            "ablage",
            "platte",
            "fläche",
            "flaeche",
            "theke",
            "bar",
            "konsole",
            "schale",
            "stufe",
            "decke",
            "matte",
            "truhe",
            "kiste",
            "lade",
        )
        if words[-1].lower().endswith(fem_suffixes):
            if len(words) >= 2 and words[0].endswith("e"):
                inflected = f"{words[0]}n {' '.join(words[1:])}"
                return f"der {inflected}"
            return f"der {name}"
        return f"dem {name}"

    @staticmethod
    def format_open_container_dative(obj: dict[str, Any]) -> str:
        """Formatiert einen offenen Behälter im korrekten deutschen Dativ ('Im offenen ...' / 'In der offenen ...')."""
        name = str(obj.get(ATTR_NAME, "")).strip()
        if not name:
            return ""
        explicit = obj.get("article_dat")
        if isinstance(explicit, str):
            art = explicit.strip().lower()
            if art == "der":
                return f"In der offenen {name}"
            if art == "dem":
                return f"Im offenen {name}"
            if not art:
                return f"In {name} (offen)"
            return f"In {art} {name}"

        fem_suffixes = (
            "planke",
            "diele",
            "lade",
            "schublade",
            "kommode",
            "truhe",
            "kiste",
            "platte",
            "kassette",
            "tasche",
            "box",
            "dose",
            "kanne",
            "flasche",
            "urne",
            "schatulle",
            "klappe",
            "luke",
            "nische",
            "tüte",
            "hülle",
            "mappe",
            "vitrine",
            "röhre",
            "kammer",
            "zelle",
        )
        words = name.split()
        is_fem = words[-1].lower().endswith(fem_suffixes)
        is_possessive = (
            len(words) >= 2
            and words[0].lower().endswith(("s", "'", "’"))
            and words[0].lower() not in {"das", "des", "dieses", "ein", "eine"}
        )
        if is_possessive:
            adj_form = "offener" if is_fem else "offenem"
            return f"In {words[0]} {adj_form} {' '.join(words[1:])}"
        if is_fem:
            if len(words) >= 2 and words[0].endswith("e"):
                adj = f"{words[0][0].lower()}{words[0][1:]}n"
                return f"In der offenen {adj} {' '.join(words[1:])}"
            return f"In der offenen {name}"
        return f"Im offenen {name}"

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
    def count_resource_in_inventory(game: GameState, identifier: str) -> int:
        """Summiert eine Ressource (bzw. ein Item) über alle Inventarstapel."""
        total = 0
        for obj in game.objects.values():
            if identifier not in {obj.get(ATTR_ID), obj.get("resource_id")}:
                continue
            _, root_loc, blocked = _root_entity_and_location(game, obj)
            if root_loc != LOC_INVENTORY or blocked:
                continue
            total += int(obj.get("count", 1)) if obj.get("is_resource") else 1
        return total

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
                direct_items = [
                    obj
                    for obj in game.objects.values()
                    if obj.get("location") == scale_id
                    and not (obj.get("is_resource") and int(obj.get("count", 1)) <= 0)
                ]
                if len(direct_items) == 1:
                    game.record_item_exact_weight(direct_items[0], weight)
                    game.record_item_used(direct_items[0], "scale")
                custom_fmt = scale.get("scale_display_fmt")
                if isinstance(custom_fmt, str) and custom_fmt:
                    try:
                        msg = custom_fmt.format(scale=scale[ATTR_NAME], weight=weight)
                    except (KeyError, ValueError, IndexError):
                        msg = Texts.SCALE_DISPLAY_UPDATE.format(scale=scale[ATTR_NAME], weight=weight)
                else:
                    msg = Texts.SCALE_DISPLAY_UPDATE.format(scale=scale[ATTR_NAME], weight=weight)
                game.log("info", msg)

    @staticmethod
    def is_npc_active(npc: dict[str, Any]) -> bool:
        """Prüft, ob ein NPC aktiv (weder tot noch handlungsunfähig) ist."""
        return npc.get("alive", True) is not False and not bool(npc.get("incapacitated", False))

    @staticmethod
    def check_observed_action(
        game: GameState,
        target: dict[str, Any],
        action: str,
        *,
        silent: bool = False,
    ) -> bool:
        """Prüft Besitz-/Beobachtungsschutz; löst bei Zeugen oder Besitzer Konfrontation aus."""
        if not isinstance(target, dict) or CommonHandler.is_held_by_player(game, target):
            return True
        if target.get("linked_exit") and target.get("private") is not True:
            return True
        if target.get("private") is False:
            return True
        if game.is_room_dark(game.location):
            return True

        chain: list[dict[str, Any]] = []
        visited: set[int] = set()
        curr: dict[str, Any] | None = target
        while isinstance(curr, dict) and id(curr) not in visited:
            visited.add(id(curr))
            chain.append(curr)
            loc = curr.get("location")
            if isinstance(loc, str) and loc in game.objects:
                curr = game.objects[loc]
            else:
                break
        current_room = game.rooms.get(game.location)
        if isinstance(current_room, dict):
            chain.append(current_room)

        owner: str | None = None
        is_private = False
        restricted_actions: set[str] | None = None
        allow_cond: Any = None
        for node in chain:
            if owner is None and isinstance(node.get("owner"), str) and node["owner"].strip():
                owner = node["owner"].strip()
            if node.get("private") is True:
                is_private = True
            if restricted_actions is None and isinstance(node.get("restricted_actions"), list):
                restricted_actions = {str(a) for a in node["restricted_actions"]}
            if allow_cond is None and node.get("allow_when_observed_if") is not None:
                allow_cond = node["allow_when_observed_if"]

        if owner:
            is_private = True
        if not is_private:
            return True

        active_restrictions = (
            restricted_actions if restricted_actions is not None else {"take", "open", "break"}
        )
        if action not in active_restrictions:
            return True

        if allow_cond is not None and game.events.evaluate_condition(allow_cond):
            return True

        witnesses = [
            npc
            for npc in game.npcs
            if npc.get("location") == game.location
            and not npc.get("remote_comms", False)
            and CommonHandler.is_npc_active(npc)
        ]
        if not witnesses:
            return True
        if silent:
            return False

        def _pick_field(key: str) -> Any:
            for node in chain:
                if key in node and node[key] is not None:
                    return node[key]
            return None

        def _format_msg(template: str, npc_name: str) -> str:
            try:
                return template.format(
                    npc=npc_name,
                    target=target.get(ATTR_NAME, "?"),
                    owner=owner or "",
                )
            except (KeyError, ValueError, IndexError):
                return template

        owner_npc = next((npc for npc in witnesses if owner and npc.get(ATTR_ID) == owner), None)
        if owner_npc is not None:
            owner_name = str(owner_npc.get(ATTR_NAME, owner))
            reaction_key = "caught_stealing" if action == "take" else "caught_snooping"
            reaction = game.dialogue_system.get_special_reaction(owner_npc, reaction_key)
            if reaction is None and reaction_key != "caught_stealing":
                reaction = game.dialogue_system.get_special_reaction(owner_npc, "caught_stealing")

            if reaction is not None:
                raw_text = (
                    reaction.get("text", "")
                    if isinstance(reaction, dict)
                    else str(reaction)
                )
                if raw_text:
                    rendered_reaction = game.render_text(
                        str(raw_text), context_npc=owner_npc
                    )
                    game.log(
                        "character",
                        Texts.DIALOGUE_LINE.format(
                            npc=owner_name, text=_format_msg(rendered_reaction, owner_name)
                        ),
                    )
                if isinstance(reaction, dict):
                    r_effects = reaction.get("effects", reaction.get("effect"))
                    if r_effects:
                        game.effects.process(r_effects, context_npc=owner_npc)
            else:
                custom_msg = _pick_field("owner_caught_msg")
                default_map = {
                    "take": Texts.WITNESS_OWNER_CAUGHT_TAKE,
                    "open": Texts.WITNESS_OWNER_CAUGHT_OPEN,
                    "break": Texts.WITNESS_OWNER_CAUGHT_BREAK,
                }
                template = (
                    str(custom_msg)
                    if isinstance(custom_msg, str) and custom_msg
                    else default_map.get(action, Texts.WITNESS_OWNER_CAUGHT_GENERIC)
                )
                log_type = "alarm" if action == "break" else "character"
                game.log(log_type, _format_msg(template, owner_name))

            if _pick_field("rel_impact") is not False and hasattr(game, "relationships"):
                owner_id = str(owner_npc.get(ATTR_ID, ""))
                if owner_id:
                    if action == "take":
                        game.relationships.modify(
                            owner_id,
                            trust_delta=-15,
                            suspicion_delta=25,
                            add_tags=["caught_stealing"],
                        )
                    elif action == "break":
                        game.relationships.modify(
                            owner_id,
                            trust_delta=-20,
                            suspicion_delta=30,
                            add_tags=["caught_vandalism"],
                        )
                    else:
                        game.relationships.modify(
                            owner_id,
                            trust_delta=-10,
                            suspicion_delta=15,
                            add_tags=["caught_snooping"],
                        )

            if _pick_field("clock_impact") is not False and hasattr(game, "clocks"):
                owner_id = str(owner_npc.get(ATTR_ID, ""))
                if owner_id:
                    game.clocks.on_witness(owner_id, action, is_owner=True)

            on_owner_caught = _pick_field("on_owner_caught")
            if on_owner_caught:
                game.effects.process(on_owner_caught, context_npc=owner_npc)
            game.events.update()
            game.trees.update()
            return False

        witness = witnesses[0]
        witness_name = str(witness.get(ATTR_NAME, "?"))
        custom_witness_msg = _pick_field("witness_block_msg")
        default_witness_map = {
            "take": Texts.WITNESS_BLOCK_TAKE,
            "open": Texts.WITNESS_BLOCK_OPEN,
            "break": Texts.WITNESS_BLOCK_BREAK,
        }
        w_template = (
            str(custom_witness_msg)
            if isinstance(custom_witness_msg, str) and custom_witness_msg
            else default_witness_map.get(action, Texts.WITNESS_BLOCK_GENERIC)
        )
        game.log("info", _format_msg(w_template, witness_name))
        if _pick_field("rel_impact") is not False and hasattr(game, "relationships"):
            witness_id = str(witness.get(ATTR_ID, ""))
            if witness_id:
                game.relationships.modify(
                    witness_id,
                    trust_delta=-5,
                    suspicion_delta=10,
                    add_tags=["witnessed_snooping"],
                )
        if _pick_field("clock_impact") is not False and hasattr(game, "clocks"):
            witness_id = str(witness.get(ATTR_ID, ""))
            if witness_id:
                game.clocks.on_witness(witness_id, action, is_owner=False)
        on_witness_caught = _pick_field("on_witness_caught")
        if on_witness_caught:
            game.effects.process(on_witness_caught, context_npc=witness)
        game.events.update()
        game.trees.update()
        return False

    @staticmethod
    def format_visible_npcs(game: GameState, room_id: str) -> list[str]:
        """Ermittelt und formatiert anwesende NPCs im Raum inklusive Höhenangaben."""
        visible_npcs: list[str] = []
        for npc in game.npcs:
            if npc.get("location") != room_id or npc.get("alive") is False:
                continue
            npc_level = int(npc.get("level", 0))
            npc_label = game.ai.get_display_name(npc)
            if npc_level > game.elevation:
                npc_label += Texts.LEVEL_INFO_UP.format(level=npc_level)
            elif npc_level < game.elevation:
                npc_label += Texts.LEVEL_INFO_DOWN.format(level=npc_level)
            visible_npcs.append(npc_label)
        return visible_npcs

    @staticmethod
    def format_contents_recursive(
        game: GameState,
        obj_id: str,
        depth: int = 0,
        *,
        only_visible_in_dark: bool = False,
    ) -> str:
        """Erzeugt einen String für den Inhalt, inklusive Unter-Containern."""
        if depth > 5:
            return ""

        contents = [sub for sub in game.objects.values() if sub["location"] == obj_id]
        if only_visible_in_dark:
            contents = [
                sub
                for sub in contents
                if game.connections.is_object_visible_in_dark(sub, game.location)
            ]
        if not contents:
            return ""

        names: list[str] = []
        for item in contents:
            name = item[ATTR_NAME]
            if CommonHandler.is_open_container(item):
                sub_text = CommonHandler.format_contents_recursive(
                    game,
                    item[ATTR_ID],
                    depth + 1,
                    only_visible_in_dark=only_visible_in_dark,
                )
                if sub_text:
                    name += f" ({sub_text})"
            names.append(name)
        return ", ".join(names)
