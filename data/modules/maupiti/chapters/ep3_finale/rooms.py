from __future__ import annotations

from data.modules.maupiti.common.rooms import COMMON_ROOMS
from engine.schema import RoomData

ROOMS: dict[str, RoomData] = {
    "saloon": {
        **COMMON_ROOMS["saloon"],
        "desc": (
            "Das Herz des Gästehauses: polierte Holzdielen, ein altes {saloon_piano} mit einem Wandnetz, "
            "und eine große {saloon_plant} in der Ecke. Im Süden führt die schwere {saloon_front_door} "
            "auf die Veranda, während Innentüren in die Küche sowie in die Zimmer von "
            "Maguy ({maguy_door}), Marie ({marie_door}), Anita ({anita_door}), Sue ({sue_door}) und Lucie ({lucie_door}) führen."
        ),
    },
    "pirate_cave": {
        **COMMON_ROOMS["pirate_cave"],
        "desc": (
            "Eine uralte Tropfsteinhöhle mit verwitterten Reliefs ({pirate_reliefs}), einer steinernen Waage "
            "({pirate_scale}), einem eingelassenen Piratenversteck ({pirate_cache}) und einer riesigen "
            "{pirate_vase} in der Ecke."
        ),
    },
}
