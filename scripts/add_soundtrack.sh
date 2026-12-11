#!/bin/sh
# Usage: add_soundtrack.sh <video file> <concept letter> <output file>
# Replaces the audio of a rendered video with build/renders/<letter>.wav (made by mix.py).
# The audio is normalised to -24 LUFS integrated (see loudness_filter.sh).
# Use it when the frames were rendered on another machine and only the video file is here.
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
# FFMPEG overrides the static binary that the imageio-ffmpeg package supplies.
FF="${FFMPEG:-$(cd "$root" && uv run python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')}"
audio_filter=$("$root/scripts/loudness_filter.sh" "$FF" "$root/build/renders/$2.wav")
"$FF" -y -v error -i "$1" -i "$root/build/renders/$2.wav" -map 0:v -map 1:a \
  -af "$audio_filter" -ar 48000 \
  -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart "$3"
