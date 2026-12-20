Time: 13:50
Doing: M-40 roll proof started: new `scripts/mac/phone_subway_roll_probe.py` (start a run, wait 0.8 s, send the roll method, 30 full-size frames to runs/subway/roll/, per-method sheet figures/roll_<method>.jpg, rolled = blob height < 60% of running height for >= 5 frames). Method a (Down key 125, 30 ms): landed 1 of 3 (run heights 3, 3, 1 px - the yellow shirt blob is only 1-5 px tall, so the height detector is weak). Method b (Down key 125, 80 ms): landed 0 of 3 (trial 1 started on the Continue? screen; heights 1 px). Sheets: roll_b_down_key_80.jpg (a sheet was deleted to rebuild smaller). Methods c (drag 220 pt/150 ms) and d (drag 300 pt/90 ms from y 380) not yet run
On screen: Subway Surfers after the roll probe (Continue? -> menu)
Last result: a: 1/3, b: 0/3 by the blob-height detector; no method proven 3/3 yet; a Temu/Township App Store ad blocked the probe once (recovered via the play script's kill_and_relaunch)
Stuck: no; next: run methods c and d; fix the probe's run-start check (skip trials that start on Continue?) and add a better roll signal (red cap rows above the shirt disappear when he rolls)
Need: nothing
