"""Audit the actual silent footage hour, edited motion, fades and joins.

This is engineering QA, not a spectral flash safety standard, clearance
opinion, human playback of a full hour, or YouTube transcode verification.
"""
from collections import deque
from pathlib import Path
import argparse
import hashlib
import json
import subprocess as sp
import time

import numpy as np

from render_film import (CANON,FF,FPS,PROBE,SCENE,TIMEBASE,TOTAL,
                         check,sha,shape,verify_source)

N=3600*FPS
STEP=TIMEBASE//FPS
W,H=384,216
SAT=(18, .009)  # Pairwise TV luma jump over 18 codes in at most 0.9% of pixels.
AVG=.43        # Mean absolute adjacent change in low-frequency luma (96×54).
DETAIL_MAX=1.10 # Independent codec/artifact budget at 384×216.
MEAN_Y_MAX=32.0 # Brightness cap remains unchanged.
MAX_HOLD=3     # Outside authored end fades, at most ~50ms identical low-res luma.
SSIM_MIN=.92


def payload_and_pts(path,name,closingvariants=True):
    per=SCENE[name]["cycle_s"]*FPS
    groups=[]
    seen=bytearray(N)
    offsets=[]
    keys=[]
    dts0=None;n=0;stamp_end=None; groupfirst=None
    with path.open("rb") as f,sp.Popen(
            PROBE+["-show_packets","-show_entries","packet=pts,dts,duration,size,pos,flags","-of","csv=p=0",str(path)],
            stdout=sp.PIPE) as p:
        for line in p.stdout:
            a=line.rstrip().split(b",")
            pts,dts,dur,length,pos=map(int,a[:5])
            if dts0 is None:dts0=dts
            check(
                pts%STEP==0 and 0<=pts//STEP<N and not seen[pts//STEP]
                and dts==dts0+n*STEP and dur==STEP,
                f"bad CFR or reorder at packet {n}")
            check(stamp_end is None or pos==stamp_end,f"noncontiguous file samples at {n}")
            check(n//per==pts//(per*STEP),"reorder or dependency across independently encoded cycle boundary")
            seen[pts//STEP]=1
            if n%per==0:
                check(a[5].startswith(b"K") and n*STEP==pts,"cycle doesn't start with a key picture")
                groupfirst=pos
            if a[5].startswith(b"K"):keys.append(pts//STEP)
            stamp_end=pos+length
            n+=1
            if n%per==0:
                f.seek(groupfirst)
                data=f.read(stamp_end-groupfirst)
                check(len(data)==stamp_end-groupfirst,"truncated group")
                groups.append(hashlib.sha256(data).hexdigest())
                offsets.append([groupfirst,stamp_end])
        check(p.wait()==0,"packet scan failed")
    check(n==N and min(seen)==1,"missing CFR pictures")
    check(len(groups)==N//per,"wrong rendered period count")
    check(len(set(groups[1:-1]))==1,"repeated payloads no longer identical")
    check((groups[0]!=groups[1])==bool(SCENE[name]["fade_in"]),"unexpected opening picture edit")
    check(groups[-1]!=groups[1],"outro wasn't distinguished")
    check(max(np.diff(keys))<=per,"keyframe interval exceeds one shot cycle")
    return {"video_packets":n,"presentations":sum(seen),"first_pts":0,"last_pts":(n-1)*STEP,
            "dts_step":STEP,"first_dts":dts0,"samples_per_cycle":per,"closed_gops_max_spacing_frames":int(max(np.diff(keys))),
            "idrs":len(keys),"cycles_total":len(groups),"identical_interior_cycles":len(groups)-2,
            "intro_payload_sha256":groups[0],"body_payload_sha256":groups[1],"outro_payload_sha256":groups[-1]}


def measure(p,name,seconds,lower=None,upper=None):
    """Decode all selected pictures, luma to 384 × 216 area average."""
    count=seconds*FPS
    S=W*H
    seek=[] if lower is None else ["-ss",str(lower)]
    cmd=FF+["-xerror","-threads","3",*seek,"-i",str(p),"-an","-filter_threads","2",
            "-vf",f"extractplanes=y,scale={W}:{H}:flags=area:in_range=full:out_range=full",
            "-frames:v",str(count),"-fps_mode","passthrough","-pix_fmt","gray","-f","rawvideo","pipe:1"]
    a=np.empty(S,"u1"); b=np.empty_like(a)
    d=np.empty(S,"i2")
    first=None
    hold_max=0
    hold=0
    data=np.empty((count-1,5),float)
    exported_means=[]
    outside=np.ones(count,bool)
    if upper is not None:
        if upper=="intro":outside[:SCENE[name]["fade_in"]*FPS]=False
        if upper=="outro":outside[-SCENE[name]["fade_out"]*FPS-2:]=False
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        for i in range(count):
            check(proc.stdout.readinto(a)==S,f"early EOF in decoded {p.name}: {i}/{count}")
            mean=float(a.mean())
            exported_means.append(mean)
            if i:
                np.subtract(a,b,dtype="i2",out=d);np.abs(d,out=d)
                change=int(np.count_nonzero(d))
                if not change and outside[i]:hold+=1
                else:hold=0
                hold_max=max(hold_max,hold)
                low = (a.astype("i2")-b).reshape(H//4,4,W//4,4).mean(axis=(1,3))
                data[i-1]=d.mean(),float(d.max()),float((d>SAT[0]).mean()),change/S,float(np.abs(low).mean())
            else:first=a.copy()
            a,b=b,a
        check(proc.wait()==0,"decoded scan failed")
    return {"frames":count,"first_frame":first,"last_frame":b.copy(),"last_six_mean_series":exported_means[-6:],
            "luma_means":exported_means,"deltas":data,"hold_run_max":hold_max}


def join(a,b):
    delta=np.abs(a.astype("i2")-b)
    return {"mean_abs_tv_y":float(delta.mean()),"peak_diff_tv_y":int(delta.max()),
            "jump_area_fraction":float((delta>SAT[0]).mean()),
            "changed_area_fraction":float(np.count_nonzero(delta)/delta.size)}


def summarize_measured(block):
    d=block["deltas"]
    yi=block["luma_means"]
    return {"luma_sample_dimensions":[W,H],"frames_decoded":block["frames"],
            "mean_full_range_y_min":(min(yi)-16)*255/219,"mean_full_range_y_max":(max(yi)-16)*255/219,
            "mean_full_range_y_start":(yi[0]-16)*255/219,"mean_full_range_y_end":(yi[-1]-16)*255/219,
            "mean_abs_adjacent_y_tv_max":float(d[:,0].max()),
            "mean_abs_adjacent_y_tv_p99":float(np.percentile(d[:,0],99)),
            "mean_abs_adjacent_y_tv_lowpass_max":float(d[:,4].max()),
            "mean_abs_adjacent_y_tv_lowpass_p99":float(np.percentile(d[:,4],99)),
            "mean_abs_adjacent_y_tv_median":float(np.median(d[:,0])),
            "spatial_peak_adjacent_y_tv":int(d[:,1].max()),
            "large_change_fraction_max":float(d[:,2].max()),
            "duplicate_adjacent_pairs_at_reduced_analysis_scale":int((d[:,3]==0).sum()),
            "longest_flat_hold_outside_fades":block["hold_run_max"]}


def compare_encoded(out,name):
    raw=out/f"{name}-flat.lossless.mp4"
    rated=out/f"{name}-body.mp4"
    # Compare at the actual presentation timestamps. SSIM is measured on
    # every second frame at 960×540; 8-bit TV samples are kept in Y'CbCr.
    vf="[0:v]select=not(mod(n\\,2)),scale=960:540:flags=area,setpts=N/30/TB[a];" \
       "[1:v]select=not(mod(n\\,2)),scale=960:540:flags=area,setpts=N/30/TB[b];" \
       "[a][b]ssim=stats_file=-:shortest=1"
    log=sp.check_output(FF+["-threads","2","-i",str(raw),"-threads","2","-i",str(rated),
                             "-an","-filter_complex_threads","2","-filter_complex",vf,"-f","null","-"],
                        text=True)
    lines=[x for x in log.splitlines() if x.startswith("n:")]
    floats=[float(x.split("Y:")[1].split()[0]) for x in lines]
    check(len(floats)==SCENE[name]["cycle_s"]*FPS//2,"SSIM frames are misaligned")
    return {"frames_compared":len(floats),"comparison_dimensions":[960,540],
            "avg_luma_ssim":float(np.mean(floats)),"p05_luma_ssim":float(np.percentile(floats,5)),
            "min_luma_ssim":float(np.min(floats))}


def audit(name,out,input_dir,quick):
    path=out/f"{name}-film-60m-silent.mp4"
    result={"type":"private video-only editing master","file":path.name,"bytes":path.stat().st_size,
            "sha256":sha(path),"source":CANON[name],"time_interpolation_running_not_native_60":True,
            "scope":"All packets; the three distinct complete compressed cycles; adjacent frames and cycle joins; sampled motion/detail fidelity. No complete real-time playback claimed."}
    verify_source(name,input_dir/CANON[name]["basename"])
    v=shape(path,TOTAL)
    result["stream"]={k:v[k] for k in ("width","height","sample_aspect_ratio","avg_frame_rate","duration","time_base","nb_frames",
                                       "codec_name","profile","level","pix_fmt","color_range","color_space","color_primaries","color_transfer")}
    result["packets"]=payload_and_pts(path,name)
    C=SCENE[name]["cycle_s"]
    # The video from the actual assembled MP4, at source-time-ordered joins.
    a=measure(path,name,C,0,"intro")
    b=measure(path,name,C,C)
    c=measure(path,name,C,TOTAL-C,"outro")
    result["analysis"]={tag:summarize_measured(m) for tag,m in (("intro",a),("body",b),("outro",c))}
    visits=(measure(path,name,2,C-1),measure(path,name,2,2*C-1),measure(path,name,2,TOTAL-C-1))
    result["joins"]={}
    for k,z in zip(("intro-to-body","body-to-body","body-to-outro"),visits):
        r=z["deltas"][FPS-1]
        result["joins"][k]={"mean_abs_tv_y":float(r[0]),"peak_diff_tv_y":int(r[1]),
                            "jump_area_fraction":float(r[2]),"changed_area_fraction":float(r[3]),
                            "lowpass_mean_abs_tv_y":float(r[4])}
    result["gates"]={"mean_full_range_y_max":MEAN_Y_MAX,"adjacent_lowpass_mae_tv_y_max":AVG,
                     "adjacent_detail_mae_tv_y_max":DETAIL_MAX,"large_change_tv_y":SAT[0],
                     "large_change_area_max":SAT[1],"non_fade_hold_frames_max":MAX_HOLD,"p05_luma_ssim_min":SSIM_MIN}
    if not quick:
        result["encode_vs_lossless"]=compare_encoded(out,name)
    errors=[]
    for tag,m in result["analysis"].items():
        if m["mean_full_range_y_max"]>MEAN_Y_MAX:errors.append(f"{tag}: brighter than brief")
        if m["mean_abs_adjacent_y_tv_lowpass_max"]>AVG:errors.append(f"{tag}: frame-wide jump")
        if m["mean_abs_adjacent_y_tv_max"]>DETAIL_MAX:errors.append(f"{tag}: codec or texture reset")
        if m["large_change_fraction_max"]>SAT[1]:errors.append(f"{tag}: local bright jump")
        if m["longest_flat_hold_outside_fades"]>MAX_HOLD:errors.append(f"{tag}: visible source/codec hold")
    if not quick and result["encode_vs_lossless"]["p05_luma_ssim"]<SSIM_MIN:
        errors.append("bitrate crushed picture texture")
    for k,m in result["joins"].items():
        if m["lowpass_mean_abs_tv_y"]>AVG or m["mean_abs_tv_y"]>DETAIL_MAX or m["jump_area_fraction"]>SAT[1]:
            errors.append(f"{k}: unintended join jump")
    result["failed_gates"]=errors
    result["passed"]=not errors
    (out/f"{name}-film-qc.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("source",)},indent=2),flush=True)
    check(not errors,"QC gate failed: "+", ".join(errors))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("name",choices=sorted(SCENE))
    p.add_argument("--out",type=Path,default=Path("out"))
    p.add_argument("--input-dir",type=Path,default=Path("source"))
    p.add_argument("--quick",action="store_true",help="Skip SSIM versus lossless edit only.")
    a=p.parse_args()
    t=time.perf_counter()
    audit(a.name,a.out,a.input_dir,a.quick)
    print(f"{a.name} passed QA in {time.perf_counter()-t:.1f} s")
