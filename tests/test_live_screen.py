"""Part I1: live screens in the cockpit. Offline: no real screen, no network outside 127.0.0.1."""

from io import BytesIO

import pytest
from PIL import Image
from fastapi.testclient import TestClient

from mirx import grammar
from mirx.live_screen import (BLANK_LABEL, LiveScreenSender, blank_jpeg, encode_jpeg, grid_to_pixel,
                              is_forbidden)
from mirx.server.dispatcher import create_app

TOKEN = "test-token-live"


def png(color, size=(1440, 900)):
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def test_jpeg_is_downscaled_to_longest_side_720():
    out = encode_jpeg(png((200, 10, 10), (1440, 900)))
    img = Image.open(BytesIO(out))
    assert img.format == "JPEG"
    assert max(img.size) == 720
    assert img.size == (720, 450)


def test_forbidden_app_match_ignores_exe_suffix_and_case():
    forbidden = ["1Password", "Keychain Access", "Terminal"]
    assert is_forbidden("1Password.exe", forbidden) == "1Password"
    assert is_forbidden("terminal.exe", forbidden) == "Terminal"
    assert is_forbidden("keychain access", forbidden) == "Keychain Access"
    assert is_forbidden("chrome.exe", forbidden) is None
    assert is_forbidden("", forbidden) is None


def test_sender_sends_only_changed_frames_while_watched():
    sent = []
    watch = {"on": True}
    color = {"c": (255, 255, 255)}
    s = LiveScreenSender(lambda: png(color["c"]), lambda j, label: sent.append((j, label)),
                         lambda: watch["on"], front_app=lambda: "chrome.exe", forbidden=["1Password"])
    assert s.step() == "sent" and len(sent) == 1 and sent[0][1] == ""
    assert s.step() == "same" and len(sent) == 1           # unchanged: nothing sent
    color["c"] = (10, 10, 200)                             # the screen changed
    assert s.step() == "sent" and len(sent) == 2
    watch["on"] = False
    color["c"] = (0, 0, 0)
    assert s.step() == "idle" and len(sent) == 2           # nobody watching: nothing sent
    assert s.last_size == (720, 450) and s.last_full_size == (1440, 900)


def test_forbidden_app_in_front_sends_one_blank_frame_with_a_label():
    sent = []
    front = {"app": "1Password.exe"}
    s = LiveScreenSender(lambda: png((255, 255, 255)), lambda j, label: sent.append((j, label)),
                         lambda: True, front_app=lambda: front["app"], forbidden=["1Password"])
    assert s.step() == "blank"
    assert len(sent) == 1 and sent[0][1] == BLANK_LABEL
    assert sent[0][0] == blank_jpeg()
    assert s.step() == "blank" and len(sent) == 1          # still hidden: not re-sent every tick
    front["app"] = "chrome.exe"
    assert s.step() == "sent" and len(sent) == 2 and sent[1][1] == ""   # back to the real screen


def test_grid_tap_maps_to_picture_pixels():
    assert grid_to_pixel(500, 500, (361, 721)) == (180, 360)
    assert grid_to_pixel(0, 0, (361, 721)) == (0, 0)
    assert grid_to_pixel(1000, 1000, (361, 721)) == (360, 720)
    assert grid_to_pixel(1500, -5, (100, 100)) == (99, 0)              # clamped to the grid


def test_instant_grammar_accepts_a_live_picture_tap_only():
    assert grammar.instant("click 512,340") == ["click 512,340"]
    assert grammar.instant("Click 0, 1000") == ["click 0,1000"]
    assert grammar.instant("click 1200,50") is None        # off the 0..1000 grid
    assert grammar.instant("click #3") is None             # element refs are not pixel taps


def _free_port():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def _serve(app, port):
    import threading
    import time
    import uvicorn
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True); th.start()
    end = time.time() + 10
    while time.time() < end and not srv.started:          # poll, never a fixed sleep
        time.sleep(0.02)
    assert srv.started, "the in-process server did not start"
    return srv, th


def test_dispatcher_frame_endpoints_and_watching(tmp_path):
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN)
    c = TestClient(app)
    h = {"X-Fleet-Token": TOKEN}
    assert c.get("/api/machines/m1/watching", headers=h).json() == {"watching": False}
    jpeg = blank_jpeg()
    assert c.post("/api/machines/m1/frame", content=jpeg, headers={**h, "Content-Type": "image/jpeg"}).status_code == 200
    # nobody has looked yet
    assert c.get("/api/machines/m1/watching", headers=h).json() == {"watching": False}
    r = c.get("/api/machines/m1/frame", headers=h)
    assert r.status_code == 200 and r.content == jpeg
    assert r.headers["X-Frame-Seq"] == "1" and r.headers["X-Frame-Label"] == ""
    assert c.get("/api/machines/m1/watching", headers=h).json() == {"watching": True}   # fetching = watching
    assert c.get("/api/machines/m1/frame?since=1", headers=h).status_code == 204        # nothing newer
    r = c.post("/api/machines/m1/frame", content=jpeg, headers={**h, "Content-Type": "image/jpeg",
                                                                 "X-Frame-Label": BLANK_LABEL})
    assert r.json()["seq"] == 2
    r = c.get("/api/machines/m1/frame?since=1", headers=h)
    assert r.status_code == 200 and r.headers["X-Frame-Label"] == BLANK_LABEL
    # auth and size limits
    assert c.get("/api/machines/m1/frame").status_code == 401
    assert c.post("/api/machines/m1/frame", content=b"x").status_code == 401
    assert c.post("/api/machines/m1/frame", content=b"", headers=h).status_code == 400
    # nothing is written to the database
    rows = app.state.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    assert "frames" not in {r["name"] for r in rows}

@pytest.mark.browser
def test_cockpit_shows_live_picture_and_a_tap_becomes_a_click_task(tmp_path):
    import time
    from pathlib import Path
    from playwright.sync_api import sync_playwright
    from mirx.agent_runner import DispatcherClient

    port = _free_port()
    srv, _ = _serve(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN), port)
    try:
        url = f"http://127.0.0.1:{port}"
        client = DispatcherClient(url, TOKEN)
        mid = client.register("live-laptop", "mock")["machine_id"]
        picture = encode_jpeg(png((37, 99, 235), (720, 450)))
        client.post_frame(mid, picture)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            page.goto(f"{url}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector("img.mini:not([hidden])", timeout=10000)     # small picture on the card
            page.wait_for_selector("#bigLive:not([hidden])", timeout=10000)    # large picture on tap/select
            box = page.locator("#bigLive").bounding_box()
            assert box and box["width"] > 200
            page.mouse.click(box["x"] + box["width"] * 0.25, box["y"] + box["height"] * 0.5)
            for _ in range(50):
                tasks = client._call("GET", "/api/tasks")
                if tasks:
                    break
                time.sleep(0.1)
            import re
            m = re.match(r"^click (\d+),(\d+)$", tasks[0]["intent"]) if tasks else None
            assert m, tasks
            assert abs(int(m.group(1)) - 250) <= 3 and abs(int(m.group(2)) - 500) <= 3   # 0..1000 grid, centre row
            fig = tmp_path / "cockpit_live_390.png"          # tmp_path, never the committed docs/figures/
            page.wait_for_timeout(400)
            page.screenshot(path=str(fig), full_page=False)
            # a forbidden app in front: blank frame with a label shown on the cockpit
            client.post_frame(mid, blank_jpeg(), BLANK_LABEL)
            page.wait_for_selector(".bigWrap .liveTag:not([hidden])", timeout=10000)
            assert BLANK_LABEL in page.locator(".bigWrap .liveTag").inner_text()
            br.close()
    finally:
        srv.should_exit = True

def test_dispatcher_client_posts_frames_and_sees_watching(tmp_path):
    import time
    from mirx.agent_runner import DispatcherClient
    port = _free_port()
    srv, _ = _serve(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN), port)
    try:
        c = DispatcherClient(f"http://127.0.0.1:{port}", TOKEN)
        mid = c.register("frames-laptop", "mock")["machine_id"]
        assert c.watching(mid) is False
        c.post_frame(mid, blank_jpeg())
        assert c.watching(mid) is False           # sent, but nobody has looked yet
        import urllib.request
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/machines/{mid}/frame",
                                     headers={"X-Fleet-Token": TOKEN})
        with urllib.request.urlopen(req, timeout=3) as r:
            assert r.status == 200 and r.read() == blank_jpeg()
        assert c.watching(mid) is True
    finally:
        srv.should_exit = True

def test_mac_agent_live_capture_uses_its_owned_window_capture():
    from mirx.live_screen import capture_for_agent

    class MacAgent:                       # same class name the hub checks
        def __init__(self):
            self.calls = 0

        def screen_capture_png(self):
            self.calls += 1
            return b"owned-window-png"

    a = MacAgent()
    cap = capture_for_agent(a)
    assert cap() == b"owned-window-png" and a.calls == 1


def test_unknown_agent_gets_no_live_capture_so_the_whole_display_is_never_streamed():
    from mirx.live_screen import capture_for_agent

    class LinuxAgent:                     # not handled here: no owned-window capture exists for it
        pass

    class MysteryAgent:
        pass

    assert capture_for_agent(LinuxAgent()) is None
    assert capture_for_agent(MysteryAgent()) is None
