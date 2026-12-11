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
   - **Wissensstand-Konsistenz (Premature Knowledge / Meta-Spoiler):** Prüfe beim chronologischen Durchspielen für jeden Text (Intro, Quest-Titel und -Ziele, Raum- und Item-`desc`s bei `schaue`/`x`, Event-Meldungen), ob er Wissen voraussetzt oder verrät, das die Spielfigur zu diesem Zeitpunkt noch gar nicht haben kann. Beispiel: Formulierungen wie *„für deine Ermittlungen“*, *„falls jemand auf der Insel für Informationen bezahlt werden will“* oder ein Quest-Titel *„Das Verschwinden von …“*, obwohl im Spiel noch niemand von einem Verbrechen, einem Verschwinden oder einem Auftrag vor Ort gehört hat.
   - **Blaupause (`.xlsx`):** Prüfe, ob im Zielmodul eine `.xlsx`-Designdatei liegt (z. B. `data/modules/maupiti/Maupiti_Island_2017.xlsx`) und lies sie per Python (`openpyxl` / `pandas`) als Referenz für geplante Mechaniken, Rätsel und Quest-Ziele ein. Gleiche ab, ob alle vorgesehenen Rätselketten tatsächlich spielbar sind (erst nach dem ersten blinden Spieler-Check, damit die Spoiler-Freiheit separat bewertet bleibt).

2. **Nur reguläre Spieler-Kommandos nutzen**
   - Teste den kompletten Durchlauf ausschließlich über echte Parser-Befehle (`ActionDispatcher.dispatch` / `Parser` + `Handler`), **nicht** über direkte State-Manipulationen oder Event-Shortcuts.
   - Prüfe sowohl Synonyme/Aliase als auch negative Vorbedingungen (was passiert, wenn ein Schritt zu früh oder mit dem falschen Objekt versucht wird?).

3. **Rätselkette, Branching & Softlocks prüfen**
   - Ist jeder benötigte Hinweis über `schaue`, `rede`, `lies`, `horche` oder Events auffindbar?
   - Prüfe alle Quest-Pfade (`transitions`, `outcomes`, `exclusive_with`): Lässt sich jedes definierte Ende erreichen?
   - Prüfe auf Softlocks: Kann ein benötigtes Werkzeug zerstört (`fragile`/`break_`), eine Flüssigkeit im Zero-G verloren oder ein Ausgang dauerhaft blockiert werden, ohne dass ein alternativer Weg existiert?
   - **Event-Plausibilität & Pacing:** Prüfe, ob geskriptete Events (z. B. Einbrüche, Hinterhalte) organisch motiviert wirken — achte auf künstliche Instant-Trigger nach Item-Funden, explizite Befehls-Tutorials in Story-Texten, unplausible Begleiter-Anwesenheit (`follow`) während Schleichszenen und abrupte `teleport_npc`-Sprünge statt normaler Bewegung.

4. **Ergebnis festhalten**
   - Melde gefundene Lücken, Sackgassen, fehlende Fehlermeldungen oder Wissensstand-Verletzungen (Premature Knowledge / Meta-Spoiler) konkret mit Raum-/Objekt-/Quest-ID und dem aktuellen Wissensstand zum Zeitpunkt des Funds.
   - Ergänze bei Bedarf deterministische E2E-Tests in `tests/test_engine.py`.
