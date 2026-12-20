"""Find games on disk and search them."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .config import System

_TAGS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_SPACES = re.compile(r"\s+")
# Disc-image formats whose companion files should not be listed separately.
_PLAYLISTS = (".m3u",)
_CUESHEETS = (".cue", ".gdi")


@dataclass(frozen=True)
class Game:
    path: Path
    title: str

    @property
    def sort_key(self) -> str:
        return self.title.casefold()

    @property
    def order(self) -> tuple:
        """Sort key with numbers compared as numbers: Mega Man 2 < Mega Man 10."""
        return tuple((0, int(t), "") if t.isdigit() else (1, 0, t)
                     for t in re.split(r"(\d+)", self.sort_key) if t)

    @property
    def letter(self) -> str:
        c = self.title[:1].upper()
        return c if c.isalpha() else "#"


def _title_stem(path: Path) -> str:
    """PSP homebrew is always <Game>/EBOOT.PBP: name it after the folder."""
    if path.stem.lower() == "eboot":
        return path.parent.name
    return path.stem


def clean_title(stem: str) -> str:
    """'Super Mario Bros. 3 (USA) (Rev 1) [!]' -> 'Super Mario Bros. 3'."""
    title = _SPACES.sub(" ", _TAGS.sub("", stem)).strip()
    title = title.replace("_", " ")
    # "Legend of Zelda, The - ..." -> "The Legend of Zelda - ..."
    m = re.match(r"^(.*?), (The|A|An)(\b.*)$", title)
    if m:
        title = f"{m.group(2)} {m.group(1)}{m.group(3)}"
    return title or stem


def _referenced_files(path: Path) -> set[Path]:
    """Files a playlist/cue sheet points at (so they aren't listed twice)."""
    refs: set[Path] = set()
    try:
        text = path.read_text(errors="ignore")
    except OSError:
        return refs
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if path.suffix.lower() == ".cue":
            m = re.match(r'FILE\s+"?(.+?)"?\s+\w+$', line, re.I)
            if not m:
                continue
            line = m.group(1)
        elif path.suffix.lower() == ".gdi":
            parts = line.split()
            if len(parts) < 5:
                continue
            line = parts[4].strip('"')
        refs.add((path.parent / line).resolve())
    return refs


def scan_system(system: System) -> list[Game]:
    root = system.rom_dir
    if not root.is_dir():
        return []
    exts = set(system.extensions)
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=True):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in filenames:
            if name.startswith("."):
                continue
            p = Path(dirpath) / name
            if p.suffix.lower() in exts:
                found.append(p)

    hidden: set[Path] = set()
    for p in found:
        if p.suffix.lower() in _PLAYLISTS + _CUESHEETS:
            hidden |= _referenced_files(p)
    games = [Game(p, clean_title(_title_stem(p))) for p in found if p.resolve() not in hidden]

    # Keep same-titled entries distinguishable (regions, revisions).
    counts: dict[str, int] = {}
    for g in games:
        counts[g.sort_key] = counts.get(g.sort_key, 0) + 1
    games = [
        Game(g.path, g.path.stem) if counts[g.sort_key] > 1 else g for g in games
    ]
    games.sort(key=lambda g: (g.order, str(g.path)))
    return games


def search(games: list[Game], query: str) -> list[Game]:
    """Every word of the query must appear somewhere in the title."""
    words = query.casefold().split()
    if not words:
        return list(games)
    return [g for g in games if all(w in g.title.casefold() for w in words)]


class Library:
    def __init__(self, systems: list[System]):
        self.systems = systems
        self._games: dict[str, list[Game]] = {}

    def scan(self) -> None:
        self._games = {s.id: scan_system(s) for s in self.systems}

    def games(self, system: System) -> list[Game]:
        if system.id not in self._games:
            self._games[system.id] = scan_system(system)
        return self._games[system.id]
