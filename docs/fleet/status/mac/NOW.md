Time: 05:07
Doing: M-24 Step 2/3: raw capture (no PNG, 24 ms/frame via capture_window_image), non-blocking swipe confirmation (320 ms from the loop's own frames, resend only if unconfirmed), faster runner_pos (step 2, band 0.55-0.97H, +/-90 px around last x)
On screen: Subway Surfers after run 9b18042c21 (menu)
Last result: 9b18042c21: best 52, total 125, 3 game runs, 35.0 s alive, 3.6/s, 4.7 fps (20.3 first 60, 3.7 after) NOT CLEAN, 9 actions, cleared 6, tries [1,2,2,2,2,1,1,1,1]; run 794176aaea: best 116, 4.4 fps
Stuck: no; the "after 60" fps includes the synchronous crash handling inside the loop (handle_non_run / kill+relaunch ~40 s), not per-frame cost; per-frame is now capture 11-24 ms + reads; next: end the game run when the HUD disappears (one row per game run, relaunch outside the timed loop), then the 6 single game runs
Need: nothing
