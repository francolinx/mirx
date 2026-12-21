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


def _ready_parts():
    return [("part", "dev", True, True)]


def test_exit_code_is_non_zero_when_the_key_is_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    monkeypatch.setattr(first_run, "installed", _ready_parts)
    (tmp_path / ".env.example").write_text("FIREWORKS_API_KEY=\nFLEET_TOKEN=\n", encoding="utf-8")
    rc = first_run.main([], root=tmp_path)
    out = capsys.readouterr().out
    assert rc == 1 and "NOT READY YET" in out and "TODO  FIREWORKS_API_KEY" in out


def test_exit_code_is_zero_when_everything_is_ready(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setattr(first_run, "installed", _ready_parts)
    (tmp_path / ".env.example").write_text("FIREWORKS_API_KEY=\nFLEET_TOKEN=\n", encoding="utf-8")
    rc = first_run.main([], root=tmp_path)
    out = capsys.readouterr().out
    assert rc == 0 and "READY" in out


def test_check_loads_the_given_root_env_not_the_repo_env(tmp_path, monkeypatch, capsys):
    import types
    import mirx.env as env_mod
    import mirx.router as router_mod
    seen = []
    monkeypatch.setattr(env_mod, "load_dotenv", lambda path=None: seen.append(path))

    class FakeRouter:
        def __init__(self, *a, **k):
            pass

        def call(self, *a, **k):
            return types.SimpleNamespace(latency_ms=1, served_model="auto")

    monkeypatch.setattr(router_mod, "Router", FakeRouter)
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setattr(first_run, "installed", _ready_parts)
    (tmp_path / ".env.example").write_text("FIREWORKS_API_KEY=\nFLEET_TOKEN=\n", encoding="utf-8")
    rc = first_run.main(["--check"], root=tmp_path)
    out = capsys.readouterr().out
    assert rc == 0 and "READY" in out
    assert seen == [tmp_path / ".env"]


def test_pyproject_metadata_and_extras_cover_their_imports():
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert 'readme = "README.md"' in text and 'license = "MIT"' in text and 'license-files = ["LICENSE"]' in text
    for line in ("browser = [", "mac = [", "voice = ["):
        assert line in text
    import tomllib
    data = tomllib.loads(text)["project"]["optional-dependencies"]
    assert {"playwright>=1.40", "websockets>=12", "Pillow"} <= set(data["browser"])
    assert {"pyobjc-framework-Vision", "Pillow"} <= set(data["mac"])
    assert {"faster-whisper>=1.0", "numpy>=1.26"} <= set(data["voice"])
