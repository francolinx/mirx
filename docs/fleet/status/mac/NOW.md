Time: 18:54
Doing: M-53 debug sheet committed: docs/fleet/status/mac/figures/freerun_debug.jpg (1800x2642, 347 KB; 6 frames: 07b67133a1 and 8c00fd3449 at -1982/-1498/-1221 and -2007/-1492/-1228 ms; each lane a vertical bar from his rows up to where the lane stops being free, px + blocker name train/barrier/none, and the M-52 action in the label). By my own eye the bars stop at the first real train or barrier in 5 of the 6 frames; in 8c00fd3449 -1492 ms lane 0 reads "0 px train" while the left lane looks open beside him (the runner's own sprite or the side train at the frame edge) - one wrong, the kind to check next
On screen: Subway Surfers after run 1c7ff257b0 (Continue? -> menu)
Last result: M-52 set 1 median 6.8 s (side keys 17, 16 fallback / 1 early, median lead 0 s); M-53 sheet committed before the remaining live set
Stuck: no; next: M-52 set 2 live, then keep or revert by the median (set 1 6.8 s vs MLOOP219 8.6 s / 10.6 s 18-run)
Need: nothing
