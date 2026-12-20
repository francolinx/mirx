Time: 04:43
Doing: M-27 per-section timing done: the 700 ms/frame after frame 60 is the swipe wait (decision+swipe 1489 ms and 1141 ms on frames 61/62; one 1364 ms capture); OCR 0 ms (worker off the loop), decode 5 ms, frozen 1 ms
On screen: Subway Surfers after run b3e06c7b70 (menu)
Last result: b3e06c7b70: best 265, total 363, 2 game runs, 32.2 s alive, 11.3/s, 3.8 fps (17.3 first 60, 2.8 after), 15 actions, cleared 13, hit 1, unfreezes 1, tries [1,1,1,1,1,1,3,2,2,1,3,1,1,1,3]
Stuck: no; per-section line (frame 61): capture 1364, decode 282, frozen 29, ocr 0, decision+swipe 1489 ms; frame 62: capture 21, decode 5, frozen 1, ocr 0, decision+swipe 1141 ms; frame 63: 18/5/1/0/0; next: make swipe confirmation non-blocking (Step 3: return to the loop after the drag, confirm within 320 ms, resend only if unconfirmed and ttc > 0.2 s)
Need: nothing
