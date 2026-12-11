"""Load settings and system definitions.

Defaults ship in gamedeck/data/systems.toml. A user file (default
~/.config/gamedeck/config.toml, or $GAMEDECK_CONFIG) is deep-merged on top, so
the device can override any key or add whole new systems without touching the
code -- that is how new platforms get added.
"""

from __future__ import annotations

import os
import shlex
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).parent / "data"
DEFAULTS_FILE = DATA_DIR / "systems.toml"


def user_config_path() -> Path:
    env = os.environ.get("GAMEDECK_CONFIG")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or "~/.config"
    return Path(base).expanduser() / "gamedeck" / "config.toml"


def state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or "~/.local/state"
    return Path(base).expanduser() / "gamedeck"


class ConfigError(Exception):
    pass


@dataclass
class System:
    id: str
    name: str
    short: str
    maker: str
    year: int
    color: tuple[int, int, int]
    rom_dir: Path
    extensions: tuple[str, ...]
    command: str
    vars: dict[str, Any] = field(default_factory=dict)

    def build_command(self, rom: Path, core_dir: str) -> list[str]:
        """Split the template like a shell would, then fill each argument."""
        values = {k: v for k, v in self.vars.items() if isinstance(v, (str, int, float))}
        values.update(
            rom=str(rom),
            rom_dir=str(rom.parent),
            core_dir=core_dir,
            home=str(Path.home()),
        )
        try:
            return [arg.format_map(values) for arg in shlex.split(self.command)]
        except KeyError as e:
            raise ConfigError(f"{self.id}: command uses unknown placeholder {e}") from None


@dataclass
class Settings:
    roms_root: Path
    core_dir: str
    fullscreen: bool
    scanlines: bool
    show_empty_systems: bool
    swap_ab: bool
    release_display_on_launch: str  # auto | true | false
    player_select: str
    power: dict[str, str]
    systems: list[System]


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def parse_color(value: str) -> tuple[int, int, int]:
    s = value.lstrip("#")
    if len(s) != 6:
        raise ConfigError(f"bad color {value!r}, expected #rrggbb")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _choice(value, allowed, key):
    if value not in allowed:
        raise ConfigError(f"{key} must be one of {', '.join(allowed)}, not {value!r}")
    return value


def load(user_file: Path | None = None) -> Settings:
    with open(DEFAULTS_FILE, "rb") as f:
        raw = tomllib.load(f)
    user_file = user_file or user_config_path()
    if user_file.exists():
        with open(user_file, "rb") as f:
            raw = deep_merge(raw, tomllib.load(f))
    return build(raw)


def build(raw: dict) -> Settings:
    s = raw.get("settings", {})
    roms_root = Path(s.get("roms_root", "~/roms")).expanduser()
    emulators = raw.get("emulators", {})

    systems = []
    for sid, t in raw.get("systems", {}).items():
        if t.get("enabled", True) is False:
            continue
        if "command" in t:
            command = t["command"]
        else:
            emu = t.get("emulator")
            if emu not in emulators:
                raise ConfigError(f"system {sid!r}: unknown emulator {emu!r}")
            command = emulators[emu]["command"]
        folder = Path(t.get("folder", sid)).expanduser()
        systems.append(
            System(
                id=sid,
                name=t.get("name", sid),
                short=t.get("short", sid.upper()),
                maker=t.get("maker", ""),
                year=int(t.get("year", 0)),
                color=parse_color(t.get("color", "#ff2a6d")),
                rom_dir=folder if folder.is_absolute() else roms_root / folder,
                extensions=tuple(e.lower() for e in t.get("extensions", [])),
                command=command,
                vars=t,
            )
        )

    return Settings(
        roms_root=roms_root,
        core_dir=str(Path(s["core_dir"]).expanduser()) if s.get("core_dir") else "",
        fullscreen=bool(s.get("fullscreen", True)),
        scanlines=bool(s.get("scanlines", True)),
        show_empty_systems=bool(s.get("show_empty_systems", True)),
        swap_ab=bool(s.get("swap_ab", False)),
        release_display_on_launch=_choice(str(s.get("release_display_on_launch", "auto")).lower(),
                                          ("auto", "true", "false"), "release_display_on_launch"),
        player_select=_choice(s.get("player_select", "auto"), ("auto", "always", "never"), "player_select"),
        power=dict(s.get("power", {})),
        systems=systems,
    )
