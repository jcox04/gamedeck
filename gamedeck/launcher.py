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


def launch(system: System, rom: Path, core_dir: str,
           joypad_indexes: list[int] | None = None,
           while_running: Callable[[], None] | None = None) -> LaunchResult:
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
