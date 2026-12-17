#!/usr/bin/env python3
"""Synthesize gentle rain on a canvas shelter, from scratch. No input assets."""
from pathlib import Path
import argparse,json,math,re,subprocess,sys,tempfile
import numpy as np
from scipy import signal

FS, SEED, FADE_IN, FADE_OUT = 48000, 1904721, 12, 30
LENGTH = 3600

def rms(x):
    return np.sqrt(np.mean(x*x,dtype=np.float64))

def window(t):
    return .5-.5*np.cos(np.pi*np.clip(t,0.,1.))

def sos(filters):
    return np.concatenate([signal.butter(n,f,kind,fs=FS,output='sos')
                           for kind,n,f in filters])

class Wash:
    """Local cloth-lead wash, with common and diffuse energy."""
    def __init__(self,rng,filters,side):
        self.rng, self.side = rng, side
        self.h = sos(filters)
        self.z = np.zeros((len(self.h),2,2))
        self.gain = 1.
        self.gain = 1./rms(self.get(FS))
    def get(self,n):
        x,self.z=signal.sosfilt(self.h,self.rng.standard_normal((n,2)),axis=0,zi=self.z)
        x[:,1] *= self.side
        return np.column_stack([x[:,0]+x[:,1],x[:,0]-x[:,1]])*self.gain

class Cloth:
    """Non-periodic shallow drops, mainly resonant bursts at less than 2 kHz."""
    def __init__(self,rng,density,flo,fhi,ms,wet,side):
        self.rng,self.density,self.events=rng,density,0
        self.bank=[]
        for _ in range(288):
            tau = ms*.001*rng.uniform(.74,1.41)
            t = np.arange(int(7*tau*FS))/FS
            a = rng.uniform(.0021,.0070)
            env = (1-np.exp(-t/a))**2*np.exp(-t/tau)*np.clip((t[-1]-t)*1000.,0.,1.)
            # Several lossy, low-Q cloth modes, excited separately by broadband droplets.
            f=np.exp(rng.uniform(np.log(flo),np.log(fhi)))
            surf=np.zeros(len(t))
            for freq,weight in [(f,1.),(1.51*f,.39),(2.11*f,.185)]:
                b,c=signal.iirpeak(freq,rng.uniform(.9,1.9),fs=FS)
                y=signal.lfilter(b,c,rng.normal(size=len(t)))
                surf+=weight*y/rms(y)
            y=signal.sosfilt(sos([('highpass',1,280),('lowpass',2,2120)]),rng.normal(size=len(t)))
            surf=(surf+wet*y/rms(y))*env
            surf*=math.sqrt(FS/(density*np.dot(surf,surf)))
            pan=rng.uniform(-side,side)
            lag=round(pan*29)
            item=np.zeros((len(surf)+abs(lag),2),dtype=np.float32)
            for ch,d in enumerate((max(0,lag),max(0,-lag))):
                item[d:d+len(surf),ch]=surf*math.sqrt(1+pan*(2*ch-1))
            self.bank.append(item)
        self.tail=np.zeros((max(map(len,self.bank)),2),'f')
    def get(self,n,rate):
        y=np.zeros((n+len(self.tail),2),'f')
        y[:len(self.tail)]=self.tail
        k=self.rng.poisson(rate*n*self.density/FS)
        self.events+=k
        offsets=self.rng.integers(n,size=k)
        hits=self.rng.integers(len(self.bank),size=k)
        for s,i,w in zip(offsets,hits,self.rng.uniform(.52,1.34,k)):
            hit=self.bank[int(i)]
            y[s:s+len(hit)]+=w*hit
        self.tail[:]=y[n:]
        return y[:n]

def flow(seconds,rng,natural_spacing):
    ts=np.cumsum(rng.uniform(.7,1.4,int(seconds/(natural_spacing*.67))+8)*natural_spacing)
    ts-=ts[0]
    vals=rng.uniform(-1,1,len(ts))
    t=np.arange(seconds*8+1)/8.
    k=np.searchsorted(ts,t,side='right')-1
    a=(t-ts[k])/(ts[k+1]-ts[k])
    return vals[k]+a*a*(3-2*a)*(vals[k+1]-vals[k])

def generate(dst,seconds,preview):
    rng=np.random.default_rng(SEED)
    against=Wash(rng,[('highpass',2,78),('lowpass',1,260),('lowpass',3,1465)],.43)
    air=Wash(rng,[('highpass',2,345),('lowpass',1,980),('lowpass',3,2690)],.81)
    damp=Cloth(rng,27,113,414,21.9,.235,.63)
    patter=Cloth(rng,14,279,819,18.3,.285,.76)
    rain_a=flow(seconds,rng,12.1)
    rain_b=flow(seconds,rng,63.2)
    seam=flow(seconds,rng,24.3)
    ticks=np.arange(len(seam))*FS/8.
    with dst.open('wb') as file:
        for s in range(0,seconds*FS,FS*5):
            n=min(seconds*FS-s,5*FS)
            x_t=np.arange(s,s+n)
            def c(v):return np.interp(x_t,ticks,v)[:,None]
            x=.64*against.get(n)+.223*air.get(n)*(1+.11*c(seam))
            ix=int((s+n/2)*8/FS)
            x+=.204*damp.get(n,1+.18*rain_b[ix])
            x+=.118*patter.get(n,1+.23*rain_a[ix])
            x*=1+.043*c(rain_a)+.105*c(rain_b)
            if preview:
                y=window(x_t/(FS*1.5))*window((seconds*FS-1-x_t)/(FS*2))
            else:
                y=window(x_t/(FS*FADE_IN))*window((seconds*FS-1-x_t)/(FS*FADE_OUT))
            file.write(np.asarray(y[:,None]*x,dtype='<f4').tobytes())
            if s%(FS*300)==0:
                print('Canvas rain:',s//FS,'/',seconds,'s',file=sys.stderr,flush=True)
    return {'deep_canvas_drops':damp.events,'seam_patter_drops':patter.events}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=Path('tent.flac'))
    p.add_argument('--seconds',type=int,default=LENGTH)
    p.add_argument('--preview',action='store_true',help='Use abbreviated fades for a labeled preview')
    a=p.parse_args()
    if a.out.exists() or a.out.suffix!='.flac' or not (20 if a.preview else 60)<=a.seconds<=LENGTH:
        p.error('Specify a new .flac path, 60–3600 seconds, or --preview (20 seconds minimum)')
    with tempfile.TemporaryDirectory(dir=a.out.parent) as d:
        raw=Path(d)/'tent.f32'
        data=generate(raw,a.seconds,a.preview)
        if raw.stat().st_size!=a.seconds*FS*8:raise RuntimeError('wrong raw length')
        ff=['ffmpeg','-nostdin','-hide_banner','-nostats','-threads','1',
            '-f','f32le','-ar',str(FS),'-ac','2','-i',str(raw)]
        text=subprocess.run(ff+['-af','ebur128=peak=sample:framelog=verbose','-f','null','-'],
                            check=True,text=True,stderr=subprocess.PIPE).stderr.rsplit('Summary:',1)[-1]
        i=float(re.search(r'I:\s+([-+.\d]+) LUFS',text)[1])
        peak=float(re.search(r'Peak:\s+([-+.\d]+) dBFS',text)[1])
        gain=-23.-i
        if gain+peak>=-5:raise RuntimeError('Not enough headroom')
        subprocess.run(ff+['-loglevel','error','-af',f'volume={gain:.3f}dB:precision=double',
                           '-map_metadata','-1','-threads','1','-c:a','flac','-sample_fmt','s32',
                           '-bits_per_raw_sample','24','-n',str(a.out)],check=True)
    print(json.dumps({'seed':SEED,'seconds':a.seconds,'samples_per_channel':a.seconds*FS,
                      'gain_db':round(gain,3),'preview':a.preview,**data},indent=2))
if __name__=='__main__':
    main()
