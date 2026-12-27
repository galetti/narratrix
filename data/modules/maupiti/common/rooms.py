from __future__ import annotations

from engine.schema import RoomData

COMMON_ROOMS: dict[str, RoomData] = {
    "pier": {
        "id": "pier",
        "name": "Anlegestelle (Pier)",
        "img": "maupiti_pier",
        "outdoor": True,
        "desc": (
            "Verwitterte Holzplanken ächzen unter der Dünung in der Bucht von Maupiti. "
            "Südlich liegt die Jacht Brisban vor Anker, westlich schaukelt der Fischkutter Bamboo mit seiner {bruce_cabin_door} und einem angelaufenen {roy_porthole} am Rumpf. "
            "Im Norden führt ein sandiger Pfad zu Maguys Haus, im Osten zweigt ein Weg in Maguys Garten ab."
        ),
        "desc_addons": [
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Schwerer Sturm peitscht Gischt über den Pier, sodass die Taue der Schiffe bedrohlich knarren.",
            },
            {
                "condition": {"type": "weather", "value": "rain"},
                "text": "Regen prasselt auf die feuchten Planken und lässt das Meer grau schimmern.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "In der Dunkelheit zeichnen sich nur die Umrisse der beiden Schiffsrümpfe vor den trüben Positionslichtern ab.",
            },
        ],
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
            "Unter der Sitzbank liegt das Schiffszubehör. Türen führen in die Kabinen von Jérôme ({jerome_cabin_door}), Bob ({bob_cabin_door}) und Anton ({anton_cabin_door}). "
            "Nach Norden führt der Niedergang hinaus an den Pier, eine schmale Treppe hinab in den Maschinenraum."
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
            "Neben der Koje stehen ein {jerome_dresser} und ein kleiner {jerome_cupboard}. "
            "Durch {jerome_cabin_door} gelangst du in den Korridor."
        ),
        "desc_addons": [
            {
                "condition": {"type": "item_location", "item": "storm_lantern", "location": "jerome_cabin"},
                "text": "Neben der Koje steht eine robuste {storm_lantern}.",
            },
        ],
        "exits": {"east": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "bob_cabin": {
        "id": "bob_cabin",
        "name": "Bobs Kabine",
        "img": "maupiti_bob_cabin",
        "owner": "bob",
        "private": True,
        "owner_caught_msg": "{npc} tritt zwischen dich und {target}: „Jérôme, Sie sind mein Freund – durchsuchen Sie nicht heimlich meine Kabine!“",
        "on_owner_caught": {"type": "learn", "fact": "maupiti_caught_by_bob"},
        "desc": (
            "Die Kapitänskabine von Bob. Seekarten bedecken den Tisch, daneben stehen ein Schrank, eine Kommode und eine schwere Truhe. "
            "{bob_cabin_door} führt hinaus in den Korridor."
        ),
        "exits": {"west": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "anton_cabin": {
        "id": "anton_cabin",
        "name": "Antons Kabine",
        "img": "maupiti_anton_cabin",
        "owner": "anton",
        "private": True,
        "owner_caught_msg": "{npc} verschränkt die Arme vor {target}: „Solange ich in meiner Kajüte bin, schnüffelt hier niemand herum, Monsieur.“",
        "desc": (
            "Die enge Koje des Ersten Offiziers Anton. Ein Seesack lehnt am Schreibtisch, darüber hängt ein einfacher Wandschrank. "
            "{anton_cabin_door} führt zurück in den Korridor."
        ),
        "exits": {"north": "corridor"},
        "acoustics": {"corridor": 0.4},
    },
    "bruce_cabin": {
        "id": "bruce_cabin",
        "name": "Kabine der Bamboo (Bruce)",
        "img": "maupiti_bruce_cabin",
        "owner": "bruce",
        "private": True,
        "owner_caught_msg": "{npc} fährt dich heiser an: „Finger weg von {target}! Das hier ist meine Kajüte, klar?!“",
        "desc": (
            "Die verrauchte Kajüte von Kapitän Bruce, erreichbar durch die {bruce_cabin_door} vom Pier. Auf dem Schreibtisch stapeln sich Papiere, "
            "während {roy_cabin_door} im Westen und {chris_cabin_door} im Südwesten zu den Kojen von Roy und Chris führen. Eine steile Leiter führt hinab in den Laderaum."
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
        "owner": "roy",
        "private": True,
        "owner_caught_msg": "{npc} packt dich hart am Revers und drängt dich von {target} weg: „Raus aus meiner Koje, Schnüffler!“",
        "on_owner_caught": [
            {"type": "learn", "fact": "maupiti_caught_by_roy"},
            {"type": "update_object", "target": "roy_drawer", "updates": {"is_open": False}},
            {"type": "move_player", "room": "bruce_cabin"},
        ],
        "desc": (
            "Eine aufgeräumte Matrosenkoje auf der Bamboo. Ein kleines Bücherregal, eine Schublade und ein altes Radiogerät stehen bereit; "
            "ein angelaufenes {roy_porthole} blickt hinaus zum Pier, und {roy_cabin_door} führt in Bruces Kajüte."
        ),
        "exits": {"east": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.45},
    },
    "chris_cabin": {
        "id": "chris_cabin",
        "name": "Chris' Kabine",
        "img": "maupiti_chris_cabin",
        "owner": "chris",
        "private": True,
        "owner_caught_msg": "{npc} lehnt sich ruhig gegen den Türrahmen: „Bitte lassen Sie {target} unberührt, Monsieur Lange.“",
        "on_owner_caught": {"type": "learn", "fact": "maupiti_caught_by_chris"},
        "desc": (
            "Die Kabine von Chris riecht nach kaltem Tabak. In den Regalen und im kleinen Schrank herrscht penible Ordnung. "
            "Durch {chris_cabin_door} gelangst du zurück in Bruces Kajüte."
        ),
        "exits": {"northeast": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.45},
    },
    "bamboo_hold": {
        "id": "bamboo_hold",
        "name": "Laderaum der Bamboo",
        "img": "maupiti_bamboo_hold",
        "dark": True,
        "dark_desc": (
            "Unter Deck der Bamboo herrscht pechschwarze Finsternis. Ohne eine leuchtende Laterne "
            "tastest du dich zwischen klammen Planken und schweren Kisten nur blind voran."
        ),
        "desc": (
            "Halbdunkel zwischen feuchten Holzkisten und Dieselgeruch. Der Rumpf der Bamboo hat im Sturm sichtlich gelitten. "
            "Eine steile Leiter führt zurück hinauf in Bruces Kajüte."
        ),
        "exits": {"up": "bruce_cabin"},
        "acoustics": {"bruce_cabin": 0.35},
    },
    "in_front_of_maguys": {
        "id": "in_front_of_maguys",
        "name": "Vor Maguys Haus",
        "img": "maupiti_in_front_of_maguys",
        "img_variants": [
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "img": "maupiti_in_front_of_maguys_storm",
                "priority": 20,
            },
        ],
        "outdoor": True,
        "desc": (
            "Ein weiß getünchtes Kolonialhaus mit weitläufiger Veranda und klarem {kitchen_window}, umgeben von Palmen. "
            "Im Norden liegt der Eingang zum Salon, südöstlich der Garten und westlich der Weg zu Justes Hütte."
        ),
        "desc_addons": [
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Die Palmen biegen sich unter heftigen Sturmböen und schlagen gegen das Verandadach.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Durch die Fensterläden des Hauses fällt warmes Petroleumlicht auf die schattige Veranda.",
            },
        ],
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
        "img_variants": [
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "img": "maupiti_saloon_night",
                "priority": 10,
            },
        ],
        "desc": (
            "Das Herz des Gästehauses: polierte Holzdielen, ein altes {saloon_piano} mit einem Wandnetz, "
            "eine große {saloon_plant} in der Ecke und auf dem Tisch eine bauchige {saloon_lamp}. Türen führen in die Küche sowie in die Zimmer von "
            "Maguy ({maguy_door}), Marie ({marie_door}), Anita ({anita_door}), Sue ({sue_door}) und Lucie ({lucie_door})."
        ),
        "desc_addons": [
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Petroleumlampen werfen lange, unruhige Schatten über die dunklen Holzdielen.",
            },
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Draußen rüttelt der Sturm hörbar an den Fensterläden und der Verandatür.",
            },
        ],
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
            "Eine aufgeräumte Tropenküche mit robustem Tisch. Ein {kitchen_cupboard} birgt Geschirr "
            "und Hausmittel, und vor dem {kitchen_window} zur Veranda hängt ein langer {kitchen_curtain}."
        ),
        "desc_addons": [
            {
                "condition": {"type": "time_of_day", "phase": "day"},
                "text": "Es duftet nach Gewürzen und frisch aufgebrühtem Kaffee.",
            },
            {
                "condition": {"type": "item_location", "item": "kitchen_ashtray", "location": "kitchen"},
                "text": "Auf dem Küchentisch steht ein schwerer {kitchen_ashtray}.",
            },
        ],
        "exits": {"east": "saloon"},
        "acoustics": {"saloon": 0.65},
    },
    "maguy_room": {
        "id": "maguy_room",
        "name": "Maguys Zimmer",
        "img": "maupiti_maguy_room",
        "owner": "maguy",
        "private": True,
        "owner_caught_msg": "{npc} zieht erschrocken die Stirn kraus: „Monsieur Lange! {target} geht wirklich niemanden etwas an, wenn ich hier bin!“",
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
            "ein großes {marie_aquarium}, ein {marie_bookshelf} und {marie_window} mit eingeschlagener Scheibe. "
            "Unter dem Bett fällt dir eine lockere {marie_floorboard} auf, und {marie_door} führt zurück in den Salon."
        ),
        "desc_addons": [
            {
                "condition": {"type": "object_state", "item": "marie_bookshelf", "state": "broken"},
                "text": "Die Glastür des Bücherschranks ist zerschlagen; scharfe Splitter glitzern auf den Dielen.",
            },
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone", "windy"]},
                "text": "Durch das eingeschlagene Fenster zieht feuchte Seeluft herein.",
            },
        ],
        "exits": {"southwest": "saloon"},
        "acoustics": {"saloon": 0.55, "anita_room": 0.45},
    },
    "anita_room": {
        "id": "anita_room",
        "name": "Anitas Zimmer",
        "img": "maupiti_anita_room",
        "owner": "anita",
        "private": True,
        "owner_caught_msg": "{npc} wirft dir einen schneidenden Blick zu: „Fassen Sie {target} nicht an, solange ich hier stehe, Detektiv!“",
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
        "owner": "sue",
        "private": True,
        "owner_caught_msg": "{npc} hält erschrocken {target} fest: „Entschuldigen Sie, Monsieur Lange – das sind meine privaten Sachen!“",
        "desc": (
            "Ein gepflegtes Zimmer mit {sue_bed}, einem breiten Gartenfenster ({sue_window}), einem Blumentopf auf der Fensterbank und einer Kommode. "
            "Durch {sue_door} erreichst du den Salon."
        ),
        "desc_addons": [
            {
                "condition": {"type": "time_of_day", "phase": "day"},
                "text": "Tageslicht fällt durch das breite Fenster auf den Holzboden.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Im trüben Schein einer kleinen Nachttischlampe wirkt das Zimmer eng und still.",
            },
        ],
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
        "img_variants": [
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "img": "maupiti_garden_night",
                "priority": 10,
            },
        ],
        "outdoor": True,
        "dark_desc": (
            "Schwere Dunkelheit liegt über Maguys Garten; dichte Palmenwedel und Büsche verschlingen fast jedes Licht, "
            "sodass du ohne eigene Laterne kaum einen Schritt weit siehst."
        ),
        "desc": (
            "Üppige tropische Pflanzen säumen einen gepflasterten Weg mit einer losen Steinplatte und einem großen Blumentopf. "
            "An der Hauswand blicken {marie_window} und {sue_window} in den Garten hinaus. "
            "Im Westen liegt der Pier, im Nordwesten Maguys Veranda, während Küstenpfade nach Nordosten zum Nordstrand und nach Osten zum Südstrand führen."
        ),
        "desc_addons": [
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Starker Wind reißt an den Farnen und lässt regennasse Blätter über den Steinweg wehen.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Zwischen den dunklen Büschen liegt die Gartenanlage im tiefen Schatten.",
            },
        ],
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
        "img_variants": [
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "img": "maupiti_north_beach_night",
                "priority": 10,
            },
        ],
        "outdoor": True,
        "dark_desc": (
            "Rabenschwarze Nacht liegt über dem Nordstrand. Nur das dumpfe Donnern der Brandung verrät dir, "
            "wo das Wasser gegen die Felsen schlägt."
        ),
        "desc": (
            "Weißer Korallensand und schroffe Felsen, an denen die Brandung schäumt. "
            "Im flachen Wasser liegen Justes ausgelegte Fischernetze. Nach Südwesten geht es in Maguys Garten, nach Süden zum Südstrand."
        ),
        "desc_addons": [
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Hohe Brecher donnern gegen die schwarzen Vulkanfelsen und überfluten den unteren Saum des Strandes.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Nachts ist kaum mehr als das weiße Aufleuchten der Gischt zwischen den Felsen zu erkennen.",
            },
        ],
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
        "dark_desc": (
            "In der nächtlichen Finsternis verschwimmen Dünen, Strand und Meer zu einer undurchdringlichen Schattenwand."
        ),
        "img_variants": [
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "img": "maupiti_south_beach_night",
                "priority": 10,
            },
        ],
        "desc": (
            "Ein einsamer Küstenabschnitt voller Treibholz und alter Palmstümpfe. Der Wind streicht über die Dünen. "
            "Im Westen liegt Maguys Garten, im Norden der Nordstrand."
        ),
        "desc_addons": [
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Der Sturm heult ungebremst über die Düne und treibt feuchten Sand vor sich her.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "In der Finsternis ragen die geknickten Palmstümpfe wie dunkle Schemen aus dem Sand.",
            },
        ],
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
        "dark_desc": (
            "Vor Justes abgelegener Hütte hüllt dichte Tropennacht die Palmwedel und Mangroven in völlige Dunkelheit."
        ),
        "img_variants": [
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "img": "maupiti_in_front_of_justes_night",
                "priority": 10,
            },
        ],
        "desc": (
            "Eine schlichte Fischerhütte aus Palmwedeln und Treibholz mit einer einfachen Holztür ({juste_hut_door}). "
            "Neben dem Eingang steht eine alte Holzkiste. Im Osten liegt Maguys Haus, im Nordwesten der Gezeitenteich."
        ),
        "desc_addons": [
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Die getrockneten Palmwedel des Dachs ächzen und rascheln laut im Sturm.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Dunkle Mangrovenschatten säumen den schmalen Pfad zum Gezeitenteich.",
            },
        ],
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
        "owner": "juste",
        "private": True,
        "owner_caught_msg": "{npc} verstellt dir brummend den Weg vor {target}: „Fremde Hände bleiben aus meinen Sachen, Monsieur!“",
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
        "dark_desc": (
            "Die Mangroven rund um den Gezeitenteich schließen jedes Sternenlicht aus; "
            "unter dir gluckst nur unsichtbares Wasser im Schlick."
        ),
        "img_variants": [
            {
                "condition": {
                    "type": "any",
                    "conditions": [
                        {"type": "knowledge", "value": "ep2_low_tide_active"},
                        {"type": "knowledge", "value": "ep3_low_tide_walassou"},
                    ],
                },
                "img": "maupiti_pond_low_tide",
                "priority": 20,
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "img": "maupiti_pond_night",
                "priority": 10,
            },
        ],
        "desc": (
            "Eine felsige Lagune zwischen den Mangroven. Das Wasser ({pond_water}) steigt und fällt im Takt der Gezeiten. "
            "Südöstlich liegt Justes Hütte, westlich führt ein Pfad zum alten Brunnen."
        ),
        "desc_addons": [
            {
                "condition": {
                    "type": "any",
                    "conditions": [
                        {"type": "knowledge", "value": "ep2_low_tide_active"},
                        {"type": "knowledge", "value": "ep3_low_tide_walassou"},
                    ],
                },
                "text": "Bei Ebbe liegt der schlickige Grund fast trocken und gibt den Uferfelsen frei.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Schwarzes Wasser kräuselt sich im schwachen Schein über den Mangrovenwurzeln.",
            },
        ],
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
        "dark_desc": (
            "Auf der einsamen Brunnenlichtung ist es stockfinster; der gemauerte Schacht zu deinen Füßen "
            "gähnt wie ein schwarzer Abgrund."
        ),
        "desc": (
            "Ein moosbewachsener Steinbrunnen auf einer Lichtung. Ein dunkler {well_shaft} führt tief in den Fels hinab. "
            "Im Osten führt der Pfad zurück zum Gezeitenteich."
        ),
        "desc_addons": [
            {
                "condition": {"type": "time_of_day", "phase": "day"},
                "text": "Im Osten glitzert der Gezeitenteich zwischen den Mangroven.",
            },
            {
                "condition": {"type": "time_of_day", "phase": "dark"},
                "text": "Nachts wirkt der dunkle Brunnenschacht wie ein bodenloses Loch inmitten der Lichtung.",
            },
            {
                "condition": {"type": "weather", "values": ["storm", "cyclone"]},
                "text": "Über dem Brunnenschacht heult der Wind unheimlich durch das nasse Laub.",
            },
        ],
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
        "dark": True,
        "dark_desc": (
            "Tief unten im Brunnenschacht dringt kein Funken Tageslicht durch die feuchte Enge. "
            "Du hörst nur das Tropfen von Wasser auf Stein."
        ),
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
        "dark": True,
        "dark_desc": (
            "Die unterirdische Piratenhöhle liegt in völliger Finsternis; ohne Licht erkennst du weder die "
            "Felsreliefs noch den Boden vor deinen Füßen."
        ),
        "desc": (
            "Eine uralte Tropfsteinhöhle mit verwitterten Reliefs und einer riesigen {pirate_vase} in der Ecke."
        ),
        "exits": {"south": "in_the_well"},
        "acoustics": {"in_the_well": 0.35},
    },
}
