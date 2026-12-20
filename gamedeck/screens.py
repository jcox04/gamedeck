"""Menu screens. Each screen gets Actions (from input.py), may consume raw
events (search typing), and draws onto the 640x360 internal surface."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Callable

import pygame

from . import theme as T
from .input import Action, Device
from .library import Game, search
from .platform import IS_ANDROID

if TYPE_CHECKING:
    from .app import App
    from .config import System


class Screen:
    overlay = False  # draw the screen underneath first

    def __init__(self, app: "App"):
        self.app = app
        # Tap targets, refilled by draw(): (rect, callback), topmost last.
        self.hits: list[tuple[pygame.Rect, Callable[[], None]]] = []

    @property
    def accent(self):
        return T.PINK

    def action(self, a: Action) -> None: ...
    def event(self, ev: pygame.event.Event) -> bool:
        return False
    def update(self, dt: float) -> None: ...
    def draw(self, surf: pygame.Surface) -> None: ...

    # -- touch / mouse ---------------------------------------------------------
    def tap(self, pos: tuple[int, int]) -> None:
        for rect, callback in reversed(self.hits):
            if rect.collidepoint(pos):
                callback()
                return

    def drag(self, dx: float, dy: float) -> None: ...
    def drag_end(self) -> None: ...


Hint = tuple[str, str, "Action | None"]


def draw_hints(owner: Screen, surf, hints: list[Hint]):
    """Button legend along the bottom; only the top-most screen shows one.
    Each hint with an action is also a touch button."""
    app = owner.app
    if app.stack[-1] is not owner:
        return
    f = app.fonts
    widths = [f.font(8).size(b)[0] + 8 + 6 + f.font(8).size(l)[0] for b, l, _ in hints]
    x = (T.W - (sum(widths) + 18 * (len(hints) - 1))) // 2
    y = T.H - 18
    for (button, label, action), w in zip(hints, widths):
        bw = f.font(8).size(button)[0] + 8
        r = pygame.Rect(x, y - 2, bw, 13)
        pygame.draw.rect(surf, T.CYAN, r, border_radius=3)
        f.draw(surf, button, 8, T.BG_TOP, (r.centerx, r.centery + 1), "center")
        f.draw(surf, label, 8, T.WHITE, (r.right + 6, y + 1))
        if action is not None:
            # Generous touch target: the whole badge + label, extra height.
            app.hint_rects.append((pygame.Rect(x - 6, y - 10, w + 12, 30), action))
        x += w + 18


def chrome_text(app: "App", text: str, size: int) -> pygame.Surface:
    """White text multiplied by a sunset gradient, with a dark drop shadow."""
    core = app.fonts.font(size).render(text, False, T.WHITE)
    w, h = core.get_size()
    grad = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        t = y / max(1, h - 1)
        c = T.mix(T.CYAN, T.WHITE, t / 0.5) if t < 0.5 else T.mix(T.PINK, T.YELLOW, (t - 0.5) / 0.5)
        grad.fill((*c, 255), (0, y, w, 1))
    core.blit(grad, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    out = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
    shadow = app.fonts.font(size).render(text, False, (90, 0, 110))
    out.blit(shadow, (3, 3))
    out.blit(core, (0, 0))
    return out


# ---------------------------------------------------------------------------
class SystemScreen(Screen):
    def __init__(self, app: "App"):
        super().__init__(app)
        self.title = chrome_text(app, "GAMEDECK", 32)
        self.refresh()
        last = app.state.get("system")
        ids = [s.id for s in self.systems]
        self.target = ids.index(last) if last in ids else 0
        self.pos = float(self.target)
        self.dragging = False

    def refresh(self):
        lib = self.app.library
        all_systems = self.app.settings.systems
        self.systems = [s for s in all_systems
                        if self.app.settings.show_empty_systems or lib.games(s)] or all_systems

    @property
    def current(self) -> "System":
        return self.systems[self.target % len(self.systems)]

    @property
    def accent(self):
        return self.current.color

    def action(self, a):
        if a == Action.LEFT:
            self.target -= 1
        elif a == Action.RIGHT:
            self.target += 1
        elif a == Action.ACCEPT:
            sys = self.current
            if self.app.library.games(sys):
                self.app.state["system"] = sys.id
                self.app.push(GameScreen(self.app, sys))
            else:
                self.app.toast(f"No games yet - add files to {sys.rom_dir}")
        elif a == Action.MENU:
            self.app.push(main_menu(self.app))
        elif a == Action.BACK:
            self.app.push(exit_menu(self.app))
        if a in (Action.LEFT, Action.RIGHT):
            self.app.state["system"] = self.current.id

    def update(self, dt):
        if not self.dragging:
            self.pos += (self.target - self.pos) * min(1, dt * 12)

    def _tap_card(self, i: int):
        if i == self.target:
            self.action(Action.ACCEPT)
        else:
            self.target = i
            self.app.state["system"] = self.current.id

    def drag(self, dx, dy):
        self.dragging = True
        self.pos -= dx / 175

    def drag_end(self):
        self.dragging = False
        self.target = round(self.pos)
        self.app.state["system"] = self.current.id

    def draw(self, surf):
        app, f = self.app, self.app.fonts
        self.hits = []
        surf.blit(self.title, self.title.get_rect(midtop=(T.W // 2, 14)))
        f.draw(surf, "SELECT A SYSTEM", 8, T.CYAN, (T.W // 2, 56), "midtop")

        n = len(self.systems)
        base = round(self.pos)
        cards = []
        for k in range(-3, 4):
            i = base + k
            d = i - self.pos
            if abs(d) > 2.6:
                continue
            cards.append((abs(d), d, self.systems[i % n], i))
        for dist, d, sys, i in sorted(cards, key=lambda c: -c[0]):
            t = min(1.0, dist)
            w, h = int(T.lerp(200, 130, t)), int(T.lerp(124, 86, t))
            cx, cy = T.W // 2 + int(d * 175), 136
            r = pygame.Rect(0, 0, w, h)
            r.center = (cx, cy)
            self.hits.append((r.copy(), lambda i=i: self._tap_card(i)))
            col = sys.color if dist < 0.5 else T.mix(sys.color, T.PANEL, 0.55)
            T.panel(surf, r, col, 235 if dist < 0.5 else 200)
            # cartridge label stripes
            for j in range(3):
                pygame.draw.line(surf, T.mix(col, T.PANEL, 0.3 + j * 0.2),
                                 (r.left + 8, r.bottom - 14 + j * 3), (r.right - 9, r.bottom - 14 + j * 3))
            size = (24 if len(sys.short) <= 7 else 16) if dist < 0.5 else (16 if len(sys.short) <= 7 else 8)
            glow = sys.color if dist < 0.5 else None
            f.draw(surf, sys.short, size, T.WHITE if dist < 0.5 else T.DIM, (cx, cy - 8), "center", glow)
            count = len(app.library.games(sys))
            f.draw(surf, f"{count} GAME{'S' if count != 1 else ''}" if count else "EMPTY", 8,
                   T.YELLOW if count else T.DIM, (cx, cy + 22), "center")

        sys = self.current
        info = pygame.Rect(70, 232, T.W - 140, 70)
        T.panel(surf, info, sys.color)
        self.hits.append((info, lambda: self.action(Action.ACCEPT)))
        f.draw(surf, f.fit(sys.name.upper(), 16, info.width - 20), 16, T.WHITE, (info.centerx, info.top + 12), "midtop", sys.color)
        meta = " - ".join(x for x in (sys.maker.upper(), str(sys.year) if sys.year else "") if x)
        f.draw(surf, meta, 8, T.CYAN, (info.centerx, info.top + 38), "midtop")
        f.draw(surf, f"{self.target % n + 1} / {n}", 8, T.DIM, (info.centerx, info.top + 54), "midtop")
        draw_hints(self, surf, [("<>", "CHOOSE", None), ("A", "OPEN", Action.ACCEPT),
                                ("START", "MENU", Action.MENU), ("B", "EXIT", Action.BACK)])


# ---------------------------------------------------------------------------
ROW_H = 18
LIST = pygame.Rect(12, 52, 392, 276)
INFO = pygame.Rect(416, 52, 212, 276)
ART_EXTS = (".png", ".jpg", ".jpeg")


class GameScreen(Screen):
    def __init__(self, app: "App", system: "System"):
        super().__init__(app)
        self.system = system
        self.games = app.library.games(system)
        self.query = ""
        self.view = list(self.games)
        self.sel = 0
        self.top = 0.0
        self._tt = 0  # where the list is scrolling to (first visible row)
        self.dragging = False
        self._art: dict[Path, pygame.Surface | None] = {}
        last = app.state.get("games", {}).get(system.id)
        for i, g in enumerate(self.view):
            if str(g.path) == last:
                self.sel = i
                break
        self._center()
        self.top = float(self._tt)

    @property
    def accent(self):
        return self.system.color

    @property
    def rows(self) -> int:
        return LIST.height // ROW_H - 1

    def set_query(self, q: str):
        cur = self.view[self.sel] if self.view else None
        self.query = q
        self.view = search(self.games, q)
        self.sel = self.view.index(cur) if cur in self.view else 0
        self._center()

    def _clamp_top(self, t: float) -> float:
        return max(0, min(t, len(self.view) - self.rows))

    def _center(self):
        self._tt = int(self._clamp_top(self.sel - self.rows // 2))

    MARGIN = 2

    def _top_target(self) -> int:
        """Scroll only as far as needed to keep the selection in view."""
        t, rows, m = self._tt, self.rows, self.MARGIN
        if self.sel < t + m:
            t = self.sel - m
        elif self.sel > t + rows - 1 - m:
            t = self.sel - rows + 1 + m
        return int(self._clamp_top(t))

    def _remember(self):
        if self.view:
            self.app.state.setdefault("games", {})[self.system.id] = str(self.view[self.sel].path)

    def _jump_letter(self, step: int):
        if not self.view:
            return
        cur = self.view[self.sel].letter
        i = self.sel
        while 0 <= i + step < len(self.view):
            i += step
            if self.view[i].letter != cur:
                if step < 0:  # go to the first game of that letter
                    target = self.view[i].letter
                    while i > 0 and self.view[i - 1].letter == target:
                        i -= 1
                self.sel = i
                return
        self.sel = 0 if step < 0 else len(self.view) - 1

    def action(self, a):
        n = len(self.view)
        if a == Action.BACK:
            if self.query:
                self.set_query("")
            else:
                self.app.pop()
            return
        if a == Action.SEARCH:
            self.app.push(SearchScreen(self.app, self))
            return
        if a == Action.MENU:
            self.app.push(main_menu(self.app))
            return
        if not n:
            return
        if a == Action.UP:
            self.sel = (self.sel - 1) % n
        elif a == Action.DOWN:
            self.sel = (self.sel + 1) % n
        elif a == Action.LEFT:
            self.sel = max(0, self.sel - self.rows)
        elif a == Action.RIGHT:
            self.sel = min(n - 1, self.sel + self.rows)
        elif a == Action.PREV_LETTER:
            self._jump_letter(-1)
        elif a == Action.NEXT_LETTER:
            self._jump_letter(1)
        elif a == Action.ACCEPT:
            self._remember()
            self.app.start_game(self.system, self.view[self.sel])
        elif a == Action.PLAYERS:
            self._remember()
            self.app.push(PlayerScreen(self.app, self.system, self.view[self.sel]))
        self._remember()

    def drag(self, dx, dy):
        if len(self.view) <= self.rows:
            return
        self.dragging = True
        self.top = self._clamp_top(self.top - dy / ROW_H)
        self._tt = round(self.top)
        n, rows, m = len(self.view), self.rows, self.MARGIN
        lo = self._tt + (m if self._tt > 0 else 0)
        hi = self._tt + rows - 1 - (m if self._tt + rows < n else 0)
        self.sel = max(lo, min(self.sel, hi, n - 1))

    def drag_end(self):
        self.dragging = False
        self._remember()

    def _tap_row(self, i: int):
        if i == self.sel:
            self.action(Action.ACCEPT)
        else:
            self.sel = i
            self._remember()

    def update(self, dt):
        if self.dragging:
            return
        target = self._tt = self._top_target()
        if abs(target - self.top) > self.rows * 2:
            self.top = float(target)
        self.top += (target - self.top) * min(1, dt * 18)

    def art_for(self, game: Game) -> pygame.Surface | None:
        if game.path in self._art:
            return self._art[game.path]
        img = None
        for folder in (game.path.parent / "media", self.system.rom_dir / "media"):
            for ext in ART_EXTS:
                p = folder / (game.path.stem + ext)
                if p.exists():
                    try:
                        raw = pygame.image.load(str(p)).convert_alpha()
                        scale = min(190 / raw.get_width(), 110 / raw.get_height())
                        img = pygame.transform.smoothscale(
                            raw, (int(raw.get_width() * scale), int(raw.get_height() * scale)))
                    except pygame.error:
                        img = None
                    break
            if img:
                break
        self._art[game.path] = img
        return img

    def draw(self, surf):
        f, sys = self.app.fonts, self.system
        self.hits = []
        # Header
        T.panel(surf, (8, 6, T.W - 16, 38), sys.color)
        f.draw(surf, sys.short, 16, T.WHITE, (18, 12), glow=sys.color)
        f.draw(surf, sys.name.upper(), 8, T.CYAN, (18, 32))
        plural = "S" if len(self.games) != 1 else ""
        right = (f"{len(self.view)} / {len(self.games)} GAME{plural}" if self.query
                 else f"{len(self.games)} GAME{plural}")
        f.draw(surf, right, 8, T.YELLOW, (T.W - 18, 14), "topright")
        if self.query:
            f.draw(surf, f.fit(f'SEARCH: "{self.query}"', 8, 280), 8, T.PINK, (T.W - 18, 30), "topright")

        # List
        T.panel(surf, LIST, sys.color)
        clip = surf.get_clip()
        inner = LIST.inflate(-4, -8)
        surf.set_clip(inner)
        first = int(self.top)
        frac = self.top - first
        for row in range(self.rows + 2):
            i = first + row
            if i >= len(self.view):
                break
            y = inner.top + int((row - frac) * ROW_H)
            g = self.view[i]
            hit = pygame.Rect(inner.left, y, inner.width - 10, ROW_H).clip(inner)
            if hit.height:
                self.hits.append((hit, lambda i=i: self._tap_row(i)))
            if i == self.sel:
                bar = pygame.Rect(inner.left, y, inner.width - 8, ROW_H - 2)
                hl = pygame.Surface(bar.size, pygame.SRCALPHA)
                hl.fill((*sys.color, 70))
                surf.blit(hl, bar)
                pygame.draw.rect(surf, sys.color, bar, 1)
                blink = (pygame.time.get_ticks() // 300) % 2
                f.draw(surf, ">" if blink else " ", 8, T.YELLOW, (inner.left + 5, y + 5))
                f.draw(surf, f.fit(g.title, 8, inner.width - 40), 8, T.WHITE, (inner.left + 18, y + 5))
            else:
                f.draw(surf, f.fit(g.title, 8, inner.width - 40), 8, T.DIM, (inner.left + 18, y + 5))
        surf.set_clip(clip)
        if not self.view:
            f.draw(surf, "NO MATCHES", 16, T.PINK, LIST.center, "center", T.PINK)
        elif len(self.view) > self.rows:
            track = pygame.Rect(LIST.right - 8, LIST.top + 6, 3, LIST.height - 12)
            pygame.draw.rect(surf, T.mix(sys.color, T.PANEL, 0.7), track)
            h = max(8, track.height * self.rows // len(self.view))
            y = track.top + (track.height - h) * self.sel // max(1, len(self.view) - 1)
            pygame.draw.rect(surf, sys.color, (track.left, y, 3, h))

        # Detail panel (tap it to play)
        T.panel(surf, INFO, sys.color)
        self.hits.append((INFO, lambda: self.action(Action.ACCEPT)))
        if self.view:
            g = self.view[self.sel]
            y = INFO.top + 10
            art = self.art_for(g)
            if art:
                surf.blit(art, art.get_rect(midtop=(INFO.centerx, y)))
                y += art.get_height() + 8
            else:
                f.draw(surf, g.letter, 32, sys.color, (INFO.centerx, y + 4), "midtop", T.PINK)
                y += 50
            for line in f.wrap(g.title, 8, INFO.width - 20, 5):
                f.draw(surf, line, 8, T.WHITE, (INFO.left + 10, y))
                y += 12
            y += 6
            try:
                size = g.path.stat().st_size / (1024 * 1024)
                meta = f"{g.path.suffix.upper().lstrip('.')}  {size:,.1f} MB"
            except OSError:
                meta = g.path.suffix.upper().lstrip(".")
            f.draw(surf, meta, 8, T.CYAN, (INFO.left + 10, y))
            f.draw(surf, f"{self.sel + 1} / {len(self.view)}", 8, T.YELLOW,
                   (INFO.centerx, INFO.bottom - 16), "midtop")

        draw_hints(self, surf, [("A", "PLAY", Action.ACCEPT), ("X", "PLAYERS", Action.PLAYERS),
                                ("Y", "SEARCH", Action.SEARCH), ("L/R", "A-Z", Action.NEXT_LETTER),
                                ("B", "BACK", Action.BACK)])


# ---------------------------------------------------------------------------
KEY_ROWS = [
    list("ABCDEFGHIJ"),
    list("KLMNOPQRST"),
    list("UVWXYZ1234"),
    list("567890-:&'"),
    ["SPACE", "DEL", "CLEAR", "DONE"],
]


class SearchScreen(Screen):
    overlay = True

    def __init__(self, app: "App", target: GameScreen):
        super().__init__(app)
        self.target = target
        self.original = target.query
        self.text = target.query
        self.row, self.col = 0, 0
        if not IS_ANDROID:  # on a phone this would pop up the system keyboard too
            pygame.key.start_text_input()

    @property
    def accent(self):
        return self.target.accent

    def _set(self, text: str):
        self.text = text[:40]
        self.target.set_query(self.text)

    def _close(self, keep: bool):
        if not keep:
            self.target.set_query(self.original)
        if not IS_ANDROID:
            pygame.key.stop_text_input()
        self.app.pop()

    def _move_row(self, step: int):
        old = KEY_ROWS[self.row]
        self.row = (self.row + step) % len(KEY_ROWS)
        new = KEY_ROWS[self.row]
        self.col = min(len(new) - 1, int((self.col + 0.5) / len(old) * len(new)))

    def _press(self, key: str):
        if key == "SPACE":
            self._set(self.text + " ")
        elif key == "DEL":
            self._set(self.text[:-1])
        elif key == "CLEAR":
            self._set("")
        elif key == "DONE":
            self._close(True)
        else:
            self._set(self.text + key.lower())

    def event(self, ev):
        if ev.type == pygame.TEXTINPUT:
            self._set(self.text + ev.text)
            return True
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._close(True)
                return True
            if ev.key == pygame.K_BACKSPACE:
                self._set(self.text[:-1])
                return True
            if ev.unicode and ev.unicode.isprintable():
                return True  # arrives as TEXTINPUT
        return False

    def action(self, a):
        row = KEY_ROWS[self.row]
        if a == Action.UP:
            self._move_row(-1)
        elif a == Action.DOWN:
            self._move_row(1)
        elif a == Action.LEFT:
            self.col = (self.col - 1) % len(row)
        elif a == Action.RIGHT:
            self.col = (self.col + 1) % len(row)
        elif a == Action.ACCEPT:
            self._press(row[self.col])
        elif a == Action.SEARCH:
            self._press("SPACE")
        elif a == Action.BACK:
            if self.text:
                self._set(self.text[:-1])
            else:
                self._close(False)
        elif a == Action.MENU:
            self._close(True)

    def _tap_key(self, row: int, col: int):
        self.row, self.col = row, col
        self._press(KEY_ROWS[row][col])

    def draw(self, surf):
        f, accent = self.app.fonts, self.accent
        self.hits = []
        shade = pygame.Surface((T.W, T.H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 150))
        surf.blit(shade, (0, 0))
        box = pygame.Rect(100, 70, 440, 240)
        T.panel(surf, box, accent, 245)
        f.draw(surf, "SEARCH", 16, T.WHITE, (box.centerx, box.top + 12), "midtop", accent)
        field = pygame.Rect(box.left + 20, box.top + 38, box.width - 40, 22)
        pygame.draw.rect(surf, T.BG_TOP, field)
        pygame.draw.rect(surf, T.CYAN, field, 1)
        cursor = "_" if (pygame.time.get_ticks() // 400) % 2 else " "
        f.draw(surf, f.fit(self.text.upper(), 8, field.width - 24) + cursor, 8, T.YELLOW,
               (field.left + 8, field.top + 7))
        n = len(self.target.view)
        f.draw(surf, f"{n} MATCH{'ES' if n != 1 else ''}", 8, T.CYAN if n else T.PINK,
               (box.centerx, field.bottom + 6), "midtop")

        top = field.bottom + 24
        for r, keys in enumerate(KEY_ROWS):
            kw = 34 if len(keys) > 4 else 92
            gap = 4
            total = len(keys) * kw + (len(keys) - 1) * gap
            x = box.centerx - total // 2
            for c, k in enumerate(keys):
                rect = pygame.Rect(x + c * (kw + gap), top + r * 24, kw, 20)
                self.hits.append((rect.inflate(gap, 4), lambda r=r, c=c: self._tap_key(r, c)))
                on = (r, c) == (self.row, self.col)
                pygame.draw.rect(surf, accent if on else T.mix(accent, T.PANEL, 0.75), rect, 0 if on else 1)
                f.draw(surf, k, 8, T.BG_TOP if on else T.WHITE, (rect.centerx, rect.centery + 1), "center")
        draw_hints(self, surf, [("A", "TYPE", None), ("B", "DELETE", Action.BACK),
                                ("Y", "SPACE", Action.SEARCH), ("START", "DONE", Action.MENU)])


# ---------------------------------------------------------------------------
MAX_PLAYERS = 4


class PlayerScreen(Screen):
    """Each player presses A on their own controller to take the next slot."""

    overlay = True

    def __init__(self, app: "App", system: "System", game: Game):
        super().__init__(app)
        self.system, self.game = system, game
        self.slots: list[Device] = app.saved_players(system)[:MAX_PLAYERS]

    @property
    def accent(self):
        return self.system.color

    def _sync(self):
        live = {d.iid: d for d in self.app.input.devices()}
        self.slots = [live[d.iid] for d in self.slots if d.iid in live]

    def event(self, ev):
        if ev.type in (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP,
                       pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
            press = self.app.input.button_press(ev)
            if press:
                self._pad(*press)
            return True  # pads are handled here, per device
        return False

    def _pad(self, iid: int, a: Action):
        self._sync()
        joined = next((d for d in self.slots if d.iid == iid), None)
        if a == Action.ACCEPT and not joined and len(self.slots) < MAX_PLAYERS:
            dev = next((d for d in self.app.input.devices() if d.iid == iid), None)
            if dev:
                self.slots.append(dev)
        elif a == Action.BACK:
            if joined:
                self.slots.remove(joined)
            else:
                self.app.pop()
        elif a == Action.MENU:
            self._play()

    def action(self, a):  # keyboard
        if a in (Action.ACCEPT, Action.MENU):
            self._play()
        elif a == Action.BACK:
            self.app.pop()

    def _play(self):
        self._sync()
        self.app.pop()
        self.app.launch(self.system, self.game, self.slots)

    def update(self, dt):
        self._sync()

    def draw(self, surf):
        f, accent = self.app.fonts, self.accent
        shade = pygame.Surface((T.W, T.H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 160))
        surf.blit(shade, (0, 0))
        box = pygame.Rect(40, 50, T.W - 80, 250)
        T.panel(surf, box, accent, 245)
        f.draw(surf, "PLAYERS", 16, T.WHITE, (box.centerx, box.top + 12), "midtop", accent)
        f.draw(surf, f.fit(self.game.title.upper(), 8, box.width - 30), 8, T.YELLOW,
               (box.centerx, box.top + 36), "midtop")

        devices = self.app.input.devices()
        cw, gap = 118, 10
        x0 = box.centerx - (MAX_PLAYERS * cw + (MAX_PLAYERS - 1) * gap) // 2
        blink = (pygame.time.get_ticks() // 400) % 2
        for i in range(MAX_PLAYERS):
            r = pygame.Rect(x0 + i * (cw + gap), box.top + 58, cw, 110)
            dev = self.slots[i] if i < len(self.slots) else None
            col = accent if dev else T.mix(accent, T.PANEL, 0.65)
            T.panel(surf, r, col, 255)
            f.draw(surf, f"P{i + 1}", 16, T.WHITE if dev else T.DIM, (r.centerx, r.top + 12), "midtop",
                   accent if dev else None)
            if dev:
                for j, line in enumerate(f.wrap(dev.name, 8, cw - 12, 4)):
                    f.draw(surf, line, 8, T.CYAN, (r.centerx, r.top + 42 + j * 12), "midtop")
            elif i == len(self.slots) and len(devices) > len(self.slots):
                if blink:
                    f.draw(surf, "PRESS A", 8, T.YELLOW, (r.centerx, r.top + 58), "midtop")
            else:
                f.draw(surf, "--", 8, T.DIM, (r.centerx, r.top + 58), "midtop")

        if not devices:
            msg = ("NO CONTROLLERS - PLAY WITH TOUCH CONTROLS" if IS_ANDROID
                   else "NO CONTROLLERS FOUND - ENTER PLAYS WITH KEYBOARD")
        elif not self.slots:
            msg = "START NOW = CONTROLLERS IN DEFAULT ORDER"
        else:
            msg = f"{len(devices)} CONTROLLER{'S' if len(devices) != 1 else ''} CONNECTED"
        f.draw(surf, msg, 8, T.CYAN, (box.centerx, box.bottom - 54), "midtop")
        f.draw(surf, "IN GAME: HOLD START+SELECT TO QUIT   L3+R3 FOR MENU", 8, T.DIM,
               (box.centerx, box.bottom - 34), "midtop")
        draw_hints(self, surf, [("A", "JOIN", None), ("B", "CANCEL", Action.BACK),
                                ("START", "PLAY", Action.MENU)])


# ---------------------------------------------------------------------------
class MenuScreen(Screen):
    overlay = True

    def __init__(self, app: "App", title: str, items: list[tuple[str, Callable[[], None]]]):
        super().__init__(app)
        self.title = title
        self.items = items
        self.sel = 0

    def action(self, a):
        if a == Action.UP:
            self.sel = (self.sel - 1) % len(self.items)
        elif a == Action.DOWN:
            self.sel = (self.sel + 1) % len(self.items)
        elif a == Action.ACCEPT:
            self.app.pop()
            self.items[self.sel][1]()
        elif a in (Action.BACK, Action.MENU):
            self.app.pop()

    def _tap_item(self, i: int):
        self.sel = i
        self.action(Action.ACCEPT)

    def draw(self, surf):
        f = self.app.fonts
        self.hits = []
        shade = pygame.Surface((T.W, T.H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 150))
        surf.blit(shade, (0, 0))
        h = 56 + len(self.items) * 22
        box = pygame.Rect(0, 0, 300, h)
        box.center = (T.W // 2, T.H // 2 - 10)
        T.panel(surf, box, T.PINK, 245)
        f.draw(surf, self.title, 16, T.WHITE, (box.centerx, box.top + 14), "midtop", T.PINK)
        for i, (label, _) in enumerate(self.items):
            y = box.top + 46 + i * 22
            on = i == self.sel
            self.hits.append((pygame.Rect(box.left + 16, y - 6, box.width - 32, 22),
                              lambda i=i: self._tap_item(i)))
            if on:
                pygame.draw.rect(surf, T.PINK, (box.left + 16, y - 4, box.width - 32, 18))
            f.draw(surf, label, 8, T.BG_TOP if on else T.WHITE, (box.centerx, y + 1), "midtop")
        draw_hints(self, surf, [("A", "SELECT", Action.ACCEPT), ("B", "CLOSE", Action.BACK)])


def main_menu(app: "App") -> MenuScreen:
    items = [
        ("RESCAN GAMES", app.rescan),
        ("EXIT GAMEDECK", app.quit),
    ]
    if app.settings.power.get("reboot"):
        items.append(("REBOOT", lambda: app.power("reboot")))
    if app.settings.power.get("shutdown"):
        items.append(("SHUT DOWN", lambda: app.power("shutdown")))
    items.append(("BACK", lambda: None))
    return MenuScreen(app, "MENU", items)


def exit_menu(app: "App") -> MenuScreen:
    """B / Back / the EXIT button on the top screen: confirm, then quit."""
    return MenuScreen(app, "EXIT GAMEDECK?", [("EXIT", app.quit), ("CANCEL", lambda: None)])

