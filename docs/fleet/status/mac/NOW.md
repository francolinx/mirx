Time: 13:20
Doing: tried releasing the mouse before each side key (release_before_side_key) to see whether held buttons swallow the taps. 6 runs: f1ded451cb 6.3 s 219 (3 actions, cleared 3, hit 0); 7085cea006 10.0 s 379 (4 actions, cleared 4, hit 0); 3b1c66e276 7.3 s 253 (4 actions, cleared 2, hit 2, right x1 landed no); 8ea461fcbe 6.3 s 207 (3 actions, cleared 3, hit 0); 263e05604a 5.9 s 219 (3 actions, cleared 3, hit 0); 496e7a5884 6.3 s 196 (3 actions, cleared 1, hit 2, left x1 landed no) -> median 6.3 s (worse than 8.45 s). Reverted (release_before_side_key false in the playbook)
On screen: Subway Surfers after run 496e7a5884 (Continue? -> menu)
Last result: 6-run median 6.3 s with the release-before-side-key change -> reverted. Version table: MLOOP116 (side+up hold 30 ms, down 220 pt/150 ms) 8.45 s best 22.1 s (942); MLOOP114 8.3 s; MLOOP103 8.85 s; MLOOP105 9.2/7.5 s
Stuck: no; next: next idea on top of MLOOP116 - the side swipes still "landed no" often; try sending the side key twice 80 ms apart (a double tap) for side moves only
Need: nothing
