#!/usr/bin/env bash
# Publishable release runner. The film edits and soundtrack remain separate private
# intermediates; only the completed creative audiovisual works enter dist/.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
umask 077
filters=$(ffmpeg -hide_banner -filters)
encoders=$(ffmpeg -hide_banner -encoders)
grep -Eq '^[[:space:]]*[^[:space:]]+[[:space:]]+zscale[[:space:]]+' <<<"$filters"
grep -Eq '^[[:space:]]*[^[:space:]]+[[:space:]]+libx264[[:space:]]+' <<<"$encoders"
rain=window-rain-filmed-60min.mp4
water=still-waters-filmed-60min.mp4
for name in "$rain" "$water" SHA256SUMS; do
  [[ ! -e dist/$name && ! -L dist/$name ]]
done
mkdir -p -- dist
stage=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/sleep-filmed.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
stock=${SLEEP_STOCK_DIR:-"$stage/stock"}
if [[ -z ${SLEEP_STOCK_DIR:-} ]]; then
  mkdir -- "$stock"
  bash scripts/fetch-stock.sh "$stock"
fi
stock=$(realpath -e -- "$stock")
for scene in rain lake; do
  python3 -B filmed/render_film.py "$scene" --input-dir "$stock" --out "$stage/visual"
  python3 -B filmed/qc_film.py "$scene" --input-dir "$stock" --out "$stage/visual"
  jq -e '.passed == true' "$stage/visual/$scene-film-qc.json" >/dev/null
done
if [[ -n ${SLEEP_AUDIO_DIR:-} ]]; then
  audio=$(realpath -e -- "$SLEEP_AUDIO_DIR")
else
  audio=$stage
  python3 -B audio/render.py rain --out "$audio/rain.flac"
  python3 -B audio/render.py music --out "$audio/music.flac"
fi
bash scripts/mux.sh "$stage/visual/rain-film-60m-silent.mp4" "$audio/rain.flac" "$stage/$rain"
bash scripts/mux.sh "$stage/visual/lake-film-60m-silent.mp4" "$audio/music.flac" "$stage/$water"
python3 -B scripts/check.py --max-mib 1900 "$stage/$rain" "$stage/$water"
python3 -B audio/verify.py --aac "$stage/$rain"
python3 -B audio/verify.py --aac "$stage/$water"
( cd -- "$stage" && sha256sum "$rain" "$water" > SHA256SUMS )
for name in "$rain" "$water" SHA256SUMS; do
  install -m 644 -- "$stage/$name" "dist/$name"
done
