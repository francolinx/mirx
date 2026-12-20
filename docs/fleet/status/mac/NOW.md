Time: 10:10
Doing: looked at death_0c000d4957.jpg (16.8 s run) and its trace: at 28555 ms lane 1 -> 2 (right) "train ahead 0.8 s, free run 184"; in lane 2 a second train came and the reason was "train ahead 0.8 s, no free side lane {left: closed}" three times (29770-30607) -> nothing sent -> hit. Earlier gates: 20748 lane 1 -> 2 (right); 24729 and 26363 "lane 1 -> 0 (left)" - the counted lane still read 1 after the 20748 move, so the confirmation did not update the lane count (landed no) - bookkeeping drift
On screen: Subway Surfers after run bc9d9d1847 (Continue? -> menu)
Last result: M-38 follow-up: replay 5/5 PASS; last 6 runs median 6.6 s (0c000d4957 16.8 s 681, bc9d9d1847 8.0 s 276)
Stuck: no; next: fix the counted lane drift (after a side move, if the runner's blob x shows he is in another lane, resync lane_count to the blob's lane when the blob is detected at a row > 600 and not on a coin); and for a trapped lane (train ahead, no free side) the only option is nothing - so the side choice should prefer the lane with the longer total free run (both sides), which it does; the issue is the second train was beyond the 120 px window
Need: nothing
