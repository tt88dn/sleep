"""Build a private, silent one-hour edit from licensed tent footage.

The pin is for the exact source download, not the compressed output.
Only publish the combined edited audiovisual work with the project's sound.
"""
import argparse
from pathlib import Path
import hashlib
import json
import math
import subprocess as sp
import time

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d

ROOT=Path(__file__).resolve().parent
INFO=json.loads((ROOT/"source.json").read_text())
REG=json.loads((ROOT/"registration.json").read_text())
FF=["ffmpeg","-hide_banner","-loglevel","error","-y","-nostdin"]
FPROBE=["ffprobe","-v","error"]
W,H,FPS,TS,TOTAL,CYCLE,OVERLAP=1920,1080,60,60000,3600,24,5
COLOR=["-color_range","tv","-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709"]
VUI="fullrange=off:colormatrix=bt709:transfer=bt709:colorprim=bt709"
MP4=["-movflags","+faststart","-video_track_timescale",str(TS)]


def expect(ok,why):
    if not ok:
        raise ValueError(why)


def digest(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def stream(p):
    a=json.loads(sp.check_output(FPROBE+["-show_streams","-of","json",str(p)]))
    return a["streams"]


def source_verify(p):
    expect(p.stat().st_size==INFO["bytes"] and digest(p)==INFO["sha256"],"wrong source download")
    a=stream(p)[0]
    expect((a["width"],a["height"])==tuple(INFO["original_dimensions"]),"unexpected source dimensions")
    expect(a["avg_frame_rate"]==INFO["native_capture_fps"] and int(a["nb_frames"])==INFO["original_frames"],
           "unexpected native cadence")
    expect(a["color_range"]=="tv" and all(a[z]=="bt709" for z in ("color_space","color_transfer","color_primaries")),
           "source is not studio-range BT.709")
    expect(REG["source_sha256"]==INFO["sha256"] and REG["bad_registration_frames"]==0,
           "registration does not have reliable exact-source provenance")
    return a


def file_verify(p,frames,rate=60):
    u=stream(p)
    expect(len(u)==1,"expected a silent visual track")
    u=u[0]
    args={"codec_name":"h264","width":W,"height":H,"pix_fmt":"yuv420p",
          "color_range":"tv","color_primaries":"bt709","color_transfer":"bt709","color_space":"bt709",
          "sample_aspect_ratio":"1:1","avg_frame_rate":f"{rate}/1","r_frame_rate":f"{rate}/1",
          "time_base":f"1/{TS}","start_pts":0,"duration_ts":TS*frames//rate,"nb_frames":str(frames)}
    for key,v in args.items():
        expect(u.get(key)==v,f"{p.name}: {key}={u.get(key)!r}, expected {v!r}")
    return u


def write_raw(frames,q,rate,threads,count):
    cmd=FF+["-f","rawvideo","-video_size",f"{W}x{H}","-pix_fmt","yuv420p","-r",str(rate),*COLOR,"-i","pipe:0",
            "-vf","setsar=1","-map","0:v:0","-an","-c:v","libx264","-threads",str(threads),"-preset","ultrafast",
            "-qp","0","-g",str(rate*4),"-x264-params",VUI,*COLOR,*MP4,str(q)]
    n=0
    with sp.Popen(cmd,stdin=sp.PIPE) as p:
        for buf in frames:
            p.stdin.write(buf)
            n+=1
        p.stdin.close()
        expect(p.wait()==0,"lossless stage encoding failed")
    expect(n==count,"unexpected lossless picture count")
    file_verify(q,n,rate)


def affine(k,magn):
    a,b,tx,ty=k
    cx,cy,r=REG["reference_center_and_half_height"]
    z=r*16/9; x0=cx-z; y0=cy-r; xw=2*z/W
    scale=8./magn
    # Low-resolution measurements are in source coordinates downscaled 8×.
    s=(a*magn*xw*scale,-b*magn*xw*scale,(a*x0-b*y0+tx)*scale,
       b*magn*xw*scale,a*magn*xw*scale,(b*x0+a*y0+ty)*scale)
    return s


def geometry(q):
    # Prove each of the recorded camera poses admits the whole crop.
    lw,lh=INFO["original_dimensions"]
    for i,k in enumerate(REG["matrices"]):
        a,b,x,c,d,y=affine(k,1)
        for sx in (0,W-1):
            for sy in (0,H-1):
                px=a*sx+b*sy+x;py=c*sx+d*sy+y
                expect(2<=px<=lw-3 and 2<=py<=lh-3,f"camera registration would reveal a border at {i}")


def stabilized_frames(recording,threads):
    start=REG["first_frame"]; end=REG["end_frame_exclusive"]
    DS,ES=INFO["original_dimensions"]
    N0=DS*ES
    shapes=[(DS,ES),(DS//2,ES//2),(DS//2,ES//2)]
    offsets=(0,N0,N0*5//4)
    buf=bytearray(N0*3//2)
    cmd=FF+["-threads",str(threads),"-i",str(recording),"-an","-filter_threads","2",
            "-vf",f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS",
            "-frames:v",str(end-start),"-fps_mode","passthrough",
            "-pix_fmt","yuv420p","-f","rawvideo","pipe:1"]
    with sp.Popen(cmd,stdout=sp.PIPE) as p:
        for i,k in enumerate(REG["matrices"]):
            expect(p.stdout.readinto(buf)==len(buf),f"truncated source at frame {start+i}")
            result=[]
            for q,((sx,sy),offset) in enumerate(zip(shapes,offsets)):
                m=1 if not q else 2
                a=Image.frombytes('L',(sx,sy),memoryview(buf)[offset:offset+sx*sy])
                # Geometric stabilization performed in the recorded luma and
                # chroma planes; no colourspace or range conversion here.
                result.append(a.transform((W//m,H//m),Image.Transform.AFFINE,affine(k,m),
                                          Image.Resampling.BICUBIC).tobytes())
            yield b"".join(result)
        expect(p.wait()==0,"decode failed before affine registration")


def normalize(src,q,threads):
    grade=("lutyuv=y='clip(16+2.0+45.8*pow(clip((val-16)/219,0,1),1.18)+3.4*exp(-5*clip((val-16)/219,0,1)),16,70)':"
           "u='128+0.46*(val-128)+1.4':v='128+0.51*(val-128)-0.5'")
    vf=("hqdn3d=0.85:0.7:1.25:1.0,setpts=(89/20)*(PTS-STARTPTS),"
        f"framerate=fps=60:interp_start=0:interp_end=255:flags=0,{grade},setsar=1")
    n=(CYCLE+OVERLAP)*FPS
    sp.run(FF+["-threads",str(threads),"-i",str(src),"-map","0:v:0","-an","-filter_threads","2",
               "-vf",vf,"-c:v","libx264","-preset","ultrafast","-threads",str(threads),
               "-qp","0","-g","300","-x264-params",VUI,*COLOR,
               "-frames:v",str(n),"-fps_mode","cfr","-r","60",*MP4,str(q)],check=True)
    file_verify(q,n)


def edge(y):
    z=y[:410,:]
    b=z>45
    found=b[1:-1]&b[2:]&b[:-2]
    # If nothing is below the edge threshold here, the canopy is outside
    # this column's practical overlap band; leave its geometry unchanged.
    v=np.argmax(found,axis=0)
    vis=found.any(axis=0)&(v>0)
    return gaussian_filter1d(v.astype('f'),2.1),vis


def warp_strip(z,shift,height):
    rows=np.arange(height)[:,None].astype('f')
    fade=np.clip((height-rows)/(height*.48),0,1)
    y=np.clip(rows + shift[None,:]*fade,0,len(z)-1.0001)
    a=y.astype('i2'); f=y-a
    x=np.arange(z.shape[1])[None,:]
    return z[a,x]*(1-f)+z[a+1,x]*f


def morph_pair(a,b,w):
    # Real clips, same take; align the near canopy only while mixing, so
    # the stationary distant mountains are not displaced again.
    full=W*H
    c=bytearray(len(a))
    au=np.frombuffer(a,'u1'); bu=np.frombuffer(b,'u1')
    cu=np.frombuffer(c,'u1')
    coef=round(256*w)
    cu[:]=(au.astype('u2')*(256-coef)+bu.astype('u2')*coef+128)>>8
    ya=au[:full].reshape(H,W); yb=bu[:full].reshape(H,W)
    e1,g1=edge(ya); e2,g2=edge(yb)
    diff=np.clip(e1-e2,-136,136)
    diff*=gaussian_filter1d(np.float32(g1&g2),5.0)
    shift1=diff*w;shift2=-diff*(1-w)
    for j,ix in enumerate((0,full,5*full//4)):
        m=1 if not j else 2; n=full//(m*m);w0=W//m;h0=H//m
        top=490//m
        sa=shift1[m//2::m]/m; sb=shift2[m//2::m]/m
        ar=au[ix:ix+n].reshape(h0,w0); br=bu[ix:ix+n].reshape(h0,w0)
        p=warp_strip(ar,sa,top); q=warp_strip(br,sb,top)
        cu[ix:ix+n].reshape(h0,w0)[:top]=np.uint8(np.clip(p*(1-w)+q*w+.5,0,255))
    return c


def loop_frames(q,threads):
    C=CYCLE*FPS; O=OVERLAP*FPS; size=W*H*3//2
    a=bytearray(size); b=bytearray(size)
    base=FF+["-threads",str(threads),"-i",str(q),"-an","-f","rawvideo","-pix_fmt","yuv420p"]
    with sp.Popen(base+["pipe:1"],stdout=sp.PIPE) as seq, \
         sp.Popen(base+["-frames:v",str(O),"pipe:1"],stdout=sp.PIPE) as head:
        for i in range(C+O):
            expect(seq.stdout.readinto(a)==size,f"short normalized decode at {i}")
            if O<=i<C:
                yield a
            elif i>=C:
                expect(head.stdout.readinto(b)==size,f"short loop overlap at {i}")
                w=(1-math.cos(math.pi*(i-C)/O))/2
                yield morph_pair(a,b,w)
        expect(seq.wait()==0 and head.wait()==0,"decode while closing loop failed")


def encode(s,q,threads,tail):
    n=CYCLE*FPS
    vf=[]
    if tail:
        vf=["-vf",f"format=yuv420p16le,fade=t=out:start_frame={n-12*FPS-1}:nb_frames={12*FPS}:color=black,"
                 "zscale=dither=ordered:rangein=limited:range=limited,format=yuv420p"]
        rate=["-qp","8"]; quant="aq-mode=0:ipratio=1:pbratio=1:psy=0"
    else:
        rate=["-crf","18","-maxrate","1600k","-bufsize","3300k"]
        quant="aq-mode=2:aq-strength=0.5:ipratio=1.015:pbratio=1.025:psy-rd=0.2"
    sp.run(FF+["-threads",str(threads),"-i",str(s),*vf,"-filter_threads","2","-map","0:v:0","-an",
               "-c:v","libx264","-threads",str(threads),"-preset","fast","-profile:v","high","-level:v","4.2",
               "-pix_fmt","yuv420p","-r","60","-fps_mode","cfr","-g",str(n),"-keyint_min","60",
               *rate,"-x264-params",f"{VUI}:scenecut=0:open-gop=0:{quant}",
               *COLOR,"-frames:v",str(n),*MP4,str(q)],check=True)
    file_verify(q,n)


def finish(root):
    n=TOTAL//CYCLE
    expect(n*CYCLE==TOTAL,"invalid loop duration")
    p=root/"tent-segments.ffconcat"
    p.write_text("ffconcat version 1.0\n"+f"file 'tent-body.mp4'\nduration {CYCLE}\n"*n,encoding="utf-8")
    q=root/"tent-film-60m-silent.mp4"
    sp.run(FF+["-f","concat","-safe","1","-i",str(p),"-map","0:v:0","-an","-c","copy",
               "-map_metadata","-1","-map_chapters","-1",*MP4,str(q)],check=True)
    file_verify(q,FPS*TOTAL)
    expect(q.stat().st_size<1650*10**6,"silent master exceeds the distribution budget")
    return q


def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument("--source",type=Path,default=Path("source")/INFO["filename"])
    pa.add_argument("--out",type=Path,default=Path("out"))
    pa.add_argument("--threads",type=int,default=3)
    pa.add_argument("--stage",choices=["all","native","flat","encode"],default="all")
    o=pa.parse_args(); p=o.source; root=o.out; stage=o.stage; t0=time.perf_counter()
    root.mkdir(parents=True,exist_ok=True)
    source_verify(p); geometry(REG)
    print("Verified source and projected crop bounds",flush=True)
    native=root/"tent-native.lossless.mp4"
    tempo=root/"tent-graded.lossless.mp4"
    flat=root/"tent-flat.lossless.mp4"
    if stage in ("all","native") or not native.exists():
        write_raw(stabilized_frames(p,o.threads),native,24,o.threads,len(REG["matrices"]))
        print("Camera registered",native.stat().st_size,round(time.perf_counter()-t0,1),flush=True)
    if stage=="native":
        return
    if stage in ("all","flat") or not flat.exists():
        normalize(native,tempo,o.threads)
        print("60 fps time samples and evening grade",tempo.stat().st_size,flush=True)
        write_raw(loop_frames(tempo,o.threads),flat,60,o.threads,CYCLE*FPS)
        print("Closed matching canopy and landscape",flat.stat().st_size,round(time.perf_counter()-t0,1),flush=True)
    if stage=="flat":
        return
    q=root/"tent-body.mp4"
    encode(flat,q,o.threads,False)
    print(q.name,q.stat().st_size,round(time.perf_counter()-t0,1),flush=True)
    q=finish(root)
    print(f"{q.name} {q.stat().st_size} bytes, SHA256 {digest(q)}; {time.perf_counter()-t0:.1f}s",flush=True)


if __name__=="__main__":
    main()
