Time: 00:44
Doing: M-10 swipe measurement on a fresh Subway Surfers run; found and fixed the "runner stuck at a barrier" state
On screen: Subway Surfers fresh run just started, HUD score 000003, coins 0, 0/5 snowflakes
Last result: up swipe 14/30 then 12/30 responded (median send 136 ms, median seen ~97 ms) while the game was stuck at score 133; after restart (pause -> QUIT -> Leave -> Tap to continue -> PLAY) the run is fresh
Stuck: the game was stuck for 12 min at score 133 with the runner jumping against one red/white barrier in the centre lane (HUD animated, score frozen, left/right/down swipes did not move it) — that is the "same podium" loop; next: only measure on a live run (score advancing), and if the score does not advance for 2 s treat it as stuck and change lane before the barrier arrives
Need: nothing
