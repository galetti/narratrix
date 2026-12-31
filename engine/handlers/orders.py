# engine/handlers/orders.py
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from engine.constants import ATTR_NAME
from engine.handlers.common import CommonHandler
from engine.resolver import Resolver
from engine.schema import ACTOR_PLAYER, NPCCustomOrderData, NPCData
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState

_MOVE_VERBS: frozenset[str] = frozenset(
    {"go", "move", "walk", "run", "geh", "gehe", "lauf", "laufe", "renn", "renne", "geh'"}
)
_FOLLOW_VERBS: frozenset[str] = frozenset(
    {"follow", "folge", "folgen", "komm", "komme", "come", "begleite", "begleiten"}
)
_STAY_VERBS: frozenset[str] = frozenset(
    {"stay", "wait", "stop", "halt", "bleib", "bleibe", "warte", "warten", "stopp", "anhalten"}
)
_DISMISS_VERBS: frozenset[str] = frozenset(
    {"dismiss", "resume", "weitermachen", "frei", "abtreten"}
)
_ORDER_FILLERS: frozenset[str] = frozenset(
    {"to", "zu", "bitte", "please", "mal", "doch", "sofort", "now", "er", "sie", "es", "soll", "dass"}
)
_DIRECTION_PREPS: frozenset[str] = frozenset(
    {
        "nach",
        "in",
        "gen",
        "richtung",
        "to",
        "towards",
        "toward",
        "zu",
        "zur",
        "zum",
        "ins",
        "den",
        "dem",
        "der",
        "die",
        "das",
    }
)


def _format_msg(template: str, **kwargs: Any) -> str:
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError, IndexError):
        return template


class OrderHandler:
    """Handles declarative player orders addressed to NPCs."""

    @staticmethod
    def _is_player_verb_or_direction(game: GameState, word: str) -> bool:
        from engine.action_dispatcher import ActionDispatcher

        low = word.lower().strip(".,!?;:")
        if not low:
            return False
        if low in ActionDispatcher.COMMAND_MAP:
            return True
        vocab = game.config.get("vocabulary", {})
        for canonical, synonyms in vocab.get("verbs", {}).items():
            if low == canonical or low in synonyms:
                return True
        for canonical, synonyms in vocab.get("directions", {}).items():
            if low == canonical or low in synonyms:
                return True
        return False

    @staticmethod
    def _is_direction(game: GameState, word: str) -> str | None:
        low = word.lower().strip(".,!?;:")
        vocab_dirs = game.config.get("vocabulary", {}).get("directions", {})
        for canonical, synonyms in vocab_dirs.items():
            if low == canonical or low in synonyms:
                return str(canonical)
        return None

    @staticmethod
    def _find_npc_globally(
        game: GameState, query: str, exact_only: bool = False
    ) -> NPCData | None:
        norm_query = Resolver.normalize_term(query)
        if not norm_query:
            return None

        local_npcs = [n for n in game.npcs if n.get("location") == game.location]
        remote_npcs = [
            n
            for n in game.npcs
            if n not in local_npcs
            and (
                n.get("remote_comms", False)
                or (isinstance(n.get("orders"), dict) and n["orders"].get("remote", False))
            )
        ]
        other_npcs = [n for n in game.npcs if n not in local_npcs and n not in remote_npcs]
        tiers = (local_npcs, remote_npcs, other_npcs)

        for tier in tiers:
            for npc in tier:
                concealed = Resolver._is_npc_concealed(game, npc)  # type: ignore[arg-type]
                npc_id = "" if concealed else Resolver.normalize_term(str(npc.get("id", "")))
                npc_name, aliases = Resolver._candidate_terms(game, npc)  # type: ignore[arg-type]
                if (
                    (npc_id and norm_query == npc_id)
                    or norm_query == npc_name
                    or norm_query in aliases
                ):
                    return npc

        if exact_only:
            return None

        for tier in tiers:
            matches: list[NPCData] = []
            for npc in tier:
                npc_name, aliases = Resolver._candidate_terms(game, npc)  # type: ignore[arg-type]
                if norm_query in npc_name or any(norm_query in alias for alias in aliases):
                    matches.append(npc)
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                return None

        return None

    @staticmethod
    def _matches_custom_order_starter(npc: NPCData, token: str) -> bool:
        orders_cfg = npc.get("orders")
        if not isinstance(orders_cfg, dict):
            return False
        custom_orders = orders_cfg.get("custom_orders")
        if not isinstance(custom_orders, dict):
            return False
        norm_tok = Resolver.normalize_term(token)
        for key, spec in custom_orders.items():
            if norm_tok == Resolver.normalize_term(key):
                return True
            if isinstance(spec, dict):
                for alias in spec.get("aliases", []):
                    alias_norm = Resolver.normalize_term(alias)
                    if norm_tok == alias_norm or alias_norm.startswith(f"{norm_tok} "):
                        return True
        return False

    @staticmethod
    def extract_addressed_order(
        game: GameState, user_input: str
    ) -> tuple[str, list[str]] | None:
        """Detect '<npc>, <order>' or '<npc>: <order>' or '<npc> <order_verb> ...' before punctuation stripping."""
        raw = user_input.strip()
        if not raw:
            return None

        comma_idx = raw.find(",")
        colon_idx = raw.find(":")
        sep_indices = [idx for idx in (comma_idx, colon_idx) if idx != -1]
        if sep_indices:
            sep_idx = min(sep_indices)
            left = raw[:sep_idx].strip().strip(".,!?;:")
            right = raw[sep_idx + 1 :].strip()
            right_tokens = [tok.strip(".,!?;:") for tok in right.split()]
            right_tokens = [tok for tok in right_tokens if tok]
            if (
                left
                and right_tokens
                and not OrderHandler._is_player_verb_or_direction(game, left)
            ):
                npc = OrderHandler._find_npc_globally(game, left)
                if npc is not None:
                    return npc["id"], right_tokens
            return None

        cleaned = raw
        for ch in ".,!?;:":
            cleaned = cleaned.replace(ch, "")
        tokens = [tok for tok in cleaned.split() if tok]
        for prefix_len in range(min(3, len(tokens) - 1), 0, -1):
            candidate = " ".join(tokens[:prefix_len])
            if OrderHandler._is_player_verb_or_direction(game, candidate):
                continue
            npc = OrderHandler._find_npc_globally(game, candidate, exact_only=True)
            if npc is not None:
                rest = tokens[prefix_len:]
                starter = rest[0].lower()
                is_starter = (
                    starter in (_MOVE_VERBS | _FOLLOW_VERBS | _STAY_VERBS | _DISMISS_VERBS)
                    or OrderHandler._is_direction(game, starter) is not None
                    or OrderHandler._matches_custom_order_starter(npc, starter)
                )
                if is_starter:
                    return npc["id"], rest

        return None

    @staticmethod
    def is_npc_obedient(
        game: GameState, npc: NPCData, order_type: str | None = None
    ) -> tuple[bool, str | None]:
        """Evaluate whether an NPC currently accepts orders (and optionally a specific order type)."""
        npc_name = str(npc.get(ATTR_NAME, npc.get("id", "NPC")))
        orders_cfg = npc.get("orders")
        if not isinstance(orders_cfg, dict):
            return False, Texts.ORDER_REFUSED.format(npc=npc_name)

        if "enabled" in orders_cfg:
            enabled = bool(orders_cfg["enabled"])
        else:
            enabled = bool("condition" in orders_cfg or "custom_orders" in orders_cfg)

        if not enabled:
            template = orders_cfg.get("refuse_msg") or Texts.ORDER_REFUSED
            return False, _format_msg(template, npc=npc_name)

        if "condition" in orders_cfg:
            if not game.events.evaluate_condition(orders_cfg["condition"]):
                template = orders_cfg.get("refuse_msg") or Texts.ORDER_REFUSED
                return False, _format_msg(template, npc=npc_name)

        if order_type and order_type != "custom" and "allowed" in orders_cfg:
            allowed = orders_cfg["allowed"]
            if order_type not in allowed:
                template = orders_cfg.get("refuse_msg") or Texts.ORDER_REFUSED_SPECIFIC
                return False, _format_msg(template, npc=npc_name)

        if hasattr(game, "relationships"):
            rel = game.relationships.get(str(npc.get("id", "")), ACTOR_PLAYER)
            forbid_raw = orders_cfg.get("forbid_attitudes")
            forbidden = (
                {str(a) for a in forbid_raw}
                if isinstance(forbid_raw, list)
                else {"hostile"}
            )
            if rel.get("attitude") in forbidden:
                template = orders_cfg.get("refuse_msg") or Texts.ORDER_REFUSED
                return False, _format_msg(template, npc=npc_name)
            if "min_trust" in orders_cfg and orders_cfg["min_trust"] is not None:
                if float(rel.get("trust", 0)) < float(orders_cfg["min_trust"]):
                    template = orders_cfg.get("refuse_msg") or Texts.ORDER_REFUSED
                    return False, _format_msg(template, npc=npc_name)
            if "max_suspicion" in orders_cfg and orders_cfg["max_suspicion"] is not None:
                if float(rel.get("suspicion", 0)) > float(orders_cfg["max_suspicion"]):
                    template = orders_cfg.get("refuse_msg") or Texts.ORDER_REFUSED
                    return False, _format_msg(template, npc=npc_name)

        return True, None

    @staticmethod
    def _match_custom_order(
        npc: NPCData, order_tokens: list[str]
    ) -> tuple[str, NPCCustomOrderData] | None:
        orders_cfg = npc.get("orders")
        if not isinstance(orders_cfg, dict):
            return None
        custom_orders = orders_cfg.get("custom_orders")
        if not isinstance(custom_orders, dict):
            return None

        full_phrase = Resolver.normalize_term(" ".join(order_tokens))
        first_word = Resolver.normalize_term(order_tokens[0]) if order_tokens else ""

        for key, spec in custom_orders.items():
            if not isinstance(spec, dict):
                continue
            candidates = [Resolver.normalize_term(key)]
            candidates.extend(Resolver.normalize_term(a) for a in spec.get("aliases", []))
            if full_phrase in candidates or first_word in candidates:
                return key, spec
        return None

    @staticmethod
    def _resolve_room_target(game: GameState, target_tokens: list[str]) -> str | None:
        query = Resolver.normalize_term(" ".join(target_tokens))
        if not query:
            return None
        for room_id, room in game.rooms.items():
            if query == Resolver.normalize_term(room_id):
                return room_id
            if query == Resolver.normalize_term(str(room.get(ATTR_NAME, ""))):
                return room_id
        if len(query) >= 3:
            matches = [
                room_id
                for room_id, room in game.rooms.items()
                if query in Resolver.normalize_term(str(room.get(ATTR_NAME, "")))
            ]
            if len(matches) == 1:
                return matches[0]
        return None

    @staticmethod
    def handle(game: GameState, args: list[str]) -> None:
        if not args:
            game.log("error", Texts.ORDER_WHO)
            return

        search_args = list(args)
        if search_args and search_args[0].lower() in {"an", "to"}:
            search_args = search_args[1:]
        if not search_args:
            game.log("error", Texts.ORDER_WHO)
            return

        npc: NPCData | None = None
        order_tokens: list[str] = []

        direct_npc = next((n for n in game.npcs if n.get("id") == search_args[0]), None)
        if direct_npc is not None:
            npc = direct_npc
            order_tokens = search_args[1:]
        else:
            max_prefix = min(3, len(search_args))
            for length in range(max_prefix, 0, -1):
                candidate = OrderHandler._find_npc_globally(
                    game, " ".join(search_args[:length])
                )
                if candidate is not None:
                    npc = candidate
                    order_tokens = search_args[length:]
                    break

        if npc is None:
            game.log("error", Texts.ORDER_WHO)
            return

        npc_name = str(npc.get(ATTR_NAME, npc["id"]))
        if not CommonHandler.is_npc_active(npc):
            game.log("error", Texts.ORDER_NPC_INACTIVE.format(npc=npc_name))
            return
        raw_orders = npc.get("orders")
        orders_cfg = raw_orders if isinstance(raw_orders, dict) else {}
        is_local = npc.get("location") == game.location
        is_remote_capable = bool(
            npc.get("remote_comms", False) or orders_cfg.get("remote", False)
        )
        if not is_local and not is_remote_capable:
            game.log("error", Texts.ORDER_NPC_NOT_HERE.format(npc=npc_name))
            return
        if game.hidden_in and not is_remote_capable:
            game.log("error", Texts.ERR_HIDDEN)
            return

        while order_tokens and order_tokens[0].lower() in _ORDER_FILLERS:
            order_tokens.pop(0)
        if not order_tokens:
            game.log("info", Texts.ORDER_WHAT.format(npc=npc_name))
            return

        first = order_tokens[0].lower()

        # 1. Custom orders
        custom_match = OrderHandler._match_custom_order(npc, order_tokens)
        if custom_match is not None:
            order_key, spec = custom_match
            obeys, refuse_msg = OrderHandler.is_npc_obedient(game, npc, order_type="custom")
            if not obeys:
                game.log("info", refuse_msg or Texts.ORDER_REFUSED.format(npc=npc_name))
                return
            if "condition" in spec and not game.events.evaluate_condition(spec["condition"]):
                msg = spec.get("refuse_msg") or Texts.ORDER_REFUSED_SPECIFIC
                game.log("info", _format_msg(msg, npc=npc_name, order=order_key))
                return
            msg = spec.get("message") or Texts.ORDER_ACCEPTED_CUSTOM
            game.log("character", _format_msg(msg, npc=npc_name, order=order_key))
            effects = spec.get("effects") or spec.get("effect")
            if effects:
                game.effects.process(effects, context_npc=npc)
            game.tick(1)
            return

        # Check if "komm <direction>" was used instead of "komm mit"
        komm_direction: str | None = None
        if first in {"komm", "komme", "come"} and len(order_tokens) > 1:
            rest = [w for w in order_tokens[1:] if w.lower() not in _DIRECTION_PREPS]
            if rest:
                komm_direction = OrderHandler._is_direction(game, rest[0])

        # 2. Follow
        if first in _FOLLOW_VERBS and komm_direction is None:
            obeys, refuse_msg = OrderHandler.is_npc_obedient(game, npc, order_type="follow")
            if not obeys:
                game.log("info", refuse_msg or Texts.ORDER_REFUSED.format(npc=npc_name))
                return
            if npc.get("location") not in game.rooms:
                game.log("error", Texts.ORDER_CANNOT_MOVE.format(npc=npc_name))
                return
            npc["active_order"] = {"type": "follow", "target": "player"}
            accept_msg = orders_cfg.get("accept_msg") or Texts.ORDER_ACCEPTED_FOLLOW
            game.log("character", _format_msg(accept_msg, npc=npc_name, order="follow"))
            game.tick(1)
            return

        # 3. Stay
        if first in _STAY_VERBS:
            obeys, refuse_msg = OrderHandler.is_npc_obedient(game, npc, order_type="stay")
            if not obeys:
                game.log("info", refuse_msg or Texts.ORDER_REFUSED.format(npc=npc_name))
                return
            npc["path"] = []
            npc["target_location"] = None
            npc["move_acc"] = 0.0
            npc["active_order"] = {"type": "stay"}
            accept_msg = orders_cfg.get("stay_msg") or Texts.ORDER_ACCEPTED_STAY
            game.log("character", _format_msg(accept_msg, npc=npc_name, order="stay"))
            game.tick(1)
            return

        # 4. Dismiss
        if first in _DISMISS_VERBS:
            obeys, refuse_msg = OrderHandler.is_npc_obedient(game, npc, order_type="dismiss")
            if not obeys:
                game.log("info", refuse_msg or Texts.ORDER_REFUSED.format(npc=npc_name))
                return
            npc["active_order"] = None
            npc["path"] = []
            npc["target_location"] = None
            npc["move_acc"] = 0.0
            accept_msg = orders_cfg.get("dismiss_msg") or Texts.ORDER_ACCEPTED_DISMISS
            game.log("character", _format_msg(accept_msg, npc=npc_name, order="dismiss"))
            game.tick(1)
            return

        # 5. Move / Goto
        direct_dir = OrderHandler._is_direction(game, first)
        if first in _MOVE_VERBS or direct_dir is not None or komm_direction is not None:
            if direct_dir is not None:
                target_tokens = list(order_tokens)
            else:
                target_tokens = [
                    w for w in order_tokens[1:] if w.lower() not in _DIRECTION_PREPS
                ]
            direction = direct_dir or komm_direction or (
                OrderHandler._is_direction(game, target_tokens[0]) if target_tokens else None
            )

            if direction is not None:
                obeys, refuse_msg = OrderHandler.is_npc_obedient(game, npc, order_type="move")
                if not obeys:
                    game.log("info", refuse_msg or Texts.ORDER_REFUSED.format(npc=npc_name))
                    return
                current_loc = npc.get("location")
                if current_loc not in game.rooms:
                    game.log("error", Texts.ORDER_CANNOT_MOVE.format(npc=npc_name))
                    return
                dir_label = Texts.direction_name(direction, long_form=True)
                exits = game.rooms[current_loc].get("exits", {})
                if direction in exits:
                    if not game.pathfinder._is_exit_passable(
                        current_loc,
                        direction,
                        can_open_unlocked=bool(npc.get("can_open_doors", False)),
                    ):
                        blocked_msg = orders_cfg.get("blocked_msg") or Texts.ORDER_PATH_BLOCKED
                        game.log(
                            "error",
                            _format_msg(blocked_msg, npc=npc_name, direction=dir_label),
                        )
                        return
                    target_room_id = exits[direction]
                else:
                    directional_portal = game.connections.get_directional_portal(
                        current_loc, direction
                    )
                    if directional_portal is None:
                        game.log(
                            "error",
                            Texts.ORDER_NO_EXIT.format(npc=npc_name, direction=dir_label),
                        )
                        return
                    _portal_obj, portal_conn = directional_portal
                    can_pass = portal_conn.passable or (
                        bool(npc.get("can_open_doors", False))
                        and portal_conn.passable_if_unlocked
                    )
                    if not can_pass:
                        blocked_msg = orders_cfg.get("blocked_msg") or Texts.ORDER_PATH_BLOCKED
                        game.log(
                            "error",
                            _format_msg(blocked_msg, npc=npc_name, direction=dir_label),
                        )
                        return
                    target_room_id = portal_conn.target_room
                npc["active_order"] = {"type": "move", "target": target_room_id}
                game.ai.move_npc(npc["id"], target_room_id)
                accept_msg = orders_cfg.get("accept_msg") or Texts.ORDER_ACCEPTED_MOVE
                game.log(
                    "character",
                    _format_msg(accept_msg, npc=npc_name, direction=dir_label, order="move"),
                )
                game.tick(1)
                return

            target_room_id = OrderHandler._resolve_room_target(game, target_tokens)
            if target_room_id is not None:
                obeys, refuse_msg = OrderHandler.is_npc_obedient(game, npc, order_type="goto")
                if not obeys:
                    game.log("info", refuse_msg or Texts.ORDER_REFUSED.format(npc=npc_name))
                    return
                current_loc = npc.get("location")
                if current_loc not in game.rooms:
                    game.log("error", Texts.ORDER_CANNOT_MOVE.format(npc=npc_name))
                    return
                room_name = str(game.rooms[target_room_id].get(ATTR_NAME, target_room_id))
                if current_loc == target_room_id:
                    game.log("info", Texts.ORDER_ALREADY_THERE.format(npc=npc_name))
                    return
                path = game.pathfinder.find_path(
                    current_loc,
                    target_room_id,
                    can_open_unlocked_doors=bool(npc.get("can_open_doors", False)),
                )
                if path is None:
                    blocked_msg = orders_cfg.get("blocked_msg") or Texts.ORDER_PATH_BLOCKED
                    game.log(
                        "error",
                        _format_msg(blocked_msg, npc=npc_name, room=room_name),
                    )
                    return
                npc["active_order"] = {"type": "goto", "target": target_room_id}
                game.ai.move_npc(npc["id"], target_room_id)
                accept_msg = orders_cfg.get("accept_msg") or Texts.ORDER_ACCEPTED_GOTO
                game.log(
                    "character",
                    _format_msg(accept_msg, npc=npc_name, room=room_name, order="goto"),
                )
                game.tick(1)
                return

        # 6. Fallback
        obeys, refuse_msg = OrderHandler.is_npc_obedient(game, npc)
        if not obeys:
            game.log("info", refuse_msg or Texts.ORDER_REFUSED.format(npc=npc_name))
            return
        game.log(
            "info",
            Texts.ORDER_UNKNOWN.format(npc=npc_name, order=" ".join(order_tokens)),
        )
