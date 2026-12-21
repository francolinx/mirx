Time: 01:45
S-90 blocked: no tkinter on the Spark (neither .venv nor system python3; python3-tk is not installed), so the Mirx pill cannot be drawn here. Franco, type once: `! sudo apt install python3-tk` (then the .venv needs it too: it uses the system Python, so the same package covers it; if not, recreate the venv with --system-site-packages). Step 1 is done (planner's app files taken, tests/test_app_shell.py 10 passed); steps 3-7 wait for tkinter. The death review is still full screen in Totem, paused, untouched.
Stuck: yes (tkinter)
Need: Franco: sudo apt install python3-tk
