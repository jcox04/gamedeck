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

from .platform import IS_ANDROID, SHARED_STORAGE, app_private_dir

DATA_DIR = Path(__file__).parent / "data"
DEFAULTS_FILE = DATA_DIR / "systems.toml"


def user_config_path() -> Path:
    env = os.environ.get("GAMEDECK_CONFIG")
    if env:
        return Path(env).expanduser()
    if IS_ANDROID:  # somewhere the user can reach with the Files app
        return SHARED_STORAGE / "GameDeck" / "config.toml"
    base = os.environ.get("XDG_CONFIG_HOME") or "~/.config"
    return Path(base).expanduser() / "gamedeck" / "config.toml"


def state_dir() -> Path:
    if IS_ANDROID:
        return app_private_dir() / "state"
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
    # Android: launch by intent instead of a command (see [emulators.*.android]).
    intent: dict[str, Any] | None = None
    globals: dict[str, Any] = field(default_factory=dict)

    def _values(self, rom: Path, core_dir: str) -> dict[str, Any]:
        values = {k: v for k, v in self.globals.items() if isinstance(v, (str, int, float))}
        values.update({k: v for k, v in self.vars.items() if isinstance(v, (str, int, float))})
        values.update(
            rom=str(rom),
            rom_dir=str(rom.parent),
            core_dir=core_dir,
            home=str(Path.home()),
        )
        return values

    def build_command(self, rom: Path, core_dir: str) -> list[str]:
        """Split the template like a shell would, then fill each argument."""
        values = self._values(rom, core_dir)
        try:
            return [arg.format_map(values) for arg in shlex.split(self.command)]
        except KeyError as e:
            raise ConfigError(f"{self.id}: command uses unknown placeholder {e}") from None

    def build_intent(self, rom: Path, core_dir: str = "") -> dict[str, Any]:
        """The intent table with every string's placeholders filled in."""
        values = self._values(rom, core_dir)

        def fill(v):
            if isinstance(v, str):
                return v.format_map(values)
            if isinstance(v, list):
                return [fill(x) for x in v]
            if isinstance(v, dict):
                return {k: fill(x) for k, x in v.items()}
            return v

        try:
            return fill(self.intent or {})
        except KeyError as e:
            raise ConfigError(f"{self.id}: intent uses unknown placeholder {e}") from None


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
    retroarch_config: str = ""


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


INTENT_KEYS = ("package", "activity", "action", "extras", "array_extras", "data", "flags")


def _for_platform(table: dict, android: bool) -> dict:
    """On Android, an [x.android] sub-table overrides x's own keys."""
    if android and isinstance(table.get("android"), dict):
        return deep_merge(table, table["android"])
    return table


def _launch_spec(t: dict) -> tuple[str, dict | None]:
    if "package" in t:
        return "", {k: t[k] for k in INTENT_KEYS if k in t}
    return t.get("command", ""), None


def build(raw: dict, android: bool | None = None) -> Settings:
    android = IS_ANDROID if android is None else android
    s = _for_platform(raw.get("settings", {}), android)
    roms_root = Path(s.get("roms_root", "~/roms")).expanduser()
    emulators = {k: _for_platform(v, android) for k, v in raw.get("emulators", {}).items()}
    globals_ = {k: v for k, v in s.items() if isinstance(v, str)}

    systems = []
    for sid, t in raw.get("systems", {}).items():
        t = _for_platform(t, android)
        if t.get("enabled", True) is False:
            continue
        if "command" in t or "package" in t:
            command, intent = _launch_spec(t)
        else:
            emu = t.get("emulator")
            if emu not in emulators:
                raise ConfigError(f"system {sid!r}: unknown emulator {emu!r}")
            command, intent = _launch_spec(emulators[emu])
        if android and intent is None:
            raise ConfigError(f"system {sid!r}: no Android launch configured")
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
                intent=intent,
                globals=globals_,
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
        power={k: v for k, v in s.get("power", {}).items() if v},
        systems=systems,
        retroarch_config=str(s.get("retroarch_config", "")),
    )
