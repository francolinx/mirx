Time: 01:13
Doing: M-13 touch check: touch is ALIVE after posting a plain left-mouse-up; cause of the frozen screens was a held mouse button from a drag cut short by a timed-out command
On screen: Home Screen page 1 (after the touch test swipe changed pages and Home returned)
Last result: worked: release_mouse (left-mouse-up) + touch swipe changed the Home page (frame diff 0.061); window frame (635,45,425,936) and front pid 1496 current
Stuck: no; fixed `hardware_drag` to always post mouse-up in finally and added `release_mouse`; next: add the mouse-up release at the start of the swipe/play scripts, relaunch Subway Surfers, resume the swipe sweep on a live run
Need: nothing
