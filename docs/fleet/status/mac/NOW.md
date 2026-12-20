Time: 15:10
Doing: M-41 roll detector: tried two cheap cap signals on the saved roll frames (runs/subway/roll/*_a_down_key_30_*): (1) red pixels (r>150, g<70, b<90) in x 140..300, y 600..936 -> 50-80 rows in every frame, swamped by the inspector's red suit right behind him; (2) crimson (r>150, g<60, b-g>=18) -> 0 rows in every frame (the cap is not crimson). The runner blob (SR.runner_pos) is None in most of these frames (shirt hidden behind the inspector). So an automatic roll detector still needs a better signal; the zoom sheet figures/roll_zoom_down_key_30.jpg is the evidence that the Down key (125, 30 ms) rolls him
On screen: Subway Surfers after the zoom trials (Continue? -> menu)
Last result: down key 125/30 ms wired for rolls (M-41); replay 5/5 PASS; zoom sheet committed
Stuck: no; next: run a set of 6 with the Down key roll in place (rolls should now be sent via key 125 and land), report the 6-run median and the version table
Need: nothing
