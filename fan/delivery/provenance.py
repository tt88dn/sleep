"""Verify Pexels file identity and timing. The fallback is optional for a new build."""
from inspect_media import *
SOURCES=[
  {'id':30243431,'selected':True,'title':'Rustic Wooden Ceiling Fan in Motion','by':'Sergei Starostin','published':'2025-01-15',
   'listing':'https://www.pexels.com/video/rustic-wooden-ceiling-fan-in-motion-30243431/',
   'download':'https://www.pexels.com/download/video/30243431/',
   'effective_url':'https://videos.pexels.com/video-files/30243431/12966130_3840_2160_30fps.mp4',
   'listing_seconds':39,'listing_fps':29.97,'required_sha256':'e321f73f336f2f7c4e9c7b1d470562e167078d32b3ad55cbf4ce349f80df76c9',
   'decision':'The early wide shot keeps the shaft, timber and moving blades in view. Exclude the later push-in. The cool shadows and warm wood remain visible after grading.'},
  {'id':36989627,'selected':False,'title':'Moody Indoor View of Window with Blowing Curtain','by':'Kadir Altıntaş','published':'2026-04-08',
   'listing':'https://www.pexels.com/video/moody-indoor-view-of-window-with-blowing-curtain-36989627/',
   'download':'https://www.pexels.com/download/video/36989627/',
   'effective_url':'https://videos.pexels.com/video-files/36989627/15669850_3840_2160_25fps.mp4',
   'listing_seconds':21,'listing_fps':25,'required_sha256':'78070bb96a9b0731e21c2e1ec8ef1cd7a3721773f1da4e8fbff18f0a9cf954fc',
   'decision':'Screened as an alternative. Window and kitchen details attracted attention while the fan footage retained smooth blade motion. No curtain footage enters either edit.'}]
def scan():
    records=[]
    for facts in SOURCES:
        src=Path('visual',str(facts['id'])+'.mp4')
        if not facts['selected'] and not src.exists():continue
        isrc=identity(src)
        assert isrc['sha256']==facts['required_sha256']
        result=probe(src); v=result['streams'][0]
        assert len(result['streams'])==1 and v['codec_type']=='video'
        pts=[];spans=set()
        for p,d,span,size,pos,flags in packets(src,'v'):
            pts.append(p);spans.add(span)
        assert len(spans)==1
        step=spans.pop()
        assert sorted(pts)==list(range(0,v['duration_ts'],step))
        pixel={k:v.get(k) for k in ['width','height','codec_name','pix_fmt','r_frame_rate','avg_frame_rate','duration','duration_ts','time_base','color_range','color_space','color_transfer','color_primaries','sample_aspect_ratio','display_aspect_ratio']}
        pixel.update(video_packet_count=len(pts),unique_sorted_pts=len(set(pts)),fixed_duration_ticks=step,all_presentation_times_regular=True,has_audio=False)
        assert (pixel['width'],pixel['height'])==(3840,2160)
        records.append(dict(**facts,file=isrc,probe=pixel))
    record={'checked_utc_date':'2026-12-18','sources':records,'license_name':'Pexels License','license_url':'https://www.pexels.com/license/',
      'terms_url':'https://www.pexels.com/terms-of-service/','terms_version_seen':'2026-10-20','sections':[5,6],
      'use':'Edited audiovisual work combining retimed, registered recorded picture with a new hour-long synthesized stereo sound design. Attribution retained. No standalone stock in the handoff package.',
      'source_limit':'Publisher listing, CDN file, checksum and presentation timestamps establish the supplied media. Camera originals and sensor timing were unavailable. No assertion about acquisition cadence or physical rotation.',
      'credit':'Footage by Sergei Starostin via Pexels, clip 30243431. Original stereo sound design and edit for The Distant Fan.'}
    save(BASE/'footage.json',record)
    print([(r['id'],r['probe']['avg_frame_rate'],r['probe']['video_packet_count']) for r in records])
if __name__=='__main__':scan()

