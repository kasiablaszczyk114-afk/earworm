#!/bin/sh
# One-time setup: a private Python environment for Earworm, kept in your home folder.
set -e
DIR="$HOME/.earworm"
if [ ! -x "$DIR/venv/bin/python" ]; then
  python3 -m venv "$DIR/venv"
fi
"$DIR/venv/bin/python" -m pip install --quiet --upgrade pip youtube-transcript-api wordfreq
echo "Earworm is ready: $DIR/venv/bin/python"
