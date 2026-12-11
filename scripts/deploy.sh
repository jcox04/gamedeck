#!/usr/bin/env bash
# Copy the tracked files of this checkout to the Pi (dev convenience).
#   ./scripts/deploy.sh [user@host]
set -euo pipefail
HOST=${1:-pi@raspberrypi.local}
cd "$(dirname "$0")/.."
git ls-files -z | tar --null -T - -cf - | ssh "$HOST" 'mkdir -p ~/gamedeck && tar -xf - -C ~/gamedeck'
echo "deployed to $HOST:~/gamedeck"
