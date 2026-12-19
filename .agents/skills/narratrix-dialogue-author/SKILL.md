---
name: narratrix-dialogue-author
description: >-
  Use when enriching Narratrix 6.0 NPCs with multi-dimensional conversations,
  hidden keyword-triggered dialogue topics (hidden: true + keywords), and
  in-character reactions to other characters, locations, and events.
---

# Narratrix 6.0 Dialogue Author & Hidden-Topic Designer

Mache Gespräche in Narratrix-Modulen mehrdimensional, indem du `npcs.py` (und ggf. `common/npcs.py`) gezielt um **versteckte Stichwort-Dialoge** (`"hidden": True` + `"keywords": [...]`) ergänzt, sodass Spieler eigenständig nach Charakteren, Orten und Ereignissen fragen können.

## Technische Grundlagen (`DialogueHandler` & `DialogueSystem`)

- Einträge mit `"hidden": True` erscheinen **nicht** in der nummerierten Auswahl-Liste (`[1]`, `[2]`, …).
- Tippt der Spieler im Gespräch freien Text ein, prüft `DialogueHandler.step()` zuerst sichtbare Topics und danach `get_hidden_topics()` ausschließlich gegen `entry["keywords"]` (`kw.lower() in text`).
- **Struktur & Einmal-Gating:**
  - Alle Dialog-Optionen stehen **direkt** als Keys unter `"dialogue": {"default": {...}}` — **niemals** in einem verschachtelten `"options": {...}`-Dict (sonst zeigt die Engine `[1] Options` als defektes Einzel-Topic).
  - Einmalige Story-/Briefing-Optionen müssen sich mit `{"type": "knowledge", "value": "<gesetzter_fact>", "not": True}` selbst ausblenden, damit sie nach Auswahl nicht erneut in der Liste bleiben.
  - Bei `"transaction"`-Optionen (z. B. Bestechungen) gibt `DialogueSystem.handle_selection()` bei Erfolg **`entry["text"]`** aus (nicht `recipe["message"]`); `entry["text"]` muss daher den eigentlichen Hinweis/Erfolg liefern, nicht die Vorab-Forderung.
- **Wichtig bei `keywords`:**
  - Immer mehrere gebräuchliche deutsche Begriffe, Schreibvarianten (z. B. Umlaut-Alternativen) und Synonyme angeben.
  - **Keine zu kurzen oder mehrdeutigen Substrings** verwenden (z. B. `"ei"`, `"bar"`, `"tor"`), da per Substring-Suche (`in text`) gematcht wird und sonst falsche Treffer in längeren Wörtern entstehen.
  - **Reihenfolge bei Komposita:** Spezifische Themen mit zusammengesetzten Wörtern (z. B. `"schachbuch"`) müssen das Kompositum enthalten **und** im Dict **vor** allgemeineren Themen (z. B. `"buch"` für ein anderes Buch) stehen, da `get_hidden_topics()` sequenziell per Substring-Match sucht.

## Workflow

1. **Bestandsaufnahme im Zielkapitel**
   - Lies `npcs.py`, `rooms.py`, `items.py`, `events.py` (sowie `common/npcs.py` falls vorhanden) des Zielmoduls.
   - Erstelle für dich eine kompakte Übersicht aller relevanten **Charaktere**, **Orte** und **Ereignisse/Indizien**, die im Kapitel vorkommen oder erwähnt werden.

2. **Themen-Matrix pro Charakter anlegen**
   - Prüfe für jeden ansprechbaren NPC, was er **aus seiner eigenen Perspektive, Rolle und Motivation** sagen kann über:
     - **Andere Charaktere:** Mitreisende, Inselbewohner, Verdächtige, abwesende Figuren (Beziehungen, Einschätzungen, Misstrauen, Gerüchte).
     - **Orte:** Schiff, Pier, Zimmer, besondere Schauplätze (persönliche Beobachtungen, Warnungen, Zugangs-Hinweise).
     - **Ereignisse & Themen:** Sturm/Ankunft, Verbrechen/Verschwinden, Konflikte, gefundene Hinweise, Beruf/Hintergrund von Jérôme bzw. der Spielfigur.
   - Wenn ein NPC etwas *nicht* weiß oder bewusst verschweigt, formuliere eine charakterstarke Ausflucht, Spekulation oder Weiterverweisung — kein generisches Schweigen.

3. **Wissensstand, dynamische Entwicklung & Spoiler-Schutz (`condition` / `state`)**
   - **Keine Allwissenheit:** Ein Charakter kennt nur Dinge, die zu seiner `personality`, seinem Aufenthaltsort (`schedule`) und seiner Rolle passen.
   - **Keine verfrühten Spoiler:** Themen, die auf erst später entdeckten Ereignissen/Beweisen aufbauen, **müssen** mit einer passenden `condition` (z. B. `{"type": "knowledge", "value": "..."}`) geschützt sein, damit der Spieler sich Geheimnisse nicht durch bloßes Raten von Keywords vorzeitig spoilert.
   - **Dynamische Dialog-Progression:** Stelle sicher, dass sich Dialogoptionen (sichtbare wie versteckte) im Spielverlauf mit **neu gewonnenem Wissen (`knowledge`) oder nach Ereignissen/NPC-Statuswechseln (`state`)** spürbar ändern:
     - Neue Fragen, Konfrontationen oder Reaktionen freischalten, sobald der Spieler bestimmte Hinweise gefunden oder Ereignisse erlebt hat (`condition: {"type": "knowledge", "value": "..."}`).
     - Überholte Optionen oder frühe Unwissenheits-Antworten ausblenden/ablösen (`"not": True`), sobald das Thema geklärt ist oder ein neuer Wissensstand vorliegt (z. B. Vorher/Nachher-Antworten zu derselben Person oder demselben Ort).
   - **Kein Pixel-/Keyword-Hunting für Pflichtpfade:** Versteckte Dialoge liefern Tiefe, Atmosphäre, optionale Hinweise oder alternative Ermittlungswege; kritischer Hauptquest-Fortschritt muss weiterhin auch über sichtbare Optionen oder reguläre Aktionen erreichbar bleiben.

4. **Stil, Format & Konsistenz**
   - Halte Tonfall, Anrede (Sie/Du) und Charakterstimme strikt konsistent zu den vorhandenen Dialogen und `personality`-Vorgaben des NPCs.
   - Beachte das Schema (`DialogueOptionData`): `label` (sauber formuliert für das User-Echo `> ...` im Log), `text`, `keywords`, `"hidden": True`, optional `condition` und `effect`/`effects`.

5. **Validierung & Stichproben-Test**
   - Führe `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all` aus.
   - Führe `SDL_VIDEODRIVER=dummy /home/thorsten/miniconda3/envs/narratrix/bin/python -m unittest discover tests` aus.
   - Prüfe stichprobenartig über `DialogueHandler.step`, dass die neuen `keywords` auslösen und keine ungewollten Substring-Kollisionen auftreten.
