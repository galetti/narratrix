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
- **Transaktions- & Effekt-Leak-Schutz im Fakten-Grounding:** `_known_facts_for_npc()` hält nicht nur `"transaction"`- und `"llm_secret"`-Einträge, sondern auch alle Themen mit noch unausgelösten `learn`- oder zustandsändernden Effekten aus dem freien LLM-Wissenskontext fern, damit Geheimnisse nicht ohne Simulations-Fortschritt geleakt werden.
- **Zweistufiger LLM-Topic-Router (`freeform`/`hybrid`):** `DialogueSystem.route_topic_via_llm()` ruft `build_topic_router_prompts()` (strikt Englisch) **lock-frei** über `LLMBridge.call(..., temperature=0.0, max_tokens=32)` auf, liefert ausschließlich freigeschaltete Topic-IDs (ohne `"transaction"` und ohne aktive `always_visible`-Verhörfragen) und löst bei gültigem Match regulär `handle_selection()` inkl. Effekten aus.
- **Genre- & HUD-Entkopplung:** Über `settings` konfigurierbar: `genre`, `show_stability`, `allow_oracle`, `llm_share_quests`, `llm_share_hidden_inventory` (opt-in Sichtbarkeit per `visible_when_carried: True`), `weather`, `ambient_silence_text` und `map_header`. Keine hartcodierten Sci-Fi-Begriffe im generischen LLM-Prompt oder HUD.

## 2. GUI-Architektur, Theming & Cross-Platform

- **Modulares Theming:** Modul- und kapitalspezifische Farbpaletten und UI-Designs werden zentral in `engine/theme.py` gekapselt (Presets wie `lab`, `deep_zero`, `habitat` sowie dynamische Hex/RGB-Werte) und im Renderer angewendet.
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
