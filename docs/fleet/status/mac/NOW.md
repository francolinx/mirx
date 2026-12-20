Time: 06:00
Doing: M-29 follow-up: 150 ms drag (19 steps x 8 ms) + earlier early line (480 - 3*t); side-swipe confirmation window 450 ms; runs still die at ~2 s on lane-change swipes not landing
On screen: Subway Surfers after run a2aa7750d9 (Continue? -> menu)
Last result: 6 runs with 150 ms drag: scores 12, 31, 124, 52, 69, 31 -> median 41.5; alive 1.8-4.1 s -> median 2.15 s; fps 16.8-24.3; unfreezes 0. Deaths: lane change right x2 landed no; lane change left x1 landed no; lane change right x1 landed no (x2)
Stuck: no; the top death is now a side (lane-change) swipe that does not land or is not confirmed (right/left landed no), plus low-barrier up swipes not landing; 150 ms drag did not improve the median (41.5 vs 50)
Need: nothing
