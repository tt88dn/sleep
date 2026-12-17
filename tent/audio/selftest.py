#!/usr/bin/env python3
"""Render a short control and check three corrupted copies and AAC-LC."""
import json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DURATION=120

def test(path,key=None):
    run=subprocess.run([sys.executable,'-B',str(ROOT/'verify.py'),str(path),'--seconds',str(DURATION)]
                      +(['--aac'] if path.suffix=='.m4a' else []),
                      stdout=subprocess.PIPE,text=True)
    r=json.loads(run.stdout)
    fail=[x for x,ok in r['checks'].items() if not ok]
    if run.returncode!=int(bool(key)) or (key and key not in fail) or (not key and fail):
        raise RuntimeError((path.name,key,fail))
    return {'case':path.name,'expected_failure':key,'actual_failures':fail}

with tempfile.TemporaryDirectory(dir=ROOT) as d:
    d=Path(d)
    src=d/'short.flac'
    subprocess.run([sys.executable,'-B',str(ROOT/'render_tent.py'),
                    '--seconds',str(DURATION),'--out',str(src)],
                   check=True,stdout=subprocess.DEVNULL)
    results=[test(src)]
    ff=['ffmpeg','-nostdin','-v','error','-i',str(src)]
    aac=d/'short.m4a'
    subprocess.run(ff+['-c:a','aac','-b:a','256k',str(aac)],check=True)
    results.append(test(aac))
    flaws={
        'dropout':("volume='if(between(t,50,50.5),0,1)':eval=frame",'no_dead_100ms_in_body'),
        'loud':('volume=6dB','integrated_minus24_to_minus22_lufs'),
        'repeat':('aloop=loop=1:size=48000:start=1440000,atrim=end_sample=5760000,asetpts=N/SR/TB',
                  'no_identical_aligned_seconds'),
    }
    for kind,(fx,key) in flaws.items():
        bad=d/(kind+'.flac')
        subprocess.run(ff+['-af',fx,'-c:a','flac','-sample_fmt','s32','-bits_per_raw_sample','24',str(bad)],
                       check=True)
        results.append(test(bad,key))
print(json.dumps({'fixture_seconds':DURATION,'results':results},indent=2))
