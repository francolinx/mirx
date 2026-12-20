Time: 10:30
Doing: checked the two 0-action runs: both died with the same reason, "train ahead 0.8 s, no free side lane {left: closed, right: closed}" (4d3a81d655 at 27299-28133 ms; 165d45bf0f at 17607-18433 ms after a lane_resync blob x 205 lane 2 -> 1). The train is only detected at 0.8 s and both sides are closed by parked trains, so under M-38 rule 2 nothing is sent. 2a5dc4db80: right (free run 220) then "chevrons up/bar (height rule), bottom 593" -> up landed yes, then hit
On screen: Subway Surfers after run 2a5dc4db80 (Continue? -> menu)
Last result: last 6 runs median 6.3 s (d5fcba038e 8.0, 4d3a81d655 6.3, 0780bddd59 9.2, 3baebacedb 6.3, 165d45bf0f 4.0, 2a5dc4db80 4.3)
Stuck: no; the 0-action runs are the rule working as written (train seen at 0.8 s, both sides closed); next: try acting on a head-on train earlier than 0.8 s when both sides are closed (e.g. move into a side lane that is open beside him even if its free run is short) - that is a rule change to report to the planner; else keep running sets of 6
Need: nothing
