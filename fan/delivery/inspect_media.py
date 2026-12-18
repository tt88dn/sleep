"""Audit the complete MP4 timelines and the decoded frame sequence without resampling."""
import argparse, hashlib, json, mmap, pathlib, re, subprocess, sys, time
from pathlib import Path

BASE=Path('delivery')
def media(preview):
    return BASE/('distant-fan-preview-24s.mp4' if preview else 'distant-fan-60min.mp4')

def identity(path):
    with path.open('rb') as f:
        return dict(filename=path.name,bytes=path.stat().st_size,sha256=hashlib.file_digest(f,'sha256').hexdigest())
def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
def save(out,data):
    tmp=out.with_suffix('.partial.json')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    tmp.replace(out)
def packets(path,kind):
    cmd=['ffprobe','-v','error','-select_streams',kind+':0','-show_entries','packet=pts,dts,duration,size,pos,flags','-of','csv=p=0',str(path)]
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True)
    for line in proc.stdout:
        a=line.strip().split(',')
        if not a[0]: continue
        yield (*map(int,a[:5]),a[5])
    assert proc.wait()==0
def video_timeline(path,sec):
    pts=[]; key=[]; cycles=[]; previous=-3000; n=0
    with path.open('rb') as fp,mmap.mmap(fp.fileno(),0,access=mmap.ACCESS_READ) as mapped:
        for p,d,span,size,pos,flags in packets(path,'v'):
            if not n%480: digest=hashlib.sha256()
            digest.update(mapped[pos:pos+size])
            if n%480==479:cycles.append(digest.hexdigest())
            assert span==1000 and d-previous==1000, (p,d,previous)
            previous=d
            if 'K' in flags:key.append(p//1000)
            assert p%1000==0
            pts.append(p)
            n+=1
    assert sorted(pts)==list(range(0,sec*60000,1000))
    assert key==list(range(0,sec*60,120)), key[:12]
    return dict(time_base='1/60000',packets=n,first_presentation_tick=min(pts),last_presentation_tick=max(pts),step=1000,
        all_sorted_pts_exact=True,all_dts_regular=True,all_packet_durations_exact=True,keyframes=len(key),closed_keyframe_interval_frames=120,
        eight_second_groups=len(cycles),unique_compressed_cycle_digests=len(set(cycles)),first_compressed_cycle_sha256=cycles[0])
def audio_timeline(path,sec):
    prime=None
    for n,(p,d,span,size,pos,flags) in enumerate(packets(path,'a')):
        assert p==d==(n-1)*1024 and span==1024,(n,p,d,span)
        if n==0:prime={'pts':p,'duration':span,'flags':flags}
    assert n*1024==48000*sec
    return dict(time_base='1/48000',packets_including_preroll=n+1,encoder_preroll=prime,all_packet_durations=1024,
        regular_pts_and_dts=True,first_presented_tick=0,last_presented_packet_tick=p,exclusive_end_tick=p+span)
def colors(path):
    trace=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-loglevel','info','-i',str(path),'-map','0:v:0','-c','copy','-bsf:v',
      'trace_headers','-frames:v','1','-f','null','-'],check=True,capture_output=True,text=True).stderr
    vui={k:int(re.search(r'\b'+k+r'\s+[01]+\s+=\s+(\d+)',trace).group(1)) for k in
         ['video_full_range_flag','colour_primaries','transfer_characteristics','matrix_coefficients']}
    with path.open('rb') as f: header=f.read(16384)
    i=header.index(b'colrnclx')
    value=header[i+8:i+15]
    assert list(vui.values())==[0,1,1,1] and value.hex()=='00010001000100', (vui,value)
    return dict(mp4_nclx_hex=value.hex(),h264_vui=vui,interpretation='SDR BT.709 limited, 8-bit YUV 4:2:0')
def decode(path,sec):
    start=time.monotonic()
    cmd=['ffmpeg','-v','error','-xerror','-err_detect','explode','-threads','7','-i',str(path),'-map','0:v:0','-an','-fps_mode','passthrough',
         '-c:v','rawvideo','-threads:v','2','-f','framecrc','-']
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True)
    n=0; checks=[]; mismatch=0; repeats=0; prev='';header=[]
    crc_text=hashlib.sha256()
    for line in proc.stdout:
        if line.startswith('#'):
            header.append(line.strip());continue
        a=[x.strip() for x in line.split(',')]
        pts,dts,duration,byte_count=map(int,a[1:5])
        assert pts==dts==n and duration==1 and byte_count==3110400, (n,line)
        value=a[5]
        crc_text.update((value+'\n').encode())
        if n<480:checks.append(value)
        elif value!=checks[n%480]: mismatch+=1
        if value==prev:repeats+=1
        prev=value
        n+=1
        if n%21600==0:print('Decoded',n,'frames of',sec*60,'elapsed',round(time.monotonic()-start,1),'s',flush=True)
    result=proc.wait()
    assert result==0 and n==sec*60 and '#tb 0: 1/60' in header,(n,result,header)
    assert repeats==0 and mismatch==0 and len(set(checks))==480,(repeats,mismatch,len(set(checks)))
    return dict(ffmpeg_status=result,decoded_frames=n,decoded_frame_size_bytes=3110400,decoded_bytes=n*3110400,
        decoded_time_base='1/60',first_pts=0,last_pts=n-1,all_decoded_pts_in_order=True,all_decoded_durations_ticks=1,
        adjacent_matching_checksums=repeats,unique_first_cycle_checksums=len(set(checks)),all_framecrc_mismatches_to_first_cycle=mismatch,
        every_internal_wrap_checked=sec//8-1,framecrc_text_sha256=crc_text.hexdigest(),
        method='Strict full native-resolution decode, no fps conversion. FFmpeg framecrc on every 4:2:0 frame. The summary hash covers each hex checksum followed by LF in display order.')
def run(preview):
    path=media(preview)
    key='preview' if preview else 'master'
    sec=24 if preview else 3600
    record=identity(path);print(record,flush=True)
    info=probe(path);v,a=info['streams'];fmt=info['format']
    assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['field_order'])==(1920,1080,'h264','yuv420p','progressive')
    assert v['r_frame_rate']==v['avg_frame_rate']=='60/1'
    assert v['color_range']=='tv' and v['color_transfer']==v['color_space']==v['color_primaries']=='bt709'
    assert v['time_base']=='1/60000' and v['duration_ts']==sec*60000 and int(v['nb_frames'])==sec*60
    if preview: assert record['bytes']<=18*1024**2
    else: assert v['sample_aspect_ratio']=='1:1' and v['display_aspect_ratio']=='16:9'
    assert a['time_base']=='1/48000' and a['duration_ts']==sec*48000
    assert (a['codec_name'],a['profile'],a['sample_rate'],a['channels'],a['channel_layout'])==('aac','LC','48000',2,'stereo')
    assert all(float(x['duration'])==sec and float(x['start_time'])==0. for x in (v,a,fmt))
    hdr={s['codec_type']:{k:x for k,x in s.items() if k not in ['tags','disposition']} for s in (v,a)}
    audit=dict(file=record,mux_duration_seconds=sec,streams=hdr,colors=colors(path),video_timeline=video_timeline(path,sec),
               audio_timeline=audio_timeline(path,sec),audio_video_end_delta_seconds=0)
    print('Packet audit',audit['video_timeline'],audit['audio_timeline'],flush=True)
    save(Path('visual',key+'-packets.json'),audit)
    audit['decode']=decode(path,sec)
    assert identity(path)==record
    audit['file_unchanged_at_end_of_scan']=True
    audit['status']='pass'
    save(BASE/(key+'-media.json'),audit)
    print(audit['decode'],flush=True)
if __name__=='__main__':run('--preview' in sys.argv)

