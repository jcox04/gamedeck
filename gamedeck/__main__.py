"""python -m gamedeck [--windowed] [--config FILE] [--roms DIR] [--demo]"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
# SDL hints (read from the environment, so set before pygame starts):
# keep the fullscreen window when an emulator takes focus, keep reading pads
# while it runs, and don't expose Android's accelerometer as a joystick
# (tilting the phone would otherwise move the menu cursor).
for _hint, _value in (
    ("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS", "0"),
    ("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1"),
    ("SDL_ACCELEROMETER_AS_JOYSTICK", "0"),
):
    os.environ.setdefault(_hint, _value)

from . import config  # noqa: E402
from .demo import make_demo_roms  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gamedeck", description="Retro console frontend")
    p.add_argument("--windowed", action="store_true", help="run in a window instead of fullscreen")
    p.add_argument("--config", type=Path, help="user config file (default ~/.config/gamedeck/config.toml)")
    p.add_argument("--roms", type=Path, help="override roms_root")
    p.add_argument("--demo", action="store_true", help="browse a generated set of dummy ROM files")
    p.add_argument("--list", action="store_true", help="print systems and game counts, then exit")
    args = p.parse_args(argv)

    logdir = config.state_dir()
    logdir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(logdir / "gamedeck.log", encoding="utf-8"), logging.StreamHandler()],
    )

    try:
        settings = config.load(args.config)
    except (config.ConfigError, OSError, ValueError) as e:
        print(f"gamedeck: config error: {e}", file=sys.stderr)
        return 2
    if args.demo:
        args.roms = make_demo_roms(logdir / "demo-roms", settings.systems)
    if args.roms:
        root = args.roms.expanduser()
        for s in settings.systems:
            if not Path(s.vars.get("folder", s.id)).is_absolute():
                s.rom_dir = root / s.vars.get("folder", s.id)
        settings.roms_root = root

    if args.list:
        from .library import scan_system

        for s in settings.systems:
            print(f"{s.short:>8}  {len(scan_system(s)):5d}  {s.rom_dir}")
        return 0

    from .app import App

    App(settings, windowed=args.windowed).run()
    if config.IS_ANDROID:
        from . import android

        android.exit_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
