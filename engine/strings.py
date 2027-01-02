# engine/strings.py
from __future__ import annotations


class Texts:
    # --- Directions & Orientations ---
    DIRECTIONS: dict[str, str] = {
        "north": "Norden",
        "south": "Süden",
        "east": "Osten",
        "west": "Westen",
        "up": "Oben",
        "down": "Unten",
        "out": "Ausgang",
        "northeast": "Nordost",
        "northwest": "Nordwest",
        "southeast": "Südost",
        "southwest": "Südwest",
    }

    DIRECTIONS_LONG: dict[str, str] = {
        "north": "Norden",
        "south": "Süden",
        "east": "Osten",
        "west": "Westen",
        "up": "Oben",
        "down": "Unten",
        "out": "Ausgang",
        "northeast": "Nordosten",
        "northwest": "Nordwesten",
        "southeast": "Südosten",
        "southwest": "Südwesten",
    }

    DIRECTIONS_FROM: dict[str, str] = {
        "north": "aus Norden",
        "south": "aus Süden",
        "east": "aus Osten",
        "west": "aus Westen",
        "up": "von Oben",
        "down": "von Unten",
        "out": "von Draußen",
        "northeast": "aus Nordosten",
        "northwest": "aus Nordwesten",
        "southeast": "aus Südosten",
        "southwest": "aus Südwesten",
    }

    HERE: str = "hier"
    SOMEWHERE: str = "irgendwo"

    @classmethod
    def direction_name(
        cls, direction: str, default: str | None = None, long_form: bool = False
    ) -> str:
        mapping = cls.DIRECTIONS_LONG if long_form else cls.DIRECTIONS
        return mapping.get(direction, default if default is not None else direction.capitalize())

    @classmethod
    def direction_from(cls, direction: str, default: str | None = None) -> str:
        return cls.DIRECTIONS_FROM.get(
            direction, default if default is not None else direction
        )

    # --- Exploration & Look ---
    LOOK_DEFAULT: str = "Nichts Besonderes."
    READ_MISSING_TARGET: str = "Was möchtest du lesen?"
    READ_CLOSED: str = "Du musst {target} erst öffnen, bevor du darin lesen kannst."
    LOOK_EMPTY: str = "Der Raum scheint leer zu sein."
    LOOK_HIDDEN_IN: str = "Du versteckst dich in {}."
    LOOK_DOOR_STATUS: str = "{name} ({state})"
    LOOK_EXITS: str = "Ausgänge: {}"
    LOOK_NO_EXITS: str = "Es gibt keinen sichtbaren Ausweg."
    LOOK_GROUND: str = "Am Boden: {}"
    LOOK_PERSONS: str = "Personen: {}"
    LOOK_CONTENT: str = "Inhalt: {}"
    LOOK_EMPTY_CONTAINER: str = "Leer."
    LOOK_LOCKED: str = "Verschlossen."
    LOOK_CLOSED: str = "Geschlossen."
    LOOK_OPEN: str = "Offen."
    LOOK_HOT: str = "Es ist HEISS."
    LOOK_WARM: str = "Es ist warm."
    LOOK_COLD: str = "Es ist eiskalt."
    LOOK_LIQUID: str = "Es ist flüssig."
    LOOK_LIQUID_FLOATING: str = "Es schwebt als schimmernde Kugel frei im Raum."
    LOOK_SABOTAGED: str = "[WARNUNG: SABOTIERT]"
    LOOK_BROKEN: str = "[DEFEKT]"
    LOOK_ROOM_NOT_FOUND: str = "Fehler: Aktueller Raum nicht gefunden."
    LOOK_ON_SURFACE: str = "Auf {name}: {content}"
    LOOK_IN_OPEN: str = "{container}: {content}"
    LOOK_NOTHING_ON: str = "Auf {name} ist nichts."
    LOOK_NOTHING_IN: str = "{container} ist nichts."
    LOOK_SCALE_DISPLAY: str = "Display: {:.2f} kg"
    LOOK_SCALE_DISPLAY_BROKEN: str = "Display: --- (außer Betrieb)"
    LOOK_SCALE_DISPLAY_ZERO_G: str = "Display: 0.00 kg (Schwerelosigkeit)"
    LOOK_ZERO_G: str = "Hinweis: Hier herrscht Schwerelosigkeit (0.00 g)."
    LOOK_GRAVITY_INFO: str = "Schwerkraft: {gravity:.2f} g"
    LOOK_DARK_ROOM_DEFAULT: str = "Es ist stockdunkel. Du kannst kaum die Hand vor Augen sehen."
    LOOK_DARK_NO_EXITS: str = "In der Dunkelheit kannst du keinen Ausweg erkennen."
    LOOK_TOO_DARK: str = "Es ist zu dunkel, um das genauer zu erkennen."
    READ_TOO_DARK: str = "Es ist zu dunkel zum Lesen."
    ACTION_TOO_DARK: str = "Es ist stockdunkel – ohne Licht kannst du hier nichts dergleichen erkennen."
    SHOW_TOO_DARK: str = "Es ist zu dunkel, um jemandem etwas zu zeigen."
    LIGHT_TAG_LIT: str = " (leuchtet)"
    LOOK_LIGHT_ON: str = "Es spendet Licht."
    LOOK_LIGHT_OFF: str = "Es ist ausgeschaltet."
    LOOK_LIGHT_EMPTY: str = "Es ist leer bzw. ausgebrannt."
    LOOK_LIGHT_FUEL: str = "(Restdauer: ca. {fuel:g} Min.)"
    PEEK_MISSING_TARGET: str = "Wodurch oder worin möchtest du schauen?"
    PEEK_NOT_PORTAL: str = "Durch {target} kannst du in keinen anderen Raum blicken."
    PEEK_BLOCKED: str = "Durch {target} kannst du im Moment nichts sehen."
    PEEK_HEADER: str = "Durch {target} blickst du in {room}:"
    PEEK_SEE_ITEMS: str = "Dort erkennst du: {items}"
    PEEK_SEE_NPCS: str = "Dort siehst du Personen: {npcs}"
    SCALE_DISPLAY_UPDATE: str = "{scale} zeigt nun {weight:.2f} kg an."
    SCALE_DISPLAY_BROKEN: str = "{scale} zeigt nichts an – sie ist außer Betrieb."
    SCALE_DISPLAY_ZERO_G: str = "{scale} zeigt 0.00 kg an – in der Schwerelosigkeit lässt sich nichts normal wiegen."
    WEIGH_MISSING_TARGET: str = "Was möchtest du abwägen? (z. B. 'wiege <objekt>' oder 'wiege <A> gegen <B>')"
    WEIGH_ZERO_G: str = "In der Schwerelosigkeit hat nichts ein spürbares Gewicht – du kannst es in der Hand nicht abschätzen."
    WEIGH_ONLY_OBJECTS: str = "Du kannst nur Gegenstände abwägen."
    WEIGH_TOO_HEAVY: str = "{item} ist fest verankert oder zu schwer, um es prüfend anzuheben."
    WEIGH_LIQUID: str = "{item} ist flüssig und lässt sich nicht einfach in der Hand abwägen."
    WEIGH_USE_PUT_FOR_SCALE: str = "Um {item} exakt mit {scale} zu messen, lege es darauf ('lege {item} auf {scale}')."
    WEIGH_FEEL_FEATHER: str = "Du wiegst {item} prüfend in der Hand. Es wirkt federleicht."
    WEIGH_FEEL_LIGHT: str = "Du wiegst {item} prüfend in der Hand. Es fühlt sich recht leicht an."
    WEIGH_FEEL_MEDIUM: str = "Du wiegst {item} prüfend in der Hand. Es liegt spürbar, aber gut handhabbar in der Hand."
    WEIGH_FEEL_HEAVY: str = "Du wiegst {item} prüfend in der Hand. Es ist deutlich schwer."
    WEIGH_FEEL_VERY_HEAVY: str = "Du hebst {item} kurz an. Es ist ausgesprochen schwer."
    WEIGH_COMPARE_SAME: str = "Du hältst zweimal denselben Gegenstand – das ergibt keinen sinnvollen Vergleich."
    WEIGH_COMPARE_EQUAL: str = "Du wiegst {a} und {b} gegeneinander ab: Beide fühlen sich etwa gleich schwer an."
    WEIGH_COMPARE_HEAVIER: str = "Du wiegst {heavier} und {lighter} gegeneinander ab: {heavier} ist spürbar schwerer als {lighter}."

    # --- Acoustics & Listening ---
    LISTEN_FROM_HIDE: str = "Du lauschst aus deinem Versteck in {container} heraus..."
    LISTEN_TOOL_NO_BOOST: str = "Du hältst {tool} an {target}, aber es verstärkt den Schall nicht."
    LISTEN_CLEAR_VOICES: str = (
        "Du drückst {tool} fest gegen {target} und lauschst angestrengt. "
        "Die Schwingungen übertragen sich klar! Du hörst es deutlich:\n"
        "'{message}'"
    )
    LISTEN_MUFFLED: str = (
        "Du drückst {tool} gegen {target}. "
        "Du hörst gedämpfte Stimmen, aber der Schall wird noch zu stark geschluckt."
    )
    LISTEN_ABSOLUTE_SILENCE: str = (
        "Du drückst {tool} gegen {target} und lauschst angestrengt. "
        "Doch dahinter herrscht absolute Stille – der Raum scheint schallundurchdringlich isoliert zu sein."
    )
    LISTEN_DOOR_MUFFLED_NO_TOOL: str = (
        " Mit einem passenden Hilfsmittel (z. B. einem Glas) könntest du es verstehen!"
    )
    LISTEN_DOOR_MUFFLED_WITH_TOOL: str = (
        " Drücke dein {tool} an die Tür ('lausche an tür mit glas'), um es zu verstehen!"
    )
    LISTEN_DOOR_MURMURS: str = (
        "Du lauschst an {target}. Du nimmst gedämpftes Gemurmel und Stimmen wahr, "
        "aber die Tür schluckt zu viel Schall.{hint}"
    )
    LISTEN_DOOR_SILENCE: str = "Du lauschst an {target}. Dahinter ist es vollkommen still."
    LISTEN_DOOR_NOTHING: str = (
        "Du lauschst an {target}, kannst aber keine auffälligen Geräusche ausmachen."
    )
    LISTEN_HEAR_SOUND: str = "{direction} hörst du: {prefix}{sound}"
    LISTEN_QUIET_DEFAULT: str = "Du lauschst angestrengt, doch es ist ruhig."
    LISTEN_PREFIX_QUIET: str = "(leise) "
    LISTEN_PREFIX_LOUD: str = "(LAUT) "
    LISTEN_SOMEWHERE: str = "Irgendwo"

    # --- Movement & Climbing & Hiding ---
    HIDE_ALREADY: str = "Du bist bereits versteckt. Benutze 'raus' (oder 'gehe raus') um das Versteck zu verlassen."
    HIDE_ERROR_TYPE: str = "Darin kannst du dich nicht verstecken."
    HIDE_ERROR_SIZE: str = "Das ist zu klein für dich."
    HIDE_ERROR_CLOSED: str = "Es ist geschlossen."
    HIDE_ERROR_BROKEN: str = "{target} ist zerstört und bietet kein Versteck mehr."
    HIDE_SUCCESS: str = "Du kriechst in {target} und ziehst die Tür leise zu."
    HIDE_SPOT_SUCCESS: str = "Du verbirgst dich unauffällig bei {target}."
    HIDE_SEE_NPCS: str = "Durch den Spalt siehst du Personen: {}"
    MOVE_SEE_ITEMS: str = "Hier siehst du: {}"
    MOVE_LEAVE_HIDE: str = "Du kommst aus deinem Versteck hervor."
    MOVE_STILL_HIDDEN: str = "Du bist versteckt. Komm erst raus (gehe raus)."
    MOVE_ALREADY_STANDING: str = "Du stehst bereits auf den Beinen."
    MOVE_NO_DEST: str = "Wohin willst du gehen?"
    MOVE_ALREADY_THERE: str = "Du bist bereits hier ({room})."
    MOVE_TRAVEL_ARRIVED: str = "Du gehst nach {room} ({steps} Schritte)."
    MOVE_TRAVEL_ARRIVED_ONE: str = "Du gehst nach {room} (1 Schritt)."
    MOVE_TRAVEL_INTERRUPTED: str = "Unterwegs hältst du bei {room} inne."
    MOVE_TRAVEL_BLOCKED: str = "Der Weg nach {room} ist derzeit versperrt."
    MOVE_TRAVEL_AMBIGUOUS: str = "Welchen Ort meinst du: {rooms}?"
    MOVE_TRAVEL_UNKNOWN: str = "Du kennst keinen besuchten Ort namens '{query}'."
    MOVE_BLOCKED: str = "Der Weg ist versperrt durch: {blocker}"
    MOVE_NO_WAY: str = "Nach '{target}' führt kein Weg."
    MOVE_TOO_DARK: str = "Es ist stockdunkel – ohne Licht findest du dich in dieser Richtung nicht zurecht."
    MOVE_TOO_DARK_RETREAT: str = "Es ist zu dunkel, um weiter vorzudringen. Du ertastest nur den Weg zurück nach {direction}."
    MOVE_CANNOT_RETREAT: str = "Du weißt nicht, wohin du von hier aus zurückkehren könntest."
    MOVE_PORTAL_IMPASSABLE: str = "Durch {target} kannst du nicht hindurchgehen."
    MOVE_CLIMB_DOWN: str = "Du kletterst zurück auf den Boden."
    MOVE_FLOAT_UP: str = "Du stößt dich ab und schwebst hinauf auf Ebene {level}."
    MOVE_FLOAT_DOWN: str = "Du schwebst sanft hinunter auf Ebene {level}."
    MOVE_CLIMB_CANNOT_SIMPLE: str = "Du kannst hier nicht einfach hochklettern. Benutze ein Objekt."
    MOVE_CLIMB_ALREADY_UP: str = "Du bist schon oben."
    MOVE_CLIMB_WHAT: str = "Worauf willst du klettern?"
    MOVE_CLIMB_CANNOT: str = "Du kannst nicht auf {target} klettern."
    MOVE_CLIMB_BROKEN: str = "{target} ist defekt und trägt dein Gewicht nicht."
    MOVE_CLIMB_ALREADY_THERE: str = "Du bist bereits oben bei {target} (Ebene {level})."
    MOVE_CLIMB_SUCCESS_LEVEL: str = "Du kletterst auf {target}. (Ebene {level})"
    MOVE_CLIMB_SUCCESS_DEST: str = "Du kletterst auf {target}..."
    MOVE_CLIMB_SUCCESS_PASSAGE: str = "Du kletterst auf {target} und erreichst den Durchgang..."
    MOVE_CLIMB_NO_HEIGHT: str = "Du kletterst auf {target}, aber es bringt dich nicht höher."
    LEVEL_INFO_UP: str = " (oben auf Ebene {level})"
    LEVEL_INFO_DOWN: str = " (unten auf Ebene {level})"
    CONTAINER_OPEN: str = " (offen)"
    CONTAINER_CLOSED: str = " (geschlossen)"

    # --- Inventory & Manipulation ---
    INV_EMPTY: str = "Inventar: Leer"
    INV_LIST: str = "Inventar: {}"
    INV_CONTAINS: str = " (enthält: {})"
    INV_EMPTY_CONTAINER_LABEL: str = " (leer)"
    INV_CLOSED_CONTAINER_LABEL: str = " (geschlossen)"
    INV_TABLE_TITLE: str = "Inventar"
    INV_COL_ITEM: str = "Item"
    INV_COL_FOUND: str = "Fundort"
    INV_COL_WEIGHT: str = "Gewicht"
    INV_COL_COMBINABLE: str = "Kombinierbar"
    INV_COL_USED: str = "Eingesetzt"
    INV_FOUND_START: str = "Startbesitz"
    INV_FOUND_UNKNOWN: str = "—"
    INV_FOUND_WITH_CONTAINER: str = "{room} ({container})"
    INV_TAG_OPEN: str = " [OFFEN]"
    INV_TAG_CLOSED: str = " [GESCHLOSSEN]"
    INV_TAG_LIT: str = " [LEUCHTET]"
    INV_TAG_LIT_FUEL: str = " [LEUCHTET, {fuel:g}m]"
    INV_WEIGHT_UNKNOWN: str = "—"
    INV_WEIGHT_EXACT_UNIT: str = " kg"
    INV_WEIGHT_FEEL_FEATHER: str = "~federleicht"
    INV_WEIGHT_FEEL_LIGHT: str = "~leicht"
    INV_WEIGHT_FEEL_MEDIUM: str = "~mittel"
    INV_WEIGHT_FEEL_HEAVY: str = "~schwer"
    INV_WEIGHT_FEEL_VERY_HEAVY: str = "~sehr schwer"
    INV_BOOL_YES: str = "Ja"
    INV_BOOL_NO: str = "Nein"
    INV_COMBINABLE_UNKNOWN: str = "—"
    TAKE_ALREADY: str = "Hast du schon."
    TAKE_TOO_HEAVY: str = "Das ist viel zu schwer oder fest verankert."
    TAKE_LIQUID_ERROR: str = "Das kannst du nicht mit den bloßen Händen nehmen. Du brauchst einen Behälter."
    TAKE_LIQUID_ZERO_G_HINT: str = "Du kannst {item} nicht mit bloßen Händen greifen – fange es mit einem offenen Behälter auf ('fange {item} mit <behälter>')."
    LIQUID_FLOAT_ESCAPE: str = "{item} löst sich in der Schwerelosigkeit aus {container} und schwebt frei im Raum!"
    LIQUID_GRAVITY_CRASH: str = "Mit dem Wiedereinsetzen der Schwerkraft stürzt {item} zu Boden und versickert unrettbar!"
    LIQUID_CAPTURE_NOT_CONTAINER: str = "Mit {target} kannst du keine Flüssigkeit auffangen – du brauchst einen Behälter."
    LIQUID_CAPTURE_SUCCESS: str = "Du fängst {item} geschickt mit {container} auf. Verschließe {container}, damit es sicher bleibt."
    TAKE_SUCCESS: str = "{item} genommen."
    TAKE_ALL_SUCCESS: str = "Genommen: {}"
    TAKE_ALL_NOTHING: str = "Nichts Greifbares hier."
    TAKE_CANNOT_PERSON: str = "Personen kannst du nicht ins Inventar stecken."
    TAKE_RESOURCE_SUCCESS: str = "Du nimmst {amount}x {item} (Total: {total})."
    TAKE_STORED_ALSO: str = "Du verstaust auch: {}."
    DROP_SUCCESS: str = "{item} fallen gelassen."
    DROP_ZERO_G_SUCCESS: str = "Du lässt {item} los; es schwebt träge im Raum."
    GIVE_MISSING_ARGS: str = "Was an wen?"
    GIVE_NPC_NOT_HERE: str = "Diese Person ist nicht hier."
    GIVE_SUCCESS: str = "Du gibst {item} an {npc}."
    GIVE_REFUSED: str = "{npc} lehnt ab: \"Das brauche ich gerade nicht.\""
    SHOW_MISSING_ARGS: str = "Was möchtest du wem zeigen?"
    SHOW_NPC_NOT_HERE: str = "Diese Person ist nicht hier."
    SHOW_NO_REACTION: str = "{npc} wirft einen Blick auf „{item}“, reagiert aber nicht weiter darauf."
    TOOL_NOT_IN_INVENTORY: str = "Du hast dieses Werkzeug nicht."
    TOOL_BROKEN_ERROR: str = "{tool} ist defekt und kann nicht mehr verwendet werden."
    TOOL_USE_TO_REACH: str = "Du benutzt {tool}, um {target} zu erreichen."
    TOOL_NOT_LONG_ENOUGH: str = "{tool} ist nicht lang genug."
    TRY_TAKE_WITH_TOOL: str = "(Versuche, {target} mit {tool} zu nehmen...)"

    # --- Mechanics (Put, Use, Open, Close, Break, Fix, Wait) ---
    PUT_MISSING_PREP: str = "Wo willst du das hintun? (Benutze 'in' oder 'auf')"
    PUT_ONLY_OBJECTS: str = "Nur Gegenstände lassen sich ablegen."
    PUT_PHYSICALLY_IMPOSSIBLE: str = "Das geht physikalisch nicht."
    PUT_CANNOT_PLACE: str = "Auf/in {target} lässt sich nichts legen."
    PUT_CONTAINER_CLOSED: str = "{target} ist geschlossen."
    PUT_CYCLIC_CONTAINER: str = "Container können nicht zyklisch verschachtelt werden."
    PUT_TOO_HEAVY_FOR_CONTAINER: str = "{item} ist zu schwer oder zu groß für {target}."
    PUT_LIQUID_ON_SURFACE: str = "Flüssigkeiten lassen sich nicht auf {target} ablegen."
    PUT_SUCCESS: str = "Du legst {item} in/auf {target}."
    PASS_MISSING_ARGS: str = "Was möchtest du wodurch werfen oder schieben? (z. B. 'wirf <objekt> durch <öffnung>')"
    PASS_ONLY_OBJECTS: str = "Du kannst nur Gegenstände hindurchreichen oder werfen."
    PASS_LIQUID_ERROR: str = "Flüssigkeiten kannst du nicht einfach so hindurchreichen."
    PASS_CANNOT: str = "Durch {target} lässt sich nichts hindurchreichen oder werfen."
    PASS_CLOSED: str = "{target} ist geschlossen – so passt nichts hindurch."
    PASS_TOO_HEAVY: str = "{item} ist zu groß oder zu schwer, um durch {target} zu passen."
    PASS_SUCCESS: str = "Du reichst/wirfst {item} durch {target} hinüber in {room}."
    USE_STATE_TOGGLED: str = "Du benutzt {target}. (Zustand: {state})"
    USE_NOTHING_HAPPENS: str = "Du benutzt {target}, aber nichts passiert."
    USE_ASK_WHAT_WITH: str = "Was willst du mit {target} benutzen?"
    TURN_ON_MISSING_TARGET: str = "Was möchtest du einschalten oder anzünden?"
    TURN_OFF_MISSING_TARGET: str = "Was möchtest du ausschalten oder löschen?"
    SWITCH_MISSING_TARGET: str = "Was möchtest du umschalten?"
    TURN_NOT_SWITCHABLE: str = "{target} lässt sich nicht ein- oder ausschalten."
    LIGHT_NOT_SWITCHABLE: str = "{target} lässt sich nicht einfach so ein- oder ausschalten."
    LIGHT_BROKEN: str = "{target} ist defekt und funktioniert nicht mehr."
    LIGHT_NO_FUEL: str = "{target} hat keine Energie bzw. keinen Brennstoff mehr."
    LIGHT_ALREADY_ON: str = "{target} leuchtet bereits."
    LIGHT_ALREADY_OFF: str = "{target} ist bereits aus."
    LIGHT_TURNED_ON: str = "Du schaltest {target} ein. Ein Schein breitet sich aus."
    LIGHT_TURNED_OFF: str = "Du schaltest {target} aus."
    SWITCH_ALREADY_ON: str = "{target} ist bereits eingeschaltet."
    SWITCH_ALREADY_OFF: str = "{target} ist bereits ausgeschaltet."
    SWITCH_TURNED_ON: str = "Du schaltest {target} ein."
    SWITCH_TURNED_OFF: str = "Du schaltest {target} aus."
    LIGHT_FUEL_LOW: str = "{name} flackert schwach – lange hält das Licht nicht mehr."
    LIGHT_FUEL_DEPLETED: str = "{name} erlischt endgültig!"
    LIGHT_ROOM_NOW_DARK: str = "Mit einem Schlag umhüllt dich völlige Dunkelheit."
    LIGHT_ROOM_NOW_LIT: str = "Licht fällt in den Raum und vertreibt die Dunkelheit."
    PLAY_MISSING_TARGET: str = "Worauf oder womit möchtest du spielen?"
    PLAY_NOT_PLAYABLE: str = "Auf {target} kannst du nicht spielen."
    PLAY_BROKEN: str = "{target} ist beschädigt und lässt sich nicht mehr spielen."
    PLAY_DEFAULT: str = "Du spielst ein wenig auf {target}."
    OPEN_NOT_CONTAINER: str = "Das kann man nicht öffnen."
    OPEN_ALREADY_OPEN: str = "{target} ist bereits offen."
    OPEN_LOCKED: str = "{target} ist verschlossen."
    OPEN_UNLOCK_WITH_KEY: str = "Du schließt {target} mit {key} auf."
    OPEN_SUCCESS: str = "Du öffnest {target}."
    OPEN_CONTAINS: str = "Darin befindet sich: {}"
    CLOSE_NOT_CONTAINER: str = "Das kann man nicht schließen."
    CLOSE_ALREADY_CLOSED: str = "{target} ist bereits geschlossen."
    CLOSE_JAMMED: str = "{target} ist verkeilt und lässt sich nicht schließen."
    CLOSE_SUCCESS: str = "Du schließt {target}."
    BREAK_ALREADY_BROKEN: str = "{target} ist bereits kaputt."
    BREAK_WITH_TOOL_SUCCESS: str = "Mit {tool} zerstörst du {target}!"
    BREAK_TOOL_NOT_STRONG: str = "{tool} ist nicht stark genug für {target}."
    BREAK_BARE_HANDS_SUCCESS: str = "Du zerstörst {target} mit bloßen Händen."
    BREAK_NEED_TOOL: str = "Du brauchst dafür ein passendes Werkzeug."
    BREAK_CONTAINER_CONTENTS: str = "Aus dem zerstörten {container} fällt heraus: {contents}."
    BREAK_LIQUID_SPILLED: str = "{item} ergießt sich aus dem zerstörten {container} und versickert!"
    BREAK_TOOL_SHATTERED: str = "{tool} zerspringt beim Aufprall an {target} in Stücke!"
    BREAK_DROPS_SPAWNED: str = "Zwischen den Trümmern von {target} findest du: {drops}."
    FIX_SABOTAGED_HINT: str = "Das sieht nach Sabotage aus. Dafür brauchst du einen Plan."
    FIX_NOT_BROKEN: str = "{target} scheint in Ordnung zu sein."
    FIX_NEED_TOOL: str = "Du hast kein geeignetes Werkzeug dabei."
    FIX_SUCCESS: str = "Du hast {target} repariert."
    WAIT_MINUTES: str = "Du wartest {minutes} Minuten..."
    WAIT_UNTIL_DONE: str = "Du wartest bis {time} ({minutes} Minuten)..."
    WAIT_ALREADY_TIME: str = "Es ist bereits {time} Uhr."
    WAIT_INTERRUPTED: str = "Du brichst das Warten nach {minutes} Minuten ab (es ist {time})."
    WAIT_INVALID_TIME: str = "Ungültige Zeitangabe. Verwende z. B. 'warte 15' oder 'warte bis 13:00'."
    WAIT_NO_CLOCK: str = "In diesem Kapitel steht keine Uhrzeit zur Verfügung."
    BROKEN_PREFIX: str = "kaputte(s) "
    BROKEN_SUFFIX: str = " (kaputt)"
    BROKEN_DESC: str = "Völlig zerstört."

    # --- Dialogue ---
    TALK_WHO: str = "Mit wem willst du sprechen?"
    TALK_NPC_INACTIVE: str = "{npc} ist nicht ansprechbar."
    DIALOGUE_HEADER: str = "--- GESPRÄCH MIT {npc} ---"
    DIALOGUE_ENDED: str = "--- GESPRÄCH BEENDET{suffix} ---"
    DIALOGUE_NO_TOPICS: str = "(Keine offensichtlichen Gesprächsthemen)"
    DIALOGUE_FREEFORM_PROMPT: str = (
        "Stelle frei eine Frage, zeige einen Gegenstand ('zeige <ding>'), "
        "blättere in deinen 'notizen' oder beende das Gespräch mit 'tschüss'."
    )
    DIALOGUE_OPTIONS: str = "Optionen: {}"
    DIALOGUE_CONFUSED: str = "{npc} schaut dich fragend an."
    DIALOGUE_THINKING: str = "({npc} denkt nach...)"
    DIALOGUE_LINE: str = '{npc}: "{text}"'

    # --- NPC Orders ---
    ORDER_WHO: str = "Wem willst du einen Befehl geben?"
    ORDER_WHAT: str = "Was soll {npc} tun?"
    ORDER_NPC_NOT_HERE: str = "{npc} ist nicht hier."
    ORDER_NPC_INACTIVE: str = "{npc} kann derzeit keine Befehle entgegennehmen."
    ORDER_REFUSED: str = "{npc} reagiert nicht auf deinen Befehl."
    ORDER_REFUSED_SPECIFIC: str = "{npc} lehnt diesen Befehl ab."
    ORDER_UNKNOWN: str = "{npc} versteht den Befehl '{order}' nicht."
    ORDER_NO_EXIT: str = "{npc} kann von dort nicht nach {direction} gehen."
    ORDER_PATH_BLOCKED: str = "Der Weg für {npc} ist versperrt."
    ORDER_ALREADY_THERE: str = "{npc} ist bereits dort."
    ORDER_CANNOT_MOVE: str = "{npc} kann sich nicht physisch bewegen."
    ORDER_ACCEPTED_MOVE: str = "{npc} bestätigt deinen Befehl und setzt sich nach {direction} in Bewegung."
    ORDER_ACCEPTED_GOTO: str = "{npc} bestätigt deinen Befehl und macht sich auf den Weg zu {room}."
    ORDER_ACCEPTED_FOLLOW: str = "{npc} bestätigt deinen Befehl und folgt dir."
    ORDER_ACCEPTED_STAY: str = "{npc} bestätigt deinen Befehl und bleibt hier."
    ORDER_ACCEPTED_DISMISS: str = "{npc} bestätigt und nimmt wieder den regulären Betrieb auf."
    ORDER_ACCEPTED_CUSTOM: str = "{npc} führt deinen Befehl aus."

    # --- Access / Reach Errors ---
    REACH_TOO_HIGH: str = "{target} ist zu weit oben (Ebene {level}). Du kommst nicht heran."
    REACH_TOO_LOW: str = "{target} liegt zu weit unten (Ebene {level}). Du musst runterklettern."
    REACH_TOO_HIGH_GENERIC: str = "{name} ist auf Ebene {level}. Du kommst von hier nicht heran."
    REACH_UNREACHABLE_GENERIC: str = "{name} ist von hier nicht erreichbar."

    # --- Action Dispatcher ---
    DISAMBIGUATION_PROMPT: str = "Meinst du: {}?"
    DISAMBIGUATION_CANCELLED: str = "Abgebrochen."
    DISAMBIGUATION_SELECTED: str = "(Ausgewählt: {name})"
    DISAMBIGUATION_STILL_AMBIGUOUS: str = "Das grenzt es nicht genug ein. Meinst du: {names}?"
    DISAMBIGUATION_INVALID: str = "Das war keiner der Vorschläge. (Tippe 'stop' zum Abbrechen)"
    UNKNOWN_VERB: str = "Ich weiß nicht, wie ich '{}' soll."

    # --- Resolver ---
    RESOLVE_NOT_HERE: str = "Ich sehe hier kein '{query}'."
    RESOLVE_UNKNOWN: str = "Ich weiß nicht, was ein '{query}' ist."
    RESOLVE_NOT_IN_INV: str = "Du hast kein '{query}' dabei."
    RESOLVE_PRONOUN_UNKNOWN: str = "Worauf genau beziehst du dich?"

    # --- Crafting ---
    CRAFT_NOT_FOUND: str = "Ich weiß nicht, was du kombinieren willst."
    CRAFT_NO_RECIPE: str = "Das scheint nicht zu funktionieren."
    CRAFT_FAILED: str = "Das funktioniert so nicht."
    CRAFT_CONDITION_FAILED: str = "Diese Aktion ist bereits erledigt."
    CRAFT_STATION_UNREACHABLE: str = "Die benötigte Station '{station}' ist nicht erreichbar."
    CRAFT_MISSING_BLUEPRINT: str = "Dir fehlt das Wissen für dieses Rezept."
    CRAFT_MISSING_TOOL: str = "Dir fehlt das Werkzeug '{tool}'."
    CRAFT_RESULT_EXISTS: str = "{name} wurde bereits hergestellt."
    CRAFT_MISSING_INGREDIENTS: str = "Dir fehlt noch: {missing}."
    CRAFT_SUCCESS_DEFAULT: str = "Hergestellt: {name}"
    CRAFT_ACTION_DONE: str = "Aktion ausgeführt."

    # --- Systems (AI / NPC / Quests / Effects / Objects / Map / Journal / Save) ---
    NPC_LEAVES: str = "{npc} verlässt den Bereich{direction}."
    NPC_ENTERS: str = "{npc} betritt den Bereich{direction}."
    NPC_MOVES_IN_DARK: str = "Im Dunkeln hörst du Schritte in deiner Nähe."
    NPC_SPOTS_THROUGH_PORTAL: str = "{npc} bemerkt dich aus dem angrenzenden Raum ({room})!"
    NPC_OPENS_DOOR: str = "{npc} öffnet {door}."
    NPC_DOOR_HANDLE_WARNING: str = (
        "An {door} wird die Klinke gedrückt – gleich tritt jemand ein!"
    )
    NPC_APPROACH_FOOTSTEPS_DIR: str = "{direction} hörst du näherkommende Schritte."
    NPC_APPROACH_FOOTSTEPS_GENERIC: str = "Ganz in der Nähe hörst du näherkommende Schritte."
    NPC_APPROACH_PORTAL_SIGHT: str = "Durch {portal} siehst du, wie sich {npc} nähert."
    NPC_NODS: str = "{npc} nickt dir zu."
    NPC_NERVOUS: str = "{npc} schaut sich nervös um."
    NPC_SEARCHING: str = "{npc} sieht sich suchend um."
    NPC_DEPARTS: str = "{npc} bricht auf{direction}."
    QUEST_NEW: str = "NEUE AUFGABE: {title}"
    QUEST_GOAL: str = "Ziel: {goal}"
    QUEST_UPDATED: str = "AUFGABE AKTUALISIERT: {title}"
    QUEST_NEW_GOAL: str = "Neues Ziel: {goal}"
    QUEST_COMPLETED: str = "AUFGABE ERLEDIGT: {title}"
    QUEST_FAILED: str = "AUFGABE FEHLGESCHLAGEN: {title}"
    QUEST_OUTCOME: str = "Ergebnis: {outcome}"
    EFFECT_NPC_CHANGED: str = "({name} wirkt verändert.)"
    EFFECT_KNOWLEDGE_GAINED: str = "(Wissen erhalten: {fact})"
    EFFECT_ITEM_RECEIVED: str = "Erhalten: {name}"
    EFFECT_STABILITY_DROP: str = "WARNUNG: Stabilität gefallen (-{amount:g}%)"
    EFFECT_CONDITION_DROP: str = "Dein Zustand verschlechtert sich (-{amount:g}%)."
    EFFECT_LEFT_LOCATION: str = "Ort verlassen"
    EFFECT_PARTNER_LEFT: str = "Partner geht"
    STATE_HIDDEN_CONTAINER_FALLBACK: str = "einem Versteck"
    STATE_HIDDEN_DESC: str = "Du bist versteckt in {name}. Durch einen Spalt siehst du den Raum."
    STATE_TAG_SABOTAGED: str = " [SABOTIERT]"
    STATE_TAG_BROKEN: str = " [DEFEKT]"
    STATE_TAG_OPEN: str = " [OFFEN]"
    STATE_TAG_CLOSED: str = " [GESCHLOSSEN]"
    STATE_TAG_LOCKED: str = " [VERSCHLOSSEN]"
    STATE_ELEVATION_NOTE: str = "\n(Du befindest dich auf Ebene {level}.)"
    STATE_DIALOGUE_SNAPSHOT_HEADER: str = "GESPRÄCH: {npc}"
    STATE_GAME_OVER_CRITICAL: str = "GAME OVER: KRITISCHER ZUSTAND."
    GAME_OVER_CONDITION_CRITICAL: str = "Du brichst entkräftet zusammen. Das Abenteuer endet hier."
    STATE_SIM_ERROR: str = "Systemfehler (Simulation): {error}"
    OBJ_AUTO_OPEN: str = "{name} öffnet sich zischend von selbst."
    OBJ_AUTO_CLOSE: str = "{name} fällt scheppernd ins Schloss."
    ACOUSTIC_FROM_ABOVE_CEILING: str = "von Oben (durch die Decke)"
    ACOUSTIC_FROM_BELOW_FLOOR: str = "von Unten (durch den Boden)"
    ACOUSTIC_BEHIND_WALL: str = "hinter der Wand zu {name}"
    SAVE_INVALID_NAME: str = "Save-Name darf nur Buchstaben, Zahlen, '_' und '-' enthalten."
    SAVE_SUCCESS: str = "Spiel gespeichert unter: {filename}"
    SAVE_ERROR: str = "Fehler beim Speichern: {error}"
    LOAD_NOT_FOUND: str = "Spielstand '{filename}' nicht gefunden."
    LOAD_SUCCESS: str = "Spielstand geladen."
    LOAD_PROCESS_ERROR: str = "Fehler beim Verarbeiten des Spielstands."
    LOAD_CRITICAL_ERROR: str = "Kritischer Fehler beim Laden: {error}"
    UNDO_SUCCESS: str = "Letzter Zug rückgängig gemacht."
    UNDO_EMPTY: str = "Es gibt keinen früheren Zug zum Rückgängigmachen."
    AGAIN_EMPTY: str = "Es gibt keinen vorherigen Befehl zum Wiederholen."
    AUTOSAVE_CHECKPOINT: str = "Automatischer Kontrollpunkt gespeichert (autosave.json)."
    MAP_HEADER: str = "--- TAKTISCHE KARTE (Bekannte Sektoren) ---"
    MAP_NO_DATA: str = "Keine Kartendaten verfügbar."
    MAP_DEAD_END: str = "Sackgasse"
    MAP_HERE_MARKER: str = " [HIER]"
    MAP_UNKNOWN_ROOM: str = "Unbekannt"
    MAP_CONNECTIONS: str = "> {name}{marker}\n  Verbindungen: {exits}"
    JOURNAL_HEADER: str = "--- PERSÖNLICHES LOGBUCH ---"
    JOURNAL_ACTIVE_TITLE: str = "AKTUELLE ZIELE:"
    JOURNAL_NO_ACTIVE: str = "Keine aktiven Aufgaben."
    JOURNAL_DONE_TITLE: str = "ERLEDIGT:"
    JOURNAL_FAILED_TITLE: str = "FEHLGESCHLAGEN:"
    NOTES_HEADER: str = "--- NOTIZBUCH ---"
    NOTES_LEADS_TITLE: str = "GESAMMELTE ERKENNTNISSE & SPUREN:"
    NOTES_EVIDENCE_TITLE: str = "MITGEFÜHRTE BEWEISE & HINWEISE:"
    NOTES_DIALOGUE_HINT: str = (
        "Du blätterst kurz in deinen Notizen – frage gezielt nach Spuren oder "
        "lege Beweise mit 'zeige <gegenstand>' vor."
    )
    NOTES_EMPTY: str = (
        "Dein Notizbuch enthält noch keine konkreten Spuren. Sieh dich um und sprich mit den Anwesenden."
    )
    ORACLE_HEADER: str = "--- ORACLE SYSTEM STATUS ---"
    ORACLE_TIME_STABILITY: str = "Zeit: T+{time}m | Stabilität: {stability}%"
    ORACLE_ACTIVE_QUESTS: str = "Aktive Quests: {count}"
    ORACLE_NO_ACTIVE_QUESTS: str = "Keine aktiven Quests."
    ORACLE_PENDING_EVENTS: str = "Ausstehende Zeit-Events: {count}"
    ORACLE_CRITICAL_STABILITY: str = "KRITISCH: System-Stabilität gefährdet!"
    ORACLE_SABOTAGE_IN: str = "Sabotage entdeckt in: {rooms}"
    ORACLE_NOMINAL: str = "Systemdiagnose: Nominal."
    ORACLE_DISABLED: str = "Diese Funktion steht in diesem Abenteuer nicht zur Verfügung."
    HELP_TEXT: str = (
        "VERFÜGBARE BEFEHLE\n\n"
        "BEWEGUNG:\n"
        "  gehe <richtung> (n, s, e, w, u, d, out)\n"
        "  gehe zu <ort> (Schnellreise zu besuchten Orten)\n"
        "  klettere <objekt> (climb)\n"
        "  verstecke <objekt> (hide in)\n\n"
        "INTERAKTION:\n"
        "  schaue / l [objekt | durch <öffnung>]\n"
        "  lies <objekt>\n"
        "  lausche [an <tür> mit <werkzeug>]\n"
        "  sprich / rede mit <person>\n"
        "  zeige <objekt> [an <person>]\n"
        "  gib <objekt> an <person>\n"
        "  nimm <objekt>\n"
        "  benutze <objekt> [mit <objekt>]\n"
        "  schalte <objekt> [ein/aus] / zünde <licht> an / lösche <licht>\n"
        "  spiele <objekt>\n"
        "  wiege <objekt> [gegen <objekt>]\n"
        "  öffne <objekt> / schließe <objekt>\n"
        "  lege <objekt> in/auf <objekt>\n"
        "  wirf / schiebe <objekt> durch <öffnung>\n"
        "  zerstöre / break <objekt>\n"
        "  warte [minuten | bis HH:MM]\n"
        "  <npc>, <befehl> (z. B. gehe <richtung>, folge mir, bleib hier)\n\n"
        "SYSTEM:\n"
        "  inv / i       - Inventar zeigen\n"
        "  journal / j   - Aufgaben ansehen\n"
        "  notizen       - Notizbuch, Spuren & Beweise einsehen\n"
        "  save [name]   - Speichern\n"
        "  load [name]   - Laden\n"
        "  undo / rückgängig - Letzten Zug rückgängig machen\n"
        "  nochmal / g   - Letzten Befehl wiederholen\n"
        "  map           - Karte anzeigen\n"
        "  Kettenbefehle mit ';' oder ', dann ' trennen"
    )

    # --- General Errors & Fallbacks ---
    ERR_HIDDEN: str = "Nicht während du versteckt bist."
    WITNESS_BLOCK_TAKE: str = "Du kannst {target} nicht einfach einstecken, solange {npc} dich hier im Auge behält."
    WITNESS_BLOCK_OPEN: str = "Solange {npc} im Raum ist, solltest du nicht einfach {target} durchwühlen."
    WITNESS_BLOCK_BREAK: str = "Vor den Augen von {npc} kannst du {target} nicht einfach aufbrechen."
    WITNESS_BLOCK_GENERIC: str = "Solange {npc} dich beobachtet, kannst du das mit {target} nicht tun."
    WITNESS_OWNER_CAUGHT_TAKE: str = "{npc} hält dich sofort auf: „Hände weg von {target}! Was fällt Ihnen ein, mich vor meinen eigenen Augen zu bestehlen?!“"
    WITNESS_OWNER_CAUGHT_OPEN: str = "{npc} tritt dir bestimmt in den Weg: „Finger weg von {target}! Das sind meine persönlichen Sachen!“"
    WITNESS_OWNER_CAUGHT_BREAK: str = "{npc} stellt sich dir wütend entgegen: „Sind Sie von Sinnen?! Lassen Sie sofort {target} in Ruhe!“"
    WITNESS_OWNER_CAUGHT_GENERIC: str = "{npc} stoppt dich scharf: „Lassen Sie {target} sofort in Ruhe!“"
    OWNER_NOTICE_OPEN: str = "{npc} stutzt beim Anblick von {target} und mustert den Raum misstrauisch."
    OWNER_NOTICE_SECRET_OPEN: str = (
        "{npc} erstarrt beim Anblick von {target}! Mit finsterem Blick mustert {npc} das Zimmer – "
        "jemand hat dieses Versteck entdeckt."
    )
    OWNER_NOTICE_BROKEN: str = "{npc} hält erschrocken vor {target} inne und wirft einen misstrauischen Blick durch den Raum."
    OWNER_NOTICE_CHANGED: str = "{npc} runzelt die Stirn, als {npc} bemerkt, dass jemand {target} verändert hat."
    TAKE_ALL_SKIPPED_OBSERVED: str = "Einige fremde Gegenstände lässt du liegen, solange du beobachtet wirst."
    UNKNOWN_ROOM: str = "Unbekannt"
    TARGET_FALLBACK: str = "Das Ziel"
    GAME_OVER_DEFAULT: str = "Game Over"
    AI_DIR_TO: str = " nach {direction}"
    AI_DIR_FROM: str = " aus {direction}"

    # --- Clickable Parser Affordances ---
    AFFORDANCE_CMD_LOOK: str = "schaue"
    AFFORDANCE_CMD_PEEK: str = "schaue durch"
    AFFORDANCE_CMD_OPEN: str = "öffne"
    AFFORDANCE_CMD_TALK: str = "rede mit"
    AFFORDANCE_CMD_INV: str = "inventar"
    AFFORDANCE_CMD_NOTES: str = "notizen"
    AFFORDANCE_CMD_LISTEN: str = "lausche"
    AFFORDANCE_CMD_WAIT: str = "warte"
    AFFORDANCE_CMD_LEAVE_HIDE: str = "raus"
    AFFORDANCE_CMD_END_DIALOGUE: str = "tschüss"
    AFFORDANCE_CMD_CANCEL: str = "stop"
    AFFORDANCE_LABEL_LOOK: str = "Umschauen"
    AFFORDANCE_LABEL_INV: str = "Inventar"
    AFFORDANCE_LABEL_NOTES: str = "Notizen"
    AFFORDANCE_LABEL_LISTEN: str = "Lauschen"
    AFFORDANCE_LABEL_WAIT: str = "Warten"
    AFFORDANCE_LABEL_LEAVE_HIDE: str = "Herauskommen"
    AFFORDANCE_LABEL_END_DIALOGUE: str = "Tschüss"
    AFFORDANCE_LABEL_CANCEL: str = "Abbrechen"
    AFFORDANCE_PREFIX_OPEN: str = "Öffne {name}"
    AFFORDANCE_PREFIX_PEEK: str = "Spähe: {name}"
    AUTOCOMPLETE_DIR_MAP: dict[str, str] = {
        "north": "norden",
        "south": "süden",
        "east": "osten",
        "west": "westen",
        "northeast": "nordosten",
        "northwest": "nordwesten",
        "southeast": "südosten",
        "southwest": "südwesten",
        "up": "oben",
        "down": "unten",
        "out": "raus",
    }
    AUTOCOMPLETE_CORE_VERBS: tuple[str, ...] = (
        "schaue",
        "gehe",
        "nimm",
        "lege",
        "öffne",
        "schließe",
        "benutze",
        "rede mit",
        "zeige",
        "gib",
        "lies",
        "lausche",
        "warte",
        "klettere",
        "verstecke",
        "spiele",
        "wiege",
        "zerstöre",
        "inventar",
        "notizen",
        "journal",
        "map",
        "hilfe",
        "save",
        "load",
    )
    RECOVERY_LABEL_HELP: str = "Hilfe"
    RECOVERY_CMD_HELP: str = "hilfe"
    RECOVERY_PREFIX_TRY: str = "Meintest du: {cmd}?"

    # --- Runtime Diagnostics, Save/Load & Effect Errors ---
    ERR_NPC_STATE_MISSING: str = "NPC '{npc_id}': Zustand '{state}' fehlt."
    ERR_CLONE_FAILED: str = "GameState konnte nicht geklont werden."
    ERR_ROOM_NOT_FOUND: str = "ERROR: Raum '{room_id}' nicht gefunden."
    ERR_SAVE_NOT_DICT: str = "Spielstand muss ein JSON-Objekt sein."
    ERR_SAVE_META_INVALID: str = "Metadaten im Spielstand fehlen oder sind ungültig."
    ERR_SAVE_SCHEMA_UNSUPPORTED: str = (
        "Saveformat {found} wird nicht unterstützt (erwartet: {expected})."
    )
    ERR_SAVE_CHAPTER_MISMATCH: str = (
        "Spielstand gehört zu '{saved}', nicht zu '{current}'."
    )
    ERR_SAVE_FIELD_INVALID: str = "'{field}' im Spielstand ungültig."
    ERR_SAVE_TAMPER_ENTRY_INVALID: str = "Eintrag in 'tamper_tracker' ungültig."
    ERR_SAVE_ROOM_MISSING: str = "Gespeicherter Raum '{room_id}' fehlt."
    ERR_SAVE_HIDDEN_MISSING: str = "Versteck-Objekt '{obj_id}' fehlt."
    ERR_SAVE_NPC_ENTRY_INVALID: str = "NPC-Eintrag im Spielstand ungültig."
    ERR_SAVE_OBJECT_ENTRY_INVALID: str = "Objekt-Eintrag im Spielstand ungültig."
    LOG_LOAD_FAILED: str = "Laden fehlgeschlagen: %s"
    LOG_SAVE_FILE_ERROR: str = "Fehler beim Speichern von '%s': %s"
    LOG_LOAD_CRITICAL_ERROR: str = "Kritischer Fehler beim Laden von '%s': %s"
    LOG_CONFIG_READ_ERROR: str = "Konnte %s nicht lesen: %s"
    LOG_CLIPBOARD_WRITE_FAILED: str = "Zwischenablage konnte nicht beschrieben werden."
    LOG_ASSET_LOAD_ERROR: str = "Fehler beim Laden von '%s': %s"
    LOG_LLM_URL_INVALID: str = "Ungültige LLM-URL verworfen."
    LOG_LLM_URL_DISALLOWED: str = "Nicht erlaubte LLM-URL verworfen (%s)."
    LOG_LLM_PORT_INVALID: str = "Ungültiger Port in LLM-URL verworfen (%s)."
    LOG_LLM_API_KEY_ENV_IGNORED: str = "Nicht erlaubter api_key_env-Name ignoriert: %s"
    LOG_LLM_TIMEOUT: str = "LLM Timeout (%s) - Server antwortet zu langsam."
    LOG_LLM_ERROR: str = "LLM Fehler (%s): %s"
    LOG_LOADER_MODULE_FAILED: str = "StoryLoader: Modul '%s' konnte nicht geladen werden: %s"
    LOG_LOADER_COMMON_MISSING: str = "StoryLoader: Common-Layer '%s' nicht verfügbar: %s"
    LOG_LOADER_CHAPTER_INVALID: str = "StoryLoader: Kapitel '%s' ist ungültig: %s"
    ERR_LOADER_ENTRY_NOT_DICT: str = "Listen-Eintrag im {layer}-Layer muss ein Dict sein."
    ERR_LOADER_DUPLICATE_ID: str = "Doppelte ID '{entry_id}' im {layer}-Layer."
    ERR_LOADER_DUPLICATE_REL: str = "Doppelte Beziehung ({source}, {target}) im {layer}-Layer."
    ERR_LOADER_LINK_UNRESOLVED: str = (
        "Layer-Link '{room_id}:{direction}' kann Tag '{tag}' nicht auflösen."
    )
    ERR_BRIDGE_CHAPTER_LOAD_FAILED: str = "Kapitel '{chapter}' konnte nicht geladen werden."
    ERR_CRAFT_RESULT_MISSING: str = "Rezept-Ergebnis '{result_id}' fehlt trotz Validierung."
    ERR_EFFECT_NOT_DICT: str = "Effekt muss ein Dict sein."
    ERR_EFFECT_UNKNOWN_TYPE: str = "Unbekannter Effekttyp '{effect_type}'."
    ERR_EFFECT_NPC_OR_ROOM_INVALID: str = (
        "{effect_type}: NPC '{npc_id}' oder Raum '{room_id}' ungültig."
    )
    ERR_EFFECT_ROOM_INVALID: str = "{effect_type}: Raum '{room_id}' ungültig."
    ERR_EFFECT_NPC_STATE_MISSING: str = "NPC '{npc_id}' für Zustandswechsel fehlt."
    ERR_EFFECT_NEED_FACT: str = "{effect_type} benötigt 'fact'."
    ERR_EFFECT_ROOM_MISSING: str = "Raum '{room_id}' für {effect_type} fehlt."
    ERR_EFFECT_NEED_UPDATES_DICT: str = "{effect_type} benötigt ein 'updates'-Dict."
    ERR_EFFECT_NEED_NONEMPTY_VALUE: str = "{effect_type} benötigt nicht-leeres 'value'."
    ERR_EFFECT_NEED_BOOL_VALUE: str = "{effect_type} benötigt 'value' als Boolean."
    ERR_EFFECT_OBJ_MISSING: str = "Objekt '{obj_id}' für {effect_type} fehlt."
    ERR_EFFECT_SET_LIGHT_BOOL: str = "set_light benötigt 'value' oder 'lit' als Boolean."
    ERR_EFFECT_SET_LIGHT_FUEL: str = "set_light benötigt numerisches 'fuel' >= 0."
    ERR_EFFECT_ITEM_MISSING: str = "Item '{item_id}' nicht gefunden."
    ERR_EFFECT_SPAWN_LOCATION_INVALID: str = (
        "{effect_type}: Ungültiger Zielort '{location}'."
    )
    ERR_EFFECT_TARGET_MISSING: str = "Objekt/NPC '{target_id}' für Update fehlt."
    ERR_EFFECT_DAMAGE_STABILITY_NUM: str = (
        "damage_stability benötigt einen numerischen Wert 'value'."
    )
    ERR_EFFECT_ADVANCE_TIME_VALUE: str = (
        "advance_time benötigt eine positive ganze Zahl 'value' (Minuten)."
    )
    ERR_EFFECT_SET_GRAVITY_NUM: str = "set_gravity benötigt einen numerischen Wert >= 0."
    ERR_EFFECT_EVENT_MISSING: str = "Event '{event_id}' nicht gefunden."
    ERR_EFFECT_MESSAGE_NEED_TEXT: str = "message benötigt Text."
    ERR_EFFECT_QUEST_UPDATE_NEED_STAGE: str = "quest_update benötigt 'stage'."
    ERR_EFFECT_TREE_JUMP_NEED_ARGS: str = "tree_jump benötigt 'tree' und 'node'."
    ERR_EFFECT_LOAD_CHAPTER_NEED_TARGET: str = "load_chapter benötigt ein Ziel."
    ERR_EFFECT_MODIFY_REL_ACTORS: str = "modify_rel benötigt gültige Akteurs-IDs."
    ERR_EFFECT_MODIFY_REL_SAME_ACTOR: str = (
        "modify_rel: 'source' und 'target' dürfen nicht identisch sein."
    )
    ERR_EFFECT_CLOCK_MISSING: str = "{effect_type}: Clock '{clock_id}' fehlt."
    ERR_EFFECT_CLOCK_NEED_INT: str = "{effect_type} benötigt ganzzahliges '{field}'."
    ERR_TREE_UNDEFINED: str = "Ereignisbaum '{tree_id}' ist nicht definiert."
    ERR_TREE_NODE_MISSING: str = "Ereignisbaum '{tree_id}': Knoten '{node_id}' fehlt."
    ERR_TREE_SAVE_ENTRY_INVALID: str = "Ungültiger Baum-Spielstand für '{tree_id}'."
    ERR_TREE_SAVE_STATUS_INVALID: str = (
        "Ereignisbaum '{tree_id}': Ungültiger Status '{status}'."
    )
    ERR_TREE_SAVE_ACTIVE_NODE_INVALID: str = (
        "Ereignisbaum '{tree_id}': Ungültiger active_node."
    )
    ERR_TREE_SAVE_NODE_MISSING: str = (
        "Ereignisbaum '{tree_id}': Gespeicherter Knoten '{node_id}' fehlt."
    )
    ERR_TREE_SAVE_HISTORY_INVALID: str = (
        "Ereignisbaum '{tree_id}': history/choices ungültig."
    )
    ERR_TREE_SAVE_ENTERED_AT_INVALID: str = (
        "Ereignisbaum '{tree_id}': Ungültiges entered_at."
    )
    ERR_TREE_SAVE_HISTORY_NODE_UNKNOWN: str = (
        "Ereignisbaum '{tree_id}': Unbekannter Knoten in history."
    )
    ERR_QUEST_UNDEFINED: str = "Quest '{quest_id}' ist nicht definiert."
    ERR_QUEST_START_STAGE_MISSING: str = (
        "Quest '{quest_id}': Start-Stage {stage} fehlt."
    )
    ERR_QUEST_STAGE_MISSING: str = "Quest '{quest_id}': Stage {stage} fehlt."
    ERR_QUEST_OUTCOME_UNDEFINED: str = (
        "Quest '{quest_id}': Outcome '{outcome}' ist nicht definiert."
    )
    ERR_QUEST_COMPLETION_STAGE_MISSING: str = (
        "Quest '{quest_id}': completion_stage {stage} fehlt in stages."
    )
    ERR_CLOCK_SAVE_ENTRY_INVALID: str = "Clock '{clock_id}' im Spielstand ungültig."
    ERR_CLOCK_SAVE_VALUE_RANGE: str = (
        "Clock '{clock_id}': Wert {value} außerhalb [0, {max_value}]."
    )
    ERR_CLOCK_SAVE_THRESHOLDS_INVALID: str = (
        "Clock '{clock_id}': fired_thresholds ungültig."
    )
    ERR_REL_SAVE_ENTRY_INVALID: str = "Beziehungseintrag im Spielstand ungültig."
    ERR_REL_SAVE_ACTORS_INVALID: str = "Ungültige Akteurs-IDs im Beziehungs-Spielstand."
