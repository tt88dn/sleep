# Sleep Audio

The first release contains two original hour-long videos to wind down with: **slow instrumental ambience** over a dark lake and **gentle rain without thunder** by a window. The images move slowly, with no titles or end cards in playback. There is no speech. The files are meant for listening preference, not for treating insomnia.

| Video | Sound and picture |
| --- | --- |
| Moonlit Lake | Soft original keys and sustained tones, with a dim lakeside scene |
| Rain at the Window | Original simulated rain, no thunder or music, with a dim window scene |

Look in [GitHub Releases](https://github.com/tt88dn/sleep/releases) for both MP4 masters and their checksums. Format: 1920×1080, 16:9, 60 fps, H.264, AAC-LC stereo at 48 kHz. Each video is 60 minutes, with a gentle fade in and a longer fade out.

## Filmed editions

[Rain on the Window and Water at Dusk](filmed/README.md) use camera footage instead of illustrations, with the same original hour-long soundscapes. Their 60 fps delivery is interpolated from footage shot at 23.976 and 29.970 fps. The footage is credited and separately licensed; it is not bundled as reusable stock. See [filmed video metadata](filmed/YOUTUBE.md) and the [release archive](https://github.com/tt88dn/sleep/releases).

## Tent Rain

[Rain on tent canvas](tent/README.md) pairs real footage of a misty valley from under a tent with a new hour of soft, irregular rain on fabric. It is distinct from the earlier rain-on-glass mix and uses its own [listener research](research/tent-rain-listener-notes-2026-12-17.md).

## Research and listener discussions

[Research notes](audio/RESEARCH.md) distinguish the evidence for self-reported sleep quality with music from weaker evidence for continuous noise. [Public listener discussions](research/listener-discussion-2026-12-17.md) suggest checking for abrupt sounds, audible repetition and bright screens. They are a small self-selected sample, not a clinical finding or a survey. Neither source establishes that these specific mixes improve sleep.

Playback at a comfortable low level is a preference. Stop or try a different sound if it is distracting. The video itself contains no ads or spoken promos; the file does not control platform ads.

## Rebuild and check

[Audio sources and sound checks](audio/README.md) · [Visual sources and frame checks](visual/README.md) · [Packaging and release checks](PACKAGING.md) · [YouTube titles and descriptions](YOUTUBE.md) · [v1.0.0 verification](evidence/v1.0.0/README.md).

Use Python 3.12 and FFmpeg with libx264 and AAC. In a fresh checkout, install the dependencies and render both masters:

```sh
python3 -m pip install -r visual/requirements.txt -r audio/requirements.txt
bash scripts/render.sh
(cd dist && sha256sum -c SHA256SUMS)
```

The visuals use a designed low-motion cycle; the audio was synthesized as a whole hour, not looped from a short recording. See the technical notes for what was checked by decoding and what was reviewed in excerpts. Different toolchain builds may produce different bytes; use the checksum listed with the corresponding release.

## The Distant Fan

[The Distant Fan](fan/README.md) pairs an actual filmed wooden fan with a new, continuously synthesized hour of steady airflow and low motor texture. The picture repeats an eight-second edited cycle; the audio does not loop. The 60 fps export is interpolated from the supplied 29.97 fps footage. See the [sound and evidence notes](fan/SOUND-NOTES.md), the [technical review](fan/TECHNICAL-REVIEW.md), and the [proposed YouTube metadata](fan/YOUTUBE.md).
