Time: 02:00
Doing: M-16 runs done (66 / 332 / 56 / 56); mapped the post-crash ad flow (ad X at (396,110) -> "Ad watched" TAP TO CONTINUE -> menu)
On screen: Subway Surfers main menu after the run, score 56, coins 0, keys 10, coins 10,012
Last result: run 2 scored 332 (target 300 passed); the two 56 runs ended in ads ("Kingshot" Play Now, "10W SHIP" Install) which the loop does not handle yet; ads closed with their X only, nothing in the ad tapped
Stuck: loop treats an ad screen as a live run (keeps swiping); next: detect ad screens (no HUD score + OCR "Play Now"/"Install"/"Open Store") -> tap the ad X at top-right (396,110) or kill app from App Switcher, tap TAP TO CONTINUE on the "Ad watched" screen, then Tap to Play again
Need: nothing
