# Filmed editions: v1.1.0

This is a separate release from the illustrated v1.0.0 editions. Do not move or delete an existing tag or replace its files. Release only:

- `window-rain-filmed-60min.mp4`
- `still-waters-filmed-60min.mp4`
- `SHA256SUMS`

These are adapted audiovisual works: selected and edited recorded picture, rolling loop edit, original mix and timed fades. Do not publish the stock footage, grading intermediates, any silent footage/stem, or isolated picture previews. See the [Pexels terms, §5](https://www.pexels.com/terms-of-service/) and credit the respective maker and source: [Phil Desforges, Raindrops Flowing on Glass](https://www.pexels.com/video/raindrops-flowing-on-glass-15161525/); [Tom Fisk, A NIght View of a River](https://www.pexels.com/video/a-night-view-of-a-river-8192158/). Publishing the source code does not grant rights in the stock footage. The Still Waters picture was filmed at twilight; do not label it as moon footage. Both exports are 60 fps delivery, not real source exposures at 60 fps.

## Rebuild

Install the documented project's FFmpeg/libx264, Python, NumPy, SciPy, and GNU tools. From the repository root:

```sh
bash scripts/render-filmed.sh
(cd dist && sha256sum -c SHA256SUMS)
```

The builder checks the two pinned downloads by size and SHA-256, and each picture renderer rechecks its source. The picture QC runs without skipping the compression test. The final mux keeps the original one-hour soundscape and checks the encoded audio and video before publishing. Use a verified local directory of the original downloads (`p15161525.mp4`, `p8192158.mp4`) instead of network access if needed:

```sh
SLEEP_STOCK_DIR=/path/to/private-stock SLEEP_AUDIO_DIR=/path/to/approved-flac bash scripts/render-filmed.sh
```

The optional audio override directory contains `rain.flac` and `music.flac`. Use it only with originals whose checksums you have separately verified. GitHub rendering uses the project's audited, deterministic sound synthesis without an override. Differences in encoder builds can change the binary output even when the source and content are the same: verify against the new release's checksums. Work files are private and transient; a public final artifact contains only the named MP4s and checksum file.

## Publish once

Review the edit and its local QC before pushing the exact head commit message `release: sleep-v1.1.0` to `main` in `tt88dn/sleep`. Or manually dispatch the workflow on `main` and check the confirmation box. The job fails on changed source bytes, picture or sound QC, an outdated main, or an occupied tag. It uploads and verifies a draft before publishing. If tag reservation succeeds but publication is interrupted, inspect the draft and tag manually; a rerun will not replace them.

Both documented item-download endpoints redirected to the exact public CDN objects in a test and both objects matched their full SHA-256 checksums without a cookie or login. This does not guarantee access or an unchanged source on future Actions runners. Do not skip a source hash, scrape a new rendition, use a mirror, commit source stock, or ask for a token. If the release job cannot retrieve the same bytes, use only manually acquired originals from the licensed source pages, verify and build locally, and attach just the verified final MP4s and checksums to a [new GitHub draft Release](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository) with an authorized writer session. If release write access remains unavailable, publish the code and provenance only, share the checked MP4s privately, and label Release delivery as blocked.
