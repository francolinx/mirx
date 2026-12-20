Time: 18:07
Doing: tried "no Down key while already rolling" (state rolling = last down < 0.6 s): set of 6 = 7d02f040ff 19.9 s 1009 (669 frames); 119addea10 7.1 s 256; 0723b59302 4.1 s 152; 359a40f1a3 4.0 s 164; ac7260457c 6.0 s 265; 0c8df86275 14.9 s 707 -> median 6.55 s (prev 12.45 s) -> REVERTED. Side keys 7+3+0+3+3+6 = 22, needed 22, unneeded 0, bumps 0
On screen: Subway Surfers after run 0c8df86275 (Continue? -> menu)
Last result: rolling guard median 6.55 s -> reverted; current version MLOOP219 (M-49 + jump logging + confirm fix) set median 12.45 s; best run 528e4c5078 24.7 s 1153; footage runs/subway/best_run.mp4 30.7 s
Stuck: no; next: try the other option from M-50: raise the look-ahead to 0.65 s for jumps/rolls (TTC_ACT 0.50 -> 0.65), one set, keep or revert
Need: nothing
