#!/bin/sh
# Combine the 255 rendered exposures and the calibrated stereo mix.
set -eu
cd "$(dirname "$0")/.."
dest="${1:-build/Anneraud-La-voute-de-l-aube.mp4}"
ffmpeg -hide_banner -loglevel warning -y -framerate 30 -start_number 1 \
 -i 'build/master/%04d.ppm' -i build/audio/Aube.wav -map 0:v:0 -map 1:a:0 -t 8.5 \
 -vf 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,hqdn3d=1.25:0.85:1.55:0.9' \
 -c:v libx264 -preset slow -tune film -crf 14 -profile:v high -level:v 4.1 -g 60 \
 -color_primaries bt709 -colorspace bt709 -color_trc bt709 -color_range tv \
 -video_track_timescale 30000 -movflags +faststart -c:a aac -b:a 256k -ar 48000 -ac 2 \
 -metadata title="Anneraud | La voûte de l’aube" -metadata artist="Anneraud" \
 -metadata comment="Cinéma souverain" "$dest"
python3 scripts/check_aube.py "$dest"
