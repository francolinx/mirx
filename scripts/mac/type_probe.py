"""M-P2 proof on a real display: launch our own test window (scripts/mac/click_window.py), type a
sample sentence key by key with the same `mac_ax.text_key` table the phone typing path uses and
`PyObjCBackend.hardware_key` (tagged, HID tap), and read back the keycodes, flags and characters
the window received.

Run: .venv/bin/python scripts/mac/type_probe.py
Writes runs/type_probe.json and prints one line.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
sys.path.insert(0, str(ROOT / "src"))

SAMPLE = "Hello, world! Is it 5:30pm? Yes - ok (40% off)."


def main() -> int:
    RUNS.mkdir(exist_ok=True)
    log_path = RUNS / "type_probe.jsonl"
    ready_path = RUNS / "type_probe_ready.json"
    for p in (log_path, ready_path):
        if p.exists():
            p.unlink()
    from mirx.agents import mac_ax as AX
    from mirx.agents.mac_iphone import phone_typing_refusal
    backend = AX.PyObjCBackend()
    if not backend.trusted():
        print("FAIL: Accessibility not granted to this Python")
        return 2
    reason = phone_typing_refusal(SAMPLE)
    if reason is not None:
        print(f"FAIL: sample refused by the typing guard: {reason}")
        return 2
    keys = []
    for ch in SAMPLE:
        tk = AX.text_key(ch)
        if tk is None:
            print(f"FAIL: no key for {ch!r}")
            return 2
        keys.append(tk)
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/mac/click_window.py"), str(log_path), str(ready_path)])
    try:
        end = time.time() + 15
        while time.time() < end and not ready_path.exists():
            time.sleep(0.05)
        if not ready_path.exists():
            print("FAIL: test window did not become ready")
            return 2
        pid = int(proc.pid)
        time.sleep(0.4)
        backend.activate(pid)
        time.sleep(0.2)
        t0 = time.perf_counter()
        for kc, flags in keys:
            backend.hardware_key(pid, kc, flags, owned=True, hold_ms=30)
            time.sleep(0.02)
        elapsed = time.perf_counter() - t0
        time.sleep(0.4)
        rows = []
        if log_path.exists():
            rows = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
        got = [(r["keycode"], r["flags"]) for r in rows if r.get("kind") == "key"]
        want = [(kc, flags) for kc, flags in keys]
        typed = "".join(str(r.get("chars") or "") for r in rows if r.get("kind") == "key")
        out = {"keys_sent": len(want), "keys_received": len(got), "all_match": got == want,
               "text_sent": SAMPLE, "text_received": typed, "text_matches": typed == SAMPLE,
               "seconds": round(elapsed, 2)}
        (RUNS / "type_probe.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps(out))
        return 0 if out["all_match"] and out["keys_received"] == out["keys_sent"] else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
