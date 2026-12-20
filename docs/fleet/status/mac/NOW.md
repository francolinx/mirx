Time: 04:37
Doing: M-26 frame check done: right swipe DOES move the runner (left lane x=138 -> centre x=220 at +310 ms, frames 042731_r1_01_-036ms.png / 042731_r1_05_+310ms.png); the detector jumped to a yellow coin (red cross at x=336) -> false misses. Next: 6 single game runs with fps split
On screen: Subway Surfers after the right-swipe probe (menu/run)
Last result: M-26: cause is the detector (runner_pos picks the lowest bright-yellow blob, which can be a coin), not the swipe; M-24 Step 1 runs so far: 9c7db886c4 single run 227 (24.8 s alive, 4.9 fps), ecb8a6af42 best 370 (42.8 s alive, 6.0 fps)
Stuck: no; next: fix runner_pos to track the blob nearest the last known x / ignore coins, then 6 single game runs with fps (first 60 / after) per game run
Need: nothing
