Time: 04:59
Doing: M-24 Step 1 runs with the fast loop (raw capture, non-blocking confirmation, OCR worker, run ends on HUD loss): fps now 23-25
On screen: Subway Surfers after run 3a8389cbdf (menu/ad)
Last result: per game run: ed0afcfe95 score 72, 3.2 s alive, 22.7/s, 23.2 fps (21.5 first 60, 18.5 after), cleared 2, hit 2, tries [1,2,2,2], hud gone; 3593fed820 score 98, 4.2 s alive, 23.5/s, 23.6 fps, cleared 3, hit 1, tries [3,1,1,2]; 3a8389cbdf score 23, 1.8 s alive, 12.2/s, 25.6 fps, cleared 1, hit 1, tries [1,1]
Stuck: no; runs end in 2-5 s because the jump fires as soon as a barrier enters the band (oy <= early+120 always true -> too early/too late); next: Step 3 time-to-contact trigger (fire at ttc ~0.4 s) + lane-first, then runs 4-6
Need: nothing
