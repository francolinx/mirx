Time: 11:10
Doing: M-39 + longer down drag (220 pt, 150 ms). Rolls still 0/0 in every run (no "high" barrier came up while a roll was due), so the down-drag change is still untested. Fixed: the lane resync now only runs after 1.0 s into the run (it had fired at 296 ms on a coin blob and set lane 2 at the start). NOT CLEAN 1.5 s runs happen when the previous Continue? screen is still up at start (start_from_menu does not clear it)
On screen: Subway Surfers after run 55303badfd (Continue? -> menu)
Last result: this tick: d4bd3582a7 1.5 s NOT CLEAN; 71d075f937 5.7 s 192 (3 actions, cleared 2, hit 1, death right x1 landed no); ea573a45b3 8.0 s 286 (5 actions, cleared 5); 55303badfd 12.9 s 530 (7 actions, cleared 7). Clean runs this tick: 5.7, 8.0, 12.9 -> median 8.0 s (n=3)
Stuck: no; next: make the Continue? screen start_from_menu-safe (clear it before the run), then keep running sets of 6; rolls still to be tested
Need: nothing
