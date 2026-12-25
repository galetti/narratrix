---
name: narratrix-engine-mechanics
description: >-
  Use when modifying Narratrix 6.0 core engine, parsers, resolver, handlers,
  physics/Zero-G, scales, breakage, acoustics, AI, events, or save/load persistence.
---

# Narratrix 6.0 Engine Mechanics & Invariants

Apply these invariants whenever changing files under `engine/` or writing engine/system tests.

## 1. Architecture & Generalization

- **Generalisierung statt Ad-hoc-Mechaniken:** Rätselmechaniken und Objektzustände niemals als engstirnige Spezial-Flags (wie `spring_loaded` oder `OPEN_SPRING_LOADED`) in die Core-Engine aufnehmen. Spezifisches Verhalten wird strikt deklarativ über generische Datenattribute (z. B. `locked_msg` auf `ObjectData` für individuelle Verriegelungstexte) oder über das Event-System abgebildet.
- **String-Zentralisierung (Lokalisierung):** Alle spielerseitigen System- und Feedback-Texte innerhalb von `engine/` müssen zentral in `engine/strings.py` (`Texts`, inkl. `Texts.direction_name` und `Texts.direction_from`) gepflegt werden – keine hartcodierten deutschen UI-/Ausgabestrings in Handlern oder Systemmodulen.
- **Zweiseitige Verbindungstüren (Two-Way Doors):** Türen mit `linked_exit`, die zwei Räume verbinden, müssen aus beiden Räumen symmetrisch erreichbar, auflösbar (`Resolver`), bewegungsrelevant (`MovementHandler`), schallrelevant (`AcousticsSystem`/`Listen`) und pfadfindungsfähig (`Pathfinder`) sein – selbst wenn die Entität physisch nur im Ursprungsraum definiert ist. Defekte Türen (`STATE_BROKEN`) werden in `MovementHandler` und in der Minimap-Sichtlinie konsistent behandelt.
- **Remote-Comms-NPCs (`remote_comms`):** Keine NPC-ID-Sonderfälle in der Engine; deklarativ über `"remote_comms": True` und `location: LOC_VOID` in `NPCData`. Sie bleiben über `Resolver.find_mentioned_npc` und `DialogueHandler.talk` global ansprechbar, erscheinen nicht in physischen Raumlisten (`present_npcs`) und werden in `build_world_context()` auf `game.location` geerdet.
- **Öffenbare & lesbare Items (`openable`, `read_text`) & Action-Hooks:** Nicht-Container-Objekte (z. B. Briefe) werden über `"openable": True`, `"is_open": False`, optional `"open_desc"` und `"read_text"` abgebildet. `ExplorationHandler.read` prüft bei gesetztem `read_text`, ob ein `openable`/Container-Objekt geöffnet ist (`READ_CLOSED`), und fällt ohne `read_text` sauber auf `look` zurück. Optionale deklarative Hooks `on_examine`, `on_read`, `on_open` und `on_play` führen Effekte direkt bei der jeweiligen Spieleraktion aus.
- **Dynamische Beschreibungen, Bilder & Wetter:** `desc_variants`, `desc_addons`, `img_variants` sowie `room_state`/`update_room`/`set_room_state` steuern kontextabhängige Raum- und Objektdarstellung (`hide_container_tag` blendet `[OFFEN]`/`[VERSCHLOSSEN]` in `{placeholder}`-Texten aus). Globaler Zustand `game.weather` (`weather`-Condition, `set_weather`-Effekt) wendet bei `"storm"`/`"cyclone"` eine `0.5×`-Outdoor-Dämpfung in `AcousticsSystem` an.
- **Beobachtungs- & Besitzschutz (`owner`/`private`):** `CommonHandler.check_observed_action()` vererbt `owner`/`private`/`restricted_actions` (Standard: `{"take", "open", "break"}`, erlaubt auch `"use"`) über Objekt → Eltern-Behälter → Raum (`private: False`, Inventar und normale `linked_exit`-Türen sind ausgenommen; `allow_when_observed_if` erlaubt Ausnahmen). Tote/handlungsunfähige NPCs (`alive: False`/`incapacitated: True`) und `remote_comms`-NPCs zählen nicht als Zeugen. Bei anwesendem Besitzer greifen vorrangig `caught_stealing`/`caught_snooping`-Reaktionen (`DialogueSystem.get_special_reaction`), sonst `owner_caught_msg`/`on_owner_caught`; bei anderen Zeugen `witness_block_msg`/`on_witness_caught`.

## 2. Containers, Physics, Scales & Zero-G

- **Behälter-Physik & Rekursive Erreichbarkeit:**
  - Gewichts- und Waagenberechnungen müssen stets verschachtelte Behälterinhalte über `CommonHandler.get_contained_weight()` bzw. `CommonHandler.get_total_weight()` einbeziehen.
  - Beim Ablegen in Behälter (`put`) gelten Selbst-Einfüge-Schutz, Oberflächen-Restriktionen (keine losen Items auf Flüssigkeiten) sowie `max_weight`/`capacity`. `put` akzeptiert nur `{TYPE_CONTAINER, TYPE_SURFACE}` (keine `TYPE_FIXTURE` oder `linked_exit`-Türen).
  - Die Erreichbarkeit (`engine/access.py`) prüft rekursiv die gesamte Eltern-Behälterkette (`_root_entity_and_location`).
- **Waagen, Schwerkraft & Zero-G:**
  - `scale_weight` unterstützt `item`/`id`/`target`/`container`, Operatoren (`==`, `>=`, `<=`, `>`, `<`) und `tolerance`, misst `Masse * Raum-Schwerkraft` und blockiert bei `broken`/`sabotaged` oder Schwerelosigkeit (`gravity <= 1e-6`).
  - `wiege`/`weigh` dient ausschließlich der qualitativen Hand-Einschätzung (`weight_hint`) bzw. dem Vergleich zweier Objekte (`wiege A gegen B`).
  - Bei `gravity <= 1e-6` sind alle nicht-blockierten Ebenen im Raum direkt erreichbar (`hoch`/`runter` schwebt), `drop` lässt schweben, und Flüssigkeiten entweichen aus offenen Behältern (`floating: True`), können über `fange <liquid> mit <container>` gerettet werden und gehen bei Rückkehr der Schwerkraft verloren (`LOC_VOID`).

## 3. Breakage, Acoustics, Events & AI

- **Zerstörung & `STATE_BROKEN`-Invarianten:**
  - Generisches `break_` schützt NPCs, `linked_exit`-Türen und Selbst-Ziele (`damage=0`, `toughness=float("inf")`; deklarative `break`-Rezepte laufen vorab).
  - `break_` löst `an`/`gegen`/`in` über `FILTER_RECURSIVE` auf, entriegelt/öffnet zerstörte Container (feste Inhalte in den Raum, Flüssigkeiten versickern bzw. schweben in Zero-G), spawnt `break_drops` aus `LOC_VOID`, meldet `break_noise` an `AISystem.notify_noise()` und lässt `fragile`-Werkzeuge bei zu harten Zielen selbst zerspringen.
  - `_mark_broken()` sichert `_orig_desc`, damit `fix` die Originalbeschreibung wiederherstellt; `STATE_BROKEN` sperrt Werkzeuge (Reparatur, `reach`, `acoustic_boost`), `climbable`-Objekte und Waagen.
- **Akustik:** `AcousticsSystem.get_audibility_through_neighbor()` erzwingt `transmission > 0.01` zwingend *vor* `tool_bonus` entlang eingehender Kanten (`neighbor -> listener`).
- **Events & NarrativeTrees:** `EventManager` erzwingt Zyklus-/Tiefen-Schutz (`_active_events`, `MAX_TRIGGER_DEPTH`) sowie Short-Circuit bei `game_over`/`pending_chapter_load`. `NarrativeTreeManager.update()` darf ein `tree_jump` aus Branch-`effects` auf denselben Baum nicht mit `matched_branch["to"]` überschreiben.
- **Episoden-Event-Isolation & Persistenz-Transfer:** `StoryLoader` erfasst `common_event_ids` aus `common_module`; `GameState.export_transfer_state()` und `apply_transfer_state()` übertragen `fired_common_event_ids`, Inventar, `knowledge`, `time` (Reset bei `clock_start_minutes` inkl. `entered_at`-Anpassung auf `trees`), `stability`, `persisted_objects` (`persist_across_chapters: True`), `room_states` sowie `weather` (falls im Zielkapitel nicht explizit überschrieben).
- **Wissenslöschung & Gestuftes Warten:** `forget` entfernt Fakten aus `game.knowledge`. `MechanicsHandler._step_wait()` führt `warte <N>` und `warte bis HH:MM` minutenweise aus und bricht bei neuen `event`/`alarm`-Logs oder neu eintretenden NPCs sofort ab (während `GameState.tick(N)` für bestehende KI-Tests einpassig bleibt).
- **Schema- ↔ Laufzeit-Parität:** Aliase (`event_triggered.event`, `quest_state.id`, `inventory.value`, `object_state`-NPC-Fallback, `learn.value`, `message.text`) in `engine/schema.py`, `event_manager.py`, `effect_processor.py` und `analysis.py` synchron halten. `walk_content()` übergibt `room_ids` an `_validate_effect()` und setzt `has_context_npc=False` für `narrative_trees`; `narrative_trees` validiert `origin_id`/`quest_start`/`quest_complete`/`quest_update` (inkl. `stage`) auf `on_enter` und `branches`, und `validate_game_config()` weist mehrstufige Behälter-Zyklen ab.
- **Versteckte Spieler (`hidden_in`):** `AISystem` (`_cond_player_visible`, gleiches Zimmer in `_cond_player_near`) und nicht-remote `OrderHandler.handle()` respektieren `game.hidden_in`.
- **Dialog-Transaktionen & Events:** Nach erfolgreicher `transaction`-Ausführung in `DialogueSystem.handle_selection()` stets `game.events.update()` ausführen – auch wenn das Dialog-Entry keine eigenen `effect`/`effects` besitzt.
- **NPC-Befehle & Autonomie in der Engine:** Keine hartcodierten NPC-IDs in `engine/`. Laufende `active_order`-Zustände (`move`, `goto`, `follow`, `stay`) werden in `AISystem.process_all_npcs()` verarbeitet, im Savegame persistiert und automatisch beendet, sobald `OrderHandler.is_npc_obedient()` nicht mehr erfüllt ist (z. B. nach Quest-Abschluss). Besitzt der aktive Gesprächspartner `orders.enabled`, delegiert `DialogueHandler.step()` nicht gematchte direkte Befehle (`_FOLLOW_VERBS | _STAY_VERBS | _DISMISS_VERBS` am Satz-/Befehlsanfang nach optionalem NPC-Namen/Füllwort; keine Fragen oder Konversationsfloskeln) an `OrderHandler.handle()`. Prioritätskette: `active_order` → `overrides` → `schedule` (`mandatory: True`, unterstützt `start_time`/`end_time` sowie `"from"`/`"to"` im `"HH:MM"`-Format) → Behavior Tree. Optionale `concealed_name`-Strings auf aktiven `NPCOverrideData`-Einträgen maskieren den NPC-Namen über `AISystem.get_display_name()` in Bewegungs-Broadcasts, Raumanwesenheit (`format_visible_npcs`, GUI-Snapshot inkl. ausgeblendetem Porträt) und im eingeschränkten `look` aus Verstecken. NPCs mit `can_open_doors: True` öffnen unverschlossene Türen automatisch bei der Bewegung; `alive: False` und `incapacitated: True` stoppen KI-Bewegung und blockieren `talk`/`give`/`order`.

## 4. Persistence, Parsers & Resolver

- **Atomare Persistenz:**
  - `GameState.deserialize_state()` validiert und stagt lokal mit Rollback von `quests.states` bei Fehlern, leert `logs`/`_conversation_history` und setzt fehlende Events auf `triggered=False` zurück.
  - `SystemHandler.save()` schreibt atomar via Temp-Datei + `os.replace()` und blockiert reservierte Windows-Gerätenamen (`CON`, `NUL`, `PRN`, `AUX`, `COM1–9`, `LPT1–9`).
- **Parser & Befehlsauflösung:**
  - Alle Himmelsrichtungs-Kürzel (`n`, `s`, `w`, `o`, `u`, `d`) sowie Bindestrich-Kommandos müssen sowohl im `SpacyParser` als auch im `RuleBasedParser` fehlerfrei verarbeitet werden.
  - Adressierte NPC-Befehle müssen in beiden Parsern über `OrderHandler.extract_addressed_order()` **vor** Satzzeichenbereinigung und Spacy-Verb-Extraktion abgefangen werden.
  - **Resolver-Invariante:** Zielauflösungen mit `FILTER_ROOM` und `FILTER_RECURSIVE` müssen stets sowohl Raumobjekte als auch anwesende NPCs (`game.npcs`) erfassen.
  - **Ressourcen-Ambiguität & Dialog-`give`/`show`:** Trägt der Spieler mehrere Stapel mit derselben nicht-leeren `resource_id` im Inventar, lösen `CraftingSystem` und `InventoryHandler.give()` eine `AmbiguityError` über die gemeinsame `resource_id` automatisch auf. `DialogueHandler.step()` routet `give`/`show` sowie aktive `game.disambiguation`-Antworten stets über `ActionDispatcher.dispatch()`; `_handle_disambiguation()` strippt wiederholte führende Verb-Präfixe und gleicht akzent-unempfindlich über `Resolver.normalize_term()` (inkl. `ô -> o`) ab. `InventoryHandler._split_item_and_npc_args()` trennt Trennwörter (`an`/`to`/`dem`/`der`) von hinten anhand tatsächlich passender NPCs, sodass Item-Namen wie *„Brief an Jérôme“* oder *„Briefe der 'Lady in Black'“* nicht zerrissen werden.
  - Kletter-Befehle müssen gängige Präpositionen (`auf`, `in`, `runter`, `hoch`) tolerant behandeln.
  - **Physische Verb-Semantik:** Verben bilden direkte Spieleraktionen ab, statt mehrstufige Geräte-Interaktionen magisch abzukürzen (z. B. `wiege` vs. `lege <item> auf <waage>`; unpassende Kombinationen geben einen freundlichen Befehlshinweis).

## 5. Engine Testing Conventions

- **Tick-sichere Log-Assertions:** Nach Handlern, die `game.tick()` auslösen, nicht blind `game.logs[-1]["text"]` prüfen (NPC-/Akustik-Ticks hängen weitere Logs an), sondern das seit vor dem Aufruf erfasste Slice `[e["text"] for e in game.logs[start:]]`.
- **Negative Schema-Tests:** `validate_game_config` und `ConfigurationError` aus `engine.schema` importieren.
- **Authoring-Guide-Pflege:** Schema- oder Mechanik-Erweiterungen im selben Zug in `docs/module_authoring_guide.md` dokumentieren.
