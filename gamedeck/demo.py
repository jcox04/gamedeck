"""Generate empty placeholder ROM files so the menus can be tried without games."""

from __future__ import annotations

import random
from pathlib import Path

from .config import System

A = ["Neon", "Turbo", "Cosmic", "Pixel", "Laser", "Shadow", "Crystal", "Thunder", "Galactic",
     "Retro", "Chrome", "Midnight", "Hyper", "Solar", "Arcade", "Vector", "Mega", "Ultra"]
B = ["Racer", "Knights", "Quest", "Blaster", "Odyssey", "Ninja", "Drift", "Patrol", "Legends",
     "Fighter", "Dungeon", "Rally", "Commando", "Saga", "Striker", "Runner", "Pinball", "Golf"]
TAGS = ["(USA)", "(Europe)", "(Japan)", "(USA) (Rev 1)", "(World)"]


def make_demo_roms(root: Path, systems: list[System]) -> Path:
    rnd = random.Random(1985)
    for i, s in enumerate(systems):
        if i % 6 == 5:  # leave some systems empty to show that state
            continue
        folder = root / s.vars.get("folder", s.id)
        folder.mkdir(parents=True, exist_ok=True)
        ext = s.extensions[0] if s.extensions else ".bin"
        for _ in range(rnd.randint(8, 140)):
            name = f"{rnd.choice(A)} {rnd.choice(B)}"
            if rnd.random() < 0.3:
                name += f" {rnd.randint(2, 4)}"
            (folder / f"{name} {rnd.choice(TAGS)}{ext}").touch()
    return root
