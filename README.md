# Narratrix Engine 6.0

Narratrix ist eine modulare, datengetriebene Textadventure-Engine für Python mit
einem integrierten Browser-/Web-Frontend (`tools/web_bridge.py` + `tools/web_static/`).
Kapitel enthalten ausschließlich Welt- und Storydaten; die Logik liegt
in wiederverwendbaren Handlern und Systemen. Sämtliche Kapitel werden beim Laden
gegen denselben Datenvertrag validiert.

## Installation und Start

Voraussetzung ist Python 3.10 oder neuer.

```bash
python -m pip install -r requirements.txt
python main_gui.py
python main_gui.py --module test_lab
```

`requirements.txt` installiert das deutsche Spacy-Modell
`de_core_news_md`. Ist Spacy oder das Modell nicht verfügbar, verwendet die
Engine automatisch den regelbasierten Parser.

Die Laufzeitkonfiguration liegt in `data/config.json`. Dort werden Standardmodul
(`default_module`), Auflösung, Parser und die optionale Verbindung zu einem lokalen
OpenAI-kompatiblen LLM konfiguriert.

### Terminal-Debug-Modus (Headless)

Zum schnellen Testen und Durchspielen beliebiger Module im Terminal existiert
`tools/cli_debug.py` (alternativ `python main_gui.py --cli`):

```bash
# Interaktive Terminal-Sitzung (Debug-Befehle mit ':help')
python -m tools.cli_debug --module maupiti

# Skript-/Batch-Lauf mit automatischem Zustands-Diff pro Zug
python -m tools.cli_debug --module maupiti --commands "gehe osten; rede mit Maguy; Wie kann ich helfen?" --diff

# Strukturierte JSONL-Ausgabe pro Zug (z. B. für automatisierte Playtests)
python -m tools.cli_debug --module deep_zero --commands "schaue; :state" --jsonl
```

Read-only-Inspektionsbefehle wie `:state`, `:room`, `:npcs`, `:topics`, `:quests`,
`:events`, `:knowledge` und `:diff` sind immer aktiv; zustandsändernde Cheat-Befehle
(`:tp`, `:give`, `:learn`, `:time`, `:npc`, `:chapter`) erfordern explizit `--cheats`.

### Web-Frontend & Headless JSON-/WebSocket-Bridge

Über `main_gui.py` (Standard-Start) oder `tools/web_bridge.py` lässt sich Narratrix 6.0
ohne zusätzliche Drittanbieter-Abhängigkeiten als lokaler HTTP- + RFC-6455-WebSocket-Server
im Browser spielen:

```bash
python main_gui.py
python main_gui.py --module test_lab
python -m tools.web_bridge --module maupiti --open
python main_gui.py --deep-zero --port 8765
```

Das Web-Frontend (`tools/web_static/`) übernimmt automatisch Modul-Themes, Raumbilder
und transparente NPC-Porträts, die SVG-Minimap, das tabellarische Inventar sowie
klickbare Parser-Affordanzen (inkl. Classic/Cinematic-Layout, Kontrast-/Sepia-Lesemodus
und Save/Load).

## Architektur

- `engine/game_state.py`: autoritativer, speicherbarer Weltzustand.
- `engine/schema.py`: gemeinsamer Datenvertrag und Referenzprüfung.
- `engine/handlers/`: Spieleraktionen wie Bewegung, Inventar und Mechanik.
- `engine/systems/`: Events, Effekte, Quests, verzweigte `narrative_trees`, Crafting/Transaktionen, KI (Behavior Trees, gewichtete `schedule`-Bereiche und `overrides`), Akustik und LLM-Grounding.
- `engine/parser/`: regelbasierte und Spacy-basierte Texteingabe.
- `data/modules/`: eigenständige Spielmodule (z. B. `deep_zero`, `test_lab`, …) mit jeweils eigenem `module.py`-Manifest, Kapiteln, optionalem `common/`-Layer und isolierten `assets/`.
- `tools/`: Validator, Simulationsansicht und JSON World Editor.
- `tests/`: Regressionstests der Kernsysteme.

Falls ein Modul einen `common_module`-Layer deklariert, wird dieser zuerst geladen.
Kapitel überschreiben Räume, Objekte, NPCs und Events mit derselben ID. Doppelte oder
ungültige Referenzen führen bereits beim Laden zu einem verständlichen Fehler.

Eine vollständige Referenz zum Erstellen eigener Spielmodule, Kapitel, Quests,
Akustik-/Physik-Objekte und NPC-Befehle findet sich im
[Module & Chapter Authoring Guide](docs/module_authoring_guide.md).

## Verbindliche IDs

Bei Räumen und Objekten müssen Dictionary-Schlüssel und internes `id`-Feld
identisch sein:

```python
ITEMS = {
    "soldering_iron": {
        "id": "soldering_iron",
        "name": "Lötkolben",
        "location": "workshop",
        "type": "item",
        "is_tool": True,
    }
}
```

Mehrere Ressourcenstapel erhalten eindeutige Objekt-IDs und eine gemeinsame
`resource_id`, zum Beispiel `scrap_1` und `scrap_2` mit
`resource_id: "scrap_metal"`.

## Crafting

Rezepte validieren erst alle Voraussetzungen und verändern den Zustand danach
atomar:

```python
{
    "verb": "use",
    "items": ["scrap_metal", "workbench"],
    "ingredients": {"scrap_metal": 2, "wire": 1},
    "tools": ["soldering_iron"],
    "station": "workbench",
    "blueprint": "knows_circuitry",
    "result": "hacked_chip",
    "message": "Du lötest die Schaltung zusammen.",
}
```

- `items`: Interaktionspartner des Befehls.
- `ingredients`: verbrauchte Inventarressourcen.
- `tools`: erforderliche, nicht verbrauchte Inventargegenstände.
- `station`: erreichbares Objekt im aktuellen Raum.
- `blueprint`: erforderlicher Wissenseintrag.
- `result`: vorhandenes Ergebnisobjekt, das ins Inventar verschoben wird.

## Events, Effekte und Quests

Events besitzen einen Trigger (`time`, `location`, `condition`, `complex` oder
`manual`) und optionale Zusatzeffekte. Zeit- und Orts-Trigger können zusätzlich
mit `condition` eingeschränkt werden.

Unterstützte Effekte sind unter anderem:

- `message`, `learn`, `receive_item`, `update_object`
- `move_npc`, `teleport_npc`, `set_npc_state`
- `trigger_event`, `damage_stability`, `set_gravity`, `game_over`
- `quest_start`, `quest_update`, `quest_complete`, `quest_fail`
- `tree_start`, `tree_cancel`, `tree_jump`
- `load_chapter`

Zusätzliche Story- und UI-Features:

- **Verzweigte Ereignisbäume (`narrative_trees`):** Deklarative Zustandsbäume mit `on_enter`, priorisierten `branches`, `terminal`-Outcomes, `carry_over` über `load_chapter`-Grenzen sowie Bedingungen wie `tree_state`, `time_of_day`, `time_in_node`, `npc_with_player` und `npcs_together`.
- **Dialog-Transaktionen & versteckte Themen:** Dialogoptionen unterstützen `hidden: True` + `keywords` (Freitext-Stichworte) sowie `transaction` (atomare Ausführung eines `COMBINATIONS`-Rezepts).
- **Interaktive Objekte:** `openable`/`open_desc` (öffenbare Nicht-Container), `read_text` (`lies`), `playable`/`play_text`/`play_audience_text`/`play_noise` (`spiele`), `hiding_spot` (`verstecke`) und `transparent` (Sichtlinie durch geschlossene Türen).
- **Minimap, Cinematic-Modus & Uhrzeit:** Konfigurierbare Auto-Minimap (`minimap`) mit Klick-Schnellreise zu besuchten Orten, optionales Split-Layout (`ui_mode: "cinematic"`) sowie optionale Echtzeit-Uhr im HUD (`meta.clock_start_minutes`).
- **Undo, Auto-Save & Schnellreise:** Mehrstufiger Rückgängig-Stapel (`undo` / `rückgängig` sowie Topbar-/Game-Over-Buttons im Web-Client), rollierende `autosave.json`-Kontrollpunkte (Kapitelwechsel, vor `game_over` und periodisch in der Web-Bridge) sowie Schnellreise entlang besuchter Räume (`gehe zu <ort>` / `goto <ort>` mit automatischem Stopp bei Events, Alarmen oder blockierten Türen).
- **Parser-Komfort:** Pronomen-/Anapher-Auflösung (`es`/`ihn`/`sie`/`it`/`him`/`her`), Befehlswiederholung (`nochmal`/`wiederhole`/`g`/`again`) und Kettenbefehle (`;` sowie `, dann ` / `, danach ` / `, then `) mit einem gemeinsamen Undo-Schritt und Abbruch bei Fehlern, Alarmen oder Dialogen.
- **Multi-Provider-LLM-Fallback:** Optionale OpenAI-kompatible Anbieterkette (`llm_providers`, `llm_fallback_url`/`_model`/`_api_key`) mit automatischem Cooldown pro Provider.

Beispiel:

```python
{
    "id": "repair_complete",
    "trigger": "manual",
    "effects": [
        {"type": "quest_update", "id": "main_repair", "stage": 1},
        {"type": "message", "message": "Die Anlage läuft wieder."},
    ],
}
```

Quest-Stages sind Ganzzahlen. Abschluss und Fehlschlag werden explizit über
`quest_complete` beziehungsweise `quest_fail` ausgelöst.

## Physik, Schwerkraft & Zerstörung

- **Waagen & Abwägen:** Objekte mit `is_scale: True` messen das Auflagegewicht (`Masse * Raum-Schwerkraft`), aktualisieren ihr Display bei `lege`/`nimm` live und triggern `scale_weight`-Bedingungen (inkl. Operatoren `==`, `>=`, `<=`, `>`, `<` und `tolerance`). Das Verb `wiege` schätzt ein Objekt qualitativ in der Hand ein (`weight_hint` optional) oder vergleicht zwei Objekte (`wiege A gegen B`).
- **Systemische Schwerkraft & Zero-G:** Räume können `gravity` (in `g`, Standard `1.0`) definieren und dynamisch per `set_gravity` ändern (prüfbar über `gravity`). In Schwerelosigkeit (`gravity == 0.0`) schaltet die Waage auf `0.00 kg` (ohne `scale_weight`-Auslösung), `lege ...`/`drop` lässt Objekte schweben, alle nicht-blockierten Höhenebenen im Raum werden ohne Leiter erreichbar (`hoch`/`runter` schwebt), und Flüssigkeiten (`matter: "liquid"`) entweichen aus offenen Behältern als `floating: True` – sie lassen sich per `fange <flüssigkeit> mit <behälter>` wieder einfangen, gehen aber bei Rückkehr der Schwerkraft dauerhaft verloren.
- **Zerstörung & Haltbarkeit:** `break_` prüft `break`-Rezepte vor generischem Schaden (`damage >= toughness` oder `fragile: True`). Zerstörte Container öffnen sich und geben feste Inhalte frei bzw. verschütten Flüssigkeiten; `break_drops` spawnt Trümmer aus `void`, `break_noise` alarmiert nahe `guard`-NPCs über `AcousticsSystem`, zerbrechliche Werkzeuge können selbst zerspringen, `repariere` stellt die Originalbeschreibung wieder her, und defekte Objekte (`state: "broken"`) sind als Werkzeug, Kletterobjekt, Akustik-Verstärker und Waage gesperrt.

## NPC-Autonomie, Routinen & Befehle

- **Gewichtete Aufenthaltsbereiche (`schedule`):** NPCs können über `schedule` (unter `behavior_id: "routine"`, `"idle"`, `"guard"` oder `"fearful"`) gewichtete Zielräume (`rooms: {"lab": 70, "cantina": 30}`) mit Verweildauer (`stay_minutes`, gemessen ab Ankunft) sowie optionalen Zeitfenstern (`start_time`/`end_time`), `condition`s und Pflicht-Terminen (`mandatory: True`) definieren.
- **Situations-Overrides (`overrides`):** Bedingungsbasierte Regeln (`condition`, `target`, `priority`) leiten NPCs bei Ereignissen (z. B. Sektor-Alarm) zwingend zu einem Zielraum. Enden Override oder Pflicht-Fenster, kehrt der NPC automatisch zu seiner Routine zurück.
- **Prioritätskette & Spieler-Befehle:** `AISystem.process_all_npcs()` wertet in fester Reihenfolge aus: `active_order` (Spieler-Befehle via `orders`, z. B. `<npc>, folge mir`) → `overrides` → `schedule` (`mandatory: True`) → Behavior Tree (reaktive KI → gewichtetes `schedule` → `waypoints`/`idle`).

## Befehle

- `schaue [objekt]`, `lies <objekt>`
- `gehe <richtung>`
- `klettere <objekt|hoch|runter>`
- `nimm`, `fange <flüssigkeit> mit <behälter>`, `lege`, `gib`
- `wiege <objekt> [gegen <objekt>]`
- `benutze <objekt> mit <objekt>`, `spiele <objekt>`
- `öffne`, `schließe`, `zerstöre`, `repariere`
- `lausche [an <objekt> mit <werkzeug>]`, `verstecke`
- `rede mit <person>`, `befiehl <npc> ...`
- `inventar`, `journal`, `karte`
- `warte [minuten]`
- `hilfe` (`?`), `save [name]`, `load [name]`
- Debug: `orakel` (`oracle`, `hack`)

Höhe, Erreichbarkeit, geschlossene Türen und Inventarbesitz werden von den
zustandsverändernden Aktionen geprüft.

## Werkzeuge

Aktuelles Kapitel oder alle Module validieren:

```bash
python -m tools.validator --all
python -m tools.validator --module test_lab
python -m tools.validator data.modules.deep_zero.chapters.ep1_deep_zero.config
python -m tools.validator --export-trees data.modules.deep_zero.chapters.ep1_deep_zero.config
python -m tools.validator --module deep_zero --export-chapters
```

JSON-Welt bearbeiten:

```bash
python -m tools.world_editor
```

Der World Editor bewahrt neben Räumen, Objekten und NPCs auch Events, Quests und
Rezepte eines geladenen JSON-Kapitels. Solche JSON-Dateien können direkt mit
`StoryLoader.load_chapter("/pfad/zum/kapitel.json")` geladen werden.

Simulation anzeigen:

```bash
python -m tools.world_inspector
```

## Tests

```bash
python -m unittest discover -v
```

Savegames verwenden Schema-Version 2 und enthalten die Kapitelidentität.
Spielstände älterer oder anderer Kapitel werden bewusst nicht stillschweigend
in einen inkompatiblen Zustand geladen.
