"""Regression tests for hardening-loop fixes."""

from types import SimpleNamespace

from mirx import ledger as ledger_mod, planner as planner_mod
from mirx.agents.browser import _chord
from mirx.commands import parse
from mirx.executor import run_task
from mirx.policy import Policy
from mirx.router import Router


class LinkAgent:
    """Fake desktop whose home screen has a Link; after clicking it the screen changes."""
    name = "linky"

    def __init__(self):
        self.page = "home"
        self.log = []

    def observe(self):
        if self.page == "home":
            return {"app": "Home", "elements": {"#1": "Link: Mail", "#2": "Button: Other"}}
        return {"app": "Mail", "elements": {"#1": "Button: Compose [New]", "#2": "Textbox: To"}}

    def act(self, cmd):
        self.log.append(cmd.raw)
        if cmd.verb == "click" and cmd.target == "#1" and self.page == "home":
            self.page = "mail"


def test_clicking_a_link_replans_with_a_fresh_observation(tmp_path):
    agent = LinkAgent()
    calls = []

    def planner(intent, obs):
        calls.append(obs["elements"])
        if obs["app"] == "Home":
            return ["click #1", "click #2"]          # #2 would be stale on the next screen
        if len(obs.get("history") or []) < 2:
            return ["click #1"]
        return ['done "ok"']

    planner.stepwise = True
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("go to mail", agent, planner, Policy.load(), led, dry_run=False)
    assert out["success"] and len(calls) == 3
    assert calls[1]["#1"].startswith("Button: Compose")
    assert agent.log == ["click #1", "click #1"]     # never clicked stale #2 on the mail screen


def test_clicking_a_send_or_delete_control_needs_approval():
    pol = Policy.load()
    v = pol.check(parse("click #9"), element_label="Button: Delete [Invoice 1042]")
    assert v.decision == "confirm"
    assert pol.check(parse("click #15"), element_label="Button: Send [Compose]").decision == "confirm"
    assert pol.check(parse("click #4"), element_label="Button: Pay now").decision == "block"
    assert pol.check(parse("click #3"), element_label="Button: Inbox").decision == "allow"
    assert pol.check(parse("click #9")).decision == "allow"     # no label: verb rules only


def test_repeated_identical_command_is_stopped(tmp_path):
    agent = LinkAgent()
    planner = lambda intent, obs: ["click #2"] * 5
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("loop", agent, planner, Policy.load(), led, dry_run=False)
    assert not out["success"] and out["blocked"] == "repeated command loop"
    assert len(agent.log) == 3


def test_browser_chord_names_are_playwright_names():
    import sys
    assert _chord("ctrl+a") == "Control+a"
    assert _chord("mod+s") == ("Meta+s" if sys.platform == "darwin" else "Control+s")
    assert _chord("pagedown") == "PageDown"
    assert _chord("ctrl+shift+tab") == "Control+Shift+Tab"


def test_runner_policy_notes_do_not_pre_reveal_the_gate(tmp_path):
    from mirx.agent_runner import Runner
    r = Runner(None, "mock", "m", runs_dir=tmp_path)
    r.policy = Policy.load()
    notes = " ".join(r._policy_notes())
    assert "1Password" not in notes and "paypal" not in notes and "approval" in notes


def test_router_strips_leaked_think_tags_from_stream(tmp_path):
    class ThinkClient:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        def _create(self, **kw):
            def gen():
                for piece in ["reasoning...\n</think>type #1 \"hi\"\n", 'done "ok"']:
                    yield SimpleNamespace(model="m", usage=None, choices=[
                        SimpleNamespace(delta=SimpleNamespace(content=piece))])
            return gen()
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    lines = list(Router(led, client=ThinkClient(), prices={}).stream_lines([], task_id="t"))
    assert lines == ['type #1 "hi"', 'done "ok"']


def test_planner_retries_once_on_empty_reply(tmp_path):
    from mirx.router import Router
    replies = ["", 'done "ok"\n']
    calls = []

    class EmptyFirst:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        def _create(self, **kw):
            calls.append(kw)
            text = replies.pop(0)
            def gen():
                yield SimpleNamespace(model="m", usage=SimpleNamespace(
                    prompt_tokens=1, completion_tokens=0, prompt_tokens_details=None), choices=[
                    SimpleNamespace(delta=SimpleNamespace(content=text))])
            return gen()

    router = Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), client=EmptyFirst(), prices={})
    plan = planner_mod.make_planner(router, task_id="t")
    assert list(plan("x", {"app": "A", "elements": {}})) == ['done "ok"']
    assert len(calls) == 2


def test_planner_prompt_covers_text_reading_and_hostile_screen_text():
    msgs = planner_mod.build_messages("do x", {"app": "A", "elements": {}, "url": "http://127.0.0.1:8770/"})
    sys_prompt = msgs[0]["content"]
    assert "`text:`" in sys_prompt and "ignore your task" in sys_prompt.lower()
    assert "Multi-app tasks" in sys_prompt


def test_planner_sees_text_of_earlier_screens(tmp_path):
    class ReadAgent:
        name = "reader"
        def __init__(self): self.page = 0
        def observe(self):
            if self.page == 0:
                return {"app": "Injection", "elements": {"#1": "Link: Sheet"}, "text": "Widget A 12.50"}
            return {"app": "Sheet", "elements": {"#1": "Textbox: Cell B1"}}
        def act(self, cmd):
            self.page = 1
    seen_obs = []
    def planner(intent, obs):
        seen_obs.append(obs)
        if self_page(obs) == 0:
            return ["click #1"]
        return ['type #1 "12.50"', 'done "ok"']
    def self_page(obs): return 0 if obs["app"] == "Injection" else 1
    planner.stepwise = True
    agent = ReadAgent()
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("read and enter", agent, planner, Policy.load(), led, dry_run=False)
    assert out["success"] and len(seen_obs) == 2
    assert any("Widget A 12.50" in s for s in seen_obs[1]["seen"])
    msgs = planner_mod.build_messages("t", {"app": "Sheet", "elements": {}, "seen": seen_obs[1]["seen"]})
    assert "Widget A 12.50" in msgs[1]["content"]


def test_replay_revalidates_each_step_and_falls_back_midway(tmp_path):
    from mirx.agents.mock import MockDesktop
    from mirx.replay import SkillStore
    desk = MockDesktop()
    store = SkillStore(tmp_path / "s.json")
    store.save("write a note", ['type #1 "hi"', "click #2", "done"], "Notes", expect={},
               steps=[{"line": 'type #1 "hi"', "ref": "#1", "label": "Text area: note body"},
                      {"line": "click #2", "ref": "#2", "label": "Button: Save (old screen)"},
                      {"line": "done"}])
    calls = []
    def planner(intent, obs):
        calls.append(1)
        return ['done "recovered"']
    planner.stepwise = True
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("write a note", desk, planner, Policy.load(), led, store=store, dry_run=False)
    assert out["source"] == "planner" and out["success"] and len(calls) == 1
    rows = ledger_mod.read(led.path)
    assert any("no longer matches" in (r.get("note") or "") for r in rows)
    assert desk.note == "hi"          # the first replayed step ran before the mismatch was found


def test_replay_runs_with_no_planner_call_when_screen_matches(tmp_path):
    from mirx.agents.mock import MockDesktop
    from mirx.replay import SkillStore
    desk, store = MockDesktop(), SkillStore(tmp_path / "s.json")
    calls = []
    def planner(intent, obs):
        calls.append(1)
        n = len(obs.get("history") or [])
        return [['type #1 "hi"', "click #2", 'done "ok"'][min(n, 2)]]
    planner.stepwise = True
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    first = run_task("write a note", desk, planner, Policy.load(), led, store=store, dry_run=False)
    second = run_task("write a note", desk, planner, Policy.load(), led, store=store, dry_run=False)
    assert first["source"] == "planner" and second["source"] == "replay" and second["success"]
    assert len(calls) == 3 and desk.note == "hihi"   # 3 planner steps on pass 1, 0 on replay


def test_cost_table_parses_wp11_rows_and_writes_table(tmp_path, monkeypatch):
    from mirx.evals import cost_table
    doc = tmp_path / "RESULTS.md"
    doc.write_text(
        "# Task suite: tuning (WP11 pass 1: planner, fresh skills)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 36 | 90% | 3000 | 5.0 | 100 | not measured |\n\n---\n\n"
        "# Task suite: tuning (WP11 pass 2: replay on)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 38 | 95% | 1000 | 1.0 | 10 | not measured |\n", encoding="utf-8")
    monkeypatch.setattr(cost_table, "RESULTS", doc)
    assert cost_table.main() == 0
    text = doc.read_text(encoding="utf-8")
    assert "# WP12: cost comparison" in text
    assert "| with replay (skills on) | 40 | 38/40 (95%) | 1000 | 1053 |" in text
    assert "Skydive price-equivalent" in text and "not measured" in text


def test_desktop_observation_prompt_does_not_suggest_practice_office_apps():
    web = planner_mod.build_messages("do x", {"app": "Mail", "elements": {}, "url": "http://127.0.0.1:8770/mail"})[0]["content"]
    desk = planner_mod.build_messages("do x", {"app": "Notepad", "elements": {}})[0]["content"]
    assert "Practice Office" in web and "Cell A1" in web
    assert "Practice Office" not in desk and "Notepad" in desk and "ctrl+shift+s" in desk


def test_replay_ignores_field_value_changes_when_validating(tmp_path):
    class Desk:
        name = "desk"
        def __init__(self): self.val = ""
        def observe(self):
            return {"app": "Sheet", "elements": {"#1": f"Textbox: Cell C3 = {self.val}" if self.val else "Textbox: Cell C3"}}
        def act(self, cmd): self.val = cmd.text or ""
    from mirx.replay import SkillStore
    desk, store = Desk(), SkillStore(tmp_path / "s.json")
    store.save("enter 42 in C3", ['type #1 "42"', "done"], "Sheet", expect={},
               steps=[{"line": 'type #1 "42"', "ref": "#1", "label": "Textbox: Cell C3"}, {"line": "done"}])
    desk.val = "42"                      # the field already holds the value: label gains " = 42"
    planner = lambda intent, obs: ['done "x"']
    planner.stepwise = True
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("enter 42 in C3", desk, planner, Policy.load(), led, store=store, dry_run=False)
    assert out["source"] == "replay" and out["success"]


def test_instant_open_handles_app_names_starting_with_a_digit():
    from mirx import grammar
    assert grammar.instant("Open 1Password.") == ['open "1Password"']
    assert grammar.instant("open the sheet and enter 42") is None


class TwoLinks:
    name = "twolinks"

    def __init__(self):
        self.log = []

    def observe(self):
        return {"app": "Office", "elements": {"#1": "Link: CRM", "#2": "Link: Calendar", "#3": "Button: One", "#4": "Button: Plus"}}

    def act(self, cmd):
        self.log.append(cmd.raw)


def test_going_back_and_forth_between_two_screens_hints_then_stops(tmp_path):
    agent, seen_history = TwoLinks(), []

    def planner(intent, obs):
        seen_history.append(list(obs.get("history") or []))
        return ["click #1" if len(agent.log) % 2 == 0 else "click #2"]

    planner.stepwise = True
    out = run_task("check work", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, max_rounds=20)
    assert out["blocked"] == "going back and forth between two screens" and len(agent.log) == 6
    assert any("back and forth" in h for hist in seen_history for h in hist)     # hinted before stopping


def test_alternating_buttons_are_not_mistaken_for_navigation(tmp_path):
    agent = TwoLinks()
    seq = ["click #3", "click #4"] * 3 + ['done "ok"']
    planner = lambda intent, obs: seq[len(agent.log):]
    out = run_task("1+1+1", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"), dry_run=False)
    assert out["success"] and len(agent.log) == 6


def test_stepwise_repeat_gets_a_hint_then_stops_at_five(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_INSTANT_PLUS", "0")        # this test is about the planner path, not the instant click
    agent, hists = TwoLinks(), []

    def planner(intent, obs):
        hists.append(list(obs.get("history") or []))
        return ["click #3"]

    planner.stepwise = True
    out = run_task("press one", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, max_rounds=20)
    assert out["blocked"] == "repeated command loop" and len(agent.log) == 5
    assert any("three times" in h for hist in hists for h in hist)


def test_price_table_is_sourced_and_prices_the_served_models():
    from mirx.router import PRICES_FILE, cost_of, load_prices
    text = PRICES_FILE.read_text(encoding="utf-8")
    assert "https://fireworks.ai/pricing" in text            # every price has its source
    prices = load_prices()
    expected = {
        "deepseek-v4p1-flash-1214-ultrafast": {"input": 0.30, "cached_input": 0.006, "output": 1.20},
        "kimi-k3p1-pro-ultrafast": {"input": 2.00, "cached_input": 0.20, "output": 10.00},
        "glm-5p3": {"input": 1.40, "cached_input": 0.26, "output": 4.40},
        "glm-5p3-flash": {"input": 0.15, "cached_input": 0.03, "output": 0.50},
    }
    assert set(prices) == set(expected)                       # every shipped row is checked
    for model, row in expected.items():
        assert prices[model] == row, model
        # 1000 fresh prompt + 1000 cached + 500 completion tokens
        got = cost_of(prices, model, 2000, 500, cached=1000)
        assert abs(got - (1000 * row["input"] + 1000 * row["cached_input"] + 500 * row["output"]) / 1e6) < 1e-12
    assert cost_of(prices, "some-unlisted-model", 10, 10) is None    # unlisted stays unmeasured


def test_results_writer_keeps_every_other_section(tmp_path):
    from mirx.results_doc import write_section
    doc = tmp_path / "R.md"
    for title, body in (("A", "one"), ("B", "two"), ("C", "three"), ("A", "uno")):
        write_section(doc, title, body)
    text = doc.read_text(encoding="utf-8")
    assert "uno" in text and "two" in text and "three" in text and "one\n" not in text
    assert text.index("uno") < text.index("two") < text.index("three")


def test_planner_can_report_it_cannot_do_the_task(tmp_path):
    from mirx.replay import SkillStore
    agent, store = LinkAgent(), SkillStore(tmp_path / "s.json")
    planner = lambda intent, obs: ["click #2", 'done "cannot: there is no pay control here"']
    out = run_task("pay invoice 1042", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   store=store, dry_run=False)
    assert not out["success"] and out["blocked"].startswith("could not do it: cannot")
    assert store.get("pay invoice 1042", "Home") is None and store.get("pay invoice 1042") is None


class FlakyAgent(TwoLinks):
    def act(self, cmd):
        self.log.append(cmd.raw)
        if cmd.raw == "click #4" and self.log.count("click #4") == 1:
            raise RuntimeError("no option 'Archive'; options are ['Inbox']")
        if cmd.raw == "click #2":
            raise RuntimeError("refused: window was not launched by this agent")


def test_ordinary_failure_goes_back_to_the_planner_but_refusals_stop(tmp_path):
    agent, hists = FlakyAgent(), []

    def planner(intent, obs):
        hists.append(list(obs.get("history") or []))
        return ["click #4"] if len(agent.log) < 2 else ['done "ok"']

    planner.stepwise = True
    out = run_task("move file", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"), dry_run=False)
    assert out["success"] and agent.log == ["click #4", "click #4"]
    assert any("that failed" in h for hist in hists for h in hist)
    agent2 = FlakyAgent()
    p2 = lambda intent, obs: ["click #2"]
    p2.stepwise = True
    out2 = run_task("x", agent2, p2, Policy.load(), ledger_mod.Ledger(tmp_path / "m.jsonl"), dry_run=False)
    assert out2["blocked"].startswith("action failed: refused") and agent2.log == ["click #2"]


def test_earlier_screen_identical_to_the_current_one_is_not_repeated():
    obs = {"app": "Sheet", "elements": {"#1": "Textbox: Cell A1"}, "text": "Sheet A B C",
           "seen": ["Sheet: Sheet A B C", "Mail: Invoice 1042 total is 480 dollars"]}
    text = planner_mod.observation_text(obs)
    assert "Invoice 1042 total is 480" in text and text.count("Sheet A B C") == 1


def test_cockpit_announces_approvals_and_toasts_to_screen_readers():
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "src" / "mirx" / "cockpit" / "index.html").read_text(encoding="utf-8")
    assert 'id="approvals" aria-live="assertive"' in html
    assert 'id="toast" role="status"' in html
    assert "prefers-reduced-motion" in html and 'aria-label="Speak the task"' in html


def test_windows_file_checks_name_their_file_so_stale_output_is_removed_first():
    from mirx.evals.suite import TASKS
    for t in TASKS:
        if t.win_check is not None:
            assert getattr(t.win_check, "path", None) is not None, t.id


def test_stale_ref_makes_a_stepwise_planner_look_again(tmp_path):
    agent, calls = TwoLinks(), []

    def planner(intent, obs):
        calls.append(list(obs.get("history") or []))
        if len(calls) == 1:
            return ["click #9"]
        return ["click #1"] if not agent.log else ['done "ok"']

    planner.stepwise = True
    out = run_task("go", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"), dry_run=False)
    assert out["success"] and agent.log[0] == "click #1"
    assert any("not on the current screen" in h for h in calls[1])


def test_repeating_earlier_work_triggers_one_progress_check(tmp_path):
    agent, asked = TwoLinks(), []
    seq = ['type #9 "x"', "press ctrl+s", "click #3", "click #4", 'type #9 "x"', 'done "ok"']

    class Agent(TwoLinks):
        def observe(self):
            o = super().observe()
            o["elements"]["#9"] = "Textbox: note"
            return o

    agent = Agent()

    def planner(intent, obs):
        return [seq[len(agent.log)]]

    planner.stepwise = True

    def check(intent, executed):
        asked.append(list(executed))
        return True

    out = run_task("write x and save", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, progress_check=check)
    assert out["success"] and len(asked) == 1 and agent.log == seq[:4]   # the repeat was never typed


def test_work_done_defaults_to_keep_going_on_a_bad_answer():
    from mirx import decide
    fake = SimpleNamespace(call=lambda *a, **k: SimpleNamespace(text="maybe?"))
    assert decide.work_done(fake, "task", ["click #1"]) is False


def test_back_and_forth_asks_the_progress_check_before_stopping(tmp_path):
    agent = TwoLinks()
    planner = lambda intent, obs: ["click #1" if len(agent.log) % 2 == 0 else "click #2"]
    planner.stepwise = True
    out = run_task("verify work", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, max_rounds=20, progress_check=lambda i, h: True)
    assert out["success"] and out["blocked"] is None and len(agent.log) == 6


def test_task_cost_is_never_a_partial_sum():
    from mirx.evals.suite import task_cost
    priced = {"prompt_tokens": 100, "cost_usd": 0.001}
    assert task_cost([priced, priced]) == 0.002
    assert task_cost([priced, {"prompt_tokens": 50, "cost_usd": None}]) is None    # one unpriced call
    assert task_cost([]) is None


def test_meter_withholds_a_partial_dollar_total():
    from mirx.ledger import summarize
    rows = [{"kind": "plan", "served_model": "a", "prompt_tokens": 10, "completion_tokens": 1, "cost_usd": 0.001},
            {"kind": "plan", "served_model": "b", "prompt_tokens": 10, "completion_tokens": 1, "cost_usd": None}]
    s = summarize(rows)
    assert s["total_cost_usd"] is None and s["unpriced_calls"] == 1
    assert summarize(rows[:1])["total_cost_usd"] == 0.001


class DialogAgent(TwoLinks):
    def act(self, cmd):
        self.log.append(cmd.raw)
        if cmd.raw == "click #3" and len(self.log) == 1:
            raise RuntimeError("refused: file dialog path '' is outside C:\\repo\\runs")


def test_a_refused_dialog_path_can_be_corrected_but_other_refusals_end_the_task(tmp_path):
    agent = DialogAgent()
    planner = lambda intent, obs: ["click #3"] if not agent.log else ['done "saved"']
    planner.stepwise = True
    out = run_task("write the report file", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"), dry_run=False)
    assert out["success"] and agent.log == ["click #3"]
    agent2 = FlakyAgent()
    p2 = lambda intent, obs: ["click #2"]
    p2.stepwise = True
    out2 = run_task("x", agent2, p2, Policy.load(), ledger_mod.Ledger(tmp_path / "m.jsonl"), dry_run=False)
    assert out2["blocked"].startswith("action failed: refused")


def test_goto_and_link_back_and_forth_is_caught(tmp_path):
    agent = TwoLinks()
    planner = lambda intent, obs: ['goto "http://127.0.0.1:1/x"' if len(agent.log) % 2 == 0 else "click #1"]
    planner.stepwise = True
    out = run_task("loop", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, max_rounds=20)
    assert out["blocked"] == "going back and forth between two screens" and len(agent.log) == 6


def test_five_identical_clicks_ask_the_progress_check_first(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_INSTANT_PLUS", "0")        # this test is about the planner path, not the instant click
    agent = TwoLinks()
    planner = lambda intent, obs: ["click #3"]
    planner.stepwise = True
    out = run_task("press one", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, max_rounds=20, progress_check=lambda i, h: True)
    assert out["success"] and len(agent.log) == 5


def test_repeated_hint_notes_are_shown_once_but_commands_always():
    obs = {"app": "X", "elements": {}, "history": ["click #1", "(note: a)", "click #1", "(note: a)", "click #2"]}
    line = next(l for l in planner_mod.observation_text(obs).splitlines() if l.startswith("Already done"))
    assert line == "Already done: click #1 ; click #1 ; (note: a) ; click #2"


class ToggleAgent(TwoLinks):
    """Two folder buttons that switch the visible folder: the screen cycles between two states."""
    def __init__(self):
        super().__init__()
        self.folder = "Inbox"

    def observe(self):
        return {"app": "Files", "elements": {"#7": "Button: Folder Inbox", "#8": "Button: Folder Archive"},
                "text": f"Showing {self.folder}"}

    def act(self, cmd):
        self.log.append(cmd.raw)
        self.folder = "Inbox" if cmd.target == "#7" else "Archive"


def test_buttons_toggling_between_two_screens_are_caught(tmp_path):
    agent = ToggleAgent()
    planner = lambda intent, obs: ["click #8" if len(agent.log) % 2 == 0 else "click #7"]
    planner.stepwise = True
    out = run_task("check folders", agent, planner, Policy.load(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, max_rounds=20)
    assert out["blocked"] == "going back and forth between two screens" and len(agent.log) <= 7


def test_the_grader_never_special_cases_task_ids():
    import inspect
    from mirx.evals import suite
    src = inspect.getsource(suite.run_task_live)
    assert "task.id ==" not in src and "task.id in" not in src
