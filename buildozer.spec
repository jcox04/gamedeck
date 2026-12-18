[app]
title = GameDeck
package.name = gamedeck
package.domain = io.github.jcox04
version = 0.2.0

source.dir = .
source.include_exts = py,toml,ttf,png,txt
source.exclude_dirs = tests,scripts,bin,.buildozer,.github,.venv,.git
source.exclude_patterns = README.md,pyproject.toml,buildozer.spec

requirements = python3,pygame,pyjnius
icon.filename = %(source.dir)s/gamedeck/data/icon.png
presplash.filename = %(source.dir)s/gamedeck/data/presplash.png
orientation = landscape
fullscreen = 1

# All files access: read ROMs and write GameDeck/retroarch.cfg in shared storage.
# QUERY_ALL_PACKAGES: check which emulator apps are installed.
android.permissions = MANAGE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,QUERY_ALL_PACKAGES
android.api = 34
android.minapi = 26
android.archs = arm64-v8a
android.accept_sdk_license = True
# Empty/False = Buildozer manages its own SDK. Listed so CI can override them
# (APP_ANDROID_SDK_PATH, APP_ANDROID_SKIP_UPDATE): Buildozer only applies
# environment overrides to options present in this file.
android.sdk_path =
android.skip_update = False
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 0
