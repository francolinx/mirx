Time: 02:50
Doing: M-19: seconds-alive/rate/unfreeze logging added; run 85f5289181 score 107 in 36.1 s alive (3.0/s NOT CLEAN); closed the Allow Notifications modal with its X (never Allow)
On screen: Subway Surfers main menu after closing the Allow Notifications prompt (X at (394,311))
Last result: 85f5289181: score 107, 36.1 s alive, 3.0/s NOT CLEAN, cleared 5, tries [1,1,1,2,1,2], HUD frame saved (read 0 from 'x1 > 000000', checked by eye); a later run failed to start because the Allow Notifications modal was up (now handled)
Stuck: score rate 3.0/s on that run vs 13-15/s earlier; score changes now logged to the trace (look hud_score) to see if the HUD is misread or the runner is slowed; next: 1-2 runs per command with the score-change timeline
Need: nothing
