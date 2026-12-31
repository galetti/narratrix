---
name: narratrix-llm-and-gui
description: >-
  Use when working on Narratrix 6.0 LLM grounding, dialogue system, LLM bridge,
  Pygame GUI, theming, clipboard handling, worker threads, or headless GUI tests.
---

# Narratrix 6.0 LLM Grounding & GUI Architecture

Apply these rules when modifying `engine/llm_bridge.py`, `engine/systems/llm_grounding.py`, `engine/systems/dialogue_system.py`, `main_gui.py`, `engine/theme.py`, `engine/ui/`, or GUI/LLM tests.

## 1. LLM Grounding & Zentrale Sprachsteuerung

- **Englische System-Prompts:** Interne LLM-Anweisungen und Fakten-Grounding in `engine/systems/llm_grounding.py` werden strikt auf **Englisch** verfasst, um die Instruction-Adherence lokaler Sprachmodelle zu maximieren. Sie gehören **nicht** in `engine/strings.py`.
- **Zentrale Zielsprache:** Die Antwortsprache der NPCs wird zentral über `game.config["language"]` (gespeist aus `data/config.json` -> `game.language`, z. B. `"de"` oder `"en"`) gesteuert und im System-Prompt als Zielsprache injiziert.
- **Guardrails & Fallback:** Dynamische LLM-Dialoge (`LLM_AUTO_REPLY` oder Freitext-Fragen in `DialogueSystem`) durchlaufen `build_prompts()`, `sanitize_reply()` und die Fakten-/Zahlen-Invariante `preserves_core_facts()`. Bei Verbindungsfehlern, Halluzinationen oder verletzten Zahlenfakten greift immer ein deterministischer In-Character-Fallback.
- **Lock-freie LLM-Aufrufe & Chat-Alternierung:**
  - `GameState.lock` (`RLock`) darf niemals über blockierende HTTP-/LLM-Aufrufe (`LLMBridge.call`) gehalten bleiben (sonst blockiert `GameGUI.draw()`/`get_snapshot()`).
  - Handler, die `DialogueSystem.print_dialogue()` auslösen (`talk`, `give`, In-Dialog-`gib`, Disambiguierungs-Re-Dispatch), werden über `ActionDispatcher.LOCK_FREE_HANDLERS` außerhalb von `game.lock` ausgeführt; nach erneutem Lock-Erwerb prüft `DialogueSystem` stets `self.game.dialogue_partner is npc`.
  - Chat-Historien für OpenAI-/Gemma-Templates müssen strikt `user`/`assistant` alternieren, und JSON-`content: null` muss `None` statt `"None"` liefern.
- **Guardrail-sichere KI-Personas:** Für In-Game-Computer-/KI-Charaktere (wie `C.O.R.E.`) `personality` als Bordrechner- oder Telemetrie-Interface beschreiben, damit lokale Modelle keine Meta-Floskeln wie „Als KI ...“ / „As an AI ...“ erzeugen, die vom `sanitize_reply()`-Filter blockiert werden.
- **Remote-Comms-Grounding:** `remote_comms`-NPCs werden in `build_world_context()` auf `game.location` geerdet.
- **Container-Grounding:** `build_world_context()` traversiert offene Container/Oberflächen rekursiv für `room_objs` und ermittelt `player_items` über `CommonHandler.is_held_by_player()`.
- **Transaktions-, Template- & Effekt-Leak-Schutz im Fakten-Grounding:** `_known_facts_for_npc()` hält `"transaction"`, `"llm_secret"` sowie Themen mit noch unausgelösten `learn`- oder zustandsändernden Effekten aus dem freien LLM-Kontext fern und rendert dynamische `@if`/`{expr}`/`snippets`-Prosa vorab über `game.render_text(..., context_npc=npc)`, damit weder Markup noch gesperrte Geheimnisse geleakt werden.
- **Systemisches Grounding (`relationships`, `passive_effects`) & Routing-Telemetrie:** `build_world_context()` speist Beziehungsstatus (`trust`, `suspicion`, `attitude`, `tags`), `passive_effects` (`llm_note`, `scent`, `disguise_as`), Licht/Dunkelheit und Portale (`ConnectionSystem`) in den englischen Prompt ein. `DialogueSystem.last_route_info` (`record_route()`) protokolliert pro Dialogzug den genutzten Pfad (`keyword`, `llm_router`, `menu_index`, `fallback`, `exit`, `give`, `show`, `notes`, `order`) sowie `llm_fallback_used` für `tools.playtest_runner` / `tools.eval_llm_dialogue`.
- **Zweistufiger LLM-Topic-Router (`freeform`/`hybrid`):** `DialogueSystem.route_topic_via_llm()` ruft `build_topic_router_prompts()` (strikt Englisch) **lock-frei** über `LLMBridge.call(..., temperature=0.0, max_tokens=32)` auf, liefert ausschließlich freigeschaltete Topic-IDs (ohne `"transaction"` und ohne aktive `always_visible`-Verhörfragen) und löst bei gültigem Match regulär `handle_selection()` inkl. Effekten aus.
- **Thinking-Model-Schutz (`reasoning_effort`):** `LLMBridge._post_completion()` sendet standardmäßig `"reasoning_effort": "none"` (konfigurierbar über `reasoning_effort` oder `NARRATRIX_LLM_REASONING_EFFORT`), damit Reasoning-Modelle wie `gemma4:12b` das kurze Router-Budget (`max_tokens=32`) nicht in `message.reasoning` verbrauchen und `content: ""` liefern. Bei HTTP 400/422 eines strikten OpenAI-kompatiblen Servers wiederholt die Bridge den Request automatisch einmalig ohne `reasoning_effort` und merkt sich `(url, model)` in `_no_reasoning_param_keys` (zurücksetzbar über `LLMBridge.reset_cooldowns()`).
- **LLM-Bridge- & Prompt-Sicherheit:**
  - `LLMBridge` lässt nur `http`/`https`-URLs zu (`allow_redirects=False`), prüft `api_key_env` gegen eine Allowlist und redigiert Userinfo/Query-Tokens vor dem Logging.
  - `_clip()` in `llm_grounding.py` entfernt `<think>...</think>`, verwaiste `<think>`-Tags und Chat-Control-Tokens (`<start_of_turn>`, `<end_of_turn>`, `<|...|>`).
  - `concealed_name`-Overrides werden über `AISystem.get_display_name()` auch in `llm_grounding.py` und `RelationshipManager` maskiert; dunkle Räume unterdrücken visuelle `Disguised as:`-Traits (`include_visual=not room_dark`).
  - Bei `game.hidden_in` bleiben `player_items` und `passive_effects` auch bei `remote_comms`-Kontakten verborgen; `remote_comms`-NPCs werden aus `local_npcs` ausgeschlossen.
  - `preserves_core_facts()` erfasst Bindestrich-Bereiche (`10-12`) und Codes (`4-B`, `A-12B`) und weist erfundene Zusatz-Zahlen/Codes außerhalb von `core_text`/`allowed_context` ab; `_validate_llm_reply()` und `DialogueSystem.print_dialogue()` sichern Post-LLM-Mutationen über `_session_seq`, `dialogue_active`, `dialogue_partner is npc` und `not game_over` unter `game.lock` ab.
  - `route_topic_via_llm()` entfernt `<think>` in `_parse_routed_topic()` und nutzt bei mehreren Providern einen `response_filter`.
- **Genre- & HUD-Entkopplung:** Über `settings` konfigurierbar: `genre`, `show_stability`, `allow_oracle`, `llm_share_quests`, `llm_share_hidden_inventory` (opt-in Sichtbarkeit per `visible_when_carried: True`), `weather`, `ambient_silence_text`, `map_header`, `inventory_combinable_hint`, `inventory_show_weight` und `show_affordances`. Keine hartcodierten Sci-Fi-Begriffe im generischen LLM-Prompt oder HUD.

## 2. GUI-Architektur, Web-Bridge, Theming & Cross-Platform

- **Modulares Theming & Web-Palette:** Modul- und kapitalspezifische Farbpaletten und UI-Designs werden zentral als pure Daten in `engine/theme.py` (`resolve_theme()`, `theme_to_web_palette()`, Presets wie `lab`, `deep_zero`, `habitat` sowie dynamische Hex/RGB-Werte) gepflegt und sowohl in `main_gui.py` als auch in der Web-Bridge verwendet.
- **Tabellarisches Inventar & Klick-Affordanzen:** `InventoryHandler.inventory()` liefert strukturierte `GameSnapshot["inventory_table"]`-Daten (in Pygame Classic/Cinematic, Web-UI und Terminal-Log sauber ausgerichtet). `GameSnapshot["affordances"]` (`F3`-Toggle / `settings.show_affordances`) erzeugt klickbare Chips/Hotspots für Ausgänge, Objekte, Türen, NPCs und Dialogoptionen – Linksklick sendet stets reguläre deutsche Parser-Befehle (`ActionDispatcher`), Rechtsklick fügt ins Eingabefeld ein.
- **Headless-JSON-/WebSocket-Bridge & Web-Frontend:** `engine/bridge.py` (`NarratrixSession`, `SessionManager`) und der 100 % Stdlib-HTTP-/RFC-6455-Server `tools/web_bridge.py` (`python main_gui.py --web`) treiben das Offline-Web-Frontend (`tools/web_static/`: Classic/Cinematic, SVG-Minimap, Raumbild/Porträt-Compositing, Kontrast-/Sepia-Modi) ohne neue Pip-Abhängigkeiten.
- **Web-Bridge-Sicherheit & Nebenläufigkeit:** `tools/web_bridge.py` prüft `Origin` (CSWSH-Schutz) auf WebSocket-Upgrades und mutierenden `POST`/`DELETE`-Routen, validiert `chapter`/`module` gegen `StoryLoader.discover_modules()` (kein beliebiger Python-Import), nutzt fragmentierungs- und `timeout`-sicheres WS-Framing sowie eine begrenzte `queue.Queue(maxsize=32)` + einzelnen Worker pro Verbindung; `NarratrixSession._broadcast()` läuft immer außerhalb von `_cmd_lock`.
- **Adaptive Ambiance & Sensorik:** Das obere Ambiance-Deck passt seine Höhe dynamisch an (keine starren Platzhalter bei fehlenden Grafiken) und bündelt relevante sensorische Raum- und Statusinformationen (Akustik-Radar `🔊 AKUSTIK`, Exits, NPC-Präsenz, Quest-Ziele).
- **Sensor-HUD & Log-Synchronität:** Anwesende NPCs (`present_npcs`) müssen in Echtzeit synchron an das HUD und Log übermittelt werden.
- **Robuste Zwischenablage:** Textkopieren aus der GUI nutzt:
  - Unter Linux `wl-copy`/`xclip`/`xsel` zwingend mit `stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL` (niemals `capture_output=True`, da geforkte Clipboard-Daemons sonst in den Timeout laufen; kein flüchtiges `tkinter` `root.destroy()` als X11-Erfolg werten).
  - Unter Windows `clip` mit `utf-16`-Bytes (Umlaut- & Unicode-Schutz).
- **Thread-sichere GUI-Worker:** Hintergrund-Threads (Befehls-Worker, Ollama-Probes) müssen mit `(session_id, request_id)`-Tokens gegen Kapitelwechsel und Menü-Abbruch abgesichert werden.
- **Charakterbilder mit transparentem Hintergrund:** NPC-Porträts immer als PNG mit transparentem Hintergrund (Alpha-Kanal / freigestellt) erstellen, damit sie beim Dialog-Compositing sauber über Raumbildern liegen.
- **Immersive Standard-Konfiguration:** Debug- und Spoiler-Anzeigen (`show_knowledge_notifications`, `show_quest_hud`) werden über `data/config.json` (`system`) gesteuert und bleiben standardmäßig deaktiviert (`false`).
- **Pixel-Clipping im Header:** Textspalten und Buttons neben dynamischen Panels (Minimap, Raumbild) strikt per `set_clip` und pixelgenauer Kürzung auf `text_right_limit` begrenzen, um Überlappungen zu verhindern.
- **Split-Pane-Hit-Testing & Panel-Verankerung (Cinematic Mode):** Maus-Hit-Tests für Log-Zeilen (`_get_row_index_at_y`) müssen sowohl X als auch Y gegen `self._log_pane_rect` prüfen, damit Klicks in die Medienspalte keine Log-Auswahl auslösen. Eingabezeilen-Overlays (z. B. Lade-Spinner) orientieren sich an `self._last_input_rect` statt starr an der Gesamtbreite `w`.
- **Pixel-Art-Skalierung:** Raum- und Porträt-Grafiken in `main_gui.py` per Nearest-Neighbor (`pygame.transform.scale`) statt `pygame.transform.smoothscale` skalieren, um den Pixel-Art-Stil scharf zu halten.
- **Auto-`.venv`-Bootstrap-Reihenfolge:** Der `if __name__ == "__main__":`-Aufruf von `launch.ensure_venv_and_reexec()` in `main_gui.py` muss zwingend **vor** `import pygame` stehen, damit der Start mit Basis-Python ohne vorab aktivierte Conda-Umgebung funktioniert und `from main_gui import ...` in Tests seiteneffektfrei bleibt.

## 3. Headless-GUI-Tests

- GUI-Komponenten, Renderer und Interaktionsmechaniken (z. B. Textselektion) müssen in Unittests headless mittels isoliertem `patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"})` und sauberem `pygame.quit()`-Teardown testbar sein.
- GUI-Tests müssen `copy_to_clipboard` mocken (kein Überschreiben der Host-Zwischenablage) und laufende Worker-Queues (`result_queue`) abwarten.
