# Picture edit QC: filmed editions

All figures below came from decoded frames and the compressed presentation timeline, not from encoder settings alone. The complete real-time hour was not watched; every actual decoded frame in each distinct picture cycle and each kind of join was measured. Identical compressed steady cycles were audited byte-for-byte.

## Delivery master results

| Shot | Source | Verified frames per hour | Brightness ceiling measured (Y′, 0–255) | Largest join (96×54 averaged ΔY′) | Internal max (96×54 averaged ΔY′) | 5th percentile luma SSIM vs. lossless edit |
|---|---|---:|---:|---:|---:|---:|
| Rain | Phil Desforges, original 4K at 24000/1001 fps | 216,000 | 25.955 | 0.3523 | 0.4015 | 0.98306 |
| Lake | Tom Fisk, original 4K at 30000/1001 fps | 216,000 | 26.301 | 0.3158 | 0.3163 | 0.98224 |

The unchanged field-wide jump budget was 0.43 TV-range luma codes at the structural scale; the maximum permitted mean image brightness was 32/255. Texture and local large jumps were separately tested at 384×216. The captures are time-interpolated to exact 60 fps, not native 60 fps.

## Real regressions found during the work

1. The first rain cut had a short change in source exposure. It peaked at 35.74/255 and was rejected. Exposure was stabilized; the brief remaining localized diffuse flare was repaired while retaining the moving, in-focus raindrops.
2. The first twilight edit used frequent IDRs. Keyframe refresh caused transient compression texture changes up to ~0.96 luma codes on the 384×216 analysis grid. A closed single-GOP cycle and less aggressive compression removed those periodic spikes.
3. Black-to-dark fade-in was rejected: on both sources an actual decoded early frame moved the entire dark field by one Y′ code at once, even with 16-bit fade and dither. The delivered editions open on already-dim filmed pictures instead. The dithered 12 s fade-out passed.

Footage attribution and redistribution constraints are in the picture README. The verification scope includes the private video stems before soundtrack muxing; it does not assert audience reaction, exact device luminance, or downstream YouTube encoding.
