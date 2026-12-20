Time: 09:55
Doing: diagnose hit-0 endings. Added a decide-reason line every 0.4 s to the trace. Sheet death_3a59a233c4.jpg (0 actions): a teal/purple train head-on in his lane from about -2455 ms, right lane open, left lane has a red/white barrier; the loop sent nothing because the train is only read 'blocked' (lane ground < 25% over 325..620) when it is close. ef1bf12c3c: last reason "train ahead 0.01 s, no free side lane {left: closed, right: closed}"; df8faf9958: "chevrons down (height rule), bottom 443" (no readings yet) then hit a low barrier (up x1 landed no)
On screen: Subway Surfers after run df8faf9958 (Continue? -> menu)
Last result: 2 runs: ef1bf12c3c 5.4 s 176 (2 actions, cleared 2, hit 0); df8faf9958 4.7 s 144 (3 actions, cleared 2, hit 1, low barrier up x1 landed no, jumps 2 in 1.5 s)
Stuck: no; next: detect a train earlier from its body in the lane band y 380..520 (covered = not open track) instead of the full column, so the side move goes out when there is still time; and let the chevron readings start earlier (bottom >= 340 is already; the reading said 'height rule' = too few readings at bottom 443)
Need: nothing
