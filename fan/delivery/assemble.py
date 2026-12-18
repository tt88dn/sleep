"""Mux original continuous AAC with an integer number of closed video cycles."""
import argparse, subprocess, pathlib, hashlib, json

def assemble(preview):
    version='preview' if preview else 'master'
    count=3 if preview else 450
    sec=count*8
    src=pathlib.Path('visual/turn.mp4')
    sound=pathlib.Path('audio',version+'.m4a')
    dest=pathlib.Path('delivery','distant-fan-'+('preview-24s' if preview else '60min')+'.mp4')
    working=dest.with_suffix('.partial.mp4')
    assert not dest.exists(), 'Choose a fresh build directory or move the previously verified deliverable first'
    assert src.is_file() and sound.is_file()
    subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-xerror','-y','-stream_loop',str(count-1),
        '-i',str(src),'-i',str(sound),'-map','0:v:0','-map','1:a:0','-map_metadata','-1','-c','copy',
        *([] if preview else ['-aspect:v','16:9']),
        '-bsf:v','h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1'+('' if preview else ':sample_aspect_ratio=1/1'),
        '-video_track_timescale','60000','-color_range:v','tv','-colorspace:v','bt709','-color_primaries:v','bt709','-color_trc:v','bt709',
        '-metadata','title=The Distant Fan | '+('24-second preview' if preview else 'One hour'),
        '-metadata','comment=Film by Sergei Starostin via Pexels (30243431). Original synthesized stereo fan, stabilized and re-timed picture.',
        '-movflags','+faststart+write_colr',str(working)],check=True)
    p=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(working)]))
    v,a=p['streams']
    assert v['nb_frames']==str(sec*60) and v['avg_frame_rate']=='60/1' and v['color_range']=='tv',v
    assert v['color_primaries']==v['color_transfer']==v['color_space']=='bt709'
    assert float(v['duration'])==float(a['duration'])==float(p['format']['duration'])==sec,p
    assert a['profile']=='LC' and a['sample_rate']=='48000' and a['channels']==2
    if preview:assert working.stat().st_size<=18*2**20, working.stat()
    else: assert v['sample_aspect_ratio']=='1:1' and v['display_aspect_ratio']=='16:9'
    working.rename(dest)
    with dest.open('rb') as f:
        print(dest,dest.stat().st_size,hashlib.file_digest(f,'sha256').hexdigest(),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--preview',action='store_true')
    assemble(p.parse_args().preview)

