"""Part F2 proof on a real display: launch our own test window (scripts/mac/click_window.py) and
send the phone lane's keys through PyObjCBackend.hardware_key: press home (Command-1), switcher
(Command-2), open "Weather" (Command-3, the name key by key, Return). Reads back what the window
received (keycodes and modifier flags only). Run: .venv/bin/python scripts/mac/key_probe.py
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


def main() -> int:
    RUNS.mkdir(exist_ok=True)
    log_path = RUNS / "key_probe.jsonl"
    ready_path = RUNS / "key_probe_ready.json"
    for p in (log_path, ready_path):
        if p.exists():
            p.unlink()
    from mirx.agents import mac_ax as AX
    backend = AX.PyObjCBackend()
    if not backend.trusted():
        print("FAIL: Accessibility not granted to this Python")
        return 2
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
        sent = []
        for keys in ("cmd+1", "cmd+2"):
            kc = AX.chord_key(keys)
            backend.hardware_key(pid, kc[0], kc[1], owned=True)
            sent.append((kc[0], kc[1]))
            time.sleep(0.15)
        kc = AX.chord_key("cmd+3")
        backend.hardware_key(pid, kc[0], kc[1], owned=True)
        sent.append((kc[0], kc[1]))
        time.sleep(0.15)
        for ch in "Weather":
            tk = AX.text_key(ch)
            backend.hardware_key(pid, tk[0], tk[1], owned=True)
            sent.append((tk[0], tk[1]))
            time.sleep(0.05)
        kc = AX.chord_key("return")
        backend.hardware_key(pid, kc[0], kc[1], owned=True)
        sent.append((kc[0], kc[1]))
        time.sleep(0.5)
        rows = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()] if log_path.exists() else []
        got = [(int(r["keycode"]), int(r["flags"])) for r in rows if r.get("kind") == "key"]
        # modifier flags: compare the device-independent bits we set (cmd 0x100000, shift 0x020000)
        mask = 0x100000 | 0x020000
        ok = len(got) == len(sent) and all((g[0] == s[0]) and ((g[1] & mask) == (s[1] & mask)) for g, s in zip(got, sent))
        result = {"keys_sent": len(sent), "keys_received": len(got), "all_match": ok,
                  "sent": [{"keycode": k, "flags": f} for k, f in sent],
                  "received": [{"keycode": k, "flags": f} for k, f in got]}
        (RUNS / "key_probe.json").write_text(json.dumps(result, indent=2))
        print(json.dumps({"keys_sent": len(sent), "keys_received": len(got), "all_match": ok}))
        return 0 if ok else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
