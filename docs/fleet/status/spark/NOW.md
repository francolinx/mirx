Time: 21:18
DONE (S-85). Four files in runs/dota/review/:
- FINAL_franco_deaths_review.mp4: 816 s (13:36), 1920x1080, 389,067,392 bytes (371 MB) - unchanged first cut.
- FINAL_franco_deaths_review_720p.mp4: 816 s, 1280x720, x264 CRF 27, AAC 96k, 71,086,924 bytes (68 MB).
- FINAL_franco_deaths_captioned.mp4: 699 s (11:39), 1920x1080, 313,993,291 bytes (299 MB). Each card: 3 s title card (title only, large, centred, white on black), then the clip at 1600x900 top-centre (x 160, y 0) with the 180 px band under it: card title small top-left all clip, and "What happened: ", "The moment it was lost: ", "What would have kept you alive: " + the JSON text in the first, second and last third of the clip, white 34 px, 2 or 3 lines, centred; then patterns and closing as in the first cut.
- FINAL_franco_deaths_captioned_720p.mp4: 699 s, 1280x720, x264 CRF 27, AAC 96k, 55,650,909 bytes (53 MB).
Check sheet: figures/captioned_check.jpg (1800 px wide, 27 rows: middle frame of each third of each clip, the band crop). Read all 27: every caption fits (all at 34 px, none needed 30), no word cut, none over the picture, right text under the right clip. One frame with picture + band also checked.
Readings chosen: every text fit at 34 px so no 30 px was used; the 720p copies have no audio track (the clips have none), so AAC 96k adds nothing; the sheet rows are the 180 px band of each frame so the text is readable at 1800 px.
Stuck: no
Need: nothing

## 22:19 Open-source audit (until 23:40)
- Areas done: evals, server+cockpit, config, first_run (fresh clone: 664 passed, 175 skipped, 37 deselected, 0 failed; README's 414/377 is stale). Fixes pushed 62ec321 (S-87). Running: top-level, agents, dota, scripts, tests, docs.
