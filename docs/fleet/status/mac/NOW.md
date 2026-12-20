Time: 02:55
Doing: M-19 item 4 A/B test: double flick up/down vs single up. Double up wins (9.9/s, cleared 12, 15 actions, unfreeze fired and worked); single up stuck at 71 (1.3/s, 6 unfreeze cycles no movement). Restored double up/down
On screen: an ad ("Open Store / PLAY NOW") after the stuck-at-71 run; not tapped
Last result: double up/down run 5d169adf52: total 430, best 171, 43.5 s alive, 9.9/s CLEAN, cleared 12, rolls 1/1, tries mostly 1; single up run 3b842c66d7: total 71, 55.6 s alive, 1.3/s NOT CLEAN, 6 unfreezes none moved the score
Stuck: the frozen-at-71 state did not respond to 6 unfreeze cycles (up/left/right/down x3 single flicks); next: make unfreeze use double flicks for up/down and check whether the screen was a crash/ad with the HUD still showing
Need: nothing
