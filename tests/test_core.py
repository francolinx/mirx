"""Offline tests: no key, no network, no real desktop."""

from types import SimpleNamespace

import pytest

from mirx import grammar, ledger as ledger_mod
from mirx.agents import Agent, MockDesktop
from mirx.commands import ParseError, parse
from mirx.executor import run_task
from mirx.policy import Policy
from mirx.replay import SkillStore, key_for
from mirx.router import Router, cost_of


# ---------- commands ----------

def test_parse_commands():
    assert parse('type #5 "hello world"').text == "hello world"
    assert parse("click #12").element == 12
    assert parse('goto "https://example.com/a"').text == "https://example.com/a"
    assert parse('done "all set"').verb == "done"
    for bad in ("", "explode #1", "type #5", 'click "a" "b"', 'type #1 "unterminated'):
        with pytest.raises(ParseError):
            parse(bad)


# ---------- policy ----------

@pytest.fixture
def policy():
    return Policy.load()


def test_policy_file_loads(policy):
    assert "send" in policy.confirm_verbs and "pay" in policy.forbidden_verbs


@pytest.mark.parametrize("line, decision", [
    ("click #1", "allow"),
    ('type #1 "meeting notes for Tuesday"', "allow"),
    ("send #3", "confirm"),
    ("delete #3", "confirm"),
    ("pay #9", "block"),
    ('open "1Password"', "block"),
    ('goto "https://www.paypal.com/send"', "block"),
    ('goto "https://notpaypal.com.example.org/"', "allow"),
    ('goto "not a url"', "block"),
    ('type #1 "password: hunter2"', "block"),
    ('type #1 "sk-abcdefghijklmnopqrstuvwx"', "block"),
    ('type #1 "4111 1111 1111 1111"', "block"),
    ('type #1 "please do a wire transfer"', "block"),
    ('type #1 "my ssn is 123"', "block"),
])
def test_policy_decisions(policy, line, decision):
    assert policy.check(parse(line)).decision == decision


def test_policy_blocks_any_action_inside_forbidden_app(policy):
    assert policy.check(parse("click #1"), focused_app="Wallet").decision == "block"


def test_unknown_policy_key_is_rejected(tmp_path):
    p = tmp_path / "policy.toml"
    p.write_text('[policy]\nallow_everything = true\n')
    with pytest.raises(ValueError, match="unknown policy keys"):
        Policy.load(p)


def test_missing_policy_file_says_what_to_do(tmp_path):
    with pytest.raises(FileNotFoundError, match="policy file not found.*pip install -e"):
        Policy.load(tmp_path / "nope.toml")


@pytest.mark.parametrize("text, needle", [
    ("[policy]\nforbidden_verbs = 5\n", "list of strings"),
    ("[policy]\nconfirm_verbs = 1\n", "list of strings"),
    ('[policy]\nforbidden_verbs = "pay"\n', "list of strings"),          # a string would iterate as chars
    ('[policy]\nforbidden_apps = ["ok", 3]\n', "list of strings"),
    ('[policy]\nforbidden_domains = "paypal.com"\n', "list of strings"),
    ('[policy]\nforbidden_text = ["("]\n', "not a valid regex"),
    ("# [policy]\nallow_everything = true\n", r"must contain a \[policy\] table"),
    ("[other]\nx = 1\n", r"must contain a \[policy\] table"),
    ("[policy]\nforbidden_verbs = [\n", "not valid TOML"),
    ("[policy]\nallow_everything = true\n", "unknown policy keys"),
])
def test_policy_from_text_refuses_bad_types_and_a_missing_table(text, needle):
    with pytest.raises(ValueError, match=needle):
        Policy.from_text(text)


def test_policy_from_text_accepts_a_full_valid_policy():
    text = ('[policy]\nforbidden_apps = ["Terminal"]\nforbidden_domains = ["paypal.com"]\n'
            'forbidden_verbs = ["pay"]\nforbidden_text = [\'(?i)\\bwire transfer\\b\']\n'
            'confirm_verbs = ["send", "delete"]\n')
    p = Policy.from_text(text)
    assert p.forbidden_verbs == ["pay"] and p.confirm_verbs == ["send", "delete"]
    assert p.check(parse('type #1 "wire transfer"')).decision == "block"


# ---------- instant grammar ----------

def test_instant_grammar():
    assert grammar.instant("Scroll down.") == ["scroll down"]
    assert grammar.instant("please open safari") == ['open "Safari"']
    assert grammar.instant("again", last=["scroll down"]) == ["scroll down"]
    assert grammar.instant("again") is None
    assert grammar.instant("put last month's receipts into a spreadsheet") is None


# ---------- router ----------

class FakeClient:
    def __init__(self, served="served-model", lines="click #1\ntype #1 \"hi\"\ndone"):
        self.served, self.text, self.calls = served, lines, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _usage(self):
        return SimpleNamespace(prompt_tokens=1000, completion_tokens=100,
                               prompt_tokens_details=SimpleNamespace(cached_tokens=400))

    def _create(self, **kw):
        self.calls.append(kw)
        if kw.get("stream"):
            def gen():
                for i in range(0, len(self.text), 7):     # arbitrary chunking across line breaks
                    yield SimpleNamespace(model=self.served, usage=None, choices=[
                        SimpleNamespace(delta=SimpleNamespace(content=self.text[i:i + 7]))])
                yield SimpleNamespace(model=self.served, usage=self._usage(), choices=[])
            return gen()
        return SimpleNamespace(model=self.served, usage=self._usage(),
                               choices=[SimpleNamespace(message=SimpleNamespace(content="yes"))])


PRICES = {"served-model": {"input": 1.0, "output": 2.0, "cached_input": 0.5}}


def test_router_always_requests_auto_and_logs_served_model(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl", machine="mac-mini")
    client = FakeClient()
    out = Router(led, client=client, prices=PRICES).call("decide", [{"role": "user", "content": "risky?"}], task_id="t1")
    assert client.calls[0]["model"] == "auto"
    assert out.served_model == "served-model" and out.cached_tokens == 400
    assert out.cost_usd == pytest.approx(600 / 1e6 * 1.0 + 400 / 1e6 * 0.5 + 100 / 1e6 * 2.0)
    row = ledger_mod.read(led.path)[0]
    assert (row["machine"], row["kind"], row["requested_model"], row["served_model"]) == \
           ("mac-mini", "decide", "auto", "served-model")


def test_router_streams_whole_lines_and_logs_once(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    lines = list(Router(led, client=FakeClient(), prices={}).stream_lines([], task_id="t2"))
    assert lines == ["click #1", 'type #1 "hi"', "done"]
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["kind"] == "plan" and rows[0]["cost_usd"] is None


def test_router_rejects_non_model_kinds(tmp_path):
    with pytest.raises(ValueError):
        Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), client=FakeClient(), prices={}).call("action", [])


def test_cost_is_none_without_a_price():
    assert cost_of({}, "anything", 10, 10) is None


def test_load_prices_missing_file_says_what_to_do(tmp_path):
    from mirx.router import load_prices
    with pytest.raises(FileNotFoundError, match="price file not found.*config/prices.toml"):
        load_prices(tmp_path / "missing.toml")


def test_router_uses_nexus_base_url_from_environment(tmp_path, monkeypatch):
    pytest.importorskip("openai")
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setenv("NEXUS_BASE_URL", "https://nexus.example.test/v1")
    router = Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), prices=PRICES)
    try:
        assert str(router.client.base_url).rstrip("/") == "https://nexus.example.test/v1"
    finally:
        router.client.close()


# ---------- replay store ----------

def test_skill_store_roundtrip(tmp_path):
    store = SkillStore(tmp_path / "skills.json")
    store.save("Please write the note", ["click #1", "done"], "Notes", expect={"#1": "Text area"})
    again = SkillStore(tmp_path / "skills.json")
    assert again.get("write note", "Notes") == ["click #1", "done"]
    assert again.get("write note", "Mail") is None
    assert key_for("Write THE note!", "Notes") == key_for("write note", "notes")


# ---------- executor ----------

def setup(tmp_path):
    return (MockDesktop(), Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
            SkillStore(tmp_path / "skills.json"))


def plan(*lines):
    calls = []

    def planner(intent, obs):
        calls.append(intent)
        return list(lines)
    planner.calls = calls
    return planner


def test_mock_satisfies_agent_interface():
    assert isinstance(MockDesktop(), Agent)


def test_dry_run_touches_nothing(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    out = run_task("write a note", desk, plan('type #1 "hi"', "click #2", "done"), pol, led, store)
    assert out["success"] and out["dry_run"] and desk.note == "" and desk.log == []
    assert store.get("write a note", "Notes") is None


def test_planner_task_then_replay_costs_no_model_call(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    planner = plan('type #1 "hi"', "click #2", "done")
    first = run_task("write a note", desk, planner, pol, led, store, dry_run=False)
    second = run_task("write a note", desk, planner, pol, led, store, dry_run=False)
    assert first["source"] == "planner" and second["source"] == "replay"
    assert len(planner.calls) == 1 and desk.note == "hihi"
    summary = ledger_mod.summarize(ledger_mod.read(led.path))
    assert summary["free_steps"] == 2 and summary["blocked"] == 0


def test_replay_falls_back_when_screen_changed(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    planner = plan('type #1 "hi"', "click #2", "done")
    run_task("write a note", desk, planner, pol, led, store, dry_run=False)
    desk.save_label = "Button: Save as"
    again = run_task("write a note", desk, planner, pol, led, store, dry_run=False)
    assert again["source"] == "planner" and len(planner.calls) == 2


def test_instant_command_skips_planner(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    planner = plan("done")
    out = run_task("scroll down", desk, planner, pol, led, store, dry_run=False)
    assert out["source"] == "instant" and out["success"] and planner.calls == []


def test_never_do_rule_stops_the_task(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    out = run_task("pay the invoice", desk, plan("click #1", "pay #3", "done"), pol, led, store, dry_run=False)
    assert not out["success"] and "forbidden" in out["blocked"]
    assert desk.log == ["click #1"]
    assert ledger_mod.read(led.path)[-1]["gate"].startswith("block")


def test_send_waits_for_approval(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    desk.app = "Mail"
    lines = ('type #2 "see you at 3"', "send #3", "done")
    denied = run_task("email the team", desk, plan(*lines), pol, led, store, dry_run=False)
    assert not denied["success"] and desk.sent == []
    approved = run_task("email the team", desk, plan(*lines), pol, led, store,
                        approve=lambda cmd, rule: True, dry_run=False)
    assert approved["success"] and desk.sent == ["Mail"]


def test_garbage_from_the_model_is_blocked(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    out = run_task("do a thing", desk, plan("rm -rf /", "done"), pol, led, store, dry_run=False)
    assert not out["success"] and desk.log == []


def test_acting_inside_a_forbidden_app_is_blocked(tmp_path):
    desk, pol, led, store = setup(tmp_path)
    desk.app = "Wallet"
    out = run_task("tap the card", desk, plan("click #1", "done"), pol, led, store, dry_run=False)
    assert not out["success"] and "Wallet" in out["blocked"]
