Time: 03:25
Doing: M-20 lane planner first live run 7a9ce90774: total 74, best 34, 34.2 s alive, 2.2/s NOT CLEAN, 11 actions, 4 lane changes + 7 jumps/rolls; debug frames in runs/subway/debug/
On screen: Subway Surfers after run 7a9ce90774 (menu)
Last result: 7a9ce90774 decisions traced: e.g. "lane 1 -> 2 (right); scores [3,1,3]" at 4.5 s, "lane 0 stays (high@472) down" at 5.3 s; cleared 5, rolls 2/3; false positives: 'blocked' at y 340/600 in all three lanes (dark at lane edges/horizon) cause wrong lane changes and jumps
Stuck: the reader's 'blocked' rule (dark > 35% of a lane band) fires on the dark train walls beside the track and the horizon in all lanes; next: narrow the dark check to the lane centre and ignore the horizon band top, check debug frames 7a9ce90774_003/019/037 by eye, then the 10-run series
Need: nothing
