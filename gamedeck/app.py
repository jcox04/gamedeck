"""Main loop, screen stack and emulator hand-off."""

from __future__ import annotations

import json
import logging
import os
import shlex
import subprocess
import time

import pygame

from . import launcher
from . import theme as T
from .config import Settings, System, state_dir
from .input import Action, Device, Input
from .library import Game, Library
from .screens import Screen, SystemScreen

log = logging.getLogger(__name__)

DEVICE_EVENTS = (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED)


class App:
    def __init__(self, settings: Settings, windowed: bool = False, headless: bool = False):
        self.settings = settings
        self.fullscreen = settings.fullscreen and not windowed
        self.headless = headless
        pygame.init()
        self.display: pygame.Surface | None = None
        self._init_display()
        self.canvas = pygame.Surface((T.W, T.H))
        self.fonts = T.Fonts()
        self.backdrop = T.Backdrop(settings.scanlines)
        self.input = Input(settings.swap_ab)
        self.library = Library(settings.systems)
        self.library.scan()
        self.state = self._load_state()
        self.toasts: list[tuple[str, float]] = []
        self.running = True
        self.stack: list[Screen] = [SystemScreen(self)]

    # -- display -------------------------------------------------------------
    def _init_display(self) -> None:
        pygame.display.init()
        pygame.display.set_caption("GameDeck")
        if self.headless:
            self.display = pygame.display.set_mode((T.W, T.H))
            return
        flags = pygame.SCALED | (pygame.FULLSCREEN if self.fullscreen else 0)
        try:
            self.display = pygame.display.set_mode((T.W, T.H), flags, vsync=1)
        except pygame.error:
            self.display = pygame.display.set_mode((T.W, T.H), flags)
        pygame.mouse.set_visible(False)

    # -- state ---------------------------------------------------------------
    def _state_file(self):
        return state_dir() / "state.json"

    def _load_state(self) -> dict:
        try:
            return json.loads(self._state_file().read_text())
        except (OSError, ValueError):
            return {}

    def save_state(self) -> None:
        try:
            self._state_file().parent.mkdir(parents=True, exist_ok=True)
            self._state_file().write_text(json.dumps(self.state, indent=2))
        except OSError as e:
            log.warning("could not save state: %s", e)

    # -- screen stack ----------------------------------------------------------
    def push(self, screen: Screen) -> None:
        self.stack.append(screen)

    def pop(self) -> None:
        if len(self.stack) > 1:
            self.stack.pop()

    def toast(self, text: str, seconds: float = 3.5) -> None:
        log.info("toast: %s", text)
        self.toasts = [(text, time.monotonic() + seconds)]

    # -- commands from menus -----------------------------------------------------
    def quit(self) -> None:
        self.running = False

    def rescan(self) -> None:
        self.library.scan()
        self.stack = [SystemScreen(self)]
        total = sum(len(self.library.games(s)) for s in self.settings.systems)
        self.toast(f"Found {total} games")

    def power(self, kind: str) -> None:
        cmd = self.settings.power.get(kind)
        if not cmd:
            return
        self.save_state()
        try:
            subprocess.Popen(shlex.split(cmd))
            self.running = False
        except OSError as e:
            self.toast(f"{kind} failed: {e}")

    # -- players -------------------------------------------------------------
    def saved_players(self, system: System) -> list[Device]:
        """Last player order used for this system, matched to pads plugged in now."""
        live = self.input.devices()
        out: list[Device] = []
        for want in self.state.get("players", {}).get(system.id, []):
            for d in live:
                if d not in out and d.guid == want.get("guid") and d.name == want.get("name"):
                    out.append(d)
                    break
        return out

    def start_game(self, system: System, game: Game) -> None:
        from .screens import PlayerScreen

        mode = self.settings.player_select
        if mode == "always" or (mode == "auto" and len(self.input.devices()) >= 2):
            self.push(PlayerScreen(self, system, game))
        else:
            self.launch(system, game, self.saved_players(system))

    def launch(self, system: System, game: Game, players: list[Device] | None = None) -> None:
        players = players or []
        if players:
            self.state.setdefault("players", {})[system.id] = [
                {"guid": d.guid, "name": d.name} for d in players]
        # Chosen pads first, then everyone else in their usual order.
        chosen = [d.index for d in players]
        order = chosen + [d.index for d in self.input.devices() if d.index not in chosen]
        self.save_state()
        self._draw_loading(system, game)
        released = self._should_release_display()
        if released:
            pygame.display.quit()  # hand the screen (KMS/DRM) to the emulator
        try:
            result = launcher.launch(system, game.path, self.settings.core_dir, order,
                                     while_running=None if released else pygame.event.pump)
        finally:
            if released:
                self._init_display()
            # Drop button presses made while playing; keep hot-plug events.
            for ev in pygame.event.get():
                if ev.type in DEVICE_EVENTS:
                    self.input.handle(ev)
            self.input.reset()
        if not result.ok:
            self.toast(result.message, 6)

    def _should_release_display(self) -> bool:
        mode = self.settings.release_display_on_launch
        if self.headless or mode == "false":
            return False
        if mode == "true":
            return True
        # auto: under a desktop the emulator's window simply opens on top of ours.
        return not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))

    def _draw_loading(self, system: System, game: Game) -> None:
        c = self.canvas
        self.backdrop.draw(c, system.color)
        box = pygame.Rect(0, 0, 420, 90)
        box.center = (T.W // 2, T.H // 2 - 20)
        T.panel(c, box, system.color, 245)
        self.fonts.draw(c, "LOADING", 16, T.WHITE, (box.centerx, box.top + 16), "midtop", system.color)
        self.fonts.draw(c, self.fonts.fit(game.title, 8, box.width - 30), 8, T.YELLOW,
                        (box.centerx, box.top + 46), "midtop")
        self.fonts.draw(c, system.name.upper(), 8, T.CYAN, (box.centerx, box.top + 64), "midtop")
        self.backdrop.overlay(c)
        self._present()

    # -- loop ------------------------------------------------------------------
    def dispatch(self, a: Action) -> None:
        if a == Action.QUIT:
            self.running = False
        else:
            self.stack[-1].action(a)

    def frame(self, dt: float) -> None:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
                continue
            if ev.type not in DEVICE_EVENTS and self.stack[-1].event(ev):
                continue
            for a in self.input.handle(ev):
                self.dispatch(a)
        for a in self.input.update(dt):
            self.dispatch(a)

        self.backdrop.update(dt)
        for s in self.stack:
            s.update(dt)
        self.draw()

    def draw(self) -> None:
        c = self.canvas
        top = self.stack[-1]
        self.backdrop.draw(c, top.accent)
        first = len(self.stack) - 1
        while first > 0 and self.stack[first].overlay:
            first -= 1
        for s in self.stack[first:]:
            s.draw(c)
        now = time.monotonic()
        self.toasts = [t for t in self.toasts if t[1] > now]
        for text, _ in self.toasts:
            lines = self.fonts.wrap(text, 8, 440, 3)
            box = pygame.Rect(0, 0, 470, 16 + 12 * len(lines))
            box.midbottom = (T.W // 2, T.H - 30)
            T.panel(c, box, T.YELLOW, 245)
            for i, line in enumerate(lines):
                self.fonts.draw(c, line, 8, T.YELLOW, (box.centerx, box.top + 9 + i * 12), "midtop")
        self.backdrop.overlay(c)
        self._present()

    def _present(self) -> None:
        if self.display is not None:
            self.display.blit(self.canvas, (0, 0))
            pygame.display.flip()

    def run(self) -> None:
        clock = pygame.time.Clock()
        try:
            while self.running:
                dt = clock.tick(60) / 1000
                self.frame(min(dt, 0.1))
        finally:
            self.save_state()
            pygame.quit()
