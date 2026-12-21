Time: 19:01
Doing: M-52 set 2 (early lane choice + M-51 fallback): afdb40be94 6.7 s 233 (side keys 3, needed 3, unneeded 0, bumps 0); 9d173e7cad 13.8 s 555 (4/4/0/0); f08c8cae06 14.8 s 618 (6/6/0/0); d283b58c3e 3.7 s 11 (2/2/0/0); 35857cc91b 6.8 s 241 (3/3/0/0); 9f01783619 9.6 s 480 (3/3/0/0) -> median 8.2 s (set 1 6.8 s; 12-run median 6.9 s) vs MLOOP219 12-run median 11.45 s -> REVERTED (decision/replay/play restored from MLOOP222; replay 7/7 PASS). Lead times set 2: 21 side keys, 2 early (d283b58c3e ttc 0.98 and 2.34 s), 19 fallback bottom 620/520 -> median lead ~0 s
On screen: Subway Surfers after run 9f01783619 (Continue? -> menu)
Last result: M-52 two sets (6.8, 8.2 s) 12-run median 6.9 s vs MLOOP219 11.45 s -> reverted; current version MLOOP219 (M-49 rules + jump logging + confirm fix, TTC_ACT 0.50), 18-run median 10.6 s; best run 528e4c5078 24.7 s 1153; footage runs/subway/best_run.mp4 30.7 s; debug sheet figures/freerun_debug.jpg committed (bars right in 5 of 6 frames by eye)
Stuck: no; next: keep running sets of 6 on MLOOP219; the free-run measure is right 5/6 frames by eye (one wrong: lane 0 '0 px train' in 8c00fd3449 -1492 ms)
Need: nothing
