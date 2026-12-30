from __future__ import annotations

from engine.schema import NPCData

NPCS: list[NPCData] = [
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
            "You are Maguy, the pious, protective innkeeper on Maupiti Island. "
            "You last saw Marie's tea cup moved and worry about the staged break-in. "
            "Stay in character and never invent clues, suspects, or facts you did not observe."
        ),
        "knowledge": [
            "You own the guesthouse on Maupiti Island where Marie, Sue, and Anita stay (Lucie left a few days ago).",
            "Marie went missing yesterday evening; her teacup was moved and her bedroom window was smashed.",
            "Since early morning you have heard muffled whispering from Anita's room.",
        ],
        "schedule": [
            {
                "id": "ep1_maguy_lunch",
                "start_time": 180,
                "end_time": 210,
                "target": "saloon",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_maguy_saloon",
                "rooms": {"maguy_room": 50, "saloon": 30, "kitchen": 20},
                "stay_minutes": 5,
                "priority": 0,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": (
                    "Guten Morgen, Monsieur Lange. Kapitän Bob hat mir erzählt, dass ein Privatdetektiv "
                    "an Bord der Brisban ist. Bitte – ich brauche Ihre Hilfe."
                ),
                "greetings": [
                    {
                        "priority": 40,
                        "condition": {"type": "tree_state", "tree": "ep1_roy_breakin", "node": "beaten_no_book_unknown"},
                        "text": (
                            "Heilige Mutter Gottes, Monsieur Lange! Sie bluten ja – hat der Einbrecher "
                            "Sie niedergeschlagen und Maries Buch entwendet?!"
                        ),
                    },
                    {
                        "priority": 30,
                        "condition": {"type": "knowledge", "value": "ep1_roy_breakin_done"},
                        "text": (
                            "Monsieur Lange, ich habe aus dem Flur dieses schreckliche Klirren gehört! "
                            "Was haben Sie in Maries Zimmer entdeckt?"
                        ),
                    },
                    {
                        "priority": 20,
                        "condition": {"type": "knowledge", "value": "ep1_roy_approaching"},
                        "text": (
                            "Psst, Monsieur Lange! Draußen auf der Veranda schleicht jemand herum – "
                            "ich fürchte um Maries Zimmer!"
                        ),
                    },
                    {
                        "priority": 10,
                        "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                        "text": (
                            "Monsieur Lange, haben Sie in Maries Zimmer oder bei den anderen Gästen "
                            "bereits etwas herausgefunden?"
                        ),
                    },
                ],
                "default": "Ich bete für Marie, aber diese ganze Geschichte macht mir Angst.",
                "caught_stealing": {
                    "text": (
                        "Monsieur Lange! Bei aller Achtung – in meinem Haus vergreift man sich nicht "
                        "an fremdem Eigentum! Legen Sie {target} sofort wieder hin!"
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Aber Monsieur Lange! Ich lasse Sie hier als Detektiv ermitteln, "
                        "nicht um ungefragt an {target} herumzuschnüffeln!"
                    ),
                },
                "briefing": {
                    "label": "Was ist hier geschehen? Wobei brauchen Sie meine Hilfe?",
                    "intent": "Ask Maguy why she needs your help or detective services, what happened to Marie, how you can assist with the investigation, or ask for access/permission to enter Marie's room.",
                    "keywords": [
                        "was ist passiert",
                        "was ist geschehen",
                        "marie passiert",
                        "wobei helfen",
                        "wie kann ich helfen",
                        "brauchen hilfe",
                        "worum geht es",
                        "was ist los",
                        "maries zimmer",
                        "ihr zimmer",
                        "das zimmer",
                        "zimmerschluessel",
                        "zimmerschlüssel",
                        "zimmertuer",
                        "zimmertür",
                        "schluessel",
                        "schlüssel",
                        "aufschliessen",
                        "aufschließen",
                        "oeffnen",
                        "öffnen",
                        "zugang",
                        "tuer",
                        "tür",
                        "geschehen",
                        "passiert",
                        "verschwinden",
                        "verschwunden",
                        "erzaehlen",
                        "erzählen",
                        "ermitteln",
                        "untersuchen",
                        "helfen",
                        "hilfe",
                        "marie",
                    ],
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed", "not": True},
                    "text": (
                        "Marie ist eine junge Frau, die seit Wochen bei mir wohnt. Gestern Abend war sie "
                        "plötzlich spurlos verschwunden – ihr Fenster ist zersplittert! Und seit heute Morgen "
                        "dringt aus Anitas Zimmer immer wieder seltsames Flüstern. "
                        "Ich habe Maries Zimmer für Sie aufgeschlossen – bitte sehen Sie sich dort genau um!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_maguy_briefed"},
                },
                "tea": {
                    "label": "Nach Maries Tee fragen",
                    "intent": "Ask Maguy about Marie's tea and the moved teacup.",
                    "keywords": ["teetasse", "tasse", "tee"],
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                    "text": (
                        "Ich habe ihr den Tee gemacht, musste aber kurz in die Küche. "
                        "Als ich zurückkam, war die Tasse verschoben – jemand muss etwas hineingetan haben!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_maguy_tea_story"},
                },
                "lucie": {
                    "label": "Nach dem verschlossenen Zimmer fragen",
                    "intent": "Ask Maguy about the locked room next door (Lucie's room).",
                    "keywords": ["verschlossene zimmer", "verschlossenes zimmer", "verschlossenen zimmer", "lucies zimmer", "nachbarzimmer", "lucie", "abgereist"],
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                    "text": "Das war Lucies Zimmer. Sie ist vor einigen Tagen abgereist, seitdem halte ich es verschlossen.",
                    "effect": {"type": "learn", "fact": "ep1_knows_lucie_left"},
                },
                "ask_bookshelf_early": {
                    "label": "Nach Maries abgeschlossenem Bücherschrank fragen",
                    "intent": "Ask Maguy about the locked bookshelf in Marie's room.",
                    "keywords": [
                        "buecherschrank",
                        "bücherschrank",
                        "schrank",
                        "buecher",
                        "bücher",
                        "schrankschluessel",
                        "schrankschlüssel",
                        "buecherschrank schluessel",
                        "bücherschrank schlüssel",
                    ],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                            {"type": "knowledge", "value": "ep1_maguy_unlocked_bookshelf", "not": True},
                            {"type": "knowledge", "value": "ep1_maguy_bookshelf_refused", "not": True},
                        ],
                    },
                    "text": (
                        "Maries Bücherschrank? Den hält sie immer verschlossen, Monsieur Lange. "
                        "Ich respektiere ihre Privatsphäre – lassen Sie ihn bitte in Ruhe."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_maguy_bookshelf_refused"},
                },
                "ask_bookshelf_after_bob": {
                    "label": "Noch einmal wegen Maries Bücherschrank nachhaken",
                    "intent": "Press Maguy again about Marie's locked bookshelf after talking to Bob.",
                    "keywords": ["buecherschrank", "bücherschrank", "nachhaken", "bob hilft", "piratenbuch", "schrank", "schlüssel", "schluessel"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_bookshelf_refused"},
                            {"type": "knowledge", "value": "ep1_bob_contradicted"},
                            {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                            {"type": "knowledge", "value": "ep1_maguy_unlocked_bookshelf", "not": True},
                        ],
                    },
                    "text": (
                        "Wenn Bob Ihnen jetzt hilft und die Lage wirklich so ernst ist... nun gut: "
                        "Marie bewahrte dort oben neben ihren Notizen ein altes Buch über die Piraten der Insel auf. "
                        "Den Schlüssel habe ich selbst gut weggelegt, aber halten Sie ein Auge auf das Zimmer."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_maguy_bookshelf_hint"},
                },
                "roy_bookshelf_key": {
                    "label": "Berichten, dass Roy vor Maries Bücherschrank gestellt wurde",
                    "intent": "Tell Maguy you caught Roy in front of Marie's bookshelf to get its key.",
                    "keywords": ["roy am buecherschrank", "roy am bücherschrank", "buecherschrank", "bücherschrank", "schluessel", "schlüssel", "gestellt", "erwischt", "roy"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {
                                "type": "tree_state",
                                "tree": "ep1_roy_breakin",
                                "node": "roy_known_no_book",
                            },
                            {"type": "knowledge", "value": "ep1_maguy_unlocked_bookshelf", "not": True},
                        ],
                    },
                    "text": (
                        "Roy hat sich an Maries Bücherschrank zu schaffen gemacht?! "
                        "Hier ist der Schlüssel – sehen Sie nach, was er dort gesucht hat!"
                    ),
                    "effects": [
                        {
                            "type": "update_object",
                            "target": "marie_bookshelf",
                            "updates": {
                                "is_locked": False,
                                "is_open": True,
                                "desc": "Ein aufgeschlossener Bücherschrank voller alter Abenteuerromane.",
                            },
                        },
                        {"type": "learn", "fact": "ep1_maguy_unlocked_bookshelf"},
                    ],
                },
                "report_ep1": {
                    "label": "Maguy von Roys Einbruch und dem Piratenbuch berichten",
                    "intent": "Report Roy's break-in and the recovered pirate book to Maguy.",
                    "keywords": ["einbruch berichten", "piratenbuch gefunden", "piratenbuch", "einbruch", "einbrecher", "roy"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_found_pirates_book"},
                            {"type": "knowledge", "value": "ep1_roy_identified"},
                        ],
                    },
                    "text": (
                        "Mein Gott – Roy war es also, der hinter Maries Bücherschrank her war?! "
                        "Dann ist Marie in größerer Gefahr, als wir dachten. Ruhen Sie sich nicht aus – uns läuft die Zeit davon!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_reported_to_maguy"},
                },
                "report_ep1_unknown": {
                    "label": "Maguy vom Einbruch in Maries Zimmer und dem Piratenbuch berichten",
                    "intent": "Report the break-in in Marie's room and the found pirate book to Maguy.",
                    "keywords": ["einbruch berichten", "piratenbuch gefunden", "piratenbuch", "einbruch", "einbrecher", "eindringling", "zerschlagen"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_found_pirates_book"},
                            {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                        ],
                    },
                    "text": (
                        "Mein Gott – jemand hat den Bücherschrank in Maries Zimmer zerschlagen?! "
                        "Wenn der Täter entkommen ist, schwebt Marie in noch größerer Gefahr, als wir dachten. "
                        "Ruhen Sie sich nicht aus – uns läuft die Zeit davon!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_reported_to_maguy"},
                },
                "report_ep1_ambushed": {
                    "label": "Maguy vom Überfall und dem gestohlenen Piratenbuch berichten",
                    "intent": "Tell Maguy you were ambushed in Marie's room and the pirate book was stolen.",
                    "keywords": ["ueberfall", "überfall", "niedergeschlagen", "gestohlen", "piratenbuch", "einbruch", "einbrecher"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "tree_state", "tree": "ep1_roy_breakin", "node": "beaten_no_book_unknown"},
                            {"type": "knowledge", "value": "ep1_found_pirates_book", "not": True},
                            {"type": "knowledge", "value": "ep1_reported_ambush", "not": True},
                        ],
                    },
                    "text": (
                        "Heilige Jungfrau – er hat Sie niedergeschlagen und Maries Buch gestohlen?! "
                        "Diesel und kalter Fisch… das kann nur jemand von der Bamboo sein! "
                        "Gehen Sie sofort zum Pier, bevor der Kerl die Beweise verschwinden lässt!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_reported_ambush"},
                },
                "hidden_marie_after_briefing": {
                    "label": "Noch einmal nach Marie und den Umständen fragen",
                    "hidden": True,
                    "intent": "Ask Maguy again what happened to Marie after the initial briefing.",
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                    "keywords": [
                        "marie",
                        "was ist passiert",
                        "was ist geschehen",
                        "verschwinden",
                        "verschwunden",
                    ],
                    "text": (
                        "Marie hat bis gestern Abend ruhig in ihrem Zimmer gewohnt – und dann war die "
                        "Scheibe zerbrochen und sie wie vom Erdboden verschluckt. Bitte sehen Sie dort "
                        "nach Spuren und sprechen Sie mit Sue und Bob."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about Captain Bob.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted", "not": True},
                    "keywords": ["bob", "kapitän bob", "kapitaen bob"],
                    "text": (
                        "Kapitän Bob hat Sie zu mir geschickt, Monsieur Lange. Er liebt Marie auf seine Art, "
                        "aber er hat ein hitziges Gemüt, wenn es um sie geht."
                    ),
                },
                "hidden_bob_after": {
                    "label": "Nach Kapitän Bob und seinem Geständnis fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about Captain Bob after he admitted his argument with Marie.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted"},
                    "keywords": ["bob", "kapitän bob", "kapitaen bob"],
                    "text": (
                        "Gott sei Dank hat Bob seinen Streit mit Marie endlich zugegeben und hilft Ihnen jetzt. "
                        "In seiner Verzweiflung ist er wenigstens ehrlich geworden."
                    ),
                },
                "hidden_sue": {
                    "label": "Nach Sue fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about Sue.",
                    "keywords": ["sue"],
                    "text": (
                        "Sue ist ein gutes Mädchen, aber viel zu nervös. Sie redet den ganzen Tag, "
                        "wenn sie Angst hat – vielleicht hat sie gestern Abend etwas beobachtet."
                    ),
                },
                "hidden_whispering": {
                    "label": "Nach dem Flüstern in Anitas Zimmer fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the mysterious whispering from Anita's room.",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_overheard_piano_hint", "not": True},
                        ],
                    },
                    "keywords": ["flüstern", "fluestern", "stimmen", "anitas zimmer"],
                    "text": (
                        "Heute Morgen habe ich Sue heimlich zu Anita huschen sehen – immer wenn die beiden "
                        "zusammen in Anitas Zimmer sitzen, dringt erregtes Flüstern durch die Tür. "
                        "Ich wollte nicht unhöflich hineinplatzen."
                    ),
                },
                "hidden_whispering_after": {
                    "label": "Maguy von dem belauschten Flüstern über das Klavier berichten",
                    "hidden": True,
                    "intent": "Tell Maguy about the overheard whispering linking a coin and the saloon piano.",
                    "condition": {"type": "knowledge", "value": "ep1_overheard_piano_hint"},
                    "keywords": ["flüstern", "fluestern", "stimmen", "anitas zimmer"],
                    "text": (
                        "Mein altes Klavier und eine Münze?! Was haben Anita und Sue nur mit all dem zu tun? "
                        "Bitte gehen Sie der Sache nach, Monsieur Lange!"
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about Anita.",
                    "keywords": ["anita"],
                    "text": (
                        "Anita nimmt kein Blatt vor den Mund, besonders nicht über die Seeleute. "
                        "Sie ist stur, aber im Grunde hat sie ein gutes Herz."
                    ),
                },
                "hidden_bamboo_crew": {
                    "label": "Nach der Besatzung der Bamboo fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the crew of the Bamboo.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "seeleute", "fischkutter"],
                    "text": (
                        "Diese Männer von der Bamboo sind mir unheimlich. Seit der Zyklon sie in die Bucht "
                        "getrieben hat, schleichen sie um mein Haus, als würden sie etwas suchen."
                    ),
                },
                "hidden_bamboo_crew_after": {
                    "label": "Nach der Besatzung der Bamboo nach dem Einbruch fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the Bamboo crew after catching Roy breaking in.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "seeleute", "fischkutter"],
                    "text": (
                        "Dass Roy von der Bamboo es tatsächlich gewagt hat, in mein Haus einzubrechen! "
                        "Diese ganze Mannschaft ist gemeingefährlich, Monsieur Lange."
                    ),
                },
                "hidden_anton": {
                    "label": "Nach Anton fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about First Officer Anton.",
                    "keywords": ["anton"],
                    "text": (
                        "Der Erste Offizier der Brisban? Ein ruhiger, verschlossener Mann. "
                        "Er kommt kaum ins Gästehaus und bleibt lieber an Bord."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach dem alten Fischer Juste fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about old fisherman Juste.",
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Juste lebt schon ewig am Nordstrand. Er redet viel von bösen Omen, "
                        "aber niemand kennt Maupiti und seine Gezeiten besser als er."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Jacht Brisban fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the yacht Brisban.",
                    "keywords": ["brisban", "jacht", "yacht"],
                    "text": (
                        "Die Brisban liegt unten am Pier. Ein stolzes Schiff – und eine Fügung Gottes, "
                        "dass sie ausgerechnet einen Privatdetektiv an unsere Küste gebracht hat."
                    ),
                },
                "hidden_guesthouse": {
                    "label": "Nach dem Gästehaus und dem Salon fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about her guesthouse and the saloon.",
                    "keywords": ["gästehaus", "gaestehaus", "salon", "klavier", "pension"],
                    "text": (
                        "Dieses Haus ist mein Lebenswerk, Monsieur Lange. Ich halte streng auf Ordnung, "
                        "aber seit gestern Nacht fühle ich mich selbst in meinem eigenen Salon nicht mehr sicher."
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about Cyclone Harry and the storm.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Zyklon Harry hat uns alle hier eingeschlossen. Die See ist noch immer unruhig, "
                        "und ich fürchte, das Schlimmste liegt noch vor uns."
                    ),
                },
                "hidden_jerome_japan": {
                    "label": "Nach Jérômes eigentlicher Reise nach Japan fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about Jerome's original trip to Japan.",
                    "keywords": ["jérôme", "jerome", "japan", "detektiv", "auftrag"],
                    "text": (
                        "Kapitän Bob sagte mir, Sie seien eigentlich auf dem Weg zu einem Fall nach Japan gewesen. "
                        "Aber Gott hat Sie hierhergeführt – Marie braucht Ihre Hilfe jetzt mehr als jeder andere."
                    ),
                },
                "hidden_bob_argument": {
                    "label": "Nach dem Streit zwischen Bob und Marie fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the argument between Captain Bob and Marie.",
                    "condition": {"type": "knowledge", "value": "ep1_sue_bob_argument"},
                    "keywords": ["streit", "krach", "eifersucht"],
                    "text": (
                        "Ja, ich habe gestern laute Stimmen gehört. Bob kann furchtbar eifersüchtig sein, "
                        "aber ich glaube nicht, dass er Marie entführen würde."
                    ),
                },
                "hidden_drugged_tea": {
                    "label": "Nach dem betäubten Tee fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the camphor and ammonia found in Marie's teacup.",
                    "show_item": "marie_teacup",
                    "condition": {"type": "knowledge", "value": "ep1_clue_drugged_tea"},
                    "keywords": ["kampfer", "ammoniak", "betäubt", "betaeubt", "gift", "schlafmittel"],
                    "text": (
                        "Barmherziger Gott – Kampfer und Ammoniak?! Ich habe ihr nur frischen Kräutertee "
                        "aufgebrüht! Jemand im Haus muss etwas in die Tasse gemischt haben, als ich in der Küche war."
                    ),
                },
                "hidden_window_inside": {
                    "label": "Nach dem von innen eingeschlagenen Fenster fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the glass shards lying outside Marie's broken window.",
                    "condition": {"type": "knowledge", "value": "ep1_clue_window_inside"},
                    "keywords": ["fenster", "glasscheibe", "splitter", "scherben"],
                    "text": (
                        "Die Splitter lagen alle draußen im Gras? Dann wurde das Fenster gar nicht von "
                        "einem Eindringling eingeschlagen… Herr im Himmel, was bedeutet das?"
                    ),
                },
                "show_pirates_book": {
                    "label": "Maguy das Piratenbuch zeigen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "pirates_book"},
                    "show_item": "pirates_book",
                    "keywords": ["piratenbuch", "buch zeigen", "die piraten"],
                    "intent": "Show Maguy the recovered pirate book 'Die Piraten'.",
                    "text": (
                        "Ja, das ist das alte Buch aus Maries Bücherschrank! "
                        "Ich habe nie verstanden, warum sie so an diesen vergilbten Seiten hing."
                    ),
                },
                "hidden_pirates_legend": {
                    "label": "Nach den alten Piratenlegenden von Maupiti fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about old pirate legends on Maupiti.",
                    "keywords": ["piraten", "schatz", "brunnen", "höhle", "hoehle"],
                    "text": (
                        "Man erzählt sich auf der Insel alte Geschichten über Piraten, die am alten Brunnen "
                        "und in den Küstenhöhlen Beute versteckt haben sollen. Aber das sind Legenden – "
                        "fragen Sie Juste, wenn Sie mehr darüber wissen wollen."
                    ),
                },
                "hidden_extortion_letter": {
                    "label": "Nach Bobs Erpresserbrief fragen",
                    "hidden": True,
                    "intent": "Ask Maguy about the extortion letter Captain Bob received.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_told_disappearance"},
                    "keywords": ["erpresserbrief", "erpressung", "lösegeld", "loesegeld"],
                    "text": (
                        "Ein Erpresserbrief?! Davon hat Bob mir nichts gesagt! "
                        "Dann ist es kein Weglaufen – Marie wurde tatsächlich verschleppt!"
                    ),
                },
            }
        },
    },
    {
        "id": "sue",
        "name": "Sue",
        "img": "face_sue",
        "aliases": ["sue"],
        "desc": "Eine junge Bewohnerin bei Maguy mit einem nervösen, fast überdrehten Lachen.",
        "location": "sue_room",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Sue, a lively young woman staying at Maguy's house. "
            "You noticed Bob and Marie having a heated argument yesterday. "
            "Stay anxious and gossipy, and never invent clues or accuse anyone without reason."
        ),
        "knowledge": [
            "You stay at Maguy's guesthouse and Anita is your close friend.",
            "Yesterday you overheard Captain Bob and Marie having a loud argument.",
            "Marie stayed in the room near yours; Lucie departed a few days ago.",
        ],
        "schedule": [
            {
                "id": "ep1_sue_morning_anita",
                "start_time": 5,
                "end_time": 60,
                "target": "anita_room",
                "mandatory": True,
                "priority": 10,
            },
            {
                "id": "ep1_sue_lunch",
                "start_time": 180,
                "end_time": 210,
                "target": "saloon",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_sue_afternoon",
                "start_time": 240,
                "end_time": 330,
                "rooms": {"south_beach": 70, "in_front_of_maguys": 30},
                "stay_minutes": 5,
                "priority": 20,
            },
            {
                "id": "ep1_sue_afternoon_anita",
                "start_time": 330,
                "end_time": 375,
                "target": "anita_room",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_sue_evening_beach",
                "start_time": 480,
                "end_time": 510,
                "target": "north_beach",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_sue_routine",
                "rooms": {"sue_room": 50, "saloon": 20, "anita_room": 15, "in_front_of_maguys": 15},
                "stay_minutes": 5,
                "priority": 0,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Oh, Sie sind Monsieur Lange von der Brisban, richtig? Alle im Haus sind völlig aus dem Häuschen wegen Marie!",
                "default": "Hier auf Maupiti redet jeder über jeden, aber niemand sagt die Wahrheit.",
                "caught_stealing": {
                    "text": (
                        "He! Was machen Sie da mit {target}?! Lassen Sie meine Sachen sofort liegen, "
                        "sonst rufe ich Maguy!"
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Ähm… Monsieur Lange? Darf ich fragen, was Sie da an {target} suchen? "
                        "Das gehört nicht zu Ihrem Auftrag!"
                    ),
                },
                "bribe": {
                    "label": "Ihr ein paar Dollar zustecken",
                    "intent": "Offer Sue a cash bribe in exchange for information.",
                    "keywords": ["bestechen", "bestechung", "schmiergeld", "dollar geben", "dollar", "bezahlen", "geld anbieten", "geld geben"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_bribed_sue", "not": True},
                            {
                                "type": "resource",
                                "item": "dollars",
                                "amount": 12,
                                "op": ">=",
                            },
                        ],
                    },
                    "transaction": "bribe_sue",
                    "text": (
                        "Sue zögert, nimmt dann ein paar Scheine: "
                        "'Fragen Sie Juste nach dem, was er am Nordstrand gesehen hat.'"
                    ),
                },
                "marie_yesterday": {
                    "label": "Was ist gestern zwischen Bob und Marie passiert?",
                    "intent": "Ask Sue what happened yesterday between Captain Bob and Marie.",
                    "keywords": ["gestern passiert", "streit mit marie", "streit zwischen bob", "bob und marie", "bobs streit", "streit", "gestern", "eifersucht", "eifersuechtig", "eifersüchtig"],
                    "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                    "text": (
                        "Bob und Marie hatten gestern einen heftigen Streit! "
                        "Er konnte es nicht ertragen, wie andere Männer sie ansahen."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_sue_bob_argument"},
                },
                "beach_wig_sighting": {
                    "label": "Was ist heute Abend am Nordstrand passiert?",
                    "intent": "Ask Sue what she saw Juste pull out of the sea at the north beach this evening.",
                    "keywords": ["heute abend nordstrand", "nordstrand passiert", "nordstrand", "fischernetz", "peruecke", "perücke", "juste"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "time_of_day", "from": "18:00", "to": "06:00"},
                            {"type": "knowledge", "value": "ep1_sue_saw_juste_wig", "not": True},
                        ],
                    },
                    "text": (
                        "Juste stand am Nordstrand im flachen Wasser und hat eine tropfnasse blonde Perücke "
                        "aus seinen Fischernetzen gezogen! Er sah völlig verängstigt aus und ist damit weggerannt."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_sue_saw_juste_wig"},
                },
                "bribe_evening_bonus": {
                    "label": "Noch einmal nach abendlichen Beobachtungen an der Küste fragen",
                    "intent": "Ask bribed Sue again about evening observations near the coast or Juste's hut.",
                    "keywords": ["kueste", "küste", "beobachtungen", "noch einmal", "rauch", "huette", "hütte", "abend"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_bribed_sue"},
                            {"type": "time_of_day", "from": "18:00", "to": "06:00"},
                            {"type": "knowledge", "value": "ep1_sue_juste_smoke_tip", "not": True},
                        ],
                    },
                    "text": (
                        "Psst... sehen Sie doch mal abends Richtung Justes Hütte! "
                        "Über seinem Dach steigt seltsamer Rauch auf, als würde er dort etwas loswerden wollen."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_sue_juste_smoke_tip"},
                },
                "hidden_guesthouse": {
                    "label": "Nach dem Gästehaus fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Maguy's guesthouse.",
                    "keywords": ["gästehaus", "gaestehaus", "salon", "maries zimmer"],
                    "text": (
                        "Normalerweise passiert hier auf Maupiti wochenlang gar nichts – "
                        "und jetzt verschwindet Marie einfach aus ihrem Zimmer!"
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Marie.",
                    "keywords": ["marie"],
                    "text": (
                        "Marie war immer sehr geheimnisvoll und hat viel Zeit allein in ihrem Zimmer verbracht. "
                        "Alle Männer haben ihr nachgesehen – das hat Bob fast verrückt gemacht."
                    ),
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Captain Bob.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted", "not": True},
                    "keywords": ["bob", "kapitän bob", "kapitaen bob"],
                    "text": (
                        "Bob ist bis über beide Ohren in Marie verliebt, aber auch schrecklich besitzergreifend. "
                        "Heute Morgen sieht er allerdings aus, als hätte er selbst kaum geschlafen."
                    ),
                },
                "hidden_bob_after": {
                    "label": "Nach Kapitän Bob nach seinem Geständnis fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Captain Bob after he admitted his argument with Marie.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted"},
                    "keywords": ["bob", "kapitän bob", "kapitaen bob"],
                    "text": (
                        "Na endlich hat Bob den Streit zugegeben! Wenn er jetzt mit Ihnen zusammenarbeitet, "
                        "finden wir Marie hoffentlich bald."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Maguy.",
                    "keywords": ["maguy", "wirtin", "chefin"],
                    "text": (
                        "Maguy passt auf uns auf wie eine strenge Klosterschwester. "
                        "Wenn ihr etwas nicht passt, merkt man das sofort."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "intent": "Ask Sue about her friend Anita (the young woman staying in the neighboring room) and what she thinks of her.",
                    "keywords": ["anita"],
                    "text": (
                        "Anita ist meine beste Freundin! Sie regt sich ständig über Politik und reiche Männer auf, "
                        "aber heute ist sie sogar für ihre Verhältnisse seltsam angespannt."
                    ),
                },
                "hidden_whispering": {
                    "label": "Nach dem Flüstern in Anitas Zimmer fragen",
                    "hidden": True,
                    "intent": "Ask Sue about the whispering heard from Anita's room.",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_overheard_piano_hint", "not": True},
                        ],
                    },
                    "keywords": ["flüstern", "fluestern", "stimmen", "anitas zimmer"],
                    "text": (
                        "Ähm… Anita und ich reden doch nur unter Freundinnen! "
                        "Bei allem, was hier passiert, darf man wohl noch leise miteinander sprechen, oder?"
                    ),
                },
                "hidden_whispering_after": {
                    "label": "Sue auf das belauschte Gespräch mit Anita ansprechen",
                    "hidden": True,
                    "intent": "Confront Sue with the overheard whispering with Anita about a coin and the saloon piano.",
                    "condition": {"type": "knowledge", "value": "ep1_overheard_piano_hint"},
                    "keywords": ["flüstern", "fluestern", "stimmen", "anitas zimmer", "münze", "muenze", "klavier"],
                    "text": (
                        "Oh Gott – Sie haben an Anitas Tür gelauscht?! Bitte sagen Sie Anita nicht, "
                        "dass ich mich verplappert habe! Ich weiß wirklich nicht, was in dem Klavierfach liegt, "
                        "sie hat mich nur angefleht, dichtzuhalten!"
                    ),
                },
                "hidden_lucie": {
                    "label": "Nach Lucie fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Lucie and her sudden departure.",
                    "condition": {"type": "knowledge", "value": "ep1_knows_lucie_left"},
                    "keywords": ["lucie", "verschlossenes zimmer"],
                    "text": (
                        "Lucie hat vor ein paar Tagen ganz plötzlich ihre Sachen gepackt und ist abgereist. "
                        "Ich fand das ziemlich seltsam, aber sie wollte niemandem sagen, wohin."
                    ),
                },
                "hidden_bamboo_crew": {
                    "label": "Nach der Besatzung der Bamboo fragen",
                    "hidden": True,
                    "intent": "Ask Sue about the Bamboo's crew.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "seeleute"],
                    "text": (
                        "Die Kerle von der Bamboo machen mir eine Gänsehaut! Besonders dieser Roy – "
                        "er steht manchmal unten am Pier und starrt einfach nur zu unserem Haus herauf."
                    ),
                },
                "hidden_bamboo_crew_after": {
                    "label": "Nach der Besatzung der Bamboo nach dem Einbruch fragen",
                    "hidden": True,
                    "intent": "Ask Sue about the Bamboo crew after catching Roy breaking in.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "seeleute"],
                    "text": (
                        "Ich habe es ja gewusst! Erst starrt dieser Roy nur zu uns herauf, und jetzt "
                        "bricht er einfach in Maries Zimmer ein!"
                    ),
                },
                "hidden_anton": {
                    "label": "Nach Anton fragen",
                    "hidden": True,
                    "intent": "Ask Sue about First Officer Anton.",
                    "keywords": ["anton"],
                    "text": (
                        "Antons Namen habe ich kaum gehört. Er schleicht immer so still über den Pier, "
                        "dass man ihn glatt übersieht."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach Juste fragen",
                    "hidden": True,
                    "intent": "Ask Sue about fisherman Juste.",
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Der alte Fischer? Wenn man an seiner Hütte vorbeigeht, murmelt er immer irgendwas "
                        "von Unglücksvögeln und Geistern."
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Der Sturm war schrecklich! Die Fensterläden haben die ganze Nacht geklappert, "
                        "ich habe kaum ein Auge zugetan."
                    ),
                },
                "hidden_tea_clue": {
                    "label": "Nach Maries Tee fragen",
                    "hidden": True,
                    "intent": "Ask Sue about Marie's tea and anyone lingering by the counter.",
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_tea_story"},
                            {"type": "knowledge", "value": "ep1_clue_drugged_tea"},
                        ],
                    },
                    "keywords": ["tee", "teetasse", "kampfer", "ammoniak", "betäubt", "betaeubt"],
                    "text": (
                        "Oh Gott! Jetzt wo Sie es sagen – gestern Abend habe ich jemanden kurz "
                        "im Salon an der Theke herumstehen sehen, aber ich habe mir nichts dabei gedacht!"
                    ),
                },
                "hidden_roy_breakin": {
                    "label": "Nach dem Einbruch in Maries Zimmer fragen",
                    "hidden": True,
                    "intent": "Ask Sue about the break-in in Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_breakin_done"},
                    "keywords": ["einbruch", "bücherschrank", "buecherschrank", "piratenbuch"],
                    "text": (
                        "Jemand hat hier im Haus eine Scheibe eingeschlagen?! "
                        "Ich habe es gewusst – diese fremden Seeleute bringen uns noch alle um!"
                    ),
                },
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
            "You are Bob, captain of the yacht Brisban. You initially deny arguing with Marie, "
            "but when confronted with Sue's testimony you admit it and offer to help. "
            "Never invent new evidence or confess to harming Marie."
        ),
        "knowledge": [
            "You are the captain of the yacht Brisban, bound for Japan until Cyclone Harry forced shelter at Maupiti.",
            "Marie is your lover staying at Maguy's guesthouse; you received an extortion letter last night.",
            "Anton is your loyal First Officer aboard the Brisban.",
        ],
        "orders": {
            "enabled": True,
            "condition": {"type": "knowledge", "value": "ep1_bob_contradicted"},
            "allowed": ["move", "goto", "follow", "stay", "dismiss"],
            "max_suspicion": 65,
            "accept_msg": "{npc} nickt entschlossen: 'Ich bleibe an Ihrer Seite, Jérôme.'",
            "refuse_msg": "{npc} winkt ab: 'Ich habe jetzt keine Zeit für Befehle.'",
        },
        "schedule": [
            {
                "id": "ep1_bob_afternoon",
                "start_time": 240,
                "end_time": 330,
                "rooms": {"south_beach": 55, "pier": 45},
                "stay_minutes": 5,
                "priority": 20,
            },
            {
                "id": "ep1_bob_evening_anita",
                "start_time": 480,
                "end_time": 510,
                "target": "anita_room",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_bob_routine",
                "rooms": {"bob_cabin": 60, "saloon": 20, "pier": 20},
                "stay_minutes": 6,
                "priority": 0,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": (
                    "Jérôme! Gut, dass ich Sie treffe. Auf der Insel herrscht Aufruhr – "
                    "Marie ist seit gestern Abend verschwunden! Sie sind doch Privatdetektiv – "
                    "bitte sprechen Sie sofort mit Maguy!"
                ),
                "greetings": [
                    {
                        "priority": 20,
                        "condition": {"type": "knowledge", "value": "ep1_bob_contradicted"},
                        "text": (
                            "Jérôme, ich stehe zu meinem Wort – sagen Sie mir einfach, "
                            "wo ich Ihnen bei der Suche nach Marie helfen kann."
                        ),
                    },
                    {
                        "priority": 10,
                        "condition": {"type": "knowledge", "value": "ep1_maguy_briefed"},
                        "text": (
                            "Haben Sie mit Maguy gesprochen, Jérôme? "
                            "Gibt es in ihrem Zimmer irgendeine Spur von Marie?"
                        ),
                    },
                ],
                "default": "Wir müssen die Entführer finden, bevor das Unwetter wieder losbricht.",
                "caught_stealing": {
                    "text": (
                        "Moment mal, Jérôme! Wollen Sie sich etwa an meinen Ersparnissen "
                        "vergreifen, während ich direkt danebenstehe?!"
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Jérôme, ich schätze Ihre Arbeit – aber in {target} schnüffelt "
                        "man nicht herum, solange ich hier in meiner Kabine bin!"
                    ),
                },
                "bribe": {
                    "label": "Ihm ein paar Dollar zustecken",
                    "intent": "Offer Captain Bob a cash bribe for candid information.",
                    "keywords": ["bestechen", "bestechung", "schmiergeld", "dollar geben", "dollar", "bezahlen", "geld anbieten", "geld geben"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_bribed_bob", "not": True},
                            {
                                "type": "resource",
                                "item": "dollars",
                                "amount": 25,
                                "op": ">=",
                            },
                        ],
                    },
                    "transaction": "bribe_bob",
                    "text": (
                        "Bob mustert die Scheine, dann seufzt er und steckt sie ein: "
                        "'Sue hat etwas beobachtet – zwischen uns lief nicht alles so harmonisch. Fragen Sie sie.'"
                    ),
                },
                "who_is_marie": {
                    "label": "Wer ist Marie, und was ist passiert?",
                    "intent": "Ask Bob who Marie is and what happened to her.",
                    "keywords": ["wer ist marie", "was ist passiert", "geliebte", "marie", "verschwunden", "passiert"],
                    "condition": {"type": "knowledge", "value": "ep1_bob_told_disappearance", "not": True},
                    "text": (
                        "Marie ist meine Geliebte – sie wohnt bei Maguy im Gästehaus. "
                        "Gestern Abend habe ich einen Erpresserbrief bekommen, und heute Morgen ist ihr Zimmer leer! "
                        "Sprechen Sie im Salon mit Maguy, sie kann Ihnen alles zeigen."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_bob_told_disappearance"},
                },
                "contradict_argument": {
                    "label": "Konfrontieren: Sue hat Ihren Streit mit Marie beobachtet!",
                    "intent": "Confront Bob with Sue's witness statement about his argument with Marie.",
                    "keywords": ["streit mit marie", "sue hat beobachtet", "sue sagt", "gestritten", "konfrontieren", "streit"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_sue_bob_argument"},
                            {"type": "knowledge", "value": "ep1_bob_contradicted", "not": True},
                        ],
                    },
                    "text": (
                        "Verflucht... ja, wir haben uns gestritten! Aber nur wegen ihres Rufs, "
                        "als ich auf See war. Ich schwöre, ich habe ihr kein Haar gekrümmt! "
                        "Wenn Sie Hilfe brauchen, sagen Sie es mir – ich folge Ihnen."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_bob_contradicted"},
                },
                "contradict_anita_visit": {
                    "label": "Konfrontieren: Chris hat Sie abends in Anitas Zimmer gehört!",
                    "intent": "Confront Bob with Chris overhearing him inside Anita's room in the evening.",
                    "keywords": ["anitas zimmer", "besuch bei anita", "chris hat gehoert", "chris hat gehört", "klirrendes glas", "bei anita"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_chris_heard_bob_anita"},
                            {"type": "knowledge", "value": "ep1_bob_contradicted_anita", "not": True},
                        ],
                    },
                    "text": (
                        "Dieser Schnüffler von der Bamboo... ja, ich war bei Anita! "
                        "Ein Glas ist mir aus der Hand gerutscht, weil ich ihr wegen der Briefe aus Paris "
                        "auf den Zahn gefühlt habe. Sie weiß mehr über Marie, als sie zugibt!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_bob_contradicted_anita"},
                },
                "hidden_extortion_letter": {
                    "label": "Nach dem Erpresserbrief fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about the extortion letter.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_told_disappearance"},
                    "keywords": ["erpresserbrief", "erpressung", "brief", "lösegeld", "loesegeld"],
                    "text": (
                        "In dem Brief stand, ich solle stillhalten und zahlen, wenn ich Marie wiedersehen will. "
                        "Jérôme, ich tue alles, was nötig ist – finden Sie sie einfach!"
                    ),
                },
                "hidden_yesterday_alibi": {
                    "label": "Bob nach gestern Abend und seinem Alibi fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob where he was yesterday evening before the argument testimony.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted", "not": True},
                    "keywords": ["gestern abend", "wo warst du", "wo waren sie", "alibi", "letzte nacht", "gestern"],
                    "text": (
                        "Ich war an Bord der Brisban bei Anton und habe die Trossen kontrolliert, bis mir abends "
                        "dieser verdammte Erpresserbrief zugespielt wurde. Mit Maries Verschwinden habe ich nichts zu tun!"
                    ),
                },
                "hidden_yesterday_alibi_after": {
                    "label": "Bob nach seinem Alibi gestern Abend fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about yesterday evening after his confession about arguing with Marie.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted"},
                    "keywords": ["gestern abend", "wo warst du", "wo waren sie", "alibi", "letzte nacht", "gestern"],
                    "text": (
                        "Ja, ich war gestern kurz bei ihr im Haus und wir hatten diesen unseligen Streit – "
                        "aber danach bin ich sofort zurück an Bord der Brisban gegangen, das schwöre ich!"
                    ),
                },
                "hidden_anton": {
                    "label": "Nach Ihrem Ersten Offizier Anton fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about First Officer Anton.",
                    "keywords": ["anton", "offizier"],
                    "text": (
                        "Anton ist mein treuester Mann an Bord der Brisban. Wortkarg, aber zuverlässig – "
                        "er hält das Schiff klar, während ich nach Marie suche."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about the yacht Brisban.",
                    "keywords": ["brisban", "jacht", "yacht", "kajüte", "kajuete"],
                    "text": (
                        "Die Brisban ist mein ganzer Stolz. Eigentlich wollten wir Sie längst nach Japan bringen, "
                        "bis uns Zyklon Harry in diese verdammte Bucht gezwungen hat."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Maguy.",
                    "condition": {"type": "knowledge", "value": "ep1_reported_to_maguy", "not": True},
                    "keywords": ["maguy", "wirtin"],
                    "text": (
                        "Maguy hat sich gut um Marie gekümmert, während ich auf See war. "
                        "Ich vertraue ihr blind – sprechen Sie mit ihr im Salon."
                    ),
                },
                "hidden_maguy_after": {
                    "label": "Nach Maguy nach dem Bericht über das Piratenbuch fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Maguy after reporting the pirate book to her.",
                    "condition": {"type": "knowledge", "value": "ep1_reported_to_maguy"},
                    "keywords": ["maguy", "wirtin"],
                    "text": (
                        "Gut, dass Sie Maguy über das Piratenbuch informiert haben, Jérôme. "
                        "Sie hält im Salon die Stellung, während wir die Augen offen halten."
                    ),
                },
                "hidden_sue": {
                    "label": "Nach Sue fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Sue.",
                    "keywords": ["sue"],
                    "text": (
                        "Sue ist eine nervöse Klatschbase, die aus jeder Mücke einen Elefanten macht. "
                        "Nehmen Sie nicht alles für bare Münze, was sie erzählt."
                    ),
                },
                "hidden_anita": {
                    "label": "Nach Anita fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Anita.",
                    "keywords": ["anita"],
                    "text": (
                        "Anita hat eine spitze Zunge und hasst jeden, der eine eigene Jacht besitzt. "
                        "Mit ihr ist kein vernünftiges Wort zu reden."
                    ),
                },
                "hidden_bamboo_bruce": {
                    "label": "Nach Bruce und der Bamboo fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Captain Bruce and the Bamboo.",
                    "keywords": ["bamboo", "bruce", "kutter", "fischkutter"],
                    "text": (
                        "Dieser Bruce ist mir höchst verdächtig! Ein verrotteter Fischkutter taucht mitten "
                        "im Sturm auf, und sein Kapitän verkriecht sich wie ein geschlagener Hund in seiner Kajüte."
                    ),
                },
                "hidden_roy_chris": {
                    "label": "Nach Roy und Chris fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Bamboo deckhands Roy and Chris.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["roy", "chris"],
                    "text": (
                        "Die Decksmänner der Bamboo? Chris wirkt nur verängstigt, aber diesen Roy "
                        "habe ich schon öfter beobachtet, wie er vom Pier aus zu Maguys Haus hinüberspäht."
                    ),
                },
                "hidden_roy_chris_after": {
                    "label": "Nach Roy und Chris nach dem Einbruch fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Roy and Chris after Roy's break-in.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["roy", "chris"],
                    "text": (
                        "Dieser verdammte Roy hat meine schlimmsten Befürchtungen bestätigt! "
                        "Und Chris wusste bestimmt mehr, als er zugibt."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach dem alten Fischer Juste fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about fisherman Juste.",
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Ein abergläubischer alter Mann am Strand. Ich habe jetzt wirklich keinen Kopf "
                        "für seine Geistergeschichten."
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Zyklon Harry hat unseren Kurs zerstört und uns auf diesem Felsen festgenagelt. "
                        "Und als wäre das nicht genug, verschwindet ausgerechnet jetzt meine Marie!"
                    ),
                },
                "hidden_jerome_payment": {
                    "label": "Nach der Weiterfahrt nach Japan und der Bezahlung fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about the voyage to Japan and detective payment.",
                    "keywords": ["jérôme", "jerome", "japan", "auftrag", "bezahlung", "geld"],
                    "text": (
                        "Japan muss warten, Jérôme! Retten Sie Marie, und ich sorge dafür, "
                        "dass sich Ihre Mühe fürstlich auszahlt."
                    ),
                },
                "hidden_drugged_tea": {
                    "label": "Bob vom betäubten Tee erzählen",
                    "hidden": True,
                    "intent": "Tell Captain Bob about the drugged tea found in Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_clue_drugged_tea"},
                    "keywords": ["tee", "teetasse", "kampfer", "ammoniak", "betäubt", "betaeubt"],
                    "text": (
                        "Betäubt?! Verflucht noch mal! Jemand hat sie direkt unter Maguys Dach "
                        "außer Gefecht gesetzt – wir dürfen keine Sekunde mehr verlieren!"
                    ),
                },
                "hidden_jewel_box": {
                    "label": "Bob nach dem Schmuckkästchen hinter dem Aquarium fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bob about the jewel box hidden behind Marie's aquarium.",
                    "condition": {"type": "knowledge", "value": "ep1_clue_jewel_box"},
                    "keywords": ["schmuckkästchen", "schmuckkaestchen", "kästchen", "kaestchen", "aquarium"],
                    "text": (
                        "Ein verstecktes Kästchen hinter dem Aquarium? Ich wusste, dass Marie Schmuck besaß, "
                        "aber warum sollte sie es dort verbergen?"
                    ),
                },
                "hidden_lady_black": {
                    "label": "Bob auf die Briefe der 'Lady in Black' ansprechen",
                    "hidden": True,
                    "intent": "Show or ask Captain Bob about the Lady in Black letters.",
                    "show_item": "lady_black_letters_1_3",
                    "condition": {"type": "inventory", "item": "lady_black_letters_1_3"},
                    "keywords": ["lady in black", "schwarze dame", "liebesbriefe", "parfüm", "parfuem"],
                    "text": (
                        "Woher haben Sie diese Briefe?! Wenn Sie mich fragen, steckt diese vorlaute Anita "
                        "dahinter – ich werde Ihnen noch beweisen, dass sie diese Zeilen geschrieben hat!"
                    ),
                },
                "show_bob_letter": {
                    "label": "Bob seinen Brief an Marie zeigen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "bob_letter_to_marie"},
                    "show_item": "bob_letter_to_marie",
                    "keywords": ["brief an marie", "warnbrief", "dein brief", "ihr brief"],
                    "intent": "Confront Captain Bob with his own warning letter to Marie.",
                    "text": (
                        "Bob runzelt die Stirn: 'Ich wollte sie nur warnen, bevor sie sich "
                        "mit den falschen Leuten einlässt. Mehr nicht!'"
                    ),
                },
                "hidden_roy_breakin": {
                    "label": "Bob von Roys Einbruch erzählen",
                    "hidden": True,
                    "intent": "Tell Captain Bob about Roy breaking into Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["einbruch", "bücherschrank", "buecherschrank", "piratenbuch"],
                    "text": (
                        "Dieser Bastard Roy ist in Maries Zimmer eingebrochen?! "
                        "Wenn ich den Kerl in die Finger bekomme, lernt er mich kennen!"
                    ),
                },
            }
        },
    },
    {
        "id": "chris",
        "name": "Chris",
        "img": "face_chris",
        "aliases": ["chris"],
        "desc": "Ein ruhiger, kettenrauchender Seemann der Bamboo mit wachsamen Augen.",
        "location": "pier",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Chris, a quiet sailor on the Bamboo. You noticed Bruce staying in his cabin "
            "and heard strange noises near Maguy's house. "
            "Keep replies terse and factual; never invent clues or reveal future events."
        ),
        "knowledge": [
            "You serve on the fishing trawler Bamboo under Captain Bruce alongside deckhand Roy.",
            "Captain Bruce stayed locked in his cabin for two days, even through Cyclone Harry.",
            "You heard strange noises near Maguy's house last night and distrust Roy.",
        ],
        "schedule": [
            {
                "id": "ep1_chris_afternoon",
                "start_time": 240,
                "end_time": 330,
                "rooms": {"pier": 55, "juste_hut": 45},
                "stay_minutes": 5,
                "priority": 20,
            },
            {
                "id": "ep1_chris_evening_house",
                "start_time": 480,
                "end_time": 510,
                "target": "in_front_of_maguys",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_chris_routine",
                "rooms": {"pier": 60, "chris_cabin": 40},
                "stay_minutes": 5,
                "priority": 0,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange. Passen Sie auf sich auf – besonders auf der Bamboo.",
                "default": "Bruce ist zwei Tage lang nicht aus seiner Kajüte gekommen. Nicht einmal beim Zyklon.",
                "caught_stealing": {
                    "text": "Hände weg von {target}, Detektiv. Ich sehe genau hin.",
                },
                "caught_snooping": {
                    "text": "Was suchen Sie an {target}? Solange ich hier stehe, bleibt das zu.",
                },
                "bruce_behavior": {
                    "label": "Nach Bruce und der Bamboo fragen",
                    "intent": "Ask Chris about Captain Bruce's strange behavior and the Bamboo.",
                    "keywords": ["kapitaen bruce", "kapitän bruce", "bruce verhalten", "was ist mit bruce", "bruce", "schiff"],
                    "text": "Unser Laderaum ist beschädigt, und Bruce ist völlig am Ende. Irgendetwas stimmt hier nicht.",
                    "effect": {"type": "learn", "fact": "ep1_chris_bruce_nervous"},
                },
                "evening_argument_overheard": {
                    "label": "Haben Sie am Abend vor dem Gästehaus etwas gehört?",
                    "intent": "Ask Chris if he overheard anything outside the guesthouse this evening.",
                    "keywords": ["etwas gehoert", "etwas gehört", "vor dem gaestehaus", "vor dem gästehaus", "abend", "geschrei", "stimmen", "gehoert", "gehört"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "time_of_day", "from": "18:00", "to": "06:00"},
                            {"type": "knowledge", "value": "ep1_chris_heard_bob_anita", "not": True},
                        ],
                    },
                    "text": (
                        "Gegen 18 Uhr stand ich vor dem Haus und habe aus Anitas Zimmer laute Stimmen "
                        "und klirrendes Glas gehört. Kapitän Bob war dort drin – ziemlich aufgelöst."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_chris_heard_bob_anita"},
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "intent": "Ask Chris about shipmate Roy.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["roy"],
                    "text": (
                        "Reden Sie nicht zu laut über Roy. Der Kerl ist kein normaler Seemann – "
                        "eiskalte Augen, und er starrt ständig zu Maguys Gästehaus hinüber."
                    ),
                },
                "hidden_roy_after": {
                    "label": "Nach Roy nach dem Einbruch fragen",
                    "hidden": True,
                    "intent": "Ask Chris about Roy after Roy broke into Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["roy"],
                    "text": (
                        "Jetzt sehen Sie selbst, wozu Roy fähig ist. Halten Sie Abstand von ihm, "
                        "Monsieur Lange – der Mann schreckt vor nichts zurück."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo und dem Laderaum fragen",
                    "hidden": True,
                    "intent": "Ask Chris about the Bamboo and its cargo hold.",
                    "keywords": ["bamboo", "laderaum", "fracht", "fischkutter"],
                    "text": (
                        "Angeblich ist der Laderaum durch den Sturm beschädigt, aber Bruce lässt keinen "
                        "von uns in die Nähe der Luke. Irgendetwas verheimlicht er dort unten."
                    ),
                },
                "hidden_bob_brisban": {
                    "label": "Nach Kapitän Bob, Anton und der Brisban fragen",
                    "hidden": True,
                    "intent": "Ask Chris about Captain Bob, Anton, and the Brisban.",
                    "keywords": ["bob", "brisban", "jacht", "yacht", "anton"],
                    "text": (
                        "Die feinen Herren von der Jacht nebenan. Kapitän Bob läuft seit dem Morgen "
                        "wie ein eingesperrter Tiger über den Pier."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie und ihrem Verschwinden fragen",
                    "hidden": True,
                    "intent": "Ask Chris about Marie and her disappearance.",
                    "condition": {"type": "knowledge", "value": "ep1_clue_drugged_tea", "not": True},
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Ich habe sie nur von Weitem gesehen. Aber mir ist aufgefallen, dass Roy "
                        "gestern ziemlich neugierige Fragen über die Gäste bei Maguy gestellt hat."
                    ),
                },
                "hidden_marie_after": {
                    "label": "Nach Marie und dem Betäubungsmittel fragen",
                    "hidden": True,
                    "intent": "Ask Chris about Marie after discovering the drugged tea.",
                    "condition": {"type": "knowledge", "value": "ep1_clue_drugged_tea"},
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Man hat ihr etwas in den Tee gemischt? Verdammt... das trägt genau "
                        "Roys Handschrift: lautlos, kaltblütig und ohne Skrupel."
                    ),
                },
                "hidden_maguy_house": {
                    "label": "Nach Maguys Haus fragen",
                    "hidden": True,
                    "intent": "Ask Chris about Maguy's house and noises heard near it last night.",
                    "keywords": ["maguy", "gästehaus", "gaestehaus", "salon", "geräusche", "geraeusche"],
                    "text": (
                        "Ich halte mich von den Häusern fern, aber letzte Nacht habe ich in der Nähe "
                        "von Maguys Grundstück seltsame Geräusche gehört. Wollte keinen Ärger."
                    ),
                },
                "hidden_pier": {
                    "label": "Nach dem Pier fragen",
                    "hidden": True,
                    "intent": "Ask Chris about the pier and harbor.",
                    "keywords": ["pier", "anlegestelle", "hafen", "bucht"],
                    "text": (
                        "Hier am Pier sieht man alles, was in der Bucht passiert. "
                        "Nach Einbruch der Dunkelheit sollte man hier allerdings die Augen offen halten."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach dem Fischer Juste fragen",
                    "hidden": True,
                    "intent": "Ask Chris about fisherman Juste.",
                    "keywords": ["juste", "fischer", "strand"],
                    "text": (
                        "Der alte Fischer vom Nordstrand? Er macht einen weiten Bogen um die Bamboo, "
                        "als würde auf unserem Schiff ein Fluch liegen."
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Chris about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Selbst als der Zyklon am schlimmsten tobte, ist Bruce keinen Schritt aus seiner "
                        "Kajüte gekommen. Ein Kapitän, der sein Schiff im Sturm meidet – das ist nicht normal."
                    ),
                },
                "hidden_smoking": {
                    "label": "Nach Zigaretten und Feuer fragen",
                    "hidden": True,
                    "intent": "Ask Chris about cigarettes, smoking, or matches.",
                    "keywords": ["feuer", "zigarette", "rauchen", "tabak"],
                    "text": (
                        "Auf diesem Kahn braucht man starke Nerven – und reichlich Tabak. "
                        "Schade, dass meine Streichhölzer langsam feucht werden."
                    ),
                },
                "hidden_cigarette_bud": {
                    "label": "Chris auf die Zigarettenkippe aus Lucies Zimmer ansprechen",
                    "hidden": True,
                    "intent": "Confront Chris with the cigarette butt found in Lucie's room.",
                    "show_item": "cigarette_bud",
                    "condition": {"type": "inventory", "item": "cigarette_bud"},
                    "keywords": ["kippe", "zigarettenkippe", "stummel", "lucies zimmer"],
                    "text": (
                        "Chris zieht die Augenbrauen zusammen und schnippt Asche weg: "
                        "'Ja, meine Marke. Ich habe nur nachgesehen, ob in diesem Haus noch jemand lebt.'"
                    ),
                },
                "hidden_breakin_unidentified": {
                    "label": "Chris auf den noch unaufgeklärten Einbruch ansprechen",
                    "hidden": True,
                    "intent": "Ask Chris what he knows about the break-in at Maguy's house while the culprit is unidentified.",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_roy_breakin_done"},
                            {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                        ],
                    },
                    "keywords": ["einbruch", "bücherschrank", "buecherschrank", "eindringling", "piratenbuch"],
                    "text": (
                        "Bei Maguy ist jemand eingestiegen?! Ich habe vom Pier aus nur gesehen, "
                        "wie vorhin jemand eilig zwischen den Palmen zum Schiff zurückschlich – "
                        "aber ich würde mein Geld darauf verwetten, dass Roy dahintersteckt."
                    ),
                },
                "hidden_roy_breakin": {
                    "label": "Nach Roys Einbruch bei Maguy fragen",
                    "hidden": True,
                    "intent": "Ask Chris about Roy's confirmed break-in at Maguy's house.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["einbruch", "bücherschrank", "buecherschrank", "piratenbuch"],
                    "text": (
                        "Ich wusste, dass Roy etwas ausheckt! Wenn er jetzt sogar Scheiben einschlägt, "
                        "ist ihm jedes Mittel recht."
                    ),
                },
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
            "You are Roy, a cold-blooded sailor from the Bamboo secretly looking for Marie's books and codes. "
            "Feign calm innocence and deflect suspicion. Never confess to searching for codes, breaking into "
            "Marie's room, or harming anyone."
        ),
        "knowledge": [
            "You are a deckhand aboard the fishing trawler Bamboo under Captain Bruce alongside Chris.",
            "The Bamboo put into Maupiti Bay during Cyclone Harry alongside the yacht Brisban.",
            "You claim to know little of Marie and stay near the pier or aboard ship.",
        ],
        "schedule": [
            {
                "id": "ep1_roy_lunch",
                "start_time": 180,
                "end_time": 210,
                "target": "saloon",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_roy_evening_beach",
                "start_time": 480,
                "end_time": 510,
                "target": "north_beach",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_roy_evening_marie",
                "start_time": 510,
                "end_time": 540,
                "target": "marie_room",
                "mandatory": True,
                "priority": 20,
                "condition": {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
            },
            {
                "id": "ep1_roy_routine",
                "rooms": {"roy_cabin": 50, "pier": 50},
                "stay_minutes": 4,
                "priority": 0,
            },
        ],
        "overrides": [
            {
                "id": "ep1_roy_stage_veranda",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "knowledge", "value": "ep1_roy_approaching"},
                        {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                        {"type": "tree_state", "tree": "ep1_roy_breakin", "node": "approaching"},
                        {"type": "time_in_node", "tree": "ep1_roy_breakin", "op": "<", "value": 4},
                    ],
                },
                "target": "in_front_of_maguys",
                "priority": 110,
                "concealed_name": "Eine dunkle Gestalt",
            },
            {
                "id": "ep1_roy_target_marie",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "knowledge", "value": "ep1_roy_approaching"},
                        {"type": "knowledge", "value": "ep1_roy_breakin_done", "not": True},
                    ],
                },
                "target": "marie_room",
                "priority": 100,
                "concealed_name": "Eine dunkle Gestalt",
            },
            {
                "id": "ep1_roy_flee_concealed",
                "condition": {
                    "type": "all",
                    "conditions": [
                        {"type": "knowledge", "value": "ep1_roy_breakin_done"},
                        {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                        {
                            "type": "any",
                            "conditions": [
                                {"type": "npc_location", "npc": "roy", "location": "marie_room"},
                                {"type": "npc_location", "npc": "roy", "location": "saloon"},
                                {"type": "npc_location", "npc": "roy", "location": "in_front_of_maguys"},
                            ],
                        },
                    ],
                },
                "target": "pier",
                "priority": 90,
                "concealed_name": "Eine dunkle Gestalt",
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Monsieur Lange. Genießen Sie die Insel?",
                "default": "Ich kümmere mich um meine eigenen Angelegenheiten.",
                "caught_stealing": {
                    "text": (
                        "Haben Sie den Verstand verloren?! Finger weg von {target}, "
                        "oder Sie lernen meine Fäuste kennen! Raus hier!"
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Raus aus meiner Koje, Schnüffler! Solange ich hier bin, "
                        "rühren Sie {target} nicht an!"
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "intent": "Ask Roy about Marie.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["marie", "verschwinden", "maries zimmer"],
                    "text": (
                        "Eine bedauerliche Geschichte, wie man hört. Aber ich kenne die Dame nicht – "
                        "auf so einer kleinen Insel verbreitet sich Klatsch eben schneller als der Wind."
                    ),
                },
                "hidden_marie_after": {
                    "label": "Roy nach Maries Zimmer fragen",
                    "hidden": True,
                    "intent": "Ask Roy about Marie's room after catching him breaking in.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["marie", "verschwinden", "maries zimmer"],
                    "text": (
                        "Sie stellen zu viele Fragen über diese Frau, Monsieur Lange. "
                        "Kümmern Sie sich um Ihre Rückfahrt, solange Sie noch können."
                    ),
                },
                "hidden_bruce": {
                    "label": "Nach Kapitän Bruce fragen",
                    "hidden": True,
                    "intent": "Ask Roy about Captain Bruce.",
                    "keywords": ["bruce", "kapitän bruce", "kapitaen bruce"],
                    "text": (
                        "Bruce ist überarbeitet und hat schlechte Nerven. Ein paar Tage Ruhe in der Bucht "
                        "werden ihm guttun."
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "intent": "Ask Roy about shipmate Chris.",
                    "keywords": ["chris"],
                    "text": (
                        "Chris raucht zu viel und sieht überall Gespenster. "
                        "Glauben Sie nicht alles, was er vor sich hin brummt."
                    ),
                },
                "hidden_bamboo": {
                    "label": "Nach der Bamboo und dem Laderaum fragen",
                    "hidden": True,
                    "intent": "Ask Roy about the Bamboo and its cargo hold.",
                    "keywords": ["bamboo", "laderaum", "fischkutter"],
                    "text": (
                        "Wir sind nur ein bescheidener Fischkutter mit Sturmschäden. "
                        "Sobald der Rumpf geflickt ist, stechen wir wieder in See."
                    ),
                },
                "hidden_bob_brisban": {
                    "label": "Nach Bob, Anton und der Brisban fragen",
                    "hidden": True,
                    "intent": "Ask Roy about Captain Bob, Anton, and the yacht Brisban.",
                    "keywords": ["bob", "brisban", "anton", "jacht", "yacht"],
                    "text": (
                        "Reiche Jachtbesitzer bringen immer Dramen mit sich. "
                        "Mich interessiert nicht, was auf der Brisban vorgeht."
                    ),
                },
                "hidden_maguy_house": {
                    "label": "Nach Maguys Gästehaus fragen",
                    "hidden": True,
                    "intent": "Ask Roy about Maguy's guesthouse before he is identified as the burglar.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["maguy", "gästehaus", "gaestehaus", "salon", "anita", "sue"],
                    "text": (
                        "Ich meide solche Pensionen. Zu viele neugierige Blicke und zu viel Gerede."
                    ),
                },
                "hidden_maguy_house_after": {
                    "label": "Roy nach Maguys Gästehaus fragen",
                    "hidden": True,
                    "intent": "Ask Roy about Maguy's guesthouse after he was identified as the burglar.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["maguy", "gästehaus", "gaestehaus", "salon", "anita", "sue"],
                    "text": (
                        "Das Gästehaus? Ein Ort voller unvorsichtiger Leute, Monsieur Lange. "
                        "Mehr gibt es dazu nicht zu sagen."
                    ),
                },
                "hidden_confront_witnessed": {
                    "label": "Roy mit dem beobachteten Einbruch konfrontieren",
                    "hidden": True,
                    "intent": "Confront Roy directly about breaking into Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["einbruch", "bücherschrank", "buecherschrank", "piratenbuch"],
                    "text": (
                        "Sie haben gute Augen, Detektiv – oder eine zu blühende Fantasie. "
                        "Passen Sie auf, dass Ihre Neugier Sie auf dieser Insel nicht in Schwierigkeiten bringt."
                    ),
                },
                "hidden_confront_rumor": {
                    "label": "Roy auf den Einbruch in Maries Zimmer ansprechen",
                    "hidden": True,
                    "intent": "Ask Roy about the break-in in Marie's room while the culprit is unidentified.",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_roy_breakin_done"},
                            {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                        ],
                    },
                    "keywords": ["einbruch", "bücherschrank", "buecherschrank", "piratenbuch"],
                    "text": (
                        "Ein Einbruch bei Maguy? Klingt nach Ärger – aber ich war die ganze Zeit "
                        "hier unten und habe damit nichts zu schaffen."
                    ),
                },
                "hidden_pirates": {
                    "label": "Nach Piraten und Schmuggel fragen",
                    "hidden": True,
                    "intent": "Ask Roy about pirate legends, smuggling, or secret codes.",
                    "keywords": ["piraten", "schmuggel", "schatz", "code"],
                    "text": (
                        "Piratengeschichten? Das ist etwas für Touristen und alte Fischer, Monsieur Lange, "
                        "nicht für Männer meines Schlags."
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Roy about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Eine lästige Verzögerung, weiter nichts. Selbst der stärkste Sturm legt sich irgendwann."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach dem Fischer Juste fragen",
                    "hidden": True,
                    "intent": "Ask Roy about fisherman Juste.",
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Alte Männer auf kleinen Inseln erzählen gern Schauermärchen, um sich wichtig zu machen."
                    ),
                },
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
            "You are Anita, outspoken and suspicious of the sailors. "
            "Keep your tone sharp and guarded, and never invent clues or reveal private whispers unless directly confronted."
        ),
        "knowledge": [
            "You stay at Maguy's guesthouse and are politically outspoken.",
            "Sue is your best friend; you deeply distrust the Bamboo's sailors and rich yacht owners.",
            "You saw Roy sneaking past the garden yesterday.",
        ],
        "schedule": [
            {
                "id": "ep1_anita_morning_room",
                "start_time": 0,
                "end_time": 60,
                "target": "anita_room",
                "mandatory": True,
                "priority": 10,
            },
            {
                "id": "ep1_anita_lunch",
                "start_time": 180,
                "end_time": 210,
                "target": "saloon",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_anita_afternoon",
                "start_time": 240,
                "end_time": 330,
                "rooms": {"south_beach": 60, "anita_room": 40},
                "stay_minutes": 5,
                "priority": 20,
            },
            {
                "id": "ep1_anita_afternoon_catchup",
                "start_time": 330,
                "end_time": 375,
                "target": "anita_room",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_anita_evening_room",
                "start_time": 480,
                "end_time": 510,
                "target": "anita_room",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_anita_routine",
                "rooms": {"anita_room": 75, "kitchen": 25},
                "stay_minutes": 6,
                "priority": 0,
            },
        ],
        "dialogue": {
            "default": {
                "greeting": "Was wollen Sie von mir, Detektiv?",
                "default": "Die Seeleute der Bamboo führen etwas im Schilde.",
                "caught_stealing": {
                    "text": (
                        "Spinnen Sie eigentlich, Monsieur Lange?! Nehmen Sie sofort Ihre Finger von {target}, "
                        "sonst lernt ganz Maupiti den feinen Privatdetektiv kennen!"
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Raus aus meinen Sachen! Nur weil Sie einen Anzug tragen, haben Sie noch lange "
                        "kein Recht, an {target} herumzuschnüffeln!"
                    ),
                },
                "bribe": {
                    "label": "Ihr ein paar Dollar zustecken",
                    "intent": "Offer Anita a cash bribe for insider rumors.",
                    "keywords": ["bestechen", "bestechung", "schmiergeld", "dollar geben", "dollar", "bezahlen", "geld anbieten", "geld geben"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_bribed_anita", "not": True},
                            {
                                "type": "resource",
                                "item": "dollars",
                                "amount": 20,
                                "op": ">=",
                            },
                        ],
                    },
                    "transaction": "bribe_anita",
                    "text": (
                        "Anita lässt die Scheine in ihrer Bluse verschwinden: "
                        "'Bruce hat am Strand von den Vargas-Brüdern gesprochen.'"
                    ),
                },
                "bribe_smuggling_bonus": {
                    "label": "Nach den Hintergründen der Schmuggel-Notizen fragen",
                    "intent": "Ask bribed Anita about the background of the smuggling notes you found.",
                    "keywords": ["schmuggel-notizen", "warum schmuggel", "hintergruende", "hintergründe", "hintergrund", "fracht", "notizen", "flugblatt"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_bribed_anita"},
                            {
                                "type": "any",
                                "conditions": [
                                    {"type": "inventory", "item": "pamphlet"},
                                    {"type": "inventory", "item": "garden_paper"},
                                ],
                            },
                            {"type": "knowledge", "value": "ep1_anita_smuggling_tip", "not": True},
                        ],
                    },
                    "text": (
                        "Sie haben also die Zettel gefunden... Gut: Die Bamboo transportiert nicht nur Fisch. "
                        "Bruce und Roy schmuggeln hier im Schatten des Zyklons verbotene Fracht."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_anita_smuggling_tip"},
                },
                "hidden_pamphlet_newspaper": {
                    "label": "Anita auf Flugblatt und Pariser Zeitung ansprechen",
                    "hidden": True,
                    "intent": "Confront Anita about her political pamphlet or Paris newspaper.",
                    "show_item": ["pamphlet", "newspaper"],
                    "condition": {
                        "type": "any",
                        "conditions": [
                            {"type": "inventory", "item": "pamphlet"},
                            {"type": "inventory", "item": "newspaper"},
                        ],
                    },
                    "keywords": ["flugblatt", "pamphlet", "zeitung", "paris"],
                    "text": (
                        "Anita hebt stolz das Kinn: 'Jemand muss aussprechen, was auf diesen Inseln "
                        "vor sich geht! Und was in Paris geschah, geht Sie überhaupt nichts an.'"
                    ),
                },
                "show_garden_paper": {
                    "label": "Anita den zerknitterten Schmuggel-Zettel zeigen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "garden_paper"},
                    "show_item": "garden_paper",
                    "keywords": ["schmuggelzettel", "schmuggel-zettel", "zettel aus dem garten", "zerknitterter zettel"],
                    "intent": "Show Anita the crumpled smuggling note found under the garden stone slab.",
                    "text": (
                        "Anita wirft einen verächtlichen Blick auf den Zettel: "
                        "'Na bitte! Genau vor diesem Dreck von der Bamboo habe ich Sie gewarnt.'"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_anita_smuggling_tip"},
                },
                "hidden_sue": {
                    "label": "Nach Sue fragen",
                    "hidden": True,
                    "intent": "Ask Anita about her friend Sue.",
                    "keywords": ["sue"],
                    "text": (
                        "Sue ist meine Freundin, also lassen Sie sie aus Ihren Verhören heraus! "
                        "Sie ist ohnehin schon mit den Nerven am Ende."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "intent": "Ask Anita about innkeeper Maguy.",
                    "keywords": ["maguy", "wirtin"],
                    "text": (
                        "Maguy schuftet hier Tag und Nacht, aber sie ist viel zu gutgläubig, "
                        "was die Männer unten am Hafen angeht."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "intent": "Ask Anita about Marie and her disappearance.",
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Marie hat kaum mit jemandem gesprochen. Aber niemand verschwindet einfach "
                        "durch ein zersplittertes Fenster, ohne dass jemand nachgeholfen hat."
                    ),
                },
                "hidden_bob_brisban": {
                    "label": "Nach Bob, Anton und der Brisban fragen",
                    "hidden": True,
                    "intent": "Ask Anita about Captain Bob, Anton, and the Brisban.",
                    "keywords": ["bob", "brisban", "anton", "jacht", "yacht"],
                    "text": (
                        "Diese reichen Jachtbesitzer glauben, mit Geld könnten sie alles kaufen – "
                        "sogar die Wahrheit. Fragen Sie Bob doch mal, warum er sich gestern so aufgeführt hat!"
                    ),
                },
                "hidden_bamboo_sailors": {
                    "label": "Nach den Seeleuten der Bamboo fragen",
                    "hidden": True,
                    "intent": "Ask Anita about the Bamboo's sailors before Roy is identified.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "seeleute", "fischkutter"],
                    "text": (
                        "Ich habe diesen Roy gestern am Garten vorbeischleichen sehen. "
                        "Die ganze Mannschaft der Bamboo ist mir zuwider!"
                    ),
                },
                "hidden_bamboo_sailors_after": {
                    "label": "Nach den Seeleuten der Bamboo nach dem Einbruch fragen",
                    "hidden": True,
                    "intent": "Ask Anita about the Bamboo sailors after Roy broke into Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "seeleute", "fischkutter"],
                    "text": (
                        "Ich habe es doch gewusst! Erst schleicht dieser Roy um den Garten, und jetzt "
                        "bricht er hier ein! Werfen Sie diese Verbrecher endlich von der Insel!"
                    ),
                },
                "hidden_lucie": {
                    "label": "Nach Lucie fragen",
                    "hidden": True,
                    "intent": "Ask Anita about Lucie's sudden departure.",
                    "condition": {"type": "knowledge", "value": "ep1_knows_lucie_left"},
                    "keywords": ["lucie", "verschlossenes zimmer"],
                    "text": (
                        "Lucie hatte plötzlich furchtbare Eile abzureisen. "
                        "In diesem Haus hat doch jeder irgendetwas zu verbergen."
                    ),
                },
                "hidden_whispering": {
                    "label": "Nach dem Flüstern in Anitas Zimmer fragen",
                    "hidden": True,
                    "intent": "Ask Anita about the whispering heard from her room.",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_overheard_piano_hint", "not": True},
                        ],
                    },
                    "keywords": ["flüstern", "fluestern", "stimmen", "anitas zimmer"],
                    "text": (
                        "Was geht es Sie an, worüber Sue und ich in meinem Zimmer sprechen?! "
                        "Detektiv hin oder her – hören Sie auf, an fremden Türen zu lauschen!"
                    ),
                },
                "hidden_whispering_after": {
                    "label": "Anita auf die belauschten Worte über Münze und Klavier ansprechen",
                    "hidden": True,
                    "intent": "Confront Anita with the overheard words about a coin and the saloon piano.",
                    "condition": {"type": "knowledge", "value": "ep1_overheard_piano_hint"},
                    "keywords": ["flüstern", "fluestern", "stimmen", "anitas zimmer", "münze", "muenze", "klavier"],
                    "text": (
                        "Sie… Sie haben gelauscht?! Halten Sie Sue da heraus, Monsieur Lange, "
                        "und fassen Sie das Klavier nicht an, wenn Sie keinen Ärger wollen!"
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Anita about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Der Sturm hält uns hier alle wie in einem Käfig fest – "
                        "zusammen mit diesen zwielichtigen Kerlen vom Pier."
                    ),
                },
                "hidden_juste": {
                    "label": "Nach dem Fischer Juste fragen",
                    "hidden": True,
                    "intent": "Ask Anita about old fisherman Juste.",
                    "keywords": ["juste", "fischer"],
                    "text": (
                        "Juste ist einer der wenigen ehrlichen Menschen auf dieser Insel, "
                        "auch wenn er manchmal in Rätseln spricht."
                    ),
                },
                "hidden_drugged_tea": {
                    "label": "Nach Maries betäubtem Tee fragen",
                    "hidden": True,
                    "intent": "Ask Anita about the drugged tea found in Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_clue_drugged_tea"},
                    "keywords": ["tee", "teetasse", "kampfer", "ammoniak", "betäubt", "betaeubt"],
                    "text": (
                        "Betäubt im eigenen Salon? Wenn jemand so skrupellos vorgeht, "
                        "dann ist hier niemand mehr sicher!"
                    ),
                },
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
            "You are Anton, quiet first mate of the Brisban. "
            "Stay reserved and brief; do not volunteer details about your night watch unless bribed, "
            "and never invent clues."
        ),
        "knowledge": [
            "You are First Officer aboard Captain Bob's yacht Brisban.",
            "Last night a shadowy figure hurried from the pier toward Maguy's guesthouse.",
            "You distrust the Bamboo's crew, who guard their cargo hold closely.",
        ],
        "schedule": [
            {"id": "ep1_anton_routine", "rooms": {"anton_cabin": 60, "corridor": 40}, "stay_minutes": 5, "priority": 0}
        ],
        "dialogue": {
            "default": {
                "greeting": "Tag, Monsieur Lange.",
                "default": "Ich war gestern auf Wache. Mehr sage ich nicht.",
                "caught_stealing": {
                    "text": (
                        "Stopp, Monsieur Lange. {target} bleibt hier in meiner Kajüte. "
                        "Legen Sie es wieder hin."
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Detektiv hin oder her – an {target} wird nicht herumgeschnüffelt, "
                        "solange ich hier stehe."
                    ),
                },
                "bribe": {
                    "label": "Ihm ein paar Dollar zustecken",
                    "intent": "Offer First Officer Anton a cash bribe.",
                    "keywords": ["bestechen", "bestechung", "schmiergeld", "dollar geben", "dollar", "bezahlen", "geld anbieten", "geld geben"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_bribed_anton", "not": True},
                            {
                                "type": "resource",
                                "item": "dollars",
                                "amount": 15,
                                "op": ">=",
                            },
                        ],
                    },
                    "transaction": "bribe_anton",
                    "text": (
                        "Anton steckt das Geld wortlos ein, dann murmelt er: "
                        "'Ich war nicht die ganze Nacht auf Wache.'"
                    ),
                },
                "bribe_night_bonus": {
                    "label": "Noch einmal nach seinen nächtlichen Beobachtungen am Pier fragen",
                    "intent": "Ask bribed Anton again about what he observed at the pier at night.",
                    "keywords": ["naechtliche beobachtungen", "nächtliche beobachtungen", "nachts am pier", "taschenlampe", "beobachtet", "nachts", "wache", "pier"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_bribed_anton"},
                            {"type": "time_of_day", "phase": "dark"},
                            {"type": "knowledge", "value": "ep1_anton_night_tip", "not": True},
                        ],
                    },
                    "text": (
                        "Im Dunkeln sieht man vom Deck aus mehr, Monsieur Lange: "
                        "Roy schleicht sich nachts immer wieder mit einer Taschenlampe zum Laderaum der Bamboo."
                    ),
                    "effect": {"type": "learn", "fact": "ep1_anton_night_tip"},
                },
                "hidden_bob": {
                    "label": "Nach Kapitän Bob fragen",
                    "hidden": True,
                    "intent": "Ask Anton about Captain Bob before Bob's confession.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted", "not": True},
                    "keywords": ["bob", "kapitän bob", "kapitaen bob"],
                    "text": (
                        "Kapitän Bob ist ein guter Seemann, aber wenn es um Marie geht, "
                        "verliert er leicht die Beherrschung."
                    ),
                },
                "hidden_bob_after": {
                    "label": "Nach Kapitän Bob nach seinem Geständnis fragen",
                    "hidden": True,
                    "intent": "Ask Anton about Captain Bob after Bob admitted arguing with Marie.",
                    "condition": {"type": "knowledge", "value": "ep1_bob_contradicted"},
                    "keywords": ["bob", "kapitän bob", "kapitaen bob"],
                    "text": (
                        "Gut, dass Bob Ihnen gegenüber reinen Tisch gemacht hat. "
                        "Wenn es darauf ankommt, steht er seinen Mann."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "intent": "Ask Anton about Marie.",
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Ich halte mich aus Landgeschichten heraus. Aber gestern Abend war Bob "
                        "jedenfalls völlig aufgelöst."
                    ),
                },
                "hidden_brisban": {
                    "label": "Nach der Brisban und der Wache fragen",
                    "hidden": True,
                    "intent": "Ask Anton about the sailing yacht Brisban (the large two-masted vessel), its safety/condition, or his night watch aboard.",
                    "condition": {"type": "knowledge", "value": "ep1_bribed_anton", "not": True},
                    "keywords": ["brisban", "jacht", "yacht", "wache"],
                    "text": (
                        "Die Brisban hat den Zyklon ohne Schaden überstanden. "
                        "Ich habe die ganze Nacht Wache geschoben, wie es sich gehört."
                    ),
                },
                "hidden_brisban_after": {
                    "label": "Nach Antons unvollständiger Nachtwache auf der Brisban fragen",
                    "hidden": True,
                    "intent": "Ask bribed Anton about his incomplete watch aboard the Brisban.",
                    "condition": {"type": "knowledge", "value": "ep1_bribed_anton"},
                    "keywords": ["brisban", "jacht", "yacht", "wache"],
                    "text": (
                        "Die Brisban liegt sicher am Pier. Wie gesagt – meine Wache war "
                        "nicht lückenlos, aber mehr weiß ich über den Vorfall nicht."
                    ),
                },
                "hidden_bamboo_crew": {
                    "label": "Nach der Bamboo und ihrer Besatzung fragen",
                    "hidden": True,
                    "intent": "Ask Anton about the Bamboo and its crew.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "fischkutter"],
                    "text": (
                        "Ein merkwürdiger Kutter. Die Crew bewacht ihren Laderaum, "
                        "als lägen dort Goldbarren statt Fischen."
                    ),
                },
                "hidden_bamboo_crew_after": {
                    "label": "Nach der Bamboo und Roys Einbruch fragen",
                    "hidden": True,
                    "intent": "Ask Anton about the Bamboo after Roy's break-in.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["bamboo", "bruce", "roy", "chris", "fischkutter"],
                    "text": (
                        "Ich wusste, dass mit diesem Kutter etwas faul ist. "
                        "Normale Fischer brechen nicht in Gästehäuser ein."
                    ),
                },
                "hidden_night_watch": {
                    "label": "Nach Beobachtungen in der letzten Nacht fragen",
                    "hidden": True,
                    "intent": "Ask Anton what he observed during the night near the pier.",
                    "keywords": ["nacht", "gestern", "pier", "schritte"],
                    "text": (
                        "Spät in der Nacht huschte eine Gestalt vom Pier Richtung Gästehaus. "
                        "Es war zu dunkel, um ein Gesicht zu erkennen, aber es war keiner von der Brisban."
                    ),
                },
                "hidden_maguy_house": {
                    "label": "Nach Maguys Gästehaus fragen",
                    "hidden": True,
                    "intent": "Ask Anton about Maguy's guesthouse.",
                    "keywords": ["maguy", "gästehaus", "gaestehaus", "salon", "sue", "anita"],
                    "text": (
                        "Ich bleibe lieber an Bord. In Pensionen wird mir zu viel geredet."
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Anton about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Ein schwerer Zyklon. Ohne ihn wären wir längst auf dem offenen Meer Richtung Japan."
                    ),
                },
                "hidden_jerome_japan": {
                    "label": "Nach Jérôme und der Fahrt nach Japan fragen",
                    "hidden": True,
                    "intent": "Ask Anton about Jerome's interrupted trip to Japan.",
                    "keywords": ["jérôme", "jerome", "japan", "auftrag"],
                    "text": (
                        "Ich weiß, dass Sie Detektiv sind, Monsieur Lange. "
                        "Sieht aus, als hätte die Arbeit Sie schon vor Japan eingeholt."
                    ),
                },
                "hidden_bob_argument": {
                    "label": "Nach dem Streit zwischen Bob und Marie fragen",
                    "hidden": True,
                    "intent": "Ask Anton about the argument between Captain Bob and Marie.",
                    "condition": {"type": "knowledge", "value": "ep1_sue_bob_argument"},
                    "keywords": ["streit", "krach", "eifersucht"],
                    "text": (
                        "Ja, die beiden haben gestritten. Eifersucht eben – aber Bob würde "
                        "seiner eigenen Geliebten nichts antun."
                    ),
                },
            }
        },
    },
    {
        "id": "bruce",
        "name": "Bruce",
        "img": "face_bruce",
        "aliases": ["bruce", "kapitaen bruce", "kapitän bruce"],
        "desc": "Kapitän des Fischkutters Bamboo. Er hat tiefe Augenringe und wirkt extrem nervös.",
        "location": "bruce_cabin",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Bruce, exhausted and irritable captain of the Bamboo. "
            "Stay gruff and defensive; never confess to smuggling or discuss the Vargas brothers, "
            "and never invent clues."
        ),
        "knowledge": [
            "You captain the fishing trawler Bamboo with crewmen Roy and Chris.",
            "You claim storm damage closed the cargo hold and insist on being left alone in your cabin.",
            "You refuse to discuss the Vargas brothers or pirates.",
        ],
        "schedule": [
            {
                "id": "ep1_bruce_lunch",
                "start_time": 180,
                "end_time": 210,
                "target": "saloon",
                "mandatory": True,
                "priority": 20,
            },
            {"id": "ep1_bruce_routine", "rooms": {"bruce_cabin": 60, "pier": 40}, "stay_minutes": 5, "priority": 0},
        ],
        "dialogue": {
            "default": {
                "greeting": "Gehen Sie mir aus dem Weg, Detektiv!",
                "default": "Ich habe Kopfschmerzen, lassen Sie mich in Ruhe.",
                "caught_stealing": {
                    "text": (
                        "Verdammt noch mal, was fassen Sie {target} an?! Runter von meinem Kutter, "
                        "bevor ich vergesse, wer Sie sind!"
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Finger weg von {target}! In meiner Kajüte haben Sie nichts verloren, Detektiv – raus!"
                    ),
                },
                "hidden_bamboo_hold": {
                    "label": "Nach der Bamboo und dem Laderaum fragen",
                    "hidden": True,
                    "intent": "Ask Captain Bruce about the Bamboo and its damaged cargo hold.",
                    "keywords": ["bamboo", "laderaum", "fracht", "schaden", "fischkutter"],
                    "text": (
                        "Der Sturm hat unseren Laderaum aufgerissen, verdammt noch mal! "
                        "Und Sie haben da unten nichts verloren – bleiben Sie von meiner Luke weg!"
                    ),
                },
                "hidden_opium_pipe": {
                    "label": "Bruce auf die Opiumpfeife ansprechen",
                    "hidden": True,
                    "intent": "Confront Bruce about the opium pipe from his cabin.",
                    "show_item": "opium_pipe",
                    "condition": {"type": "inventory", "item": "opium_pipe"},
                    "keywords": ["opium", "pfeife", "opiumpfeife"],
                    "text": (
                        "Bruce fährt fahrig über sein Gesicht: 'Lassen Sie die Finger von meinen Sachen! "
                        "Manchmal braucht ein Mann etwas, um die Stimmen im Kopf zum Schweigen zu bringen.'"
                    ),
                },
                "hidden_bamboo_log": {
                    "label": "Bruce auf die Lücken im Logbuch der Bamboo ansprechen",
                    "hidden": True,
                    "intent": "Confront Bruce about the gaps in the Bamboo's ship log.",
                    "show_item": "bamboo_log",
                    "condition": {"type": "inventory", "item": "bamboo_log"},
                    "keywords": ["logbuch", "bordbuch", "eintraege", "einträge"],
                    "text": (
                        "'Im Sturm hat niemand Zeit für saubere Schreibarbeit!' faucht Bruce nervös. "
                        "'Schließen Sie das Buch und verschwinden Sie aus meiner Kajüte!'"
                    ),
                },
                "hidden_vargas": {
                    "label": "Bruce nach den Vargas-Brüdern fragen",
                    "hidden": True,
                    "intent": "Ask Bruce about the legend of the Vargas brothers (two Spanish sailors/pirates) and their hidden treasure cave.",
                    "keywords": ["vargas", "brüder", "brueder", "schatzhöhle", "schatzhoehle"],
                    "text": (
                        "Bruce erstarrt kurz und winkt dann ab: 'Altes Seemannsgarn nach zu viel Rum! "
                        "Vergessen Sie die Vargas-Brüder und ihre verdammte Höhle.'"
                    ),
                },
                "show_bullet": {
                    "label": "Bruce die Patronenhülse aus dem Laderaum zeigen",
                    "hidden": True,
                    "condition": {"type": "inventory", "item": "bullet"},
                    "show_item": "bullet",
                    "keywords": ["patrone", "patronenhülse", "patronenhuelse", "hülse", "huelse"],
                    "intent": "Show Captain Bruce the spent cartridge casing found in the Bamboo's cargo hold.",
                    "text": (
                        "Bruce blickt finster auf die Hülse: 'Im Sturm fliegt vieles durch die Bilge. "
                        "Wenn Sie dort unten herumschnüffeln, ist das Ihr Risiko!'"
                    ),
                },
                "hidden_roy": {
                    "label": "Nach Roy fragen",
                    "hidden": True,
                    "intent": "Ask Bruce about deckhand Roy before Roy is identified.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified", "not": True},
                    "keywords": ["roy"],
                    "text": (
                        "Roy macht seine Arbeit und hält den Mund. Das sollten Sie sich mal abgucken!"
                    ),
                },
                "hidden_roy_after": {
                    "label": "Nach Roy nach dem Einbruch fragen",
                    "hidden": True,
                    "intent": "Ask Bruce about Roy after catching Roy breaking into Marie's room.",
                    "condition": {"type": "knowledge", "value": "ep1_roy_identified"},
                    "keywords": ["roy"],
                    "text": (
                        "Was Roy an Land treibt, geht mich nichts an! "
                        "Schieben Sie mir nicht seine Dummheiten in die Schuhe!"
                    ),
                },
                "hidden_chris": {
                    "label": "Nach Chris fragen",
                    "hidden": True,
                    "intent": "Ask Bruce about sailor Chris.",
                    "keywords": ["chris"],
                    "text": (
                        "Chris qualmt wie ein Schlot und redet zu viel, wenn ihm langweilig ist. "
                        "Hören Sie nicht auf sein Geschwätz."
                    ),
                },
                "hidden_cabin_isolation": {
                    "label": "Nach Bruces Rückzug in seine Kajüte fragen",
                    "hidden": True,
                    "intent": "Ask Bruce why he stayed locked inside his cabin for two days.",
                    "condition": {"type": "knowledge", "value": "ep1_chris_bruce_nervous"},
                    "keywords": ["kajüte", "kajuete", "kopfschmerzen", "schlaf"],
                    "text": (
                        "Wenn ich zwei Tage lang in meiner eigenen Kajüte bleibe, geht das "
                        "weder Chris noch irgendeinen Schnüffler etwas an!"
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie und Maguys Gästehaus fragen",
                    "hidden": True,
                    "intent": "Ask Bruce about Marie and Maguy's guesthouse.",
                    "keywords": ["marie", "verschwinden", "gästehaus", "gaestehaus", "maguy"],
                    "text": (
                        "Ich kenne keine Marie und war nicht in diesem Gästehaus! "
                        "Ich habe genug eigene Probleme an Bord."
                    ),
                },
                "hidden_bob_brisban": {
                    "label": "Nach Kapitän Bob und der Brisban fragen",
                    "hidden": True,
                    "intent": "Ask Bruce about Captain Bob, Anton, and the yacht Brisban.",
                    "keywords": ["bob", "brisban", "anton", "jacht", "yacht"],
                    "text": (
                        "Dieser schnöselige Jachtkapitän soll sich um seinen eigenen Kahn kümmern "
                        "und meine Mannschaft in Frieden lassen!"
                    ),
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Bruce about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter"],
                    "text": (
                        "Verfluchter Zyklon Harry! Ohne dieses Unwetter wären wir nie "
                        "in dieser gottverlassenen Bucht gelandet."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Bruce auf Piraten und Schmuggel ansprechen",
                    "hidden": True,
                    "intent": "Ask Bruce about pirates, smuggling, or the pirate book.",
                    "condition": {"type": "knowledge", "value": "ep1_found_pirates_book"},
                    "keywords": ["piraten", "schmuggel", "piratenbuch"],
                    "text": (
                        "Was für ein Unsinn! Scheren Sie sich mit Ihren Piratenmärchen "
                        "zum Teufel, Detektiv!"
                    ),
                },
            }
        },
    },
    {
        "id": "juste",
        "name": "Juste",
        "img": "face_juste",
        "aliases": ["juste", "fischer"],
        "desc": "Ein alter, abergläubischer Fischer von Maupiti.",
        "location": "north_beach",
        "behavior_id": "routine",
        "can_open_doors": True,
        "speed": 1.0,
        "personality": (
            "You are Juste, an old superstitious fisherman on Maupiti. "
            "Speak cautiously of bad omens and deflect talk of the wig as seaweed unless confronted or bribed. "
            "Never invent concrete plot facts."
        ),
        "knowledge": [
            "You are an old fisherman who lives in a modest hut near the north beach of Maupiti.",
            "You tend your fishing nets along the shore and know the island's beaches, well, and pirate folklore.",
            "You consider the cyclone and strangers from the ships bad omens.",
        ],
        "schedule": [
            {
                "id": "ep1_juste_lunch",
                "start_time": 180,
                "end_time": 210,
                "target": "saloon",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_juste_evening_beach",
                "start_time": 480,
                "end_time": 510,
                "target": "north_beach",
                "mandatory": True,
                "priority": 20,
            },
            {
                "id": "ep1_juste_late_evening_hut",
                "start_time": 540,
                "end_time": 570,
                "target": "juste_hut",
                "mandatory": True,
                "priority": 20,
            },
            {"id": "ep1_juste_routine", "rooms": {"north_beach": 70, "juste_hut": 30}, "stay_minutes": 5, "priority": 0},
        ],
        "dialogue": {
            "default": {
                "greeting": "Der Sturm hat böse Dinge an den Strand gespült, Monsieur.",
                "default": "Ich bleibe bei meinen Netzen.",
                "caught_stealing": {
                    "text": (
                        "Halt, Monsieur! Das gehört einem alten Mann – legen Sie {target} sofort wieder zurück! "
                        "Fremde Finger bringen Unglück."
                    ),
                },
                "caught_snooping": {
                    "text": (
                        "Was suchen Sie an {target}, Monsieur? In meiner Hütte gibt es keine Antworten "
                        "für ungeduldige Augen."
                    ),
                },
                "bribe": {
                    "label": "Ihm ein paar Dollar zustecken",
                    "intent": "Offer old fisherman Juste a cash bribe.",
                    "keywords": ["bestechen", "bestechung", "schmiergeld", "dollar geben", "dollar", "bezahlen", "geld anbieten", "geld geben"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_maguy_briefed"},
                            {"type": "knowledge", "value": "ep1_bribed_juste", "not": True},
                            {
                                "type": "resource",
                                "item": "dollars",
                                "amount": 10,
                                "op": ">=",
                            },
                        ],
                    },
                    "transaction": "bribe_juste",
                    "text": (
                        "Juste steckt das Geld weg und murmelt: "
                        "'Die Algen am Nordstrand waren gelb. Gelb wie eine Perücke.'"
                    ),
                },
                "confront_wig": {
                    "label": "Konfrontieren: Sue hat Sie am Nordstrand mit einer Perücke gesehen!",
                    "intent": "Confront Juste with Sue's report that he pulled a wig out of his net at the north beach.",
                    "keywords": [
                        "sue hat gesehen",
                        "aus dem netz",
                        "im netz",
                        "fischernetz",
                        "nordstrand peruecke",
                        "nordstrand perücke",
                        "blond",
                        "blonde",
                        "seegras",
                        "peruecke",
                        "perücke",
                    ],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_sue_saw_juste_wig"},
                            {"type": "knowledge", "value": "ep1_juste_wig_contradicted", "not": True},
                        ],
                    },
                    "text": (
                        "Das Mädchen redet zu viel! Es war... es war nur verheddertes Seegras! "
                        "Kein Mensch sollte so etwas in meine Netze werfen – es bringt Unglück!"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_juste_wig_contradicted"},
                },
                "confront_burnt_wig": {
                    "label": "Juste die angesengte Perücke aus seiner Hütte zeigen",
                    "intent": "Show or confront Juste with the burnt wig from his hut stove.",
                    "keywords": ["angesengte peruecke", "angesengte perücke", "verbrannte peruecke", "verbrannte perücke", "angesengt", "verbrannt", "feuer", "ofen"],
                    "show_item": "burnt_wig",
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "inventory", "item": "burnt_wig"},
                            {"type": "knowledge", "value": "ep1_juste_confessed_wig", "not": True},
                        ],
                    },
                    "text": (
                        "Juste weicht erschrocken zurück: 'Sie haben sie gefunden! Ja, ich habe sie ins Feuer "
                        "geworfen! Sie lag im Netz am Nordstrand – ein böses Omen, sage ich Ihnen!'"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_juste_confessed_wig"},
                },
                "bribe_wig_bonus": {
                    "label": "Nach Ihrem Schweigegeld noch einmal wegen der Perücke nachhaken",
                    "intent": "Press bribed Juste again for the truth about the wig in his net.",
                    "keywords": ["schweigegeld", "wahrheit ueber peruecke", "wahrheit über perücke", "nachhaken", "algen"],
                    "condition": {
                        "type": "all",
                        "conditions": [
                            {"type": "knowledge", "value": "ep1_bribed_juste"},
                            {"type": "knowledge", "value": "ep1_sue_saw_juste_wig"},
                            {"type": "knowledge", "value": "ep1_juste_confessed_wig", "not": True},
                        ],
                    },
                    "text": (
                        "Juste seufzt schwer und blickt zu Boden: 'Also gut, Monsieur – ich habe die blonde "
                        "Perücke aus dem Netz gezogen und in meiner Hütte verbrannt, um den Fluch zu brechen.'"
                    ),
                    "effect": {"type": "learn", "fact": "ep1_juste_confessed_wig"},
                },
                "hidden_cyclone": {
                    "label": "Nach Zyklon Harry fragen",
                    "hidden": True,
                    "intent": "Ask Juste about Cyclone Harry.",
                    "keywords": ["zyklon", "harry", "sturm", "unwetter", "sturmflut"],
                    "text": (
                        "Zyklon Harry war kein gewöhnlicher Sturm, Monsieur. Er hat das alte Unglück "
                        "vom Meeresgrund aufgewühlt und fremde Schatten in unsere Bucht gespült."
                    ),
                },
                "hidden_marie": {
                    "label": "Nach Marie fragen",
                    "hidden": True,
                    "intent": "Ask Juste about Marie.",
                    "keywords": ["marie", "verschwinden"],
                    "text": (
                        "Die junge Frau bei Maguy? Sie trug ein schweres Geheimnis mit sich herum. "
                        "Der Vogel des Unglücks hat gestern Abend dreimal über dem Haus geschrien."
                    ),
                },
                "hidden_maguy": {
                    "label": "Nach Maguy fragen",
                    "hidden": True,
                    "intent": "Ask Juste about innkeeper Maguy.",
                    "keywords": ["maguy", "gästehaus", "gaestehaus"],
                    "text": (
                        "Maguy ist eine fromme Frau, aber Gebete allein halten die Gier "
                        "fremder Männer nicht von ihrer Schwelle fern."
                    ),
                },
                "hidden_sailors": {
                    "label": "Nach den Schiffen und Seeleuten fragen",
                    "hidden": True,
                    "intent": "Ask Juste about the ships and sailors in the bay.",
                    "keywords": ["bamboo", "brisban", "seeleute", "bob", "bruce", "roy", "chris"],
                    "text": (
                        "Ich traue keinem der Fremden von den Schiffen. Besonders jene vom Fischkutter "
                        "haben Kälte in den Augen, die nichts Gutes verheißt."
                    ),
                },
                "hidden_beaches": {
                    "label": "Nach den Stränden und dem Gezeitenteich fragen",
                    "hidden": True,
                    "intent": "Ask Juste about the beaches, bay, and tidal pond.",
                    "keywords": ["strand", "nordstrand", "südstrand", "suedstrand", "gezeitenteich", "teich", "meer", "bucht"],
                    "text": (
                        "Ich kenne jeden Stein zwischen Nordstrand, Südstrand und dem Gezeitenteich. "
                        "Nach einem Zyklon spuckt die Flut Dinge aus, die besser verborgen geblieben wären."
                    ),
                },
                "hidden_pirates_book": {
                    "label": "Juste das Piratenbuch erwähnen",
                    "hidden": True,
                    "intent": "Show or ask Juste about the pirate book 'Die Piraten'.",
                    "show_item": "pirates_book",
                    "condition": {"type": "knowledge", "value": "ep1_found_pirates_book"},
                    "keywords": ["piratenbuch", "buch die piraten", "die piraten"],
                    "text": (
                        "Verflucht sei dieses Buch! Es hat schon früher Unglück über jeden gebracht, "
                        "der versucht hat, das Geheimnis des Brunnens zu lüften."
                    ),
                },
                "hidden_well_pirates": {
                    "label": "Nach dem alten Brunnen und den Piraten fragen",
                    "hidden": True,
                    "intent": "Ask Juste about the old well and Maupiti pirate legends.",
                    "condition": {"type": "knowledge", "value": "ep1_found_pirates_book", "not": True},
                    "keywords": ["brunnen", "piraten", "höhle", "hoehle", "schatz", "münze", "muenze"],
                    "text": (
                        "Die Alten erzählen, dass Piraten einst ihre Beute tief unter dem alten Brunnen "
                        "und in den Höhlen verborgen haben. Wer nach diesem Gold gräbt, weckt den Fluch der Insel."
                    ),
                },
                "hidden_well_pirates_after": {
                    "label": "Nach dem alten Brunnen und dem Piratenbuch fragen",
                    "hidden": True,
                    "intent": "Ask Juste about the old well after finding the pirate book.",
                    "condition": {"type": "knowledge", "value": "ep1_found_pirates_book"},
                    "keywords": ["brunnen", "piraten", "höhle", "hoehle", "schatz", "münze", "muenze"],
                    "text": (
                        "Jetzt, da das alte Piratenbuch wieder aufgetaucht ist, wird der Fluch des Brunnens "
                        "erwachen, Monsieur! Hüten Sie sich vor den Tiefen unter der Erde."
                    ),
                },
                "hidden_hut": {
                    "label": "Nach Justes Hütte und seinen Netzen fragen",
                    "hidden": True,
                    "intent": "Ask Juste about his hut and fishing nets.",
                    "keywords": ["hütte", "huette", "netze", "netz", "fisch", "vogel"],
                    "text": (
                        "Meine Hütte ist schlicht, aber sie steht fest im Wind. "
                        "Ich flicke meine Netze und warte, bis die Fremden wieder verschwinden."
                    ),
                },
            }
        },
    },
]
