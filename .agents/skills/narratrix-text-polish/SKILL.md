---
name: narratrix-text-polish
description: >-
  Use when proofreading or polishing German narrative texts in Narratrix 6.0
  modules (rooms, items, events, NPCs) for 2nd-person present tense, pacing,
  clarity, and style consistency.
---

# Narratrix 6.0 Text & Style Polish

Führe einen gezielten Sprach-, Stil- und Lesbarkeits-Pass über die deutschen Texte eines Moduls oder Kapitels durch (ohne neue Mechaniken oder Story-Twists zu erfinden).

## Workflow

1. **Perspektive & Tempus**
   - Prüfe alle `desc`-, `intro`-, `sound_msg`-, `message`- und Event-Texte auf strikte **2. Person Singular Präsens** (*Du-Form im Präsens*).

2. **Spieler-Agentur, Immersion & Wissensstand-Konsistenz**
   - Entferne unmotivierte Spieler-Emotionen, -Gedanken oder -Handlungen aus Raumbeschreibungen (z. B. *„Du bekommst Panik und trittst zurück“*) — beschreibe nur die wahrnehmbare Welt.
   - **Premature Knowledge / Meta-Spoiler abfangen:** Prüfe `intro`, frühe Quest-Titel/-Ziele, Raum- und Item-`desc`s sowie frühe Event-Texte darauf, ob sie Wissen vorwegnehmen, das die Spielfigur zu diesem Zeitpunkt noch nicht haben kann. Keine Formulierung darf vorzeitig Ermittlungen, Verbrechen, Opfer oder spätere Verwendungszwecke verraten (z. B. *„nichts davon ist für deine Ermittlungen brauchbar“*, *„nützlich, falls jemand auf der Insel für Informationen bezahlt werden will“* oder Quest-Titel wie *„Das Verschwinden von …“*, bevor im Spiel überhaupt etwas über ein Verbrechen oder Verschwinden bekannt wurde). Formuliere frühe Beschreibungen strikt aus dem aktuellen Wissensstand (oder nutze zustandsabhängige Texte).

3. **Lesbarkeit & Pacing**
   - Kürze überlange „Walls of Text“ in initialen Raumbeschreibungen und verlagere technische Details oder Lore in `schaue [objekt]`-Texte.
   - Achte bei Anpassungen darauf, keine neuen nicht-modellierten Nomen/Gegenstände in `desc`-Texte einzuschmuggeln.

4. **Konsistenz & Validierung**
   - Vereinheitliche Schreibweisen von Eigennamen, Orten und Fachbegriffen im Modul und prüfe `{placeholder}`-Referenzen über `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all`.
