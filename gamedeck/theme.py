"""80s synthwave look: neon text, a striped sun, a scrolling perspective grid,
and CRT scanlines. Everything is drawn at a small internal resolution and
scaled up by the GPU with nearest-neighbour filtering for chunky pixels."""

from __future__ import annotations

import math
import random

import pygame

from .config import DATA_DIR

W, H = 640, 360
HORIZON = 206

BG_TOP = (10, 2, 30)
BG_HORIZON = (60, 8, 80)
FLOOR = (8, 0, 22)
PINK = (255, 42, 160)
CYAN = (40, 240, 255)
YELLOW = (255, 220, 60)
WHITE = (240, 240, 255)
DIM = (140, 120, 180)
PANEL = (14, 4, 34)

FONT_FILE = DATA_DIR / "fonts" / "PressStart2P-Regular.ttf"


class Fonts:
    def __init__(self):
        self._cache: dict[int, pygame.font.Font] = {}
        self._text: dict[tuple, pygame.Surface] = {}

    def font(self, size: int) -> pygame.font.Font:
        if size not in self._cache:
            try:
                self._cache[size] = pygame.font.Font(FONT_FILE, size)
            except (OSError, FileNotFoundError):
                self._cache[size] = pygame.font.Font(None, size * 2)
        return self._cache[size]

    def render(self, text: str, size: int, color, glow=None) -> pygame.Surface:
        key = (text, size, color, glow)
        surf = self._text.get(key)
        if surf is None:
            f = self.font(size)
            core = f.render(text, False, color)
            if glow:
                pad = 2
                surf = pygame.Surface((core.get_width() + pad * 2, core.get_height() + pad * 2), pygame.SRCALPHA)
                halo = f.render(text, False, glow)
                halo.set_alpha(90)
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
                    surf.blit(halo, (pad + dx, pad + dy))
                surf.blit(core, (pad, pad))
            else:
                surf = core
            if len(self._text) > 600:
                self._text.clear()
            self._text[key] = surf
        return surf

    def draw(self, target, text, size, color, pos, anchor="topleft", glow=None):
        surf = self.render(text, size, color, glow)
        rect = surf.get_rect(**{anchor: pos})
        target.blit(surf, rect)
        return rect

    def fit(self, text: str, size: int, width: int) -> str:
        """Truncate with an ellipsis to fit a pixel width."""
        f = self.font(size)
        if f.size(text)[0] <= width:
            return text
        while text and f.size(text + "...")[0] > width:
            text = text[:-1]
        return text.rstrip() + "..."

    def wrap(self, text: str, size: int, width: int, max_lines: int = 4) -> list[str]:
        f = self.font(size)
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if f.size(trial)[0] <= width:
                line = trial
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = self.fit(lines[-1] + " ...", size, width)
        return [self.fit(l, size, width) for l in lines]


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


class Backdrop:
    def __init__(self, scanlines: bool = True):
        self.time = 0.0
        self.sky = self._make_sky()
        self.stars = [(random.randrange(W), random.randrange(HORIZON - 40), random.random() * 6.28)
                      for _ in range(70)]
        self.scan = self._make_scanlines() if scanlines else None

    def _make_sky(self) -> pygame.Surface:
        s = pygame.Surface((W, H))
        for y in range(HORIZON):
            s.fill(mix(BG_TOP, BG_HORIZON, (y / HORIZON) ** 1.6), (0, y, W, 1))
        s.fill(FLOOR, (0, HORIZON, W, H - HORIZON))
        # Striped sun sitting on the horizon.
        r, cx, cy = 74, W // 2, HORIZON - 18
        sun = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        for y in range(r * 2):
            t = y / (r * 2)
            half = math.sqrt(max(0, r * r - (y - r) ** 2))
            # Gaps widen toward the bottom of the sun.
            if t > 0.45:
                band = int((t - 0.45) * 30)
                if (y % 9) < 1 + band // 2:
                    continue
            sun.fill(mix(YELLOW, PINK, t), (r - half, y, half * 2, 1))
        s.blit(sun, (cx - r, cy - r), (0, 0, r * 2, r + 18))
        # Mountain silhouette.
        pts = [(0, HORIZON)]
        rnd = random.Random(7)
        x = 0
        while x < W:
            x += rnd.randint(18, 46)
            far = abs(x - W / 2) / (W / 2)
            pts.append((x, HORIZON - int(rnd.randint(6, 34) * (0.3 + far))))
        pts.append((W, HORIZON))
        pygame.draw.polygon(s, (24, 4, 46), pts)
        pygame.draw.lines(s, (120, 30, 160), False, pts[1:-1], 1)
        return s

    def _make_scanlines(self) -> pygame.Surface:
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(0, H, 2):
            s.fill((0, 0, 0, 55), (0, y, W, 1))
        return s

    def update(self, dt: float) -> None:
        self.time += dt

    def draw(self, surf: pygame.Surface, accent=PINK) -> None:
        surf.blit(self.sky, (0, 0))
        for x, y, ph in self.stars:
            b = 0.5 + 0.5 * math.sin(self.time * 2 + ph)
            surf.set_at((x, y), mix((60, 40, 100), WHITE, b))
        # Perspective grid.
        grid = mix(accent, (80, 0, 120), 0.25)
        vx = W // 2
        for i in range(-18, 19):
            pygame.draw.line(surf, grid, (vx + i * 12, HORIZON), (vx + i * 120, H))
        offset = (self.time * 0.6) % 1.0
        for i in range(14):
            z = (i + 1 - offset) / 14
            y = HORIZON + int((H - HORIZON) * z * z)
            if y > HORIZON:
                pygame.draw.line(surf, mix(FLOOR, grid, min(1, z * 2)), (0, y), (W, y))
        pygame.draw.line(surf, accent, (0, HORIZON), (W, HORIZON))

    def overlay(self, surf: pygame.Surface) -> None:
        if self.scan:
            surf.blit(self.scan, (0, 0))


def panel(surf, rect, border=CYAN, alpha=215):
    r = pygame.Rect(rect)
    p = pygame.Surface(r.size, pygame.SRCALPHA)
    p.fill((*PANEL, alpha))
    surf.blit(p, r)
    pygame.draw.rect(surf, border, r, 1)
    pygame.draw.rect(surf, mix(border, PANEL, 0.6), r.inflate(4, 4), 1)
