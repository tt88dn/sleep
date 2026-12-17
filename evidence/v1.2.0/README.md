# Tent Rain: verification

- [Finished local MP4](final-decode.json): 3,600 seconds, 216,000 video frames, and 172,800,000 decoded audio samples per channel. The checker decoded the full file and verified all presentation timestamps, priming, and audio continuity.
- [Picture gate](tent-film-qc.json): low-frequency luma change across the authored wrap was under 0.07 TV-range codes versus the 0.43 budget. The tent canopy and landmarks stayed visible in the sampled opening, body, and seams. The original capture rate was 24 fps; the master uses 60 fps interpolation.
- [Final stereo AAC gate](aac-qc.json): 13/13 checks; approximately −23.1 LUFS-I and −9.8 dBTP. The [audio negative controls](../../tent/audio/evidence/controls.json) rejected an inserted dropout, gain error, and exact repeat. The [spectral comparison](../../tent/audio/evidence/contrast.json) measures a darker spectrum than the earlier window-rain mix in sampled segments. It is not a listener preference test or evidence about sleep.
- The visual preview and decoded stills inspect representative images and seams, not an uninterrupted hour of real-time viewing. The picture is intentionally looped; the audio was synthesized over the full hour, with no short segment looped end to end.
- `SHA256SUMS.local` identifies the exact local master. For the GitHub rebuild, use the checksums attached to its Release.

The [picture rebuilt from a clean directory](tent-picture-rebuild-qc.json) also passed the same gates.
