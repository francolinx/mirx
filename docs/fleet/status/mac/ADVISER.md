# Subway look-ahead adviser

| Metric | Result |
| --- | --- |
| Adviser calls | 51 (51 train-ahead + 0 middle) |
| Median end-to-end latency | 8189 ms |
| 90th-percentile end-to-end latency | 27800 ms |
| Median model API time | 7834 ms |
| Served models (adviser calls) | deepseek-v4p1-flash-1214-ultrafast: 44, kimi-k3p1-pro-ultrafast: 7 |
| Right advice at 2.0 s | 8/17 (47.1%); judged 17 |
| Right advice at 1.5 s | 10/17 (58.8%); judged 17 |
| Right advice at 1.0 s | 6/17 (35.3%); judged 17 |
| Middle clear-lane stay | not measured |
| Free-run trace disagreements | not measured: 0 comparable trace pairs under the permitted `runs/subway` tree |

Later-frame judge calls: **17**. Last refresh: 2026-12-20T19:01:22-05:00.

Timing uses exact pixel alignment to the death-frame timestamps. `ab9dee28fb` has an empty death-times sidecar and uses the marked two-second-window estimate. Right advice means the later-frame judge says the recommended lane would have avoided the crash; null/unclear is not counted as right. No free-run trace JSONL/JSON records were found under the permitted source tree, so disagreement and which side is right cannot be measured from traces.

## Integration decision

Thresholds are not met: median must be under 900 ms and more than 70% of the 1.5 s advice must be right. No loop-integration instructions are added.

## Train-ahead samples

| Run | Target | Actual | My lane | Blocker | Seconds | Free L/R | Best | Avoided? | Served | ms |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: | --- | --- | ---: |
| `84b5898f36` | -2.0 s | -1986 ms | 1 | train | 1.0 | True/False | 0 | yes: Left lane has a clear ramp approach; moving left avoids the center train. | deepseek-v4p1-flash-1214-ultrafast | 2416 |
| `84b5898f36` | -1.5 s | -1502 ms | 1 | train | 0.4 | False/True | 2 | yes: Right lane is visibly clear beside the center train. | deepseek-v4p1-flash-1214-ultrafast | 18880 |
| `84b5898f36` | -1.0 s | -995 ms | 1 | train | 0.8 | False/True | 2 | yes: Immediate move right reaches the open lane before the center-train impact. | kimi-k3p1-pro-ultrafast | 2658 |
| `290045bb30` | -2.0 s | -2001 ms | 2 | none | None | False/False | 2 | no: Staying in lane 2 matches the actual run, which ends in a crash. | deepseek-v4p1-flash-1214-ultrafast | 23712 |
| `290045bb30` | -1.5 s | -1506 ms | 2 | train | 0.2 | False/False | 0 | yes: Lane 0 has a clear, continuous red train roof leading through the tunnel. | deepseek-v4p1-flash-1214-ultrafast | 34949 |
| `290045bb30` | -1.0 s | -1012 ms | 2 | none | None | False/False | 2 | no: The runner stays in lane 2 and crashes immediately afterward. | deepseek-v4p1-flash-1214-ultrafast | 3008 |
| `a45b1481b3` | -2.0 s | -2000 ms | 2 | train | 2 | False/False | 0 | no: Lane 0 is occupied by the blue train right beside the runner; moving there crashes | deepseek-v4p1-flash-1214-ultrafast | 33727 |
| `a45b1481b3` | -1.5 s | -1507 ms | 1 | train | 1.0 | False/True | 2 | yes: Right lane 2 is clear; the crash later occurred in center lane 1 against the teal train | deepseek-v4p1-flash-1214-ultrafast | 2681 |
| `a45b1481b3` | -1.0 s | -1008 ms | 1 | train | 0.3 | False/True | 2 | no: Runner is already at the teal train with guard catching; too late to dodge | deepseek-v4p1-flash-1214-ultrafast | 6336 |
| `c15c7a7a07` | -2.0 s | -1986 ms | 1 | train | 1.0 | True/False | 0 | yes: Left lane is open; middle-lane train was still ~1s ahead, so an immediate move to lane 0 clears it, while later frames confirm the crash occurred in the middle lane. | deepseek-v4p1-flash-1214-ultrafast | 5737 |
| `c15c7a7a07` | -1.5 s | -1491 ms | 1 | train | 1.2 | True/False | 0 | yes: Left lane still clear with the train ~1.2s ahead; moving left would have completed before impact, and later frames show the middle-lane collision. | kimi-k3p1-pro-ultrafast | 3019 |
| `c15c7a7a07` | -1.0 s | -1011 ms | 1 | train | 0.2 | True/True | 0 | no: Character is already airborne against the train face with 0.2s to blocker; next frames show the crash tumble and Continue screen, so a lane change at that instant was too late. | deepseek-v4p1-flash-1214-ultrafast | 27508 |
| `c67035a5b7` | -2.0 s | -1988 ms | 1 | train | 0.5 | False/False | 0 | no: Left lane 0 is occupied by a train (visible beside player in later frames); moving left would collide with it, not avoid the crash. | deepseek-v4p1-flash-1214-ultrafast | 19926 |
| `c67035a5b7` | -1.5 s | -1496 ms | 1 | high barrier | 0.4 | False/True | 2 | yes: Right lane 2 is clear in later frames; the high barrier sits in lane 1 where the player crashed. | kimi-k3p1-pro-ultrafast | 5306 |
| `c67035a5b7` | -1.0 s | -985 ms | 1 | none | None | False/True | 1 | no: Staying in lane 1 keeps player on the red/white barrier; next frames show tumble and Continue screen (crash). | kimi-k3p1-pro-ultrafast | 2539 |
| `fda2bafe74` | -2.0 s | -2007 ms | 1 | none | None | False/False | 1 | yes: Center ramp was clear; the later crash was against the left train. | deepseek-v4p1-flash-1214-ultrafast | 14161 |
| `fda2bafe74` | -1.5 s | -1514 ms | 0 | train | 0.7 | False/True | 1 | yes: Moving to the open center lane would avoid the left-train impact. | deepseek-v4p1-flash-1214-ultrafast | 2739 |
| `fda2bafe74` | -1.0 s | -1017 ms | 1 | train | 0.3 | True/False | 0 | no: The runner was already colliding with the left train; a lane change was too late. | deepseek-v4p1-flash-1214-ultrafast | 13844 |
| `5c323d720c` | -2.0 s | -2008 ms | 1 | low barrier | 1.5 | False/False | 1 | no: best_lane 1 was staying; run ended in crash screen | deepseek-v4p1-flash-1214-ultrafast | 22466 |
| `5c323d720c` | -1.5 s | -1515 ms | 1 | train | 0.3 | True/True | 2 | yes: lane 2 was clear; moving right avoids the train ahead | deepseek-v4p1-flash-1214-ultrafast | 4049 |
| `5c323d720c` | -1.0 s | -998 ms | 1 | train | 0.5 | True/True | 2 | no: train already at player; crash screen immediately follows | deepseek-v4p1-flash-1214-ultrafast | 2467 |
| `8c7aa218e0` | -2.0 s | -1986 ms | 1 | low barrier | 1.5 | False/False | 1 | no: Staying in lane 1 (advice) led straight into the red/white barrier; later frames show the crash and Continue screen. | deepseek-v4p1-flash-1214-ultrafast | 8189 |
| `8c7aa218e0` | -1.5 s | -1496 ms | 1 | low barrier | 0.8 | False/False | 1 | no: Runner stayed in lane 1 at the barrier and crashed moments later; side lanes blocked, no avoidance. | deepseek-v4p1-flash-1214-ultrafast | 8709 |
| `8c7aa218e0` | -1.0 s | -988 ms | 1 | none | None | False/False | 1 | no: Runner already airborne onto the barrier in lane 1; later frames show the crash and Continue screen. | deepseek-v4p1-flash-1214-ultrafast | 7832 |
| `0806f53d9b` | -2.0 s | -1990 ms | 1 | high barrier | 0.9 | False/True | 2 | no: Right lane has a high barrier by the next sample, so moving there would still crash. | deepseek-v4p1-flash-1214-ultrafast | 7327 |
| `0806f53d9b` | -1.5 s | -1486 ms | 2 | high barrier | 0.6 | True/False | 1 | no: Lane 1 contains the large train directly ahead and is not an escape route. | deepseek-v4p1-flash-1214-ultrafast | 32355 |
| `0806f53d9b` | -1.0 s | -992 ms | 1 | train | 0.2 | False/True | 2 | no: The right lane still contains the striped high barrier beside the train. | deepseek-v4p1-flash-1214-ultrafast | 7428 |
| `f4f43779dd` | -2.0 s | -2011 ms | 0 | train | 1.2 | False/True | 1 | no: Recommended center lane is blocked by the train struck in later frames. | deepseek-v4p1-flash-1214-ultrafast | 18916 |
| `f4f43779dd` | -1.5 s | -1486 ms | 1 | train | 0.3 | False/False | 1 | no: Staying in the center lane leads directly into the train crash. | deepseek-v4p1-flash-1214-ultrafast | 17195 |
| `f4f43779dd` | -1.0 s | -1013 ms | 1 | train | 0.5 | False/True | 2 | yes: Right lane is visibly clear beside the center train causing the crash. | deepseek-v4p1-flash-1214-ultrafast | 2454 |
| `abca5cfbfb` | -2.0 s | -2005 ms | 2 | none | None | False/False | 2 | yes: Right lane was clear; the later crash occurred after moving onto the center train. | deepseek-v4p1-flash-1214-ultrafast | 3508 |
| `abca5cfbfb` | -1.5 s | -1507 ms | 1 | none | None | False/False | 1 | no: Staying in the center lane led directly into the train. | deepseek-v4p1-flash-1214-ultrafast | 10511 |
| `abca5cfbfb` | -1.0 s | -1006 ms | 1 | train | 0.4 | True/False | 0 | yes: The left lane was visibly clear beside the center train. | deepseek-v4p1-flash-1214-ultrafast | 14316 |
| `d5eb775633` | -2.0 s | -2001 ms | 2 | none | None | False/False | 2 | yes: Staying in right lane avoids the center-lane barrier; later frames show the crash occurred in the center lane. | deepseek-v4p1-flash-1214-ultrafast | 9599 |
| `d5eb775633` | -1.5 s | -1506 ms | 1 | high barrier | 0.6 | False/True | 2 | yes: Moving right avoids the center-lane high barrier; the actual run stayed center and crashed, while the right lane was clear. | deepseek-v4p1-flash-1214-ultrafast | 6465 |
| `d5eb775633` | -1.0 s | -997 ms | 1 | low barrier | 0.8 | False/True | 2 | yes: Moving right avoids the center-lane barrier; later frames show the crash in the center lane and the right lane open. | kimi-k3p1-pro-ultrafast | 4079 |
| `7c84718bca` | -2.0 s | -2002 ms | 1 | train | 2.0 | False/False | 0 | no: Left lane blocked by teal train; moving left would collide. | kimi-k3p1-pro-ultrafast | 3054 |
| `7c84718bca` | -1.5 s | -1502 ms | 1 | train | 0.1 | False/False | 1 | no: Staying center led onto the train roof and into the later tunnel crash. | deepseek-v4p1-flash-1214-ultrafast | 11188 |
| `7c84718bca` | -1.0 s | -989 ms | 1 | train | 0.1 | True/True | 0 | yes: Left lane is clear; moving left avoids the train-roof tunnel crash. | deepseek-v4p1-flash-1214-ultrafast | 27800 |
| `90fb8ec8fa` | -2.0 s | -2010 ms | 2 | none | None | False/False | 2 | yes: Runner on the teal train roof in lane 2; later frames show lane 2 clear while the crash was into the lane 1 train, so staying on the roof in lane 2 avoids it. | deepseek-v4p1-flash-1214-ultrafast | 10903 |
| `90fb8ec8fa` | -1.5 s | -1487 ms | 1 | train | 0.3 | False/True | 2 | yes: Lane 2 to the right is visibly open; crash was into the teal train in lane 1, so moving right would avoid it. | deepseek-v4p1-flash-1214-ultrafast | 29175 |
| `90fb8ec8fa` | -1.0 s | -1003 ms | 1 | train | 0.2 | False/True | 2 | yes: Right lane 2 still clear; runner hit the teal train in lane 1 moments later, so moving right avoids the crash. | deepseek-v4p1-flash-1214-ultrafast | 13871 |
| `2ce0911089` | -2.0 s | -1964 ms | 1 | none | None | False/False | 1 | yes: Staying in the clear center lane would avoid the later move into the right-side train. | deepseek-v4p1-flash-1214-ultrafast | 8070 |
| `2ce0911089` | -1.5 s | -1510 ms | 2 | train | 0.4 | True/False | 1 | yes: The left lane is visibly open, providing an escape from the train directly ahead. | deepseek-v4p1-flash-1214-ultrafast | 19821 |
| `2ce0911089` | -1.0 s | -1012 ms | 2 | train | 0.1 | True/False | 1 | no: The runner is already at the train with the guard behind; a lane change is too late. | deepseek-v4p1-flash-1214-ultrafast | 35471 |
| `51c85b47b2` | -2.0 s | -1984 ms | 1 | train | 1.2 | True/False | 0 | yes: Left lane is visibly clear; moving there bypasses the center train. | deepseek-v4p1-flash-1214-ultrafast | 2150 |
| `51c85b47b2` | -1.5 s | -1507 ms | 1 | train | 0.5 | False/False | 2 | no: Right lane has a red-white barrier ahead, so moving right would still crash. | deepseek-v4p1-flash-1214-ultrafast | 6195 |
| `51c85b47b2` | -1.0 s | -999 ms | 1 | train | 0.2 | False/False | 2 | no: Right lane remains blocked by the barrier, and the center train is already imminent. | deepseek-v4p1-flash-1214-ultrafast | 11416 |
| `07b67133a1` | -2.0 s | -1982 ms | 1 | train | 1.2 | False/False | 1 | no: Staying in lane 1 leads directly into the center barrier and crash. | kimi-k3p1-pro-ultrafast | 4298 |
| `07b67133a1` | -1.5 s | -1498 ms | 1 | train | 0.3 | False/False | 1 | no: Staying in lane 1 still hits the barrier immediately ahead. | deepseek-v4p1-flash-1214-ultrafast | 11885 |
| `07b67133a1` | -1.0 s | -1008 ms | 1 | train | 3 | False/True | 2 | no: Runner is already colliding with the center barrier; an immediate right move is too late. | deepseek-v4p1-flash-1214-ultrafast | 5232 |

## Middle-of-longest-runs samples

| Run | Position | Local lane | Local clear | Local free runs L/C/R | Adviser lane | Blocked | Best | Stay | Served | ms |
| --- | ---: | ---: | --- | --- | ---: | --- | ---: | --- | --- | ---: |
