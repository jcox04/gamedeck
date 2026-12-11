#!/usr/bin/env bash
# Install RetroArch plus every libretro core GameDeck's default systems use.
# Safe to re-run: it refreshes cores/assets and re-applies the settings below.
#
#   ./scripts/install_emulators.sh            # everything
#   ./scripts/install_emulators.sh fceumm     # just these cores
set -euo pipefail

BUILDBOT=https://buildbot.libretro.com
ARCH=$(uname -m)                      # aarch64 on a Pi 5
RA="$HOME/.config/retroarch"
CORES=(stella2014 fceumm snes9x genesis_plus_gx mupen64plus_next yabasanshiro
       pcsx_rearmed flycast play dolphin gambatte mgba melondsds citra ppsspp)
[ $# -gt 0 ] && CORES=("$@")

sudo apt-get update
sudo apt-get install -y retroarch unzip curl

mkdir -p "$RA"/{cores,info,autoconfig,system,saves,states}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

fetch() {  # url dest-dir
    curl -fsSL --retry 3 -o "$tmp/dl.zip" "$1"
    unzip -qo "$tmp/dl.zip" -d "$2"
    rm -f "$tmp/dl.zip"
}

for core in "${CORES[@]}"; do
    echo "core: $core"
    fetch "$BUILDBOT/nightly/linux/$ARCH/latest/${core}_libretro.so.zip" "$RA/cores"
done

echo "core info, controller profiles, system files"
fetch "$BUILDBOT/assets/frontend/info.zip" "$RA/info"
fetch "$BUILDBOT/assets/frontend/autoconfig.zip" "$RA/autoconfig"
fetch "$BUILDBOT/assets/system/Dolphin.zip" "$RA/system"
fetch "$BUILDBOT/assets/system/PPSSPP.zip" "$RA/system"

# --- RetroArch settings GameDeck relies on --------------------------------
cfg="$RA/retroarch.cfg"
touch "$cfg"
set_cfg() {
    local key=$1 val=$2
    if grep -q "^$key = " "$cfg"; then
        sed -i "s|^$key = .*|$key = \"$val\"|" "$cfg"
    else
        echo "$key = \"$val\"" >> "$cfg"
    fi
}
set_cfg libretro_directory        "$RA/cores"
set_cfg libretro_info_path        "$RA/info"
set_cfg joypad_autoconfig_dir     "$RA/autoconfig"
set_cfg system_directory          "$RA/system"
set_cfg savefile_directory        "$RA/saves"
set_cfg savestate_directory       "$RA/states"
set_cfg input_autodetect_enable   "true"
# sdl2 numbers pads the same way GameDeck does, so the PLAYERS screen's order holds.
set_cfg input_joypad_driver       "sdl2"
set_cfg video_fullscreen          "true"
set_cfg pause_nonactive           "false"
# Hold Start+Select to quit back to GameDeck; L3+R3 opens the RetroArch menu.
set_cfg input_quit_gamepad_combo  "4"
set_cfg quit_press_twice          "false"
set_cfg input_menu_toggle_gamepad_combo "2"

echo
echo "Done. Cores in $RA/cores:"
ls "$RA/cores"
echo
echo "BIOS files go in $RA/system (Dreamcast: dc/dc_boot.bin, dc/dc_flash.bin;"
echo "PS1 runs without one, but scph5501.bin etc. improve compatibility)."
