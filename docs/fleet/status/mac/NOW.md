Time: 04:44
Doing: M-24 Step 1 + M-26 detector fix (reject big coin blobs, prefer blob nearest last runner x); single game runs with fps split
On screen: Subway Surfers after run 46fcd81960 (menu)
Last result: 46fcd81960 single game run: score 132, 22.5 s alive, 5.9/s, 3.5 fps (13.7 first 60, 1.4 after) NOT CLEAN, 8 actions, cleared 4, hit 3, tries [1,1,1,1,1,1,2,3], game over; earlier 9c7db886c4 227 (24.8 s alive, 4.9 fps), ecb8a6af42 best 370 (42.8 s alive, 6.0 fps)
Stuck: no; fps collapses to 1.4 after the first 60 frames (PNG decodes + pure-Python pixel walks per frame); next: M-24 Step 2 with docs/fleet/planner/patches/subway_fast.py (raw BGRA capture, numpy masks, OCR worker thread), then 6 game runs
Need: nothing
