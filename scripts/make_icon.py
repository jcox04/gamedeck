"""Render the app icon and Android splash (gamedeck/data/icon.png, presplash.png)."""
import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame  # noqa: E402

from gamedeck import theme as T  # noqa: E402

pygame.init()
pygame.display.set_mode((1, 1))
out = Path(__file__).resolve().parents[1] / "gamedeck" / "data"


def sun(surf, cx, cy, r):
    for y in range(-r, 1):
        t = (y + r) / r
        if t > 0.55 and (y % 6) < 1 + int((t - 0.55) * 8):
            continue
        half = int((r * r - y * y) ** 0.5)
        surf.fill(T.mix(T.YELLOW, T.PINK, t), (cx - half, cy + y, half * 2, 1))


def grid(surf, horizon):
    w, h = surf.get_size()
    for i in range(-12, 13):
        pygame.draw.line(surf, T.PINK, (w // 2 + i * w // 40, horizon), (w // 2 + i * w // 6, h), 2)
    for i in range(1, 9):
        y = horizon + int((h - horizon) * (i / 8) ** 2)
        pygame.draw.line(surf, T.PINK, (0, y), (w, y), 2)


icon = pygame.Surface((512, 512))
for y in range(512):
    icon.fill(T.mix(T.BG_TOP, T.BG_HORIZON, (y / 330) ** 1.5) if y < 330 else T.FLOOR, (0, y, 512, 1))
sun(icon, 256, 330, 170)
grid(icon, 330)
font = pygame.font.Font(T.FONT_FILE, 112)
for dx, dy, col in ((8, 8, (90, 0, 110)), (0, 0, T.WHITE)):
    text = font.render("GD", False, col)
    icon.blit(text, text.get_rect(center=(256 + dx, 190 + dy)))
pygame.image.save(icon, str(out / "icon.png"))

splash = pygame.Surface((1280, 720))
for y in range(720):
    splash.fill(T.mix(T.BG_TOP, T.BG_HORIZON, (y / 430) ** 1.5) if y < 430 else T.FLOOR, (0, y, 1280, 1))
sun(splash, 640, 430, 150)
grid(splash, 430)
font = pygame.font.Font(T.FONT_FILE, 80)
for dx, dy, col in ((6, 6, (90, 0, 110)), (0, 0, T.WHITE)):
    text = font.render("GAMEDECK", False, col)
    splash.blit(text, text.get_rect(center=(640 + dx, 200 + dy)))
pygame.image.save(splash, str(out / "presplash.png"))
print("wrote", out / "icon.png", out / "presplash.png")
