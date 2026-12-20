Time: 04:47
Doing: M-24 Step 2 without numpy (numpy install was refused by this session's auto-mode classifier): one PIL decode per frame shared by runner_pos/read_lanes/lane_beside_clear, frozen grid from the same decode, OCR moved to a worker thread; run 68aacad1bb
On screen: Subway Surfers after run 68aacad1bb (menu)
Last result: 68aacad1bb: best 249, total 322, 3 game runs, 45.4 s alive, 7.1/s, 4.5 fps (20.5 first 60 frames, 3.5 after) NOT CLEAN, 11 actions, cleared 9, tries [1,1,1,1,1,1,1,3,3,2,2]; earlier 46fcd81960 was 13.7 -> 1.4 fps
Stuck: no; first-60 fps rose 13.7 -> 20.5 but after-60 stays 3.5 because each action blocks (swipe_until_landed + respond_check captures ~0.3-1.2 s); next: raw capture without PNG (CGWindowListCreateImage data -> PIL frombytes) and non-blocking confirmation (Step 3)
Need: nothing (numpy in .venv would help but was refused; PIL path works)
