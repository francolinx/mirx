Time: 14:40
Doing: M-40 step 4 (decision side): scanned today's full-size frames (134 runs with frames in runs/subway/deaths/): the reader calls "chevrons down" (high) in 37 of them. Checked two frames by eye: 09ae2969cd_death_48.png (lane 1, chevrons down, bottom 521) and 0780bddd59_death_64.png (lane 2, chevrons down, bottom 619): both show a red/white striped bar with round bumpers and a blue snow cap on posts - a BAR-ON-POSTS barrier, not a chevron panel. So the chevron vote mis-fires on bars (calls them chevrons down -> DOWN), while on a real chevron panel (c4b4c9f74c) it read chevrons down correctly. That means the "down" rolls sent in earlier runs were sent at bar-on-posts barriers (wrong: those are UP)
On screen: Subway Surfers after the roll probe (Continue? -> menu)
Last result: roll proof Stuck: yes (a 1/3, b 0/3, c 0/1 valid, d 0/2 valid; sheets figures/roll_*.jpg committed); step 4: chevrons down fires on bar-on-posts barriers (2 of 2 frames checked)
Stuck: yes (roll); next: report to planner; also the chevron vote needs the panel-vs-bar fix
Need: the planner to look at the four roll sheets
