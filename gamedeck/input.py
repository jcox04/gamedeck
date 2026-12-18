"""Turn keyboard / USB controller events into menu actions.

Controllers SDL recognises (Xbox, PlayStation, 8BitDo, most modern pads) are
opened through the GameController API so buttons are mapped by position. Pads
SDL doesn't know fall back to raw joystick events with a generic mapping.
"""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass

import pygame

try:
    from pygame._sdl2 import controller as sdl_controller
except ImportError:  # older pygame builds (e.g. some Android ones)
    sdl_controller = None

log = logging.getLogger(__name__)

AXIS_THRESHOLD = 0.55
REPEAT_DELAY = 0.35
REPEAT_RATE = 0.055


class Action(enum.Enum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"
    ACCEPT = "accept"
    BACK = "back"
    SEARCH = "search"
    MENU = "menu"
    PLAYERS = "players"
    PREV_LETTER = "prev_letter"
    NEXT_LETTER = "next_letter"
    QUIT = "quit"


DIRECTIONS = (Action.UP, Action.DOWN, Action.LEFT, Action.RIGHT)

KEYS = {
    pygame.K_UP: Action.UP,
    pygame.K_DOWN: Action.DOWN,
    pygame.K_LEFT: Action.LEFT,
    pygame.K_RIGHT: Action.RIGHT,
    pygame.K_RETURN: Action.ACCEPT,
    pygame.K_KP_ENTER: Action.ACCEPT,
    pygame.K_ESCAPE: Action.BACK,
    pygame.K_BACKSPACE: Action.BACK,
    pygame.K_AC_BACK: Action.BACK,  # Android back button / gesture
    pygame.K_TAB: Action.SEARCH,
    pygame.K_SLASH: Action.SEARCH,
    pygame.K_F1: Action.MENU,
    pygame.K_F2: Action.PLAYERS,
    pygame.K_PAGEUP: Action.PREV_LETTER,
    pygame.K_PAGEDOWN: Action.NEXT_LETTER,
    pygame.K_F12: Action.QUIT,
}


@dataclass(frozen=True)
class Device:
    iid: int     # SDL instance id (stable while plugged in)
    index: int   # SDL device index (what RetroArch's sdl2 driver numbers by)
    name: str
    guid: str


def is_sensor(name: str) -> bool:
    """Phone motion sensors some SDL builds list as joysticks."""
    return "accelerometer" in name.lower()


class Input:
    def __init__(self, swap_ab: bool = False):
        self.swap_ab = swap_ab
        self._controllers: dict[int, object] = {}  # instance id -> Controller
        self._joysticks: dict[int, pygame.joystick.JoystickType] = {}
        self._axis_dir: dict[tuple[int, int], Action | None] = {}
        self._held: Action | None = None
        self._held_source: object = None
        self._held_time = 0.0
        self._next_repeat = 0.0
        if sdl_controller:
            sdl_controller.init()
        pygame.joystick.init()

    # -- device management -------------------------------------------------
    def _open(self, index: int) -> None:
        try:
            if is_sensor(pygame.joystick.Joystick(index).get_name()):
                return
            if sdl_controller and sdl_controller.is_controller(index):
                c = sdl_controller.Controller(index)
                iid = c.as_joystick().get_instance_id()
                self._controllers[iid] = c
                log.info("controller %s: %s", iid, c.name)
            else:
                j = pygame.joystick.Joystick(index)
                self._joysticks[j.get_instance_id()] = j
                log.info("joystick %s (generic mapping): %s", j.get_instance_id(), j.get_name())
        except pygame.error as e:
            log.warning("could not open device %s: %s", index, e)

    def _close(self, iid: int) -> None:
        self._controllers.pop(iid, None)
        self._joysticks.pop(iid, None)

    @property
    def device_count(self) -> int:
        return len(self._controllers) + len(self._joysticks)

    def devices(self) -> list[Device]:
        """Connected pads in SDL device-index order."""
        out = []
        for i in range(pygame.joystick.get_count()):
            try:
                j = pygame.joystick.Joystick(i)
                if is_sensor(j.get_name()):
                    continue
                out.append(Device(j.get_instance_id(), i, j.get_name(), j.get_guid()))
            except pygame.error:
                continue
        return out

    def button_press(self, ev: pygame.event.Event) -> tuple[int, Action] | None:
        """(instance id, action) for a pad button press, so screens can tell pads apart."""
        if ev.type == pygame.CONTROLLERBUTTONDOWN:
            a = self._controller_button(ev.button)
        elif ev.type == pygame.JOYBUTTONDOWN and ev.instance_id in self._joysticks:
            a = self._generic_button(ev.button)
        else:
            return None
        return (ev.instance_id, a) if a else None

    def reset(self) -> None:
        """Forget held buttons (after returning from an emulator)."""
        self._held = None
        self._axis_dir.clear()

    # -- event translation -------------------------------------------------
    def _press(self, action: Action, source: object) -> list[Action]:
        if action in DIRECTIONS:
            self._held, self._held_source = action, source
            self._held_time, self._next_repeat = 0.0, REPEAT_DELAY
        return [action]

    def _release(self, source: object) -> None:
        if self._held_source == source:
            self._held = None

    def handle(self, ev: pygame.event.Event) -> list[Action]:
        t = ev.type
        if t == pygame.JOYDEVICEADDED:
            self._open(ev.device_index)
        elif t == pygame.JOYDEVICEREMOVED:
            self._close(ev.instance_id)
        elif t == pygame.KEYDOWN and ev.key in KEYS:
            return self._press(KEYS[ev.key], ("key", ev.key))
        elif t == pygame.KEYUP:
            self._release(("key", ev.key))

        elif t == pygame.CONTROLLERBUTTONDOWN:
            a = self._controller_button(ev.button)
            return self._press(a, ("cb", ev.instance_id, ev.button)) if a else []
        elif t == pygame.CONTROLLERBUTTONUP:
            self._release(("cb", ev.instance_id, ev.button))
        elif t == pygame.CONTROLLERAXISMOTION:
            if ev.axis == pygame.CONTROLLER_AXIS_LEFTX:
                return self._axis(ev.instance_id, 0, ev.value / 32767, Action.LEFT, Action.RIGHT)
            if ev.axis == pygame.CONTROLLER_AXIS_LEFTY:
                return self._axis(ev.instance_id, 1, ev.value / 32767, Action.UP, Action.DOWN)
            if ev.axis == pygame.CONTROLLER_AXIS_TRIGGERLEFT:
                return self._axis(ev.instance_id, 4, ev.value / 32767, None, Action.PREV_LETTER)
            if ev.axis == pygame.CONTROLLER_AXIS_TRIGGERRIGHT:
                return self._axis(ev.instance_id, 5, ev.value / 32767, None, Action.NEXT_LETTER)

        # Raw joystick events: only for pads SDL has no mapping for.
        elif t in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP, pygame.JOYHATMOTION, pygame.JOYAXISMOTION):
            if ev.instance_id not in self._joysticks:
                return []
            if t == pygame.JOYBUTTONDOWN:
                a = self._generic_button(ev.button)
                return self._press(a, ("jb", ev.instance_id, ev.button)) if a else []
            if t == pygame.JOYBUTTONUP:
                self._release(("jb", ev.instance_id, ev.button))
            elif t == pygame.JOYHATMOTION:
                src = ("hat", ev.instance_id)
                x, y = ev.value
                self._release(src)
                if y == 1:
                    return self._press(Action.UP, src)
                if y == -1:
                    return self._press(Action.DOWN, src)
                if x == -1:
                    return self._press(Action.LEFT, src)
                if x == 1:
                    return self._press(Action.RIGHT, src)
            elif t == pygame.JOYAXISMOTION and ev.axis in (0, 1):
                neg, pos = (Action.LEFT, Action.RIGHT) if ev.axis == 0 else (Action.UP, Action.DOWN)
                return self._axis(ev.instance_id, ev.axis, ev.value, neg, pos)
        return []

    def _axis(self, iid, axis, value, neg, pos) -> list[Action]:
        key = (iid, axis)
        new = neg if value < -AXIS_THRESHOLD else pos if value > AXIS_THRESHOLD else None
        if new == self._axis_dir.get(key):
            return []
        self._axis_dir[key] = new
        src = ("axis", iid, axis)
        self._release(src)
        return self._press(new, src) if new else []

    def _controller_button(self, b: int) -> Action | None:
        accept, back = pygame.CONTROLLER_BUTTON_A, pygame.CONTROLLER_BUTTON_B
        if self.swap_ab:
            accept, back = back, accept
        return {
            pygame.CONTROLLER_BUTTON_DPAD_UP: Action.UP,
            pygame.CONTROLLER_BUTTON_DPAD_DOWN: Action.DOWN,
            pygame.CONTROLLER_BUTTON_DPAD_LEFT: Action.LEFT,
            pygame.CONTROLLER_BUTTON_DPAD_RIGHT: Action.RIGHT,
            accept: Action.ACCEPT,
            back: Action.BACK,
            pygame.CONTROLLER_BUTTON_Y: Action.SEARCH,
            pygame.CONTROLLER_BUTTON_X: Action.PLAYERS,
            pygame.CONTROLLER_BUTTON_START: Action.MENU,
            pygame.CONTROLLER_BUTTON_BACK: Action.MENU,
            pygame.CONTROLLER_BUTTON_LEFTSHOULDER: Action.PREV_LETTER,
            pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: Action.NEXT_LETTER,
        }.get(b)

    def _generic_button(self, b: int) -> Action | None:
        # Typical cheap USB SNES-style pad layout.
        mapping = {0: Action.PLAYERS, 1: Action.ACCEPT, 2: Action.BACK, 3: Action.SEARCH,
                   4: Action.PREV_LETTER, 5: Action.NEXT_LETTER, 8: Action.MENU, 9: Action.MENU}
        a = mapping.get(b)
        if self.swap_ab and a in (Action.ACCEPT, Action.BACK):
            a = Action.BACK if a == Action.ACCEPT else Action.ACCEPT
        return a

    def update(self, dt: float) -> list[Action]:
        """Auto-repeat a held direction."""
        if self._held is None:
            return []
        self._held_time += dt
        out = []
        while self._held_time >= self._next_repeat:
            out.append(self._held)
            self._next_repeat += REPEAT_RATE
        return out[:3]
