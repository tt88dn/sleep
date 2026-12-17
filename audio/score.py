"""A through-rendered, quiet instrumental for felt keys and four bowed voices."""
from functools import lru_cache
import math
import sys

import numpy as np
from scipy import signal

# The voices have no energy near 8 kHz. Synthesize on this grid, then use a
# polyphase reconstruction filter to reach the 48 kHz stereo master.
FS = 16_000
TWOPI = np.pi * 2
TABLE = 65536

# (Four-note string voicing, keyboard pitches in register order). Middle C=60.
HARMONY = {
    'D': ((38, 50, 57, 66), (50, 54, 57, 62, 64, 66, 69, 74)),  # D add9
    'P': ((38, 50, 59, 64), (50, 57, 59, 62, 64, 66, 69, 71)),  # D 6/9
    'F': ((42, 50, 57, 64), (50, 54, 57, 62, 64, 66, 69, 74)),  # D/F#
    'G': ((43, 50, 59, 62), (50, 55, 59, 62, 64, 67, 69, 71)),  # G 6
    'C': ((43, 50, 57, 64), (50, 55, 57, 59, 62, 64, 67, 69)),  # G 6/9
    'B': ((35, 47, 57, 62), (47, 54, 57, 59, 62, 66, 69, 71)),  # B minor 7
    'E': ((40, 47, 55, 62), (47, 52, 55, 59, 62, 64, 67, 71)),  # E minor 7
    'A': ((45, 52, 57, 64), (52, 57, 59, 62, 64, 69, 71, 74)),  # A sus4
    'S': ((40, 47, 57, 64), (47, 52, 57, 59, 62, 64, 69, 71)),  # E minor 11
    'T': ((38, 50, 57, 62), (50, 54, 57, 62, 66, 69, 74, 76)),  # D
}
# The longer form moves from brighter suspended colors toward open fifths.
ROUTES = (
    'DFGCPBEA', 'PAGFESGT', 'TBGCPSEA', 'DAGFBECA', 'PEGSBFGA',
    'TCSAPGFT', 'DBGSPECT', 'PGCBETSA', 'DFGABCGT', 'TPGSABCT',
)
# Each gesture: (fraction of phrase, pitch index, relative weight).
# A rolled second note or quiet echo is written here, never an audio delay.
CELLS = (
    ((.02, 1, .71), (.11, 3, .83), (.37, 6, .82), (.65, 5, .68)),
    ((.03, 3, .72), (.29, 5, .9), (.53, 4, .71), (.68, 2, .60)),
    ((.06, 0, .69), (.09, 2, .66), (.37, 4, .92), (.71, 3, .69)),
    ((.16, 6, .79), (.42, 5, .78), (.79, 3, .65)),
    ((.04, 1, .65), (.23, 3, .85), (.56, 5, .80), (.59, 7, .41)),
    ((.09, 2, .76), (.37, 5, .73), (.61, 4, .61), (.8, 2, .49)),
    ((.04, 3, .72), (.08, 5, .66), (.47, 4, .65)),
    ((.13, 4, .82), (.45, 2, .62), (.69, 3, .58)),
    ((.14, 1, .64), (.51, 4, .84)),
    ((.05, 2, .70), (.37, 5, .68), (.78, 3, .61)),
    ((.11, 3, .70), (.41, 6, .60)),
    ((.07, 0, .65), (.25, 3, .74), (.65, 2, .63)),
)


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def arrange(rng, seconds):
    """Phrase lengths, voice leading and piano gestures derive from one score."""
    clock, previous_path, previous_cell = 0., None, None
    score, piano = [], []
    while clock < seconds:
        elapsed = clock / seconds
        path = (ROUTES[0] if not score else
                rng.choice([p for p in ROUTES if p != previous_path]))
        previous_path = path
        pulse = rng.uniform(50, 56) - 3 * elapsed
        for i, symbol in enumerate(path):
            beats = int(rng.choice([8, 10, 12], p=[.35, .25, .40]))
            length = (beats * 60 / pulse) * rng.uniform(.96, 1.04)
            if seconds - (clock + length) < 7:
                length = seconds - clock
            if clock + length == seconds:
                symbol = 'T'
            elif seconds - clock < 28:
                symbol = 'P'
            t0 = int(round(clock * FS))
            t1 = min(int(round((clock + length) * FS)), seconds * FS)
            pad, pool = HARMONY[symbol]
            score.append((t0, t1, pad))
            indices = range(0 if elapsed < .68 else 5, len(CELLS))
            cell = rng.choice([k for k in indices if k != previous_cell])
            previous_cell = cell
            if elapsed < .42 and i == 0:
                cell = 0
            for phase, pitch, power in CELLS[cell]:
                pos = clock + phase * length + rng.uniform(-.069, .069)
                if pos < seconds - 11:
                    level = power * rng.uniform(.93, 1.04) * (1 - .14 * elapsed)
                    piano.append((round(pos * FS), pool[pitch], level, int(rng.integers(3))))
            clock += length
            if t1 >= seconds * FS:
                return score, piano
    return score, piano


def wave_bank(rng):
    """Soft bow pressure, more bridge color on the two lower parts."""
    bank = {}
    t = np.arange(TABLE) * (TWOPI / TABLE)
    for voice in range(4):
        for player in range(3):
            phase = rng.uniform(0, TWOPI, 14)
            amps = np.array([1., .31, .147, .096, .057, .044, .028, .019,
                             .022, .016, .011, .008, .005, .003])
            amps *= rng.uniform(.83, 1.17, len(amps))
            if voice == 0:
                amps[0] *= .93
            else:
                amps *= np.exp(-np.arange(len(amps)) * .068 * voice)
            if player != 1:
                amps[:3] *= [.15, .39, .73]
            x = sum(a * np.sin(t * (i+1) + p) for i, (a, p) in enumerate(zip(amps, phase)))
            bank[voice, player] = (x / np.std(x)).astype(np.float32)
    return bank


def shape(rng, count, span):
    interval = int(span * FS)
    knots = np.arange(0, count + interval, interval)
    return np.interp(np.arange(count), knots, rng.uniform(-1, 1, len(knots)))


def strings(rng, output, score):
    bank = wave_bank(rng)
    count = 0
    for voice, (gain, center) in enumerate(zip((.405, .392, .34, .261), (.03, -.16, .18, -.08))):
        # Hold common pitches through a chord change. Only changed tones crossfade.
        notes = []
        for left, right, chord in score:
            if notes and notes[-1][2] == chord[voice]:
                notes[-1][1] = right
            else:
                notes.append([left, right, chord[voice]])
        count += len(notes)
        edges = [(0, 0)] + [(start + round(rng.uniform(-.46, .46)*FS),
                           round(rng.uniform(1.35, 2.28)*FS)) for start, _, _ in notes[1:]]
        edges.append((len(output), 0))
        for i, (_, _, key) in enumerate(notes):
            left, attack = edges[i]
            right, release = edges[i+1]
            start, end = left - attack, right + release
            count_samples = end - start
            comp = np.zeros((count_samples, 2), dtype=np.float32)
            for player, tuning in enumerate([-5.76, 0., 5.76]):
                # Small independent drift on each desk. No channel-specific test tones.
                cents = tuning + 1.24 * shape(rng, count_samples, rng.uniform(.26, .51))
                step = (hz(key) / FS) * (1 + math.log(2) * cents / 1200)
                pos = np.cumsum(step)
                pos += rng.random()
                wave = bank[voice, player][(pos * TABLE).astype(np.int64) & (TABLE - 1)]
                wave *= (1 + .075 * shape(rng, count_samples, 1.37))
                wave *= (1 if player == 1 else .173)
                pan = center + (player-1) * .48
                comp[:, 0] += wave * math.sqrt(1 - pan)
                comp[:, 1] += wave * math.sqrt(1 + pan)
            # Let each desk breathe but balance very different durations and pitches.
            comp *= gain / np.sqrt(np.mean(comp**2))
            if attack:
                comp[:2*attack] *= np.sin(np.arange(2*attack) * np.pi/(4*attack))[:, None]
            if release:
                comp[-2*release:] *= np.cos(np.arange(2*release) * np.pi/(4*release))[:, None]
            output[start:end] += comp
        print(f'music: bowed part {voice+1}/4', file=sys.stderr, flush=True)
    return count


@lru_cache(maxsize=None)
def key_sample(key, variant, seed):
    """A virtual felt hammer; wound partials decay faster at high frequency."""
    rng = np.random.default_rng([seed, key, variant])
    f = hz(key)
    t = np.arange(FS * 11) / FS
    x = np.zeros_like(t)
    color = rng.uniform(.87, 1.12)
    decay = 2.36 * (290 / f) ** .24
    attack = rng.uniform(.0032, .0063)
    amplitude = [1., .59, .30, .165, .176, .087, .078, .039, .046, .031, .021, .015, .012]
    for i, amp in enumerate(amplitude, start=1):
        stretched = f * i * math.sqrt(1 + .00011 * (i*i-1))
        if stretched > 6050:
            continue
        envelope = np.exp(-t * (1 + .79*(i-1)) / decay)
        envelope *= (1 - np.exp(-t / attack)) ** 2
        phase = rng.uniform(0, TWOPI)
        primary = np.sin(TWOPI * stretched * t + phase)
        secondary = np.sin(TWOPI * stretched * (1 + rng.uniform(.00021, .00064)) * t + phase)
        tertiary = np.sin(TWOPI * stretched * (1 - rng.uniform(.00046, .00118)) * t + phase)
        x += amp * color**math.log2(i) * (primary + .51 * secondary + .32 * tertiary) * envelope
    # Breath from the felt contact: non-periodic, dark and far below the note.
    b, a = signal.butter(2, [200, 2300], fs=FS, btype='bandpass')
    rustle = signal.lfilter(b, a, rng.standard_normal(len(t)))
    x += .147 * rustle * (1 - np.exp(-t/.006)) * np.exp(-t/.035)
    x *= np.clip((t[-1]-t) / .6, 0, 1)
    x /= np.sqrt(np.mean(x[:FS//3] ** 2))
    return x.astype('f')


def keyboard(output, piano, seed):
    for start, pitch, strength, variant in piano:
        k = key_sample(pitch, variant, seed)
        segment = output[start:start+len(k)]
        pan = np.clip((pitch - 61) / 36, -.34, .34)
        gain = strength * .573 * min(1., (350 / hz(pitch))**.38)
        segment[:, 0] += k[:len(segment)] * (gain * math.sqrt(1 - pan))
        segment[:, 1] += k[:len(segment)] * (gain * math.sqrt(1 + pan))


def space(rng, output):
    """Continuous stereo room tails. No circular convolution or copied bars."""
    t = np.arange(FS * 4) / FS
    for ch in (0, 1):
        b, a = signal.butter(2, [100, 2600], fs=FS, btype='bandpass')
        scatter = signal.lfilter(b, a, rng.standard_normal(len(t)))
        impulse = scatter * np.exp(-t / .85) * np.clip((t-.023)/.04, 0, 1)
        impulse /= np.linalg.norm(impulse)
        for tap in (.028, .037, .053, .086):
            impulse[round((tap + rng.uniform(-.002, .002))*FS)] += rng.uniform(.045, .082)
        wet = signal.oaconvolve(output[:, ch], impulse.astype('f'))[:len(output)]
        wet *= np.std(output[:, ch]) / np.std(wet)
        output[:, ch] += .27 * wet


def music(raw, seconds, rate, seed, fades):
    rng = np.random.default_rng(seed)
    score, piano = arrange(rng, seconds)
    output = np.zeros((seconds * FS, 2), dtype=np.float32)
    held = strings(rng, output, score)
    # Write only the bowed layer's expression curve into the performance.
    # Wide, overlapping gestures should not coincide as one pronounced swell.
    # This curve never acts on the transients, reverb or master signal.
    half = FS // 2
    energy = (output.reshape(-1, 2 * half) ** 2).mean(axis=1)
    smoothed = np.convolve(np.pad(energy, 2, mode='edge'), [.03,.20,.54,.20,.03], 'valid')
    velocity = np.clip((np.median(smoothed)/smoothed)**.36, .79, 1.25)
    for j in range(0, len(output), 20*FS):
        part = output[j:j+20*FS]
        part *= np.interp(np.arange(j, j+len(part)), (np.arange(len(velocity))+.5)*half,
                          velocity)[:,None]
    keyboard(output, piano, seed)
    space(rng, output)
    # The halo is longer than either side of the interpolation filter.
    # Exact integer-factor boundaries give a gapless, constant-rate 48 kHz file.
    factor = rate // FS
    if factor * FS != rate:
        raise ValueError("Output rate must be an integer multiple of the instrument rate")
    with raw.open('wb') as f:
        for start in range(0, len(output), FS * 12):
            end = min(start + FS * 12, len(output))
            lo, hi = max(0, start - 40), min(len(output), end+40)
            x = signal.resample_poly(output[lo:hi], factor, 1, axis=0, window=('kaiser', 8.3))
            x = x[(start-lo)*factor:(end-lo)*factor]
            f.write(fades(x, start*factor, seconds).astype('<f4').tobytes())
    return {'chord_phrases': len(score), 'bowed_gestures': held, 'felt_notes': len(piano)}
