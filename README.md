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
| PlayStation 2 | `ps2` | Play! |
| GameCube | `gamecube` | Dolphin |
| Wii | `wii` | Dolphin |
| Game Boy / Color | `gb`, `gbc` | RetroArch + gambatte |
| Game Boy Advance | `gba` | RetroArch + mgba |
| Nintendo DS | `nds` | RetroArch + melondsds |
| Nintendo 3DS | `3ds` | Azahar |
| PSP | `psp` | PPSSPP |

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
| Y / X | Tab, `/` | Search |
| L / R (or triggers) | PgUp / PgDn | Jump to previous / next letter |
| Left / Right in game list | | Page up / down |
| Start / Select | F1 | Menu (rescan, exit, reboot, shut down) |
| | F12 | Quit |

Any controller SDL recognises (Xbox, PlayStation, 8BitDo, most modern pads)
maps by button position. For Nintendo layout (east button confirms), set
`swap_ab = true`.

To leave a game in RetroArch, press the hotkey combo (by default Select+Start
once `input_enable_hotkey` and `input_exit_emulator` are set). GameDeck comes
back when the emulator exits.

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
./scripts/install.sh          # on the Pi: deps, ROM folders, ~/.local/bin/gamedeck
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
- [ ] Emulator/core install script for the target Pi
- [ ] Boot straight into GameDeck (systemd / autologin)
- [ ] Favorites and recently played
- [ ] Per-game emulator overrides
