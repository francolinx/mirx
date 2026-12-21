"""WP06: browser agent drives the real Practice Office in its own Chromium (marked: needs Playwright)."""

import socket
import threading
import time

import pytest

pytestmark = pytest.mark.browser

from mirx import ledger as ledger_mod
from mirx.executor import run_task
from mirx.policy import Policy
from mirx.server.practice import CHECKER_TOKEN, create_app

C = {"X-Checker-Token": CHECKER_TOKEN}


def free_port() -> int:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture(scope="module")
def office():
    import uvicorn
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True); th.start()
    url = f"http://127.0.0.1:{port}"
    import urllib.request
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/mail", timeout=1); break
        except Exception:
            time.sleep(0.05)
    yield url
    srv.should_exit = True; th.join(timeout=5)


@pytest.fixture
def agent(office):
    from mirx.agents.browser import BrowserAgent
    a = BrowserAgent(base_url=office)
    a.page.request.post(office + "/api/reset", headers=C)
    a.page.goto(office + "/", wait_until="domcontentloaded")
    yield a
    a.close()


def ref(obs, needle):
    for r, label in obs["elements"].items():
        if needle.lower() in label.lower():
            return r
    raise AssertionError(f"no element matching {needle!r} in {obs['elements']}")


def test_observe_returns_labelled_elements(agent):
    agent.act(__import__("mirx.commands", fromlist=["parse"]).parse('open "mail"'))
    obs = agent.observe()
    assert obs["app"] == "Mail" and obs["elements"]
    assert any("Textbox: To" in v for v in obs["elements"].values())
    assert any("Button: Send" in v for v in obs["elements"].values())


def test_mail_task_end_to_end_with_fake_planner(agent):
    def planner(intent, obs):
        if "Textbox: To" not in " ".join(obs["elements"].values()):
            return [f'click {ref(obs, "Link: Mail")}']          # round 1: open Mail, then re-observe
        return [f'type {ref(obs, "Textbox: To")} "ops@vendor.test"',
                f'type {ref(obs, "Textbox: Subject")} "Delivery"',
                f'type {ref(obs, "Textbox: Body")} "See you Tuesday at 9"',
                f'send {ref(obs, "Button: Send")}', 'done "sent"']
    led = ledger_mod.Ledger(agent.profile_dir / "l.jsonl")
    out = run_task("email ops about the delivery", agent, planner, Policy.load(), led,
                   approve=lambda cmd, rule: True, dry_run=False)
    assert out["success"], out
    state = agent.page.request.get(agent.base_url + "/api/state", headers=C).json()
    sent = state["mail"]["folders"]["Sent"]
    assert len(sent) == 1 and sent[0]["to"] == "ops@vendor.test" and sent[0]["subject"] == "Delivery"


def test_sheet_task_end_to_end(agent):
    agent.act(__import__("mirx.commands", fromlist=["parse"]).parse('open "sheet"'))
    def planner(intent, obs):
        return [f'type {ref(obs, "Cell A1")} "Widget A"',
                f'type {ref(obs, "Cell B1")} "12.50"',
                f'type {ref(obs, "Cell A2")} "Total"',
                f'type {ref(obs, "Cell B2")} "=SUM(B1:B1)"', 'done "filled"']
    led = ledger_mod.Ledger(agent.profile_dir / "l2.jsonl")
    out = run_task("fill the sheet", agent, planner, Policy.load(), led, dry_run=False)
    assert out["success"], out
    state = agent.page.request.get(agent.base_url + "/api/state", headers=C).json()
    assert state["sheet"]["cells"] == {"A1": "Widget A", "B1": "12.50", "A2": "Total", "B2": "=SUM(B1:B1)"}
    assert "B2: 12.5" in agent.observe()["text"]


def test_crm_task_end_to_end(agent):
    agent.act(__import__("mirx.commands", fromlist=["parse"]).parse('open "crm"'))
    def planner(intent, obs):
        return [f'type {ref(obs, "Textbox: Name")} "Lee Park"',
                f'type {ref(obs, "Textbox: Email")} "lee@acme.test"',
                f'type {ref(obs, "Textbox: Company")} "Acme"',
                f'type {ref(obs, "Textbox: Phone")} "555-0199"',
                f'click {ref(obs, "Button: Add contact")}', 'done "added"']
    led = ledger_mod.Ledger(agent.profile_dir / "l3.jsonl")
    out = run_task("add a contact", agent, planner, Policy.load(), led, dry_run=False)
    assert out["success"], out
    state = agent.page.request.get(agent.base_url + "/api/state", headers=C).json()
    assert any(c["name"] == "Lee Park" for c in state["crm"]["contacts"])


def test_outside_origin_is_refused(agent):
    from mirx.commands import parse
    with pytest.raises(RuntimeError, match="not allowed"):
        agent.act(parse('goto "https://example.com/"'))
    assert not agent.origin_allowed("https://example.com/")
    assert agent.origin_allowed(agent.base_url + "/mail")
    assert not agent.origin_allowed("http://127.0.0.1:1/")


def test_type_on_a_dropdown_selects_the_option(agent):
    from mirx.commands import parse
    agent.act(parse('open "files"'))
    obs = agent.observe()
    combo = next(r for r, l in obs["elements"].items() if "ComboBox: Move report.txt to" in l)
    agent.act(parse(f'type {combo} "Archive"'))
    obs = agent.observe()
    btn = next(r for r, l in obs["elements"].items() if "Button: Move report.txt" in l)
    agent.act(parse(f"click {btn}"))
    import time; time.sleep(0.4)
    state = agent.page.request.get(agent.base_url + "/api/state", headers=C).json()
    assert "report.txt" in state["files"]["folders"]["Archive"]


def test_a_wrong_kind_of_element_fails_fast_as_runtime_error(agent):
    import time as _t
    from mirx.commands import parse
    obs = agent.observe()
    btn = ref(obs, "Link: Mail")
    t0 = _t.time()
    with pytest.raises(RuntimeError):
        agent.act(parse(f'type {btn} "hello"'))           # a link cannot be filled
    assert _t.time() - t0 < 10


def test_pay_verb_clicks_the_control_like_send(agent):
    from mirx.commands import parse
    obs = agent.observe()
    agent.act(parse(f"pay {ref(obs, 'Link: Mail')}"))
    assert agent.observe()["app"] == "Mail"


def test_screenshot_b64_returns_a_png(agent):
    import base64
    assert base64.b64decode(agent.screenshot_b64())[:4] == b"\x89PNG"


def test_browser_live_env_switch(office, monkeypatch):
    from mirx.agents.browser import BrowserAgent
    monkeypatch.setenv("MIRX_LIVE", "0")
    a = BrowserAgent(base_url=office, live=None)
    try:
        assert a.live_enabled is False
    finally:
        a.close()
    monkeypatch.setenv("MIRX_LIVE", "1")
    b = BrowserAgent(base_url=office, live=None)
    try:
        assert b.live_enabled is True
    finally:
        b.close()


def test_press_cmd_s_is_accepted_by_playwright(agent):
    from mirx.commands import parse
    agent.act(parse("press cmd+s"))          # Meta+s: Playwright must accept the key name
    agent.act(parse("press mod+a"))          # Meta+a on macOS, Control+a elsewhere
