---
name: narratrix-art-and-design
description: >-
  Use when creating, auditing, or updating Narratrix 6.0 room images, transparent
  NPC portraits, module asset directories, or color themes in engine/theme.py.
---

# Narratrix 6.0 Art, Assets & Theme Design

Kümmere dich um fehlende Grafiken, NPC-Porträts, Asset-Zuordnungen und ein stimmiges visuelles Design pro Modul.

## Workflow

1. **Asset-Inventar prüfen**
   - Prüfe `module.py` (`asset_dir`, `theme`) sowie `rooms.py` (`img`) und `npcs.py` (`img`) des Zielmoduls.
   - Liste alle referenzierten `img`-Keys auf, für die im jeweiligen `asset_dir` noch keine Bilddatei existiert, sowie Räume/NPCs ohne `img`-Zuordnung.

2. **Stil & Farbpalette abstimmen (`engine/theme.py`)**
   - Prüfe das aktive Theme (`default`, `lab`, `deep_zero`, `habitat`, `reactor` oder modul-spezifisches Theme-Dict in `module.py`).
   - Achte auf hohen Kontrast zwischen Text, UI-Rahmen, Minimap-Innen-/Außenräumen und Akzentfarben.

3. **Grafiken generieren & aufbereiten**
   - **Stil & Auflösung (zwingend):** **Pixel Art** ist der grundlegende Stil für alle Grafiken; Bilder dürfen eine Auflösung von **256×256 Pixel** nicht überschreiten (ggf. sauber per Nearest-Neighbor herunterskalieren, falls der Generator größer ausgibt).
   - **Klarheit & reduzierte Bildsprache (zwingend):** Erstelle **saubere, klar lesbare, echte Pixel Art** – **keine** grobkörnigen, pixeligen Versionen hochauflösender Illustrationen oder Gemälde. Die niedrige Auflösung erfordert eine **einfachere, bewusste Bildsprache**: klare Silhouetten, deutlich erkennbare Formen, aufgeräumte Farbflächen und gezieltes Pixel-Shading ohne visuelles Rauschen oder verwaschene Mikrodetails.
   - Nutze `image-generator` (oder bearbeite vorhandene Assets) passend zum Setting und Theme des Moduls.
   - **Raumbilder:** Einheitlicher Pixel-Art-Stil innerhalb eines Moduls, maximal 256×256 Pixel, ohne störenden UI-Text im Bild.
   - **NPC-Porträts:** Zwingend als **PNG mit transparentem Hintergrund (Alpha-Kanal / freigestellt)** im Pixel-Art-Stil (maximal 256×256 Pixel) ablegen, damit das Dialog-Compositing sauber über den Raumbildern liegt.
   - **Zielformate & Nachbearbeitung:** Raumbilder im 4:3-Format (`256×192`, `RGB` / `Format24bppRgb` PNG); Porträts im 1:1-Format (`256×256`, `RGBA` / `Format32bppArgb` PNG, auf flachem `#FF00FF` generieren und per Rand-Flood-Fill + 1px-Defringe freistellen). Auf Windows läuft die Konvertierung über PowerShell `.NET System.Drawing`, auf Linux über Python Pillow (`Image.Resampling.NEAREST` + Rand-Flood-Fill + 1px-Defringe).
   - **Porträt-Framing & Bounding-Box-Invariante:** Jedes `256×256`-`RGBA`-Porträt muss seitlich unbeschnitten sein (beide Schultern sauber innerhalb des Rahmens, Ziel-`bbox`: `x0 >= 12`, `x1 <= 244`, oberer Rand `y0 >= 12`) und **unten bündig anliegen** (`y1 == 256`), damit Büsten auf der `256×192`-Canvas-Stage geerdet sitzen. Bei bereits beschnittenen Kanten ggf. gezielt per Pillow verschieben, Schulterkontur mit 1px-Outline abrunden und verbleibende Magenta-Ränder defringen.
   - **Legacy-Hochauflösungs-Konvertierung:** Bevor bestehende große Assets (`>256px` oder `.jpg`) per KI neu generiert werden, zunächst prüfen, ob sie bereits im Pixel-Art-Stil vorliegen; falls ja, direkt per Pillow `Image.Resampling.NEAREST` auf `256×192` (`RGB` PNG) bzw. `256×256` (`RGBA` PNG) konvertieren und ersetzte `.jpg`-Dateien nach erfolgreicher Ladeprüfung entfernen.

4. **Integration & Verifikation**
   - Trage neue `img`-Dateinamen konsistent in `rooms.py` / `npcs.py` ein.
   - Prüfe im Zweifel über `AssetLoader` und `tests/test_gui.py` / `tests/test_web_bridge.py`, dass alle referenzierten Assets ohne Fehler aufgelöst werden können.
   - Führe einen kurzen Pillow-Audit über `data/modules/<modul>/assets/images/` aus (alle Räume `256×192` `RGB` PNG, alle Porträts `256×256` `RGBA` PNG inkl. `getbbox()`-Prüfung, keine `.jpg`-Reste) und prüfe geänderte Grafiken visuell.
