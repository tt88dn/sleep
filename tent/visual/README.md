# Under Canvas · filmed rain visual recipe

Rain spilling past the edge of a real canvas shelter, with a misty valley behind
it. Video source: **Yaroslav Shuraev**, [A View of Rain From the Tent](https://www.pexels.com/video/a-view-of-rain-from-the-tent-8961668/)
via Pexels. The exact local MP4 is pinned in `source.json` (72,749,205 bytes,
4096×2160, 24 fps, 27.416667 s). Camera registration uses frames F58–F216 of
that specific file. The source is daylight rain; the dim grade does not claim a
nighttime shoot, a named place, a continuous hour of recording, or a live view.
There is no generated replacement imagery.

## How to run

With Python 3.12 and FFmpeg built with libx264:

```sh
# Ubuntu 24.04: sudo apt-get install ffmpeg python3.12-venv
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
ffmpeg -hide_banner -encoders | grep libx264
# Obtain the exact original from the linked Pexels source page.
python render_tent.py --source source/p8961668.mp4 --out out
python qc_tent.py --source source/p8961668.mp4 --out out
```

The default downloads must match the locally pinned source SHA-256. Stop if
the provider changes the delivered variant: do not reset the hash silently.
Allow several minutes, about 2 GiB of disk for private intermediates, three
encoder threads and sufficient room for the final audiovisual mux. Verified
with FFmpeg 7.1.6. Another environment or x264 scheduling run can yield
different compressed bytes, so its own gates must pass.

Keep `out/tent-film-60m-silent.mp4` private; use it as the picture stream for
the original soundtrack. The report in `out/tent-film-qc.json` records the
actual SHA-256, source provenance, test scope and measured values. Do not add
the raw unlicensed-for-redistribution Pexels source or silent MP4s to GitHub.

## Creative edit

- **Stabilize the landscape, not the weather.** `registration.json` contains
  numeric per-exposure similarity transforms inferred from the distant ridge.
  The original 159 selected frames have at least 13 agreeing anchors each.
  The source is sampled into an approximately 3232×1818 valid crop, then
  reduced to Full HD. No empty transform borders are used.
- **Dim without faking weather.** The original light and gently moving runoff
  are retained. The shot is slowed to approximately 22.5% of source speed
  (89/20 stretch) and temporal blending samples it at 60 output fps. It is
  **not native 60 fps capture**. Stock audio is removed entirely.
- **Close a same-shot cycle.** A 24 s base period blends the 5 s overlap using
  complementary cosine weights. In the small top strip a shape-aware shift
  aligns the near canopy edge while blending the same two recorded times.
  The stabilized mountain scenery is not warped again. There are no
  different-scene cuts or added raindrops.
- **Keep codec behavior quiet.** One closed keyframe-delimited cycle repeats
  150 times, avoiding very frequent intra refresh. Seeking in a local file
  can take longer. The picture opens and ends on the same already dim
  filmed view. The separately produced soundtrack can fade; the picture
  does not introduce a black-frame transition.

## Gates and permitted use

The verifier checks both source hash and native cadence; 1920×1080,
216,000 correctly timestamped progressive presentations, 60/1, silent-only,
SAR 1:1 and studio-range BT.709; matching compressed payloads for repeated
periods; one full independent coded cycle plus actual joins at decode;
darkness, broad and local luma jumps, held frames, distant scene anchors, visible
canopy (coverage across both the uppermost row and upper 12% image band) and compression fidelity. These file checks are not a guarantee about
display brightness, platform re-encoding, or audience response.

The source is covered by the [Pexels Content License](https://www.pexels.com/terms-of-service/)
(Section 5, not CC0). Sources are not to be redistributed as stock, on their
own as stills or video files, or under a blanket repository code license. The
intended public asset is the **finished edited audiovisual work only**, with the
new soundtrack. Credit Yaroslav Shuraev and link the source page in the
release and posting descriptions. Do not imply that the production filmed or
owns the licensed shot. No footage, credentials or provider cookies belong
in the project repository.
