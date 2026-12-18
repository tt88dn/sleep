"""Exercise limited-range code values through the actual video encoder, VUI and MP4 mux."""
from inspect_media import *
import numpy as np
sys.path.insert(0,'visual')
import work
levels=[16,20,24,32,48,64,96,128,160,200,220,235]
class Plate:
    def __init__(self):
        y=np.repeat(np.array(levels,dtype='u1'),160)
        self.data=np.concatenate((np.tile(y,1080),np.full(1920*540,128,'u1')))
    def frame(self,n):return self.data
def measure():
    work.OUT=Path('visual/gray-encoder.mp4')
    work.FRAMES=12
    work.Finish.render(Plate())
    target=Path('visual/gray-reference-mux.mp4')
    subprocess.run(['ffmpeg','-v','error','-xerror','-y','-i',str(work.OUT),'-map','0:v:0','-c','copy','-aspect:v','16:9','-bsf:v',
      'h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:sample_aspect_ratio=1/1',
      '-video_track_timescale','60000','-color_range:v','tv','-colorspace:v','bt709','-color_primaries:v','bt709','-color_trc:v','bt709',
      '-movflags','+faststart+write_colr',str(target)],check=True)
    b=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(target),'-f','rawvideo','-pix_fmt','yuv420p','-']),dtype='u1').reshape(12,-1)
    y=b[:,:1920*1080].reshape(12,1080,12,160)
    uv=b[:,1920*1080:]
    results=[]
    for j,k in enumerate(levels):
        p=y[:,20:-20,j,18:-18]
        results.append(dict(input_y=k,output_median=float(np.median(p)),output_min=int(p.min()),output_max=int(p.max())))
        assert abs(np.median(p)-k)<=1
    assert np.max(np.abs(uv.astype('i')-128))<=1
    checks={flag:colors(media(flag=='preview')) for flag in ('preview','master')}
    data={'files':{tag:identity(media(tag=='preview')) for tag in ['preview','master']},
        'color_path':'Input and output are limited-range YUV. Resizing specifies TV in and TV out. Grade in YUV code space. No full-to-limited or limited-to-full production conversion. Headers expressly describe BT.709 limited.',
        'test':'As a further control, feed a legal YUV420p grayscale step chart after the creative grade into the same encoder and master metadata path. Decode 12 frames. Test inside each patch and require the median to be within one code of the input. This test does not bypass the separate header inspection of both deliverables.',
        'mux_headers':checks,'plate_headers':colors(target),'plate_manifest':identity(target),'measurements':results,
        'minimum_and_maximum_chroma':[int(uv.min()),int(uv.max())],'status':'pass'}
    save(BASE/'gray-check.json',data)
    print(results,flush=True)
if __name__=='__main__':measure()

