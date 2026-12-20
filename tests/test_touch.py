"""Drive the real app headlessly with mouse events (what touch arrives as)."""
import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402
import pytest  # noqa: E402

from gamedeck import config, launcher  # noqa: E402
from gamedeck.app import App  # noqa: E402
from gamedeck.input import Action  # noqa: E402
from gamedeck.screens import GameScreen, MenuScreen, SearchScreen, SystemScreen  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    settings = config.load(tmp_path / "none.toml")
    for s in settings.systems:
        s.rom_dir = tmp_path / "roms" / s.id
    nes = next(s for s in settings.systems if s.id == "nes")
    nes.rom_dir.mkdir(parents=True)
    for i in range(60):
        (nes.rom_dir / f"Game {i:02d}.nes").touch()
    a = App(settings, headless=True)
    launched = []
    monkeypatch.setattr(launcher, "launch", lambda *args, **kw: launched.append(args) or launcher.LaunchResult(True))
    a.launched = launched
    yield a
    pygame.quit()


def step(app, n=3):
    for _ in range(n):
        app.frame(1 / 60)


def tap(app, pos):
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1))
    step(app)


def drag(app, start, end, steps=6):
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=start, button=1))
    for i in range(1, steps + 1):
        p = (start[0] + (end[0] - start[0]) * i // steps, start[1] + (end[1] - start[1]) * i // steps)
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=p, rel=(0, 0), buttons=(1, 0, 0)))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=end, button=1))
    step(app, 30)


def system_screen(app) -> SystemScreen:
    s = app.stack[0]
    assert isinstance(s, SystemScreen)
    return s


def test_tap_side_card_selects_then_center_opens(app):
    step(app)
    sys_screen = system_screen(app)
    assert sys_screen.current.id == "atari2600"
    tap(app, (320 + 175, 136))          # card to the right
    assert sys_screen.current.id == "nes"
    step(app, 40)                       # let the carousel settle
    tap(app, (320, 136))                # centre card
    assert isinstance(app.stack[-1], GameScreen)


def test_swipe_carousel(app):
    step(app)
    drag(app, (400, 140), (400 - 2 * 175, 140))
    assert system_screen(app).target == 2


def test_rows_tap_select_then_play_and_drag_scrolls(app):
    step(app)
    sys_screen = system_screen(app)
    sys_screen.target = 1
    sys_screen.action(Action.ACCEPT)
    step(app, 30)
    games = app.stack[-1]
    assert isinstance(games, GameScreen) and games.sel == 0
    row3_y = 56 + 3 * 18 + 8
    tap(app, (100, row3_y))
    assert games.sel == 3 and not app.launched
    tap(app, (100, row3_y))
    assert len(app.launched) == 1 and app.launched[0][1].name == "Game 03.nes"
    drag(app, (100, 300), (100, 80))
    assert games.top > 5 and games.top <= len(games.view) - games.rows
    assert int(games.top) <= games.sel < int(games.top) + games.rows


def test_hint_buttons_and_search_keys(app):
    step(app)
    system_screen(app).target = 1
    step(app, 40)
    tap(app, (320, 136))
    step(app, 10)
    games = app.stack[-1]
    assert isinstance(games, GameScreen)
    search_hint = next(r for r, a in app.hint_rects if a == Action.SEARCH)
    tap(app, search_hint.center)
    search = app.stack[-1]
    assert isinstance(search, SearchScreen)
    rect = next(r for r, cb in search.hits if r.collidepoint(r.center))  # first key: "A"
    tap(app, rect.center)
    assert search.text == "a"
    done = next(r for r, a in app.hint_rects if a == Action.MENU)
    tap(app, done.center)
    assert app.stack[-1] is games and games.query == "a"


def test_menu_tap_item(app):
    step(app)
    menu_hint = next(r for r, a in app.hint_rects if a == Action.MENU)
    tap(app, menu_hint.center)
    menu = app.stack[-1]
    assert isinstance(menu, MenuScreen)
    exit_rect = menu.hits[1][0]
    tap(app, exit_rect.center)
    assert not app.running


def test_exit_button_confirms(app):
    step(app)
    exit_hint = next(r for r, a in app.hint_rects if a == Action.BACK)
    tap(app, exit_hint.center)
    confirm = app.stack[-1]
    assert isinstance(confirm, MenuScreen) and confirm.title == "EXIT GAMEDECK?"
    tap(app, confirm.hits[1][0].center)  # CANCEL
    assert app.running and isinstance(app.stack[-1], SystemScreen)
    app.dispatch(Action.BACK)
    app.dispatch(Action.ACCEPT)  # EXIT is preselected
    assert not app.running
