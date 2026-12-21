# DOTA_DEATHS_REVIEW — the last 10 Morphling games, death by death (S-38/S-43/S-44/S-45/S-46/S-48)

Generated 2026-12-20 07:00 from the 1 s mirxdump parses (first 15 min after the horn of each game). Each death is the hp>0 -> 0 moment in the 1 s stat rows (the combat-log death row nearest it within 60 s, clocks differ, gives killer, damage and casts; the difference is printed as combat-log lag).

## OpenDota cross-check (S-49 item 1)

| match | deaths in first 15 min (our 1 s stat rows) | his deaths in the whole game (OpenDota) | note |
| --- | --- | --- | --- |
| 9156417103 | 1 | 8 | first-15-min count <= game total |
| 9156174496 | 3 | 8 | first-15-min count <= game total |
| 9147121412 | 3 | 9 | first-15-min count <= game total |
| 9147008536 | 2 | 10 | first-15-min count <= game total |
| 9146953474 | 0 | 7 | first-15-min count <= game total |
| 9146708300 | 0 | 6 | first-15-min count <= game total |
| 9146565766 | 1 | 5 | first-15-min count <= game total |
| 9146476397 | 3 | 8 | first-15-min count <= game total |
| 9146370800 | 1 | 2 | first-15-min count <= game total |
| 9146274997 | 1 | 9 | first-15-min count <= game total |

Totals: our first-15-min stat deaths 15; OpenDota whole-game deaths 72 (whole-game totals only; OpenDota has no per-death times here, so the 15-minute split cannot be checked against it directly).

ALIGN CHECK: 15 of 15 deaths have hp 0 at +0 s and hp above 0 at -2 s. Copies/illusions dropped: 0.

## Table

| match | death ts (stat clock, s) | combat-log lag (s) | killer | str at first hero dmg | max hp | mana | s since last Waveform | heroes damaging him | dmg 60 s | align ok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9146274997 | 906 | +0.0 | no combat-log row | 52.8 | 1280 | 73 | 13 |  | 0 | yes |
| 9146370800 | 868 | +0.0 | no combat-log row | 6.6 | 360 | 645 | 11 | weaver | 353 | yes |
| 9146476397 | 431 | +29.6 | sniper | 1.4 | 260 | 233 | 3 | sniper | 380 | yes |
| 9146476397 | 755 | +17.3 | sniper | 19.8 | 620 | 59 | 10 | skeleton_king, sniper | 1411 | yes |
| 9146476397 | 834 | +17.5 | sniper | 0.8 | 240 | 373 | 6 | rubick, skeleton_king, sniper | 1087 | yes |
| 9146565766 | 863 | +0.0 | no combat-log row | 0.6 | 240 | 645 | 2 |  | 0 | yes |
| 9147008536 | 356 | +36.0 | Bex (Cosmic Horror) | 23.6 | 700 | 307 | 73 | Bex | 814 | yes |
| 9147008536 | 811 | +35.7 | Bex (Cosmic Horror) | 0.8 | 240 | 147 | 47 | Bex | 547 | yes |
| 9147121412 | 304 | +34.7 | Bex | 4.8 | 280 | 68 | 7 | Bex | 732 | yes |
| 9147121412 | 348 | +34.1 | Bex (Cosmic Horror) | 4.6 | 280 | 341 | 12 | Bex | 883 | yes |
| 9147121412 | 729 | +36.3 | Bex (Cosmic Horror) | 8.0 | 400 | 447 | 72 | Bex | 844 | yes |
| 9156174496 | 608 | +0.0 | no combat-log row | 9.0 | 420 | 216 | 8 | sniper | 69 | yes |
| 9156174496 | 807 | +18.7 | skeleton_king | 0.8 | 240 | 476 | 129 | sniper | 245 | yes |
| 9156174496 | 849 | +0.0 | no combat-log row | 0.8 | 240 | 621 | 153 |  | 0 | yes |
| 9156417103 | 655 | +0.0 | no combat-log row | 11.0 | 460 | 149 | 113 | clinkz | 59 | yes |

## Coach's note

- In 8 of 15 deaths his strength was under 5 when the first enemy hero damage landed (shifted to agility, low hp pool).
- In 3 of 15 he had under 115 mana at that moment (Waveform not castable).
- In 9 of 15 Waveform was cast less than 21 s before the death (on cooldown at level 1; cooldowns 21/18/15/12 s by level from docs/DOTA_MORPH_ABILITIES.md).
- Rules for the hands behind switches: shift to strength on the first hero damage; two enemy heroes in range with Waveform on cooldown -> walk back to the tower instead of last-hitting; never follow a creep past the river before 7:00.

