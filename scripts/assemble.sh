#!/bin/sh
# Usage: assemble.sh <concept letter> <duration seconds> <output file>
# Reads build/renders/<letter>/####.png and build/renders/<letter>.wav. The output file goes to build/.
# The audio is normalised to -24 LUFS integrated (see loudness_filter.sh).
# Without the soundtrack file, the video has no audio track.
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root/build"
# FFMPEG overrides the static binary that the imageio-ffmpeg package supplies.
FF="${FFMPEG:-$(cd "$root" && uv run python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')}"
case "$2" in
  ''|.|*[!0-9.]*|*.*.*) echo "assemble.sh: the duration must be a number of seconds, for example 8.5" >&2; exit 1 ;;
esac
out_start=$(LC_ALL=C awk -v duration="$2" 'BEGIN { print duration - 0.4 }')
video_filter="fade=t=in:st=0:d=0.2,fade=t=out:st=$out_start:d=0.4,format=yuv420p"
if [ -f "renders/$1.wav" ]; then
  audio_filter=$("$root/scripts/loudness_filter.sh" "$FF" "renders/$1.wav")
  "$FF" -y -v error -framerate 30 -i "renders/$1/%04d.png" -i "renders/$1.wav" \
    -vf "$video_filter" -af "$audio_filter" -ar 48000 \
    -c:v libx264 -preset slow -crf 17 -profile:v high -c:a aac -b:a 192k -shortest -movflags +faststart "$3"
else
  "$FF" -y -v error -framerate 30 -i "renders/$1/%04d.png" \
    -vf "$video_filter" -c:v libx264 -preset slow -crf 17 -profile:v high -an -movflags +faststart "$3"
fi
