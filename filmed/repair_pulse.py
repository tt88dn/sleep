"""Repair a measured lighting excursion without replacing physical foreground motion."""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image
import subprocess as sp
from render_film import FF,COLOR,FPS,MP4,VUI,SCENE,WIDTH,HEIGHT,shape

def repair(name,src,dst,threads=3):
    # Measured on the unencoded stage: abrupt bloom in the middle of the
    # rain shot. Repair the diffuse illumination only, and preserve every
    # frame's true raindrops (the signed residual about the low-pass).
    width,height=192,108
    size=WIDTH*HEIGHT
    s=SCENE[name]["cycle_s"]
    n=s*FPS
    if name!="rain":
        raise ValueError("the twilight scene needs no source-specific repair")
    a,b=620,707
    raw=sp.check_output(FF+["-threads","2","-i",str(src),"-vf",
       f"extractplanes=y,scale={width}:{height}:flags=area:in_range=full:out_range=full",
       "-pix_fmt","gray","-f","rawvideo","pipe:1"])
    data=np.frombuffer(raw,"u1").reshape(n,height,width)
    diffuse=np.array([gaussian_filter(z.astype("f"),3.75) for z in data[a:b+1]])
    target=(np.linspace(0,1,b-a+1)[:,None,None]*diffuse[-1]+
            np.linspace(1,0,b-a+1)[:,None,None]*diffuse[0]).astype("f")
    diff=target-diffuse
    u=np.arange(b-a+1)
    # At the wings the correction and its derivative taper to zero.
    taper=np.sin(.5*np.pi*np.minimum(1,np.minimum(u/12,(b-a-u)/12)))**2
    d=diff*taper[:,None,None].astype("f")
    cmd=FF+["-threads",str(threads),"-i",str(src),"-an","-pix_fmt","yuv420p","-f","rawvideo","pipe:1"]
    enc=FF+["-f","rawvideo","-r","60","-s",f"{WIDTH}x{HEIGHT}","-pix_fmt","yuv420p",*COLOR,
            "-i","pipe:0","-vf","setsar=1","-an","-c:v","libx264","-threads",str(threads),
            "-preset","ultrafast","-qp","0","-x264-params",VUI,*COLOR,*MP4,str(dst)]
    packet=bytearray(size*3//2)
    y=np.frombuffer(packet,"u1",count=size).reshape(HEIGHT,WIDTH)
    with sp.Popen(cmd,stdout=sp.PIPE) as read, sp.Popen(enc,stdin=sp.PIPE) as write:
        for i in range(n):
            if read.stdout.readinto(packet)!=len(packet):
                raise RuntimeError(f"truncated v2 clean source at {i}")
            if a<=i<=b:
                change=np.asarray(Image.fromarray(d[i-a]).resize((WIDTH,HEIGHT),Image.Resampling.BILINEAR))
                y[:]=np.clip(np.rint(y+change),16,235)
            write.stdin.write(packet)
        write.stdin.close()
        if read.wait() or write.wait():
            raise RuntimeError("pulse correction failed")
    shape(dst,s)

if __name__=="__main__":
    import sys
    repair(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
