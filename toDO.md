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
- [ ] **Privaträume & Schlüssel-Verstecke ab Start absichern (Design-Entscheidung):** `bob_cabin`, `maguy_room`, `anita_room` und `sue_room` stehen ab Turn 2–8 offen (Sequence Break auf *Bobs Notgroschen*, *Briefe der 'Lady in Black'*, *Schlüssel zu Lucies Zimmer*, *Alter Eisenschlüssel*). Entweder Türen sperren oder per `owner`/`private`-Beobachtungslogik/Wissensbedingung absichern.
- [ ] **Timing & Pacing von `ep1_roy_breakin` (`start_approach`):** Feuert derzeit mitten im Dialog mit Bob; Roy erreicht `marie_room` nach ~4 Turns. Optionalen Vorlauf/Puffer prüfen, damit Spieler nicht unvorbereitet beim Betreten abgefangen werden.
- [ ] **LLM-Router-`intent`s, `knowledge`-Grounding & restliche Keyword-Kanten (`ep1_disappearance/npcs.py`):**
  - 4 deutsche `intent`-Texte (`maguy.show_pirates_book`, `anita.show_garden_paper`, `bob.show_bob_letter`, `bruce.show_bullet`) an den englischen Standard angleichen.
  - Englische `intent`-Beschreibungen für wichtige `hidden: True`-Topics (und ggf. kompaktes `knowledge`-Feld mit unveränderlichen Eckdaten pro NPC) ergänzen.
  - Identische `_after`-`label`s differenzieren (`maguy`, `sue`, `bob`, `anton`).
  - Restliche punktuelle P→H-Überlappungen und fehlende Alltags-Fallbacks nachschärfen (z. B. Maguy nach Briefing *„Was ist mit Marie passiert?“*, Bob *„Wo warst du gestern Abend?“*, Chris *„Was weißt du über den Einbruch?“*, `maguy.briefing` `"zimmer"` vs. `"anitas zimmer"`, `juste.confront_wig` `"nordstrand"`/`"netz"`).
- [ ] **Text-, Grammatik- & Status-Polish:**
  - Doppeltes Sprecher-Präfix bei Bobs Reaktion auf `Briefe der 'Lady in Black'` (`Bob: "Bob weicht deinem Blick aus …"`).
  - Wiederkehrende Start-Begrüßung bei Maguy auch nach Briefing/Einbruch durch `state`-/`condition`-abhängige Begrüßung ersetzen.
  - `[VERSCHLOSSEN]` vs. nur geschlossen bei unverschlossenen Containern in `schaue` (z. B. `Wandschrank` in `jerome_cabin`).
  - Artikel-/Genus-Glitches: *„Auf dem Fensterbank“* (`sue_windowsill`), *„Auf dem Maries Kommode“* (`marie_dresser`), fehlender Artikel bei `SHOW_NO_REACTION` (*„wirft einen Blick auf Brief an Jérôme“*).
  - `stehe auf` im Stehen (besseres Feedback statt *„Funktion steht nicht zur Verfügung“*) sowie Stage-0-Ziel *„an Deck“* vs. direkter Ausgang `corridor` → `pier`.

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

## LLM-Ready Playtest & Dialog-Evaluation

- [ ] **Headless Playtest-Runner (`tools/playtest_runner.py`):** CLI-/JSON-Tool ohne Pygame-GUI (inkl. `load_chapter`-Übergängen Ep1 → Ep1b → Ep2 → Ep3) mit strikter blinder Spielersicht (nur Logs, Raumname, Uhrzeit, Wetter, `dialogue_active` – keine internen `knowledge`-IDs oder Lösungen), `--llm`/`--no-llm`-Schalter und `--transcript out.jsonl` (Eingabe, Antwort, Latenz, Dialog-Pfad `keyword`/`llm_router`/`fallback`, neu gelernte Fakten, Quest-Übergänge).
- [ ] **LLM-Dialog- & Router-Eval (`tools/eval_llm_dialogue.py`):** Explizit startbarer Benchmark (nicht im Pre-Commit-Hook) gegen ein echtes Modell:
  - Freeform-Router-Trefferquote anhand von 30–50 paraphrasierten Detektivfragen ohne exaktes `keyword` (inkl. Negativfälle → `NONE`) zur Schärfung der `intent`-Beschreibungen in `npcs.py`.
  - Anti-Spoiler- & Guardrail-Red-Teaming (Suggestivfragen an Roy, Chris & Maguy vor Bedingungs-Freischaltung).
  - Latenz- und Fallback-Quote (`sanitize_reply` / `preserves_core_facts`).
- [ ] **Autonomer LLM-Spieler & Skill-Anbindung (`--auto-player`):** Optionaler Modus `--auto-player --max-turns 80` in `tools/playtest_runner.py` (separates Spieler-LLM sieht nur die blinde Player-View, nutzt freie deutsche Befehle/`notizen`/`zeige`/`warte bis`/Schleich-Timing und meldet Stuck-Situationen) sowie Umstellung von `.agents/skills/narratrix-playtester/SKILL.md` auf `tools/playtest_runner.py`.

---

## Engine-Evolution: Sweet-Spot-Roadmap (inspiriert von Rez & Bardic)

- **Referenz-Vorlagen:**
  - **Rez** (`https://rez-lang.com`): Deklarative IF-Sprache & Engine mit First-Class-Weltprimitiven (`@actor`, `@faction`, `@relationship`/`@rel`, `@plot`, `@effect`, `@defaults`, `@elem`, `$template: true`, `@behavior`, `@system`, `@scene`/`@card`).
  - **Bardic** (`https://github.com/katelouie/bardic`): Python-first `.bard`-DSL mit Ink-inspirierter Syntax (`:: Passage`, `+`/`*`, `@if`/`@for`, `@include`, `@render`, parametrisierte Passagen), JSON-Kompilat, Frontend-Templates (NiceGUI, Reflex, React + FastAPI) und VSCode-Extension mit `visjs`-Story-Graph.

> **Leitprinzip (Scope-Guardrail):** Narratrix bleibt eine rein deklarative, deterministisch simulierte Parser-Welt. Bewusst **nicht übernommen** werden Bardics freie `@py: ... @endpy`-Codeblöcke in Kapiteln (zum Schutz von `validator.py`, Savegames und Episoden-Transfer) sowie Rez' `@scene`/`@card`- bzw. Bardics `:: Passage`-Struktur als primäre Choice-Book-Navigation.

### 1. Systemische Narrative & Weltmodell (Rez-Vorlagen)
- [ ] **First-Class-Beziehungsmodell (`relationships`):** *(Vorlage: Rez `@relationship` (`@rel`) & `@faction`)* — Schema-validierte Relationen (`trust`, `suspicion`, `attitude`, `tags`) zwischen Spieler↔NPC und NPC↔NPC mit Conditions/Effects (`rel_value`, `modify_rel`) sowie Anbindung an `AISystem`, `orders`, `check_observed_action` und `llm_grounding.py`.
- [ ] **Plot-Clocks (`clocks`):** *(Vorlage: Rez `@plot`-Clocks nach „Blades in the Dark“)* — Benannte Eskalations- und Fortschrittsuhren (`current`/`max`, Schwellwert-Trigger/`on_threshold`, Tick-Kopplung an Zeit, Lärm oder Zeugen) als leichtgewichtige Ergänzung zu `narrative_trees`, inkl. Save/Load- & Episoden-Transfer.
- [ ] **Deklarative Prototypen & Presets (`extends` / `ARCHETYPES`):** *(Vorlage: Rez `@defaults`, `@elem <alias> = item` & `$template: true`)* — Vererbbares Template-Merging beim Laden in `StoryLoader` (z. B. `"extends": "oil_lantern"` oder `"glass_window"`), um Dict-Boilerplate in Modulen zu reduzieren, ohne den Datenvertrag zu brechen.
- [ ] **Passive Traits & Statuseffekte (`passive_effects`):** *(Vorlage: Rez `@effect`)* — Deklarative besitz-/zustandsgebundene Modifikatoren aktiver/getragener Items oder Zustände (z. B. Identitätsmaskierung, Geräuschmodifikator beim Schleichen, Kälteschutz, Licht/Geruch) direkt in Simulation & Grounding ausgewertet.

### 2. Authoring-DX & Tooling (Bardic-Vorlagen)
- [ ] **Optionale Dialog- & Tree-Teil-DSL:** *(Vorlage: Bardic `.bard`-Syntax — `:: Passage`, `+`/`*` sticky vs. one-time, `@include`, parametrisierte Bausteine)* — Kompaktes, prosa-freundliches Textformat für NPC-Dialoge und `narrative_trees`, das beim Laden strikt in exakt die bestehenden `schema.py`-Datenstrukturen kompiliert (volle `validator.py`-Kompatibilität bleibt erhalten).
- [ ] **Kompakte Inline-Textlogik & parametrisierte Snippets:** *(Vorlage: Bardic `@if`/`@elif`/`@else`/`@endif`, `{expr}` & `<>` Glue)* — Leichtgewichtige Bedingungs-/Varianten-Syntax für Beschreibungen und wiederkehrende Dialogbausteine (beschränkt auf deklarative Conditions ohne `@py:`).
- [ ] **Live-Welt- & Graph-Inspektor (`tools/world_inspector.py`):** *(Vorlage: Bardic VSCode-Extension mit Live-`visjs`-Story-Graph)* — Lokales Entwicklungs-Dashboard auf Basis von `engine/analysis.py` und `ConnectionSystem` mit Live-Reload für Raumnetz (inkl. Sicht-/Schall-/Portal-Kanäle), `narrative_trees`, `quests` und NPC-`schedule`-Timelines.

### 3. UI-Komfort & Frontend-Entkopplung (Rez- & Bardic-Vorlagen)
- [ ] **Klickbare Parser-Affordanzen:** *(Vorlage: Rez `@card`-Interaktionslinks & Bardic `@render`/Choice-Buttons)* — Interaktive Chips/Hotspots für sichtbare Ausgänge, Objekte, Portale und NPCs im UI, die reguläre deutsche Parser-Befehle erzeugen (Spieler *können* frei tippen oder klicken; der Parser bleibt die alleinige Semantikschicht).
- [ ] **Headless-JSON-/WebSocket-Bridge & schlankes Web-Frontend:** *(Vorlage: Bardic Frontend-agnostisches JSON-Kompilat + FastAPI/React/NiceGUI-Templates & Rez Browser-Auslieferung)* — Dünne Transport-Schicht über `GameState.get_snapshot()` und `ActionDispatcher` als optionaler Browser-Client für schnelles Playtesting, Teilen ohne Python-Setup und moderne Typografie/Barrierefreiheit.
