Time: 11:30
Doing: NOT CLEAN starts: the run-start wait accepted the previous run's HUD score while the game-over screen was still up. Added a stale-score guard (accept the first HUD score only if < 30 or no continue?/points to enter/tap to continue/high score text on screen). 2 runs: 07a3791b4b 1.4 s NOT CLEAN (score 148 accepted with no keyword on screen); e8639953b5 4.2 s 127 (3 actions, cleared 3, hit 0). Rolls 0/0
On screen: Subway Surfers after run e8639953b5 (Continue? -> menu)
Last result: the guard did not catch 07a3791b4b (the game-over screen had none of the four keywords at the moment of the read); next: also reject a score that does not start near 0 within the first 0.5 s (score > 60 in the first 0.5 s = stale)
Stuck: no; next: add the "first 0.5 s score > 60 = stale" rule, then run a set of 6
Need: nothing
