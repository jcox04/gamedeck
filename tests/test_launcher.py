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
