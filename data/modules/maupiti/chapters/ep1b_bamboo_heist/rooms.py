from __future__ import annotations

from data.modules.maupiti.common.rooms import COMMON_ROOMS
from engine.schema import RoomData

ROOMS: dict[str, RoomData] = {
    "pier": {
        **COMMON_ROOMS["pier"],
        "desc": (
            "Verwitterte Holzplanken ächzen unter der Dünung in der Bucht von Maupiti. "
            "Südlich liegt die Jacht Brisban vor Anker, westlich schaukelt der Fischkutter Bamboo mit seiner {bruce_cabin_door}, "
            "einem angelaufenen {roy_porthole} am Rumpf und einer alten {bamboo_ship_bell} am Poller. "
            "Im Norden führt ein sandiger Pfad zu Maguys Haus, im Osten zweigt ein Weg in Maguys Garten ab."
        ),
    },
    "bamboo_hold": {
        **COMMON_ROOMS["bamboo_hold"],
        "desc": (
            "Halbdunkel zwischen feuchten Holzkisten und Dieselgeruch. Der Rumpf der Bamboo hat im Sturm sichtlich gelitten; "
            "zwischen den Spanten fällt dir eine rostige {bamboo_hold_hatch} auf, und eine steile Leiter führt zurück hinauf."
        ),
        "desc_addons": [
            {
                "condition": {"type": "item_location", "item": "bamboo_crowbar", "location": "bamboo_hold"},
                "text": "Neben den Kisten lehnt ein schweres {bamboo_crowbar}.",
            },
        ],
    },
    "roy_cabin": {
        **COMMON_ROOMS["roy_cabin"],
        "desc": (
            "Eine aufgeräumte Matrosenkoje auf der Bamboo. Ein kleines Bücherregal, eine Schublade und ein altes Radiogerät stehen bereit; "
            "eine schmale {bamboo_hold_hatch} führt hinab in den Laderaum, ein angelaufenes {roy_porthole} blickt hinaus zum Pier, "
            "und {roy_cabin_door} führt in Bruces Kajüte."
        ),
    },
}
