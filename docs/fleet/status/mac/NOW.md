Time: 15:00
Doing: M-41 in: down via key 125 hold 30 ms (down_via_key true, down_key_hold_ms 30; the drag is no longer used for down). New `scripts/mac/phone_subway_roll_zoom.py`: 3 valid trials of the Down key at a live run start, 12 frames from the send, 180 px crop around him (cap-120 to the window bottom), 3x, ms labels -> figures/roll_zoom_down_key_30.jpg (325 KB). What the zoom shows: at ~80 ms after the send the runner is tucked low (shoe sole up, cap down at the ground) in the trials - the roll - then he is back up by ~200-250 ms; the cap-row detector could not measure it (cap colour/occlusion: base cap None). Roll-under barrier count: the reader called "chevrons down" in 37 of 134 runs' frames today, but the 2 checked by eye (09ae2969cd_death_48, 0780bddd59_death_64) were bar-on-posts barriers -> the vote mis-fires
On screen: Subway Surfers after the zoom trials (Continue? -> menu)
Last result: down key 125/30 ms = the roll (planner's read + zoom sheet); loop now uses it for every roll; zoom sheet committed; replay 5/5 PASS
Stuck: no; next: fix the cap-row roll detector (cap colour varies), then sets of 6 with the version table
Need: nothing
