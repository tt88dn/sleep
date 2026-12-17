# Delivery notes

In a fresh checkout, use Linux with FFmpeg and ffprobe (libx264 and AAC), Python 3.12.16, numpy 2.3.5, scipy 1.17.0, Pillow 13.0.0, and GNU coreutils. Allow several GiB of free disk space.

```sh
bash scripts/render.sh
(cd dist && sha256sum -c SHA256SUMS)
```

The input stems own the fades (about 12 s in, 30 s out). Muxing copies the video and encodes AAC-LC stereo at 48 kHz, targeting 256 kb/s. It does not loop, pad, shorten, normalize or apply a second fade. Run this independently on completed masters:

```sh
python3 -B scripts/check.py dist/rain-window-60min.mp4 dist/moonlit-ambient-60min.mp4
```

The gate checks a zero-based 3,600 s timeline, H.264 1920×1080/60 yuv420p BT.709, every video PTS, AAC packet continuity (including one 1,024-sample priming packet), 216,000 decoded frames and 172,800,000 decoded samples per channel. Each MP4 must be smaller than 512 MiB. It rejects silence, digital sample clipping, quiet interior gaps, excessive median levels or missing endpoint attenuation. Its JSON includes sample peak (not true peak or LUFS), frame fingerprints and one-second stereo RMS at 0, 11, 1,800, 3,570 and 3,599 seconds. These checks do not measure therapeutic benefit or certify the exact fade shape. Review picture and sound separately, especially near the endpoints and loop joins.

## Optional one-time GitHub release

Only install the reviewed template as `.github/workflows/sleep-release.yml` in `tt88dn/sleep` with workflow-writing permission. Use **Actions → Publish Sleep v1.0.0 → Run workflow** on main and explicitly check the publish box, or push to main with the exact head commit message `release: sleep-v1.0.0`. No timer is configured. The read-only job rebuilds and checks the media. The isolated publisher uses the repository's temporary Actions identity; no personal token is required. It checks main and both hashes, reserves a new tag without moving any ref, and verifies the three uploaded draft assets against GitHub's SHA-256 digests before publication. If the job stops after reservation, inspect the tag and any draft manually. A rerun will not replace them. A rebuild may differ byte-for-byte from another FFmpeg build: use the checksums shipped with that release.

Without workflow access, a repository writer can [create a draft release in GitHub](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository) for the reviewed commit, select an unused tag and attach the two verified original exports plus SHA256SUMS. Check the files before publishing. Do not commit the MP4s to Git: [regular Git files](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github) have a 100 MiB limit; [individual release assets](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) must be smaller than 2 GiB.
