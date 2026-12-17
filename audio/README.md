# Original stereo masters

Two separate, one-hour pieces for winding down. The sound is generated locally with seeded NumPy and SciPy code, not downloaded. There are **no** field recordings, commercial samples, sound fonts, MIDI files, borrowed songs, speech or claims of sound therapy. See [what the research supports](RESEARCH.md).

| Master | What you hear | Program loudness | True peak | Loudness range |
| --- | --- | ---: | ---: | ---: |
| [Music](evidence/music.json) | Soft keys over a slowly shifting, string-like pad | −23.0 LUFS-I | −11.0 dBTP | 1.8 LU |
| [Rain](evidence/rain.json) | Rain beyond a window, no music or thunder | −23.0 LUFS-I | −9.5 dBTP | 1.1 LU |

## Render from source

Run these commands **from this directory** with Python 3.12 and FFmpeg/ffprobe on PATH. The reference run used Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0 and FFmpeg 7.1.6 with the ebur128 filter. Allow 4 GB of free disk space for sequential renders, including the transient float mix, plus space for any video. The scripts make no network requests.

```sh
python3 -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1
python3 -B render.py music
python3 -B verify.py music.flac
python3 -B render.py rain
python3 -B verify.py rain.flac
```

Both outputs are **48 kHz, stereo, 24-bit FLAC**, exactly 172,800,000 samples per channel. The renderer refuses to overwrite an existing master. For a short test, try `python3 -B render.py rain --seconds 120 --out trial.flac` and `python3 -B verify.py trial.flac --seconds 120`. Short runs are new arrangements with the same fades, not cropped excerpts. Software builds and floating-point libraries can affect bit-level reproducibility.

Encode directly from the FLACs. For a one-hour MP4 with a single 48 kHz stereo AAC track, check the actual encoded stream with `python3 -B verify.py --aac path/to/finished.mp4`. This checks audio, not video timestamps or display quality.

## How it sounds

- **Music, seed 507311.** In [score.py](score.py), sustained tones carry common pitches across chord changes. An original set of chord paths and keyboard gestures becomes 305 phrases, 834 sustained gestures and 961 keyboard attacks. Slightly stretched partials and a soft contact sound suggest felt keys; small changes in pitch and bow pressure broaden the sustained layer. The instrumental is synthesized at 16 kHz, then interpolated with overlapping filter margins to 48 kHz. Its deliberately dark spectrum is not a claim of full-band acoustic recording.
- **Rain, seed 204619.** In [render.py](render.py), two filtered stereo beds sit beneath 424,735 scattered impacts: 334,712 on foliage, 68,435 on the pane and 21,588 on the roof. Short damped textures recur as individual grains, not as a looped recording. Their timing, placement, level and weather envelopes evolve separately. Filter state and trailing drops carry across block boundaries.
- **Mastering.** Both pieces fade in over 12 seconds and out over 30 seconds. FFmpeg measures the entire performance before a single constant gain adjustment. There is no automated ducking, abrupt end cue or repeated audio segment used to fill the hour.

## What the checks mean

[verify.py](verify.py) scans the entire decoded stream. It checks format and sample count, measures EBU R128 loudness and true peak, compares aligned one-second hashes, checks channel balance and waveform steps, and examines 100 ms and one-second RMS windows. Only the body-level tests exclude the intentional fades. A failed check returns a nonzero status. The thresholds are production choices, not clinical safety limits.

The JSON files above describe the reference FLACs. Both passed 13 numerical checks. There were no exact matching aligned one-second blocks and no interior 100 ms window below −45 dBFS. Hashing does not rule out similar-sounding phrases or shifted repetitions. Listening checks used decoded mono excerpts at 24 kHz, not two hours of real-time listening: 12 seconds of music at 00:00, 15:46, 29:57, 48:08 and 59:48, and 10 seconds of rain at 00:00, 29:57 and 59:50. File loudness is not the listening level at the ear.
