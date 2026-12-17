#!/usr/bin/env python3
"""Run two-minute control renders and inject known defects. No inputs required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parent


def assess(path, bad=None):
    cmd = [sys.executable, '-B', str(BASE / 'verify.py'), str(path), '--seconds', '120']
    if path.suffix == '.m4a':
        cmd.append('--aac')
    run = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    result = json.loads(run.stdout)
    failures = [k for k, ok in result['checks'].items() if not ok]
    if run.returncode != int(bool(bad)) or (bad and bad not in failures) or (not bad and failures):
        raise RuntimeError(f'{path.name}: incorrect decision, failed checks: {failures}')
    return {'file': path.name, 'expected_failure': bad, 'actual_failures': failures}


def exercise(folder):
    out = []
    for scene in ('rain', 'music'):
        original = folder / f'{scene}.flac'
        subprocess.run([sys.executable, '-B', str(BASE / 'render.py'), scene, '--seconds', '120',
                        '--out', str(original)], stdout=subprocess.DEVNULL, check=True)
        out.append(assess(original))
        compressed = original.with_suffix('.m4a')
        ff = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(original)]
        subprocess.run(ff + ['-c:a', 'aac', '-b:a', '256k', str(compressed)], check=True)
        out.append(assess(compressed))
        if scene != 'rain':
            continue
        faults = {
            'dropout': ("volume='if(between(t,50,50.5),0,1)':eval=frame", 'no_dead_100ms_in_body'),
            'excess-gain': ('volume=6dB', 'integrated_minus24_to_minus22_lufs'),
            'duplicate-second': ('aloop=loop=1:size=48000:start=1440000,'
                                 'atrim=end_sample=5760000,asetpts=N/SR/TB',
                                 'no_identical_aligned_seconds')
        }
        for name, (effect, expected) in faults.items():
            copy = folder / f'{name}.flac'
            subprocess.run(ff + ['-af', effect, '-c:a', 'flac', '-sample_fmt', 's32',
                                 '-bits_per_raw_sample', '24', str(copy)], check=True)
            out.append(assess(copy, expected))
    return out


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        print(json.dumps({'fixture_seconds': 120, 'results': exercise(Path(tmp))}, indent=2))
