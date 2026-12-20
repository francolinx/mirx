Time: 02:41
Doing: ACK M-19; d48c714562 timeline written (7 s live run, then 60 s of kill+relaunch cycles); added seconds-alive, score/s and unfreeze logging
On screen: Subway Surfers main menu (High Score 394, coins 10,085)
Last result: d48c714562 timeline: 0-7 s live run score 0->57 (lane change right cleared, high barrier roll cleared, left lane change failed x2 at y 560 -> crash at ~7.2 s); 7.4-25.7 s kill+relaunch (App Switcher + App Store Open); 27.6 s up x3 failed at y 344 on the resumed score-57 run -> crash; 27.9-47.3 s and 56.7-76.1 s the same kill+relaunch cycles. Seconds alive ~7 s -> 8.1/s, barely clean; the 75 s was mostly relaunch overhead, not a stuck barrier
Stuck: no; unfreeze did not fire because the HUD was absent (ad/menu) -> handle_non_run -> kill+relaunch; the double-flick up swipes at y 344 got no try registered; next: 1-2 runs per command with alive/rate reporting, HUD frame check
Need: nothing
