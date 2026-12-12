# Narratrix – Offene Aufgaben (toDO)

## Maupiti Episode 1 (`ep1_disappearance`)

### 1. Einbruchsszene von Roy organischer gestalten (`events.py`, `npcs.py`)
- [ ] **Trigger entkoppeln:** `ep1_roy_approaching_event` nicht im selben Zug wie den Fund des Schmuckkästchens (`ep1_clue_jewel_box`) auslösen, sondern an einen natürlichen Zeitpunkt/Zustand koppeln (z. B. Dämmerung / Zeitfortschritt oder nachdem der Spieler Maries Zimmer nach der ersten Spurensuche verlassen hat).
- [ ] **Subtile Hinweise statt Spoiler & Tutorial:**
  - In `ep1_roy_approaching_event` weder Roys Namen vorab verraten (*„Du hörst, wie Roy…“*) noch eine explizite Befehlsanleitung geben (*„verstecke dich dort rechtzeitig (z. B. unter Maries Bett)“*).
  - Widerspruch in `sound_msg` beheben (nicht *„macht sich am Bücherschrank zu schaffen“*, bevor der Einbrecher überhaupt im Raum ist).
  - Stattdessen subtile Hinweise einbauen, dass jemand abends/später zurückkehren könnte (z. B. Beobachtungen von Sue/Maguy, verdächtige Geräusche auf der Veranda/im Salon), sodass erst im Versteck die Identität (Roy) erkannt wird.
- [ ] **Bobs Anwesenheit (`follow`) berücksichtigen:** Wenn Bob dem Spieler nach `marie_room` gefolgt ist und offen im Raum steht, darf der Einbruch nicht ungestört vor seiner Nase ablaufen (Einbrecher wartet, bis der Raum frei/unbewacht ist, oder Bob reagiert/wartet im Salon).
- [ ] **Echter Fluchtweg statt Teleport:** `teleport_npc` (`roy` -> `pier`) nach dem Einbruch durch eine reguläre Bewegung über `overrides` / `schedule` ersetzen.

### 2. Charakter-Porträts freistellen (`data/modules/maupiti/assets/images/`)
- [x] Alle 9 Maupiti-NPC-Porträts (`face_anita.png`, `face_anton.png`, `face_bob.png`, `face_bruce.png`, `face_chris.png`, `face_juste.png`, `face_maguy.png`, `face_roy.png`, `face_sue.png`) freigestellt, als transparente RGBA-PNGs gespeichert und die `.jpg`-Dateien entfernt.
