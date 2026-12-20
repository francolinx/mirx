# DOTA_FRANCO_DEATHS — his last 10 Morphling games, death by death (S-38/S-43/S-44/S-45/S-46/S-48)

Generated 2026-12-20 07:00 from the 1 s mirxdump parses (first 15 min after the horn of each game). Each death is the hp>0 -> 0 moment in the 1 s stat rows (the combat-log death row nearest it within 60 s, clocks differ, gives killer, damage and casts; the difference is printed as combat-log lag).

ALIGN CHECK: 10 of 27 deaths have hp 0 at +0 s and hp above 0 at -2 s. Copies/illusions dropped: 0.

## Table

| match | death ts (stat clock, s) | combat-log lag (s) | killer | str at first hero dmg | max hp | mana | s since last Waveform | heroes damaging him | dmg 60 s | align ok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9146274997 | 906 | +0.0 | no combat-log row | 52.8 | 1280 | 73 | 13 |  | 0 | yes |
| 9146370800 | 866 | +0.0 | no combat-log row | 6.6 | 360 | 645 | 9 | weaver | 353 | NO |
| 9146370800 | 867 | +0.0 | no combat-log row | 6.6 | 360 | 645 | 10 | weaver | 353 | NO |
| 9146370800 | 868 | +0.0 | no combat-log row | 6.6 | 360 | 645 | 11 | weaver | 353 | NO |
| 9146476397 | 431 | +29.6 | sniper | 1.4 | 260 | 233 | 3 | sniper | 380 | yes |
| 9146476397 | 755 | +17.3 | sniper | 19.8 | 620 | 59 | 10 | skeleton_king, sniper | 1411 | yes |
| 9146476397 | 834 | +17.5 | sniper | 0.8 | 240 | 373 | 6 | rubick, skeleton_king, sniper | 1087 | yes |
| 9146565766 | 861 | +0.0 | no combat-log row | 7.6 | 380 | 433 | 15 |  | 0 | NO |
| 9146565766 | 862 | +0.0 | no combat-log row | 7.6 | 380 | 436 | 1 |  | 0 | NO |
| 9146565766 | 863 | +0.0 | no combat-log row | 7.6 | 380 | 389 | 2 |  | 0 | NO |
| 9146565766 | 864 | +0.0 | no combat-log row | 7.6 | 380 | 257 | 3 |  | 0 | NO |
| 9147008536 | 356 | +36.0 | Bex (Cosmic Horror) | 23.6 | 700 | 307 | 73 | Bex | 814 | yes |
| 9147008536 | 811 | +35.7 | Bex (Cosmic Horror) | 0.8 | 240 | 147 | 47 | Bex | 547 | yes |
| 9147121412 | 304 | +34.7 | Bex | 4.8 | 280 | 68 | 7 | Bex | 732 | yes |
| 9147121412 | 348 | +34.1 | Bex (Cosmic Horror) | 4.6 | 280 | 341 | 12 | Bex | 883 | yes |
| 9147121412 | 725 | +40.3 | Bex (Cosmic Horror) | 8.0 | 400 | 447 | 72 | Bex | 844 | NO |
| 9147121412 | 729 | +0.0 | no combat-log row | 0.2 | 240 | 137 | 36 | Bex | 263 | NO |
| 9147121412 | 730 | +0.0 | no combat-log row | 0.2 | 240 | 137 | 37 | Bex | 263 | NO |
| 9156174496 | 601 | +0.0 | no combat-log row | 9.0 | 420 | 216 | 1 | sniper | 58 | NO |
| 9156174496 | 602 | +0.0 | no combat-log row | 9.0 | 420 | 216 | 2 | sniper | 64 | NO |
| 9156174496 | 608 | +0.0 | no combat-log row | 9.0 | 420 | 216 | 8 | sniper | 69 | NO |
| 9156174496 | 609 | +0.0 | no combat-log row | 9.0 | 420 | 216 | 9 | sniper | 62 | NO |
| 9156174496 | 807 | +18.7 | skeleton_king | 0.8 | 240 | 476 | 129 | sniper | 245 | yes |
| 9156174496 | 849 | +0.0 | no combat-log row | 0.8 | 240 | 621 | 153 |  | 0 | yes |
| 9156417103 | 645 | +0.0 | no combat-log row | 7.0 | 380 | 107 | 103 | clinkz | 188 | NO |
| 9156417103 | 655 | +0.0 | no combat-log row | 11.0 | 460 | 149 | 113 | clinkz | 59 | NO |
| 9156417103 | 656 | +0.0 | no combat-log row | 11.0 | 460 | 149 | 114 | clinkz | 59 | NO |

## Coach's note

- In 9 of 27 deaths his strength was under 5 when the first enemy hero damage landed (shifted to agility, low hp pool).
- In 4 of 27 he had under 115 mana at that moment (Waveform not castable).
- In 17 of 27 Waveform was cast less than 21 s before the death (on cooldown at level 1; cooldowns 21/18/15/12 s by level from docs/DOTA_MORPH_ABILITIES.md).
- Rules for the hands behind switches: shift to strength on the first hero damage; two enemy heroes in range with Waveform on cooldown -> walk back to the tower instead of last-hitting; never follow a creep past the river before 7:00.

