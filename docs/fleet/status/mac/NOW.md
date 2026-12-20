Time: 17:04
Doing: set of 6 with the confirm fix (before = pos or last_pos): f20621d69f 6.9 s 275; e57322d66a 5.9 s 187; a52cfd38a5 5.6 s 187; db3e688b6b 6.3 s 33; 3aafa35386 15.7 s 671 (473 frames); d51e62ed0b 5.0 s 15 -> median 6.1 s (prev 13.75 s) -> REVERTED (back to MLOOP209). Side-fail lines in this set: left lane 1 free 73% bump (x 28 px back); left lane 1 free 77% never moved; left lane 1 free 72% x unknown; right lane 2 free 82% never moved; left lane 0 TRAIN (9%) x moved +81 px (no confirm) - one target lane with a train was chosen
On screen: Subway Surfers after run d51e62ed0b (Continue? -> menu)
Last result: confirm fix median 6.1 s -> reverted; current version MLOOP209 (blob fix) median 13.75 s, best run 24.3 s 1056; footage runs/subway/best_run.mp4 27.0 s
Stuck: no; next: the one train-target case (left lane 0 ground 9%) - check the beside check rows vs the fail-line rows; keep running sets of 6 on MLOOP209
Need: nothing
