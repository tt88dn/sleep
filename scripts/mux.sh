#!/usr/bin/env bash
# Mux a complete silent master and an already faded 48 kHz stereo stem.
set -euo pipefail
[[ $# == 3 && $3 == *.mp4 ]] || { echo 'usage: bash scripts/mux.sh VIDEO AUDIO OUTPUT.mp4' >&2; exit 2; }
[[ ! -e $3 && ! -L $3 ]] || { echo 'Refusing to overwrite output' >&2; exit 1; }
[[ "$(ffprobe -v error -select_streams a:0 -show_entries stream=sample_rate,channels -of csv=p=0 "$2")" == '48000,2' ]]
mkdir -p -- "$(dirname -- "$3")"
ffmpeg -nostdin -hide_banner -loglevel error -xerror -n -i "$1" -i "$2" \
  -map 0:v:0 -map 1:a:0 -map_metadata -1 -map_chapters -1 \
  -c:v copy -c:a aac -profile:a aac_low -b:a 256k -ar 48000 -ac 2 \
  -movflags +faststart -video_track_timescale 60000 "$3"
