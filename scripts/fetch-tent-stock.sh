#!/usr/bin/env bash
# Download exactly the licensed, reviewed Pexels object. Never publish this file.
set -euo pipefail
[[ $# == 2 && -d $1 ]]
dst=$1/p8961668.mp4
manifest=$2
bytes=72749205
pin=afcd13dbc02c1c08911e8a8a992edf477eae09791596e1e17a0066fc2943174f
url=https://videos.pexels.com/video-files/8961668/8961668-uhd_4096_2160_24fps.mp4
jq -e --argjson size "$bytes" --arg hash "$pin" '
    .download == "https://www.pexels.com/download/video/8961668/" and
    .filename == "p8961668.mp4" and .sha256 == $hash and .bytes == $size
' "$manifest" >/dev/null
[[ ! -e $dst && ! -L $dst ]]
tmp=$(mktemp -- "$1/.tent-stock.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
curl -q --proto '=https' --fail --silent --show-error \
  --connect-timeout 20 --max-time 180 --max-filesize "$bytes" "$url" -o "$tmp"
[[ $(stat -c%s -- "$tmp") == "$bytes" ]]
printf '%s  %s\n' "$pin" "$tmp" | sha256sum --check --status
ln -T -- "$tmp" "$dst"
