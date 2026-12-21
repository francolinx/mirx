Time: 21:20
Doing: M-58 in: subway_side.py re-fetched (rail anchor: set_shift_from_rails, own_track_centre); truth table on the real frames: wrong rows 0 (all 8 OK, incl. e744129583 -2354 now left blocked / right open). decide(): rails anchor every frame he is on the ground BEFORE read_lanes (blob second choice); blocked branch now calls early_side(own_block or 520 when the band says blocked) - one rule everywhere. Replay 10/11: e744129583, fc05511982, 8c00fd3449, 07061b2b34, 12d735b31d (expectations updated to no-LEFT), c4b4c9f74c, 1b3c7a8974, 4c2a58c0b3, dc01ceeb4e, 471d2e2dbc PASS; 07b67133a1 FAIL: RIGHT at -2610 (replay: blob None, rail anchor found the neighbouring track centre 142 while the replay's lane state says 1 -> band check blocked -> early_side right)
On screen: Subway Surfers (menu)
Last result: M-58 truth table 0 wrong; replay 10/11 (07b67133a1); 12 live runs not yet run
Stuck: no; next: fix the rail-anchor drift (reset prev from the counted lane when the lane changes), then 12 live runs for score
Need: nothing
