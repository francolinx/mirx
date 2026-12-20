Time: 06:40
Doing: M-32 B clean key test run a8a44f6a03 (one key per run, 5 specs): Left 30 ms, Up 30 ms, Down 30 ms, Left 8 ms ran; Right 30 ms failed to start. Left 8 ms sheet (viewed by eye, figures/keys_a8a44f6a03.jpg): runner moved from the centre lane to the left lane within ~100-250 ms, then the run ended on the Continue? screen ~1.5 s later. The blob detector's jumped/rolled flags were True for every spec (noisy tracker) so only the Left 8 ms sheet is conclusive
On screen: Subway Surfers after the key test (menu)
Last result: clean key test rows: Left 30 ms lanes moved 0, still going False; Up 30 ms lanes moved 0, still going True; Down 30 ms lanes moved 1 (x 198 -> 328), still going False; Left 8 ms lanes moved -1 (x 213 -> 165), still going False. Left stays out of the play loop (left_via_key false) until a clean test shows it is safe
Stuck: no; the key test needs the runner cross from the frames (by eye or a better tracker) because the blob tracker jumps to coins; next: F 6 single game runs with the new rules and earlier-window death sheets
Need: nothing
