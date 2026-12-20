Time: 17:10
Doing: MLOOP134 (min free run 80) set 3: 0dd0dc62d4 6.3 s 210 (2 actions, cleared 2, hit 0); 723c81d53e 15.7 s 811 (12 actions, cleared 10, hit 2, resets 5, death right x1 landed no); 2dc756f97f 5.6 s 203 (2 actions, cleared 2, hit 0, resets 2); 411f7c7729 6.9 s 21 (2 actions, cleared 1, hit 1, resets 2, death left x1 landed yes); 999f5f38dd 6.9 s 292 (2 actions, cleared 2, hit 0, resets 2); 8ad4204d34 16.3 s 729 (8 actions, cleared 6, hit 2, rolls 0/2, resets 3, death right x1 landed no) -> median 6.9 s, fps 27.8-28.6, unfreezes 0. 18 runs on MLOOP134: median 6.9 s (sets 10.9 / 6.25 / 6.9)
On screen: Subway Surfers after run 8ad4204d34 (Continue? -> menu)
Last result: set 3 median 6.9 s; score resets in 5 of 6 runs (resets 2-5: the HUD score drops to ~21 mid-run while score_total is ~200-2500) - likely the score OCR mis-reads on the resized (325x718 -> 425x936) frames
Stuck: no; next: run OCR on the original capture (not the upscaled image) and scale the OCR boxes for taps, to fix the score resets
Need: nothing
