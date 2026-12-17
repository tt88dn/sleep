#!/usr/bin/env python3
"""Make original stereo soundscapes. No input recordings, MIDI or sound fonts."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
from scipy import signal

RATE = 48_000
SEEDS = {"rain": 204619, "music": 507311}
FADE_IN, FADE_OUT = 12, 30
TARGET = -23.0


def dbfs(x):
    return 20 * math.log10(max(float(x), 1e-13))


def rms(x):
    return np.sqrt(np.mean(np.square(x, dtype=np.float64)))


def fades(x, start, seconds):
    # Complementary half-cosines, exact first/last zero, no gain steps at joins.
    for y, offset, length in [(x, start, FADE_IN * RATE),
                              (x[::-1], RATE * seconds - start - len(x), FADE_OUT * RATE)]:
        n = min(length - offset, len(x))
        if n > 0:
            w = .5 - .5 * np.cos(np.pi * np.arange(offset, offset + n) / length)
            y[:n] *= w[:, None]
    return x


def weather(rng, seconds, spacing):
    # The rate of change is random too; no common LFO or repeating bar.
    times = np.cumsum(rng.uniform(.63, 1.37, 3 + int(seconds / (.6 * spacing))) * spacing)
    times -= times[0]
    values = rng.uniform(-1., 1., len(times))
    t = np.arange(0, seconds + 1, .05)
    i = np.searchsorted(times, t, side='right') - 1
    u = (t - times[i]) / (times[i+1] - times[i])
    return values[i] + u*u*(3-2*u) * (values[i+1] - values[i])


class Bed:
    """Continuous filtered diffuse noise, retaining state across write blocks."""
    def __init__(self, rng, filt, side):
        self.sos = np.concatenate([signal.butter(order, hz, kind, fs=RATE, output='sos')
                                    for kind, order, hz in filt])
        self.state = np.zeros((len(self.sos), 2, 2))
        self.rng, self.side = rng, side
        self.gain = 1.0
        self.gain = 1 / rms(self.make(RATE * 2))

    def make(self, samples):
        y, self.state = signal.sosfilt(self.sos, self.rng.standard_normal((samples, 2)),
                                       axis=0, zi=self.state)
        y[:, 1] *= self.side
        return np.stack([y[:, 0] + y[:, 1], y[:, 0] - y[:, 1]], axis=-1) * self.gain


class Patter:
    """Spatial grains with damped surface and spray components; never a pitched ping."""
    def __init__(self, rng, density, hz, tail_ms, rim, count=384):
        self.rng, self.density = rng, density
        self.bank = []
        for _ in range(count):
            f = math.exp(rng.uniform(*np.log(hz)))
            tau = rng.uniform(.63, 1.46) * tail_ms * .001
            t = np.arange(math.ceil(tau * 6 * RATE)) / RATE
            env = (1 - np.exp(-t / rng.uniform(.0007, .0029))) ** 2 * np.exp(-t / tau)
            env *= np.clip((t[-1]-t) * 1000., 0., 1.)
            # Surface resonance only lasts a few oscillations; the rest is wet spray.
            b, a = signal.iirpeak(f, rng.uniform(1.4, 3.7), fs=RATE)
            body = signal.lfilter(b, a, rng.standard_normal(len(t)))
            b, a = signal.butter(2, min(f * 2.9, 7000), fs=RATE)
            air = signal.lfilter(b, a, rng.standard_normal(len(t)))
            mono = (body / rms(body) + rim * air / rms(air)) * env
            # Scale for the expected RMS of this cloud, not peak-normalized splats.
            mono *= math.sqrt(RATE / (density * (mono @ mono)))
            pan = rng.uniform(-.95, .95)
            lag = round(pan * 19)
            x = np.zeros((len(t) + abs(lag), 2), dtype=np.float32)
            x[max(0, lag): max(0, lag)+len(t), 0] = math.sqrt(1-pan) * mono
            x[max(0, -lag): max(0, -lag)+len(t), 1] = math.sqrt(1+pan) * mono
            self.bank.append(x)
        self.tail = np.zeros((max(map(len, self.bank)), 2), dtype=np.float32)
        self.events = 0

    def make(self, samples):
        out = np.zeros((samples + len(self.tail), 2), dtype=np.float32)
        out[:len(self.tail)] = self.tail
        n = self.rng.poisson(samples * self.density / RATE)
        self.events += n
        start = self.rng.integers(0, samples, n)
        variants = self.rng.integers(0, len(self.bank), n)
        weights = self.rng.uniform(.44, 1.47, n).astype('f')
        for i, v, weight in zip(start, variants, weights):
            grain = self.bank[v]
            out[i:i+len(grain)] += weight * grain
        self.tail[:] = out[samples:]
        return out[:samples]


def rain(raw, seconds):
    """A protected listening point: rain beyond the window, no thunder or music."""
    rng = np.random.default_rng(SEEDS['rain'])
    mist = Bed(rng, [('highpass', 2, 71), ('lowpass', 1, 280),
                     ('lowpass', 2, 2500)], .47)
    far = Bed(rng, [('highpass', 2, 475), ('lowpass', 1, 2080),
                    ('lowpass', 3, 4500)], .86)
    canopy = Patter(rng, 93, (970, 3610), 14.5, .73)
    pane = Patter(rng, 19, (410, 1590), 18.8, .43)
    roof = Patter(rng, 6, (235, 770), 28.5, .32)
    # Gusts are slow, irregular and shared only partly by the different surfaces.
    air = .072 * weather(rng, seconds, 69) + .039 * weather(rng, seconds, 16)
    wind = weather(rng, seconds, 8.7)
    leaves = weather(rng, seconds, 22)
    # Curves sampled at 20 Hz; interpolate the control signal, never the sound.
    knots = np.arange(len(air)) * (RATE / 20)
    block = 5 * RATE
    with raw.open('wb') as file:
        for s in range(0, seconds * RATE, block):
            n = min(block, seconds * RATE - s)
            def curve(c):
                return np.interp(np.arange(s, s+n), knots, c)[:, None]
            gust = curve(wind)
            x = .71 * mist.make(n)
            x += .295 * far.make(n) * (1 + .07 * gust)
            x += .124 * canopy.make(n) * (1 + .10 * curve(leaves))
            x += .149 * pane.make(n) * (1 - .065 * gust)
            x += .103 * roof.make(n)
            x *= (1 + curve(air))
            file.write(fades(x, s, seconds).astype('<f4').tobytes())
            if s % (RATE * 300) == 0:
                print(f'rain: {s // RATE}/{seconds} s', file=sys.stderr, flush=True)
    return {"grains": {"canopy": canopy.events, "pane": pane.events, "roof": roof.events}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene', choices=SEEDS)
    p.add_argument('--seconds', type=int, default=3600)
    p.add_argument('--out', type=Path, help='new FLAC path; defaults to SCENE.flac')
    a = p.parse_args()
    if not 60 <= a.seconds <= 3600:
        p.error('duration must be 60 to 3600 whole seconds')
    dst = a.out or Path(f'{a.scene}.flac')
    if dst.suffix.lower() != '.flac' or dst.exists():
        p.error(f'expected unused .flac path: {dst}')
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        raw = Path(tmp) / 'performance.f32'
        if a.scene == 'rain':
            stats = rain(raw, a.seconds)
        else:
            from score import music
            stats = music(raw, a.seconds, RATE, SEEDS[a.scene], fades)
        if raw.stat().st_size != a.seconds * RATE * 2 * 4:
            raise RuntimeError("PCM length mismatch")
        ff = ['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-threads', '1',
              '-f', 'f32le', '-ar', str(RATE), '-ac', '2', '-i', str(raw)]
        meter = subprocess.run(ff + ['-af', 'ebur128=framelog=verbose:peak=sample',
                                     '-f', 'null', '-'], check=True,
                               stderr=subprocess.PIPE, text=True).stderr.rsplit('Summary:', 1)[-1]
        measured = float(re.search(r'I:\s+([-+.\d]+) LUFS', meter)[1])
        peak = float(re.search(r'Peak:\s+([-+.\d]+) dBFS', meter)[1])
        gain = TARGET - measured
        if peak + gain >= -3.5:
            raise RuntimeError("Insufficient peak headroom. Revise the source, do not clip.")
        # A single gain for the whole performance. No compression, AGC or normalization over time.
        subprocess.run(ff + ['-loglevel', 'error', '-af', f'volume={gain:.3f}dB:precision=double',
                             '-map_metadata', '-1', '-c:a', 'flac', '-compression_level', '5',
                             '-sample_fmt', 's32', '-bits_per_raw_sample', '24', '-threads', '1',
                             '-n', str(dst)], check=True)
        print(json.dumps({'scene': a.scene, 'seed': SEEDS[a.scene], 'seconds': a.seconds,
                          'gain_db': round(gain, 3), 'frames': RATE * a.seconds, **stats}, indent=2))


if __name__ == '__main__':
    main()
