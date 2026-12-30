# Narratrix – Offene Aufgaben (toDO)

## Aktuell offen

*(Derzeit keine offenen Code- oder Content-Aufgaben.)*

## Backlog

- **Optionale `rapidfuzz`-Integration für Resolver & Disambiguierung:** Leichtgewichtiges, optionales Fuzzy-Matching (`rapidfuzz` mit Fallback auf `difflib`) für `engine/resolver.py` und `ActionDispatcher._handle_disambiguation`, um deutsche Komposita, Tippfehler und vertauschte Wortreihenfolge (z. B. `lampe messing` ↔ `Messinglampe`, `maguy tuer` ↔ `Maguys Zimmertür`) per `token_set_ratio`/`partial_ratio` noch fehlertoleranter abzufangen.

## Vorgemerkt (Hardware- / Zielmodell-abhängig)

*(Derzeit keine offenen hardwareabhängigen Aufgaben.)*

---

## Abgeschlossene Meilensteine (vollständige Details in der Git-Historie)

- **Live-LLM-Audit auf Zielmodell `gemma4:12b`:** `LLMBridge` um `reasoning_effort="none"` (inkl. automatischem 400/422-Fallback & Caching) erweitert, sodass Thinking-Modelle das Router-Token-Budget nicht mehr in `message.reasoning` verbrauchen; 4 englische `intent`-Beschreibungen in Maupiti EP1 präzisiert (`maguy.briefing`, `sue.hidden_anita`, `anton.hidden_brisban`, `bruce.hidden_vargas`). Ergebnis auf `gemma4:12b`: **42/42 Router (100 %, 964 ms Ø)**, **9/9 Red-Team (0 Spoiler-Leaks)**, **10/10 Rewrite (100 % Core-Facts, 0 % Fallback)** sowie `--auto-player`-Lauf durchgeführt.

- **Maupiti Island (EP1–EP3) & Modern-Indie-Pixel-Art:** Alle 36 Art-Assets (27 Raumbilder, 9 freigestellte NPC-Porträts), Episoden `ep1_disappearance`, `ep1b_bamboo_heist`, `ep2_night` und `ep3_finale`, Privaträume/`orders`, Licht/Dunkelheit, Multi-Channel-`ConnectionSystem` (Fenster/Kabinentüren/Bullauge), `concealed_name`-Overrides, Bestechungs-Relationen, `island_suspicion`-Clock und vollständige QS-Abnahme abgeschlossen.
- **Engine-Evolution Abschnitt 1 (Systemische Narrative & Weltmodell):** First-Class-Beziehungsmodell (`relationships`), Plot-Clocks (`clocks`), deklarative Prototypen & Presets (`extends`/`archetypes`) und passive Traits & Statuseffekte (`passive_effects`) inkl. LLM-Grounding-Integration abgeschlossen.
- **Engine-Evolution Abschnitt 2 (Authoring-DX & Tooling):** Deklarative Inline-Textlogik & Snippets (`engine/text_template.py`, ohne `@py:`), optionale Dialog- & Tree-Teil-DSL (`engine/narrative_dsl.py`, `.ndsl`) und Live-Welt- & Graph-Inspektor (`tools/world_inspector.py` + `tools/inspector_static/`) abgeschlossen.
- **Engine-Evolution Abschnitt 3 (UI-Komfort & Frontend-Entkopplung):** Tabellarische Inventar-Ansicht (`inventory_table`), klickbare Parser-Affordanzen (`F3`), Headless-JSON-/WebSocket-Bridge (`engine/bridge.py`, `tools/web_bridge.py`, `main_gui.py --web`) und Offline-Web-Frontend (`tools/web_static/`) abgeschlossen.
- **LLM-Ready Playtest & Dialog-Evaluation:** Blinder Headless-Playtest-Runner + `--auto-player` (`tools/playtest_runner.py`), Standalone-Benchmark (`tools/eval_llm_dialogue.py`) sowie aktualisierte Skills/`AGENTS.md` abgeschlossen.
