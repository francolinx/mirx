"""The eyes and hands of the goal loop (src/mirx/go_task.py) on this system.

Every system has its own way to list what is in the window in front and to click and type there. Each part
answers the same few calls, so the loop, its rules and its tests are one and the same everywhere:

    look() -> {"app", "title", "browser", "address", "things": [...], "lines": [...], "private": [...], ...}
    click(thing)  type_into(thing, text, enter)  keys(chord)  scroll(direction, screens)
    open(app)  goto(address)  back()  front()  begin()

    Windows   src/mirx/see_win.py     UI Automation, SendInput              measured on Chrome 159 and Edge 159
    macOS     src/mirx/see_mac.py     the Accessibility API, Quartz events  to be run on the Mac by its session
    Linux     src/mirx/see_linux.py   AT-SPI, xdotool                       to be run on the Spark by its session
"""

from __future__ import annotations

import sys


def sight():
    """The body for this system. Raises RuntimeError with the reason when this system has none that works."""
    if sys.platform == "win32":
        from . import see_win
        return see_win.Sight()
    if sys.platform == "darwin":
        from . import see_mac
        return see_mac.Sight()
    from . import see_linux
    return see_linux.Sight()
