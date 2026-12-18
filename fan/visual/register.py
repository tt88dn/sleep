"""Measure source blade passage length and remove slow handheld camera drift."""
import json, sys, subprocess, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent/'vendor'))
import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize_scalar
cv.setNumThreads(3)
SRC=Path('visual/30243431.mp4')
SRC_HASH='e321f73f336f2f7c4e9c7b1d470562e167078d32b3ad55cbf4ce349f80df76c9'
P=Path('visual/proxy.y')
START=Path('visual/start.yuv')
W,H=2240,1260
def validate():
    with SRC.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==SRC_HASH, 'Wrong source file'
    if not P.exists():
        subprocess.run(['ffmpeg','-v','error','-xerror','-threads','6','-i',str(SRC),'-filter_threads','2','-vf',
        'scale=640:360:flags=area:out_range=tv,format=yuv420p,extractplanes=y','-fps_mode','passthrough','-f','rawvideo',str(P)],check=True)
    if not START.exists():
        subprocess.run(['ffmpeg','-v','error','-i',str(SRC),'-filter_threads','2','-vf',
        'scale=2240:1260:flags=lanczos:in_range=tv:out_range=tv,format=yuv420p','-frames:v','244','-f','rawvideo',str(START)],check=True)
    assert P.stat().st_size==1186*640*360
    assert START.stat().st_size==244*W*H*3//2

def measure():
    validate()
    a=np.memmap(P,'u1',mode='r').reshape(-1,360,640)
    def bg(i):
        return np.rint(np.clip((np.median(a[i-10:i+11],axis=0)-16)*2.4,0,255)).astype('uint8')
    ref=bg(90)
    dis=cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM)
    gw=np.indices(ref.shape,dtype='f')[::-1].transpose(1,2,0)
    t=np.arange(10,211,4)
    fl=[]
    for i in t:
        flow=dis.calc(ref,bg(i),None)
        # Only low spatial frequencies of movement of background estimates affect a frame.
        flow=cv.resize(flow,(80,45),interpolation=cv.INTER_AREA)
        fl.append(cv.GaussianBlur(flow,(0,0),1.35))
    fields=CubicSpline(t,gaussian_filter1d(np.array(fl),1.45,axis=0))(np.arange(211)).astype('f')
    np.save('visual/camera.npy',fields)
    def apply(i):
        field=cv.resize(fields[i],(640,360),interpolation=cv.INTER_CUBIC)
        return cv.remap(a[i],gw+field,None,cv.INTER_CUBIC)[24:324,65:601]
    z=np.array([apply(i) for i in range(len(fields))]).astype('f')
    np.save('visual/steady.npy',z.astype('uint8'))
    # Fit passage length from the squared errors of fractional temporal offsets.
    def compare(start,stop,whole):
        def loss(t):
            j=int(t)
            q=z[start:stop]-(z[start+j:stop+j]*(1-t+j)+z[start+j+1:stop+j+1]*(t-j))
            return float(np.mean(q*q))
        out=minimize_scalar(loss,method='bounded',bounds=(whole-.91,whole+.91),options={'xatol':0.0003})
        return (round(out.x,5),round(out.fun**.5,4))
    stats=[]
    for n in [1,2,3,4,5,6,7,8]:
        lag=round(21.43*n)
        end=len(z)-lag-4
        fit=compare(12,end,lag)
        stats.append({'passages':n,'sample_start':12,'sample_end_exclusive':end,'lag':fit[0],'rmse':fit[1]})
        print('passages',n,fit,'per',round(fit[0]/n,4),[compare(i,i+10,lag) for i in range(12,end-10,18)],flush=True)
    Path('visual/phase.json').write_text(json.dumps(stats,indent=2)+'\n')

if __name__=='__main__':measure()

