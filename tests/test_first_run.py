"""scripts/first_run.py: a fresh clone needs only a Fireworks key from the person."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("first_run", Path(__file__).resolve().parents[1] / "scripts" / "first_run.py")
first_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(first_run)


def test_env_and_token_are_made_and_the_key_is_the_only_thing_left(tmp_path, monkeypatch):
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    (tmp_path / ".env.example").write_text("# copy me\nFIREWORKS_API_KEY=\nNEXUS_BASE_URL=https://x/v1\nFLEET_TOKEN=\n", encoding="utf-8")
    state = first_run.prepare_env(tmp_path)
    assert state == {"env_made": True, "token_made": True, "key_set": False}
    env = first_run.read_env(tmp_path / ".env")
    assert len(env["FLEET_TOKEN"]) >= 32 and env["FIREWORKS_API_KEY"] == "" and env["NEXUS_BASE_URL"] == "https://x/v1"
    assert (tmp_path / ".env").read_text(encoding="utf-8").startswith("# copy me")       # comments and order kept
    token = env["FLEET_TOKEN"]
    again = first_run.prepare_env(tmp_path)                                               # a second run changes nothing
    assert again == {"env_made": False, "token_made": False, "key_set": False}
    assert first_run.read_env(tmp_path / ".env")["FLEET_TOKEN"] == token


def test_an_existing_env_with_a_key_and_token_is_left_alone(tmp_path):
    (tmp_path / ".env").write_text("FIREWORKS_API_KEY=abc\nFLEET_TOKEN=tok\n", encoding="utf-8")
    before = (tmp_path / ".env").read_text(encoding="utf-8")
    assert first_run.prepare_env(tmp_path) == {"env_made": False, "token_made": False, "key_set": True}
    assert (tmp_path / ".env").read_text(encoding="utf-8") == before


def test_every_part_names_an_extra_that_pyproject_defines():
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    for _what, extra, _module, _needed in first_run.PARTS:
        assert f"\n{extra} = [" in text, extra


def test_a_key_in_the_environment_counts(tmp_path, monkeypatch):
    monkeypatch.setenv("FIREWORKS_API_KEY", "from-the-environment")
    assert first_run.prepare_env(tmp_path)["key_set"] is True
    assert "from-the-environment" not in (tmp_path / ".env").read_text(encoding="utf-8")   # never written to the file


def test_chromium_installed_reads_the_playwright_cache(tmp_path, monkeypatch):
    assert first_run.chromium_installed(tmp_path) is False            # empty cache: the NOTE is shown
    (tmp_path / "chromium-1259").mkdir()
    assert first_run.chromium_installed(tmp_path) is True             # once installed, no NOTE
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path))
    assert first_run.chromium_cache() == tmp_path
