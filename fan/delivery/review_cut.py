"""Generate a private, annotated side-by-side review from the two actual media streams."""
from inspect_media import *
sys.path.insert(0,'visual')
from register import SRC, cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import math
def decoder(path,start,n):
    return subprocess.Popen(['ffmpeg','-v','error','-xerror','-threads','3','-ss',str(start),'-i',str(path),'-an','-filter_threads','1',
        '-vf','scale=640:360:flags=area:in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24','-frames:v',str(n),
        '-fps_mode','passthrough','-f','rawvideo','-'],stdout=subprocess.PIPE)
def getframe(proc):
    return np.frombuffer(proc.stdout.read(640*360*3),dtype='uint8').reshape(360,640,3)
def font(size,bold=False,mono=False):
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('Mono' if mono else '')+('-Bold' if bold else '')+'.ttf',size)
def main():
    source=decoder(SRC,0,300); edit=decoder(media(False),10,600)
    outfile=Path('visual/private-blade-review-10-20s.mp4')
    p=subprocess.Popen(['ffmpeg','-y','-v','error','-nostdin','-xerror','-f','rawvideo','-pix_fmt','rgb24','-s','1344x548','-r','60','-i','-',
      '-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1',
      '-c:v','libx264','-threads','3','-preset','veryfast','-crf','17','-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv',
      '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-movflags','+faststart',str(outfile)],stdin=subprocess.PIPE)
    dark=(13,19,26);text=(237,236,228);gold=(232,184,119);mint=(131,206,193);soft=(162,175,186)
    fixed=Image.new('RGB',(1344,548),dark)
    d=ImageDraw.Draw(fixed)
    medium=font(18,True);small=font(15);mono=font(15,False,True)
    d.text((24,14),'01    FILMED SOURCE',fill=gold,font=medium)
    d.text((680,14),'02    GRADED MASTER',fill=mint,font=medium)
    d.text((24,43),'Sergei Starostin via Pexels   /   30000/1001 fps   /   near-native speed',fill=soft,font=small)
    d.text((680,43),'60 fps   /   re-timed forward   /   wrap at 16.000 s',fill=soft,font=small)
    d.text((24,494),'Outer blade band',fill=text,font=medium)
    d.text((24,520),'The brackets locate the measured region. The two timelines use different playback speeds.',fill=soft,font=small)
    d.text((1319,522),'PRIVATE REVIEW',fill=soft,font=font(12,True),anchor='ra')
    fixed=np.array(fixed)
    for k in range(600):
        source_index=k//2
        if k%2==0:left=getframe(source)
        right=getframe(edit)
        canvas=fixed.copy()
        for start,pic,cx,cy,color in [(24,left,349,186,gold),(680,right,355,192,mint)]:
            canvas[77:437,start:start+640]=pic
            for r in (115,202):
                for t in range(0,360,45):
                    cv.ellipse(canvas,(start+cx,77+cy),(r,round(r*.46)),-17.762,t-3,t+3,color,1,cv.LINE_AA)
        img=Image.fromarray(canvas)
        d=ImageDraw.Draw(img)
        d.text((24,449),f'Frame {source_index:04d}    {source_index*1001/30000:06.3f} s',font=mono,fill=text)
        d.text((680,449),f'Frame {600+k:04d}    {10+k/60:06.3f} s',font=mono,fill=text)
        if 330<=k<390:d.text((1320,447),'WRAP AT FRAME 0960',font=font(15,True),fill=mint,anchor='ra')
        d.line((24,480,1320,480),fill=(55,67,79),width=3)
        d.line((24,480,24+round(1296*k/600),480),fill=mint,width=3)
        d.line((802,475,802,485),fill=gold,width=3)
        p.stdin.write(img.tobytes())
        if k in [120,359,360,361,440]:img.save('visual/check-'+str(600+k)+'.jpg',quality=96,subsampling=0)
    p.stdin.close()
    assert p.wait()==0 and source.wait()==0 and edit.wait()==0
    data=probe(outfile)['streams'][0]
    assert int(data['nb_frames'])==600 and float(data['duration'])==10.
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(outfile),'-f','null','-'],check=True)
    record=dict(file=identity(outfile),purpose='Private visual inspection only. Keep outside public releases and repositories.',
          source=identity(SRC),master=identity(media(False)),frames=600,seconds=10,source_file_rate='30000/1001',
          guide='Left shows the first 300 native file frames twice each on a 60 Hz review timeline, a 0.1% speed adjustment. Right shows unchanged frame times 600–1199 from the master. The marker is frame 960. This silent review overlay is absent from both deliverables.')
    save(Path('visual/private-review.json'),record)
    print(record)
if __name__=='__main__':main()

