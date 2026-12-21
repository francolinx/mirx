# Subway look-ahead adviser

| Metric | Result |
| --- | --- |
| Adviser calls | 174 (174 train-ahead + 0 middle) |
| Median end-to-end latency | 10903 ms |
| 90th-percentile end-to-end latency | 41149 ms |
| Median model API time | 10353 ms |
| Served models (adviser calls) | deepseek-v4p1-flash-1214-ultrafast: 152, kimi-k3p1-pro-ultrafast: 24 |
| Right advice at 2.0 s | 29/58 (50.0%); judged 56 |
| Right advice at 1.5 s | 30/58 (51.7%); judged 56 |
| Right advice at 1.0 s | 26/58 (44.8%); judged 55 |
| Middle clear-lane stay | not measured |
| Free-run trace disagreements | not measured: 0 comparable trace pairs under the permitted `runs/subway` tree |

Later-frame judge calls: **58**. Last refresh: 2026-12-20T19:11:53-05:00.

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
| `35eed66734` | -2.0 s | -2005 ms | 1 | train | 1.5 | False/True | 2 | yes: Right lane clear in sample; later frames show crash in middle lane against center train, so moving right would have avoided it. | deepseek-v4p1-flash-1214-ultrafast | 2387 |
| `35eed66734` | -1.5 s | -1511 ms | 1 | train | 0.3 | True/False | 0 | no: Purple train directly ahead in lane 1 and blue snow-topped train on left edge; moving left would not have avoided the crash, which followed in the middle lane. | deepseek-v4p1-flash-1214-ultrafast | 60389 |
| `35eed66734` | -1.0 s | -996 ms | 1 | train | 0.5 | True/False | 0 | no: Collision already underway in sample (guard grabbing runner, dog present); Continue screen follows, so any lane move is too late. | deepseek-v4p1-flash-1214-ultrafast | 3730 |
| `7c84718bca` | -2.0 s | -2002 ms | 1 | train | 2.0 | False/False | 0 | no: Left lane blocked by teal train; moving left would collide. | kimi-k3p1-pro-ultrafast | 3054 |
| `7c84718bca` | -1.5 s | -1502 ms | 1 | train | 0.1 | False/False | 1 | no: Staying center led onto the train roof and into the later tunnel crash. | deepseek-v4p1-flash-1214-ultrafast | 11188 |
| `7c84718bca` | -1.0 s | -989 ms | 1 | train | 0.1 | True/True | 0 | yes: Left lane is clear; moving left avoids the train-roof tunnel crash. | deepseek-v4p1-flash-1214-ultrafast | 27800 |
| `90fb8ec8fa` | -2.0 s | -2010 ms | 2 | none | None | False/False | 2 | yes: Runner on the teal train roof in lane 2; later frames show lane 2 clear while the crash was into the lane 1 train, so staying on the roof in lane 2 avoids it. | deepseek-v4p1-flash-1214-ultrafast | 10903 |
| `90fb8ec8fa` | -1.5 s | -1487 ms | 1 | train | 0.3 | False/True | 2 | yes: Lane 2 to the right is visibly open; crash was into the teal train in lane 1, so moving right would avoid it. | deepseek-v4p1-flash-1214-ultrafast | 29175 |
| `90fb8ec8fa` | -1.0 s | -1003 ms | 1 | train | 0.2 | False/True | 2 | yes: Right lane 2 still clear; runner hit the teal train in lane 1 moments later, so moving right avoids the crash. | deepseek-v4p1-flash-1214-ultrafast | 13871 |
| `813d8ba3cd` | -2.0 s | -2019 ms | 1 | train | 1.5 | True/False | 0 | no: Lane 0 had a blue train ahead (alongside runner by -1500 ms), so moving left would have hit it; run ends on Continue screen. | deepseek-v4p1-flash-1214-ultrafast | 2595 |
| `813d8ba3cd` | -1.5 s | -1511 ms | 1 | train | 0.5 | False/False | 1 | no: Advice was to stay in lane 1; center train is directly ahead and later frames show the crash/Continue screen. | deepseek-v4p1-flash-1214-ultrafast | 10927 |
| `813d8ba3cd` | -1.0 s | -1015 ms | 1 | train | 0.2 | True/True | 2 | no: Runner is already in crash pose against the center train (0.2 s to blocker) with a train at the right edge; game-over frames follow. | deepseek-v4p1-flash-1214-ultrafast | 7983 |
| `2ce0911089` | -2.0 s | -1964 ms | 1 | none | None | False/False | 1 | yes: Staying in the clear center lane would avoid the later move into the right-side train. | deepseek-v4p1-flash-1214-ultrafast | 8070 |
| `2ce0911089` | -1.5 s | -1510 ms | 2 | train | 0.4 | True/False | 1 | yes: The left lane is visibly open, providing an escape from the train directly ahead. | deepseek-v4p1-flash-1214-ultrafast | 19821 |
| `2ce0911089` | -1.0 s | -1012 ms | 2 | train | 0.1 | True/False | 1 | no: The runner is already at the train with the guard behind; a lane change is too late. | deepseek-v4p1-flash-1214-ultrafast | 35471 |
| `51c85b47b2` | -2.0 s | -1984 ms | 1 | train | 1.2 | True/False | 0 | yes: Left lane is visibly clear; moving there bypasses the center train. | deepseek-v4p1-flash-1214-ultrafast | 2150 |
| `51c85b47b2` | -1.5 s | -1507 ms | 1 | train | 0.5 | False/False | 2 | no: Right lane has a red-white barrier ahead, so moving right would still crash. | deepseek-v4p1-flash-1214-ultrafast | 6195 |
| `51c85b47b2` | -1.0 s | -999 ms | 1 | train | 0.2 | False/False | 2 | no: Right lane remains blocked by the barrier, and the center train is already imminent. | deepseek-v4p1-flash-1214-ultrafast | 11416 |
| `aa40434fd5` | -2.0 s | -1997 ms | 1 | train | 0.9 | False/True | 2 | no: The right lane is also occupied by a train in the following frame. | deepseek-v4p1-flash-1214-ultrafast | 19102 |
| `aa40434fd5` | -1.5 s | -1490 ms | 1 | train | 0.3 | False/False | 1 | no: Staying in the center lane leads directly into the train ahead. | deepseek-v4p1-flash-1214-ultrafast | 26925 |
| `aa40434fd5` | -1.0 s | -1005 ms | 1 | train | 0.2 | False/False | 1 | no: The runner is already colliding with the center-lane train. | deepseek-v4p1-flash-1214-ultrafast | 55481 |
| `07b67133a1` | -2.0 s | -1982 ms | 1 | train | 1.2 | False/False | 1 | no: Staying in lane 1 leads directly into the center barrier and crash. | kimi-k3p1-pro-ultrafast | 4298 |
| `07b67133a1` | -1.5 s | -1498 ms | 1 | train | 0.3 | False/False | 1 | no: Staying in lane 1 still hits the barrier immediately ahead. | deepseek-v4p1-flash-1214-ultrafast | 11885 |
| `07b67133a1` | -1.0 s | -1008 ms | 1 | train | 3 | False/True | 2 | no: Runner is already colliding with the center barrier; an immediate right move is too late. | deepseek-v4p1-flash-1214-ultrafast | 5232 |
| `8c00fd3449` | -2.0 s | -2007 ms | 0 | train | 1.2 | False/False | 1 | yes: Center lane has a ramp and coin trail leading over the train, providing a safe route. | deepseek-v4p1-flash-1214-ultrafast | 65012 |
| `8c00fd3449` | -1.5 s | -1492 ms | 1 | train | 0.5 | True/False | 0 | yes: Left lane is visibly clear beside the train directly ahead. | deepseek-v4p1-flash-1214-ultrafast | 32924 |
| `8c00fd3449` | -1.0 s | -999 ms | 1 | train | 0.2 | True/True | 0 | unclear: Left lane appears clear, but impact is imminent and later frames only show the crash screen. | deepseek-v4p1-flash-1214-ultrafast | 20992 |
| `e6acf41269` | -2.0 s | -1988 ms | 2 | none | None | False/False | 2 | no: Staying in lane 2 runs into the teal train shown in that lane 0.1s ahead at the -1500ms frame; the run ends crashed. | deepseek-v4p1-flash-1214-ultrafast | 3237 |
| `e6acf41269` | -1.5 s | -1492 ms | 2 | train | 0.1 | True/False | 1 | no: Moving to lane 1 leads straight into the teal train ahead in lane 1 at -1000ms; the run crashes there (Continue screen follows). | deepseek-v4p1-flash-1214-ultrafast | 71268 |
| `e6acf41269` | -1.0 s | -986 ms | 1 | train | 0.3 | False/True | 2 | no: Runner is already at the teal train in lane 1 at -1000ms and the game-over screen shows the same score 237; crash is immediate, too late to switch right. | deepseek-v4p1-flash-1214-ultrafast | 47199 |
| `ac7260457c` | -2.0 s | -1995 ms | 2 | train | 1.2 | True/False | 1 | no: Later frames show the teal container sits in the center lane (1); moving left from the clear right lane put the runner directly behind it, and it crashed into it. | deepseek-v4p1-flash-1214-ultrafast | 15585 |
| `ac7260457c` | -1.5 s | -1506 ms | 1 | train | 0.4 | False/True | 2 | yes: The runner was already in the container's center lane and crashed; the right lane (2) stayed clear in later frames, so moving right would have passed the container. | deepseek-v4p1-flash-1214-ultrafast | 43257 |
| `ac7260457c` | -1.0 s | -984 ms | 2 | train | 0.2 | True/False | 1 | no: The container occupies lane 1; later frames show the runner sliding left and hitting the container's rear-left corner, so moving to lane 1 does not avoid the crash. | deepseek-v4p1-flash-1214-ultrafast | 15327 |
| `359a40f1a3` | -2.0 s | -2007 ms | 1 | low barrier | 1 | True/False | 0 | no: Later frames show lane 0 was blocked by a train by -1000; the run still ended in a crash. | deepseek-v4p1-flash-1214-ultrafast | 3834 |
| `359a40f1a3` | -1.5 s | -1502 ms | 0 | none | None | False/True | 0 | no: Staying in lane 0 would meet the train blocking the left lane by -1000; later frames end in Continue. | deepseek-v4p1-flash-1214-ultrafast | 2672 |
| `359a40f1a3` | -1.0 s | -991 ms | 1 | train | 0.1 | False/False | 1 | no: best_lane equals my_lane; later frames show collision and the Continue screen. | deepseek-v4p1-flash-1214-ultrafast | 23550 |
| `0723b59302` | -2.0 s | -2005 ms | 1 | none | None | False/False | 1 | no: Staying in lane 1 leads into the central barrier/train and the recorded crash. | deepseek-v4p1-flash-1214-ultrafast | 7708 |
| `0723b59302` | -1.5 s | -1516 ms | 1 | train | 1.2 | False/False | 1 | no: The central lane remains blocked ahead; the runner crashes without changing lanes. | kimi-k3p1-pro-ultrafast | 3845 |
| `0723b59302` | -1.0 s | -984 ms | 1 | high barrier | 2.5 | False/False | 1 | no: The runner hits the central high barrier almost immediately in the next frame. | deepseek-v4p1-flash-1214-ultrafast | 53809 |
| `119addea10` | -2.0 s | -1996 ms | 2 | train | 1.4 | True/False | 1 | no: Runner shifted to lane 1 (seen at -1500) and the run still ended in a crash (continue screen). | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast | 36634 |
| `119addea10` | -1.5 s | -1502 ms | 1 | none | None | False/False | 1 | no: Stayed in lane 1 squeezed between blue and teal trains; crashed shortly after -1000. | deepseek-v4p1-flash-1214-ultrafast | 30763 |
| `119addea10` | -1.0 s | -999 ms | 1 | none | None | False/False | 1 | no: Stayed in lane 1; later frames show crash/continue screen, so staying did not avoid it. | deepseek-v4p1-flash-1214-ultrafast | 13939 |
| `7d02f040ff` | -2.0 s | -2004 ms | 0 | train | 1.6 | False/True | 1 | yes: Later frames show crash into red train in lane 0 while right lane stays clear. | deepseek-v4p1-flash-1214-ultrafast | 57438 |
| `7d02f040ff` | -1.5 s | -1494 ms | 0 | train | 1.5 | False/True | 1 | yes: Train remains ahead in lane 0; later frames show collision there and right lane open. | kimi-k3p1-pro-ultrafast | 4904 |
| `7d02f040ff` | -1.0 s | -984 ms | 0 | train | 0.3 | False/True | 1 | yes: Later frames show train collision in lane 0; right lane is clear and 0.3s permits lane change. | deepseek-v4p1-flash-1214-ultrafast | 33866 |
| `f8893266ea` | -2.0 s | -2003 ms | 2 | none | None | False/False | 2 | yes: Stayed in clear right lane 2 while the train was in the middle lane; the crash occurred after moving into lane 1. | deepseek-v4p1-flash-1214-ultrafast | 3101 |
| `f8893266ea` | -1.5 s | -1505 ms | 1 | none | None | False/False | 1 | no: Staying in lane 1 led into the teal train, and the run ended on the crash/Continue screen. | deepseek-v4p1-flash-1214-ultrafast | 62445 |
| `f8893266ea` | -1.0 s | -1010 ms | 1 | train | 0.2 | False/True | 2 | yes: Lane 1 was blocked by the train about 0.2s ahead; moving to the free right lane 2 would have avoided it. | deepseek-v4p1-flash-1214-ultrafast | 14621 |
| `40af90b103` | -2.0 s | -1984 ms | 2 | none | None | False/False | 2 | yes: Staying in the open right lane would avoid the later center-lane train collision. | kimi-k3p1-pro-ultrafast | 2813 |
| `40af90b103` | -1.5 s | -1506 ms | 1 | train | 0.3 | False/True | 2 | yes: Moving to the visibly open right lane would clear the center train ahead. | deepseek-v4p1-flash-1214-ultrafast | 16780 |
| `40af90b103` | -1.0 s | -993 ms | 1 | train | 0.2 | False/True | 2 | yes: The right lane remains open beside the center train that caused the crash. | kimi-k3p1-pro-ultrafast | 3350 |
| `be58eb7dc4` | -2.0 s | -1989 ms | 1 | train | 1.2 | False/True | 2 | yes: Right lane was visibly clear while the center train blocked the runner's path. | kimi-k3p1-pro-ultrafast | 2901 |
| `be58eb7dc4` | -1.5 s | -1487 ms | 1 | train | 0.1 | True/True | 2 | yes: An immediate move to the clear right lane would bypass the center train hit later. | deepseek-v4p1-flash-1214-ultrafast | 34020 |
| `be58eb7dc4` | -1.0 s | -1014 ms | 1 | train | 0.6 | True/True | 2 | yes: The crash was head-on into the center train; the right lane remained visibly clear. | kimi-k3p1-pro-ultrafast | 4118 |
| `06bd70ba11` | -2.0 s | -1990 ms | 1 | train | 0.8 | False/True | 2 | yes: Right lane 2 was clear of the center train; moving right avoids the later center-lane crash. | deepseek-v4p1-flash-1214-ultrafast | 7906 |
| `06bd70ba11` | -1.5 s | -1487 ms | 0 | none | None | False/False | 0 | yes: Staying in left lane 0 passes beside the center train; crash followed only after moving into center lane. | deepseek-v4p1-flash-1214-ultrafast | 2852 |
| `06bd70ba11` | -1.0 s | -1013 ms | 1 | train | 0.1 | True/True | 2 | no: Runner is already at the train with 0.1s to impact; moving to lane 2 then is too late before the crash/continue screen. | deepseek-v4p1-flash-1214-ultrafast | 7679 |
| `db3e5bc6f3` | -2.0 s | -1991 ms | 2 | none | None | False/False | 2 | yes: Right lane was clear; staying there avoids the center-train collision. | deepseek-v4p1-flash-1214-ultrafast | 3364 |
| `db3e5bc6f3` | -1.5 s | -1499 ms | 1 | train | 0.3 | False/True | 2 | yes: An immediate move onto the clear right track avoids the train directly ahead. | deepseek-v4p1-flash-1214-ultrafast | 16624 |
| `db3e5bc6f3` | -1.0 s | -992 ms | 1 | train | 0.3 | False/True | 2 | yes: The right lane remains open beside the blocking train, allowing the collision to be avoided. | deepseek-v4p1-flash-1214-ultrafast | 25146 |
| `1046e2621a` | -2.0 s | -2002 ms | 1 | train | 1.0 | False/True | 2 | yes: Right lane was visibly clear; the crash occurred on the center train. | deepseek-v4p1-flash-1214-ultrafast | 26389 |
| `1046e2621a` | -1.5 s | -1509 ms | 1 | train | 0.9 | False/True | 2 | yes: An immediate move right would leave the blocked center lane for the open track. | deepseek-v4p1-flash-1214-ultrafast | 33781 |
| `1046e2621a` | -1.0 s | -1017 ms | 1 | train | 0.2 | False/True | 2 | yes: Right lane remained clear beside the center train, with enough space for an immediate lane change. | deepseek-v4p1-flash-1214-ultrafast | 41871 |
| `9fc777389b` | -2.0 s | -2004 ms | 1 | train | 1.5 | False/False | 1 | no: best_lane 1 equals my_lane and the center lane is blocked; staying hits the train ahead, and later frames show the crash. | deepseek-v4p1-flash-1214-ultrafast | 16137 |
| `9fc777389b` | -1.5 s | -1494 ms | 2 | train | 1.2 | True/False | 1 | no: Moving to lane 1 enters the teal train's lane; later frames show the crash at that train in lane 1. | kimi-k3p1-pro-ultrafast | 3352 |
| `9fc777389b` | -1.0 s | -1016 ms | 1 | train | 0.3 | False/True | 2 | yes: Lane 2 is free; the crash occurs at the teal train in lane 1, so moving right would avoid it. | deepseek-v4p1-flash-1214-ultrafast | 3733 |
| `528e4c5078` | -2.0 s | -1988 ms | 0 | train | 1.2 | False/True | 1 | yes: Right lane/adjacent snow-roofed car is passable; later frames show lane 1 clear and crash only in lane 0 at the teal train. | kimi-k3p1-pro-ultrafast | 3228 |
| `528e4c5078` | -1.5 s | -1508 ms | 0 | train | 0.4 | False/True | 1 | yes: Teal train blocks lane 0 ahead; lane 1 on right is clear, and later frames show crash in lane 0 with right lane open. | deepseek-v4p1-flash-1214-ultrafast | 20220 |
| `528e4c5078` | -1.0 s | -993 ms | 0 | train | 0.2 | False/True | 1 | yes: Teal train is immediately ahead in lane 0; lane 1 is clear in later frames, so an immediate right move avoids it. | deepseek-v4p1-flash-1214-ultrafast | 18505 |
| `a98da50881` | -2.0 s | -2010 ms | 2 | none | None | False/False | 2 | unclear: Later frames are only the Continue/crash dialog; no footage of the run staying in lane 2, so counterfactual outcome is unseen. | deepseek-v4p1-flash-1214-ultrafast | 2556 |
| `a98da50881` | -1.5 s | -1516 ms | 1 | train | 0.7 | False/True | 2 | unclear: Later frames show only the Continue crash dialog; no post-move frames showing whether shifting to lane 2 would have been clear. | deepseek-v4p1-flash-1214-ultrafast | 5874 |
| `a98da50881` | -1.0 s | -985 ms | 1 | train | 0.4 | True/False | 0 | unclear: Crash dialog follows immediately after this sample; no frames showing whether moving to lane 0 would have avoided the crash. | deepseek-v4p1-flash-1214-ultrafast | 4075 |
| `ccddae3a4d` | -2.0 s | -2017 ms | 1 | none | None | False/True | 1 | no: best_lane 1 equals my_lane 1; staying in the center lane led to the crash shown in the later Continue/game-over frames. | deepseek-v4p1-flash-1214-ultrafast | 24144 |
| `ccddae3a4d` | -1.5 s | -1488 ms | 1 | train | 0.4 | False/True | 2 | yes: advised moving to free right lane 2; later frames show the crash was the center-lane teal train, so lane 2 would have avoided it. | deepseek-v4p1-flash-1214-ultrafast | 22529 |
| `ccddae3a4d` | -1.0 s | -994 ms | 1 | train | 0.2 | False/True | 2 | yes: advised moving to free right lane 2 just before the center-lane train; the crash occurred in lane 1, so an immediate right move avoids it. | deepseek-v4p1-flash-1214-ultrafast | 34700 |
| `25f27eaf89` | -2.0 s | -1997 ms | 1 | train | 0.5 | False/False | 1 | no: Staying in lane 1 runs into the train directly ahead; later frames show the crash/continue screen. | deepseek-v4p1-flash-1214-ultrafast | 12266 |
| `25f27eaf89` | -1.5 s | -1507 ms | 1 | train | 1.0 | True/False | 0 | no: Lane 0 has the teal train directly ahead, and the run ends in the crash/continue screen. | deepseek-v4p1-flash-1214-ultrafast | 3047 |
| `25f27eaf89` | -1.0 s | -994 ms | 0 | train | 0.3 | False/True | 1 | no: Moving right into lane 1 hits the adjacent blue train; lane 0 is blocked by the teal train and the run crashes. | deepseek-v4p1-flash-1214-ultrafast | 13447 |
| `a36012f7da` | -2.0 s | -2002 ms | 1 | train | 0.9 | True/False | 0 | yes: Left lane was open with coins while the teal train blocked the center lane; later frames confirm the center-lane crash. | deepseek-v4p1-flash-1214-ultrafast | 19433 |
| `a36012f7da` | -1.5 s | -1498 ms | 1 | train | 0.5 | True/False | 0 | yes: The teal train remained in the center lane and the left lane was clear; the Continue screen confirms staying center crashed. | deepseek-v4p1-flash-1214-ultrafast | 84846 |
| `a36012f7da` | -1.0 s | -984 ms | 1 | train | 0.2 | True/False | 0 | yes: An immediate move left clears the center-lane train; later frames show the Continue screen confirming the center-lane crash. | deepseek-v4p1-flash-1214-ultrafast | 7391 |
| `4ad2728583` | -2.0 s | -2007 ms | 1 | train | 0.8 | True/False | 0 | no: Lane 0 contains the close train visible at -1500 ms; moving left would not avoid a train collision. | deepseek-v4p1-flash-1214-ultrafast | 23978 |
| `4ad2728583` | -1.5 s | -1501 ms | 0 | train | 0.4 | False/True | 1 | no: The runner subsequently enters lane 1 and hits its train at about -1000 ms. | deepseek-v4p1-flash-1214-ultrafast | 46303 |
| `4ad2728583` | -1.0 s | -999 ms | 1 | train | 0.3 | True/False | 0 | no: Lane 0 is occupied by the adjacent train; the centered impact follows almost immediately. | deepseek-v4p1-flash-1214-ultrafast | 4485 |
| `6f87c5df0a` | -2.0 s | -2009 ms | 1 | train | 1.0 | False/True | 2 | yes: Right lane is visibly clear beside the center-lane train. | deepseek-v4p1-flash-1214-ultrafast | 6648 |
| `6f87c5df0a` | -1.5 s | -1503 ms | 1 | train | 0.6 | True/True | 2 | yes: Immediate move right reaches the open lane, avoiding the train dead ahead. | deepseek-v4p1-flash-1214-ultrafast | 18991 |
| `6f87c5df0a` | -1.0 s | -1011 ms | 1 | train | 0.4 | False/True | 2 | yes: Right lane remains clear with enough space to sidestep the center train. | deepseek-v4p1-flash-1214-ultrafast | 3198 |
| `dce2b9413d` | -2.0 s | -2011 ms | 1 | train | 1.2 | False/False | 1 | no: Staying in lane 1 leads into the central train; later frames show the run ending against the train barrier. | kimi-k3p1-pro-ultrafast | 4280 |
| `dce2b9413d` | -1.5 s | -1498 ms | 1 | train | 0.5 | False/True | 2 | no: Lane 2 contains the large green train directly ahead; the runner is caught at it in the next frames. | deepseek-v4p1-flash-1214-ultrafast | 69845 |
| `dce2b9413d` | -1.0 s | -986 ms | 2 | none | None | False/False | 2 | no: Staying in lane 2 leaves the green train immediately ahead, followed by the guard catching the runner. | deepseek-v4p1-flash-1214-ultrafast | 25494 |
| `c19eb8e19d` | -2.0 s | -1984 ms | 1 | train | 0.7 | False/True | 2 | no: Later frames show right lane 2 blocked by purple train; moving right would crash into it. | deepseek-v4p1-flash-1214-ultrafast | 5945 |
| `c19eb8e19d` | -1.5 s | -1499 ms | 0 | train | 0.2 | False/True | 1 | no: Later frames show center lane 1 has high barrier and crash occurred there. | deepseek-v4p1-flash-1214-ultrafast | 64610 |
| `c19eb8e19d` | -1.0 s | -981 ms | 1 | high barrier | 0.2 | True/False | 0 | yes: Later frames show left lane 0 clear while center lane 1 hits high barrier. | deepseek-v4p1-flash-1214-ultrafast | 20370 |
| `8f91be4a5d` | -2.0 s | -1992 ms | 1 | train | 1.2 | True/False | 0 | yes: Left lane is visibly clear with coins; later frames show the crash was into the center-lane train. | kimi-k3p1-pro-ultrafast | 4047 |
| `8f91be4a5d` | -1.5 s | -1502 ms | 1 | train | 0.8 | True/False | 0 | yes: An immediate move left leaves the blocked center track; the clear left lane bypasses the train that caused the crash. | deepseek-v4p1-flash-1214-ultrafast | 2672 |
| `8f91be4a5d` | -1.0 s | -1015 ms | 1 | train | 0.1 | True/False | 0 | yes: The center train is immediately ahead, but the adjacent left lane remains clear; later frames confirm impact with the center train. | deepseek-v4p1-flash-1214-ultrafast | 14684 |
| `10d96a2af4` | -2.0 s | -2012 ms | 2 | none | None | False/False | 2 | unclear: Later frames only show the revive dialog; staying in lane 2 and the red/white train ahead are never resolved. | deepseek-v4p1-flash-1214-ultrafast | 26242 |
| `10d96a2af4` | -1.5 s | -1496 ms | 1 | train | 0.7 | False/True | 2 | unclear: Later frames show only the revive dialog; lane 2's path after a move is not visible. | deepseek-v4p1-flash-1214-ultrafast | 55445 |
| `10d96a2af4` | -1.0 s | -1007 ms | 1 | train | 0.2 | False/True | 2 | yes: Revive screen confirms the crash into the lane-1 train ~0.2s ahead; advised lane 2 was clear, so moving right avoids it. | deepseek-v4p1-flash-1214-ultrafast | 29274 |
| `b685efea6d` | -2.0 s | -1980 ms | 1 | train | 0.5 | True/False | 0 | no: Later frames show the run ended in lane 0 at the red high barrier; moving left into that lane would not avoid it. | deepseek-v4p1-flash-1214-ultrafast | 13075 |
| `b685efea6d` | -1.5 s | -1506 ms | 1 | train | 0.5 | True/False | 0 | no: Crash scene is in lane 0; the recommended left move leads into the same blocked lane and barrier. | deepseek-v4p1-flash-1214-ultrafast | 2801 |
| `b685efea6d` | -1.0 s | -1018 ms | 0 | high barrier | 0.4 | False/True | 1 | yes: Moving from blocked lane 0 to clear center lane 1 would avoid the high barrier ahead in the left lane. | deepseek-v4p1-flash-1214-ultrafast | 38449 |
| `0c5b62f7b3` | -2.0 s | -2001 ms | 1 | train | 1.2 | True/False | 0 | yes: Left lane was visibly clear; staying in the center lane caused the train crash. | deepseek-v4p1-flash-1214-ultrafast | 5734 |
| `0c5b62f7b3` | -1.5 s | -1499 ms | 1 | train | 1.0 | True/False | 0 | yes: Immediate move left avoids the central train; the left lane remains open. | kimi-k3p1-pro-ultrafast | 2980 |
| `0c5b62f7b3` | -1.0 s | -986 ms | 1 | train | 1.0 | True/False | 0 | yes: Left lane was clear beside the central train, which caused the subsequent crash. | deepseek-v4p1-flash-1214-ultrafast | 34312 |
| `b5a47a8953` | -2.0 s | -2005 ms | 0 | train | 1.1 | False/True | 1 | no: Center lane also leads into the barrier/train ahead; the later crash occurs there. | deepseek-v4p1-flash-1214-ultrafast | 17252 |
| `b5a47a8953` | -1.5 s | -1499 ms | 1 | none | None | False/False | 1 | no: Staying in the center lane ends in a collision with the barrier/train directly ahead. | deepseek-v4p1-flash-1214-ultrafast | 10155 |
| `b5a47a8953` | -1.0 s | -992 ms | 1 | train | 2.5 | False/False | 1 | no: The center lane remains blocked, and the subsequent frames confirm the crash. | deepseek-v4p1-flash-1214-ultrafast | 29633 |
| `4abc76f400` | -2.0 s | -1995 ms | 1 | high barrier | 0.9 | False/True | 2 | yes: Two seconds remained and the right lane was visibly clear of the barrier. | deepseek-v4p1-flash-1214-ultrafast | 4450 |
| `4abc76f400` | -1.5 s | -1495 ms | 1 | high barrier | 0.1 | False/True | 2 | yes: An immediate move into the clear right lane could precede the collision about half a second later. | deepseek-v4p1-flash-1214-ultrafast | 6291 |
| `4abc76f400` | -1.0 s | -980 ms | 1 | high barrier | 0.5 | False/True | 2 | no: The runner is already falling with the inspector present; the collision has occurred. | deepseek-v4p1-flash-1214-ultrafast | 14751 |
| `a92a8100e8` | -2.0 s | -2010 ms | 1 | low barrier | 0.5 | True/True | 0 | yes: Left lane is visibly clear beside the central low barrier. | deepseek-v4p1-flash-1214-ultrafast | 5027 |
| `a92a8100e8` | -1.5 s | -1501 ms | 1 | none | None | False/False | 1 | no: Runner is already stumbling with the guard immediately behind; staying crashes. | deepseek-v4p1-flash-1214-ultrafast | 11680 |
| `a92a8100e8` | -1.0 s | -990 ms | 1 | train | 0.3 | True/True | 0 | no: Collision has already occurred and the runner is falling; a lane change is too late. | deepseek-v4p1-flash-1214-ultrafast | 29827 |
| `865b6c021f` | -2.0 s | -2016 ms | 1 | low barrier | None | True/False | 0 | no: Later frames show runner reached lane 0 and still crashed; lane 0 had a train/barrier ahead. | deepseek-v4p1-flash-1214-ultrafast | 4454 |
| `865b6c021f` | -1.5 s | -1503 ms | 0 | train | 0.2 | False/False | 2 | no: Right lane 2 is occupied by the teal train; moving there would not avoid the crash. | deepseek-v4p1-flash-1214-ultrafast | 68033 |
| `865b6c021f` | -1.0 s | -1006 ms | 0 | high barrier | 0.1 | False/True | 1 | unclear: Only Continue dialog follows; no later gameplay shows whether lane 1 was clear. | deepseek-v4p1-flash-1214-ultrafast | 19578 |
| `54af84d9ec` | -2.0 s | -2003 ms | 0 | train | 0.8 | False/True | 1 | yes: Crash later happens against the teal train in lane 0; right lane stays clear in crash frames, so moving right avoids it. | deepseek-v4p1-flash-1214-ultrafast | 15990 |
| `54af84d9ec` | -1.5 s | -1494 ms | 0 | train | 0.5 | False/True | 1 | yes: Runner is behind the lane-0 train with open track to the right; later crash is into that train, so moving right avoids it. | deepseek-v4p1-flash-1214-ultrafast | 3807 |
| `54af84d9ec` | -1.0 s | -1016 ms | 0 | train | 0.4 | False/True | 1 | yes: Runner is still behind the train's rear (~0.4s out) and right lane is visibly open in crash frames, so an immediate move right clears it. | kimi-k3p1-pro-ultrafast | 3094 |
| `55c9e169a8` | -2.0 s | -1991 ms | 0 | train | 1.2 | False/False | 1 | no: Moving to lane 1 led into the red gift train; the run crashed in the middle lane with score frozen at 418. | kimi-k3p1-pro-ultrafast | 3279 |
| `55c9e169a8` | -1.5 s | -1500 ms | 1 | none | None | False/False | 1 | no: Staying in lane 1 hit the red gift train ahead; later frames show the busted animation and Continue screen. | deepseek-v4p1-flash-1214-ultrafast | 41149 |
| `55c9e169a8` | -1.0 s | -992 ms | 1 | train | None | False/True | 2 | no: Impact with the red gift train was already underway at the sample (character bouncing off it, score frozen at 418); later frames show the busted sequence immediately. | deepseek-v4p1-flash-1214-ultrafast | 18980 |
| `f9306c3c0e` | -2.0 s | -1987 ms | 2 | train | 1.4 | True/False | 1 | no: Lane 1 is the teal train's lane; moving left puts the runner in the path of the same train that caused the crash. | kimi-k3p1-pro-ultrafast | 2709 |
| `f9306c3c0e` | -1.5 s | -1514 ms | 1 | train | 0.5 | False/True | 2 | yes: Lane 2 is the open right lane; moving right avoids the teal train blocking lane 1. | deepseek-v4p1-flash-1214-ultrafast | 2414 |
| `f9306c3c0e` | -1.0 s | -1010 ms | 1 | train | 0.3 | False/True | 2 | yes: Immediate move to the open lane 2 clears the teal train 0.3s ahead in lane 1. | deepseek-v4p1-flash-1214-ultrafast | 62268 |
| `427d8f96ab` | -2.0 s | -2001 ms | 1 | train | 1.2 | True/False | 0 | yes: Left lane is visibly clear with ample time to sidestep the train blocking lane 1. | deepseek-v4p1-flash-1214-ultrafast | 2829 |
| `427d8f96ab` | -1.5 s | -1507 ms | 1 | train | 1.0 | True/False | 0 | yes: Left lane remains open; an immediate sidestep clears the approaching train. | deepseek-v4p1-flash-1214-ultrafast | 8449 |
| `427d8f96ab` | -1.0 s | -1004 ms | 1 | train | 0.5 | True/True | 0 | yes: The train blocks only lane 1, leaving the adjacent left track clear for an immediate sidestep. | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast | 36428 |
| `c803d99253` | -2.0 s | -1988 ms | 1 | train | 1.2 | False/True | 2 | yes: Two seconds remained and the right lane was visibly clear; the crash was against the center train. | kimi-k3p1-pro-ultrafast | 4286 |
| `c803d99253` | -1.5 s | -1493 ms | 1 | train | 0.4 | False/True | 2 | yes: The right lane remained open beside the center train, leaving time to move clear before impact. | deepseek-v4p1-flash-1214-ultrafast | 9674 |
| `c803d99253` | -1.0 s | -1010 ms | 1 | train | 0.5 | False/True | 2 | yes: An immediate rightward lane change, even while airborne, would clear the center train that caused the crash. | deepseek-v4p1-flash-1214-ultrafast | 3465 |
| `fb4c5c9801` | -2.0 s | -2010 ms | 1 | train | 1.2 | False/True | 2 | yes: Right lane is open with a coin trail; center train is the only obstacle and still far ahead, so moving right at -2010 ms avoids the crash. | deepseek-v4p1-flash-1214-ultrafast | 3545 |
| `fb4c5c9801` | -1.5 s | -1494 ms | 1 | train | 1.0 | False/True | 2 | yes: Right lane still clear and center train about 1 s ahead; shifting to lane 2 avoids the train that later stops the run in lane 1. | deepseek-v4p1-flash-1214-ultrafast | 6683 |
| `fb4c5c9801` | -1.0 s | -980 ms | 1 | train | 0.4 | False/True | 2 | no: Runner is already airborne at the center train's bumper in a hit/bounce pose with score frozen at 387; later frames show the crash and Continue dialog, so a move at -980 ms is too late. | deepseek-v4p1-flash-1214-ultrafast | 10399 |
| `9e3f129bbf` | -2.0 s | -2003 ms | 1 | train | 1.5 | True/False | 0 | yes: Left lane is clear with a coin trail; the crash came from the lane-1 train ahead, which moving left would have avoided. | deepseek-v4p1-flash-1214-ultrafast | 5069 |
| `9e3f129bbf` | -1.5 s | -1492 ms | 1 | train | 0.4 | False/True | 2 | no: Right lane is occupied by a blue train abutting the lane-1 train; moving right would have collided with it. | deepseek-v4p1-flash-1214-ultrafast | 24045 |
| `9e3f129bbf` | -1.0 s | -994 ms | 1 | train | 0.4 | True/True | 2 | no: Right lane is blocked by the adjacent train beside the lane-1 train, and the crash into the lane-1 train followed immediately. | deepseek-v4p1-flash-1214-ultrafast | 4449 |

## Middle-of-longest-runs samples

| Run | Position | Local lane | Local clear | Local free runs L/C/R | Adviser lane | Blocked | Best | Stay | Served | ms |
| --- | ---: | ---: | --- | --- | ---: | --- | ---: | --- | --- | ---: |
