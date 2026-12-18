from pathlib import Path

import pytest

from gamedeck import config


def test_defaults_load_all_systems(tmp_path):
    s = config.load(tmp_path / "missing.toml")
    ids = [x.id for x in s.systems]
    for want in ["atari2600", "nes", "snes", "genesis", "n64", "dreamcast", "saturn", "gamecube",
                 "wii", "psx", "ps2", "gb", "gbc", "gba", "nds", "n3ds", "psp"]:
        assert want in ids


def test_user_override_and_new_system(tmp_path):
    user = tmp_path / "c.toml"
    user.write_text(
        '[settings]\nroms_root = "/games"\n'
        '[systems.nes]\ncore = "nestopia"\n'
        '[systems.atari2600]\nenabled = false\n'
        '[systems.msx]\nname = "MSX"\nextensions = [".rom"]\ncommand = "openmsx -cart {rom}"\n'
    )
    s = config.load(user)
    by = {x.id: x for x in s.systems}
    assert "atari2600" not in by
    assert by["nes"].vars["core"] == "nestopia"
    assert by["nes"].rom_dir == Path("/games/nes")
    assert [x.id for x in s.systems][-1] == "msx"
    assert by["msx"].build_command(Path("/g/a b.rom"), "") == ["openmsx", "-cart", str(Path("/g/a b.rom"))]


def test_retroarch_command_keeps_spaces_in_one_arg(tmp_path):
    s = config.load(tmp_path / "missing.toml")
    nes = next(x for x in s.systems if x.id == "nes")
    rom = Path("/roms/nes/Super Mario Bros (USA).nes")
    cmd = nes.build_command(rom, "/cores")
    assert cmd == ["retroarch", "--fullscreen", "-L", "/cores/fceumm_libretro.so", str(rom)]


def test_unknown_emulator_rejected():
    with pytest.raises(config.ConfigError):
        config.build({"systems": {"x": {"emulator": "nope"}}})


def _defaults():
    import tomllib
    with open(config.DEFAULTS_FILE, "rb") as f:
        return tomllib.load(f)


def test_android_overrides():
    s = config.build(_defaults(), android=True)
    assert s.roms_root.as_posix() == "/storage/emulated/0/ROMs"
    assert s.power == {}  # no reboot/shutdown on a phone
    for sys_ in s.systems:
        assert sys_.intent is not None, sys_.id
    nes = next(x for x in s.systems if x.id == "nes")
    intent = nes.build_intent(Path("/storage/emulated/0/ROMs/nes/A B.nes"))
    assert intent["package"] == "com.retroarch.aarch64"
    assert intent["extras"]["LIBRETRO"] == "/data/data/com.retroarch.aarch64/cores/fceumm_libretro_android.so"
    assert intent["extras"]["CONFIGFILE"] == "/storage/emulated/0/GameDeck/retroarch.cfg"
    assert intent["extras"]["ROM"].endswith("A B.nes")


def test_android_system_can_switch_emulator():
    raw = config.deep_merge(_defaults(), {"systems": {"gamecube": {"android": {"emulator": "dolphin"}}}})
    gc = next(x for x in config.build(raw, android=True).systems if x.id == "gamecube")
    assert gc.intent["package"] == "org.dolphinemu.dolphinemu"
    assert gc.build_intent(Path("/r/g.rvz"))["array_extras"]["AutoStartFiles"] == [str(Path("/r/g.rvz"))]
    # ...while the Pi keeps its own launch
    gc_pi = next(x for x in config.build(raw, android=False).systems if x.id == "gamecube")
    assert gc_pi.intent is None and "retroarch" in gc_pi.command


def test_android_needs_intent_launch():
    raw = config.deep_merge(_defaults(), {"systems": {"x": {"command": "foo {rom}"}}})
    with pytest.raises(config.ConfigError):
        config.build(raw, android=True)
