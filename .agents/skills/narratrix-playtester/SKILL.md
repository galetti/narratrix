---
name: narratrix-playtester
description: >-
  Use when playtesting a Narratrix 6.0 chapter end-to-end as a player using
  regular parser commands to uncover softlocks, missing clues, unfair puzzles,
  or unreachable quest outcomes.
---

# Narratrix 6.0 Playtester & Solvability Audit

Spiele ein Zielkapitel (oder eine Episodenfolge) konsequent aus Spielersicht durch, um Lösbarkeit, Hinweis-Ketten und Softlock-Freiheit zu prüfen.

## Workflow

1. **Ohne Vorwissen starten & Blaupause abgleichen**
   - Lade das Kapitel über `GameState` und prüfe Intro + Start-Raum (`schaue`): Weiß der Spieler organisch, was als Nächstes zu tun ist, ohne dass Geheimnisse gespoilert werden?
   - **Blaupause (`.xlsx`):** Prüfe, ob im Zielmodul eine `.xlsx`-Designdatei liegt (z. B. `data/modules/maupiti/Maupiti_Island_2017.xlsx`) und lies sie per Python (`openpyxl` / `pandas`) als Referenz für geplante Mechaniken, Rätsel und Quest-Ziele ein. Gleiche ab, ob alle vorgesehenen Rätselketten tatsächlich spielbar sind (erst nach dem ersten blinden Spieler-Check, damit die Spoiler-Freiheit separat bewertet bleibt).

2. **Nur reguläre Spieler-Kommandos nutzen**
   - Teste den kompletten Durchlauf ausschließlich über echte Parser-Befehle (`ActionDispatcher.dispatch` / `Parser` + `Handler`), **nicht** über direkte State-Manipulationen oder Event-Shortcuts.
   - Prüfe sowohl Synonyme/Aliase als auch negative Vorbedingungen (was passiert, wenn ein Schritt zu früh oder mit dem falschen Objekt versucht wird?).

3. **Rätselkette, Branching & Softlocks prüfen**
   - Ist jeder benötigte Hinweis über `schaue`, `rede`, `lies`, `horche` oder Events auffindbar?
   - Prüfe alle Quest-Pfade (`transitions`, `outcomes`, `exclusive_with`): Lässt sich jedes definierte Ende erreichen?
   - Prüfe auf Softlocks: Kann ein benötigtes Werkzeug zerstört (`fragile`/`break_`), eine Flüssigkeit im Zero-G verloren oder ein Ausgang dauerhaft blockiert werden, ohne dass ein alternativer Weg existiert?

4. **Ergebnis festhalten**
   - Melde gefundene Lücken, Sackgassen oder fehlende Fehlermeldungen konkret mit Raum-/Objekt-IDs.
   - Ergänze bei Bedarf deterministische E2E-Tests in `tests/test_engine.py`.
