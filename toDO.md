# Narratrix – Offene Aufgaben (toDO)

## Maupiti Episode 1 (`ep1_disappearance`)

### 1. Einbruchsszene von Roy organischer gestalten (`events.py`, `npcs.py`)
- [ ] **Trigger entkoppeln:** `ep1_roy_approaching_event` nicht im selben Zug wie den Fund des Schmuckkästchens (`ep1_clue_jewel_box`) auslösen, sondern an einen natürlichen Zeitpunkt/Zustand koppeln (z. B. Dämmerung / Zeitfortschritt oder nachdem der Spieler Maries Zimmer nach der ersten Spurensuche verlassen hat).
- [ ] **Subtile Hinweise statt Spoiler & Tutorial:**
  - In `ep1_roy_approaching_event` weder Roys Namen vorab verraten (*„Du hörst, wie Roy…“*) noch eine explizite Befehlsanleitung geben (*„verstecke dich dort rechtzeitig (z. B. unter Maries Bett)“*).
  - Widerspruch in `sound_msg` beheben (nicht *„macht sich am Bücherschrank zu schaffen“*, bevor der Einbrecher überhaupt im Raum ist).
  - Stattdessen subtile Hinweise einbauen, dass jemand abends/später zurückkehren könnte (z. B. Beobachtungen von Sue/Maguy, verdächtige Geräusche auf der Veranda/im Salon), sodass erst im Versteck die Identität (Roy) erkannt wird.
- [x] **Bobs Anwesenheit (`follow`) berücksichtigen:** Wenn Bob dem Spieler nach `marie_room` gefolgt ist und offen im Raum steht, darf der Einbruch nicht ungestört vor seiner Nase ablaufen (Einbrecher wartet, bis der Raum frei/unbewacht ist, oder Bob reagiert/wartet im Salon).
- [x] **Echter Fluchtweg statt Teleport:** `teleport_npc` (`roy` -> `pier`) nach dem Einbruch durch eine reguläre Bewegung über `overrides` / `schedule` ersetzen.

### 2. Charakter-Porträts freistellen (`data/modules/maupiti/assets/images/`)
- [x] Alle 9 Maupiti-NPC-Porträts (`face_anita.png`, `face_anton.png`, `face_bob.png`, `face_bruce.png`, `face_chris.png`, `face_juste.png`, `face_maguy.png`, `face_roy.png`, `face_sue.png`) freigestellt, als transparente RGBA-PNGs gespeichert und die `.jpg`-Dateien entfernt.

### 3. Tagesabläufe in Ep. 1 an `Schedule` annähern (`npcs.py`, `common/rooms.py`)
*(Hinweis: Ambition & Dynamik der Vorlage nutzen, ohne starre 1:1-Kopie; strikt ohne `teleport_npc`)*
- [ ] **Zeitfenster-basierte `schedule`/`override`-Blöcke** statt rein statischer Gewichtung einführen:
  - **Mittagszeit (`13:00–13:30`):** Gemeinsame Zusammenkunft im `saloon` (Maguy, Sue, Anita, Bruce, Roy, Juste).
  - **Nachmittag (`14:00–15:30`):** Chris in `lucie_room` / `juste_hut`; Bewohner teilweise am `south_beach`.
  - **Abend (`18:00–18:30`):** Sue, Roy, Juste am `north_beach` (Algen-/Perücken-Beobachtung); Bob & Anita in `anita_room`; Chris vor dem Haus (belauscht vermeintlichen Streit); Roy ab `18:30` Richtung `marie_room`.
  - **Später Abend (`19:00–19:30`):** Juste in `juste_hut` (verbrennt Perücke -> Rauch sichtbar vom `pier`).
- [ ] **Raum-Asset ergänzen (`common/rooms.py`):** Fehlendes `img` für `chris_cabin` ergänzen.

### 4. Rätselketten & Indizien-Tiefe in Ep. 1 ausbauen (`items.py`, `events.py`, `common/items.py`)
- [ ] **Klavier-Rätsel prüfen/angleichen:** `kitchen_ashtray` (vom Küchentisch) für `saloon_piano` nutzbar machen bzw. bewusst als Alternative/Verbesserung zur aktuellen `old_coin`-Lösung festlegen.
- [x] **Schmuckkästchen-Inhalt (`jewel_box`):** Öffnungsmechanik und Inhalt (`bob_letter_to_marie`, `marie_song_list`) ergänzen, statt nur ein Flag zu setzen.
- [ ] **Fehlende Ep.-1-Indizien ergänzen:**
  - `lucie_key` (z. B. hinter `maguy_painting`) & `cigarette_bud` (ab `14:00` in `lucie_room`).
  - `garden_paper` („Drug traffic“ unter `garden_stone_slab`).
  - `burnt_wig` (ab `19:30` in `juste_hut`).
  - `bamboo_log`, `opium_pipe` (Bruce), `bullet` (Bamboo Hold), `pamphlet` & `newspaper` (Anita), `lady_black_letters_1_3` (Bobs Kabine).

### 5. Fehlende Gespräche, Widersprüche & Bestechung in Ep. 1 (`npcs.py`)
- [ ] **Bob-Widerspruch #2:** Chris beobachtet um `18:00`/`18:30` Bob & Anita / klirrendes Glas -> neue Konfrontations-Option bei Bob.
- [ ] **Juste-Perücken-Widerspruch:** Sues Beobachtung am `north_beach` (`18:00`) -> Konfrontations-Dialog bei Juste.
- [ ] **Maguy & `marie_bookshelf`:** Maguy reagiert zunächst ausweichend und öffnet sich erst nach Hinweis durch Sue/Bob bzw. Einbruch.
- [x] **Bestechungssystem Phase 1 (`give dollars` / Dialog-Menü):** Rezeptbasierte Transaktionen mit `resource`-Bedingung für `anton` (15), `anita` (20), `sue` (12), `bob` (25) und `juste` (10) ergänzt; wiederholbar, optional, mit Refusal-Texten. Zusätzliche Geldquellen: `dollars_bob_stash`, `dollars_roy_stash`, `dollars_anton_stash`, `dollars_garden_cache`, `dollars_pirate_cache` in nun durchsuchbaren Behältern (`bob_wardrobe`, `roy_drawer`, `anton_cupboard`, `garden_stone_slab`, `pirate_vase`).
- [ ] **Bestechungssystem Phase 2:** Tageszeit-/Widerspruchsabhängige Bonus-Hinweise und Konsequenzen (z. B. Anton/Sue nachts, Juste-Perücke) an die Transaktionen koppeln.

---

## Maupiti Folge-Episoden (Episode 2 & 3)

### Episode 2: Nacht von Tag 1 (`19:30–07:00`)
- [ ] **Abend-/Nacht-Events:** Anonymer Brief an Anita (`19:00` -> lockt sie um `00:00` zum Brunnen), Roy stiehlt `code_sheet_1` aus `saloon_piano` (`23:00`).
- [ ] **Mord an Juste & Spuren (`01:30–02:30`):** `diamond` in `juste_hut`, `medaillon` am `north_beach`, `juste_key` am `pier`, `chess_book` & Funkspruch in `roy_cabin`/`roy_radio` (ohne `teleport_npc`).
- [ ] **Anton & Sue (`02:30–03:30`):** Heimliche Begegnung in `sue_room` & Bestechungs-Widersprüche.
- [ ] **Gezeiten am `pond` (`05:00–07:00`):** `strongbox` wird sichtbar und von Roy regulär geborgen; Leichenfund Juste um `07:00`.

### Episode 3: Tag 2, Piratenrätsel, Entschlüsselung & Finale (`07:00–20:00`)
- [ ] **Gezeiten-Zyklus am `pond`:** Wechsel `full` / `medium` / `low` für Walassou-Inschrift und `strongbox`.
- [ ] **Schüsse am `south_beach` (`10:30`):** Roy & Chris, inkl. Widerspruch zwischen beiden.
- [ ] **Klavier-`Code #2` & `Decryption`:** Richtiges Stück aus `marie_song_list` spielen -> `code_sheet_2`; zugängliche/faire Variante der 8×8-Spiegelmatrix-Entschlüsselung mit `chess_book`.
- [ ] **Piraten-Rätselkette (`pirate_cave`):** `pirate_cave_key` (in Lampe in `maguy_room`) -> `in_the_well` -> `pirate_cave` -> Reliefs/Zahlen + Waagen-Rätsel (*„3 dead weigh 2 dead“* über das Narratrix-Waagensystem).
- [ ] **Leichenfund am `south_beach` (`18:30`) & Ermittlungs-Quiz:** Identifikation von Lucie statt Marie, Entlarvung von Marie („Lady in Black“) & Roy im abschließenden Quiz.
