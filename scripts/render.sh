#!/bin/sh
# Usage: render.sh <scene script> [Blender arguments]
# Renders one scene with Blender in the background.
# A lock file allows only one render at a time on this machine: a second call waits for the first.
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$root/build"
exec flock "$root/build/render.lock" blender -b --factory-startup -P "$@"
