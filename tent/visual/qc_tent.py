"""Fail-closed picture QC for the licensed rain-under-canvas edit."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess as sp
import time
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.signal import fftconvolve
from render_tent import INFO,REG,FF,FPROBE,FPS,TS,TOTAL,CYCLE,OVERLAP,expect,digest,file_verify,source_verify

SW,SH=384,216
WANT=TOTAL*FPS
CHUNK=CYCLE*FPS
STEP=TS//FPS
LIMITS={"mean_display_luma_max":33.0,
        "adjacent_lowpass_mae_tv_y_max":.43,"adjacent_detail_mae_tv_y_max":1.10,
        "large_change_area_fraction_max":.009,"large_change_tv_code_threshold":18,
        "hold_frames_max":3,"body_luma_ssim_p05_min":.92,
        "distant_anchor_shift_p95_384px_max":2.1,"minimum_distant_anchors_per_view":4,
        "minimum_roof_fraction_at_top":.85,"minimum_roof_fraction_in_top_12_percent":.66}


def timeline(p):
    n=0
    groups=[]; start=None; pos=None; dts0=None; idrs=[]
    total=bytearray(WANT)
    cfg=FPROBE+["-show_packets","-show_entries","packet=pts,dts,duration,size,pos,flags","-of","csv=p=0",str(p)]
    with p.open("rb") as plane, sp.Popen(cfg,stdout=sp.PIPE) as s:
        for line in s.stdout:
            a=line.rstrip().split(b",")
            pts,dts,dur,size,off=map(int,a[:5])
            if dts0 is None:dts0=dts
            expect(pts%STEP==0 and 0<=pts//STEP<WANT and not total[pts//STEP] and dts==dts0+n*STEP and dur==STEP,
                   f"wrong CFR reorder at packet {n}")
            expect(pts//(CHUNK*STEP)==n//CHUNK,"reorder across closed cycle")
            expect(pos is None or off==pos,"noncontiguous compressed stream")
            if a[5].startswith(b"K"):idrs.append(pts//STEP)
            if n%CHUNK==0:
                expect(a[5].startswith(b"K") and pts==n*STEP,"missing key picture at repeat")
                start=off
            pos=off+size;total[pts//STEP]=1;n+=1
            if n%CHUNK==0:
                plane.seek(start);block=plane.read(pos-start)
                expect(len(block)==pos-start,"truncated repetition")
                groups.append(hashlib.sha256(block).hexdigest())
        expect(s.wait()==0,"packet scan failed")
    expect(n==WANT and sum(total)==WANT and len(groups)==TOTAL//CYCLE,"incomplete hour")
    expect(len(set(groups))==1,"body repetition mismatch")
    expect(max(np.diff(idrs))<=CHUNK,"seek gap exceeds one authored period")
    return {"packets":n,"presentations":sum(total),"pts_tick_step":STEP,"first_pts":0,"last_pts":(n-1)*STEP,
            "samples_per_period":CHUNK,"identical_steady_periods":len(groups),
            "repeat_payload_sha256":groups[0],"keyframes":len(idrs)}


def image_pair(a,b):
    z=b.astype("i2")-a
    delta=np.abs(z)
    s=np.abs(z.reshape(SH//4,4,SW//4,4).mean(axis=(1,3)))
    return (float(delta.mean()),float(s.mean()),float((delta>LIMITS["large_change_tv_code_threshold"]).mean()),
            int(np.count_nonzero(delta)))


def decoded(path,offset,seconds,role):
    frames=seconds*FPS
    delta=[];means=[];samples=[]
    previous=None;first=None
    hold=0; longest=0
    cmd=FF+["-xerror","-threads","2","-ss",str(offset),"-i",str(path),"-an","-filter_threads","2",
            "-vf","extractplanes=y,scale=384:216:flags=area:in_range=full:out_range=full","-frames:v",str(frames),
            "-fps_mode","passthrough","-f","rawvideo","-pix_fmt","gray","pipe:1"]
    S=SW*SH
    with sp.Popen(cmd,stdout=sp.PIPE) as p:
        for j in range(frames):
            b=p.stdout.read(S)
            expect(len(b)==S,f"short decode at {offset}s + {j} frames")
            a=np.frombuffer(b,"u1").reshape(SH,SW)
            means.append(float(a.mean()))
            if previous is None:
                first=a.copy()
            else:
                d=image_pair(previous,a);delta.append(d)
                if not d[3] and (role!="outro" or j<frames-12*FPS-2):hold+=1
                else:hold=0
                longest=max(longest,hold)
            if role=="body" and j%15==0:
                samples.append(a.copy())
            previous=a
        expect(p.wait()==0,"decoded scan failed")
    d=np.float64(delta)
    out={"frames_decoded":frames,"max_mean_display_y":float((np.max(means)-16)*255/219),
         "min_mean_display_y":float((np.min(means)-16)*255/219),
         "detail_delta_max":float(d[:,0].max()),"detail_delta_p99":float(np.percentile(d[:,0],99)),
         "detail_delta_median":float(np.median(d[:,0])),"lowpass_delta_max":float(d[:,1].max()),
         "large_change_fraction_max":float(d[:,2].max()),"max_hold_outside_fade":longest,
         "identical_adjacent_pairs_at_384px":int((d[:,3]==0).sum())}
    return out,first,previous,samples,d


def anchors(samples):
    R=np.float32(samples[len(samples)//2]);d0,d1=np.gradient(R)
    a=gaussian_filter(d0*d0,1.9); b=gaussian_filter(d0*d1,1.9); c=gaussian_filter(d1*d1,1.9)
    m=(a+c-np.sqrt((a-c)**2+4*b*b))/2
    m[:108]=0;m[-15:]=0;m[:,:24]=0;m[:,-24:]=0
    idx=np.argwhere((m==maximum_filter(m,size=20))&(m>.04))
    features=[]
    k=8;w=2*k+1
    for y,x in sorted(idx,key=lambda z:m[tuple(z)],reverse=True)[:16]:
        T=R[y-k:y+k+1,x-k:x+k+1].copy();T-=T.mean();d=float(np.linalg.norm(T))
        if d>10:
            features.append((x,y,T,d))
    expect(len(features)>=LIMITS["minimum_distant_anchors_per_view"],"insufficient stable far-scene texture")
    shifts=[];counts=[];roofs=[];roof_area=[]
    for p in samples:
        p=np.float32(p); measured=[]
        for x,y,T,d in features:
            a=p[y-k-5:y+k+6,x-k-5:x+k+6]
            ones=np.ones_like(T)
            P=fftconvolve(a,T[::-1,::-1],mode="valid")
            mean=fftconvolve(a,ones,mode="valid")
            mag=fftconvolve(a*a,ones,mode="valid")
            ncc=P/(d*np.sqrt(np.maximum(0,mag-mean**2/w**2)+1e-5))
            j,i=np.unravel_index(ncc.argmax(),ncc.shape)
            if ncc[j,i]>.76 and 0<i<ncc.shape[1]-1 and 0<j<ncc.shape[0]-1:
                measured.append((i-5,j-5))
        counts.append(len(measured))
        if measured:shifts.append(np.linalg.norm(np.median(np.float32(measured),axis=0)))
        else:shifts.append(99.)
        # Look for actual dark fabric touching the top, not arbitrary pixels
        # from the black fade-out. Sky remains over this TV Y' threshold.
        roofs.append(float((p[0,:]<43).mean()))
        roof_area.append(float((p[:round(.12*SH),:]<42).mean()))
    return {"sampled_body_views":len(samples),"candidate_anchors":len(features),"inlier_anchors_min":min(counts),
            "median_anchor_shift_384px":float(np.median(shifts)),"p95_anchor_shift_384px":float(np.percentile(shifts,95)),
            "max_anchor_shift_384px":float(max(shifts)),"minimum_top_roof_coverage":min(roofs),
            "minimum_top_12pct_roof_area":min(roof_area),
            "source_registration":{k:v for k,v in REG.items() if k!="matrices"}}


def detail(out):
    # Sample every second picture against the exact stabilized closed edit.
    x=out/"tent-flat.lossless.mp4"; y=out/"tent-body.mp4"
    graph=("[0:v]select=not(mod(n\\,2)),scale=960:540:flags=area,setpts=N/30/TB[a];"
           "[1:v]select=not(mod(n\\,2)),scale=960:540:flags=area,setpts=N/30/TB[b];"
           "[a][b]ssim=stats_file=-:shortest=1")
    log=sp.check_output(FF+["-threads","2","-i",str(x),"-threads","2","-i",str(y),"-an","-filter_complex_threads","2",
                            "-filter_complex",graph,"-f","null","-"],text=True)
    a=[float(r.split("Y:")[1].split()[0]) for r in log.splitlines() if r.startswith("n:")]
    expect(len(a)==CHUNK//2,"encode/source SSIM alignment failed")
    return {"samples_compared":len(a),"mean_luma_ssim":float(np.mean(a)),"p05_luma_ssim":float(np.percentile(a,5)),
            "min_luma_ssim":float(np.min(a))}


def audit(source,out):
    source_verify(source)
    path=out/"tent-film-60m-silent.mp4"
    v=file_verify(path,WANT)
    result={"source":INFO,"source_sha256":digest(source),"scope":"Actual video only before audio mux. Every presentation timestamp and repeated compressed payload checked; a full independent cycle and actual joins decoded. No full-hour human playback claimed.",
            "not_native_60":True,"master_sha256":digest(path),"bytes":path.stat().st_size,"codec":v["codec_name"],
            "profile":v["profile"],"pix_fmt":v["pix_fmt"],"primaries":v["color_primaries"],
            "transfer":v["color_transfer"],"matrix":v["color_space"],"range":v["color_range"],
            "width":v["width"],"height":v["height"],"fps":v["avg_frame_rate"],"duration_s":TOTAL,"limits":LIMITS}
    result["timeline"]=timeline(path)
    body,first,last,samples,_=decoded(path,CYCLE,CYCLE,"body")
    last,u,v,_,_=decoded(path,TOTAL-1,1,"last")
    intro,a,b,_,_=decoded(path,0,1,"intro")
    result["picture"]={"opening":intro,"body":body,"ending":last}
    joins={}
    for key,t in (("opening-to-body",CYCLE),("body-to-body",2*CYCLE),("before-last-repeat",TOTAL-CYCLE)):
        _,_,_,_,delta=decoded(path,t-1,2,"join")
        joins[key]={"detail_delta":float(delta[FPS-1,0]),"lowpass_delta":float(delta[FPS-1,1]),
                    "large_jump_area":float(delta[FPS-1,2])}
    result["joins"]=joins
    result["registration_and_visibility"]=anchors(samples)
    result["encode_fidelity"]=detail(out)
    fails=[]; l=LIMITS
    for tag,s in result["picture"].items():
        if s["max_mean_display_y"]>l["mean_display_luma_max"]:fails.append(f"{tag}: overly bright")
        if s["lowpass_delta_max"]>l["adjacent_lowpass_mae_tv_y_max"]:fails.append(f"{tag}: frame-wide brightness jump")
        if s["detail_delta_max"]>l["adjacent_detail_mae_tv_y_max"]:fails.append(f"{tag}: codec texture jump")
        if s["large_change_fraction_max"]>l["large_change_area_fraction_max"]:fails.append(f"{tag}: local bright change")
        if s["max_hold_outside_fade"]>l["hold_frames_max"]:fails.append(f"{tag}: quantized / frozen motion")
    for tag,s in joins.items():
        if s["lowpass_delta"]>l["adjacent_lowpass_mae_tv_y_max"] or s["detail_delta"]>l["adjacent_detail_mae_tv_y_max"] or s["large_jump_area"]>l["large_change_area_fraction_max"]:
            fails.append(f"{tag}: join did not carry picture continuity")
    g=result["registration_and_visibility"]
    if g["inlier_anchors_min"]<l["minimum_distant_anchors_per_view"] or g["p95_anchor_shift_384px"]>l["distant_anchor_shift_p95_384px_max"]:
        fails.append("insufficient evidence of a stable distant landscape")
    if g["minimum_top_roof_coverage"]<l["minimum_roof_fraction_at_top"] or g["minimum_top_12pct_roof_area"]<l["minimum_roof_fraction_in_top_12_percent"]:
        fails.append("the tent canopy left the shot")
    if result["encode_fidelity"]["p05_luma_ssim"]<l["body_luma_ssim_p05_min"]:
        fails.append("encode lost too much detail")
    result["failed_gates"]=fails; result["passed"]=not fails
    (out/"tent-film-qc.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2),flush=True)
    expect(not fails,"picture gates failed: "+", ".join(fails))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,default=Path("source")/INFO["filename"])
    p.add_argument("--out",type=Path,default=Path("out"))
    a=p.parse_args();t=time.perf_counter()
    audit(a.source,a.out)
    print(f"all visual checks PASS ({time.perf_counter()-t:.1f}s)")
