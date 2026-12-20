Time: 13:30
Doing: tried a side double tap (left/right key twice, 80 ms apart). 5 runs: 9852d5bb8c 6.0 s 212 (3 actions, cleared 3, hit 0); c7f0575c63 9.5 s 369 (5 actions, cleared 4, hit 1, up x2 landed no); f7df45236f 5.5 s 192 (4 actions, cleared 3, hit 1, right x1 landed no); 25f65b5a9e 4.7 s 148 (3 actions, cleared 2, hit 1, up x2 landed no); 548fd009ed 7.0 s 202 (2 actions, cleared 1, hit 1, left x1 landed no) -> median 6.0 s (worse than 8.45 s) -> reverted (side_double_tap false). Also: a pause/missions screen ("Mission Set 2", QUIT/RESUME) blocked the runs; start_from_menu now taps RESUME when QUIT+RESUME are on screen (never Watch Ad / Complete now)
On screen: Subway Surfers after run 548fd009ed (Continue? -> menu)
Last result: side double tap 6.0 s (n=5) -> reverted. Version table: MLOOP116 8.45 s best 22.1 s (942) is still the best
Stuck: no; next: back to MLOOP116; try the next idea - e.g. the jump "up x2 landed no" misses (2 of 5 deaths here): check the up key timing vs barrier bottom (bottom 582/862 in the death lines = very late)
Need: nothing
