Time: 03:25
Doing: ACK M-20: three-lane reader + lane scoring + early lane change + debug frames built into phone_subway_play.py; reader checked on 10 saved frames (overlays in runs/subway/debug_check)
On screen: Subway Surfers main menu with the rating prompt up (Not right now handled by the script)
Last result: reader on 10 saved frames: lane lines follow the track (green), detections: 5d169adf52 -> L low@382, low@672; C low@382, high@636; R none; 719b52efef -> L low@690; C high@630; R none; false positives at y 340-382 from red train lamps (blocked/low) in 6 of 10 frames
Stuck: no; next: tighten the red/dark thresholds to drop the train-lamp false positives, then run the 10-run series with the lane planner and report median score/alive/rate, early lane changes vs jumps/rolls
Need: nothing
