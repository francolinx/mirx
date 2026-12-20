Time: 05:03
Doing: M-24 Step 3 time-to-contact trigger + lane-first window added; runs 4b10ac71bf (9) and 733f3a6b5f (49): fps 22-23.5, runs still die in ~2 s
On screen: Subway Surfers after run 733f3a6b5f (menu/ad)
Last result: 733f3a6b5f score 49, 2.1 s alive, 18.7/s, 23.5 fps (22.6 first 60, 15.8 after), cleared 2, hit 2, tries [1,2,2,1]; 4b10ac71bf score 9, 1.8 s alive, 22.0 fps, cleared 1, hit 2, tries [2,2]
Stuck: no; the jump still fires at y 591 because ttc is None until the obstacle y has changed (band rows sampled every 6 px -> y quantized, slope noisy); next: finer y (red top row at step 2), fallback fire at y >= 500 when ttc is None, then the 6-run report
Need: nothing
