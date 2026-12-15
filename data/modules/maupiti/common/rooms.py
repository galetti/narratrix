from __future__ import annotations

from engine.schema import RoomData

COMMON_ROOMS: dict[str, RoomData] = {
    "pier": {
        "id": "pier",
        "name": "Anlegestelle (Pier)",
        "img": "maupiti_pier",
        "outdoor": True,
        "desc": (
            "Verwitterte Holzplanken ächzen unter der Dünung von Zyklon Harry. "
            "Südlich liegt die Jacht Brisban vor Anker, westlich schaukelt der Fischkutter Bamboo. "
            "Im Norden führt ein sandiger Pfad zu Maguys Haus, im Osten zweigt ein Weg in Maguys Garten ab."
        ),
        "exits": {
            "north": "in_front_of_maguys",
            "south": "corridor",
            "west": "bruce_cabin",
            "east": "garden",
        },
        "acoustics": {
            "in_front_of_maguys": 0.25,
            "corridor": 0.3,
            "bruce_cabin": 0.3,
            "garden": 0.25,
        },
    },
    "corridor": {
        "id": "corridor",
        "name": "Korridor der Brisban",
        "img": "maupiti_corridor",
        "desc": (
            "Ein schmaler, nach Teakholz und Salzwasser riechender Gang unter Deck der Brisban. "
            "Unter der Sitzbank liegt das Schiffszubehör. Türen führen in die Kabinen von Jérôme, Bob und Anton. "
            "Eine schmale Treppe führt hinab in den Maschinenraum."
        ),
        "exits": {
            "north": "pier",
            "west": "jerome_cabin",
            "east": "bob_cabin",
            "south": "anton_cabin",
            "down": "machine_room",
        },
        "acoustics": {
            "pier": 0.3,
            "jerome_cabin": 0.4,
            "bob_cabin": 0.4,
            "anton_cabin": 0.4,
            "machine_room": 0.35,
        },
    },
    "machine_room": {
        "id": "machine_room",
        "name": "Maschinenraum der Brisban",
        "img": "maupiti_machine_room",
        "desc": (
            "Ein enger, heißer Maschinenraum unter Deck. Über dir verlaufen ölige Rohre, "
            "in der Mitte dröhnt der {machine_engine}. Eine schmale Treppe führt hinauf in den Korridor."
        ),
        "exits": {"up": "corridor"},
        "acoustics": {"corridor": 0.35},
    },
    "jerome_cabin": {
        "id": "jerome_cabin",
        "name": "Jérômes Kabine",
        "img": "maupiti_jerome_cabin",
        "desc": (
            "Deine bescheidene Passagierkabine auf der Brisban. "
            "Neben der Koje stehen ein {jerome_dresser} und ein kleiner {jerome_cupboard}."
        ),
        "exits": {"east": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "bob_cabin": {
        "id": "bob_cabin",
        "name": "Bobs Kabine",
        "img": "maupiti_bob_cabin",
        "desc": (
            "Die Kapitänskabine von Bob. Seekarten bedecken den Tisch, daneben stehen ein Schrank, eine Kommode und eine schwere Truhe."
        ),
        "exits": {"west": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "anton_cabin": {
        "id": "anton_cabin",
        "name": "Antons Kabine",
        "img": "maupiti_anton_cabin",
        "desc": (
            "Die enge Koje des Ersten Offiziers Anton. Ein Seesack lehnt am Schreibtisch, darüber hängt ein einfacher Wandschrank."
        ),
        "exits": {"north": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "bruce_cabin": {
        "id": "bruce_cabin",
        "name": "Kabine der Bamboo (Bruce)",
        "img": "maupiti_bruce_cabin",
        "desc": (
            "Die verrauchte Kajüte von Kapitän Bruce. Auf dem Schreibtisch stapeln sich Papiere, "
            "im Westen und Südwesten liegen die Kojen von Roy und Chris. Eine steile Leiter führt hinab in den Laderaum."
        ),
        "exits": {
            "east": "pier",
            "west": "roy_cabin",
            "southwest": "chris_cabin",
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
        "img": "maupiti_roy_cabin",
        "desc": (
            "Eine aufgeräumte Matrosenkoje auf der Bamboo. Ein kleines Bücherregal, eine Schublade und ein altes Radiogerät stehen bereit."
        ),
        "exits": {"east": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.45},
    },
    "chris_cabin": {
        "id": "chris_cabin",
        "name": "Chris' Kabine",
        "img": "maupiti_chris_cabin",
        "desc": (
            "Die Kabine von Chris riecht nach kaltem Tabak. In den Regalen und im kleinen Schrank herrscht penible Ordnung."
        ),
        "exits": {"northeast": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.45},
    },
    "bamboo_hold": {
        "id": "bamboo_hold",
        "name": "Laderaum der Bamboo",
        "img": "maupiti_bamboo_hold",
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
        "outdoor": True,
        "desc": (
            "Ein weiß getünchtes Kolonialhaus mit weitläufiger Veranda, umgeben von raschelnden Palmen. "
            "Im Norden liegt der Eingang zum Salon, südöstlich der Garten und westlich der Weg zu Justes Hütte."
        ),
        "exits": {
            "south": "pier",
            "north": "saloon",
            "southeast": "garden",
            "west": "in_front_of_justes",
        },
        "acoustics": {
            "saloon": 0.3,
            "garden": 0.3,
            "pier": 0.25,
            "in_front_of_justes": 0.25,
        },
    },
    "saloon": {
        "id": "saloon",
        "name": "Salon bei Maguy",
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
        "img": "maupiti_maguy_room",
        "desc": (
            "Ein ordentliches Schlafzimmer: Dort stehen {maguy_bed}, ein {maguy_painting} an der Wand, "
            "eine Kommode und ein {maguy_nightstand} mit einer {maguy_lamp}. "
            "Durch {maguy_door} gelangst du in den Salon."
        ),
        "exits": {"south": "saloon"},
        "acoustics": {"saloon": 0.55},
    },
    "marie_room": {
        "id": "marie_room",
        "name": "Maries Zimmer",
        "img": "maupiti_marie_room",
        "desc": (
            "Maries Zimmer wirkt still und geheimnisvoll. Neben {marie_bed} stehen eine Kommode, "
            "ein großes {marie_aquarium}, ein {marie_bookshelf} und ein eingeschlagenes {marie_window}. Unter dem Bett fällt dir eine lockere {marie_floorboard} auf."
        ),
        "exits": {"southwest": "saloon"},
        "acoustics": {"saloon": 0.55, "anita_room": 0.45},
    },
    "anita_room": {
        "id": "anita_room",
        "name": "Anitas Zimmer",
        "img": "maupiti_anita_room",
        "desc": (
            "Politische Plakate hängen über {anita_bed}. Eine Kommode und eine Vase auf dem Schrank stehen an der Wand. "
            "Durch {anita_door} geht es zurück in den Salon."
        ),
        "exits": {"west": "saloon"},
        "acoustics": {"saloon": 0.55, "marie_room": 0.45, "sue_room": 0.45},
    },
    "sue_room": {
        "id": "sue_room",
        "name": "Sues Zimmer",
        "img": "maupiti_sue_room",
        "desc": (
            "Ein helles Zimmer mit {sue_bed}, einem Blumentopf auf der Fensterbank und einer Kommode. "
            "Durch {sue_door} erreichst du den Salon."
        ),
        "exits": {"northwest": "saloon"},
        "acoustics": {"saloon": 0.55, "anita_room": 0.45},
    },
    "lucie_room": {
        "id": "lucie_room",
        "name": "Lucies Zimmer",
        "img": "maupiti_lucie_room",
        "desc": (
            "Ein verlassenes, staubiges Gästezimmer. Das Bett ist gemacht, nur ein schwacher Tabakgeruch hängt in der Luft. "
            "Durch {lucie_door} gelangst du in den Salon."
        ),
        "exits": {"southeast": "saloon"},
        "acoustics": {"saloon": 0.4},
    },
    "garden": {
        "id": "garden",
        "name": "Garten",
        "img": "maupiti_garden",
        "outdoor": True,
        "desc": (
            "Üppige tropische Pflanzen säumen einen gepflasterten Weg mit einer losen Steinplatte und einem großen Blumentopf. "
            "Im Westen liegt der Pier, im Nordwesten Maguys Veranda, während Küstenpfade nach Nordosten zum Nordstrand und nach Osten zum Südstrand führen."
        ),
        "exits": {
            "west": "pier",
            "northwest": "in_front_of_maguys",
            "northeast": "north_beach",
            "east": "south_beach",
        },
        "acoustics": {
            "pier": 0.25,
            "in_front_of_maguys": 0.3,
            "north_beach": 0.2,
            "south_beach": 0.2,
        },
    },
    "north_beach": {
        "id": "north_beach",
        "name": "Nordstrand",
        "img": "maupiti_north_beach",
        "outdoor": True,
        "desc": (
            "Weißer Korallensand und schroffe Felsen, an denen die Brandung schäumt. "
            "Im flachen Wasser liegen Justes ausgelegte Fischernetze. Nach Südwesten geht es in Maguys Garten, nach Süden zum Südstrand."
        ),
        "exits": {
            "southwest": "garden",
            "south": "south_beach",
        },
        "acoustics": {"garden": 0.2, "south_beach": 0.25},
    },
    "south_beach": {
        "id": "south_beach",
        "name": "Südstrand",
        "outdoor": True,
        "img": "maupiti_south_beach",
        "desc": (
            "Ein einsamer Küstenabschnitt voller Treibholz und alter Palmstümpfe. Der Wind heult über die Dünen. "
            "Im Westen liegt Maguys Garten, im Norden der Nordstrand."
        ),
        "exits": {
            "west": "garden",
            "north": "north_beach",
        },
        "acoustics": {"garden": 0.2, "north_beach": 0.25},
    },
    "in_front_of_justes": {
        "id": "in_front_of_justes",
        "name": "Vor Justes Hütte",
        "outdoor": True,
        "img": "maupiti_in_front_of_justes",
        "desc": (
            "Eine schlichte Fischerhütte aus Palmwedeln und Treibholz. Neben dem Eingang steht eine alte Holzkiste. "
            "Im Osten liegt Maguys Haus, im Nordwesten schimmert der Gezeitenteich."
        ),
        "exits": {
            "east": "in_front_of_maguys",
            "west": "juste_hut",
            "northwest": "pond",
        },
        "acoustics": {"juste_hut": 0.5, "in_front_of_maguys": 0.25, "pond": 0.25},
    },
    "juste_hut": {
        "id": "juste_hut",
        "name": "Justes Hütte",
        "img": "maupiti_juste_hut",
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
        "outdoor": True,
        "img": "maupiti_pond",
        "desc": (
            "Eine felsige Lagune zwischen den Mangroven. Das Wasser ({pond_water}) steigt und fällt im Takt der Gezeiten. "
            "Südöstlich liegt Justes Hütte, westlich führt ein Pfad zum alten Brunnen."
        ),
        "exits": {
            "southeast": "in_front_of_justes",
            "west": "well",
        },
        "acoustics": {"in_front_of_justes": 0.25, "well": 0.25},
    },
    "well": {
        "id": "well",
        "name": "Alter Brunnen",
        "outdoor": True,
        "img": "maupiti_well",
        "desc": (
            "Ein moosbewachsener Steinbrunnen auf einer Lichtung. Ein dunkler {well_shaft} führt tief in den Fels hinab. "
            "Im Osten glitzert der Gezeitenteich."
        ),
        "exits": {
            "east": "pond",
            "down": "in_the_well",
        },
        "acoustics": {"pond": 0.25, "in_the_well": 0.4},
    },
    "in_the_well": {
        "id": "in_the_well",
        "name": "Im Brunnen",
        "img": "maupiti_in_the_well",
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
        "img": "maupiti_pirate_cave",
        "desc": (
            "Eine uralte Tropfsteinhöhle mit verwitterten Reliefs und einer riesigen {pirate_vase} in der Ecke."
        ),
        "exits": {"south": "in_the_well"},
        "acoustics": {"in_the_well": 0.35},
    },
}
