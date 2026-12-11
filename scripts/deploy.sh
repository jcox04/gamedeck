#!/usr/bin/env bash
# Copy the tracked files of this checkout to a Pi over SSH (dev convenience).
#
#   ./scripts/deploy.sh pi@raspberrypi.local
#   GAMEDECK_HOST=pi@192.168.1.50 ./scripts/deploy.sh
set -euo pipefail
HOST=${1:-${GAMEDECK_HOST:-}}
if [ -z "$HOST" ]; then
    echo "usage: $0 user@host   (or set GAMEDECK_HOST)" >&2
    exit 2
fi
cd "$(dirname "$0")/.."
git ls-files -z | tar --null -T - -cf - | ssh "$HOST" 'mkdir -p ~/gamedeck && tar -xf - -C ~/gamedeck'
echo "deployed to $HOST:~/gamedeck"
