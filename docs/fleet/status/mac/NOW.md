Time: 05:44
Doing: M-28 follow-up on the common death: death line now shows the swipe tried/landed, runner x/y/lane; in-air runner prefers a lane change; no up/down swipe sent while airborne (it does nothing)
On screen: Subway Surfers after run 193792c139 (menu)
Last result: deaths now mixed: deeb276e4c (score 25, 10.3 s alive, 8.8 fps) low barrier lane 2 up x1 landed yes runner air x=328 y=664 (jump confirmed but too late); 193792c139 (score 63, 11.0 s alive, 9.8 fps) lane change left x2 landed no runner air x=98 y=514; 227d9d22c4 score 93, 12.0 s alive, cleared 5, hit 0
Stuck: no; fps after frame 60 is 5-7 because unfreeze blocks (12 swipes x 0.4 s); next: make unfreeze non-blocking (send the cycle swipes from the loop on a timer) and fire the jump earlier for low barriers at y 555+
Need: nothing
