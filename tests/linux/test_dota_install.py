"""Offline tests for scripts/linux/dota_install.py against a temporary fake game tree."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

import dota_install  # noqa: E402


def fake_dota(tmp_path, with_bots_example=True):
    dota = tmp_path / "Steam" / "steamapps" / "common" / "dota 2 beta" / "game" / "dota"
    (dota / "cfg").mkdir(parents=True)
    (dota / "scripts" / "vscripts").mkdir(parents=True)
    if with_bots_example:
        ex = dota / "scripts" / "vscripts" / "bots_example"
        (ex / "nested").mkdir(parents=True)
        (ex / "team_desires.lua").write_text("-- valve example desires\n", encoding="utf-8")
        (ex / "hero_selection.lua").write_text("-- valve example selection\n", encoding="utf-8")
        (ex / "mode_defend_ally_generic.lua").write_text("-- valve example mode\n", encoding="utf-8")
        (ex / "nested" / "helper.lua").write_text("-- nested helper\n", encoding="utf-8")
    return dota


def test_check_is_read_only_and_never_prints_tokens(tmp_path, monkeypatch):
    monkeypatch.setenv("GSI_TOKEN", "gsi-secret-value-123")
    monkeypatch.setenv("BOT_TOKEN", "bot-secret-value-456")
    dota = fake_dota(tmp_path)
    info = dota_install.locate(dota)
    text = dota_install.check_text(info, tmp_path / "manifest.json")
    assert "--apply would" in text and "present" in text
    assert "gsi-secret-value-123" not in text and "bot-secret-value-456" not in text
    assert "set in .env" in text
    assert not (dota / "scripts" / "vscripts" / "bots").exists()
    assert not (dota / "cfg" / "gamestate_integration").exists()


def test_apply_writes_everything_and_undo_removes_it(tmp_path, monkeypatch):
    monkeypatch.setenv("GSI_TOKEN", "gsi-secret-value-123")
    monkeypatch.setenv("BOT_TOKEN", "bot-secret-value-456")
    dota = fake_dota(tmp_path)
    info = dota_install.locate(dota)
    manifest = tmp_path / "runs" / "manifest.json"
    backup = tmp_path / "runs" / "backup"
    out = dota_install.apply(info, manifest, backup)
    joined = "\n".join(out)
    assert "gsi-secret-value-123" not in joined and "bot-secret-value-456" not in joined
    bots = dota / "scripts" / "vscripts" / "bots"
    assert (bots / "mode_defend_ally_generic.lua").is_file()
    assert (bots / "nested" / "helper.lua").is_file()
    assert (bots / "team_desires.lua").read_text(encoding="utf-8") == \
        (ROOT / "src" / "mirx" / "dota" / "team_desires.lua").read_text(encoding="utf-8")
    bridge = (bots / "strategy_bridge.lua").read_text(encoding="utf-8")
    assert 'local BRIDGE_TOKEN = "bot-secret-value-456"' in bridge
    assert "CreateRemoteHTTPRequest" in bridge and "io.open" not in bridge
    # Mirx hero_selection replaces Valve's example: picks only for bot slots (IsPlayerBot)
    hero_sel = (bots / "hero_selection.lua").read_text(encoding="utf-8")
    assert hero_sel == (ROOT / "src" / "mirx" / "dota" / "hero_selection.lua").read_text(encoding="utf-8")
    assert "IsPlayerBot" in hero_sel and "SelectHero" in hero_sel
    ability = (bots / "ability_item_usage_generic.lua").read_text(encoding="utf-8")
    assert "group_move" in ability and ability == (ROOT / "src" / "mirx" / "dota" / "ability_item_usage_generic.lua").read_text(encoding="utf-8")
    assert hero_sel != "-- valve example selection\n"
    cfg = dota / "cfg" / "gamestate_integration" / "gamestate_integration_mirx.cfg"
    cfg_text = cfg.read_text(encoding="utf-8")
    assert "http://127.0.0.1:8780/gsi?token=gsi-secret-value-123" in cfg_text
    assert "gsi-secret-value-123" not in joined
    assert str(bots) in joined and str(cfg) in joined
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert str(cfg) in data["created"] and str(bots / "team_desires.lua") in data["created"]
    # example files copied but the source is untouched
    assert (dota / "scripts" / "vscripts" / "bots_example" / "team_desires.lua").read_text() == \
        "-- valve example desires\n"

    undo_out = "\n".join(dota_install.undo(manifest, backup))
    assert "undo complete" in undo_out
    assert not bots.exists()
    assert not cfg.exists()
    assert not manifest.exists()
    assert (dota / "scripts" / "vscripts" / "bots_example" / "team_desires.lua").is_file()


def test_apply_and_undo_keep_a_preexisting_bots_folder_and_restore_overwritten_files(tmp_path, monkeypatch):
    monkeypatch.setenv("GSI_TOKEN", "gsi-secret")
    monkeypatch.setenv("BOT_TOKEN", "bot-secret")
    dota = fake_dota(tmp_path)
    bots = dota / "scripts" / "vscripts" / "bots"
    bots.mkdir(parents=True)
    (bots / "my_custom_bot.lua").write_text("-- mine\n", encoding="utf-8")
    (bots / "strategy_bridge.lua").write_text("-- old bridge\n", encoding="utf-8")
    gsi_dir = dota / "cfg" / "gamestate_integration"
    gsi_dir.mkdir(parents=True)
    cfg = gsi_dir / "gamestate_integration_mirx.cfg"
    cfg.write_text('"old config"\n', encoding="utf-8")
    info = dota_install.locate(dota)
    manifest = tmp_path / "m.json"
    backup = tmp_path / "b"
    dota_install.apply(info, manifest, backup)
    assert (bots / "my_custom_bot.lua").read_text() == "-- mine\n"
    assert 'BRIDGE_TOKEN = "bot-secret"' in (bots / "strategy_bridge.lua").read_text()
    assert "gsi-secret" in cfg.read_text()
    dota_install.undo(manifest, backup)
    assert (bots / "my_custom_bot.lua").read_text() == "-- mine\n"
    assert (bots / "strategy_bridge.lua").read_text() == "-- old bridge\n"
    assert not (bots / "team_desires.lua").exists()
    assert not (bots / "hero_selection.lua").exists()
    assert not (bots / "mode_defend_ally_generic.lua").exists()
    assert cfg.read_text() == '"old config"\n'


def test_apply_refuses_missing_example_bots_or_missing_game(tmp_path, monkeypatch):
    monkeypatch.setenv("GSI_TOKEN", "g")
    monkeypatch.setenv("BOT_TOKEN", "b")
    dota = fake_dota(tmp_path, with_bots_example=False)
    info = dota_install.locate(dota)
    with pytest.raises(RuntimeError, match="example bots"):
        dota_install.apply(info, tmp_path / "m.json", tmp_path / "b")
    missing = dota_install.locate(tmp_path / "nope")
    assert missing["found"] is False
    with pytest.raises(RuntimeError, match="not found"):
        dota_install.apply(missing, tmp_path / "m.json", tmp_path / "b")
    assert "not found" in dota_install.check_text(missing)


def test_undo_without_manifest_is_harmless(tmp_path):
    out = dota_install.undo(tmp_path / "none.json", tmp_path / "nobackup")
    assert "nothing to undo" in "\n".join(out)


def test_cli_check_with_dota_dir(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GSI_TOKEN", "cli-secret")
    dota = fake_dota(tmp_path)
    monkeypatch.setattr(sys, "argv", ["dota_install.py", "--check", "--dota-dir", str(dota)])
    assert dota_install.main() == 0
    out = capsys.readouterr().out
    assert str(dota) in out and "cli-secret" not in out
    assert not (dota / "scripts" / "vscripts" / "bots").exists()


def test_stronger_mode_desires_ship_off_and_install_only_with_the_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("GSI_TOKEN", "gsi")
    monkeypatch.setenv("BOT_TOKEN", "bot")
    dota = fake_dota(tmp_path)
    info = dota_install.locate(dota)
    bots = dota / "scripts" / "vscripts" / "bots"
    out = "\n".join(dota_install.apply(info, tmp_path / "m1.json", tmp_path / "b1"))
    assert "stronger mode desires: OFF" in out
    assert not (bots / "mode_mirx_roam.lua").exists() and not (bots / "mode_mirx_push.lua").exists()
    dota_install.undo(tmp_path / "m1.json", tmp_path / "b1")
    out2 = "\n".join(dota_install.apply(info, tmp_path / "m2.json", tmp_path / "b2",
                                        stronger_desires=True))
    assert "stronger mode desires: OFF" not in out2
    for name in ("mode_mirx_roam.lua", "mode_mirx_push.lua"):
        text = (bots / name).read_text(encoding="utf-8")
        assert "Mirx.Current()" in text and "BOT_MODE_DESIRE_ABSOLUTE" in text
        assert f'"/strategy_bridge"' in text
    dota_install.undo(tmp_path / "m2.json", tmp_path / "b2")
    assert not (bots / "mode_mirx_roam.lua").exists() and not (bots / "mode_mirx_push.lua").exists()
