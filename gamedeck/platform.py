"""Where GameDeck is running: a Linux box (the Pi) or an Android device."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _is_android() -> bool:
    # python-for-android sets ANDROID_ARGUMENT/ANDROID_PRIVATE; CPython built
    # for Android also exposes sys.getandroidapilevel.
    return any(k in os.environ for k in ("ANDROID_ARGUMENT", "ANDROID_PRIVATE")) or hasattr(
        sys, "getandroidapilevel")


IS_ANDROID = _is_android()

# Android's shared storage ("Internal storage" in the Files app).
SHARED_STORAGE = Path(os.environ.get("EXTERNAL_STORAGE", "/storage/emulated/0"))


def app_private_dir() -> Path:
    """Android: the app's private files dir. Elsewhere: unused."""
    return Path(os.environ.get("ANDROID_PRIVATE", str(Path.home())))
