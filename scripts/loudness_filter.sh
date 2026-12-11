#!/bin/sh
# Usage: loudness_filter.sh <ffmpeg binary> <audio or video file>
# Measures the audio with the ebur128 filter and prints an ffmpeg volume filter that brings it to
# -24 LUFS integrated. Films play at about -24 to -27 LUFS, so the introduction does not sound louder
# than the film that follows it.
# The filter applies one fixed gain, so the dynamics of the impact stay as mixed. If this gain puts
# the true peak above -1.5 dBFS, the script lowers the gain to keep the peak at -1.5 dBFS and writes
# a warning to standard error.
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
log=$("$1" -hide_banner -nostats -i "$2" -vn -af ebur128=peak=true -f null - 2>&1) || {
  printf '%s\n' "$log" >&2
  exit 1
}
printf '%s\n' "$log" | uv run --project "$root" python -c '
import re, sys
text = sys.stdin.read()
summary = text[text.rindex("Summary:"):]
loudness = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))
peak = float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", summary).group(1))
target, peak_limit = -24.0, -1.5
gain = target - loudness
if peak + gain > peak_limit:
    gain = peak_limit - peak
    print(f"warning: true peak limits the gain, output is {loudness + gain:.1f} LUFS", file=sys.stderr)
print(f"volume={gain:.2f}dB")
'
