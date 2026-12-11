---
name: narratrix-map-audit
description: >-
  Use when checking Narratrix 6.0 room networks, exit symmetry, 3D minimap
  coordinates, linked_exit doors, climb_targets, or outdoor flags for inconsistencies.
---

# Narratrix 6.0 Map & Direction Audit

Prüfe das Raumnetz eines Moduls/Kapitels auf geometrische, richtungsbezogene und minimap-relevante Konsistenz.

## Workflow

1. **Richtungs-Symmetrie prüfen (`exits`)**
   - Prüfe für jeden Raum `A` und Ausgang `dir -> B`: Besitzt `B` den exakt passenden Gegenausgang `opposite(dir) -> A` (`north/south`, `east/west`, `northeast/southwest`, `northwest/southeast`, `up/down`)?
   - Dokumentiere bewusste Einbahnstraßen (falls gewollt) oder korrigiere asymmetrische/fehlende Rückwege.

2. **3D-Grid & Minimap-Kollisionen prüfen**
   - Lade die Kapitel-Konfiguration über `StoryLoader` / `GameState` und prüfe `build_minimap_layout(...)` (aus `engine/ui/minimap.py`) bei vollständig aufgedeckten Räumen (`visited=True`).
   - Stelle sicher, dass keine zwei Räume durch Umweg-Versatz auf unerwartete/kollidierende `(x, y, z)`-Koordinaten geschoben werden und die Minimap ohne Verzerrung rendert.

3. **Türen (`linked_exit`), Ebenen & `climb_targets` prüfen**
   - Prüfe jedes Türobjekt mit `linked_exit`: Existiert der Exit im Raum des Objekts, zeigt er auf einen gültigen Zielraum und ist der Rückweg aus beiden Räumen konsistent?
   - Prüfe `climbable`-Objekte (`target_elevation`) und `climb_targets` in `rooms.py`: Passen Zielräume und Höhenebenen zusammen?

4. **Innen-/Außenräume & Akustik-Kanten prüfen**
   - Prüfe, ob Außenräume korrekt über `"outdoor": True` (oder `"outdoor"`/`"outside"` in `tags`) markiert sind, damit die Minimap Innen- und Außenräume farblich unterscheidet.
   - Prüfe `acoustics`-Verbindungen auf gültige Ziel-Raum-IDs und plausible Dämpfungswerte.

5. **Validieren & Testen**
   - Führe `/home/thorsten/miniconda3/envs/narratrix/bin/python -m tools.validator --all` und `SDL_VIDEODRIVER=dummy /home/thorsten/miniconda3/envs/narratrix/bin/python -m unittest discover tests` aus.
