Time: 02:51
Doing: M-19 accounting fixed: score resets on each relaunch were counted as one run (0.1/s artifact); now score_total, best, resets, alive s and score/s per invocation; HUD parse fixed for "x1" touching the digits
On screen: Subway Surfers running after run d04a6126c2 (last run score 85)
Last result: d04a6126c2: total 432 (best 188, 3 resets = 4 game runs), 46.2 s alive, 9.3/s CLEAN, 13 actions, cleared 8, rolls 3/4; previous run 6d400f3876 was 4 game runs scoring ~20/s while alive (score resets to 0 on each relaunch) - the 0.1/s was an accounting bug
Stuck: no; the real rate while alive is ~9-20/s; runs end when a low barrier gets 3 failed up tries at y 524-560 (double flick not landing at close range) - next: check whether double flick hurts up at close range (M-19 item 4), then 1-2 runs per command for the 10-run series
Need: nothing
