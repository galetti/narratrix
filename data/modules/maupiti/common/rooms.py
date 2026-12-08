from __future__ import annotations

from engine.schema import RoomData

COMMON_ROOMS: dict[str, RoomData] = {
    "pier": {
        "id": "pier",
        "name": "Anlegestelle (Pier)",
        "img": "maupiti_pier",
        "img": "maupiti_pier",
        "desc": (
            "Verwitterte Holzplanken ächzen unter der Dünung von Zyklon Harry. "
            "Südlich liegt die Jacht Brisban vor Anker, westlich schaukelt der Fischkutter Bamboo. "
            "Im Norden führt ein sandiger Pfad zu Maguys Haus, während Küstenwege nach Osten und Südwesten abzweigen."
        ),
        "exits": {
            "north": "in_front_of_maguys",
            "south": "corridor",
            "west": "bruce_cabin",
            "east": "north_beach",
            "southwest": "south_beach",
        },
        "acoustics": {
            "in_front_of_maguys": 0.25,
            "corridor": 0.3,
            "bruce_cabin": 0.3,
        },
    },
    "corridor": {
        "id": "corridor",
        "name": "Korridor der Brisban",
        "img": "maupiti_corridor",
        "img": "maupiti_corridor",
        "desc": (
            "Ein schmaler, nach Teakholz und Salzwasser riechender Gang unter Deck der Brisban. "
            "Unter der Sitzbank liegt das Schiffszubehör. Türen führen in die Kabinen von Jérôme, Bob und Anton."
        ),
        "exits": {
            "north": "pier",
            "west": "jerome_cabin",
            "east": "bob_cabin",
            "south": "anton_cabin",
        },
        "acoustics": {
            "pier": 0.3,
            "jerome_cabin": 0.4,
            "bob_cabin": 0.4,
            "anton_cabin": 0.4,
        },
    },
    "jerome_cabin": {
        "id": "jerome_cabin",
        "name": "Jérômes Kabine",
        "img": "maupiti_jerome_cabin",
        "img": "maupiti_jerome_cabin",
        "desc": (
            "Deine bescheidene Passagierkabine auf der Brisban. "
            "Neben der Koje stehen eine {jerome_dresser} und ein kleiner {jerome_cupboard}."
        ),
        "exits": {"east": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "bob_cabin": {
        "id": "bob_cabin",
        "name": "Bobs Kabine",
        "desc": (
            "Die Kapitänskabine von Bob. Seekarten bedecken den Tisch, daneben stehen ein Schrank, eine Kommode und eine schwere Truhe."
        ),
        "exits": {"west": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "anton_cabin": {
        "id": "anton_cabin",
        "name": "Antons Kabine",
        "desc": (
            "Die enge Koje des Ersten Offiziers Anton. Ein Seesack lehnt am Schreibtisch, darüber hängt ein einfacher Wandschrank."
        ),
        "exits": {"north": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "bruce_cabin": {
        "id": "bruce_cabin",
        "name": "Kabine der Bamboo (Bruce)",
        "desc": (
            "Die verrauchte Kajüte von Kapitän Bruce. Auf dem Schreibtisch stapeln sich Papiere, "
            "im Norden und Süden liegen die Kojen von Roy und Chris. Eine steile Leiter führt hinab in den Laderaum."
        ),
        "exits": {
            "east": "pier",
            "north": "roy_cabin",
            "south": "chris_cabin",
            "down": "bamboo_hold",
        },
        "acoustics": {
            "pier": 0.3,
            "roy_cabin": 0.45,
            "chris_cabin": 0.45,
            "bamboo_hold": 0.35,
        },
    },
    "roy_cabin": {
        "id": "roy_cabin",
        "name": "Roys Kabine",
        "desc": (
            "Eine aufgeräumte Matrosenkoje auf der Bamboo. Ein kleines Bücherregal, eine Schublade und ein altes Radiogerät stehen bereit."
        ),
        "exits": {"south": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.45},
    },
    "chris_cabin": {
        "id": "chris_cabin",
        "name": "Chris' Kabine",
        "desc": (
            "Die Kabine von Chris riecht nach kaltem Tabak. In den Regalen und im kleinen Schrank herrscht penible Ordnung."
        ),
        "exits": {"north": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.45},
    },
    "bamboo_hold": {
        "id": "bamboo_hold",
        "name": "Laderaum der Bamboo",
        "desc": (
            "Halbdunkel zwischen feuchten Holzkisten und Dieselgeruch. Der Rumpf der Bamboo hat im Sturm sichtlich gelitten."
        ),
        "exits": {"up": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.35},
    },
    "in_front_of_maguys": {
        "id": "in_front_of_maguys",
        "name": "Vor Maguys Haus",
        "img": "maupiti_in_front_of_maguys",
        "img": "maupiti_in_front_of_maguys",
        "desc": (
            "Ein weiß getünchtes Kolonialhaus mit weitläufiger Veranda, umgeben von raschelnden Palmen. "
            "Im Norden liegt der Eingang zum Salon, östlich der Garten, westlich der Weg zu Justes Hütte und im Nordwesten der Gezeitenteich."
        ),
        "exits": {
            "south": "pier",
            "north": "saloon",
            "east": "garden",
            "west": "in_front_of_justes",
            "northwest": "pond",
        },
        "acoustics": {
            "saloon": 0.3,
            "garden": 0.3,
            "pier": 0.25,
        },
    },
    "saloon": {
        "id": "saloon",
        "name": "Salon bei Maguy",
        "img": "maupiti_saloon",
        "img": "maupiti_saloon",
        "desc": (
            "Das Herz des Gästehauses: polierte Holzdielen, ein altes {saloon_piano} mit einem Wandnetz, "
            "und eine große {saloon_plant} in der Ecke. Türen führen in die Küche sowie in die Zimmer von "
            "Maguy ({maguy_door}), Marie ({marie_door}), Anita ({anita_door}), Sue ({sue_door}) und Lucie ({lucie_door})."
        ),
        "exits": {
            "south": "in_front_of_maguys",
            "west": "kitchen",
            "north": "maguy_room",
            "northeast": "marie_room",
            "east": "anita_room",
            "southeast": "sue_room",
            "northwest": "lucie_room",
        },
        "acoustics": {
            "in_front_of_maguys": 0.3,
            "kitchen": 0.65,
            "maguy_room": 0.55,
            "marie_room": 0.55,
            "anita_room": 0.55,
            "sue_room": 0.55,
            "lucie_room": 0.4,
        },
    },
    "kitchen": {
        "id": "kitchen",
        "name": "Küche",
        "img": "maupiti_kitchen",
        "img": "maupiti_kitchen",
        "desc": (
            "Es duftet nach Gewürzen und starkem Kaffee. Auf dem Küchentisch steht ein {kitchen_ashtray}, "
            "ein {kitchen_cupboard} birgt Geschirr und Hausmittel, und vor dem Fenster hängt ein langer {kitchen_curtain}."
        ),
        "exits": {"east": "saloon"},
        "acoustics": {"saloon": 0.65},
    },
    "maguy_room": {
        "id": "maguy_room",
        "name": "Maguys Zimmer",
        "desc": (
            "Ein ordentliches Schlafzimmer mit schwerem {maguy_bed}, einem Ölgemälde an der Wand "
            "und einer Kommode neben dem Nachttisch. Durch {maguy_door} gelangt man in den Salon."
        ),
        "exits": {"south": "saloon"},
        "acoustics": {"saloon": 0.55},
    },
    "marie_room": {
        "id": "marie_room",
        "name": "Maries Zimmer",
        "img": "maupiti_marie_room",
        "img": "maupiti_marie_room",
        "desc": (
            "Maries Zimmer wirkt still und geheimnisvoll. Neben dem {marie_bed} stehen eine Kommode mit einer {marie_teacup}, "
            "ein großes {marie_aquarium}, ein {marie_bookshelf} und das {marie_window}. Eine Diele unter dem Bett wirkt {marie_floorboard}."
        ),
        "exits": {"southwest": "saloon"},
        "acoustics": {"saloon": 0.55, "anita_room": 0.45},
    },
    "anita_room": {
        "id": "anita_room",
        "name": "Anitas Zimmer",
        "img": "maupiti_anita_room",
        "img": "maupiti_anita_room",
        "desc": (
            "Politische Plakate hängen über dem {anita_bed}. Eine Kommode und eine Vase auf dem Schrank stehen an der Wand. "
            "Durch {anita_door} geht es zurück in den Salon."
        ),
        "exits": {"west": "saloon"},
        "acoustics": {"saloon": 0.55, "marie_room": 0.45, "sue_room": 0.45},
    },
    "sue_room": {
        "id": "sue_room",
        "name": "Sues Zimmer",
        "desc": (
            "Ein helles Zimmer mit einem {sue_bed}, einem Blumentopf auf der Fensterbank und einer Kommode. "
            "Durch {sue_door} erreicht man den Salon."
        ),
        "exits": {"northwest": "saloon"},
        "acoustics": {"saloon": 0.55, "anita_room": 0.45},
    },
    "lucie_room": {
        "id": "lucie_room",
        "name": "Lucies Zimmer",
        "desc": (
            "Ein verlassenes, staubiges Gästezimmer. Das Bett ist gemacht, nur ein schwacher Tabakgeruch hängt in der Luft. "
            "Durch {lucie_door} gelangt man in den Salon."
        ),
        "exits": {"southeast": "saloon"},
        "acoustics": {"saloon": 0.4},
    },
    "garden": {
        "id": "garden",
        "name": "Garten",
        "desc": (
            "Üppige tropische Pflanzen säumen einen gepflasterten Weg mit einer losen Steinplatte und einem großen Blumentopf."
        ),
        "exits": {"west": "in_front_of_maguys"},
        "acoustics": {"in_front_of_maguys": 0.3},
    },
    "north_beach": {
        "id": "north_beach",
        "name": "Nordstrand",
        "img": "maupiti_north_beach",
        "img": "maupiti_north_beach",
        "desc": (
            "Weißer Korallensand und schroffe Felsen, an denen die Brandung schäumt. "
            "Im flachen Wasser liegen Justes ausgelegte Fischernetze."
        ),
        "exits": {
            "west": "pier",
            "south": "in_front_of_justes",
        },
        "acoustics": {"pier": 0.2, "in_front_of_justes": 0.25},
    },
    "south_beach": {
        "id": "south_beach",
        "name": "Südstrand",
        "desc": (
            "Ein einsamer Küstenabschnitt voller Treibholz und alter Palmstümpfe. Der Wind heult über die Dünen."
        ),
        "exits": {
            "northeast": "pier",
            "west": "well",
        },
        "acoustics": {"well": 0.2},
    },
    "in_front_of_justes": {
        "id": "in_front_of_justes",
        "name": "Vor Justes Hütte",
        "desc": (
            "Eine schlichte Fischerhütte aus Palmwedeln und Treibholz. Neben dem Eingang steht eine alte Holzkiste. "
            "Nach Norden geht es zum Nordstrand, nach Süden zum Brunnen."
        ),
        "exits": {
            "north": "north_beach",
            "east": "in_front_of_maguys",
            "west": "juste_hut",
            "south": "well",
        },
        "acoustics": {"juste_hut": 0.5, "north_beach": 0.25, "well": 0.25},
    },
    "juste_hut": {
        "id": "juste_hut",
        "name": "Justes Hütte",
        "desc": (
            "Im Inneren riecht es nach getrocknetem Fisch und Kerzenwachs. "
            "Ein einfaches Lager, ein Vorratsschrank und eine Kiste voller Flaschen stehen an der Wand."
        ),
        "exits": {"east": "in_front_of_justes"},
        "acoustics": {"in_front_of_justes": 0.5},
    },
    "pond": {
        "id": "pond",
        "name": "Gezeitenteich",
        "desc": (
            "Eine felsige Lagune zwischen den Mangroven. Das Wasser ({pond_water}) steigt und fällt im Takt der Gezeiten."
        ),
        "exits": {
            "southeast": "in_front_of_maguys",
            "west": "well",
        },
        "acoustics": {"well": 0.25},
    },
    "well": {
        "id": "well",
        "name": "Alter Brunnen",
        "desc": (
            "Ein moosbewachsener Steinbrunnen auf einer Lichtung. Ein dunkler {well_shaft} führt tief in den Fels hinab."
        ),
        "exits": {
            "north": "in_front_of_justes",
            "east": "pond",
            "southeast": "south_beach",
            "down": "in_the_well",
        },
        "acoustics": {"in_front_of_justes": 0.25, "in_the_well": 0.4},
    },
    "in_the_well": {
        "id": "in_the_well",
        "name": "Im Brunnen",
        "desc": (
            "Feuchte Steinwände umschließen ein klares Wasserbecken am Fuß des Schachts. "
            "Im Norden führt ein versteinerter Durchgang ({pirate_cave_door}) weiter in die Tiefe."
        ),
        "exits": {
            "up": "well",
            "north": "pirate_cave",
        },
        "acoustics": {"well": 0.4, "pirate_cave": 0.35},
    },
    "pirate_cave": {
        "id": "pirate_cave",
        "name": "Piratenhöhle",
        "desc": (
            "Eine uralte Tropfsteinhöhle mit verwitterten Reliefs und einer riesigen {pirate_vase} in der Ecke."
        ),
        "exits": {"south": "in_the_well"},
        "acoustics": {"in_the_well": 0.35},
    },
}
