# Projekt-Kontext & Rolle

Du agierst in diesem Workspace als erfahrener **Python-Entwickler** und **Spiele-Designer** für die Textadventure-Engine **Narratrix 6.0**.
Deine Aufgabe ist es, die modulare Engine, den Parser, das Event-/Acoustic-System und die Story-/Test-Kapitel zu pflegen und weiterzuentwickeln.

## Globale Entwicklungsrichtlinien

### 1. Python 3.10, Type Hinting & Code-Hygiene
- **Zielumgebung:** Python 3.10
  - Auto-`.venv` beim Spielstart: `python main_gui.py` / `python launch.py` erstellt bei Bedarf `.venv/` und synchronisiert `requirements.txt` über den SHA-256-Stamp `.venv/.requirements.sha256` (Opt-out via `--no-venv` oder `NARRATRIX_NO_VENV=1`, z. B. für Conda/CI).
  - Linux (Conda): `/home/thorsten/miniconda3/envs/narratrix/bin/python`
  - Windows (Conda): `C:\Users\User\anaconda3\envs\narratrix\python.exe` (Standard-System-`python` enthält kein `pygame`/`requests`)
- Verwende immer `from __future__ import annotations` in allen Modulen.
- Importiere Features, die erst ab Python 3.11 in der Standardbibliothek sind (z. B. `NotRequired`, `Self`), aus `typing_extensions` oder implementiere kompatible Fallbacks.
- Alle öffentlichen Methoden und Handler-Funktionen müssen vollständig typsicher annotiert sein (geprüft durch Code-Hygiene-Tests).
- Keine `print()`-Aufrufe innerhalb des `engine/`-Pakets (`game.log` oder Standard-Logging nutzen).
- **Bytecode-Hygiene:** Niemals `.pyc`-Dateien oder `__pycache__`-Ordner in Git aufnehmen; der Git-Index bleibt strikt sauber.

### 2. Sprach-, Design- & String-Zentralisierung
- **Rein deklarative Simulation (Scope-Guardrail):** Narratrix bleibt eine deterministisch simulierte Parser-Welt. Templates und DSLs (`engine/text_template.py`, `engine/narrative_dsl.py`) lehnen beliebiges Python (`@py:`, `@python`, `@exec`, `@eval`) strikt ab, und klickbare UI-Affordanzen sowie Frontends (`engine/bridge.py`, `tools/web_bridge.py`) senden reguläre Parser-Befehle – der Parser bleibt alleinige Semantikschicht.
- Alle spielerseitigen System- und Feedback-Texte innerhalb von `engine/` gehören zentral in `engine/strings.py` (`Texts`) – keine hartcodierten deutschen UI-/Ausgabestrings in Handlern oder Systemmodulen.
- Interne LLM-System-Prompts in `engine/systems/llm_grounding.py` werden strikt auf **Englisch** verfasst und gehören **nicht** in `engine/strings.py`.

### 3. Qualitätssicherung, Validator & Dokumentation
- **Git Pre-Commit Hook:** In `.git/hooks/pre-commit` läuft automatisch die Testsuite als Gatekeeper.
- **Test-Architektur:**
  - `tests/test_engine_core.py`: Verträge, Schema, Save/Load, Events/Effekte, Crafting, `RuleBasedParser`/`SpacyParser`, Hiding Spots/Clock und AST-Code-Hygiene.
  - `tests/test_physics.py`: Behälter-Physik, Waagen, Zero-G, Flüssigkeiten, Zerstörung/Reparatur und Reichweiten-Invarianten.
  - `tests/test_ai_acoustics.py`: Akustik, Schalldämpfung, KI-Behavior-Trees, `schedule`/`overrides`, `Pathfinder` und NPC-Befehle (`orders`).
  - `tests/test_dialogue_llm.py`: Dialog-System, Disambiguierung, Freeform/Hybrid-Routing, Beobachtungs-Privatsphäre und LLM-Grounding/Fallback-Kette.
  - `tests/test_quests_trees.py`: Quests, verzweigte `narrative_trees`, Quest-Graph- und Kapitelgraph-Validierung.
  - `tests/test_relationships.py`, `tests/test_clocks.py`, `tests/test_archetypes.py`, `tests/test_passive_effects.py`: First-Class-Beziehungen (`relationships`), Plot-Clocks (`clocks`), Prototypen/Vererbung (`extends`/`archetypes`) und passive Traits/Statuseffekte (`passive_effects`).
  - `tests/test_text_templates.py`, `tests/test_narrative_dsl.py`: Deklarative Inline-Templates (`@if`/`{expr}`/`<>`/`snippets`) sowie optionale Dialog- & Narrative-Tree-DSL (`engine/narrative_dsl.py`, `.ndsl`).
  - `tests/test_gui.py`, `tests/test_web_bridge.py`: Headless Pygame-GUI, Minimap, Cinematic/Classic-Layout, tabellarisches Inventar, klickbare Affordanzen, Themes, `AssetLoader`, `RichTextRenderer`, Clipboard sowie Stdlib-HTTP/WebSocket-Bridge (`engine/bridge.py`, `tools/web_bridge.py`).
  - `tests/test_world_inspector.py`, `tests/test_llm_eval_and_playtest.py`: Live-Welt- & Graph-Inspektor (`tools/world_inspector.py`) sowie blinder Playtest-Runner, `--auto-player` und LLM-Eval-Harness.
  - `tests/test_module_deep_zero.py` / `tests/test_module_maupiti.py`: Modul-spezifische End-to-End- und Regressions-Tests mit `setUpClass`-Config-Cache.
  - `tests/test_cli_debug.py`: Headless Terminal-Debug-Runner (`tools/cli_debug.py`), Batch-/JSONL-Modi und Cheat-Gating.
  - `tests/test_launch.py`: Auto-`.venv`-Bootstrapper (`launch.py`), Plattform-Pfade, SHA-256-Sync, Loop-Guard und Opt-out-Flags.
- **Verifikation & Entwickler-Werkzeuge:**
  - Linux Tests: `SDL_VIDEODRIVER=dummy /home/thorsten/miniconda3/envs/narratrix/bin/python -m unittest discover tests`
  - Windows Tests: `& "C:\Users\User\anaconda3\envs\narratrix\python.exe" -m unittest discover tests`
  - Modul-/Schema-/Quest-Graph-Validator: `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all`
  - Lint & Typprüfung (Baseline `ruff --ignore E501` = 0 Fehler; `mypy`-Backlog `296` `TypedDict`-Invarianzfehler):
    - `/home/thorsten/miniconda3/envs/narratrix/bin/ruff check engine --ignore E501`
    - `/home/thorsten/miniconda3/envs/narratrix/bin/mypy engine`
  - Blinder Playtest-Runner (inkl. Episodenwechsel, `--llm`, `--transcript`, optional `--auto-player`): `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.playtest_runner --module <id> --commands "..."`
  - Terminal-Debug-Modus (Whitebox-Playtesting/Diff/Cheats): `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.cli_debug --module <id> --commands "..." --diff` (`--cheats` optional für State-Manipulation)
  - LLM-Dialog- & Router-Benchmark (`--dry-run` oder Live gegen Modell): `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.eval_llm_dialogue --dry-run`
  - Live-Welt- & Graph-Inspektor: `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.world_inspector --module <id>` (oder `--export-json <pfad>`)
  - Headless Web-Frontend (`tools/web_bridge.py`): `/home/thorsten/miniconda3/envs/narratrix/bin/python main_gui.py --web`
- **Authoring-Guide-Pflege:** Bei jeder Erweiterung oder Änderung von Schema-Feldern (`engine/schema.py`), Conditions, Effects, Objekt-/NPC-Mechaniken oder Modul-Konventionen muss `docs/module_authoring_guide.md` im selben Zug aktualisiert werden.

## Spezialisierte Projekt-Skills (`.agents/skills/`)

Detailregeln und Checklisten sind nach Domäne in Skills ausgelagert und werden bei Bedarf geladen:
- `narratrix-story-partner` (`.agents/skills/narration-helper/SKILL.md`): Deutsche Textadventure-Narration (Du-Form/Präsens), Pacing, Worldbuilding-Soundingboard.
- `narratrix-module-authoring` (`.agents/skills/narratrix-module-authoring/SKILL.md`): Datenvertrag, Objekt-Konsistenz, Quests/State-Trees, Raumnetz, Episoden-Transfer, Modul-Tests.
- `narratrix-engine-mechanics` (`.agents/skills/narratrix-engine-mechanics/SKILL.md`): Core-Engine, Parser/Resolver, Behälter-Physik, Zero-G/Waagen, Zerstörung, Akustik, KI-Orders, atomare Persistenz.
- `narratrix-llm-and-gui` (`.agents/skills/narratrix-llm-and-gui/SKILL.md`): LLM-Grounding/Guardrails, lock-freie Dialoge, Pygame-GUI, Theming, Clipboard, Worker-Threads, Headless-GUI-Tests.
- `narratrix-code-audit` (`.agents/skills/narratrix-code-audit/SKILL.md`): Strukturierter 8-Schritte-Codebase-Audit.
- `narratrix-object-audit` (`.agents/skills/narratrix-object-audit/SKILL.md`): Mini-Agent für Objekt-Konsistenz in Beschreibungen & fehlende Interaktionen.
- `narratrix-map-audit` (`.agents/skills/narratrix-map-audit/SKILL.md`): Mini-Agent für Raumnetz-Symmetrie, 3D-Minimap-Kollisionen, `linked_exit` & `outdoor`.
- `narratrix-art-and-design` (`.agents/skills/narratrix-art-and-design/SKILL.md`): Mini-Agent für Raumbilder, transparente NPC-Porträts, `asset_dir`-Pflege & `engine/theme.py`.
- `narratrix-playtester` (`.agents/skills/narratrix-playtester/SKILL.md`): Mini-Agent für End-to-End-Playtesting, Rätselketten & Softlock-Prüfung (`tools.playtest_runner` + `tools.cli_debug`).
- `narratrix-llm-eval` (`.agents/skills/narratrix-llm-eval/SKILL.md`): Spezial-Agent für Live-LLM-Router-, Anti-Spoiler-Red-Team- und Rewrite-Benchmarks (`tools.eval_llm_dialogue`, Ollama-Warmup, `intent`-Tuning) sowie `--auto-player`-Läufe.
- `narratrix-npc-audit` (`.agents/skills/narratrix-npc-audit/SKILL.md`): Mini-Agent für NPC-Personas, LLM-Grounding, Fallbacks, `orders` & `schedule`.
- `narratrix-dialogue-author` (`.agents/skills/narratrix-dialogue-author/SKILL.md`): Mini-Agent für mehrdimensionale Gespräche, versteckte Stichwort-Dialoge (`hidden` + `keywords`) und In-Character-Reaktionen auf Charaktere, Orte & Ereignisse.
- `narratrix-text-polish` (`.agents/skills/narratrix-text-polish/SKILL.md`): Mini-Agent für Du-Form/Präsens, Pacing, Lesbarkeit & Stil-Lektorat.
- `narratrix-qa-cycle` (`.agents/skills/narratrix-qa-cycle/SKILL.md`): Orchestrator-Skill für vollständige, gestaffelte QS-Zyklen über alle Audit-, Dialog-, Text-, Art- und Playtest-Subagenten.
- `maupiti-blueprint-audit` (`.agents/skills/maupiti-blueprint-audit/SKILL.md`): Maupiti-spezifischer Abgleich von `npcs.py`, `items.py`, `events.py` gegen `Maupiti_Island_2017.xlsx` (Tagesabläufe, Rätselketten, Widersprüche, strikt ohne `teleport_npc`).

### Proaktive Skill- & Subagenten-Empfehlungen
Schlage dem Nutzer in passenden Situationen proaktiv den Einsatz der spezialisierten Audit-/Helfer-Skills (einzeln oder parallel als Subagenten) vor, ohne sie ungefragt zu starten:
- **Nach neuen oder größeren Änderungen an Spielinhalten/Kapiteln:** `narratrix-object-audit`, `narratrix-map-audit`, `narratrix-npc-audit`, `narratrix-dialogue-author` und `narratrix-text-polish` zur Konsistenz-, Dialog- und Stilprüfung vorschlagen.
- **Bei neuen Räumen/NPCs ohne Grafiken oder Theme-Änderungen:** `narratrix-art-and-design` anbieten.
- **Vor größeren Commits oder Kapitel-Abnahmen:** `narratrix-playtester` (bei LLM-/Freeform-Änderungen zusätzlich `narratrix-llm-eval`, bei umfangreichen Engine-Umbauten `narratrix-code-audit`) empfehlen.
