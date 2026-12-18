"""Run an emulator and wait for it to exit."""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .config import System, state_dir

log = logging.getLogger(__name__)


@dataclass
class LaunchResult:
    ok: bool
    message: str = ""


def is_retroarch(cmd: list[str]) -> bool:
    return bool(cmd) and Path(cmd[0]).name.lower().startswith("retroarch")


def player_config(joypad_indexes: list[int]) -> str:
    """RetroArch settings that put the chosen pads in player order.

    Uses the sdl2 joypad driver so the numbering matches SDL's (and so
    GameDeck's) device indexes."""
    lines = ['input_joypad_driver = "sdl2"']
    for player, index in enumerate(joypad_indexes, start=1):
        lines.append(f'input_player{player}_joypad_index = "{index}"')
    return "\n".join(lines) + "\n"


# RetroArch settings GameDeck applies on Android, where it can't pass
# --appendconfig: touch gamepad that hides when a controller is plugged in,
# hold Start+Select to quit, L3+R3 for the menu.
ANDROID_RETROARCH_SETTINGS = {
    "input_overlay_enable": "true",
    "input_overlay_hide_when_gamepad_connected": "true",
    "input_quit_gamepad_combo": "4",
    "quit_press_twice": "false",
    "input_menu_toggle_gamepad_combo": "2",
    # Fixed save locations so saves can be copied in and backed up:
    # <saves>/<rom name>.srm, no per-core subfolders.
    "savefile_directory": "/storage/emulated/0/GameDeck/saves",
    "savestate_directory": "/storage/emulated/0/GameDeck/states",
    "sort_savefiles_enable": "false",
    "sort_savestates_enable": "false",
    "sort_savefiles_by_content_enable": "false",
    "sort_savestates_by_content_enable": "false",
}


def cfg_value(path: Path, key: str) -> str | None:
    """A key's value from a RetroArch-style cfg file, or None if unset."""
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        k, sep, v = line.partition("=")
        if sep and k.strip() == key:
            return v.strip().strip('"')
    return None


def android_retroarch_settings(cfg: Path, package: str | None) -> dict[str, str]:
    """ANDROID_RETROARCH_SETTINGS plus the touch gamepad, unless one is chosen.

    A config RetroArch didn't create has no overlay file set, so the touch
    controls stay hidden even with input_overlay_enable on. Point it at the
    neo-retropad RetroArch unpacks into its app data on first run.
    """
    values = dict(ANDROID_RETROARCH_SETTINGS)
    if package and not cfg_value(cfg, "input_overlay"):
        overlays = f"/data/user/0/{package}/overlays"
        values["overlay_directory"] = overlays
        values["input_overlay"] = f"{overlays}/gamepads/neo-retropad/neo-retropad.cfg"
    return values


def update_cfg(path: Path, values: dict[str, str]) -> None:
    """Set keys in a RetroArch-style cfg file, keeping everything else."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    seen = set()
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if key in values:
            lines[i] = f'{key} = "{values[key]}"'
            seen.add(key)
    lines += [f'{k} = "{v}"' for k, v in values.items() if k not in seen]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def launch_intent(system: System, rom: Path) -> LaunchResult:
    """Android: hand the game to an emulator app. Returns as soon as it starts."""
    from . import android

    try:
        spec = system.build_intent(rom)
        cfg = spec.get("extras", {}).get("CONFIGFILE")
        if cfg:
            update_cfg(Path(cfg), android_retroarch_settings(Path(cfg), spec.get("package")))
        android.start(spec)
    except Exception as e:  # noqa: BLE001 - shown to the user as a toast
        log.warning("launch failed: %s", e)
        return LaunchResult(False, str(e))
    return LaunchResult(True)


def launch(system: System, rom: Path, core_dir: str,
           joypad_indexes: list[int] | None = None,
           while_running: Callable[[], None] | None = None) -> LaunchResult:
    if system.intent is not None:
        return launch_intent(system, rom)
    try:
        cmd = system.build_command(rom, core_dir)
    except Exception as e:  # bad template in user config
        return LaunchResult(False, str(e))
    if not cmd:
        return LaunchResult(False, f"No command configured for {system.name}")
    if shutil.which(cmd[0]) is None:
        return LaunchResult(False, f"Emulator not installed: {cmd[0]}")
    if "{core}" in system.command:
        core_file = Path(core_dir) / f"{system.vars.get('core')}_libretro.so"
        if not core_file.exists():
            return LaunchResult(False, f"Core missing: {core_file.name}")

    logdir = state_dir()
    logdir.mkdir(parents=True, exist_ok=True)
    logfile = logdir / "last_launch.log"
    if joypad_indexes and is_retroarch(cmd):
        players = logdir / "retroarch-players.cfg"
        players.write_text(player_config(joypad_indexes))
        cmd[1:1] = ["--appendconfig", str(players)]
    log.info("launch: %s", cmd)
    started = time.monotonic()
    with open(logfile, "w", encoding="utf-8", errors="replace") as out:
        out.write(" ".join(cmd) + "\n\n")
        out.flush()
        try:
            proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT)
        except OSError as e:
            return LaunchResult(False, f"Could not start {cmd[0]}: {e}")
        while (rc := proc.poll()) is None:
            if while_running:
                while_running()
            time.sleep(0.1)
    elapsed = time.monotonic() - started
    log.info("exit code %s after %.1fs", rc, elapsed)
    if rc != 0 and elapsed < 5:
        return LaunchResult(False, f"{cmd[0]} exited with code {rc} (see {logfile})")
    return LaunchResult(True)
