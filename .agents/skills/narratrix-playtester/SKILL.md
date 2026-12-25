---
name: narratrix-playtester
description: >-
  Use when playtesting a Narratrix 6.0 chapter end-to-end as a player using
  regular parser commands to uncover softlocks, missing clues, unfair puzzles,
  or unreachable quest outcomes.
---

# Narratrix 6.0 Playtester & Solvability Audit

Spiele ein Zielkapitel (oder eine Episodenfolge) **echt und blind** über den Headless-Terminal-Debug-Runner (`tools.cli_debug`) aus Spielersicht durch, um Lösbarkeit, Hinweis-Ketten, Parser-Verhalten und Softlock-Freiheit zu prüfen.

## Workflow

1. **Phase 1 — Blindes Durchspielen per `tools.cli_debug` (Pflicht vor dem Lesen der Kapiteldateien)**
   - **Kein Source-Spicken vorab:** Lies `rooms.py`, `items.py`, `npcs.py` und `events.py` erst *nach* dem blinden Anspielen (oder bei echtem Feststecken).
   - **Starte ohne `--cheats`:**
     ```bash
     /home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.cli_debug --module <id> --commands ""
     # oder direkt für ein Kapitel:
     /home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.cli_debug --chapter <import_path> --commands ""
     ```
   - **Iterativ weiterspielen:** Baue echte deutsche Spielerbefehle Schritt für Schritt als wachsende `--commands "..." --diff`-Kette, als laufendes `--script <datei>` oder über In-Game-Checkpoints (`speichere <name>` + `--load saves/<name>.json`) auf.
   - **Ohne Spoiler-Inspektion spielen:** Nutze im blinden Durchlauf **keine** `--cheats` und öffne `:topics`, `:events` oder `:npcs` erst, wenn du feststeckst oder den blinden Durchlauf abgeschlossen hast. `--diff`, `:state` und `:quests` dürfen zur Fortschrittskontrolle genutzt werden.
   - **Parser & Dialog-Modi abdecken:** Teste nach Möglichkeit sowohl `--parser rule` (schnell/deterministisch) als auch `--parser spacy` (realistische deutsche Eingaben) sowie bei Bedarf `--llm` für Freeform-/Hybrid-Dialoge.
   - **Wissensstand-Konsistenz (Premature Knowledge / Meta-Spoiler):** Prüfe beim chronologischen Durchspielen für jeden Text (Intro, Quest-Titel und -Ziele, Raum- und Item-`desc`s bei `schaue`/`x`, Event-Meldungen), ob er Wissen voraussetzt oder verrät, das die Spielfigur zu diesem Zeitpunkt noch gar nicht haben kann (z. B. *„für deine Ermittlungen“*, *„falls jemand bezahlt werden will“* oder ein Quest-Titel *„Das Verschwinden von …“* vor dem ersten Hinweis).

2. **Phase 2 — Rätselketten, Branches, Negativtests & Softlocks**
   - Teste Synonyme/Aliase, negative Vorbedingungen (zu frühe Schritte, falsche Objekte, verschlossene Container/Türen) und alternative Quest-Pfade (`transitions`, `outcomes`, `exclusive_with`) über abgezweigte `--script`-Läufe oder `--load`-Checkpoints.
   - Prüfe auf Softlocks: Kann ein benötigtes Werkzeug zerstört (`fragile`/`break_`), eine Flüssigkeit im Zero-G verloren oder ein Ausgang dauerhaft blockiert werden, ohne dass ein alternativer Weg existiert?
   - **Event-Plausibilität & Pacing:** Achte auf künstliche Instant-Trigger nach Item-Funden, explizite Befehls-Tutorials in Story-Texten, unplausible Begleiter-Anwesenheit (`follow`) während Schleichszenen und abrupte `teleport_npc`-Sprünge statt normaler Bewegung.
   - **Abschlussabgleich & Blaupause:** Erst *nach* dem blinden Durchlauf (oder bei echtem Feststecken) darfst du `:topics`, `:events`, `:room`, `:npcs` sowie die Kapiteldateien und eine eventuelle Blaupause (für Maupiti speziell `maupiti-blueprint-audit`) zum Abgleich heranziehen.

3. **Phase 3 — Reproduzierbares Ergebnis & Regressionstests**
   - Dokumentiere jeden Fund mit:
     - **Exaktem Repro-Befehl** (`python -m tools.cli_debug ... --diff` oder `--jsonl`),
     - **Zugnummer**, **Raum-/Objekt-/Quest-ID** und **aktuellem Wissensstand** zum Zeitpunkt des Funds,
     - **Schweregrad** (Softlock/Blocker, Premature Knowledge, Parser-/UX-Reibung, Pacing).
   - Ergänze bei Bedarf deterministische E2E-Tests in `tests/test_module_<id>.py`.
