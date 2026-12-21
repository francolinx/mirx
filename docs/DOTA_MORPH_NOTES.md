# DOTA_MORPH_NOTES (S-31/S-34/S-35 public Morphling games)

Updated 2026-12-20 03:38 from mirxdump parses (minutes 0-15; mirxdump is the small Go tool in scripts/linux/mirxdump, see its README; the raw dumps are not shipped).

## Opening shift and stat curve (S-35 item 1)

### 9156407107
| want | ts | agility | strength | damage | max hp |
| --- | --- | --- | --- | --- | --- |
| 0s | 102s | 33 | 16 | 45-54 | 520 |
| 60s | 102s | 33 | 16 | 45-54 | 520 |
| 120s | 137s | 33 | 16 | 48-57 | 580 |
| 180s | 171s | 33 | 16 | 48-57 | 580 |
| 300s | 307s | 45.2 | 10.8 | 60-69 | 460 |
| 600s | 614s | 59.6 | 10.399998 | 81-90 | 480 |
### 9156407655
| want | ts | agility | strength | damage | max hp |
| --- | --- | --- | --- | --- | --- |
| 0s | 137s | 45 | 4 | 60-69 | 340 |
| 60s | 137s | 45 | 4 | 60-69 | 340 |
| 120s | 137s | 45 | 4 | 60-69 | 340 |
| 180s | 171s | 45 | 4 | 61-70 | 360 |
| 300s | 307s | 43.2 | 12.8 | 59-68 | 520 |
| 600s | 614s | 66.8 | 10.199997 | 89-98 | 500 |
### 9156408245
| want | ts | agility | strength | damage | max hp |
| --- | --- | --- | --- | --- | --- |
| 0s | 137s | 33 | 16 | 45-54 | 520 |
| 60s | 137s | 33 | 16 | 45-54 | 520 |
| 120s | 137s | 33 | 16 | 45-54 | 520 |
| 180s | 171s | 48 | 1 | 65-74 | 320 |
| 300s | 307s | 43.2 | 12.799999 | 60-69 | 540 |
| 600s | 614s | 52.800007 | 24.2 | 75-84 | 780 |
- 9156422544: no Morphling entity lines
- 9156422820: no Morphling entity lines


## What they all do — first habits (plain words, S-35)
- **Opening / lane agility shift**: two of the three shift to the agility floor before or during the lane (9156407655: strength 4, agility 45, damage 60-69, max hp 340 at 0:00-2:00; 9156408245: strength 1, agility 48, damage 65-74, max hp 320 at 3:00) and hold it while farming; the third stays balanced until 3:00 then shifts to agility 45 / strength 11 by 5:00. By 10:00 all three are on agility: 60, 67, 53 (strength 10, 10, 24).
- **Back to strength when hurt / threatened**: at 5:00 all three sit at strength 11-13 (max hp 460-540) after early trades, then return to agility by 10:00.
- **Live in the hands now**: the S-29 shift loop holds agility when safe (shifts down to the strength floor) and strength only when hurt/threatened; the strength floor players use is 1-4 points (medians of the three games). Habits written 1, live in hands 1.

## Per-minute lane numbers from the combat log (S-35 item 3)

### 9156407107
- creep kills by Morphling per minute (enemy creeps = last hits, own creeps = denies): 0:0/0, 1:0/0, 2:0/0, 3:0/0, 4:4/0, 5:4/2, 6:0/0, 7:4/2, 8:5/0, 9:1/0, 10:7/0, 11:2/0, 12:3/0, 13:0/0, 14:1/0, 15:0/0
- Attribute Shift episodes: 77; STR held 60s, AGI held 66s; first 5: AGI 195-197s, STR 360-360s, STR 362-363s, STR 364-366s, STR 372-373s
### 9156407655
- creep kills by Morphling per minute (enemy creeps = last hits, own creeps = denies): 0:0/0, 1:0/0, 2:0/0, 3:0/0, 4:1/1, 5:1/6, 6:0/7, 7:0/3, 8:0/5, 9:0/2, 10:0/6, 11:1/8, 12:1/5, 13:0/4, 14:0/3, 15:0/0
- Attribute Shift episodes: 406; STR held 139s, AGI held 149s; first 5: AGI 128-131s, AGI 179-180s, AGI 229-230s, AGI 238-239s, STR 251-252s
### 9156408245
- creep kills by Morphling per minute (enemy creeps = last hits, own creeps = denies): 0:0/0, 1:0/0, 2:0/0, 3:0/0, 4:0/0, 5:1/2, 6:0/3, 7:0/1, 8:0/7, 9:0/2, 10:0/5, 11:0/0, 12:1/4, 13:0/1, 14:1/3, 15:0/0
- Attribute Shift episodes: 227; STR held 125s, AGI held 261s; first 5: AGI 146-225s, STR 246-248s, STR 248-249s, STR 252-253s, AGI 265-268s
### 9156422544
- creep kills by Morphling per minute (enemy creeps = last hits, own creeps = denies): 0:0/0, 1:0/0, 2:0/0, 3:0/0, 4:0/0, 5:0/8, 6:1/2, 7:1/8, 8:0/5, 9:0/3, 10:0/4, 11:0/6, 12:1/4, 13:0/2, 14:0/7, 15:0/0
- Attribute Shift episodes: 0; STR held 0s, AGI held 0s; first 5: 
### 9156422820
- creep kills by Morphling per minute (enemy creeps = last hits, own creeps = denies): 0:0/0, 1:0/0, 2:0/0, 3:0/0, 4:0/1, 5:4/7, 6:2/7, 7:0/6, 8:0/5, 9:1/3, 10:1/4, 11:0/0, 12:0/3, 13:0/1, 14:0/1, 15:0/0
- Attribute Shift episodes: 0; STR held 0s, AGI held 0s; first 5: 

## Per-minute lane numbers, side-corrected (S-36 item 1)

### 9156407107
- last hits per minute: 0:0, 1:0, 2:0, 3:0, 4:4, 5:4, 6:0, 7:4, 8:5, 9:1, 10:7, 11:2, 12:3, 13:0, 14:1, 15:0  (5:00 total 4, 10:00 total 18)
- denies per minute: 0:0, 1:0, 2:0, 3:0, 4:0, 5:2, 6:0, 7:2, 8:0, 9:0, 10:0, 11:0, 12:0, 13:0, 14:0, 15:0
- hero kills by Morphling (ts s, victim): 711s abaddon
- Morphling deaths (ts s, killer): 468s queenofpain, 809s queenofpain, 868s nyx_assassin
### 9156407655
- last hits per minute: 0:0, 1:0, 2:0, 3:0, 4:1, 5:1, 6:0, 7:0, 8:0, 9:0, 10:0, 11:1, 12:1, 13:0, 14:0, 15:0  (5:00 total 1, 10:00 total 2)
- denies per minute: 0:0, 1:0, 2:0, 3:0, 4:1, 5:6, 6:7, 7:3, 8:5, 9:2, 10:6, 11:8, 12:5, 13:4, 14:3, 15:0
- hero kills by Morphling (ts s, victim): none
- Morphling deaths (ts s, killer): none
### 9156408245
- last hits per minute: 0:0, 1:0, 2:0, 3:0, 4:0, 5:1, 6:0, 7:0, 8:0, 9:0, 10:0, 11:0, 12:1, 13:0, 14:1, 15:0  (5:00 total 0, 10:00 total 1)
- denies per minute: 0:0, 1:0, 2:0, 3:0, 4:0, 5:2, 6:3, 7:1, 8:7, 9:2, 10:5, 11:0, 12:4, 13:1, 14:3, 15:0
- hero kills by Morphling (ts s, victim): none
- Morphling deaths (ts s, killer): 330s visage, 389s visage, 758s visage
### 9156422544
- last hits per minute: 0:0, 1:0, 2:0, 3:0, 4:0, 5:0, 6:1, 7:1, 8:0, 9:0, 10:0, 11:0, 12:1, 13:0, 14:0, 15:0  (5:00 total 0, 10:00 total 2)
- denies per minute: 0:0, 1:0, 2:0, 3:0, 4:0, 5:8, 6:2, 7:8, 8:5, 9:3, 10:4, 11:6, 12:4, 13:2, 14:7, 15:0
- hero kills by Morphling (ts s, victim): 385s rubick, 554s rubick, 640s skywrath_mage, 851s skywrath_mage, 870s skeleton_king
- Morphling deaths (ts s, killer): none
### 9156422820
- last hits per minute: 0:0, 1:0, 2:0, 3:0, 4:0, 5:4, 6:2, 7:0, 8:0, 9:1, 10:1, 11:0, 12:0, 13:0, 14:0, 15:0  (5:00 total 0, 10:00 total 7)
- denies per minute: 0:0, 1:0, 2:0, 3:0, 4:1, 5:7, 6:7, 7:6, 8:5, 9:3, 10:4, 11:0, 12:3, 13:1, 14:1, 15:0
- hero kills by Morphling (ts s, victim): 428s winter_wyvern
- Morphling deaths (ts s, killer): 687s winter_wyvern, 789s spirit_breaker

## Plain-word habits from the 5 public Morphling games (S-36 item 1)

- 9156407107: denies per minute 0:0, 1:0, 2:0, 3:0, 4:0, 5:2, 6:0, 7:2, 8:0, 9:0, 10:0 -> 0 at 5:00, 4 at 10:00
- 9156407655: denies per minute 0:0, 1:0, 2:0, 3:0, 4:1, 5:6, 6:7, 7:3, 8:5, 9:2, 10:7 -> 1 at 5:00, 24 at 10:00
- 9156408245: denies per minute 0:0, 1:0, 2:0, 3:0, 4:0, 5:2, 6:3, 7:1, 8:7, 9:2, 10:5 -> 0 at 5:00, 15 at 10:00
- 9156422544: denies per minute 0:0, 1:0, 2:0, 3:0, 4:0, 5:8, 6:2, 7:8, 8:5, 9:3, 10:4 -> 0 at 5:00, 26 at 10:00
- 9156422820: denies per minute 0:0, 1:0, 2:0, 3:0, 4:1, 5:7, 6:7, 7:6, 8:5, 9:3, 10:4 -> 1 at 5:00, 29 at 10:00

**Habits**:
- Opening agility shift: two of three shift to the agility floor (strength 1-4, agility 45-48, damage 60-74, max hp 320-340) before or during the lane for last-hit damage; the third joins by 5:00. All three are back on agility by 10:00 (agility 53-67).
- Shift episodes: short strength bursts (1-5 s each) after taking damage, then back to agility; longest strength holds ~125 s total in a game, agility holds 260+ s.
- Last-hit pace bar: 9156407107: 0 at 5:00, 4 at 10:00, 9156407655: 1 at 5:00, 24 at 10:00, 9156408245: 0 at 5:00, 15 at 10:00, 9156422544: 0 at 5:00, 26 at 10:00, 9156422820: 1 at 5:00, 29 at 10:00.
- Kills in the first 15 min: Waveform onto the target, Adaptive Strike, right-click chase (e.g. 9156422544 kills at 385, 554, 640, 851, 870 s).

## Re-zeroed at the horn (S-37/S-38)

### 9156407107 (horn at replay ts 205.3 s)
- last hits/min (badguys creeps): 0:1, 1:5, 2:2, 3:2, 4:3, 5:4, 6:4, 7:6, 8:2, 9:1, 10:1 -> 3:00 8, 5:00 13, 10:00 30
- denies/min (goodguys creeps): 0:0, 1:1, 2:1, 3:0, 4:2, 5:0, 6:0, 7:0, 8:0, 9:0, 10:0
- deaths of Morphling after the horn (s, killer): 263s queenofpain, 604s queenofpain, 663s nyx_assassin
### 9156407655 (horn at replay ts 240.4 s)
- last hits/min (badguys creeps): 0:1, 1:1, 2:0, 3:0, 4:0, 5:0, 6:0, 7:1, 8:1, 9:0, 10:0 -> 3:00 2, 5:00 2, 10:00 4
- denies/min (goodguys creeps): 0:1, 1:6, 2:7, 3:3, 4:5, 5:2, 6:6, 7:8, 8:5, 9:4, 10:3
- deaths of Morphling after the horn (s, killer): none
### 9156408245 (horn at replay ts 251.2 s)
- last hits/min (badguys creeps): 0:0, 1:1, 2:0, 3:0, 4:0, 5:0, 6:0, 7:1, 8:0, 9:1, 10:0 -> 3:00 1, 5:00 1, 10:00 3
- denies/min (goodguys creeps): 0:1, 1:2, 2:2, 3:2, 4:7, 5:2, 6:4, 7:0, 8:4, 9:4, 10:0
- deaths of Morphling after the horn (s, killer): 79s visage, 138s visage, 508s visage
### 9156422544 (horn at replay ts 259.5 s)
- last hits/min (badguys creeps): 0:0, 1:0, 2:2, 3:0, 4:0, 5:0, 6:0, 7:1, 8:0, 9:0, 10:0 -> 3:00 2, 5:00 2, 10:00 3
- denies/min (goodguys creeps): 0:3, 1:6, 2:5, 3:6, 4:4, 5:5, 6:3, 7:7, 8:3, 9:2, 10:5
- deaths of Morphling after the horn (s, killer): none
### 9156422820 (horn at replay ts 241.1 s)
- last hits/min (badguys creeps): 0:0, 1:4, 2:2, 3:0, 4:0, 5:1, 6:1, 7:0, 8:0, 9:0, 10:0 -> 3:00 6, 5:00 6, 10:00 8
- denies/min (goodguys creeps): 0:1, 1:8, 2:6, 3:6, 4:5, 5:3, 6:4, 7:0, 8:3, 9:1, 10:1
- deaths of Morphling after the horn (s, killer): 446s winter_wyvern, 549s spirit_breaker

## Corrected labels: last hits = goodguys creeps, denies = badguys (Dire-side Morphlings), horn-zeroed

- 9156407107: last hits/min 0:0, 1:1, 2:1, 3:0, 4:2, 5:0, 6:0, 7:0, 8:0, 9:0, 10:0 -> 3:00 2, 5:00 4, 10:00 4; denies total 31
- 9156407655: last hits/min 0:1, 1:6, 2:7, 3:3, 4:5, 5:2, 6:6, 7:8, 8:5, 9:4, 10:3 -> 3:00 14, 5:00 22, 10:00 47; denies total 4
- 9156408245: last hits/min 0:1, 1:2, 2:2, 3:2, 4:7, 5:2, 6:4, 7:0, 8:4, 9:4, 10:0 -> 3:00 5, 5:00 14, 10:00 28; denies total 3
- 9156422544: last hits/min 0:3, 1:6, 2:5, 3:6, 4:4, 5:5, 6:3, 7:7, 8:3, 9:2, 10:5 -> 3:00 14, 5:00 24, 10:00 44; denies total 3
- 9156422820: last hits/min 0:1, 1:8, 2:6, 3:6, 4:5, 5:3, 6:4, 7:0, 8:3, 9:1, 10:1 -> 3:00 15, 5:00 26, 10:00 37; denies total 8

## Kill set-ups from the public replays (S-37 item 4): 10 s before each Morphling hero kill

### 9156407107
- kill abaddon at replay ts 712s: abilities in 10 s before ['morphling_morph_str', 'morphling_morph_str', 'morphling_morph_str', 'morphling_morph_str', 'morphling_waveform'], damage dealt 297
### 9156422544
- kill rubick at replay ts 386s: abilities in 10 s before ['morphling_adaptive_strike_agi'], damage dealt 214
- kill rubick at replay ts 555s: abilities in 10 s before ['morphling_morph_str', 'morphling_morph_str', 'morphling_waveform', 'morphling_adaptive_strike_agi'], damage dealt 614
- kill skywrath_mage at replay ts 640s: abilities in 10 s before ['morphling_waveform', 'morphling_adaptive_strike_agi', 'morphling_morph_str'], damage dealt 1051
- kill skywrath_mage at replay ts 851s: abilities in 10 s before ['morphling_adaptive_strike_agi', 'morphling_morph_str', 'morphling_morph_str', 'morphling_waveform', 'morphling_morph_str'], damage dealt 0
- kill skeleton_king at replay ts 871s: abilities in 10 s before ['morphling_adaptive_strike_agi'], damage dealt 0
### 9156422820
- kill winter_wyvern at replay ts 428s: abilities in 10 s before ['morphling_waveform'], damage dealt 587

## Death review from the public replays (S-38/S-40)

### 9156407107: 3 Morphling deaths after the horn
- Death 1 at 263 s after the horn (killer: queenofpain); main damage: abaddon 756, queenofpain 453, creep_badguys_melee 106, creep_badguys_ranged 16; last hits before: 6
- Death 2 at 604 s after the horn (killer: queenofpain); main damage: queenofpain 132; last hits before: 1
- Death 3 at 663 s after the horn (killer: nyx_assassin); main damage: ; last hits before: 1
### 9156407655: 0 Morphling deaths after the horn
### 9156408245: 3 Morphling deaths after the horn
- Death 1 at 79 s after the horn (killer: visage); main damage: visage 687, windrunner 167, creep_goodguys_melee 64; last hits before: 1
- Death 2 at 138 s after the horn (killer: visage); main damage: visage 710, windrunner 194, creep_goodguys_ranged 41; last hits before: 5
- Death 3 at 508 s after the horn (killer: visage); main damage: windrunner 351, visage 213, creep_goodguys_melee 75, creep_goodguys_ranged 29; last hits before: 5
### 9156422544: 0 Morphling deaths after the horn
### 9156422820: 2 Morphling deaths after the horn
- Death 1 at 446 s after the horn (killer: winter_wyvern); main damage: winter_wyvern 523, creep_goodguys_melee 67, npc_dota_goodguys_tower1_top 48, npc; last hits before: 4
- Death 2 at 549 s after the horn (killer: spirit_breaker); main damage: winter_wyvern 374, npc_dota_neutral_tadpole 76, npc_dota_neutral_harpy_scout 62,; last hits before: 3

**What it says**: deaths come from enemy mid + support burst while the player was toggling strength late (e.g. 9156408245 deaths 1-2: Visage + Windrunner 687-710 damage in the last 60 s, strength toggles in the final 3-5 s, 1-5 last hits before). To-be: shift strength as soon as the first hero damage lands (our S-29 rule: lost > 15% in 2 s), stay at the river hold point without the wave, keep Waveform as the exit.

## S-41 offline test table (from the public replay combat logs)

Rule (a) strength on first hero damage: a 2 s window with > 15% max-health hero/tower damage before the death. Rule (b): two or more distinct enemy heroes damaging him within 10 s before the death with Waveform cast < 21 s earlier (on cooldown). Rule (c) needs positions (not in the dumps; covered by the ladder test).

| game | death (s after horn) | killer | (a) fires at (s before death) | (b) two heroes + WF cd |
| --- | --- | --- | --- | --- |
| 9156407107 | 263 | queenofpain | 9.0 | no (2 heroes, wf ready) |
| 9156407107 | 604 | queenofpain | not in 60 s | no (0 heroes, wf ready) |
| 9156407107 | 663 | nyx_assassin | not in 60 s | no (0 heroes, wf cd) |
| 9156408245 | 79 | visage | 40.5 | yes |
| 9156408245 | 138 | visage | 59.4 | yes |
| 9156408245 | 508 | visage | 53.9 | no (2 heroes, wf ready) |
| 9156422820 | 446 | winter_wyvern | 59.0 | no (1 heroes, wf cd) |
| 9156422820 | 549 | spirit_breaker | 4.3 | no (2 heroes, wf ready) |

