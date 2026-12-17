"""Draw and encode two silent, one-hour 1080p60 sleep cinemagraphs.

Example: python render.py --out work
One independent 120 s closed GOP is rendered at 60 fps per scene. Repeating
its compressed samples exactly avoids re-encoding, timing drift or a file
boundary every two minutes. The audio master should be continuous, not looped.
"""
import argparse
from pathlib import Path
import subprocess as sp
from time import perf_counter
import hashlib
import math
import numpy as np
from artwork import make, W, H

FPS = 60
CYCLE_S = 120
DURATION = 3600
COUNT = FPS*CYCLE_S
N = W*H
TIMEBASE=60000
OUTPUTS = ("rain","lake")
QP = {"rain":12,"lake":8}
FF = ["ffmpeg","-hide_banner","-loglevel","error","-nostdin","-y"]
TAGS = ["-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-color_range","tv"]
MP4_ARGS = ["-movflags","+faststart","-video_track_timescale",str(TIMEBASE)]
# Eight tiny drops slide down existing beads on the window. A droplet is
# fully invisible (and has zero velocity in alpha) at its modular wrap.
DROPS = (
    # x, y, descent, width, phase offset seconds, visible seconds
    (760, 227, 349, 6.4,  4.5, 26),
    (1534,149, 322, 5.5, 19.5, 25),
    (597, 335, 367, 6.0, 36.0, 31),
    (1082,190, 385, 6.6, 52.0, 22),
    (1686,269, 321, 5.3, 69.0, 27),
    (297, 248, 386, 6.3, 84.0, 30),
    (890, 231, 405, 5.9,101.0, 23),
    (1300,330, 296, 5.7,115.0, 27),
)
# Each glint has an individual, periodic path and a different oscillation.
# All temporal frequencies here are in integer cycles per full shot.
GLINTS = (
    # x, y, peak excess Y', half-width, spatial cycles, temporal phase
    (1137,657,14, 6.8,18,0.), (1130,675,16, 9.0,15,.4),
    (1147,692,17,10.1,13,1.7),
    (1133,704,19, 8.8,10,4.2), (1143,728,21,14.5,17,2.5),
    (1125,756,15,11.0,12,1.9), (1151,778,17,15.4,14,3.1),
    (1132,794,16,11.0,16,.0), (1138,815,13,13.0, 9,5.5),
    (1160,845,9,13.0,11,4.2),
)


def master_plate(name,out):
    """Map the generated full-range RGB plate once to 8-bit TV-range BT.709."""
    return to_tv(make(name, out))


def to_tv(picture):
    raw = sp.run(FF+["-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-i","pipe:0",
                     "-vf","scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=bicubic+accurate_rnd",
                     "-pix_fmt","yuv420p","-frames:v","1","-f","rawvideo","pipe:1"],
                 check=True,input=picture.tobytes(),stdout=sp.PIPE).stdout
    assert len(raw)==N*3//2
    return raw


def animate(name,raw,frames=COUNT,start=0):
    """Yield one reusable raw buffer, updated at the n/60 presentation time.

    All overlays are local, achromatic light on the luminance plane, so
    a moving drop never changes the authored chroma of the static image.
    """
    pixels = bytearray(raw)
    base=np.frombuffer(raw,dtype='u1',count=N).reshape(H,W)
    luma=np.frombuffer(pixels,dtype='u1',count=N).reshape(H,W)
    old=[]
    y,x=np.ogrid[:H,:W]
    y=y.astype(np.float32); x=x.astype(np.float32)
    for n in range(start,start+frames):
        for roi in old:
            luma[roi]=base[roi]
        old.clear()
        t=n/FPS
        theta=math.tau*n/COUNT
        if name=="rain":
            for cx,cy,distance,radius,offset,span in DROPS:
                u=((t+offset)%CYCLE_S)/span
                if u>=1:continue
                # Slow slide with a slight, smooth stall at irregularities.
                v=u+.008*math.sin(u*math.tau*5)+.004*math.sin(u*math.tau*9)
                by=cy+distance*v
                bx=cx+1.8*math.sin(11*v)+.6*math.sin(35*v)
                a=math.sin(min(1,u*8,(1-u)*8)*math.pi/2)**2
                ry=radius*(1.54+.10*math.sin(u*math.tau*5))
                top=int(by)-56; left=cx-14
                sl=np.s_[top:top+74,left:left+28]
                dx=(x[:,sl[1]]-bx)/radius;dy=(y[sl[0]]-by)/ry
                r2=(dx*(1-.12*dy))**2+dy**2
                # Refracted horizon, bright point, subtle track, dark core.
                lens=np.exp(-.5*((r2-.5)/.29)**2)*np.clip(dy,0,1)*35
                spot=26*np.exp(-.5*(((dx+.24)/.28)**2+((dy+.54)/.20)**2))
                core=9*np.clip((1.12-r2)*3,0,1)
                track=3.6*np.exp(-.5*((dx/.43)**2+((dy+1.4)/2)**2))*np.clip(-dy,0,1)
                luma[sl]=np.clip(base[sl]+(lens+spot+track-core)*a+.5,16,235)
                old.append(sl)
        elif name=="lake":
            for cx,cy,power,rx,speed,phase in GLINTS:
                p=speed*theta+phase
                bx=cx+13*math.sin(p)+3*math.sin((speed-4)*theta+phase)
                by=cy+1.75*math.sin((speed+3)*theta+phase)
                amp=power*(.54+.36*math.sin((speed+1)*theta+phase)+.1*math.sin(5*theta+phase))
                sx=rx*(1+.26*math.cos(p))
                dx=(x[:,cx-48:cx+48]-bx)/sx;dy=y[cy-5:cy+5]-by
                z=np.exp(-.5*(dx**4+((dy-.11*dx)/.82)**2))
                sl=np.s_[cy-5:cy+5,cx-48:cx+48]
                luma[sl]=base[sl]+.5+amp*z
                old.append(sl)
        else:
            raise ValueError(name)
        yield pixels


def encode(name,raw,path,qp,frames=COUNT,precondition=True):
    # One encoder thread arrangement for predictable time/quality tradeoff.
    # Disable periodic scene decisions: the intended scene has no cuts.
    opts=("cabac=0:aq-mode=0:psy=0:ipratio=1:pbratio=1:scenecut=0:open-gop=0:"
          "rc-lookahead=0:mbtree=0:weightp=0:ref=1:"
          "colorprim=bt709:transfer=bt709:colormatrix=bt709:fullrange=off")
    cmd = FF+["-f","rawvideo","-pix_fmt","yuv420p","-s",f"{W}x{H}","-r",str(FPS),
              *TAGS,"-i","pipe:0","-vf","setsar=1","-map","0:v:0","-an","-c:v","libx264","-preset","veryfast",
              "-pix_fmt","yuv420p","-profile:v","high","-level:v","4.2","-threads","3",
              "-qp",str(qp),"-bf","0","-g",str(COUNT),"-keyint_min",str(COUNT),
              "-x264-params",opts,*TAGS,*MP4_ARGS,str(path)]
    # Match the still area to the exact picture reconstructed by the H.264
    # decoder. This keeps the quantisation residual of every static pixel
    # from being encoded again (or visibly breathing) on every P-picture.
    source=raw
    first=None
    if precondition:
        idr=path.with_suffix(".first.mp4")
        encode(name,raw,idr,qp,frames=1,precondition=False)
        decoded=sp.check_output(FF+["-i",str(idr),"-pix_fmt","yuv420p","-f","rawvideo","pipe:1"])
        idr.unlink()
        first=next(animate(name,raw,1))
        # Only static samples retain decoder-roundtrip values. On the
        # initial droplet/reflection support always use the original plate;
        # no quantisation residue from the opening glints is carried along.
        base=np.frombuffer(raw,dtype="u1")
        moving=np.frombuffer(first,dtype="u1")!=base
        source=np.where(moving,base,np.frombuffer(decoded,dtype="u1")).tobytes()
    with sp.Popen(cmd, stdin=sp.PIPE) as proc:
        for i,buffer in enumerate(animate(name,source,frames)):
            proc.stdin.write(first if first is not None and i==0 else buffer)
        proc.stdin.close()
        if proc.wait() != 0: raise RuntimeError("Encoding failed")


def compile_one(name,out):
    started=perf_counter()
    raw=master_plate(name,out)
    loop=out/(name+"-cycle.mp4")
    result=out/(name+"-60m.mp4")
    encode(name,raw,loop,QP[name])
    assert DURATION%CYCLE_S == 0
    sp.run(FF+["-stream_loop",str(DURATION//CYCLE_S-1),"-i",str(loop),
               "-map","0:v:0","-an","-c:v","copy",*MP4_ARGS,str(result)],check=True)
    print(f"{result.name} {result.stat().st_size} bytes | "
          f"SHA256 {hashlib.sha256(result.read_bytes()).hexdigest()} | "
          f"{perf_counter()-started:.1f} s",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=Path("work"))
    ap.add_argument("scenes",nargs="*",default=OUTPUTS)
    config=ap.parse_args()
    for name in config.scenes:
        if name not in OUTPUTS: ap.error("choose rain or lake")
        compile_one(name,config.out)
