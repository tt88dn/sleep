# After Lights-Out · visual plates

Two quiet **silent visual tracks** for one-hour, landscape sleep videos.
Both are original procedural illustrations. No downloaded images, fonts,
footage, text, service keys or external rendering services are required.

- **Rain:** a sleeping cat on a windowsill. The city lights stay out of focus;
  eight individual drops move slowly over the glass at staggered times.
- **Lake:** a dark violet mountain lake. The crescent, horizon and stars stay
  still. Ten narrow reflections drift at different rates on the water.

These are deliberately dark cinemagraphs, not a continuously changing
slideshow. There are no cuts, flashes, titles or camera moves. The same
two-minute picture cycle is used 30 times; the audio is made separately.
The visuals make no medical claim.

## Render

Run inside this directory. On Ubuntu, install FFmpeg (including ffprobe
and the libx264 encoder), Python 3.12 and its venv support. For example:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
ffmpeg -hide_banner -encoders | grep libx264
python render.py --out work
python verify.py --out work
```

Pass `rain` or `lake` after `--out work` for one scene only. To rebuild just
the artwork, run `python artwork.py --out work`. No sources outside this
directory are read. FFmpeg 7.1.6 and Python 3.12.16 were used for validation.
Rendering one scene takes roughly 30–40 s and checking it takes another
25–45 s on the test machine; allow more time on shared runners. The scripts
stream raw pictures through pipes rather than writing an hour of frames to
disk. Budget about 100 MiB of working space for both renders, excluding
installed packages and any separate audio or muxed files.

| Output under `work/` | Purpose |
|---|---|
| `rain.png`, `lake.png` | Initial dark plates, without moving light overlays |
| `*-cycle.mp4` | A 120 s independent picture cycle |
| `*-60m.mp4` | Silent delivery tracks, exactly 3,600 s each |
| `*-qc.json` | Per-file verification report with checksums and probe data |

## Picture design and encoding

The authored R′G′B′ signals are explicitly converted to studio-range BT.709
Y′CbCr. Every moving overlay is evaluated at its own presentation time
`n / 60`. The rain envelope vanishes smoothly before each drop resets;
water glints use integer harmonics of the full period. The last sample is
at 119 + 59/60 s, not a duplicate of the next period's first sample.
The picture pass does not infer audio timing or modify the soundtrack.

The output is 1920×1080, 16:9, square pixels, progressive H.264 High,
8-bit 4:2:0, 60/1 fps. There are 216,000 video samples per hour. The
encoder uses one closed GOP per 120 s, with no B-pictures, so that the
cycle can be copied exactly and the picture-only file stays small.
This long-GOP choice is specific to these nearly still scenes and may
make seeking slower than in a short-GOP editing master. It is not a
general bitrate or keyframe recommendation for filmed content.

The first I-picture is locally decoded to avoid writing the unchanged
quantization error of the static plate over and over. The original
unquantized plate is retained under moving highlights. Neither optical
flow interpolation nor duplicating a lower-frame-rate animation is used.

## What the verifier checks

1. Verify format, dimensions, color tags, aspect, duration, frame rate,
   video-only stream count and file size.
2. Check all 216,000 packet timestamps and durations using integer ticks.
   Check keyframe positions, sample sizes and SHA-256 of each independent
   compressed period. Require all 30 periods to agree byte for byte.
3. Decode luma from a full 7,200-frame period and the next actual IDR.
   Measure adjacent changes, including the join. Fail on any identical
   adjacent luma frames, large brightness changes, or excessive area
   changing at once.
4. Re-evaluate the artwork and motion at 26 timestamps. Compare the
   decoded luma with the intended picture, including cosine agreement
   inside the moving areas rather than just whole-image similarity.

These are engineering checks on the supplied files. They are not a
real-time viewing of the hour, a measurement of a viewer's screen
brightness, a medical test or a guarantee about a platform's transcode.
The JSON records the checksums actually tested; FFmpeg, libx264 and CPU
differences may change compressed bytes on a different machine.
