---
name: narratrix-module-authoring
description: >-
  Use when creating or editing Narratrix 6.0 modules, chapters, rooms, items,
  NPCs, quests, combinations, or updating docs/module_authoring_guide.md.
---

# Narratrix 6.0 Module Authoring & Data Contract

Check these invariants whenever designing, editing, or validating modules and chapters under `data/modules/`.

## 1. World-Building & Object Consistency

- **Objekt-Konsistenz:** Jedes in Raumbeschreibungen konkret benannte Element, Möbelstück oder Umgebungsdetail (z. B. Leitern, Schächte, Maschinen, Tische, Betten, Felsen) muss als reales Objekt in `items.py` mit passenden Aliasen existieren, damit Spieler mindestens mit `schaue` darauf reagieren können:
  - Rein atmosphärische Details: `TYPE_SCENERY` (ausgeblendet aus der Boden-Itemliste, aber inspizierbar).
  - Funktionale Elemente: `TYPE_FIXTURE`, `TYPE_CONTAINER` oder `TYPE_SURFACE`.
  - Objektbeschreibungen (`desc`) dürfen keine neuen, nicht modellierten greifbaren Einzelgegenstände (z. B. Werkzeug, Kaffeekanne, Kerze) nennen oder bewegliche Items statisch als dauerhaft anwesend behaupten. Dynamische Umgebungs-/Zustandswechsel (Tageszeit, Wetter, Zerstörung, Präsenz von Items) über `desc_variants`, `desc_addons` und `img_variants` abbilden.
- **Privaträume, Besitz & Verstecke (`owner`/`private`):** Private Kabinen/Zimmer und fremde Geld-/Beweisverstecke über `"owner"` und `"private": True` (optional `restricted_actions`, `witness_block_msg`, `owner_caught_msg`, `on_owner_caught`, `on_witness_caught`, `allow_when_observed_if`) absichern. Normale Durchgangstüren (`linked_exit`) bleiben davon unberührt.
- **Höhenebenen (Elevation):** Objekte und NPCs mit `level > 0` müssen beim Raumwechsel (`_list_room_items`) und bei `schaue` mit Höhenangaben (`oben/unten auf Ebene X`) transparent visualisiert werden.
- **Verbindliche IDs:** In allen Kapiteln müssen Dictionary-Keys und das interne `id`-Feld strikt übereinstimmen.
- **Rezept-Verben (`COMBINATIONS`):** In `items.py` dürfen Rezepte laut Schema ausschließlich die Verben `"use"` oder `"break"` verwenden. Synonyme Aktionen (*reparieren*, *anwenden*, *schlagen*) mappt der Dispatcher automatisch auf diese beiden Basistypen.
- **Transaktions-Konsistenz (`items.py` vs. `npcs.py`):** Wenn ein Rezept in `COMBINATIONS` sowohl über `give`/`use` als auch über eine Dialog-`transaction` erreichbar ist, müssen `condition`-Gates und Hinweistexte (`message` vs. `text`) zwischen `items.py` und `npcs.py` konsistent gehalten werden.

## 2. Room Network, Modules & Episodes

- **Geometrisch konsistentes Raumnetz:** Raum-`exits` müssen streng symmetrisch (`A --dir--> B` ⇔ `B --opposite(dir)--> A`) und auf einem zyklus- und kollisionsfreien 3D-Grid liegen (absicherbar per Graph-Test), damit die Minimap verzerrungsfrei rendert.
- **Modulare Spielpakete (`data/modules/`):** Eigenständige Kampagnen und Sandboxes liegen unter `data/modules/<id>/` mit `module.py` (`MODULE_CONFIG`), eigenem `asset_dir`, deklarativem `theme`, gemergten `settings` (`module` → `common` → `chapter`, z. B. `genre`, `dialogue_mode`, `weather`, `show_stability`, `allow_oracle`, `llm_share_quests`, `llm_share_hidden_inventory`, `map_header`, `inventory_combinable_hint`, `inventory_show_weight`, `show_affordances`, `outdoor_dark_at_night`), gemergten `knowledge_notes` (`notizen`-Befehl), `snippets`, `archetypes` und optionalem `common_module` (`None` für isolierte Module wie `test_lab`). `StoryLoader` unterstützt `exclude_npcs` pro Kapitel sowie optionale `.ndsl`-Dateien (`dsl_files`), `dsl` und `narrative_trees_dsl` und darf keinen globalen Common-Layer in fremde Module leaken.
- **Episoden-Verkettung & State-Transfer:** Bei `load_chapter`-Übergängen überträgt `GameState.export_transfer_state()` / `apply_transfer_state()` Inventarobjekte, `knowledge`, `time`, `stability`, `fired_common_event_ids` (ausschließlich IDs aus `common_module`), `persisted_objects` (`persist_across_chapters: True`), `room_states`, `weather`, `trees` (`carry_over: True`), `relationships` (`carry_over: True`), `clocks` (`carry_over: True`), `item_meta` und `recent_logs`. Kapitel-spezifische Wissensflags (z. B. `ep1_quest_started`, `ep2_quest_started`) müssen eindeutig pro Episode benannt sein, damit sie nicht in Folgekapitel leaken; bereits im Zielkapitel definierte Objekte behalten beim Transfer ihre aktuellen Metadaten/Aliase.
- **Prototypen, Snippets & Inline-Templates / DSL (`extends`, `@if`, `.ndsl`):** Wiederkehrende Objekte/Türen/Fenster/NPCs über `extends` + `archetypes` (`template: True`) vererben statt zu kopieren. Zustandsabhängige Texte können `@if ... @elif ... @else ... @endif`, `{expr}`, `<>`-Glue und parametrisierte `snippets` (`@include` / `{snippet:...}`) nutzen; umfangreiche Dialoge/Trees optional über `dialogue_dsl` / `dsl` / `narrative_trees_dsl` / `.ndsl` (`:: dialogue`, `:: tree`, `+`/`*`, `:: macro`, `> ` Effekte). Rein deklarativ – `@py:` / `@python` / `@exec` sind strikt verboten.
- **Episodische Zeit & faire Systemik:** Tagesabschnitte werden über Episoden/Kapitel sowie relative kapitelinterne Minuten (`game.time`), gewichtete `schedule`-Bereiche und `overrides` abgebildet. In Kapiteln mit `clock_start_minutes` (z. B. `1170` = 19:30) zählt `game.time` als **verstrichene Minuten** ab `clock_start_minutes` (`ziel_uhrzeit_minuten - clock_start_minutes`, nicht absolute Minuten seit Mitternacht). Systemische Gefahrenzustände (z. B. schwebende Flüssigkeiten in Zero-G) bieten dem Spieler eine faire Gegenmaßnahme (`fange ... mit ...`), lassen bei Fehlbedienung aber konsequente Verluste zu.

## 3. Quests, Conditions & NPCs

- **Exposition & Spoiler-freie Quests:** Kapitel-Intros und Quest-Stages dürfen keine Geheimnisse, Namen oder Ziele vorwegnehmen, die der Spieler noch nicht erlebt oder erfahren hat. Einstiege nutzen eine vorgeschaltete Expositions-Stage (z. B. `stage 0`) und organische NPC-Briefings.
- **Plausible Event-Trigger, Begleiter & Fluchtwege:**
  - Schleich-, Einbruchs- oder Hinterhalt-Events nicht künstlich im selben Zug wie einen losen Item-Fund auslösen, sondern zeitlich/räumlich entkoppeln und durch subtile Vorab-Hinweise motivieren.
  - Event- und `sound_msg`-Texte dürfen weder unentdeckte Täter-Namen spoilern noch explizite Befehls-Tutorials (*„verstecke dich z. B. unter …“*) enthalten.
  - Begleitende NPCs (`follow`) bei heimlichen Szenen berücksichtigen und reguläre Fluchtwege (`overrides`/`schedule`) statt sichtbarer `teleport_npc`-Sprünge nutzen.
- **Verzweigende Quests & State-Trees:** Nicht-lineare Quests nutzen `transitions`, benannte `outcomes`, `exclusive_with` und Stage-Historie (`visited_stage`). Komplexe Bedingungen in `EventManager` werden über rekursive `all`/`any`-Bäume abgebildet und statisch über `validate_quest_state_graph(config)` in `engine/analysis.py` auf unerreichbare Stages, Endlosschleifen und asymmetrische Exklusivitäten geprüft.
- **Systemische Weltprimitive (`relationships`, `clocks`, `passive_effects`):**
  - Beziehungen zwischen Spieler↔NPC und NPC↔NPC (`trust`, `suspicion`, `attitude`, `tags`, `symmetric`, `carry_over`) über `relationships` statt loser Wissensflags pflegen und via `rel_value` / `modify_rel` sowie `orders`-Schwellen (`min_trust`, `max_suspicion`, `forbid_attitudes`) anbinden.
  - Eskalations- und Fortschrittsuhren über `clocks` (`max`, `initial`, `tick_on_time`/`noise`/`witness`, `on_threshold`, `on_complete`, `clock_state`/`clock_*`) abbilden.
  - Aktive Gegenstands- oder Weltmodifikatoren über `passive_effects` (`trait`/`has_trait`, `noise_multiplier`, `acoustic_boost`, `stability_damage_multiplier`, `provides_light`, `disguise_as`, `scent`, `llm_note`) deklarativ anbinden.
- **Bedingungs-Schema:** Zusammengesetzte Bedingungen müssen zwingend `{"type": "all" | "any" | "complex", "conditions": [...]}` verwenden (kein Kurzformat `{"all": [...]}`); `scale_weight` referenziert das Objekt über `"item"` (bzw. `"id"`).
- **Inspektion & Validator-Gate:** `python -m tools.validator --all` prüft Schema, Quest-/Tree-/Kapitelgraphen, Archetypes, Templates/`snippets` und `.ndsl`-Kompilate. Zur visuellen Analyse von Raumkanälen (`ConnectionSystem`), `narrative_trees`, `quests` und NPC-`schedule`-Timelines steht `python -m tools.world_inspector --module <id>` (inkl. `--export-json`) bereit.
- **Remote-Comms-NPCs (`remote_comms`):** Stationsweite Funk-/KI-Charaktere werden deklarativ über `"remote_comms": True` und `location: LOC_VOID` in `NPCData` abgebildet (keine NPC-ID-Sonderfälle in der Engine).
- **NPC-Befehlssystem (`orders`) & Autonomie (`schedule`/`overrides`):**
  - Deklarative NPC-Befehle (`<npc>, go north!`, `<npc>, follow me.`, `<npc>, bleib hier`, `befiehl <npc> ...`) werden ausschließlich über das optionale `orders`-Dict (`enabled`, `condition`, `allowed`, `remote`, `custom_orders`) auf `NPCData` oder in `states.<state>.behavior` konfiguriert. Standardmäßig verweigern NPCs Befehle.
  - Prioritätskette für eigenständige NPC-Bewegung: `active_order` → `overrides` (`condition` + `target` + `priority`) → `schedule` (`mandatory: True`) → Behavior Tree (reaktive KI → gewichtetes `schedule` mit `rooms`/`stay_minutes` → `waypoints`/`idle`).

## 4. Module Quality Gates & Documentation

- **Kapitel-Testabdeckung:** Jedes neu angelegte Kapitel muss in `test_chapters_validate_and_intro_is_loaded` (`tests/test_engine_core.py`) sowie in `validate_quest_state_graph` aufgenommen und mit einem eigenen deterministischen End-to-End-Testlauf in `tests/test_module_<id>.py` auf Lösbarkeit abgesichert werden. E2E-Tests müssen reguläre Spielerbefehle, Dialogschritte und negative Vorbedingungen prüfen, statt Rätsel über interne Event-/Effekt-Shortcuts zu umgehen.
- **Verkettete Kampagnen- & Modul-Tests:** Zusammenhängende Episodenfolgen (z. B. `ep1 → ep2 → ep3`) durch einen verketteten Integrationstest (`export_transfer_state` / `apply_transfer_state`) absichern. Tests dürfen nach dem Laden eines `common`-Layers nicht implizit annehmen, dass `game.npcs[0]` ein physisch platzierter Raum-NPC ist (immer gezielt per `id` selektieren).
- **Validator-Gate:** `python -m tools.validator --all` (und `--module <id>`) prüft neben Schema, `validate_quest_state_graph` und `{placeholder}`-Referenzen auch den modulweiten Kapitelgraphen (`validate_module_chapter_graph`: gültige `load_chapter`-Ziele, Erreichbarkeit ab `start_chapter` für lineare, optionale und Multi-Ending-Kampagnen sowie kapitelübergreifende `tree_state`-Referenzen auf `carry_over: True`-Vorgängerbäume). Visualisierung über `python -m tools.validator --module <id> --export-chapters`.
- **Authoring-Guide-Pflege (`docs/module_authoring_guide.md`):** Bei jeder Erweiterung oder Änderung von Schema-Feldern (`engine/schema.py`), Conditions, Effects, Objekt-/NPC-Mechaniken oder Modul-Konventionen muss `docs/module_authoring_guide.md` im selben Zug aktualisiert werden.
