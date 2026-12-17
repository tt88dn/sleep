#!/usr/bin/env python3
"""Decode every audio sample and fail closed on deviations from the mix brief."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

RATE = 48_000
FADE_IN, FADE_OUT = 12, 30


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-12))


def envelope(x):
    return dict(min=np.min(x), p05=np.percentile(x, 5), median=np.median(x),
                p95=np.percentile(x, 95), max=np.max(x),
                max_step=np.max(np.abs(np.diff(x))))


def tidy(x):
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items()}
    if isinstance(x, (np.floating, float)):
        return round(float(x), 4)
    if isinstance(x, np.integer):
        return int(x)
    return x


def verify(path, seconds, aac):
    info = json.loads(subprocess.check_output([
        'ffprobe', '-loglevel', 'error', '-select_streams', 'a', '-show_streams',
        '-of', 'json', str(path)]))['streams']
    if len(info) != 1:
        raise ValueError("Expected exactly one audio stream")
    stream = info[0]
    if (stream['codec_name'] != ('aac' if aac else 'flac') or
            int(stream['sample_rate']) != RATE or stream['channels'] != 2 or
            (not aac and int(stream.get('bits_per_raw_sample', 0)) != 24)):
        raise ValueError("Wrong codec, channel count, sample rate or FLAC bit depth")
    env, seen = [], set()
    frames = repeats = 0
    channel_sum = np.zeros(2)
    squares = np.zeros(2)
    prev = np.zeros(2)
    cross = peak = jump = 0.0
    with tempfile.TemporaryFile(dir=path.parent) as log:
        cmd = ['ffmpeg', '-xerror', '-nostdin', '-hide_banner', '-nostats', '-threads', '1',
               '-i', str(path), '-map', '0:a:0', '-vn', '-sn', '-dn', '-filter_threads', '1',
               '-af', 'ebur128=peak=true:framelog=verbose', '-c:a', 'pcm_f32le', '-f', 'f32le', '-']
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log) as proc:
            while raw := proc.stdout.read(RATE * 8):
                if len(raw) != RATE * 8:
                    raise ValueError("Non-integral decoded second")
                digest = hashlib.blake2s(raw, digest_size=16).digest()
                if digest in seen:
                    repeats += 1
                seen.add(digest)
                x = np.frombuffer(raw, dtype='<f4').reshape(RATE, 2).astype(np.float64)
                if not np.isfinite(x).all():
                    raise ValueError("Invalid sample")
                frames += RATE
                channel_sum += x.sum(axis=0)
                squares += (x*x).sum(axis=0)
                cross += np.sum(x[:, 0] * x[:, 1])
                peak = max(peak, np.abs(x).max())
                jump = max(jump, np.max(np.abs(x[0]-prev)), np.max(np.abs(np.diff(x, axis=0))))
                prev = x[-1]
                env.append((x.reshape(10, -1)**2).mean(axis=1))
        if proc.returncode:
            raise RuntimeError("Audio decoder or R128 analyser failed")
        log.seek(0)
        text = log.read().decode('utf8', 'replace').rsplit('Summary:', 1)[-1]
    if frames != seconds * RATE:
        raise ValueError(f"Expected {seconds * RATE} frames, found {frames}")
    integrated = float(re.search(r'I:\s+([-+.\d]+) LUFS', text)[1])
    lra = float(re.search(r'LRA:\s+([-+.\d]+) LU', text)[1])
    tp = float(re.search(r'Peak:\s+([-+.\d]+) dBFS', text)[1])
    p = np.array(env)
    full = db(np.sqrt(p.mean(axis=1)))
    short = db(np.sqrt(p.ravel()))
    core = full[FADE_IN:-FADE_OUT]
    short_core = short[FADE_IN*10:-FADE_OUT*10]
    lr = db(np.sqrt(squares / frames))
    dc = channel_sum / frames
    corr = (cross / frames - np.prod(dc)) / np.sqrt(np.prod(squares / frames - dc**2))
    s1, s100 = envelope(core), envelope(short_core)
    marks = sorted({0, 3, 6, 12, 20, seconds//2, seconds-31, seconds-15, seconds-3, seconds-1})
    checks = {
        'length': frames == RATE * seconds,
        'integrated_minus24_to_minus22_lufs': -24 <= integrated <= -22,
        'true_peak_below_minus5_dbtp': tp < -5,
        'no_identical_aligned_seconds': repeats == 0,
        'quiet_first_and_last_100ms': max(short[0], short[-1]) < -60,
        'no_dead_100ms_in_body': s100['min'] > -45,
        'no_100ms_step_over_6db_in_body': s100['max_step'] <= 6,
        'no_1s_step_over_3db_in_body': s1['max_step'] <= 3,
        'body_1s_p95_minus_p05_at_most_4db': s1['p95']-s1['p05'] <= 4,
        'channel_difference_below_1db': abs(lr[0]-lr[1]) < 1,
        'neither_dual_mono_nor_antiphase': 0 < corr < .999,
        'dc_below_0.001': abs(dc).max() < .001,
        'sample_step_below_minus12_dbfs': db(jump) < -12,
    }
    return tidy({
        'source': path.name, 'codec': stream['codec_name'], 'channels': 2,
        'sample_rate_hz': RATE, 'samples_per_channel': frames,
        'seconds': frames / RATE, 'integrated_lufs': integrated, 'lra_lu': lra,
        'true_peak_dbtp': tp, 'sample_peak_dbfs': db(peak), 'max_sample_step_dbfs': db(jump),
        'correlation_lr': corr, 'left_minus_right_db': lr[0]-lr[1],
        'max_absolute_dc': abs(dc).max(), 'identical_aligned_seconds': repeats,
        'first_100ms_rms_dbfs': short[0], 'last_100ms_rms_dbfs': short[-1],
        'body_excludes_leading_and_trailing_seconds': [FADE_IN, FADE_OUT],
        'body_100ms_rms_dbfs': s100, 'body_1s_rms_dbfs': s1,
        'one_second_rms_dbfs_at_s': {str(k): full[k] for k in marks},
        'checks': {k: bool(v) for k, v in checks.items()}, 'passed': bool(all(checks.values()))
    })


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('path', type=Path)
    cli.add_argument('--seconds', default=3600, type=int)
    cli.add_argument('--aac', action='store_true', help='Check muxed AAC instead of the 24-bit FLAC.')
    args = cli.parse_args()
    if not 60 <= args.seconds <= 3600:
        cli.error("Expected 60 to 3600 whole seconds")
    report = verify(args.path, args.seconds, args.aac)
    print(json.dumps(report, indent=2, allow_nan=False))
    sys.exit(0 if report['passed'] else 1)
