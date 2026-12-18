# The Distant Fan

**Technical review · 18 December 2026**

A three-blade wooden ceiling fan turns under dark rafters. The edit keeps amber grain visible against cool shadows and trims the bright opening at the edge of the original shot. The soundtrack is an original stereo synthesis of moving air and a distant motor. There is no speech, music or stock audio.

## Deliverables

| Check | 24-second preview | One-hour master |
|---|---:|---:|
| File | `distant-fan-preview-24s.mp4` | `distant-fan-60min.mp4` |
| Bytes | 12,507,149 | 1,875,756,898 |
| Duration of both tracks | 24.000 s | 3,600.000 s |
| Decoded frames | 1,440 | 216,000 |
| Decoded samples per channel | 1,152,000 | 172,800,000 |
| Integrated loudness | −26.6 LUFS | −26.5 LUFS |
| True peak | −14.8 dBTP | −13.2 dBTP |
| Loudness range | 0.2 LU | 0.3 LU |
| Audio fade in / out | 1.25 / 1.75 s | 5 / 9 s |

Both MP4 files contain H.264 High, level 4.2, 1920 × 1080 progressive at 60/1 fps, 8-bit 4:2:0, and AAC-LC stereo at 48 kHz with a 256 kb/s encoding target. The master explicitly signals square pixels and a 16:9 display. The preview uses the same 16:9 raster and leaves sample aspect unspecified. It occupies 11.93 MiB of the 18 MiB allowance.

**Preview SHA-256**  
`d3f4649467aa9512c009af01d66c65173b10e3d7bfcb35ffa68bfb4ca7bfdade`

**Master SHA-256**  
`2479cffa2aa1c484036e086e6438c327bc0201d10dcc97bcd986f31c0067b50a`

## Film and credit

The picture comes from [Sergei Starostin’s recorded wooden fan on Pexels](https://www.pexels.com/video/rustic-wooden-ceiling-fan-in-motion-30243431/). The downloaded file is 119,413,804 bytes. It contains 1,186 H.264 frames at 3840 × 2160 with regular 1001/30000-second presentation intervals and a duration of 39.572867 seconds. The source SHA-256 is `e321f73f336f2f7c4e9c7b1d470562e167078d32b3ad55cbf4ce349f80df76c9`.

The alternate [window and curtain by Kadir Altıntaş](https://www.pexels.com/video/moody-indoor-view-of-window-with-blowing-curtain-36989627/) measured 3840 × 2160, 25/1 fps and 21.12 seconds. Its window and kitchen objects competed for attention. Only the fan shot enters the finished work. The file measurements and both acquisition records are in `footage.json`.

The [Pexels License](https://www.pexels.com/license/) and [Terms of Service, sections 5 and 6](https://www.pexels.com/terms-of-service/) were checked on 18 December 2026. Section 5 permits adaptation and distinguishes a new creative combination of media from standalone stock distribution. Here, a new hour-long sound design is combined with a stabilized, retimed and graded visual edit. Keep the source files, intermediates and internal comparison outside distribution. No recognizable people or conspicuous brands were seen in the selected framing. No separate rights or endorsement are asserted.

**Suggested credit**  
Footage by Sergei Starostin via Pexels, clip 30243431. Original stereo sound design and edit for *The Distant Fan*.

## Motion and color

The usable shot precedes a large camera move. Samples from source frames 22 through 193 contribute to the edit. Background estimates across 21 frames guide stabilization. Matching blade positions over approximately two turns set the 128.26-source-frame period. The picture runs at 53.50% of file playback speed. A forward overlap of about 2.56 seconds and local motion registration align the ends. A Gaussian temporal filter interpolates real adjacent film samples onto 480 output frames. Soft blade edges are intentional.

One eight-second picture cycle repeats 450 times. The 449 internal joins have continuous frame timestamps. The relative blade positions advance throughout the outer band examined. The first 300 native source frames were compared against master frames 600–1199, covering 10.000 to just before 20.000 seconds. The preview and master match at every pixel of the 600 measured luma planes scaled to 640 × 360.

| Outer-blade measurement | Source | Master |
|---|---:|---:|
| Apparent blade passages per second | 1.392 | 0.749 |
| Median forward phase step per file frame | 5.629° | 1.520° |
| Zero or backward steps in this band | 0 of 299 | 0 of 599 |
| Temporal luma energy at or above 8 Hz | 4.708% | 0.112% |
| Median absolute pixel change per frame, Y codes | 3.692 | 0.504 |

At the 16-second join, frame 959 to 960, the measured phase advanced 1.246°. The mean absolute change of sampled blade pixels was 0.634 Y codes. The change in the mean of those pixels was 0.048 codes. Visual samples were inspected immediately before, at and after the join and at several other blade positions. A dark central hub, soft blade tips and the timber beam remained visible.

The angle is a three-blade image measurement under perspective. The near-hub ring also contains static hardware and showed ambiguous steps in both files. See the sensitivity results in `blade-motion.json`. These checks cannot establish the sensor cadence, physical RPM or true pre-sampling direction. Interpolation does not recover information lost to aliasing. The frequency comparison describes only the selected image region. No safety certification is implied.

Both final muxes report `color_range=tv` and BT.709 primaries, transfer and matrix. Their H.264 VUI and MP4 nclx fields agree. The production path retains limited-range YUV throughout the grade. A separate twelve-patch gray reference passed through the same encoder and master signaling path. All twelve interior medians from Y=16 through Y=235 returned exactly, including low levels 20, 24 and 32. Chroma remained neutral. See `gray-check.json`.

## Sound and continuity

The renderer generates 65,536-sample spectral blocks with 50% overlap and a sine window. Each block receives new seeded random coefficients. Low frequencies stay close to the center. Air widens gradually above the motor. The picture cycle never restarts the audio.

The checks used decoded AAC from the final MP4 files. A second direct PCM decode matched each analyzed stream by SHA-256. FFmpeg’s EBU R128 meter supplied integrated loudness, loudness range and true peak. Every decoded stereo sample also aligned with a fresh synthesis of the original waveform. Zero-lag correlation was 0.999940 left and 0.999941 right. All 5,252 full body blocks favored zero lag over either one-sample offset.

- **Fades and dropouts.** First and last 100 ms of the master measured −94.6 and −105.3 dBFS RMS. The 50% amplitude crossings occurred 2.535 seconds from the start and 4.445 seconds from the end. Ten-millisecond raw RMS is variable on low-frequency noise. The reports retain raw correlations of 0.945 and 0.943 and give 0.994 and 0.995 after smoothing the envelope with a 40 ms Gaussian standard deviation. Neither channel had a 10 ms body window below −60 dBFS.
- **Steadiness.** Across the 3,586-second body, one-second RMS varied by 0.197 dB standard deviation. The strongest 0.05–8 Hz amplitude modulation measured 0.027 dB. All 3,600 one-second stereo block hashes were distinct. A low-band correlation screen from 0.1 to 180 seconds peaked at an absolute 0.00315. At the eight-second picture period it was −0.00035.
- **Spectral lines.** The screen compared 1 Hz bins from 35 Hz to 14.5 kHz with a 17-bin local median. The strongest long-term prominence was 1.19 dB. A second scan of 149 blocks of 24 seconds peaked at 4.98 dB. Neither exceeded the 8 dB flag. A 917 Hz test tone added to a private in-memory copy triggered the detector. It is absent from the programme.
- **Joins.** The largest adjacent sample step at the 449 picture joins was −40.50 dBFS. The maxima at all AAC edges and synthesis hops were −36.85 and −38.29 dBFS. A control sampled once every 1,021 samples returned −36.77 dBFS. The largest change between adjacent 250 ms level windows at a picture join was 1.86 dB on the left at 1,808 seconds. There is no audio edit at that point.

### Motor retention under mono playback

The fold-down is (L + R) / 2. The gate permits a loss of 1.5 dB against each channel. The same gate was applied to a deliberately inverted right channel using (L − R) / 2. The 45–155 Hz band measured −33.252 dBFS left, −33.252 dBFS right and −33.258 dBFS mono. The normal mono result lost 0.006 dB relative to the mean channel power. The inverted test lost 28.741 dB and failed as intended. The four narrower motor checks also caught the inversion.

Audio review was instrument-based. These measurements do not imply a human listening pass or promise an individual experience. Separate research and reader context are in `SOUND-NOTES.md`.

## Decode and verification

All video packets follow exact 1/60-second presentation intervals. The strict full-resolution decode returned 216,000 ordered frames, no adjacent checksum matches and no mismatches against the expected 480-frame sequence. Every eight-second video payload group shared the same SHA-256. The AAC timeline carries a 1,024-sample priming packet before zero. Presented samples begin at zero and stop at 172,800,000 per channel. The tracks end together.

The JSON files bind measurements to each file’s name, exact byte count and SHA-256. The source kit includes the render and analysis scripts. It excludes stock files, intermediate movies and the private review clip.

## Reproduction result

A second render started from the licensed film and the scripts listed in `rebuild-test.json`. It reused no intermediate picture or audio files. Both MP4s reproduced the original byte counts and SHA-256 digests on this system. The original and independent render identities are recorded side by side in the JSON evidence.
