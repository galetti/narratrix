from __future__ import annotations

import copy
from typing import Any

from engine.constants import TYPE_CONTAINER, TYPE_FIXTURE, TYPE_ITEM, TYPE_SURFACE

BUILTIN_ARCHETYPES: dict[str, dict[str, dict[str, Any]]] = {
    "objects": {
        "oil_lantern": {
            "type": TYPE_ITEM,
            "light_source": True,
            "lit": False,
            "switchable": True,
            "fuel": 90,
            "max_fuel": 120,
            "fuel_warn_at": 15,
            "weight": 0.9,
        },
        "flashlight": {
            "type": TYPE_ITEM,
            "light_source": True,
            "lit": False,
            "switchable": True,
            "fuel": 60,
            "max_fuel": 60,
            "fuel_warn_at": 10,
            "weight": 0.4,
        },
        "glass_window": {
            "type": TYPE_FIXTURE,
            "openable": True,
            "is_open": False,
            "transparent": True,
            "passable": False,
            "sight": "clear",
            "light_spill": "spill",
            "acoustic_closed": 0.25,
            "acoustic_open": 0.9,
            "two_way": True,
        },
        "wooden_door": {
            "type": TYPE_FIXTURE,
            "is_open": False,
            "is_locked": False,
            "acoustic_damping": 0.25,
        },
        "heavy_door": {
            "type": TYPE_FIXTURE,
            "is_open": False,
            "is_locked": False,
            "acoustic_damping": 0.1,
        },
        "porthole": {
            "type": TYPE_FIXTURE,
            "openable": False,
            "is_open": False,
            "transparent": True,
            "passable": False,
            "pass_items": False,
            "sight": "peek",
            "light_spill": "spill",
            "acoustic_closed": 0.15,
            "two_way": True,
        },
        "locked_cabinet": {
            "type": TYPE_CONTAINER,
            "is_open": False,
            "is_locked": True,
            "toughness": 6,
        },
        "open_surface": {
            "type": TYPE_SURFACE,
        },
        "hiding_spot": {
            "type": TYPE_FIXTURE,
            "hiding_spot": True,
        },
        "listening_tool": {
            "type": TYPE_ITEM,
            "is_tool": True,
            "acoustic_boost": 0.45,
            "weight": 0.2,
        },
        "scale": {
            "type": TYPE_SURFACE,
            "is_scale": True,
        },
        "readable_note": {
            "type": TYPE_ITEM,
            "weight": 0.05,
        },
    },
    "rooms": {
        "outdoor_room": {
            "outdoor": True,
        },
        "dark_interior": {
            "dark": True,
            "outdoor": False,
        },
        "zero_g_room": {
            "gravity": 0.0,
        },
    },
    "npcs": {
        "routine_npc": {
            "behavior_id": "routine",
            "speed": 1.0,
            "can_open_doors": True,
        },
        "guard_npc": {
            "behavior_id": "guard",
            "speed": 1.0,
            "can_open_doors": True,
        },
        "remote_ai": {
            "behavior_id": "idle",
            "remote_comms": True,
            "speed": 0.0,
        },
    },
}

_KNOWN_CATEGORIES: tuple[str, ...] = ("objects", "rooms", "npcs", "shared")


def _cfg_error(message: str) -> ValueError:
    from engine.schema import ConfigurationError

    return ConfigurationError(message)


def deep_merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge two dictionaries without mutating inputs."""
    merged = copy.deepcopy(base)
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge_dicts(merged[key], val)
        else:
            merged[key] = copy.deepcopy(val)
    return merged


def merge_archetype_registries(*sources: Any) -> dict[str, dict[str, dict[str, Any]]]:
    """Merge categorized or flat archetype dictionaries in ascending precedence order."""
    registry: dict[str, dict[str, dict[str, Any]]] = {
        cat: copy.deepcopy(BUILTIN_ARCHETYPES.get(cat, {}))
        for cat in _KNOWN_CATEGORIES
    }
    for src in sources:
        if src is None:
            continue
        if not isinstance(src, dict):
            raise _cfg_error("'archetypes' muss ein Dict sein.")

        has_category_keys = any(k in {"objects", "rooms", "npcs", "shared"} for k in src)
        if has_category_keys:
            for key, bucket in src.items():
                if key not in {"objects", "rooms", "npcs", "shared"}:
                    if not isinstance(bucket, dict):
                        raise _cfg_error(f"Archetyp '{key}' muss ein Dict sein.")
                    registry["shared"][key] = deep_merge_dicts(
                        registry["shared"].get(key, {}), bucket
                    )
                    continue
                if not isinstance(bucket, dict):
                    raise _cfg_error(f"'archetypes.{key}' muss ein Dict sein.")
                for name, proto in bucket.items():
                    if not isinstance(name, str) or not name.strip() or not isinstance(proto, dict):
                        raise _cfg_error(
                            f"Archetyp '{key}.{name}' muss einen gültigen Namen und ein Dict besitzen."
                        )
                    registry[key][name] = deep_merge_dicts(
                        registry[key].get(name, {}), proto
                    )
        else:
            for name, proto in src.items():
                if not isinstance(name, str) or not name.strip() or not isinstance(proto, dict):
                    raise _cfg_error(
                        f"Archetyp '{name}' muss einen gültigen Namen und ein Dict besitzen."
                    )
                registry["shared"][name] = deep_merge_dicts(
                    registry["shared"].get(name, {}), proto
                )
    return registry


def _normalize_extends(raw: Any, context: str) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned:
            raise _cfg_error(f"{context}: 'extends' darf nicht leer sein.")
        return [cleaned]
    if isinstance(raw, list) and raw and all(isinstance(x, str) and bool(x.strip()) for x in raw):
        return [str(x).strip() for x in raw]
    raise _cfg_error(f"{context}: 'extends' muss ein String oder eine nicht-leere String-Liste sein.")


def _lookup_prototype(
    name: str,
    category: str,
    registry: dict[str, dict[str, dict[str, Any]]],
    context: str,
) -> dict[str, Any]:
    if name in registry.get(category, {}):
        return registry[category][name]
    if name in registry.get("shared", {}):
        return registry["shared"][name]
    raise _cfg_error(f"{context}: Unbekannter Archetyp '{name}' (Kategorie '{category}').")


def _resolve_prototype(
    name: str,
    category: str,
    registry: dict[str, dict[str, dict[str, Any]]],
    stack: tuple[str, ...],
    context: str,
) -> dict[str, Any]:
    if name in stack:
        cycle = " -> ".join([*stack, name])
        raise _cfg_error(f"{context}: Vererbungszyklus in Archetypen erkannt ({cycle}).")
    raw_proto = _lookup_prototype(name, category, registry, context)
    parent_names = _normalize_extends(raw_proto.get("extends"), f"Archetyp '{name}'")
    resolved: dict[str, Any] = {}
    for parent_name in parent_names:
        parent_dict = _resolve_prototype(
            parent_name,
            category,
            registry,
            (*stack, name),
            f"Archetyp '{name}'",
        )
        resolved = deep_merge_dicts(resolved, parent_dict)

    own_fields = {k: v for k, v in raw_proto.items() if k not in {"extends", "template"}}
    return deep_merge_dicts(resolved, own_fields)


def _expand_entity(
    entity: dict[str, Any],
    category: str,
    registry: dict[str, dict[str, dict[str, Any]]],
    context: str,
) -> dict[str, Any]:
    if "template" in entity and not isinstance(entity["template"], bool):
        raise _cfg_error(f"{context}: 'template' muss ein Boolean sein.")
    parent_names = _normalize_extends(entity.get("extends"), context)
    merged: dict[str, Any] = {}
    for parent_name in parent_names:
        resolved_parent = _resolve_prototype(parent_name, category, registry, (), context)
        merged = deep_merge_dicts(merged, resolved_parent)

    own_fields = {k: v for k, v in entity.items() if k not in {"extends", "template"}}
    return deep_merge_dicts(merged, own_fields)


def expand_config_archetypes(config: dict[str, Any]) -> dict[str, Any]:
    """Expand 'archetypes', 'template: True' prototypes, and 'extends' on rooms/objects/npcs."""
    registry = merge_archetype_registries(config.get("archetypes"))

    rooms = config.get("rooms", {})
    if isinstance(rooms, dict):
        kept_rooms: dict[str, Any] = {}
        for rid, room in rooms.items():
            if isinstance(room, dict) and room.get("template") is True:
                registry["rooms"][str(rid)] = copy.deepcopy(room)
            else:
                kept_rooms[str(rid)] = room
        config["rooms"] = {
            rid: (
                _expand_entity(room, "rooms", registry, f"Raum '{rid}'")
                if isinstance(room, dict)
                else room
            )
            for rid, room in kept_rooms.items()
        }

    objects = config.get("objects", {})
    if isinstance(objects, dict):
        kept_objects: dict[str, Any] = {}
        for oid, obj in objects.items():
            if isinstance(obj, dict) and obj.get("template") is True:
                registry["objects"][str(oid)] = copy.deepcopy(obj)
            else:
                kept_objects[str(oid)] = obj
        config["objects"] = {
            oid: (
                _expand_entity(obj, "objects", registry, f"Objekt '{oid}'")
                if isinstance(obj, dict)
                else obj
            )
            for oid, obj in kept_objects.items()
        }

    npcs = config.get("npcs", [])
    if isinstance(npcs, list):
        kept_npcs: list[Any] = []
        for idx, npc in enumerate(npcs):
            if isinstance(npc, dict) and npc.get("template") is True:
                tmpl_id = npc.get("id")
                if not isinstance(tmpl_id, str) or not tmpl_id.strip():
                    raise _cfg_error(f"NPC #{idx}: Template benötigt eine gültige 'id'.")
                registry["npcs"][tmpl_id] = copy.deepcopy(npc)
            else:
                kept_npcs.append(npc)
        config["npcs"] = [
            (
                _expand_entity(
                    npc,
                    "npcs",
                    registry,
                    f"NPC '{npc.get('id', f'#{idx}')}'",
                )
                if isinstance(npc, dict)
                else npc
            )
            for idx, npc in enumerate(kept_npcs)
        ]

    # Validate all declared archetypes (even if currently unreferenced)
    for cat in ("rooms", "objects", "npcs", "shared"):
        for proto_name in registry.get(cat, {}):
            _resolve_prototype(
                proto_name,
                cat,
                registry,
                (),
                f"Archetyp '{cat}.{proto_name}'",
            )

    return config
