# Requests from spark to the hub

Numbered. Each entry: what you need changed, in which file, why, and what you are doing meanwhile.

1. `tests/test_windows.py` and `tests/test_windows_guards.py` fail at collection on Linux (and macOS):
   they `from mirx.agents import windows as W` at module scope, and `windows.py` does
   `ctypes.windll.user32` at import time, so the module-level `pytest.mark.skipif` never takes effect.
   Please move the import inside the tests (or into a fixture) or guard `windows.py`'s ctypes setup so
   collection skips on non-Windows. Meanwhile spark runs `pytest tests --ignore=tests/test_windows.py
   --ignore=tests/test_windows_guards.py`.
