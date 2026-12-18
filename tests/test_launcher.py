import sys
from pathlib import Path

from gamedeck import launcher
from gamedeck.config import System


def test_player_config_orders_pads():
    cfg = launcher.player_config([2, 0, 1])
    assert 'input_joypad_driver = "sdl2"' in cfg
    assert 'input_player1_joypad_index = "2"' in cfg
    assert 'input_player3_joypad_index = "1"' in cfg


def test_is_retroarch():
    assert launcher.is_retroarch(["/usr/bin/retroarch", "-L", "x"])
    assert not launcher.is_retroarch(["dolphin-emu"])
    assert not launcher.is_retroarch([])


def test_appendconfig_inserted_for_retroarch(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    seen = {}

    class FakePopen:
        def __init__(self, cmd, **kw):
            seen["cmd"] = cmd

        def poll(self):
            return 0

    monkeypatch.setattr(launcher.shutil, "which", lambda c: c)
    monkeypatch.setattr(launcher.subprocess, "Popen", FakePopen)
    sys_ = System(id="x", name="X", short="X", maker="", year=0, color=(0, 0, 0),
                  rom_dir=tmp_path, extensions=(".x",), command="retroarch -f {rom}")
    rom = tmp_path / "a b.x"
    assert launcher.launch(sys_, rom, "", [1, 0]).ok
    cmd = seen["cmd"]
    assert cmd[:2] == ["retroarch", "--appendconfig"]
    assert Path(cmd[2]).read_text().count("joypad_index") == 2
    assert cmd[-1] == str(rom)


def test_update_cfg_keeps_other_keys(tmp_path):
    cfg = tmp_path / "ra.cfg"
    cfg.write_text('video_driver = "gl"\ninput_overlay_enable = "false"\n')
    launcher.update_cfg(cfg, {"input_overlay_enable": "true", "quit_press_twice": "false"})
    text = cfg.read_text()
    assert 'video_driver = "gl"' in text
    assert 'input_overlay_enable = "true"' in text and "false\"\ninput_overlay" not in text
    assert 'quit_press_twice = "false"' in text


def test_intent_launch_writes_cfg_and_starts(tmp_path, monkeypatch):
    import types

    started = []
    fake = types.ModuleType("gamedeck.android")
    fake.start = lambda spec: started.append(spec)
    monkeypatch.setitem(sys.modules, "gamedeck.android", fake)
    import gamedeck
    monkeypatch.setattr(gamedeck, "android", fake, raising=False)
    cfg = tmp_path / "GameDeck" / "retroarch.cfg"
    sys_ = System(id="nes", name="NES", short="NES", maker="", year=0, color=(0, 0, 0),
                  rom_dir=tmp_path, extensions=(".nes",), command="", vars={"core": "fceumm"},
                  intent={"package": "p", "extras": {"ROM": "{rom}", "CONFIGFILE": str(cfg)}})
    assert launcher.launch(sys_, tmp_path / "a.nes", "").ok
    assert started[0]["extras"]["ROM"] == str(tmp_path / "a.nes")
    assert 'input_overlay_hide_when_gamepad_connected = "true"' in cfg.read_text()

    fake.start = lambda spec: (_ for _ in ()).throw(RuntimeError("Emulator app not installed: p"))
    result = launcher.launch(sys_, tmp_path / "a.nes", "")
    assert not result.ok and "not installed" in result.message


def test_android_overlay_default_and_kept(tmp_path):
    from gamedeck.launcher import android_retroarch_settings

    cfg = tmp_path / "retroarch.cfg"
    cfg.write_text('input_overlay = ""\n', encoding="utf-8")
    v = android_retroarch_settings(cfg, "com.retroarch.aarch64")
    assert v["input_overlay"] == (
        "/data/user/0/com.retroarch.aarch64/overlays/gamepads/neo-retropad/neo-retropad.cfg")
    assert v["input_overlay_enable"] == "true"

    cfg.write_text('input_overlay = "/sdcard/my/pad.cfg"\n', encoding="utf-8")
    assert "input_overlay" not in android_retroarch_settings(cfg, "com.retroarch.aarch64")
