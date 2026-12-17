# After Lights-Out · filmed editions

The picture is based on recorded footage, not generated illustrations. These
scripts build private picture stems to be paired with the project's original
hour-long soundtracks. Do not publish the silent stems or stock downloads.

| Edition | Picture source | Edit |
|---|---|---|
| Window Rain · filmed | [Raindrops Flowing on Glass](https://www.pexels.com/video/raindrops-flowing-on-glass-15161525/) by **Phil Desforges** via Pexels | Night footage. Exact source: 3840×2160, 24000/1001 fps, 15.973333 s. A 25 s edited loop with soft matching ends. |
| Still Waters · filmed | [A NIght View of a River](https://www.pexels.com/video/a-night-view-of-a-river-8192158/) by **Tom Fisk** via Pexels | Twilight footage. Exact source: 3840×2160, 30000/1001 fps, 45.111667 s. A 60 s edited loop with soft matching ends. This scene is not advertised as moonlit. |

Both sources are credited in the project, and the original stock sound is
removed. No other footage, illustrations, people, signage, text slides or
brand overlays are used. Bright lights are rolled off while retaining the glass
and water detail. A dim picture is visible from the opening frame and a 12 s fade eases out; there
are no hard scene changes between iterations. Neither source was filmed at
60 fps. The 60 fps renders blend the neighboring source exposures at each
output timestamp during deliberate slow playback. They do not claim 60
different camera exposures per second.

## Third-party media rights

The two downloaded videos use the non-CC0 [Pexels Content License](https://www.pexels.com/terms-of-service/)
(§5, checked 17 Dec 2026). Pexels allows adaptation/readapted creative
audiovisual works and prohibits standalone distribution. Cropping, scaling
or a filter alone are not sufficient. Deliver only the finished authored
work (timed edits, detail-preserving night grade, edit into sleep-length
sequences, start/end fades, plus newly produced original sound). Do not
host the source footage, the similar-looking isolated silent tracks, or
the intermediates publicly. The source code and stock media have separate rights; publishing rebuild
scripts does not grant a license to the stock footage. Publish with source credits; do not claim original
camera ownership or issue an open-content license for the stock portions.

Suggested end-user description credits: “Night rain footage: Phil
Desforges via Pexels. Twilight water footage: Tom Fisk via Pexels. Picture
edited for this project; underlying footage is licensed by Pexels. Original
sound prepared separately for this project.” Use the relevant one per video
and link its source page. These are not medical products, locations or live
webcams.

## Rebuild

1. Obtain the exact original 4K editions from the source pages. Save them
   locally as `source/p15161525.mp4` and `source/p8192158.mp4`. Do not
   commit them. `sources.json` contains the exact tested SHA-256 values;
   the renderer rejects a changed download or different variant.
2. Use Python 3.12 and FFmpeg with ffprobe libx264 and libzimg (the zscale filter). Install NumPy
   separately for the QC script:
   ```sh
   python3.12 -m venv .venv
   . .venv/bin/activate
   python -m pip install -r requirements.txt
   python render_film.py rain --input-dir source --out out
   python render_film.py lake --input-dir source --out out
   python qc_film.py rain --input-dir source --out out
   python qc_film.py lake --input-dir source --out out
   ```
3. Use the project muxer with `out/{rain,lake}-film-60m-silent.mp4`
   and the corresponding original soundtrack. Copy the video stream, keep
   the hour exact, and add only the final mixed creative work (not the
   pictures by themselves) to a distribution release.

Inputs are hash-pinned; durations and spatial/temporal parameters are in
`render_film.py`. FFmpeg 7.1.6 and Python 3.12.16 were used for validation.
Allow multiple minutes per scene and a few GiB of free disk space for the
lossless flattened loop, encode, mux and checks. The picture cycles use one key frame per 25 s (rain) or 60 s (twilight),
so seeking in local standalone files may take longer; this prevents a
periodic change in texture at frequent intra resets. The local renders preserve
studio-range BT.709 matrix, primaries and transfer throughout. Encoded bytes
can differ with FFmpeg build, libx264 or CPU.

## How the filmed shots are edited

A cosine-weighted 5 s overlap uses temporal neighbors from the very same
take. The short shutter kernel wraps across the cycle boundary so neither
edge of the gradated blend is artificially held. Real raindrops and
water ripples remain in the frames. Slight changes in exposure are
controlled; for the night rain shot there is a measured short flare in the
source. The correction is tapered and only subtracts its diffuse lighting
component, preserving the recorded high spatial-frequency droplet detail.
To avoid uneven quantization jumps on the fade-out, it is performed in
16-bit Y′CbCr before ordered dithering back to 8 bits. The single final
cycle uses a finer constant quantizer to preserve that dither without
increasing the size of the repeated body.

## Checks on the actual encoded hour

Audit all 216,000 output picture presentations, constant timestamp spacing,
source hash and native source cadence, 1920×1080, 60/1 CFR, no stock audio,
16:9/SAR 1:1, and BT.709 studio-range color tags. Decode the complete intro,
middle and outro cycles and samples across the actual joins. Middle loops
must be independent and byte-identical except for container timing. Check
dark luma, spatially localized temporal changes and quantized holds outside
fades. Compare compressed output to the lossless edited loop to screen for
bitrate-induced loss of detail. Inspect actual decoded crops as well as
aggregate metrics. No whole-hour real-time viewing or downstream platform
transcoding verification is implied by these checks.

[Credits](CREDITS.md) · [Publishing safeguards](RELEASE.md) · [YouTube descriptions](YOUTUBE.md).

[Decoded visual QC](../evidence/v1.1.0/visual-evidence.md).
