Time: 08:20
Doing: M-35 runs with decide() (replay PASS 2/6; 4 cases lack full-size pre-crash frames; new runs save 75 full-size PNG frames + times): c4b4c9f74c 130 (4.7 s, 25.9 fps, cleared 2, hit 0); 80b88d1799 136 (4.4 s, 25.8 fps, cleared 1, hit 0); 27b90b98da 282 (8.4 s, 25.2 fps, cleared 3, hit 1, tries [3,1,3]); 62bde81f1d 222 (5.6 s, 24.9 fps, cleared 1, hit 1). Deaths in 27b90b98da and 62bde81f1d: high barrier lane 1 down x1 landed no
On screen: Subway Surfers after run 62bde81f1d (Continue? -> menu)
Last result: median of these 4: score 179, alive 5.0 s; decide() now fires down on "high" barriers detected at bottom y 325 (first scan row, the horizon) - the roll swipes (down) land only 1 of 4 times (landed no x3) and the run dies on a high barrier; the sheet death_27b90b98da.jpg shows real red/white barriers with yellow boxes and the runner rolling (confirmed down) but later hitting a high barrier
Stuck: no; next: fix the high-barrier timing (the reader calls high at y 325 immediately; bottom 325 is the horizon edge - likely the far barrier top) and the down roll landing; add new runs as replay cases
Need: nothing
