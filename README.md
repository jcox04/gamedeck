# GameDeck

A retro-80s console frontend for a Raspberry Pi: pick a system, pick a game
(scroll, jump by letter, or search), and it launches the right emulator. It is
driven entirely by a USB controller and is meant to boot straight into the
menu like a real console.

| System screen | Game list |
|---|---|
| Neon carousel over a synthwave grid | Scrolling list, detail panel, A-Z jump, on-screen keyboard search |

## Systems

Shipped defaults (`gamedeck/data/systems.toml`):

| System | Folder | Emulator |
|---|---|---|
| Atari 2600 | `atari2600` | RetroArch + stella2014 |
| NES | `nes` | RetroArch + fceumm |
| SNES | `snes` | RetroArch + snes9x |
| Sega Genesis | `genesis` | RetroArch + genesis_plus_gx |
| Nintendo 64 | `n64` | RetroArch + mupen64plus_next |
| Sega Saturn | `saturn` | RetroArch + yabasanshiro |
| PlayStation | `psx` | RetroArch + pcsx_rearmed |
| Dreamcast | `dreamcast` | RetroArch + flycast |
| PlayStation 2 | `ps2` | RetroArch + play (Play!) |
| GameCube | `gamecube` | RetroArch + dolphin |
| Wii | `wii` | RetroArch + dolphin |
| Game Boy / Color | `gb`, `gbc` | RetroArch + gambatte |
| Game Boy Advance | `gba` | RetroArch + mgba |
| Nintendo DS | `nds` | RetroArch + melondsds |
| Nintendo 3DS | `3ds` | RetroArch + citra |
| PSP | `psp` | RetroArch + ppsspp |

Every system runs through RetroArch, so there is one controller setup and one
exit combo for all of them. Standalone Dolphin, PPSSPP, Azahar and Play! are
defined in `systems.toml` as optional alternatives.

BIOS files go in `~/.config/retroarch/system/` (Dreamcast needs
`dc/dc_boot.bin` and `dc/dc_flash.bin`; PS1 and Saturn run without one, but a
real BIOS improves compatibility).

How well these run depends on the Pi model. On a Pi 5, everything up to
PS1/N64/Dreamcast/PSP/DS is generally smooth. Saturn, GameCube and Wii run
some games well and struggle with others. PS2 and 3DS are hit and miss.

ROMs go in `~/roms/<folder>/`. Subfolders are fine. For multi-disc games, an
`.m3u` playlist hides the individual discs, and `.cue`/`.gdi` sheets hide
their `.bin` tracks. Optional box art: `~/roms/<folder>/media/<rom name>.png`.

## Controls

| Controller | Keyboard | Action |
|---|---|---|
| D-pad / left stick | Arrows | Move (hold to repeat) |
| A | Enter | Open / play |
| B | Esc, Backspace | Back (clears an active search first) |
| Y | Tab, `/` | Search |
| X | F2 | Players screen for the selected game |
| L / R (or triggers) | PgUp / PgDn | Jump to previous / next letter |
| Left / Right in game list | | Page up / down |
| Start / Select | F1 | Menu (rescan, exit, reboot, shut down) |
| | F12 | Quit |

Any controller SDL recognises (Xbox, PlayStation, 8BitDo, most modern pads)
maps by button position. For Nintendo layout (east button confirms), set
`swap_ab = true`.

In a game: **hold Start+Select to quit** back to GameDeck, and press **L3+R3**
(both sticks) for the RetroArch menu. Both are set by
`scripts/install_emulators.sh`.

The keyboard also works in games, at the same time as any controllers.
It always plays as player 1 (RetroArch defaults):

| Keyboard | Controller button |
|---|---|
| Arrows | D-pad |
| X / Z | A / B |
| S / A | X / Y |
| Q / W | L / R |
| Enter / Right Shift | Start / Select |
| Esc | Quit to GameDeck |
| F1 | RetroArch menu |

To change these keys: RetroArch menu (F1), then Settings, Input, RetroArch
Controls, Port 1 Controls.

### Players and controller setup

- **A** on a game starts it straight away. Controllers keep the order last
  used for that system, and any others follow in plug-in order.
- **X** on a game opens the **PLAYERS** screen. Each person presses A on their
  own controller to take the next slot (P1-P4), B to leave, and Start to play.
  The order is saved per system.
- `player_select` controls when that screen appears on its own: `auto` (the
  default: when 2+ controllers are connected), `always` or `never`.
- To remap buttons for a system or a single game, open the RetroArch menu in
  game (L3+R3), then Controls, set the buttons, then Manage Remap Files and
  Save Core Remap File (every game on that system) or Save Game Remap File
  (this game only).

GameDeck passes the order to RetroArch for that launch only (an
`--appendconfig` file setting `input_playerN_joypad_index`, using the sdl2
joypad driver so the numbering matches).

## Configuration and adding systems

Put overrides in `~/.config/gamedeck/config.toml`. It uses the same layout as
`systems.toml` and is merged over it, so you only write what changes:

```toml
[settings]
roms_root = "/mnt/usb/roms"
swap_ab = true

[systems.nes]
core = "nestopia"          # use a different RetroArch core

[systems.wii]
enabled = false            # hide a system

[systems.msx]              # add a new platform
name = "MSX"
short = "MSX"
maker = "Microsoft"
year = 1983
color = "#ffcc00"
folder = "msx"
extensions = [".rom", ".mx1", ".mx2", ".zip"]
emulator = "retroarch"     # or: command = "openmsx -cart {rom}"
core = "bluemsx"
```

Command placeholders: `{rom}`, `{rom_dir}`, `{core_dir}`, `{home}`, plus any
key on the system table (such as `{core}`). The template is split like a shell
command line before the placeholders are filled in, so paths with spaces are
safe.

## Running

```bash
./scripts/install.sh            # on the Pi: deps, ROM folders, ~/.local/bin/gamedeck
./scripts/install_emulators.sh  # RetroArch + all cores, assets, controller profiles
gamedeck                      # fullscreen
gamedeck --windowed --demo    # try it with generated dummy ROMs
gamedeck --list               # show systems, game counts and folders
```

On a desktop:

```bash
python -m venv .venv && .venv/bin/pip install pygame pytest
.venv/bin/python -m gamedeck --windowed --demo
.venv/bin/python -m pytest
python scripts/screenshots.py out/   # headless renders of each screen
```

Logs: `~/.local/state/gamedeck/gamedeck.log`, plus the last emulator's output
in `last_launch.log`.

## Roadmap

- [x] System carousel, game list, search, menu, launcher, config-driven systems
- [x] Emulator/core install script for the target Pi
- [x] Player / controller order screen
- [ ] Boot straight into GameDeck (systemd / autologin)
- [ ] Favorites and recently played
- [ ] Per-game emulator overrides
