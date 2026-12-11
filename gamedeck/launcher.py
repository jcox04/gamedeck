"""Run an emulator and wait for it to exit."""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .config import System, state_dir

log = logging.getLogger(__name__)


@dataclass
class LaunchResult:
    ok: bool
    message: str = ""


def launch(system: System, rom: Path, core_dir: str) -> LaunchResult:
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
    log.info("launch: %s", cmd)
    started = time.monotonic()
    with open(logfile, "w", encoding="utf-8", errors="replace") as out:
        out.write(" ".join(cmd) + "\n\n")
        out.flush()
        try:
            rc = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT).returncode
        except OSError as e:
            return LaunchResult(False, f"Could not start {cmd[0]}: {e}")
    elapsed = time.monotonic() - started
    log.info("exit code %s after %.1fs", rc, elapsed)
    if rc != 0 and elapsed < 5:
        return LaunchResult(False, f"{cmd[0]} exited with code {rc} (see {logfile})")
    return LaunchResult(True)
