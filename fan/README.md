# Rebuilding The Distant Fan

The kit contains the original sound generator, picture edit, muxer, audit scripts and reference results. It contains no film frames, recorded sound, media files or third-party binaries. Extract it into a fresh working directory and run the commands below at the root of the extracted kit. Keep stock and temporary files out of repositories and release archives.

## Source file

Obtain the licensed 3840 × 2160 version of [Sergei Starostin’s wooden fan, Pexels 30243431](https://www.pexels.com/video/rustic-wooden-ceiling-fan-in-motion-30243431/). Put the file at `visual/30243431.mp4`. The footage record in `reference/footage.json` includes the observed direct download URL. Its SHA-256 must be `e321f73f336f2f7c4e9c7b1d470562e167078d32b3ad55cbf4ce349f80df76c9`. The build checks the file before rendering. The curtain candidate is optional and unused.

Pexels may replace encodes over time. A different checksum describes a different input. Review the [license](https://www.pexels.com/license/) and [terms](https://www.pexels.com/terms-of-service/) applicable to your own use.

## Environment used

This edition used Linux x86-64, Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, Pillow 13.0.0, the OpenCV 4.12.0.88 headless wheel, and FFmpeg / ffprobe 7.1.6-0+deb13u1 with libx264 and the native AAC encoder. The comparison video uses DejaVu Sans fonts in the Debian system font directory.

Use a dedicated Python environment. The OpenCV wheel was loaded locally from `visual/vendor` without changing the installed NumPy version. The following commands mirror that arrangement where the same packages are available.

```bash
python3 -m pip install numpy==2.3.5 scipy==1.17.0 Pillow==13.0.0
python3 -m pip install --target visual/vendor --only-binary=:all: --no-deps opencv-python-headless==4.12.0.88
ffmpeg -version
ffprobe -version
```

Allow roughly 8 GB of free scratch space for intermediates, the two finished files and decoded PCM. All paths are relative to the kit root. Run Python with assertions enabled.

## Build and check

```bash
python3 -B delivery/rebuild.py render
python3 -B delivery/rebuild.py verify
```

The first command makes the preview before the hour master. The second runs timeline, full decode, audio alignment, stereo, control, motion and color checks. A single `python3 -B delivery/rebuild.py all` performs both in a fresh directory. The renderer refuses to overwrite existing completed media. These commands perform no uploads and fetch no footage.

The original build outputs live under `delivery/`. Historical evidence is under `reference/` in the kit. Generated reports go to `delivery/`, so the references remain intact. To compare the new files with this edition from the kit root, use

```bash
sha256sum --check reference/VIDEO-SHA256.txt
```

Exact bytes can depend on the machine, numerical libraries, thread behavior and encoder build. If a different environment produces different hashes, retain the new measurements and examine the differences. Do not reuse a report for a different media hash.

## Files and checks

| Location | Purpose |
|---|---|
| `audio/air.py` | Stereo generator, seed, spectral profile, overlap-add and endpoint fades |
| `visual/register.py` | Source verification, camera registration and phase measurement |
| `visual/work.py` | Forward overlap, temporal interpolation, YUV grade and closed-GOP video |
| `delivery/assemble.py` | Integer picture repetition, continuous AAC and MP4 signaling |
| `delivery/provenance.py` | Source file identity and exact timestamp checks |
| `delivery/inspect_media.py` | Timeline audit, SPS/VUI, MP4 nclx and every decoded frame |
| `delivery/extract_audio.py` | Full AAC decode, PCM hash and EBU R128 measures |
| `delivery/inspect_audio.py` | Levels, fades, joins, autocorrelation, stereo retention and deliberate controls |
| `delivery/align_audio.py` | Sample-aligned comparison with newly synthesized PCM |
| `delivery/inspect_picture.py` | Blade-region luma and direction measurements from the actual mux |
| `delivery/gray_check.py` | Independent grayscale control through the encoder and master metadata path |
| `delivery/review_cut.py` | Private ten-second visual comparison with an annotated wrap |

Private video comparisons and downloaded media belong in `visual/`. Only the two finished audiovisual works, relevant documentation and stock-free code belong in a handoff.

