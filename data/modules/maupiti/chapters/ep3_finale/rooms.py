from __future__ import annotations

from data.modules.maupiti.common.rooms import COMMON_ROOMS
from engine.schema import RoomData

ROOMS: dict[str, RoomData] = {
    "saloon": {
        **COMMON_ROOMS["saloon"],
        "img_variants": [
            {
                "condition": {
                    "type": "any",
                    "conditions": [
                        {"type": "time_of_day", "phase": "dark"},
                        {"type": "knowledge", "value": "ep3_parlor_assembled"},
                    ],
                },
                "img": "maupiti_saloon_night",
                "priority": 10,
            },
        ],
        "desc": (
            "Das Herz des Gästehauses: polierte Holzdielen, ein altes {saloon_piano} mit einem Wandnetz, "
            "eine große {saloon_plant} in der Ecke und auf dem Tisch eine bauchige {saloon_lamp}. Im Süden führt die schwere {saloon_front_door} "
            "auf die Veranda, während Innentüren in die Küche sowie in die Zimmer von "
            "Maguy ({maguy_door}), Marie ({marie_door}), Anita ({anita_door}), Sue ({sue_door}) und Lucie ({lucie_door}) führen."
        ),
        "dark_desc": (
            "Im sturmgepeitschten Salon sind die Lampen erloschen; nur der schwache Docht der {saloon_lamp} "
            "auf dem Tisch glimmt im Zugwind. Schemenhaft drängen sich alle Überlebenden rund um dich, während "
            "draußen der Zyklon gegen die verriegelte Verandatür hämmert."
        ),
        "desc_addons": [
            {
                "condition": {"type": "knowledge", "value": "ep3_parlor_assembled"},
                "text": "Alle Überlebenden der Insel haben sich im Schein der Petroleumlampen im Salon versammelt.",
            },
            {
                "condition": {"type": "object_state", "item": "saloon_front_door", "is_locked": True},
                "text": "Der schwere Eisenriegel der Verandatür ist vorgeschoben, während draußen der Zyklon tobt.",
            },
            {
                "condition": {
                    "type": "any",
                    "conditions": [
                        {"type": "knowledge", "value": "ep3_case_solved_perfect"},
                        {"type": "knowledge", "value": "ep3_case_solved_partial"},
                    ],
                },
                "text": "Nach dem Urteil liegt gespannte Erleichterung über dem Raum; draußen lässt das Unwetter nach.",
            },
        ],
    },
    "juste_hut": {
        **COMMON_ROOMS["juste_hut"],
        "desc_addons": [
            {
                "condition": {"type": "item_location", "item": "juste_body", "location": "juste_hut"},
                "text": "Neben dem einfachen Lager liegt abgedeckt die {juste_body}; die Hütte ist ein kalter Tatort.",
            },
        ],
    },
    "south_beach": {
        **COMMON_ROOMS["south_beach"],
        "desc_addons": [
            {
                "condition": {"type": "item_location", "item": "lucie_body", "location": "south_beach"},
                "text": "Am Spülsaum der Brandung liegt halb im Sand eine {lucie_body}.",
            },
        ],
    },
    "pirate_cave": {
        **COMMON_ROOMS["pirate_cave"],
        "img_variants": [
            {
                "condition": {"type": "knowledge", "value": "ep3_pirate_cache_opened"},
                "img": "maupiti_pirate_cave_open",
                "priority": 20,
            },
        ],
        "desc": (
            "Eine uralte Tropfsteinhöhle mit verwitterten Reliefs ({pirate_reliefs}), einer steinernen Waage "
            "({pirate_scale}), einem eingelassenen Piratenversteck ({pirate_cache}) und einer riesigen "
            "{pirate_vase} in der Ecke."
        ),
        "desc_addons": [
            {
                "condition": {"type": "knowledge", "value": "ep3_pirate_cache_opened"},
                "text": "Die schwere Eisenklappe des Piratenverstecks steht offen und gibt den Blick in das Felsfach frei.",
            },
        ],
    },
}
