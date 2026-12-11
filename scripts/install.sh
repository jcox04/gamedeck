#!/usr/bin/env bash
# Install GameDeck itself on a Raspberry Pi OS (Bookworm or later) box.
# Emulators/cores are installed separately (scripts/install_emulators.sh, coming
# once the target Pi has been surveyed).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

sudo apt-get update
sudo apt-get install -y python3 python3-pygame

# ROM folders, one per system, named by `folder` in systems.toml.
python3 - "$REPO_DIR" <<'PY'
import sys, pathlib
sys.path.insert(0, sys.argv[1])
from gamedeck import config
s = config.load()
for sys_ in s.systems:
    sys_.rom_dir.mkdir(parents=True, exist_ok=True)
    print("rom folder:", sys_.rom_dir)
PY

mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/gamedeck" <<SH
#!/usr/bin/env bash
cd "$REPO_DIR"
exec python3 -m gamedeck "\$@"
SH
chmod +x "$HOME/.local/bin/gamedeck"
echo "Installed. Run: ~/.local/bin/gamedeck   (add --windowed on a desktop)"
