"""Prepare + grade camera-recorded footage for one-hour sleep edits.

Provide the licensed original downloads separately (see sources.json). Do not
distribute the downloads, these silent stems, or the grading intermediates.
Publish only finished edited audiovisual work with the original soundtrack.
"""
import argparse
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import subprocess as sp
import time

HERE = Path(__file__).resolve().parent
FPS=60
TIMEBASE=60000
TOTAL=3600
WIDTH=1920
HEIGHT=1080
CANON=json.loads((HERE/"sources.json").read_text())
FF=["ffmpeg","-hide_banner","-loglevel","error","-y","-nostdin"]
PROBE=["ffprobe","-v","error"]
COLOR=["-color_range","tv","-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709"]
VUI="fullrange=off:colormatrix=bt709:transfer=bt709:colorprim=bt709"
MP4=["-movflags","+faststart","-video_track_timescale",str(TIMEBASE)]
SCENE={
    "rain": {
        "start": "0.500",
        "stretch": "30000/14400",
        "cycle_s": 25,
        "overlap_s": 5,
        "denoise": "1.5:1.15:2.25:1.50",
        "grade": "y='clip(16+5+0.83*(val-16)/(1+0.0048*(val-16)),16,118)':u='128+0.67*(val-128)+1':v='128+0.67*(val-128)'",
        "fade_in": 0,
        "fade_out": 12,
        "crf": 18,
        "maxrate": "2850k",
        "bufsize":"4600k",
    },
    "lake": {
        "start": "0.600",
        "stretch": "30000/20000",
        "cycle_s": 60,
        "overlap_s": 5,
        "denoise": "1.55:1.15:2.55:1.75",
        "grade": "y='clip(16+2+84*(1-exp(-0.0069*(val-16))),16,111)':u='128+0.53*(val-128)+2':v='128+0.57*(val-128)-1'",
        "fade_in": 0,
        "fade_out": 12,
        "crf": 19,
        "maxrate":"1500k",
        "bufsize":"4600k",
    }
}


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def check(x,m):
    if not x:
        raise ValueError(m)


def info(path):
    return json.loads(sp.check_output(PROBE+["-show_streams","-show_format","-of","json",str(path)]))


def video(path):
    return next(x for x in info(path)["streams"] if x["codec_type"]=="video")


def verify_source(name,original):
    src=Path(original)
    expected=CANON[name]
    check(sha(src)==expected["sha256"],f"original download hash for {name} changed, review source before reuse")
    v=video(src)
    check([v["width"],v["height"]]==expected["size"],"unexpected source resolution")
    check(Fraction(v["avg_frame_rate"])==Fraction(expected["source_fps"]),"unexpected source cadence")
    check(v.get("field_order")=="progressive","source is not progressive")
    check(all(v.get(t)=="bt709" for t in ("color_space","color_transfer","color_primaries"))
          and v.get("color_range")=="tv","source isn't studio-range BT.709")
    return v


def run(cmd):
    sp.run(cmd,check=True)


def shape(path,seconds):
    i=info(path); v=i["streams"][0]
    for k,a in (
        ("width",WIDTH),("height",HEIGHT),("sample_aspect_ratio","1:1"),
        ("pix_fmt","yuv420p"),("color_range","tv"),("color_space","bt709"),
        ("color_transfer","bt709"),("color_primaries","bt709"),
        ("codec_name","h264"),("avg_frame_rate",f"{FPS}/1"),("r_frame_rate",f"{FPS}/1"),
        ("duration_ts",TIMEBASE*seconds),("time_base",f"1/{TIMEBASE}"),
        ("start_pts",0),("nb_frames",str(seconds*FPS))):
        check(v.get(k)==a,f"{path.name}: {k}={v.get(k)} expected {a}")
    check(len(i["streams"])==1,"intermediate has an unexpected track")
    return v


def flatten(name,src,target,threads):
    cfg=SCENE[name]
    C,O=cfg["cycle_s"]*FPS,cfg["overlap_s"]*FPS
    grade=cfg["grade"]
    denoise=cfg["denoise"]
    stretch=cfg["stretch"]
    common=(
        "scale=1920:1080:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709:in_range=tv:out_range=tv,"
        f"hqdn3d={denoise},"
        f"setpts=({stretch})*(PTS-STARTPTS),"
        "framerate=fps=60:interp_start=0:interp_end=255:flags=0,"
        f"lutyuv={grade},setsar=1,format=yuv420p,settb=1/60,setpts=N")
    # Blending two tails of the same shot, never another point of view.
    # Cycle starts just beyond the head consumed by the blend.
    GRAPH=(
        f"[0:v]{common},split=3[body][head][tail];"
        f"[body]trim=start_frame={O}:end_frame={C},setpts=N[bodycut];"
        f"[head]trim=end_frame={O},setpts=N[headcut];"
        f"[tail]trim=start_frame={C}:end_frame={C+O},setpts=N[tailcut];"
        f"[tailcut][headcut]blend=all_expr='A+(B-A)*(1-cos(PI*T/{cfg['overlap_s']}))/2':shortest=1[roll];"
        "[bodycut][roll]concat=n=2:v=1:a=0[loop]")
    run(FF+["-threads",str(threads),"-filter_complex_threads","2","-ss",cfg["start"],"-i",str(src),
            "-filter_complex",GRAPH,"-map","[loop]","-an","-map_metadata","-1",
            "-map_chapters","-1","-frames:v",str(C),"-fps_mode","cfr","-r",str(FPS),*COLOR,
            "-c:v","libx264","-threads",str(threads),"-preset","ultrafast","-qp","0",
            "-x264-params",VUI,*MP4,str(target)])
    shape(target,cfg["cycle_s"])


def encode(name,flat,target,threads,variant,crf=None,rate=None,preset="fast"):
    cfg=SCENE[name]
    C=cfg["cycle_s"]*FPS
    vf=[]
    fade=None
    if variant=="intro" and cfg["fade_in"]:
        fade=f"fade=t=in:start_frame=0:nb_frames={cfg['fade_in']*FPS}:color=black"
    if variant=="outro":
        fade=f"fade=t=out:start_frame={C-cfg['fade_out']*FPS-1}:nb_frames={cfg['fade_out']*FPS}:color=black"
    if fade:
        # An 8-bit fade quantizes large dark regions simultaneously. Fade
        # in 16-bit YUV and apply ordered dither on the final 8-bit mapping.
        vf=["-vf",f"format=yuv420p16le,{fade},zscale=dither=ordered:rangein=limited:range=limited,format=yuv420p"]
    if variant=="outro":
        # The fade is the one non-repeated segment. Give this short passage a
        # separate fine, constant quantizer so the very dark ordered dither
        # survives without a final block-wide collapse to black. Keep the
        # profile, level, pixel format, VUI and timestamp scale unchanged.
        rate_control=["-qp","8"]
        quantizer="ipratio=1:pbratio=1:psy=0:aq-mode=0"
    else:
        rate_control=["-crf",str(cfg["crf"] if crf is None else crf),
                      "-maxrate",cfg["maxrate"] if rate is None else rate,"-bufsize",cfg["bufsize"]]
        quantizer="ipratio=1.015:pbratio=1.025:psy-rd=0.2:aq-mode=2:aq-strength=0.5"
    run(FF+["-threads",str(threads),"-filter_threads","2","-i",str(flat),*vf,
            "-map","0:v:0","-an","-map_metadata","-1","-map_chapters","-1",
            "-frames:v",str(C),"-r",str(FPS),"-fps_mode","cfr",
            "-c:v","libx264","-threads",str(threads),"-preset",preset,
            "-profile:v","high","-level:v","4.2","-pix_fmt","yuv420p",*COLOR,
            *rate_control,
            # One closed GOP per cycle, rather than causing a visual drop
            # in quality at periodic I-picture boundaries in the footage.
            "-g",str(C),"-keyint_min","60","-x264-params",
            f"{VUI}:scenecut=0:open-gop=0:{quantizer}",*MP4,str(target)])
    shape(target,cfg["cycle_s"])


def assemble(name,intro,closed,outro,folder):
    cfg=SCENE[name]; n=TOTAL//cfg["cycle_s"]
    check(n*cfg["cycle_s"]==TOTAL and n>=3,"cycle length cannot fill the hour")
    listing=folder/f"{name}-internal-segments.ffconcat"
    target=folder/f"{name}-film-60m-silent.mp4"
    sequence=[intro]+[closed]*(n-2)+[outro]
    check(all(p.parent==listing.parent and "'" not in p.name for p in sequence),"invalid sibling path")
    listing.write_text("ffconcat version 1.0\n"+
                       "".join(f"file '{p.name}'\nduration {cfg['cycle_s']}\n" for p in sequence),
                       encoding="utf-8")
    run(FF+["-f","concat","-safe","1","-i",str(listing),"-map","0:v:0","-an",
            "-map_metadata","-1","-map_chapters","-1","-c:v","copy",*MP4,str(target)])
    shape(target,TOTAL)
    return target


def render(name,original,folder,threads,stage,crf=None,rate=None):
    cfg=SCENE[name]
    start=time.perf_counter()
    source=verify_source(name,original)
    print(f"{name} verified source {source['width']}x{source['height']} {source['avg_frame_rate']} fps",flush=True)
    folder.mkdir(parents=True,exist_ok=True)
    flat=folder/f"{name}-flat.lossless.mp4"
    closed=folder/f"{name}-body.mp4"; intro=folder/f"{name}-intro.mp4"; outro=folder/f"{name}-outro.mp4"
    if stage in ("prep","all") or not flat.exists():
        from stabilize import flatten_temporal
        from repair_pulse import repair
        source_loop=folder/f"{name}-stitched.lossless.mp4"
        flatten(name,original,source_loop,threads)
        if name=="rain":
            exposed=folder/f"{name}-exposure.lossless.mp4"
            flatten_temporal(name,source_loop,exposed,threads)
            repair(name,exposed,flat,threads)
        else:
            flatten_temporal(name,source_loop,flat,threads)
        print(f"{name} flattened {flat.stat().st_size:,} bytes in {time.perf_counter()-start:.1f} s",flush=True)
    if stage=="prep":
        return
    for variant,p in (("body",closed),("intro",intro),("outro",outro)):
        if variant=="intro" and not cfg["fade_in"]:
            intro=closed
            continue
        encode(name,flat,p,threads,variant=variant,crf=crf,rate=rate)
        print(f"{name} {variant} {p.stat().st_size:,} bytes in {time.perf_counter()-start:.1f} s",flush=True)
        if stage=="body":
            return
    f=assemble(name,intro,closed,outro,folder)
    print(f"{f.name} {f.stat().st_size:,} bytes SHA-256 {sha(f)} after {time.perf_counter()-start:.1f} s",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("name",choices=sorted(SCENE))
    p.add_argument("--input-dir",type=Path,default=Path("source"))
    p.add_argument("--out",type=Path,default=Path("out"))
    p.add_argument("--threads",type=int,default=3)
    p.add_argument("--stage",choices=("prep","body","final","all"),default="all")
    p.add_argument("--crf",type=int)
    p.add_argument("--maxrate",type=str)
    o=p.parse_args()
    if not 1<=o.threads<=16: p.error("threads must be in 1–16")
    render(o.name,o.input_dir/CANON[o.name]["basename"],o.out,o.threads,o.stage,o.crf,o.maxrate)
