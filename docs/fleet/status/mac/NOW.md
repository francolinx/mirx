Time: 05:11
Doing: M-28 fix in: a missing score no longer ends the run (keeps last score and steers); run ends only on game-over/save-me/retry text, a frozen picture, or 5 s without any HUD read; trigger_mode playbook flag added (ttc / early) for the A/B
On screen: Subway Surfers after run 8bb35f49f9 (menu/ad)
Last result: ttc trigger runs with the M-28 fix: ba641b2b3b score 29, 9.6 s alive, 2.1/s, 9.0 fps (23.3 first 60, 5.1 after), cleared 2, hit 1, unfreezes 1, end no hud 5 s; 8bb35f49f9 score 25, 10.3 s alive, 2.4/s, 9.6 fps, cleared 2, hit 2, unfreezes 1, end no hud 5 s
Stuck: no; runs now last ~10 s but the score stops (2.1-2.4/s) and the unfreeze blocks the loop (fps after 60 = 5-6); next: make unfreeze non-blocking, run the ttc vs early A/B (6 each), log death lines (kind, lane, ttc at fire, confirmed, runner state)
Need: nothing
