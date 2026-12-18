"""Render or validate this edition from a clean kit root. Never fetch files or publish."""
import argparse, hashlib, os, pathlib, subprocess, sys
from pathlib import Path
from inspect_media import media,identity,BASE
def run(script,*args):
    print('Running',script,*args,flush=True)
    subprocess.run([sys.executable,'-B',script,*args],check=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['render','verify','all'])
    args=p.parse_args()
    if not __debug__:raise SystemExit('Checks need standard Python. Disable -O.')
    os.environ['OPENBLAS_NUM_THREADS']='1'
    if not Path('visual/30243431.mp4').exists():raise SystemExit('Place the licensed 3840 x 2160 source at visual/30243431.mp4.')
    run('delivery/provenance.py')
    if args.stage in ('render','all'):
        for target in [media(True),media(False),Path('visual/start.yuv'),Path('visual/proxy.y'),Path('visual/turn.mp4'),Path('audio/preview.m4a'),Path('audio/master.m4a')]:
            if target.exists(): raise FileExistsError('Render in a clean kit root. Already present: '+str(target))
        run('visual/register.py')
        run('visual/work.py')
        for short in (True,False):
            run('audio/air.py','audio/preview.m4a' if short else 'audio/master.m4a','--seconds','24' if short else '3600')
            run('delivery/assemble.py',*(['--preview'] if short else []))
    if args.stage in ('verify','all'):
        if not Path('visual/steady.npy').exists():run('visual/register.py')
        for brief in (True,False):
            for script in ['inspect_media','extract_audio','inspect_audio','align_audio']:
                run('delivery/'+script+'.py',*(['--preview'] if brief else []))
        run('delivery/inspect_picture.py')
        run('delivery/gray_check.py')
        run('delivery/review_cut.py')
    for brief in (True,False):print(identity(media(brief)),flush=True)
if __name__=='__main__':main()

