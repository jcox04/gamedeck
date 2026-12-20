"""Android glue (pyjnius): start emulator apps by intent, storage permission.

Only imported on Android. python-for-android's SDL2 bootstrap runs us inside
org.kivy.android.PythonActivity.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from jnius import JavaException, autoclass  # type: ignore[import-not-found]

log = logging.getLogger(__name__)

Intent = autoclass("android.content.Intent")
ComponentName = autoclass("android.content.ComponentName")
Uri = autoclass("android.net.Uri")
Bundle = autoclass("android.os.Bundle")


def _activity():
    return autoclass("org.kivy.android.PythonActivity").mActivity


def setup() -> None:
    """Allow file:// URIs in intents (emulators that take a data URI)."""
    StrictMode = autoclass("android.os.StrictMode")
    Builder = autoclass("android.os.StrictMode$VmPolicy$Builder")
    StrictMode.setVmPolicy(Builder().build())


def exit_app() -> None:
    """Close GameDeck for real: leaving Python's main alone can leave the
    activity on a black screen, and the process alive in recents."""
    logging.shutdown()
    try:
        _activity().finishAndRemoveTask()
    finally:
        os._exit(0)


def has_storage_access() -> bool:
    return bool(autoclass("android.os.Environment").isExternalStorageManager())


def request_storage_access() -> None:
    """Open the system 'All files access' page for GameDeck."""
    Settings = autoclass("android.provider.Settings")
    act = _activity()
    intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    Uri.parse("package:" + act.getPackageName()))
    act.startActivity(intent)


def is_installed(package: str) -> bool:
    try:
        _activity().getPackageManager().getPackageInfo(package, 0)
        return True
    except JavaException:
        return False


def _uri(value: str):
    if "://" in value or value.startswith("content:"):
        return Uri.parse(value)
    return Uri.parse("file://" + Uri.encode(value, "/"))


def start(spec: dict[str, Any]) -> None:
    """Start an activity from an intent table (see systems.toml). Raises
    RuntimeError with a user-facing message on failure."""
    package = spec["package"]
    if not is_installed(package):
        raise RuntimeError(f"Emulator app not installed: {package}")
    intent = Intent(spec.get("action") or "android.intent.action.MAIN")
    if spec.get("activity"):
        intent.setComponent(ComponentName(package, spec["activity"]))
    else:
        intent.setPackage(package)
    extras = Bundle()
    for key, value in spec.get("extras", {}).items():
        extras.putString(key, str(value))
    for key, values in spec.get("array_extras", {}).items():
        extras.putStringArray(key, [str(v) for v in values])
    intent.putExtras(extras)
    if spec.get("data"):
        intent.setData(_uri(spec["data"]))
    for flag in spec.get("flags", []):
        intent.addFlags(getattr(Intent, flag))
    log.info("intent: %s", spec)
    try:
        _activity().startActivity(intent)
    except JavaException as e:
        raise RuntimeError(f"Could not start {package}: {e}") from None
