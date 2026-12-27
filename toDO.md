# Narratrix – Offene Aufgaben (toDO)

## Maupiti Episode 1 (`ep1_disappearance`)

### 1. Art-Redesign: Einheitliche Modern-Indie-Pixel-Art (`data/modules/maupiti/assets/images/`)
- **Stil-Bibel:** Moderne Indie-Pixel-Art, reduzierte Tropical-Noir-Palette passend zu `module.py` (`#0d1b2a`, `#2e4a62`, `#48a9a6`, `#e8e4d9`, `#e0b86b`, `#6e472b`/`#4a2e1b`, `#1f4e3d`/`#3b7a57`, `#e05a47`), `1px` dunkle Outlines (`#141926`), klare Farbflächen, 2-stufiges Cel-Shading, kein Anti-Aliasing/Text/UI. Räume: `256×192` RGB PNG; Porträts: `256×256` RGBA PNG (freigestellt über `#FF00FF`).
- **Aktueller Stand:** **36 von 36 fertig** (alle **9/9 NPC-Porträts** sowie alle **27/27 Raumbilder**).
- [x] **Außenraum-Anker erzeugen & prüfen:** `maupiti_pier.png` (`256×192` RGB).
- [x] **Alle 9 NPC-Porträts generieren & freistellen** (`256×256` RGBA): `face_maguy.png`, `face_chris.png`, `face_sue.png`, `face_anita.png`, `face_bob.png`, `face_anton.png`, `face_bruce.png`, `face_roy.png`, `face_juste.png`.
- [x] **Erledigte Raumbilder (15/27, `256×192` RGB):** `maupiti_saloon.png`, `maupiti_pier.png`, `maupiti_in_front_of_maguys.png`, `maupiti_garden.png`, `maupiti_north_beach.png`, `maupiti_south_beach.png`, `maupiti_in_front_of_justes.png`, `maupiti_kitchen.png`, `maupiti_corridor.png`, `maupiti_machine_room.png`, `maupiti_jerome_cabin.png`, `maupiti_bob_cabin.png`, `maupiti_anton_cabin.png`, `maupiti_roy_cabin.png`, `maupiti_bamboo_hold.png`.
- [x] **Nachgezogene Raumbilder (12/27 -> 27/27, `256×192` RGB):**
  - **Außenräume (2):** `maupiti_pond.png`, `maupiti_well.png`.
  - **Höhle & Juste (3):** `maupiti_in_the_well.png`, `maupiti_pirate_cave.png`, `maupiti_juste_hut.png`.
  - **Gästehaus-Zimmer (5):** `maupiti_maguy_room.png`, `maupiti_marie_room.png`, `maupiti_anita_room.png`, `maupiti_sue_room.png`, `maupiti_lucie_room.png`.
  - **Fischkutter Bamboo (2):** `maupiti_bruce_cabin.png`, `maupiti_chris_cabin.png`.
- [x] **Abschluss-Verifikation:** Visuelle Stichprobe, Format-/Transparenz-Check aller 36 PNGs (`27×` `256×192` `Format24bppRgb`, `9×` `256×256` `Format32bppArgb` mit `cornerAlpha=0`), Headless-`AssetLoader`-Test (`36/36` geladen), `python -m tools.validator --all` sowie `SDL_VIDEODRIVER=dummy python -m unittest discover tests` (`162 tests OK`).

### 2. Offene Audit-Befunde (Playtester & NPC-Audit)
- [x] **Privaträume & Schlüssel-Verstecke ab Start absichern (Design-Entscheidung):** Besitzer-Präsenz in den EP1-Routinen deutlich erhöht (`bob_cabin`, `maguy_room`, `anita_room`, `sue_room`) und Zimmertüren standardmäßig geschlossen (unverschlossen); bei freiem Raum bleiben die Items weiterhin direkt erreichbar.
- [x] **Timing & Pacing von `ep1_roy_breakin` (`start_approach`):** Feuert nicht mehr mitten im Dialog mit Bob (`{"type": "dialogue_active", "not": True}`), sondern nach Dialogende; Priority-`110`-Staging-Puffer (`ep1_roy_stage_veranda` für `time_in_node < 4` in `in_front_of_maguys`) sowie `missed_outside`-Schwelle `>= 6` geben Zeit, Maries Zimmer zu erreichen.
- [x] **LLM-Router-`intent`s, `knowledge`-Grounding & restliche Keyword-Kanten (`ep1_disappearance/npcs.py`):**
  - Alle 3 verbliebenen deutschen `intent`-Texte (`maguy.show_pirates_book`, `bob.show_bob_letter`, `bruce.show_bullet`) auf Englisch angeglichen und sämtliche `hidden: True`-Topics aller 9 NPCs mit kompakten englischen `intent`-Beschreibungen sowie unveränderlichem `knowledge`-Grundstock versehen.
  - Identische `_after`-`label`s über alle NPCs differenziert (`maguy`, `sue`, `bob`, `anton`).
  - Punktuelle P→H-Überlappungen und Alltags-Fallbacks nachgeschärft (Maguy nach Briefing *„Was ist mit Marie passiert?“*, Bob *„Wo warst du gestern Abend?“*, Chris *„Was weißt du über den Einbruch?“*, `maguy.briefing` ohne generisches `"zimmer"`, `juste.confront_wig` ohne generisches `"nordstrand"`/`"netz"`).
- [x] **Text-, Grammatik- & Status-Polish:**
  - Zustandsabhängige Begrüßungen (`greetings`-Liste in `DialogueSystem` inkl. Schema/Doku) für Maguy und Bob eingeführt.
  - Unverschlossene Container zeigen `[GESCHLOSSEN]` (nur `is_locked=True` zeigt `[VERSCHLOSSEN]`), Genus-/Dativ-Helper `CommonHandler.format_surface_dative` (*„Auf der Fensterbank“*, *„Auf Maries Kommode“*) und `SHOW_NO_REACTION` mit `„{item}“` im Engine-Kern umgesetzt.
  - `stehe auf` / `aufstehen` sauber als `MovementHandler.stand_up` verdrahtet (steht aus Verstecken auf bzw. meldet *„Du stehst bereits auf den Beinen.“* statt `ORACLE_DISABLED`) sowie Stage-0-Ziel und Korridor-Text um den Weg nach Norden zum Pier präzisiert.

---

## Maupiti Folge-Episoden (Episode 2 & 3)

### Episode 2: Nacht von Tag 1 (`19:30–07:00`) — `ep2_night`
- [x] **Abend-/Nacht-Events:** Anonymer Brief an Anita (`19:00` -> lockt sie um `00:00` zum Brunnen), Roy stiehlt `code_sheet_1` aus `saloon_piano` (`23:00`).
- [x] **Mord an Juste & Spuren (`01:30–02:30`):** `diamond` in `juste_hut`, `medaillon` am `north_beach`, `juste_key` am `pier`, `chess_book` & aktives `roy_radio` (Beschreibung aktualisiert) in `roy_cabin` (ohne `teleport_npc`).
- [x] **Anton & Sue (`02:30–03:30`):** Heimliche Begegnung in `sue_room` & Bestechungs-Widersprüche (per `use` und Dialog-Transaktion).
- [x] **Gezeiten am `pond` (`05:00–07:00`):** `strongbox` wird sichtbar und von Roy regulär geborgen; Leichenfund Juste um `07:00` (inkl. `juste_body` in `juste_hut` und Entfernung des lebenden NPCs `juste`).

### Episode 3: Tag 2, Piratenrätsel, Entschlüsselung & Finale (`07:00–20:00`) — `ep3_finale`
- [x] **Gezeiten-Zyklus am `pond`:** Wechsel `full` / `medium` / `low` für Walassou-Inschrift und `strongbox`.
- [x] **Schüsse am `south_beach` (`10:30`):** Roy & Chris, inkl. Widerspruch zwischen beiden.
- [x] **Klavier-`Code #2` & `Decryption`:** Richtiges Stück aus `marie_song_list` spielen -> `code_sheet_2`; zugängliche/faire Variante der 8×8-Spiegelmatrix-Entschlüsselung mit `chess_book`.
- [x] **Piraten-Rätselkette (`pirate_cave`):** `pirate_cave_key` (in Lampe in `maguy_room`) -> `in_the_well` -> `pirate_cave` -> Reliefs/Zahlen + Waagen-Rätsel (*„3 dead weigh 2 dead“* über das Narratrix-Waagensystem).
- [x] **Leichenfund am `south_beach` (`18:30`) & Agatha-Christie-Abschlussplädoyer:** Identifikation von Lucie statt Marie, Sturm-Versammlung aller 8 Bewohner im verriegelten Salon (ohne `teleport_npc`), 6-teiliges Abschlussplädoyer zur Entlarvung von Marie („Dame in Schwarz“) & Roy.

---

## Maupiti: Story- & System-Integration (Lighting, ConnectionSystem & Stealth)

### Paket 1 — Licht & Dunkelheit (Quick Win)
- [x] **Dunkle Untergrund- & Laderäume (`dark: True` + `dark_desc`):** `in_the_well`, `pirate_cave`, `bamboo_hold` (sowie optional `machine_room`) dunkel schalten, damit Brunnenschacht und `pirate_scale`-Rätsel echte Lichtquellen erfordern.
- [x] **Tragbare Sturmlaterne & `maguy_lamp`:** Tragbare Laterne in `jerome_cabin` oder `saloon` (`light_source: True`, `fuel`/`max_fuel`/`fuel_warn_at`) für das Nacht-Stealth-Dilemma; `maguy_lamp` in `maguy_room` zusätzlich als schaltbare Raumlampe (`light_source: True`, `lit: True`) bei Erhalt des `pirate_cave_key`-Container-Verstecks.
- [x] **Nachtdunkelheit in `ep2_night` & Sturm-Blackout in `ep3_finale`:** In `ep2_night` `settings.outdoor_dark_at_night = True` aktivieren (beleuchtete Außenpunkte wie `pier`/`in_front_of_maguys` gezielt via `dark: False` ausnehmen); in `ep3_parlor_lockdown` optionalen Sturm-Stromausfall (`set_room_dark`) vor dem Abschlussplädoyer prüfen.

### Paket 2 — Multi-Channel `ConnectionSystem` & *Bamboo*-Türen
- [x] **Fenster zu Detektiv-Portalen (`connects_to`) ausbauen:**
  - `marie_window` (`marie_room` ↔ `garden`, bereits eingeschlagen): `two_way: True`, `sight: "clear"`, `acoustic_open: 0.9`, `pass_items: True` (`passable: False` / `broken_passable: False`, `light_spill: "spill"`).
  - `kitchen_window` (`kitchen` ↔ `in_front_of_maguys`): `transparent: True`, `sight: "clear"`, `openable: True` zur Veranda-Überwachung (`ep1`-Annäherung, `ep2`-Anitas Gang zum Brunnen).
  - `sue_window` in `sue_room` (`sue_room` ↔ `garden`, `openable: True`, `sight: "clear"`): Spähen und Lauschen beim nächtlichen Treffen von Anton & Sue (`ep2_night`).
- [x] **Kabinentüren & Bullauge auf der *Bamboo* nachrüsten:** Alle 6 `linked_exit`-Kabinentüren (`jerome_cabin_door`, `bob_cabin_door`, `anton_cabin_door`, `bruce_cabin_door`, `roy_cabin_door`, `chris_cabin_door`) inkl. Sicht-/Akustikdämpfung sowie das `sight: "peek"`-Bullauge `roy_porthole` (`pier` ↔ `roy_cabin`) ergänzt.

### Paket 3 — Story-, Stealth- & KI-Feinschliff
- [x] **`concealed_name`-Overrides in `ep2_night`:** Zeit- und zustandsgesteuerte `overrides` (*„Eine dunkle Gestalt“*) für Roys nächtlichen Klavierdiebstahl (`23:00` + Rückzug), das Mord-Zeitfenster (`01:15–02:15`) und die Gezeitenteich-Bergung (`05:30` + Rückzug) ergänzt.
- [x] **Zwischenspiel `ep1b_bamboo_heist` vertiefen:** Mit verschlossener `roy_cabin_door` (`persist_across_chapters: False`), `roy_porthole`-Aufklärung, `bamboo_ship_bell`-Lärmablenkung, Bruces `guard`-Patrouille & Chris-Ablenkung sowie der dunklen `bamboo_hold`-Route (`bamboo_hold_hatch` + `bamboo_crowbar`) zur vollwertigen Mini-Episode ausgebaut.
- [x] **Durchgängige NPC-`orders`-Kontinuität & spätere Beziehungs-Anbindung:** `orders.enabled: True` für Bob und Chris über `ep1b`/`ep2`/`ep3` fortgeführt (EP3 automatisch bis `ep3_body_reported` begrenzt); `max_suspicion: 65`, die 5 EP1-Bestechungen (`bribe_bob/anita/sue/anton/juste`) via `modify_rel` sowie die gemeinsame Eskalationsuhr `island_suspicion` (`clocks`) vollständig gekoppelt.
- [x] **QS-Abnahme nach Umsetzung:** Vollständiger Audit (`maupiti-blueprint-audit`, `narratrix-object-audit`, `narratrix-map-audit`, `cli_debug`-Playtests) ohne `teleport_npc` durchgeführt; P1-Befunde (`schließe ... auf`-Parserfix, Ep3-`show_medaillon`/`show_diamond` & `hidden_body`/`chris_identify_lucie`-Gating, blonde Perücke Ep1↔Ep3, `strongbox`-Transfer-Guard, `ep2_roy_radio_active` über `on_examine`, `jerome_cabin`-`storm_lantern`-Addon, fehlende Szenerie/Aliase & `pond_water.read_text`) behoben sowie via `tools.validator --all` und `unittest discover tests` abgenommen.

---

## LLM-Ready Playtest & Dialog-Evaluation

- [x] **Headless Playtest-Runner (`tools/playtest_runner.py`):** CLI-/JSONL-Tool ohne Pygame-GUI (inkl. `load_chapter`-Übergängen Ep1 → Ep1b → Ep2 → Ep3) mit strikter blinder Spielersicht (`get_blind_player_view` ohne interne IDs/`knowledge`), `--llm`/`--no-llm`-Schalter und `--transcript out.jsonl` (Eingabe, Antwort, Latenz, Dialog-Pfad `keyword`/`llm_router`/`fallback`/`exit`, `llm_fallback_used`, neu gelernte Fakten, Quest- & Kapitel-Übergänge) inkl. Telemetrie in `DialogueSystem`/`DialogueHandler`.
- [x] **LLM-Dialog- & Router-Eval (`tools/eval_llm_dialogue.py`):** Explizit startbarer Standalone-Benchmark (nicht im Pre-Commit-Hook) gegen ein echtes Modell bzw. mit `--dry-run`:
  - Freeform-Router-Trefferquote anhand von 42 paraphrasierten Detektivfragen ohne exaktes `keyword` (34 positiv + 8 Negativfälle → `NONE`) über alle 9 EP1-NPCs (`MAUPITI_EP1_ROUTER_CASES`).
  - Anti-Spoiler- & Guardrail-Red-Teaming (`MAUPITI_EP1_REDTEAM_CASES`: 9 Suggestiv-/Prompt-Injection-Proben an Roy, Chris & Maguy vor Bedingungs-Freischaltung).
  - Latenz- (`avg`, `p50`, `p95`) und Fallback-Quote (`sanitize_reply` / `preserves_core_facts`) über `MAUPITI_EP1_REWRITE_CASES`.
- [x] **Autonomer LLM-Spieler & Skill-Anbindung (`--auto-player`):** Optionaler Modus `--auto-player --max-turns 80` in `tools/playtest_runner.py` (separates Spieler-LLM sieht strikt nur die blinde Player-View, nutzt freie deutsche Befehle/`notizen`/`zeige`/`warte bis`/Schleich-Timing und bricht bei Stagnation oder Befehls-Schleifen strukturiert ab) sowie Umstellung von `.agents/skills/narratrix-playtester/SKILL.md` auf `tools/playtest_runner.py`.

---

## Engine-Evolution: Sweet-Spot-Roadmap (inspiriert von Rez & Bardic)

- **Referenz-Vorlagen:**
  - **Rez** (`https://rez-lang.com`): Deklarative IF-Sprache & Engine mit First-Class-Weltprimitiven (`@actor`, `@faction`, `@relationship`/`@rel`, `@plot`, `@effect`, `@defaults`, `@elem`, `$template: true`, `@behavior`, `@system`, `@scene`/`@card`).
  - **Bardic** (`https://github.com/katelouie/bardic`): Python-first `.bard`-DSL mit Ink-inspirierter Syntax (`:: Passage`, `+`/`*`, `@if`/`@for`, `@include`, `@render`, parametrisierte Passagen), JSON-Kompilat, Frontend-Templates (NiceGUI, Reflex, React + FastAPI) und VSCode-Extension mit `visjs`-Story-Graph.

> **Leitprinzip (Scope-Guardrail):** Narratrix bleibt eine rein deklarative, deterministisch simulierte Parser-Welt. Bewusst **nicht übernommen** werden Bardics freie `@py: ... @endpy`-Codeblöcke in Kapiteln (zum Schutz von `validator.py`, Savegames und Episoden-Transfer) sowie Rez' `@scene`/`@card`- bzw. Bardics `:: Passage`-Struktur als primäre Choice-Book-Navigation.

### 1. Systemische Narrative & Weltmodell (Rez-Vorlagen)
- [x] **First-Class-Beziehungsmodell (`relationships`):** *(Vorlage: Rez `@relationship` (`@rel`) & `@faction`)* — Schema-validierte Relationen (`trust`, `suspicion`, `attitude`, `tags`, `symmetric`, `carry_over`) in `engine/systems/relationships.py` zwischen Spieler↔NPC und NPC↔NPC mit Conditions/Effects (`rel_value`, `modify_rel`), Save/Load & Episoden-Transfer sowie Anbindung an `AISystem`, `orders` (`min_trust`/`max_suspicion`/`forbid_attitudes`), `check_observed_action`, `llm_grounding.py` und Maupitis Startbeziehungen/Bestechungen.
- [x] **Plot-Clocks (`clocks`):** *(Vorlage: Rez `@plot`-Clocks nach „Blades in the Dark“)* — Benannte Eskalations- und Fortschrittsuhren (`engine/systems/clocks.py`, `current`/`max`, Schwellwert-Trigger/`on_threshold`, `on_complete`, Conditions/Effects `clock_state` & `clock_tick`/`clock_set`/`clock_start`/`clock_stop`, automatische Tick-Kopplung an Zeit, Lärm und Zeugen) inkl. Save/Load v2, Episoden-Transfer und Maupitis `island_suspicion`-Uhr.
- [x] **Deklarative Prototypen & Presets (`extends` / `ARCHETYPES`):** *(Vorlage: Rez `@defaults`, `@elem <alias> = item` & `$template: true`)* — Vererbbares, rekursives Template-Merging (`engine/archetypes.py`, Built-in-Presets wie `oil_lantern`/`glass_window`/`wooden_door`/`porthole`/`guard_npc`, Common/Chapter-`archetypes`, `template: True`, Ketten & Mehrfachvererbung inkl. Zyklusprüfung) in `StoryLoader` & `validate_game_config()`, exemplarisch genutzt in `maupiti`.
- [x] **Passive Traits & Statuseffekte (`passive_effects`):** *(Vorlage: Rez `@effect`)* — Deklarative besitz-/zustandsgebundene Modifikatoren aktiver/getragener Items oder globaler `passive_effects` (`engine/systems/passive_effects.py`: `trait` + `has_trait`-Condition, `noise_multiplier`, `acoustic_boost`, `stability_damage_multiplier`, `provides_light`, `disguise_as`, `scent`, `llm_note`) direkt in Simulation & `llm_grounding.py` ausgewertet, inkl. Beispiel-Traits auf Maupitis Petroleumkanne & Teetasse.

### 2. Authoring-DX & Tooling (Bardic-Vorlagen)
- [x] **Optionale Dialog- & Tree-Teil-DSL:** *(Vorlage: Bardic `.bard`-Syntax — `:: Passage`, `+`/`*` sticky vs. one-time, `@include`, parametrisierte Bausteine)* — Rein deklarativer Compiler (`engine/narrative_dsl.py`: `:: dialogue`, `:: state`, `:: tree`, `:: node`, `:: macro` mit Parametern & `@include`, sticky `+` vs. one-time `*` Topics, `->`-Branches & `> `-Effekt-Kurzformen inkl. `dialogue_dsl`, `dsl`, `narrative_trees_dsl` und `.ndsl`-`dsl_files` im `StoryLoader`) kompiliert vor `validate_game_config()` strikt in kanonische `schema.py`-Dicts (volle `validator.py`-Kompatibilität, ohne `@py:`).
- [x] **Kompakte Inline-Textlogik & parametrisierte Snippets:** *(Vorlage: Bardic `@if`/`@elif`/`@else`/`@endif`, `{expr}` & `<>` Glue)* — Rein deklaratives Template-System (`engine/text_template.py`: `@if`/`@elif`/`@else`/`@endif` inline & mehrzeilig, boolesche Bedingungen über `knows:`/`has:`/`trait:`/`dark`/`weather:`/`rel:`/`clock:`/`obj:`/`npc_*`/`quest:`/`tree:`/`resource:`/`param:`, `{expr}`-Interpolation, `<>`-Glue sowie Common/Chapter-`snippets` mit `defaults` & `@include`/`{snippet:...}` inkl. Zyklus- und Anti-`@py:`-Validierung) angebunden an Raum-, Objekt-, Dialog-, LLM-Grounding-, Event-, Effect- und Clock-Ausgaben.
- [x] **Live-Welt- & Graph-Inspektor (`tools/world_inspector.py`):** *(Vorlage: Bardic VSCode-Extension mit Live-`visjs`-Story-Graph)* — Lokales Entwicklungs-Dashboard auf Stdlib-Basis (`engine/analysis.py::build_world_inspection`, `tools/world_inspector.py` + Offline-SPA `tools/inspector_static/` + `--export-json`) mit Datei-Watch-Live-Reload für Raumnetz (inkl. Ausgänge/Portale/Sicht-/Schall-/Licht-Kanäle aus `ConnectionSystem`), `narrative_trees`, `quests`, NPC-`schedule`-Timelines inkl. Vorausschau-Simulation, `relationships`, `clocks` und Diagnose-Prüfungen.

### 3. UI-Komfort & Frontend-Entkopplung (Rez- & Bardic-Vorlagen)
- [x] **Tabellarische Inventar-Ansicht (`inventar` / `i`):** Strukturierte 5-Spalten-Tabelle in `InventoryHandler.inventory()` + `GameSnapshot["inventory_table"]` (alle Texte zentral in `engine/strings.py`), rendert sauber im Pygame-UI (`main_gui.py` Classic & Cinematic ohne Umbruch-Chaos) sowie als ausgerichtete Texttabelle in Log/`tools/cli_debug.py`:
  - **Item:** Name inkl. Ressourcen-Menge (`35x Dollarnoten`), Behälter-Inhalt (`[OFFEN]`/`[GESCHLOSSEN]`) und aktivem Licht-/Brennstoff-Tag (`[LEUCHTET]`).
  - **Fundort (Screen):** Raumname (optional inkl. Behälter), an dem das Item erstmals aufgenommen/erhalten wurde (`found_room_id`/`found_room_name`, Startbesitz z. B. `Startbesitz`).
  - **Gewicht (ohne Rohwert-Spoiler):** Gestufte Anzeige: `—` (ungewogen), qualitatives Hand-Gefühl (`~leicht`/`~schwer` bzw. `weight_hint`) nach `wiege <item>`, exakter Wert (`0,67 kg`) nach Einzelmessung auf einer funktionsfähigen Waage (`is_scale: True`, nicht Zero-G); Spalte adaptiv/konfigurierbar, sobald Waagen/Wiegen im Kapitel genutzt werden oder mind. ein Item gewogen wurde.
  - **Kombinierbar (Anti-Spoiler):** Konfigurierbar über `settings.inventory_combinable_hint` — `"discovered"` (Standard: `Ja` nur bei bekanntem `blueprint`/Hinweis oder explizitem `combinable_hint: True`), `"all"` (automatisch aus `game.combinations`), `"off"` (ausgeblendet).
  - **Eingesetzt:** Tracking (`ever_used` / `used_actions`), ob das Item bereits erfolgreich angewendet wurde (Crafting/Rezepte, Schlüssel/`open`, `show`/`give`-Reaktion, `play`, `read` mit `read_text`, `turn_on`, `listen ... mit <tool>`, Waage) → zeigt ungenutzte Indizien/Werkzeuge auf einen Blick.
  - **Persistenz & Doku:** Rückwärtskompatible Speicherung der Item-Metadaten (`item_meta`) in Save/Load v2 und Episoden-Transfer (`export_transfer_state`/`apply_transfer_state`) inkl. Updates für `engine/schema.py` und `docs/module_authoring_guide.md`.
- [x] **Klickbare Parser-Affordanzen:** *(Vorlage: Rez `@card`-Interaktionslinks & Bardic `@render`/Choice-Buttons)* — Interaktive Chips/Hotspots (`GameSnapshot["affordances"]`) für sichtbare Ausgänge, Objekte, geschlossene Türen/Portale, NPCs, Dialogoptionen und Disambiguierung in `main_gui.py` (Classic & Cinematic, Linksklick sendet reguläre deutsche Parser-Befehle, Rechtsklick fügt ins Eingabefeld ein, `F3`-Toggle/`settings.show_affordances`); der Parser bleibt die alleinige Semantikschicht.
- [x] **Headless-JSON-/WebSocket-Bridge & schlankes Web-Frontend:** *(Vorlage: Bardic Frontend-agnostisches JSON-Kompilat + FastAPI/React/NiceGUI-Templates & Rez Browser-Auslieferung)* — Dünne Transport-Schicht (`engine/bridge.py` + 100 % Stdlib HTTP-/RFC-6455-WebSocket-Server `tools/web_bridge.py` / `python main_gui.py --web`) über `GameState.get_snapshot()`, `ActionDispatcher` und `resolve_theme()`/`theme_to_web_palette()` sowie ein schlankes, barrierefreies Web-Frontend (`tools/web_static/`) mit Raumbild/Porträt-Compositing, interaktiver SVG-Minimap, tabellarischem Inventar, klickbaren Affordanzen, Save/Load, Classic/Cinematic-Layout sowie Kontrast-/Sepia-Lesemodi.
