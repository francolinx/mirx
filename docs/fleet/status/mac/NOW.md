Time: 08:28
Doing: M-36 follow-up: chevron vote (row averages + V-shape over the panel's own extent) still unstable on c4b4c9f74c. Found the cause: the lane geometry model (VY=300, lane half-width 0.075*W*k) is far too narrow for far rows - measured on a clear frame of c4b4c9f74c: real ground (track) spans 144..254 at y=390 (110 px) and 104..306 at y=510 (202 px), while lane_bounds gives ~32 px at y=390 and ~70 px at y=510. So the lane boxes at y<500 only sample a thin central strip (crimson points x 199..225 for a 150 px wide panel), lanes 0/2 read the same barrier, and the chevron vote flips
On screen: Subway Surfers after run 62bde81f1d (Continue? -> menu)
Last result: replay c4b4c9f74c FAIL: no sides OK, no action before -2000 ms OK, but kind flips (chevrons up at -1752/-1603/-1529/-1421, chevrons down at -1714/-1916); 1b3c7a8974 PASS
Stuck: no; next: recalibrate lane_bounds from the measured track edges (track left/right per row, lanes at 1/6, 1/2, 5/6 of the track width), rerun the reader test + replay, then 6 runs
Need: nothing
