Time: 20:57
Doing: M-61 fixes 1-3 in (dec_state ONE dict per run with lane/runner set per frame; lane re-check by SS.lane_from_blob; SS.set_shift_gated in decide). Truth table wrong rows 0; replay 10/11 (07b67133a1 left as is per M-60). Set of 3: d417ad60e5 7.1 s 28 (best 266; 3 actions, cleared 2, hit 1, rolls 0/1); f63b26ae1e 7.3 s 309 (2 actions, cleared 2, hit 0); 7d8ba5518e 8.6 s 281 (2 actions, cleared 2, hit 0) -> median 7.3 s, median score 281, fps 28.5-28.8, unfreezes 0, 0 bumps. lane_resync count in tonight's logs: 851 total; 0->1: 162, 2->1: 185 (347 to lane 1); other: 1->2 215, 1->0 208, 2->0 39, 0->2 42. Best score 1d312a7697 1407; best_run.mp4 32.7 s
On screen: Subway Surfers (menu)
Last result: set (fixes 1-3) median 7.3 s / score 281
Stuck: no; next: fixes 4 (planks, in module), 5 (kind_by_height), 6 (no opposite vertical key within 0.7 s), replay, sets of 3
Need: nothing
