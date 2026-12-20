Time: 17:06
Doing: M-48 train-target case: contact sheet figures/side_train_e57322d66a.jpg (frames -2277..-1226 ms, lane boxes drawn: red = lane 0 target, green = his lane). It shows: runner in the centre lane; a dark teal train enters the left lane at about -1733 ms; at -1638 he is moving left into that lane, stars over his head at -1513/-1369 (bumped) and the Continue? screen from -1369. So the left key was sent when lane 0 still read free (ground >= 30% at the decision frame) and the train arrived right after; the beside check at the decision frame could not see it yet
On screen: Subway Surfers after run e57322d66a (Continue? -> menu)
Last result: current version MLOOP209 (blob fix) median 13.75 s, best 24.3 s 1056, footage runs/subway/best_run.mp4 27.0 s; train-target case sheet committed
Stuck: no; next: keep running sets of 6 on MLOOP209 (variance is large: 6.1 vs 13.75 s sets on nearly the same code)
Need: nothing
