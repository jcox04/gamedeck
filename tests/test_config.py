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
