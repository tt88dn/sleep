# Rain on canvas

A one-hour, original stereo soundscape from inside a canvas shelter. The canvas is heard as a warm, low-mid wash with occasional soft taps nearer to the listener. It is a different source from the brighter rain outside a window: broad, low-Q cloth modes color each drop, individual droplets come from independently seeded events, and slowly changing intensity has no fixed period. The dry source is synthesized. It contains no field recordings, downloaded samples, voices, music, thunder or end chime.

The one-hour format is a convenient stopping point, not an instruction to leave sound on all night. Start at low volume and wait for the opening fade before adjusting. The track is meant for winding down, not treating insomnia or changing sleep stages. The earlier [review of studies](https://pubmed.ncbi.nlm.nih.gov/33007706/) found mixed results and very low certainty for continuous noise; this mix has not been evaluated as an intervention.

## Run

From the audio directory, with FFmpeg/ffprobe on PATH:

```sh
python3 -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1
python3 -B render_tent.py --out tent.flac
python3 -B verify.py tent.flac
python3 -B selftest.py
```

Tested on Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0 and FFmpeg 7.1.6. Allow at least 3 GB temporary disk space. The audio source makes no requests to outside services. Repeated runs in the same environment are deterministic, but alternative builds may change encoded bytes. The renderer refuses to overwrite existing masters.

The default is exactly **60:00, stereo 48,000 Hz**, with 172,800,000 decoded samples per channel and 24-bit FLAC encoding. A constant master gain aims for −23 LUFS-I; the music-free mix has a 12-second fade-in and 30-second fade-out. This digital file loudness says nothing about sound pressure at a listener's ear. For a scratch preview with shorter fades, use `python3 -B render_tent.py --preview --seconds 24 --out tent-preview.flac`; never substitute this preview for a master.

After muxing to MP4, `python3 -B verify.py --aac path/to/output.mp4` repeats the audio check on the actual AAC stream. It does not check image, motion or video timestamps.

## Evidence

- [Render notes](evidence/render.json) include the seed and counts of independent canvas contacts.
- [Full-master sample and loudness checks](evidence/tent.json) record decoded sample count, true peak, RMS, exact aligned repetitions, and intentional fades.
- [Controls](evidence/controls.json) require a clean two-minute FLAC and AAC-LC encode to pass. The gate must reject three deliberately broken copies: 0.5 seconds of silence, +6 dB gain, and one exact repeated second.
- [Spectrum comparison](evidence/contrast.json) compares matched positions in the two designs at equal digital loudness using `python3 -B contrast.py tent.flac window.flac`. Welch power estimates show the darker sound; they do not identify what material was recorded or establish perceived realism or a clinical benefit. One-second hashes rule out exact repeats on those boundaries, not similar sounds or shifted repeats.

The full master is measured offline. Representative excerpts were decoded for playback, but no subjective listening panel or uninterrupted real-time review is reported.
