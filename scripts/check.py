"""Strict delivery check; no resampling, frame repair or content changes."""
import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import subprocess as sp
import tempfile

import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(*args):
    return sp.check_output(args, stdin=sp.DEVNULL)


def check(path, seconds=3600, max_mib=512):
    f = Path(path)
    size = f.stat().st_size
    require(f.is_file() and not f.is_symlink() and 0 < size < max_mib * 1024**2, "file type or size")
    info = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f))
    require("mp4" in info["format"]["format_name"].split(","), "container")
    v, a = info["streams"]
    require((v["codec_name"], v["width"], v["height"], v["pix_fmt"]) ==
            ("h264", 1920, 1080, "yuv420p"), "video format")
    require(all(v.get(k) == "bt709" for k in ("color_space", "color_transfer", "color_primaries")), "BT.709")
    require(v.get("sample_aspect_ratio", "1:1") in ("1:1", "N/A") and
            not any(x.get("rotation") for x in v.get("side_data_list", [])), "aspect or rotation")
    require(Fraction(v["avg_frame_rate"]) == Fraction(v["r_frame_rate"]) == 60, "frame rate")
    require((a["codec_name"], a["profile"], a["sample_rate"], a["channels"], a["channel_layout"]) ==
            ("aac", "LC", "48000", 2, "stereo"), "audio format")
    for s in (v, a):
        require(s["start_pts"] == 0 and s["duration_ts"] * Fraction(s["time_base"]) == seconds, "timeline")

    # B-frames may be in decode order. Check the whole set of presentation timestamps.
    pts = run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_packets",
              "-show_entries", "packet=pts", "-of", "default=nw=1:nk=1", f)
    times = np.array(pts.splitlines(), dtype=np.int64)
    tick = 1 / (60 * Fraction(v["time_base"]))
    require(tick.denominator == 1 and times.size == seconds * 60 and
            np.array_equal(np.sort(times), np.arange(times.size) * int(tick)), "video cadence")
    packets = run("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_packets",
                  "-show_entries", "packet=pts,duration", "-of", "compact=p=0:nk=1", f)
    audio_pts = np.array([x.split(b"|", 2)[:2] for x in packets.splitlines()
                          if x and x.split(b"|", 1)[0].lstrip(b"-").isdigit()], dtype=np.int64)
    require(Fraction(a["time_base"]) == Fraction(1, 48000) and
            np.array_equal(audio_pts[:, 0], np.arange(-1024, seconds * 48000, 1024)) and
            np.all(audio_pts[:, 1] == 1024), "audio gap, overlap or unexpected priming")
    # Count video frames after full decode, not from a container's advertised count.
    with tempfile.TemporaryFile() as progress:
        with sp.Popen(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-nostats", "-progress", "pipe:2",
                       "-i", f, "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "null", "/dev/null",
                       "-map", "0:a:0", "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1"],
                      stdout=sp.PIPE, stderr=progress) as proc:
            rms = []
            peak = 0.
            frames = 0
            while data := proc.stdout.read(48000 * 2 * 4):
                pcm = np.frombuffer(data, dtype="<f4").reshape(-1, 2)
                frames += len(pcm)
                require(np.isfinite(pcm).all(), "nonfinite audio")
                peak = max(peak, float(np.abs(pcm).max()))
                rms.append(np.mean(np.square(pcm), axis=0))
            result = proc.wait()
            progress.seek(0)
            log = progress.read().decode()
            require(result == 0 and "progress=end" in log, "decode failure: " + log[-400:])
            count = int([x[6:] for x in log.splitlines() if x.startswith("frame=")][-1])
    require(count == seconds * 60 and frames == seconds * 48000, "decoded frame or sample count")
    require(0 < peak < 1., "silence or clipped decoded samples")
    db = 10 * np.log10(np.maximum(1.e-15, np.asarray(rms)))
    ref = np.median(db[12:-30], axis=0)
    require(np.all(ref > -55) and np.all(ref < -14) and np.all(db[12:-30] > -85), "missing channel or median level outside bounds")
    require(np.all(db[0] < ref - 8.) and np.all(db[-1] < ref - 8.), "fade endpoints")
    spots = {}
    for sec in (0, 11, seconds // 2, seconds - 30, seconds - 1):
        rgb = run("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-ss", str(sec), "-i", f,
                  "-frames:v", "1", "-vf", "scale=320:180", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        require(len(rgb) == 320 * 180 * 3, "missing spot frame")
        spots[sec] = {"frame_sha256_320x180_rgb": hashlib.sha256(rgb).hexdigest(),
                      "mean_rgb_level": round(float(np.frombuffer(rgb, np.uint8).mean()), 2),
                      "rms_dbfs_lr": db[sec].astype(float).round(2).tolist()}
    return dict(file=f.name, bytes=size, seconds=seconds, decoded_video_frames=count,
                decoded_samples_per_channel=frames, video="H.264 1080p60 yuv420p BT.709",
                audio_kbps=round(int(a["bit_rate"]) / 1000, 1), audio="AAC-LC stereo 48 kHz",
                sample_peak_dbfs=round(float(20 * np.log10(peak)), 3), spots=spots)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--max-mib", type=int, choices=(512, 1900), default=512)
    p.add_argument("files", nargs="+")
    args = p.parse_args()
    for file in args.files:
        print(json.dumps(check(file, max_mib=args.max_mib), sort_keys=True), flush=True)
