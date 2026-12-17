#!/usr/bin/env bash
# Fetch only the two reviewed camera original files from their public CDN URLs.
# Do not cache or publish these files. For an offline rebuild supply the hash-pinned originals.
set -euo pipefail
[[ $# == 1 && -d $1 ]]
get() {
  local id=$1 cadence=$2 pin=$3 bytes=$4 target
  target="$dest/p${id}.mp4"
  [[ ! -e $target && ! -L $target && ! -e $target.part && ! -L $target.part ]]
  curl -q --proto '=https' --fail --silent --show-error \
    --connect-timeout 20 --max-time 180 --max-filesize "$bytes" \
    "https://videos.pexels.com/video-files/$id/$id-uhd_3840_2160_${cadence}fps.mp4" -o "$target.part"
  [[ $(stat -c %s "$target.part") == "$bytes" ]]
  printf '%s  %s\n' "$pin" "$target.part" | sha256sum --check --status
  mv -T --no-clobber -- "$target.part" "$target"
  [[ ! -e $target.part && -f $target ]]
}
dest=$1
get 15161525 24 1b76c283400d48b65cabfe5ffffc87777ea9476a94e8b9443e522af781df7e0f 50826968
get 8192158 30 a85f9c909e3b552a76826aa4e85339b6816adc9111da5916650534101b9e0c31 138507645
