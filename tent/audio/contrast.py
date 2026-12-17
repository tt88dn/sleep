#!/usr/bin/env python3
"""Compare bandwidth and color, not claimed physical material or sleep response."""
import argparse,json,subprocess
import numpy as np
from scipy import signal

FS=48000

def summarize(path,args):
    pieces=[]
    for t in args.offsets:
        data=subprocess.check_output(['ffmpeg','-nostdin','-loglevel','error','-ss',str(t),'-i',path,
                                     '-vn','-t',str(args.seconds),'-ac','2','-ar',str(FS),
                                     '-c:a','pcm_f32le','-f','f32le','-'])
        x=np.frombuffer(data,'<f4').reshape(-1,2)
        if len(x)!=FS*args.seconds:raise ValueError('Segment extends beyond file')
        f,p=signal.welch(x,axis=0,fs=FS,nperseg=8192,noverlap=4096)
        pieces.append(p.mean(axis=1))
    p=np.mean(pieces,axis=0)
    bands=[(0,63),(63,250),(250,750),(750,1500),(1500,2500),(2500,5000),(5000,12000),(12000,24000)]
    b={f'{lo}-{hi}':round(100*float(p[(f>=lo)&(f<hi)].sum()/p.sum()),3) for lo,hi in bands}
    bw={f'above_{fc}_percent':round(100*float(p[f>=fc].sum()/p.sum()),4) for fc in (1500,2000,3000,5000)}
    return {'power_by_band_percent':b,'centroid_hz':round(float((p@f)/p.sum()),1),**bw}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tent')
    p.add_argument('window')
    p.add_argument('--offsets',type=int,nargs='+',default=[25,601,1100,1785,2421,3512])
    p.add_argument('--seconds',type=int,default=10)
    a=p.parse_args()
    print(json.dumps({'segment_starts_seconds':a.offsets,'seconds_per_segment':a.seconds,
                      'tent_canvas':summarize(a.tent,a),'earlier_window_rain':summarize(a.window,a)},indent=2))
