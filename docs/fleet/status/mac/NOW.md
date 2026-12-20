Time: 11:00
Doing: M-39 + longer down drag (drag_down_points 220, drag_down_steps 19 = 150 ms) to try to make the roll land. 5 runs so far: 50131356e3 5.3 s 157; 5fd35a7d5f 1.4 s (NOT CLEAN, 0 actions); 0d62df885c 1.4 s (NOT CLEAN); 60e4269007 9.4 s 346 (9 actions, cleared 7, hit 2); afcda16e1b 6.0 s 200 (3 actions, cleared 3). Rolls 0/0 in every run, so the down-drag change is not tested yet. Replay 5/5 PASS
On screen: Subway Surfers after run afcda16e1b (Continue? -> menu)
Last result: 3 clean runs: 5.3, 6.0, 9.4 s (median 6.0 s, n=3); 2 runs NOT CLEAN (1.4 s, started mid-run)
Stuck: no; next: run more with the longer down drag until at least a few rolls are sent, then compare; the 1.4 s NOT CLEAN runs come from starting while the previous game-over screen is still up (start_from_menu should wait for the menu)
Need: nothing
