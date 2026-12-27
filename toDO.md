# Narratrix – Offene Aufgaben (toDO)

## Aktuell offen

*(Derzeit keine offenen Code- oder Content-Aufgaben.)*

## Vorgemerkt (Hardware- / Zielmodell-abhängig)

- [ ] **Live-LLM-Benchmark auf 12B-Zielmodell (`gemma4:12b` o. ä.):** Sobald Ziel-Hardware verfügbar ist, `python -m tools.eval_llm_dialogue --suite all` sowie einen `--auto-player`-Lauf (`tools.playtest_runner`) auf dem 12B-Modell ausführen und erst auf Basis dieser Ergebnisse ggf. `intent`-Texte nachschärfen.

---

## Abgeschlossene Meilensteine (vollständige Details in der Git-Historie)

- **Maupiti Island (EP1–EP3) & Modern-Indie-Pixel-Art:** Alle 36 Art-Assets (27 Raumbilder, 9 freigestellte NPC-Porträts), Episoden `ep1_disappearance`, `ep1b_bamboo_heist`, `ep2_night` und `ep3_finale`, Privaträume/`orders`, Licht/Dunkelheit, Multi-Channel-`ConnectionSystem` (Fenster/Kabinentüren/Bullauge), `concealed_name`-Overrides, Bestechungs-Relationen, `island_suspicion`-Clock und vollständige QS-Abnahme abgeschlossen.
- **Engine-Evolution Abschnitt 1 (Systemische Narrative & Weltmodell):** First-Class-Beziehungsmodell (`relationships`), Plot-Clocks (`clocks`), deklarative Prototypen & Presets (`extends`/`archetypes`) und passive Traits & Statuseffekte (`passive_effects`) inkl. LLM-Grounding-Integration abgeschlossen.
- **Engine-Evolution Abschnitt 2 (Authoring-DX & Tooling):** Deklarative Inline-Textlogik & Snippets (`engine/text_template.py`, ohne `@py:`), optionale Dialog- & Tree-Teil-DSL (`engine/narrative_dsl.py`, `.ndsl`) und Live-Welt- & Graph-Inspektor (`tools/world_inspector.py` + `tools/inspector_static/`) abgeschlossen.
- **Engine-Evolution Abschnitt 3 (UI-Komfort & Frontend-Entkopplung):** Tabellarische Inventar-Ansicht (`inventory_table`), klickbare Parser-Affordanzen (`F3`), Headless-JSON-/WebSocket-Bridge (`engine/bridge.py`, `tools/web_bridge.py`, `main_gui.py --web`) und Offline-Web-Frontend (`tools/web_static/`) abgeschlossen.
- **LLM-Ready Playtest & Dialog-Evaluation:** Blinder Headless-Playtest-Runner + `--auto-player` (`tools/playtest_runner.py`), Standalone-Benchmark (`tools/eval_llm_dialogue.py`) sowie aktualisierte Skills/`AGENTS.md` abgeschlossen.
