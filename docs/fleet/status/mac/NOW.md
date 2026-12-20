Time: 06:00
Doing: 80 ms drag restored (150 ms did not beat it) with early line 480-3*t and 450 ms side confirm; 6 single game runs: median score 57.5, median alive 2.8 s, best 253 (7.7 s, cleared 6), fps 23-24.8, unfreezes 0
On screen: Subway Surfers after run f901a0d13c (Continue? -> menu)
Last result: per game run: 68f07174bd 19 (2.1 s, cleared 1, hit 1); ff172ade98 79 (3.5 s, cleared 3, hit 1); 109445fe32 103 (3.5 s, cleared 3, hit 0); e8318dc284 19 (2.1 s, cleared 2, hit 0); 6ce35b0c2e 36 (1.8 s, cleared 2, hit 0); f901a0d13c 253 (7.7 s, cleared 6, hit 1). Deaths: lane change right x1 landed no (x3); note in f901a0d13c the runner ended at x=256 (right lane) though the swipe was recorded landed no
Stuck: no; side-swipe confirmation still reports "landed no" even when the runner ends in the next lane (x=256); next: confirm side swipes from lane_now (x crossing the lane boundary) rather than dx > 25 from the base, then the low-barrier up swipe
Need: nothing
