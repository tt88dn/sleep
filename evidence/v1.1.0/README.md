# Filmed editions: review results

- [Visual QC and earlier rejected drafts](visual-evidence.md) explains the measured brightness pulse, the compression flicker and the correction.
- [Final mux full decode](final-decode.json) records 216,000 decoded frames and 172,800,000 decoded audio samples per channel, per 60-minute master. Presentation timestamps and audio packet continuity were checked. The local combined masters carry the exact compressed audio streams from our locally reviewed v1.0.0 masters, confirmed by SHA-256.
- Representative decoded frames and seam neighborhoods were inspected, not two continuous hours of real-time playback. These technical checks are not an audience or medical test.
- The local checksums identify the exact locally checked combined files. The GitHub runner rebuilds and independently tests the same edits and soundtrack; its packaged bytes can differ with encoder builds. Use the checksums supplied with the corresponding release.

The [rain rebuild](rain-rebuild-qc.json) and [dusk rebuild](lake-rebuild-qc.json) independently passed the picture gate after protecting the one non-repeated fade-out with finer quantization. They are not the same container bytes as the original local muxes linked above.
