"""Round-2 verification of the user-facing docs (open-source readiness audit, 20 Dec 2026).

Checks the claims round 1 changed against the code and the source records, and the fixes made in
round 2: the README install blocks must work verbatim per OS, shell commands must not depend on a
variable that only lives in `.env`, and numbers must match the files they cite.
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
USER_DOCS = [
    "README.md",
    "docs/ARCHITECTURE.md",
    "docs/SETUP_SPARK.md",
    "docs/SETUP_MAC.md",
    "docs/SETUP_DOTA.md",
    "docs/REAL_APPS.md",
    "docs/HUMAN_TAKEOVER.md",
    "docs/ECHO_REVIEW.md",
    "docs/SKETCH_AND_VOICE.md",
    "docs/DOTA_COACH.md",
    "docs/DEMO_SCRIPT.md",
    "docs/SUBMISSION.md",
    "docs/IPHONE_MIRRORING.md",
    "docs/THIRD_PARTY.md",
]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _bash_blocks_after(text: str, heading: str) -> list[str]:
    start = text.index(heading)
    rest = text[start:]
    return re.findall(r"```bash\n(.*?)```", rest, re.S)


def test_readme_install_blocks_are_valid_per_os():
    readme = _read("README.md")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    # the `mac` extra is PyObjC, which has no Linux build; `linux` is numpy only.
    mac_extra = re.search(r"^mac\s*=\s*(.+)$", pyproject, re.M).group(1)
    linux_extra = re.search(r"^linux\s*=\s*(.+)$", pyproject, re.M).group(1)
    assert "pyobjc" in mac_extra and "pyobjc" not in linux_extra

    mac_block = _bash_blocks_after(readme, "macOS (bash)")[0]
    linux_block = _bash_blocks_after(readme, "Linux (bash")[0]
    for block, extra in ((mac_block, "mac"), (linux_block, "linux")):
        lines = [l for l in block.strip().splitlines() if l.strip()]
        assert len(lines) == 5, lines
        assert "python3 -m venv .venv" == lines[0]
        assert f'browser,{extra},frames' in lines[1]
        assert "playwright install chromium" in lines[2]
        assert lines[3] == "cp .env.example .env"
        assert lines[4] == ".venv/bin/python -m pytest -q"
    assert ",mac," in mac_block and ",linux," not in mac_block
    assert ",linux," in linux_block and ",mac," not in linux_block


def test_docs_do_not_pass_shell_fleet_url_from_dotenv():
    # `.env` is read by mirx.env.load_dotenv inside Python, never by the shell: `--url "$FLEET_URL"`
    # expands to an empty string and the runner fails to connect. agent_runner already loads .env
    # and defaults --url to FLEET_URL.
    for name in USER_DOCS:
        text = _read(name)
        blocks = re.findall(r"```[a-z]*\n(.*?)```", text, re.S)
        for block in blocks:
            assert '--url "$FLEET_URL"' not in block, f"{name} passes an unsourced shell variable"
            assert "--url $FLEET_URL" not in block, f"{name} passes an unsourced shell variable"
    runner = _read("src/mirx/agent_runner.py")
    main = runner.split("def main()", 1)[1]
    assert main.index("load_dotenv()") < main.index('"--url"')
    assert 'default=os.environ.get("FLEET_URL", "http://127.0.0.1:8765")' in main


def test_dota_review_length_matches_the_records():
    for name in ("README.md", "docs/ARCHITECTURE.md", "docs/DEMO_SCRIPT.md", "docs/SUBMISSION.md"):
        assert "824 s" not in _read(name), f"{name} still has the unsourced 824 s"
    assert "816 s" in _read("README.md")
    assert "816 s" in _read("docs/ARCHITECTURE.md")
    # source: MASTER.md and the Spark NOW.md (FINAL_franco_deaths_review.mp4, 816 s = 13:36)
    assert "816 s" in _read("docs/MASTER.md")
    assert "FINAL_franco_deaths_review.mp4 816 s" in _read("docs/fleet/status/spark/NOW.md")


def test_demo_script_dota_patterns_match_death_cards():
    cards = json.loads(_read("docs/fleet/planner/death_cards.json"))
    patterns = " ".join(cards["patterns"])
    assert "4 of 8" in patterns and "under 400 damage" in patterns
    assert "5 of the 8" in patterns and "300 or less" in patterns
    assert "6 of 8" in patterns and "no Waveform" in patterns
    demo = _read("docs/DEMO_SCRIPT.md")
    assert "under 400 damage in the last minute on 4 of 8" in demo
    assert "300 or less 10 seconds before 5 of 8" in demo
    assert "no Waveform in my last 20 seconds on 6 of 8" in demo
    assert "240 to 300 max hp" not in demo


def test_readme_does_not_claim_key_gated_tests():
    readme = _read("README.md")
    assert "key-gated" not in readme
    assert "two tests that read" not in readme
    # no test in the repo skips or runs on FIREWORKS_API_KEY presence
    for p in (ROOT / "tests").rglob("*.py"):
        text = p.read_text(encoding="utf-8", errors="ignore")
        assert not re.search(r"skipif\([^)]*FIREWORKS_API_KEY", text), p
        assert not re.search(r"skip\([^)]*FIREWORKS_API_KEY", text), p


def test_voice_dependencies_are_listed_in_third_party():
    tp = _read("docs/THIRD_PARTY.md")
    for word in ("faster-whisper", "CTranslate2", "Whisper", "numpy"):
        assert word in tp, f"docs/THIRD_PARTY.md does not list {word}"
    assert "faster-whisper>=1.0" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_demo_script_has_no_personal_windows_path():
    demo = _read("docs/DEMO_SCRIPT.md")
    assert "C:\\Users\\" not in demo


def test_submission_has_no_placeholder_left():
    sub = _read("docs/SUBMISSION.md")
    assert "replace with the result" not in sub
    assert "*(replace" not in sub


def test_round1_human_takeover_and_real_apps_claims_hold():
    # HUMAN_TAKEOVER: Mac raises HumanTakeover from its input path and the runner starts the watch.
    assert "raise HumanTakeover" in _read("src/mirx/agents/mac_ax.py")
    runner = _read("src/mirx/agent_runner.py")
    assert "MacTakeoverWatch" in runner and 'self.kind == "mac"' in runner
    assert "human_agent" not in runner
    assert (ROOT / "tests/mac/test_mac_takeover.py").exists()
    assert (ROOT / "tests/mac/test_mac_backend_real.py").exists()
    # REAL_APPS: --url defaults to FLEET_URL or loopback, and .env is loaded by the runner.
    real_apps = _read("docs/REAL_APPS.md")
    assert "`--url` defaults to `FLEET_URL`" in real_apps
    assert 'os.environ.get("FLEET_URL", "http://127.0.0.1:8765")' in runner


def test_round1_doc_changes_match_sources():
    # SKETCH_AND_VOICE intro no longer claims the merge-notes section records what was merged.
    sketch = _read("docs/SKETCH_AND_VOICE.md")
    assert "records what was merged" not in sketch
    # THIRD_PARTY sample claim: stripped player fields, fictional meeting sample.
    match = json.loads(_read("samples/match_9149377385.json"))
    text = json.dumps(match)
    assert "personaname" not in text and "account_id" not in text
    assert "fictional" in _read("samples/meeting_sample.json")
    # ECHO_REVIEW count is a Linux run, not a container-specific one.
    assert "Linux container, 20 Dec" not in _read("docs/ECHO_REVIEW.md")
