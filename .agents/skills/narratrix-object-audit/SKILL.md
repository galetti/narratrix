---
name: narratrix-object-audit
description: >-
  Use when auditing new or existing Narratrix 6.0 chapters for object consistency,
  missing scenery/fixture definitions in descriptions, missing aliases, or
  missing basic interactions.
---

# Narratrix 6.0 Object & Interaction Audit

Prüfe ein Zielkapitel (oder alle Kapitel eines Moduls) systematisch auf Objekt-Konsistenz und behebe fehlende Definitionen oder Interaktionen.

## Workflow

1. **Zielumfang bestimmen**
   - Identifiziere das Zielmodul/Kapitel unter `data/modules/<module>/chapters/<chapter>/` (`rooms.py`, `items.py`, `npcs.py`, `events.py`).

2. **Raumbeschreibungen (`rooms.py`) gegen `items.py` prüfen**
   - Lies jede Raum-`desc` (sowie `desc_variants` und `desc_addons`) und extrahiere alle konkret benannten Möbel, Türen, Geräte, Behälter, Leitern und Umgebungsdetails.
   - Prüfe, ob jedes benannte Element in `items.py` mit passender `location`, konsistentem `id == key` und intuitiven `aliases` existiert:
     - Rein atmosphärische Details (nicht im Boden-Listing): `TYPE_SCENERY` (`"scenery"`).
     - Interaktive feste Elemente: `TYPE_FIXTURE` (`"fixture"`), `TYPE_CONTAINER` (`"container"`) oder `TYPE_SURFACE` (`"surface"`).
   - Ergänze fehlende `TYPE_SCENERY`-/`TYPE_FIXTURE`-Einträge mit stimmiger deutscher `schaue`-Beschreibung (Du-Form, Präsens).

3. **Objektbeschreibungen (`items.py`) auf Versprechen prüfen**
   - Prüfe jede Objekt-`desc`: Nennt sie greifbare Unterobjekte (z. B. Werkzeug, Kerze, Becher), die nicht modelliert sind?
   - Behauptet sie statisch, dass ein bewegliches Item dauerhaft dort liegt/steht (was nach dem Aufheben falsch wäre)?
   - Entweder das fehlende Objekt sauber modellieren (ggf. als `TYPE_SCENERY`, wenn es nur Teil der Kulisse ist) oder die `desc` zustandsneutral formulieren.

4. **Naheliegende Interaktionen & Aliase ergänzen**
   - Prüfe Türen/Lukendeckel (`linked_exit`, `is_open`, `locked`, `locked_msg`, `hide_container_tag`), Container (`is_open`, `capacity`/`max_weight`, `owner`/`private` bei Privatbesitz/Verstecken), Kletterobjekte (`climbable`, `target_elevation` / `climb_targets`), Action-Hooks (`on_examine`/`on_read`/`on_open`/`on_play`) und Rezepte (`COMBINATIONS` mit `"use"` oder `"break"`).
   - Ergänze fehlende gebräuchliche deutsche Substantiv-/Kurz-Aliase für Parser-Komfort.

5. **Validieren & Testen**
   - Führe `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all` aus.
   - Führe `SDL_VIDEODRIVER=dummy /home/thorsten/miniconda3/envs/narratrix/bin/python -m unittest discover tests` aus und prüfe, dass alle Kapitel- und E2E-Tests bestehen.
