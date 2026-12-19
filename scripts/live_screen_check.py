"""Live check of I1 (N08): a real browser runner sends frames to the dispatcher; the cockpit shows them."""
import json, os, socket, subprocess, sys, threading, time, urllib.request, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import uvicorn
from mirx.env import load_dotenv, fleet_token
from mirx.server.dispatcher import create_app

load_dotenv()
token = fleet_token()
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
dport, oport = free_port(), free_port()
runs = ROOT / "runs" / "live_screen_check"
shutil.rmtree(runs, ignore_errors=True); runs.mkdir(parents=True, exist_ok=True)
app = create_app(db_path=runs / "d.sqlite3", token=token, runs_dir=runs)
srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=dport, log_level="error"))
threading.Thread(target=srv.run, daemon=True).start()
for _ in range(100):
    if srv.started: break
    time.sleep(0.05)
env = dict(os.environ, FLEET_TOKEN=token, PYTHONPATH=str(ROOT / "src"))
procs = []
try:
    procs.append(subprocess.Popen([sys.executable, "-m", "mirx.server.practice", "--port", str(oport)], env=env))
    time.sleep(1.0)
    stop = runs / "stop.flag"
    procs.append(subprocess.Popen([sys.executable, "-m", "mirx.agent_runner", "--agent", "browser", "--name", "live-box",
                                   "--url", f"http://127.0.0.1:{dport}", "--office-url", f"http://127.0.0.1:{oport}",
                                   "--runs-dir", str(runs), "--stop-file", str(stop)], env=env))
    H = {"X-Fleet-Token": token}
    def get(path):
        req = urllib.request.Request(f"http://127.0.0.1:{dport}" + path, headers=H)
        with urllib.request.urlopen(req, timeout=10) as r: return json.loads(r.read().decode())
    mid = None
    for _ in range(200):
        ms = [m for m in get("/api/machines") if m["name"] == "live-box" and m["online"]]
        if ms: mid = ms[0]["id"]; break
        time.sleep(0.1)
    print("runner registered:", mid is not None)
    # the runner observes its page while idle (prepares an observation); wait a little then open the cockpit
    time.sleep(2.0)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        page = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        page.goto(f"http://127.0.0.1:{dport}/?token={token}", wait_until="domcontentloaded")
        page.wait_for_selector("img.mini:not([hidden])", timeout=30000)
        w = page.evaluate("document.querySelector('img.mini').naturalWidth")
        h = page.evaluate("document.querySelector('img.mini').naturalHeight")
        big = page.evaluate("document.getElementById('bigLive') && document.getElementById('bigLive').naturalWidth")
        print(f"cockpit mini picture: {w}x{h}, big picture width: {big}")
        page.screenshot(path=str(ROOT / "docs" / "figures" / "cockpit_live_real_390.png"), full_page=False)
        br.close()
    print("LIVE SCREEN CHECK", "PASS" if w and w > 50 and big and big > 50 else "FAIL")
finally:
    try: (runs / "stop.flag").write_text("stop")
    except Exception: pass
    time.sleep(2)
    for p in procs:
        if p.poll() is None: p.terminate()
    for p in procs:
        try: p.wait(timeout=10)
        except Exception: p.kill()
    srv.should_exit = True
