Time: 11:20
Doing: start_from_menu now waits up to 9 s for the Continue? screen to clear (never taps its Ad button). 6 runs: b9250ca3af 15.2 s 613 (13 actions, cleared 8, hit 5); 644eef7600 12.0 s 497 (7 actions, cleared 7, hit 0); a04954b98d 6.6 s 267 (5 actions, cleared 4, hit 1); ab9dee28fb 1.1 s NOT CLEAN; c2d5bfd209 6.6 s 214 (2 actions, cleared 2); d51e1fe361 1.4 s NOT CLEAN. Clean median 9.3 s (n=4: 6.6, 6.6, 12.0, 15.2). Rolls 0/0 in every run (longer down drag still untested)
On screen: Subway Surfers after run d51e1fe361 (Continue? -> menu)
Last result: 2 NOT CLEAN runs still appear (1.1 and 1.4 s, score from the previous run's HUD, 0 actions); the Continue? wait did not cover them (they start with a score already on the HUD)
Stuck: no; next: investigate the 1.1/1.4 s NOT CLEAN starts (the HUD score of the previous run is read at start), and keep running for a full 6 clean runs + a roll
Need: nothing
