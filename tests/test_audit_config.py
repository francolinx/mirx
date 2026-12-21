"""Open-source readiness audit: top-level config files match the code and carry no machine-specific text."""

from __future__ import annotations

import fnmatch
import re
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src" / "mirx" / "config"


def test_config_files_have_no_owner_names_or_machine_paths():
    banned = ["Franco", "darkstar", "/home/", "C:\\", "Spark", "tonight"]
    for path in sorted(CONFIG.glob("*.toml")):
        text = path.read_text(encoding="utf-8")
        for word in banned:
            assert word not in text, f"{path.name} mentions {word!r}"


def test_policy_toml_does_not_promise_planner_guidance_for_unused_field():
    text = (CONFIG / "policy.toml").read_text(encoding="utf-8")
    assert "shown to the planner" not in text
    data = tomllib.loads(text)["policy"]
    from mirx.policy import Policy
    pol = Policy.load()
    assert pol.forbidden_verbs == data["forbidden_verbs"]
    assert pol.confirm_verbs == data["confirm_verbs"]
    assert pol.forbidden_domains == data["forbidden_domains"]


def test_env_example_keys_are_all_read_by_the_code():
    keys = set()
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*#?\s*([A-Z][A-Z0-9_]+)=", line)
        if m:
            keys.add(m.group(1))
    assert {"FIREWORKS_API_KEY", "NEXUS_BASE_URL", "FLEET_TOKEN", "FLEET_URL"} <= keys
    source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "mirx").rglob("*.py"))
    for key in keys:
        assert key in source, f".env.example names {key} but no code reads it"


def test_gitignore_ignores_secrets_but_keeps_env_example():
    lines = [l.strip() for l in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.strip().startswith("#")]

    def ignored(name: str) -> bool:
        state = False
        for pat in lines:
            neg = pat.startswith("!")
            p = pat[1:] if neg else pat
            if p.endswith("/"):
                continue
            if fnmatch.fnmatch(name, p):
                state = not neg
        return state

    assert ignored(".env") and ignored(".env.local") and ignored("secrets.key")
    assert not ignored(".env.example")
    assert not ignored("config/policy.toml")
    assert ".venv/" in lines and "runs/" in lines and "vendor/" in lines


def test_pyproject_extras_cover_every_extra_first_run_names():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extras = pyproject["project"]["optional-dependencies"]
    for name in ("llm", "server", "dev", "browser", "windows", "mac", "linux", "frames", "voice"):
        assert name in extras and extras[name], f"missing extra {name}"
    assert pyproject["project"]["requires-python"] == ">=3.11"


def test_keys_toml_lists_only_valid_test_window_keys():
    from mirx.agents.linux_keys import TEST_WINDOW_APPS, validate_key
    data = tomllib.loads((CONFIG / "keys.toml").read_text(encoding="utf-8"))
    apps = data["apps"]
    assert apps, "keys.toml has no apps"
    for app, words in apps.items():
        assert app in TEST_WINDOW_APPS, f"{app} is not a test window app"
        for word, key in words.items():
            assert validate_key(key) == key, f"{app}.{word} has unsafe key {key!r}"


def test_prices_toml_entries_are_complete_and_sourced():
    text = (CONFIG / "prices.toml").read_text(encoding="utf-8")
    assert "https://fireworks.ai/pricing" in text
    prices = tomllib.loads(text)["prices"]
    assert prices
    for model, p in prices.items():
        assert p["input"] > 0 and p["output"] > 0 and p["cached_input"] > 0, model


def test_router_requires_key_and_uses_nexus_base_url(monkeypatch, tmp_path):
    from mirx.ledger import Ledger
    from mirx.router import Router
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    r = Router(Ledger(tmp_path / "l.jsonl", machine="t"), prices={})
    with pytest.raises(RuntimeError, match="FIREWORKS_API_KEY is not set"):
        _ = r.client

    seen = {}

    class FakeOpenAI:
        def __init__(self, **kw):
            seen.update(kw)

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI))
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key")
    monkeypatch.setenv("NEXUS_BASE_URL", "https://example.invalid/v1")
    r2 = Router(Ledger(tmp_path / "l2.jsonl", machine="t"), prices={})
    assert r2.client is not None
    assert seen["base_url"] == "https://example.invalid/v1" and seen["api_key"] == "test-key"


def test_browser_extra_includes_websockets_used_by_live_mode():
    """browser.py imports websockets for live mode; a stranger installing .[browser] must get it."""
    import re
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^browser = \[(.*)\]', text, re.M)
    assert m and "websockets" in m.group(1)


def test_websockets_extra_is_13_or_newer_for_legacy_connect():
    """live_screen.py and agents/browser.py pass legacy=True to websockets connect (needs >=13)."""
    import re
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    for extra in ("server", "browser"):
        m = re.search(rf'^{extra} = \[(.*)\]', text, re.M)
        assert m and re.search(r'websockets>=(\d+)', m.group(1)).group(1) >= "13"
