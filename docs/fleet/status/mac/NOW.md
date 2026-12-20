Time: 13:40
Doing: MLOOP116 + keep the barrier across a one-frame "clear" flicker (decide reuses the last barrier for up to 0.35 s if the current frame reads clear and it was not answered yet). Replay 5/5 PASS. 5 runs: 2be83c5355 7.3 s 236 (6 actions, cleared 6, hit 0); 8e405959d0 9.3 s 363 (3 actions, cleared 3, hit 0); 3682559040 7.6 s 275 (3 actions, cleared 3, hit 0); d9893b49da 9.6 s 387 (4 actions, cleared 4, hit 0); 6403ac7440 9.8 s 334 (5 actions, cleared 5, hit 0) -> median 9.3 s (n=5, prev 8.45 s). Fps 27.1-28.2, rolls 0/0
On screen: Subway Surfers after run 6403ac7440 (Continue? -> menu)
Last result: 5 runs all hit 0 with every obstacle cleared (6, 3, 3, 4, 5 cleared) - the runs end without a pending hit, so the ending is something the loop did not record (a bump or a missed obstacle read)
Stuck: no; next: look at one of these hit-0 sheets (e.g. death_8e405959d0.jpg) to see what ended the run
Need: nothing
