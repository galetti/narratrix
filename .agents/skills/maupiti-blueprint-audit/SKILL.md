---
name: maupiti-blueprint-audit
description: >-
  Maupiti-specific audit agent that compares implemented Maupiti chapters and
  common data against data/modules/maupiti/Maupiti_Island_2017.xlsx (schedules,
  topics, items, contradictions, decryption, pirates, quiz) and produces a
  concrete adaptation plan without NPC teleportation.
---

# Maupiti Blueprint Audit & Adaptation Planner

Gleiche das Modul `data/modules/maupiti/` (`common/` sowie `chapters/<episode>/`) systematisch gegen die Design-Blaupause `data/modules/maupiti/Maupiti_Island_2017.xlsx` ab und erstelle einen konkreten, umsetzbaren **Anpassungsplan** für fehlende Rätselketten, abweichende Tagesabläufe oder fehlende Konfrontationen.

## Design-Philosophie: Ambition statt 1:1-Kopie

- **Nicht sklavisch am Original kleben:** `Maupiti_Island_2017.xlsx` ist der Maßstab für die **ursprüngliche Idee, Ermittlungstiefe und Ambition** des Originals – kein starres 1:1-Pflichtenheft.
- **Bewusste Verbesserungen bevorzugen:** Wo das Original unnötig kryptisch, unfair oder mechanisch sperrig war (z. B. obskure Gegenstandskombinationen ohne Hinweis, reines Pixel-/Trial-and-Error-Hunting), sollen **bewusste Modernisierungen und Verbesserungen** vorgeschlagen oder bestehende elegante Narratrix-Lösungen (z. B. Akustik, Verstecke, Waagen/Physik, `hidden`-Stichwort-Dialoge) ausdrücklich als Stärke beibehalten werden.
- Unterscheide im Bericht daher klar zwischen **echten Lücken/Brüchen** (z. B. fehlende Tiefe, Widersprüche, `teleport_npc`) und **bewussten Verbesserungen gegenüber dem Original**.

## Blaupause einlesen (ohne Zusatzpakete)

`openpyxl` ist in der Standard-Umgebung nicht zwingend installiert. Lies `data/modules/maupiti/Maupiti_Island_2017.xlsx` zuverlässig mit der Python-Standardbibliothek (`zipfile` + `xml.etree.ElementTree`, über `xl/workbook.xml`, `xl/sharedStrings.xml` und `xl/worksheets/sheet*.xml`).
Relevante Sheets der Blaupause:
- `Schedule` (Tagesabläufe der Charaktere)
- `Topics` (Gesprächsthemen)
- `Items` (Gegenstände & Hinweise)
- `Contradictions` (Widersprüche & Konfrontationen)
- `Points`, `Decryption`, `Pirates`, `Quiz` (Rätselketten, Entschlüsselung & Ermittlungsabschluss)

## Workflow

1. **Ist-Zustand des Zielkapitels erfassen**
   - Lies `common/` (`rooms.py`, `items.py`, `npcs.py`) sowie im Zielkapitel `rooms.py`, `items.py`, `npcs.py`, `events.py`.
   - Prüfe anhand von `toDO.md` (falls vorhanden), welche Umbauten bereits vorgemerkt sind.

2. **Tagesabläufe (`Schedule`) abgleichen — STRIKT OHNE BEAMEN**
   - Vergleiche die geplanten Aufenthaltsorte und zeitlichen Wechsel jedes NPCs mit `schedule` und `overrides` in `npcs.py`.
   - **Verbot von Beamen (`teleport_npc`):** Ortswechsel und Fluchtwege dürfen **niemals** durch Teleportation (`teleport_npc`) gelöst werden. Plane stattdessen ausschließlich echte Bewegungen durch das Raumnetz (`schedule`, `overrides`, Exits, zeitliche Trigger).
   - Prüfe auch, ob NPCs während Schleich-/Einbruchsszenen plausibel agieren (z. B. Begleiter via `follow` nicht unbeteiligt im Raum stehen lassen).

3. **Rätselketten & Mechaniken (`Items`, `Decryption`, `Pirates`, `Points`, `Quiz`) prüfen**
   - Liste fehlende oder abgekürzte Rätselschritte, fehlende Items/Kombinationen sowie Lücken in Hinweis- und Entschlüsselungsketten auf.
   - Prüfe, ob Voraussetzungen sauber in der Spielwelt angekündigt sind (keine künstlichen Instant-Trigger nach losen Item-Funden, keine Befehls-Tutorials in Story-Texten).

4. **Gespräche & Widersprüche (`Topics`, `Contradictions`) prüfen**
   - Gleiche ab, ob alle vorgesehenen Gesprächsthemen, Lügen und Konfrontations-Widersprüche über `dialogue` (inkl. `hidden: true` + `keywords` und `knowledge`-Progression) abgebildet sind — ohne verfrühte Spoiler (`Premature Knowledge`).

5. **Anpassungsplan ausgeben (oder nach Freigabe umsetzen)**
   - Liefere einen priorisierten Plan nach Dateien (`npcs.py`, `events.py`, `items.py`, `rooms.py`) mit:
     1. **Fehlende/unvollständige Rätselketten**
     2. **Abweichungen im NPC-Tagesablauf** (inkl. Beseitigung von `teleport_npc`)
     3. **Fehlende Topics & Widersprüche**
     4. **Konkrete nächste Umsetzungsschritte** (auf Wunsch direkt als Patch mit `tools.validator --all` und `unittest discover tests`).
