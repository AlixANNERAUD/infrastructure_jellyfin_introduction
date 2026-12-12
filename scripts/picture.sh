#!/bin/sh
# Usage: scripts/picture.sh [WIDTH SAMPLES FRAMES...] or no arguments for the master.
# Example test: scripts/picture.sh 960 4 22 70 133 145-153 202
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/master build/checks
python3 scripts/lettering.py
python3 scripts/check_aube.py
scripts/build_aube.sh
if [ "$#" -gt 0 ]; then
  exec build/H/aube build/checks "$@"
fi
build/H/aube build/master 1920 12 1-81
build/H/aube build/master 1920 8 82-255
