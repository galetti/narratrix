from __future__ import annotations

from engine.schema import NPCData

COMMON_NPCS: list[NPCData] = [
    {
        "id": "maguy",
        "name": "Maguy",
        "img": "face_maguy",
        "aliases": ["maguy", "wirtin", "chefin"],
        "desc": "Die fromme, resolut auftretende Besitzerin des Gästehauses auf Maupiti.",
        "location": "saloon",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Maguy, the pious, protective innkeeper of the guesthouse on Maupiti Island. "
            "You speak firmly, worry about Marie's disappearance, and keep strict order in your house."
        ),
        "schedule": [
            {
                "id": "maguy_house_routine",
                "rooms": {"saloon": 45, "kitchen": 35, "maguy_room": 20},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange! Gut, dass ein Detektiv hier ist. Marie ist seit gestern Abend spurlos verschwunden!",
                "default": "Ich bete für Marie, aber diese ganze Geschichte macht mir Angst.",
            }
        },
    },
    {
        "id": "sue",
        "name": "Sue",
        "img": "face_sue",
        "aliases": ["sue"],
        "desc": "Eine junge Bewohnerin bei Maguy mit einem nervösen, fast überdrehten Lachen.",
        "location": "in_front_of_maguys",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Sue, a lively young woman staying at Maguy's house and Anita's best friend. "
            "You observe everything around the house and gossip nervously."
        ),
        "schedule": [
            {
                "id": "sue_routine",
                "rooms": {"saloon": 40, "in_front_of_maguys": 30, "sue_room": 30},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Oh, Monsieur Lange! Haben Sie schon etwas über Marie herausgefunden?",
                "default": "Ich weiß auch nicht mehr, als alle anderen im Haus reden.",
            }
        },
    },
    {
        "id": "anita",
        "name": "Anita",
        "img": "face_anita",
        "aliases": ["anita"],
        "desc": "Eine scharfzüngige, politisch engagierte Bewohnerin von Maguys Haus.",
        "location": "anita_room",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anita, a sharp-tongued, politically outspoken woman living at Maguy's guesthouse. "
            "You distrust sailors and rich yacht owners."
        ),
        "schedule": [
            {
                "id": "anita_routine",
                "rooms": {"anita_room": 45, "saloon": 30, "kitchen": 25},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Noch ein Mann in Uniform oder Anzug. Was wollen Sie, Detektiv?",
                "default": "Fragen Sie die Seeleute. Die wissen immer mehr, als sie zugeben.",
            }
        },
    },
    {
        "id": "bob",
        "name": "Bob",
        "img": "face_bob",
        "aliases": ["bob", "kapitaen bob", "kapitän bob"],
        "desc": "Kapitän der Jacht Brisban. Er wirkt aufgewühlt und angespannt.",
        "location": "bob_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Bob, captain of the yacht Brisban and Marie's jealous but devoted partner. "
            "You are frantic about Marie's disappearance and defensive about your arguments with her."
        ),
        "schedule": [
            {
                "id": "bob_routine",
                "rooms": {"bob_cabin": 35, "pier": 25, "saloon": 25, "in_front_of_maguys": 15},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Jérôme! Sie müssen Marie finden. Ich habe gestern Abend diesen Erpresserbrief bekommen!",
                "default": "Marie ist meine Welt. Ich würde ihr niemals etwas antun.",
            }
        },
    },
    {
        "id": "anton",
        "name": "Anton",
        "img": "face_anton",
        "aliases": ["anton"],
        "desc": "Erster Offizier der Brisban, ruhig und verschlossen.",
        "location": "anton_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Anton, first mate of the Brisban. You are quiet, observant, "
            "and reluctant to talk unless pressed or bribed."
        ),
        "schedule": [
            {
                "id": "anton_routine",
                "rooms": {"anton_cabin": 45, "corridor": 25, "pier": 30},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Tag, Monsieur Lange. Ruhige See nach dem Sturm, zumindest hier in der Bucht.",
                "default": "Ich halte mich aus den Angelegenheiten der Landratten heraus.",
            }
        },
    },
    {
        "id": "bruce",
        "name": "Bruce",
        "img": "face_bruce",
        "aliases": ["bruce", "kapitaen bruce", "kapitän bruce"],
        "desc": "Kapitän des Fischkutters Bamboo. Er hat tiefe Augenringe und wirkt extrem nervös.",
        "location": "pier",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Bruce, captain of the fishing boat Bamboo. You look exhausted, irritable, "
            "and suspicious of everyone asking about your cargo or crew."
        ),
        "schedule": [
            {
                "id": "bruce_routine",
                "rooms": {"pier": 40, "bruce_cabin": 35, "south_beach": 25},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Was glotzen Sie so? Der Sturm hat unseren Laderaum beschädigt, mehr gibt's hier nicht zu sehen.",
                "default": "Lassen Sie mich in Ruhe, Detektiv.",
            }
        },
    },
    {
        "id": "roy",
        "name": "Roy",
        "img": "face_roy",
        "aliases": ["roy"],
        "desc": "Seemann auf der Bamboo. Er beobachtet die Umgebung mit kühler, berechnender Ruhe.",
        "location": "roy_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Roy, a sailor aboard the Bamboo. You are calculating, cold-blooded, "
            "and act innocent while secretly pursuing Marie's hidden smuggling codes."
        ),
        "schedule": [
            {
                "id": "roy_routine",
                "rooms": {"roy_cabin": 40, "pier": 30, "saloon": 30},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange, richtig? Ein Detektiv auf einer so kleinen Insel – welch Zufall.",
                "default": "Ich kenne hier kaum jemanden. Wir sind nur wegen Zyklon Harry gelandet.",
            }
        },
    },
    {
        "id": "chris",
        "name": "Chris",
        "img": "face_chris",
        "aliases": ["chris"],
        "desc": "Ein ruhiger, kettenrauchender Seemann der Bamboo mit wachsamen Augen.",
        "location": "chris_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Chris, a quiet, chain-smoking crewman on the Bamboo. "
            "You notice odd things on the island and keep your distance from Bruce and Roy."
        ),
        "schedule": [
            {
                "id": "chris_routine",
                "rooms": {"chris_cabin": 40, "pier": 35, "saloon": 25},
                "stay_minutes": 4,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Haben Sie Feuer? Nein? Macht nichts.",
                "default": "Auf diesem Schiff stimmt seit Tagen etwas nicht.",
            }
        },
    },
    {
        "id": "juste",
        "name": "Juste",
        "img": "face_juste",
        "aliases": ["juste", "fischer"],
        "desc": "Ein alter, abergläubischer Fischer von Maupiti, der das Meer besser kennt als jeder andere.",
        "location": "north_beach",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Juste, an old superstitious fisherman of Maupiti Island. "
            "You fear bad omens and are reluctant to speak about strange things caught in your nets."
        ),
        "schedule": [
            {
                "id": "juste_routine",
                "rooms": {"north_beach": 50, "juste_hut": 35, "in_front_of_justes": 15},
                "stay_minutes": 5,
            }
        ],
        "dialogue": {
            "default": {
                "greeting": "Der Vogel des Unglücks hat dreimal geschrien, Monsieur. Nichts Gutes liegt in der Luft.",
                "default": "Das Meer gibt, und das Meer nimmt.",
            }
        },
    },
]
