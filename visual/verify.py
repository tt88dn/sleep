"""Fail closed on bad timing, bad dark-picture joins, or lost local motion.

This verifies the SILENT video-only master before mux, not any audio mix.
Every compressed picture and timestamp is checked. One full period plus its
join is decoded; the other periods must be byte-identical independent GOPs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess as sp
import time
import numpy as np
from PIL import Image
from render import (COUNT, CYCLE_S, DURATION, FF, FPS, H, N, OUTPUTS, TIMEBASE,
                    W, animate, to_tv)

PROBE=["ffprobe","-v","error"]
FRAMES=FPS*DURATION
PERIODS=DURATION//CYCLE_S
LIMITS={
    "bytes_max":28*1024**2,
    "mean_full_range_y_max":24.0,
    "peak_full_range_y_max":128.0,
    "adjacent_peak_change_max_tv_codes":16,
    "adjacent_mean_abs_change_max_tv_codes":0.02,
    "adjacent_changed_area_fraction_max":0.0125,
    "consecutive_identical_pairs_max":0,
    "sampled_motion_correlation_min":0.80,
    "sampled_source_mae_max_tv_codes":0.85,
}


def require(test,what):
    if not test:
        raise ValueError(what)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def structure(path):
    info=json.loads(sp.check_output(PROBE+["-show_streams","-show_format","-of","json",str(path)]))
    require(len(info["streams"])==1,"expected exactly one stream (silent visual master)")
    stream=info["streams"][0]
    required={"codec_name":"h264","codec_type":"video","width":W,"height":H,
              "pix_fmt":"yuv420p","sample_aspect_ratio":"1:1","display_aspect_ratio":"16:9",
              "color_range":"tv","color_space":"bt709","color_transfer":"bt709",
              "color_primaries":"bt709","avg_frame_rate":f"{FPS}/1",
              "r_frame_rate":f"{FPS}/1","time_base":f"1/{TIMEBASE}",
              "start_pts":0,"duration_ts":DURATION*TIMEBASE,"nb_frames":str(FRAMES)}
    for k,v in required.items():
        require(stream.get(k)==v,f"unexpected {k}: {stream.get(k)!r} (expected {v!r})")
    require(float(info["format"]["duration"])==DURATION,"wrong container duration")
    require(path.stat().st_size<=LIMITS["bytes_max"],"silent master above size budget")
    return {k:stream[k] for k in (*required,"profile","level","bit_rate","duration")}


def packet_check(path):
    """Verify every packet, including its positions, key flags and payload.

    Since the silent MP4 has exactly one stream, its samples are contiguous.
    Require identical sample sizes as well as identical bytes for each copy.
    """
    payloads=[]
    signature=[]
    step=TIMEBASE//FPS
    n=0
    pos=None
    with sp.Popen(PROBE+["-show_packets","-show_entries","packet=pts,dts,duration,size,pos,flags",
                          "-of","csv=p=0",str(path)],stdout=sp.PIPE) as proc, path.open("rb") as f:
        for line in proc.stdout:
            fields=line.rstrip().split(b",")
            pts,dts,dur,size,offset=map(int,fields[:5])
            require(pts==dts==n*step and dur==step,f"bad PTS/DTS/duration at {n}")
            require((b"K" in fields[5])==(n%COUNT==0),f"bad keyframe boundary at {n}")
            require(size>0 and (pos is None or offset==pos),f"noncontiguous data at {n}")
            if n%COUNT==0:
                start=offset
            if n<COUNT:
                signature.append(size)
            else:
                require(size==signature[n%COUNT],f"changed packet size at {n}")
            pos=offset+size
            n+=1
            if n%COUNT==0:
                f.seek(start)
                data=f.read(pos-start)
                require(len(data)==pos-start,"truncated stream")
                payloads.append(hashlib.sha256(data).hexdigest())
        require(proc.wait()==0,"ffprobe packet scan failed")
    require(n==FRAMES,"missing presentation samples")
    require(len(payloads)==PERIODS and len(set(payloads))==1,"different compressed periods")
    return {"packets":n,"pts_step":step,"independent_identical_gops":len(payloads),
            "samples_per_gop":COUNT,"gop_sha256":payloads[0],
            "first_pts":0,"last_pts":(n-1)*step,"duration_s":DURATION}


def sample_agreement(name,raw,base,frame,i):
    expected=np.frombuffer(next(animate(name,raw,1,start=i)),dtype="u1",count=N)
    delta=expected.astype("i2")-base
    active=np.abs(delta)>=3
    require(int(np.count_nonzero(active))>12,"no visible authored motion for sample")
    comparison=frame.astype("i2")-base
    # Cosine agreement in the actual moving areas. A still frame, an
    # unrelated twinkle or a phase-shifted droplet is not a substitute.
    e=delta[active].astype(float)
    m=comparison[active].astype(float)
    agree=float(e@m/(np.linalg.norm(e)*max(1e-6,np.linalg.norm(m))))
    return {"frame":i,"seconds":round(i/FPS,6),"active_pixels":int(active.sum()),
            "local_motion_cosine":round(agree,5),
            "mae_tv_codes":round(float(np.mean(np.abs(comparison-delta))),6)}


def decode_cycle(name,path,out):
    with Image.open(out/f"{name}.png") as im:
        raw=to_tv(im.convert("RGB"))
    base=np.frombuffer(raw,dtype="u1",count=N)
    wanted=set(range(0,COUNT,5*FPS))|{COUNT-1,COUNT}
    command=FF+["-xerror","-threads","3","-i",str(path),"-an","-vf","extractplanes=y",
                "-fps_mode","passthrough","-frames:v",str(COUNT+1),"-pix_fmt","gray",
                "-f","rawvideo","pipe:1"]
    previous=np.empty(N,"u1")
    current=np.empty_like(previous)
    diff=np.empty(N,"i2")
    peak=0
    mean_hi=0.0
    mean_lo=256.0
    samples=[]
    changes=[]
    duplicates=[]
    with sp.Popen(command,stdout=sp.PIPE) as proc:
        for i in range(COUNT+1):
            require(proc.stdout.readinto(current)==N,f"short decode at {i}")
            peak=max(peak,int(current.max()))
            m=float(current.sum(dtype="i4"))/N
            mean_hi=max(mean_hi,m);mean_lo=min(mean_lo,m)
            if i==0:
                first=current.copy()
                p99=float(np.percentile(current,99))
            if i==COUNT:
                require(np.array_equal(current,first),"bad decoded loop restart")
            if i in wanted:
                samples.append(sample_agreement(name,raw,base,current,i))
            if i:
                np.subtract(current,previous,out=diff,dtype="i2")
                np.abs(diff,out=diff)
                changed=int(np.count_nonzero(diff))
                if not changed: duplicates.append(i)
                changes.append((int(diff.max()),int(diff.sum(dtype="i4")),changed))
            current,previous=previous,current
        require(proc.wait()==0,"ffmpeg decode failed")
    motion=np.array(changes)
    def stats(seq):
        return {"peak_abs_change_tv_codes":int(seq[0]),"mean_abs_change_tv_codes":round(float(seq[1])/N,8),
                "changed_area_fraction":round(float(seq[2])/N,8),"changed_pixels":int(seq[2])}
    def full(y):
        return round(255*(y-16)/219,4)
    return {"decoded_luma_frames":COUNT+1,
            "scope":"One full decoded GOP and the actual next IDR, verified against 30 identical compressed periods.",
            "mean_full_range_y_min":full(mean_lo),"mean_full_range_y_max":full(mean_hi),
            "peak_full_range_y":full(peak),"frame_0_p99_full_range_y":full(p99),
            "identical_adjacent_luma_pairs":len(duplicates),"first_duplicate_indices":duplicates[:12],
            "maxima_any_pair_including_seam":stats(motion.max(axis=0)),
            "join_last_to_next_first":stats(motion[-1]),
            "sampled_motion_correlation_min":min(s["local_motion_cosine"] for s in samples),
            "sampled_source_mae_max_tv_codes":max(s["mae_tv_codes"] for s in samples),
            "source_probes":samples}


def failures(result):
    d=result["decoded"]
    maxima=d["maxima_any_pair_including_seam"]
    gates={"mean_full_range_y_max":d["mean_full_range_y_max"],
           "peak_full_range_y_max":d["peak_full_range_y"],
           "adjacent_peak_change_max_tv_codes":maxima["peak_abs_change_tv_codes"],
           "adjacent_mean_abs_change_max_tv_codes":maxima["mean_abs_change_tv_codes"],
           "adjacent_changed_area_fraction_max":maxima["changed_area_fraction"],
           "consecutive_identical_pairs_max":d["identical_adjacent_luma_pairs"],
           "sampled_source_mae_max_tv_codes":d["sampled_source_mae_max_tv_codes"]}
    bad=[k for k,v in gates.items() if v>LIMITS[k]]
    minimum="sampled_motion_correlation_min"
    if d[minimum]<LIMITS[minimum]: bad.append(minimum)
    return bad


def audit(name,out):
    path=out/f"{name}-60m.mp4"
    result={"file":path.name,"bytes":path.stat().st_size,"sha256":digest(path),
            "source_plate_sha256":digest(out/f"{name}.png"),"limits":LIMITS,
            "stream":structure(path),"packets":packet_check(path),
            "decoded":decode_cycle(name,path,out)}
    result["failed_gates"]=failures(result)
    result["passed"]=not result["failed_gates"]
    (out/f"{name}-qc.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result["decoded"].items() if k!="source_probes"},indent=2))
    require(result["passed"],"gates failed: "+", ".join(result["failed_gates"]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("work"))
    p.add_argument("scenes",nargs="*",default=OUTPUTS)
    config=p.parse_args()
    for name in config.scenes:
        if name not in OUTPUTS: p.error("choose rain or lake")
        start=time.perf_counter()
        audit(name,config.out)
        print(f"{name}: PASS ({time.perf_counter()-start:.1f}s)",flush=True)
