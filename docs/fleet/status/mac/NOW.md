Time: 14:20
Doing: M-40 roll proof. FOUND A BUG: the MLOOP105 longer down drag (drag_start 0.80 H = 749, 220 pt down = 969) was outside the window (936) - hardware_drag refused it ("the point is outside the owned window's frame"), so that drag was never sent (explains rolls 0/0). Fixed: playbook drag_down_points 180 (749 -> 929, inside); probe method c now drags (212, 700) -> (212, 920) = 220 pt in 150 ms. Probe now requires a live run (score rising, blob standing) and recovers from ads itself. Method c: 1 valid trial, landed 0 of 1 (2 trials skipped: run not live); sheet roll_c_drag_220_150.jpg. Method d (drag 300 pt in 90 ms from y 380 -> 680) not yet run. a 1/3, b 0/3 (earlier, invalid trials)
On screen: Subway Surfers after the probe (Continue? -> menu)
Last result: no method proven 3/3; a 1/3, b 0/3, c 0/1 valid trial; the down drag had been refused for out-of-window
Stuck: no; next: run d and more valid trials of a/b/c with the live-run check (the detector is weak: blob height 1-3 px)
Need: nothing
