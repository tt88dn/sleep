#!/usr/bin/env bash
# Build and review the licensed audiovisual work; the workflow owns SHA256SUMS.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
umask 077

asset=tent-rain-filmed-60min.mp4
for name in "$asset" SHA256SUMS; do
  [[ ! -e dist/$name && ! -L dist/$name ]]
done
mkdir -p -- dist
stage=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/sleep-tent.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
stock=${SLEEP_TENT_STOCK:-"$stage/stock/p8961668.mp4"}
if [[ -z ${SLEEP_TENT_STOCK:-} ]]; then
  mkdir -- "$stage/stock"
  bash scripts/fetch-tent-stock.sh "$stage/stock" tent/visual/source.json
fi
stock=$(realpath -e -- "$stock")
python3 -B tent/visual/render_tent.py --source "$stock" --out "$stage/visual"
python3 -B tent/visual/qc_tent.py --source "$stock" --out "$stage/visual"
jq -e '.passed == true' "$stage/visual/tent-film-qc.json" >/dev/null

# Audio module builds an original one-hour stereo track, with matching verifier.
# Both the stem and its AAC encoding must pass the episode's audio gate.
stem="$stage/tent.flac"
python3 -B tent/audio/render_tent.py --out "$stem"
python3 -B tent/audio/verify.py "$stem" >"$stage/audio-stem-qc.json"
jq -e '.passed == true' "$stage/audio-stem-qc.json" >/dev/null
bash scripts/mux.sh "$stage/visual/tent-film-60m-silent.mp4" "$stem" "$stage/$asset"
python3 -B tent/audio/verify.py --aac "$stage/$asset" >"$stage/audio-mux-qc.json"
jq -e '.passed == true' "$stage/audio-mux-qc.json" >/dev/null

(( $(stat -c%s "$stage/$asset") < 1992294400 ))
install -m 644 -- "$stage/$asset" "dist/$asset"
