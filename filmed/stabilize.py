"""Circular shutter and exposure stabilization for a previously trimmed loop."""
import math
from pathlib import Path
import subprocess as sp
import numpy as np
from render_film import FF,COLOR,FPS,MP4,VUI,SCENE,WIDTH,HEIGHT,shape

N=WIDTH*HEIGHT

def wrap_weights(frames):
    d=(frames-1)//2
    return np.array([math.comb(2*d,i) for i in range(frames)],float)


def flatten_temporal(name,p,q,threads):
    n=SCENE[name]["cycle_s"]*FPS
    weights=wrap_weights(11 if name=="rain" else 7)
    edges=(len(weights)-1)//2
    n0=edges*2
    # Temporally smooth over the actual join, not a static repeated edge frame.
    st="settb=1/60,setpts=N"
    t=(f"[0:v]trim=end_frame={edges},{st}[tail];"
       f"[2:v]trim=end_frame={edges},{st}[head];"
       f"[1:v]{st}[body];"
       f"[tail][body][head]concat=n=3:v=1:a=0,"
       f"tmix=frames={len(weights)}:weights='"+ " ".join(str(int(x)) for x in weights)+"':"
       f"scale={1/weights.sum():.12f},trim=start_frame={n0}:end_frame={n+n0},{st}")
    scan_cfg=["-threads",str(threads),"-filter_threads","2","-i",str(p)]
    data=sp.check_output(FF+scan_cfg+["-an","-vf","extractplanes=y,scale=192:108:flags=area:in_range=full:out_range=full",
                                          "-f","rawvideo","-pix_fmt","gray","pipe:1"])
    means=np.frombuffer(data,"u1").reshape(n,-1).mean(axis=1)-16
    shutter = sum(np.roll(means,k-edges)*s for k,s in enumerate(weights))/weights.sum()
    # Stabilize a frame's mean to the dark, legible range, while keeping a
    # fraction of the longer exposure change. Do not substitute fake drops.
    offset=21.8 if name=="rain" else 22.0
    gains=np.clip((offset+.22*(shutter-offset))/np.maximum(shutter,1),.67,1.06)
    y=np.arange(256)[None,:].astype(float)-16
    lookup=np.uint8(np.clip(np.rint(16+(gains[:,None]*y)),16,235))
    print(f"{name} exposure multipliers [{gains.min():.4f},{gains.max():.4f}]",flush=True)
    seek=f"{(n-edges)/FPS-0.000001:.6f}"
    stream=FF+["-threads","2","-ss",seek,"-i",str(p),"-threads","2","-i",str(p),
               "-threads","2","-i",str(p),"-an","-filter_complex_threads","2","-filter_complex",f"{t}[p]",
                        "-map","[p]","-fps_mode","passthrough","-frames:v",str(n),"-f","rawvideo","-pix_fmt","yuv420p","pipe:1"]
    finalize=FF+["-f","rawvideo","-r",str(FPS),"-s",f"{WIDTH}x{HEIGHT}","-pix_fmt","yuv420p",
                 *COLOR,"-i","pipe:0","-vf","setsar=1","-an","-c:v","libx264",
                 "-threads", str(threads),"-preset","ultrafast","-qp","0","-x264-params",VUI,*COLOR,
                 *MP4,str(q)]
    buffer=bytearray(N*3//2); yplane=np.frombuffer(buffer,count=N,dtype="u1")
    with sp.Popen(stream,stdout=sp.PIPE) as r,sp.Popen(finalize,stdin=sp.PIPE) as w:
        for k in range(n):
            count=r.stdout.readinto(buffer)
            if count!=len(buffer):
                raise RuntimeError(f"short video decode: {name} {k}/{n}, {count}/{len(buffer)} bytes, status={r.poll()}")
            yplane[:]=lookup[k,yplane]
            w.stdin.write(buffer)
        w.stdin.close()
        if r.wait() or w.wait():
            raise RuntimeError("shutter filter failed")
    shape(q,SCENE[name]["cycle_s"])


if __name__=="__main__":
    import sys
    scene=sys.argv[1]
    flatten_temporal(scene,Path(sys.argv[2]),Path(sys.argv[3]),3)
