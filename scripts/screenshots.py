"""Render the menus headlessly and save PNGs (dev aid; no window needed).

    python scripts/screenshots.py OUTDIR
"""
import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame  # noqa: E402

from gamedeck import config  # noqa: E402
from gamedeck.app import App  # noqa: E402
from gamedeck.demo import make_demo_roms  # noqa: E402
from gamedeck.input import Action  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "screenshots")
out.mkdir(parents=True, exist_ok=True)
os.environ["XDG_STATE_HOME"] = str(out / "_state")
settings = config.load(out / "_none.toml")
root = make_demo_roms(out / "_roms", settings.systems)
for s in settings.systems:
    s.rom_dir = root / s.vars.get("folder", s.id)
app = App(settings, headless=True)


def step(n=40):
    for _ in range(n):
        app.frame(1 / 60)


def shot(name):
    step()
    pygame.image.save(pygame.transform.scale_by(app.canvas, 2), str(out / f"{name}.png"))


def press(*acts):
    for a in acts:
        app.dispatch(a)
        step(2)


shot("1_systems")
press(Action.RIGHT, Action.RIGHT)
shot("2_systems_snes")
press(Action.ACCEPT, Action.DOWN, Action.DOWN, Action.DOWN)
shot("3_games")
press(Action.SEARCH, Action.DOWN, Action.ACCEPT, Action.ACCEPT)  # "kk"? demo letters
shot("4_search")
press(Action.MENU, Action.BACK)
shot("5_filtered")
press(Action.PLAYERS)
shot("6_players")
press(Action.BACK)
press(Action.MENU)
shot("6_menu")
press(Action.BACK, Action.BACK, Action.BACK)
press(*[Action.RIGHT] * 3)
press(Action.ACCEPT)
shot("7_empty_toast")
print("saved to", out)
