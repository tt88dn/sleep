#!/usr/bin/env bash
# Run in a fresh checkout with the documented dependencies.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
rain=rain-window-60min.mp4
music=moonlit-ambient-60min.mp4
for file in "$rain" "$music" SHA256SUMS; do
  [[ ! -e dist/$file && ! -L dist/$file ]] || { echo "Output already exists: $file" >&2; exit 1; }
done
( cd visual && python3 -B render.py --out work && python3 -B verify.py --out work )
( cd audio && python3 -B render.py rain && python3 -B render.py music )
bash scripts/mux.sh visual/work/rain-60m.mp4 audio/rain.flac "dist/$rain"
bash scripts/mux.sh visual/work/lake-60m.mp4 audio/music.flac "dist/$music"
python3 -B scripts/check.py "dist/$rain" "dist/$music"
python3 -B audio/verify.py --aac "dist/$rain"
python3 -B audio/verify.py --aac "dist/$music"
( cd dist && sha256sum "$rain" "$music" > SHA256SUMS )
