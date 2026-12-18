"""Deterministic continuous stereo room fan, no recorded or repeated samples."""
import argparse, os, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.fft import irfft

RATE=48000
N=65536
HOP=N//2
SEED=2026121807
GAIN_DB=-28.5

def profile():
    f=np.fft.rfftfreq(N,1/RATE)
    hp=1/np.sqrt(1+(47/np.maximum(f,1))**6)
    air=hp/np.sqrt(1+(f/255)**2.01)/np.sqrt(1+(f/2050)**1.65)/np.sqrt(1+(f/5700)**4)
    def bell(mu,sigma):
        return np.exp(-0.5*((f-mu)/sigma)**2)
    shell=.34*bell(310,80)+.13*bell(645,132)+.042*bell(1230,280)
    # Damped resonances spread power across a band instead of a sine line.
    motor=1.00*bell(59.5,5.5)+.93*bell(119,8.2)+.31*bell(178.5,12)+.21*bell(238,16)
    mid=air*(1+shell+motor)
    side=air*(.041+.32*f**2/(f**2+625**2))
    norm=np.sqrt((2/N)*np.sum(mid**2+side**2))
    return np.array([mid,side])*(np.sqrt(N*.5)/norm)

def stream(duration,gain,fade_in,fade_out):
    samples=int(duration*RATE)
    rng=np.random.Generator(np.random.PCG64DXSM(SEED))
    weight=profile()
    window=np.sin(np.pi*(np.arange(N)+.5)/N)
    tail=None
    for start in range(-HOP,samples,HOP):
        spec=rng.standard_normal((2,N//2+1,2)).view('complex128').reshape(2,-1)*weight
        spec[:,0]=spec[:,-1]=0
        block=irfft(spec,axis=1)*window
        if tail is not None:
            stop=min(HOP,samples-start)
            mid,side=(tail+block[:,:HOP])[:,:stop]
            env=10**(gain/20)
            if start<fade_in*RATE or start+stop>samples-fade_out*RATE:
                t=start+np.arange(stop)
                ramp=np.clip(np.minimum(t/(fade_in*RATE),(samples-1-t)/(fade_out*RATE)),0.,1.)
                env=env*(.5-.5*np.cos(np.pi*ramp))
            samples_out=np.stack([(mid+side)*env,(mid-side)*env],axis=1).astype('<f4')
            if np.abs(samples_out).max()>.99:
                raise RuntimeError('Insufficient audio headroom')
            yield samples_out.tobytes()
        tail=block[:,HOP:]
            
def encode(out,duration,gain=GAIN_DB,fade_in=None,fade_out=None):
    fade_in=fade_in or (5 if duration==3600 else 1.25)
    fade_out=fade_out or (9 if duration==3600 else 1.75)
    cmd=['ffmpeg','-nostdin','-v','error','-xerror','-y','-f','f32le','-ar','48000','-ac','2','-i','pipe:0',
         '-vn','-c:a','aac','-profile:a','aac_low','-b:a','256k','-ar','48000','-ac','2','-movflags','+faststart',str(out)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i,buf in enumerate(stream(duration,gain,fade_in,fade_out)):
            proc.stdin.write(buf)
            if i%600==0:
                print(f'Fan audio {i*HOP/RATE:.1f}/{duration}s',flush=True)
    finally:
        proc.stdin.close()
        if proc.wait()!=0:
            raise RuntimeError('AAC encoder failure')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out')
    p.add_argument('--seconds',type=int,default=3600)
    p.add_argument('--gain',type=float,default=GAIN_DB)
    args=p.parse_args()
    encode(args.out,args.seconds,args.gain)

