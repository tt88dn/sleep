"""A measured two-turn edit. Build an exposure from the filmed motion, with no reversal."""
from register import *
import math, os
from functools import lru_cache
FRAMES=480
FADE=41.
T0=23.
LENGTH=128.26
SIGMA=.80
OUT=Path('visual/turn.mp4')

class Finish:
    def __init__(self):
        self.orig=np.memmap(START,'u1',mode='r').reshape(-1,W*H*3//2)
        self.fields=np.load('visual/camera.npy')
        self.grid=[np.indices((1080//s,1920//s),dtype='f')[::-1].transpose(1,2,0).copy()+np.float32([160/s,72/s]) for s in (1,2)]
        # Pull the bright window edge out of frame. Cool shadows, low amber mids.
        y,x=np.mgrid[-1:1:1080j,-1:1:1920j].astype('f')
        edge=np.clip(.49*x*x+.5*y*y,0,1)
        self.falloff=(1-.29*edge**1.35)
        self.uvfall=cv.resize(self.falloff,(960,540),interpolation=cv.INTER_AREA)
        l=np.maximum(0,np.arange(256,dtype='f')-16)
        self.tone=np.clip(1.5+(.585*l+.0035*l*l)/(1.+.0055*l),0,85)
        self.tone=np.minimum(self.tone,39+(self.tone-39)*.70).astype('f')
        # Ordered, static sub-code dither is added immediately before rounding to 8-bit.
        rnd=np.random.default_rng(1228)
        dither=rnd.random((1080,1920),dtype='f')
        self.dither=(dither-.5)*.78
        self.align_overlap()
    def align_overlap(self):
        # Solve only for residual position differences in the forward overlap.
        # A displacement for a filmed pair is measured in both directions.
        steady=np.load('visual/steady.npy',mmap_mode="r")
        def proxy(time):
            i=math.floor(time)
            a=np.arange(i-2,i+4)
            vals=np.exp(-.5*((a-time)/SIGMA)**2)
            pic=np.sum(steady[a]*(vals/vals.sum()).astype('f')[:,None,None],axis=0)
            return np.rint(np.clip((pic-16)*2.85,0,255)).astype('uint8')
        dis=cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM)
        for t in range(-3,int(FADE)+5):
            i=int(T0+t)
            j=round(i+LENGTH)
            b1,b2=proxy(i),proxy(i+LENGTH)
            phase=.5-.5*math.cos(math.pi*np.clip(t/FADE,0,1))
            for index,weight,p,q in [(i,1.-phase,b1,b2),(j,phase,b2,b1)]:
                field=dis.calc(p,q,None)
                corr=np.zeros((360,640,2),'f')
                corr[24:324,65:601]=np.clip(field,-12,12)
                corr=cv.resize(corr,(80,45),interpolation=cv.INTER_AREA)
                self.fields[index]-=weight*cv.GaussianBlur(corr,(0,0),.72)
    @lru_cache(maxsize=18)
    def registered(self,i):
        src=self.orig[i]
        planes=[p.reshape(H//s,W//s) for s,p in zip((1,2,2),np.split(src,[W*H,W*H*5//4]))]
        xy=[]
        for s,g in zip((1,2),self.grid):
            f=cv.resize(self.fields[i],(W//s,H//s),interpolation=cv.INTER_CUBIC)
            f=f[72//s:1152//s,160//s:2080//s,:]
            coords=g+f*(3.5/s)
            assert coords.min()>=2 and coords[:,:,0].max()<W//s-2 and coords[:,:,1].max()<H//s-2
            xy.append(cv.convertMaps(coords,None,cv.CV_16SC2))
        result=[]
        for k,a in enumerate(planes):
            b=cv.remap(a,*xy[int(k>0)],cv.INTER_CUBIC)
            if k==0:
                result.append(cv.LUT(b,self.tone))
            else:
                result.append((b.astype('f')-128.))
        return np.concatenate([x.ravel() for x in result])
    def weights(self,n):
        t=(n%FRAMES)/FRAMES*LENGTH
        # Smooth, forward-only overlap, ending before a new cycle starts.
        a=.5-.5*math.cos(math.pi*min(1.,t/FADE))
        w={}
        for tt,alpha in [(t+T0,a),(t+T0+LENGTH,1-a)]:
            if alpha<=0:continue
            j=math.floor(tt)
            r={k:math.exp(-.5*((k-tt)/SIGMA)**2) for k in range(j-3,j+5)}
            total=sum(r.values())
            for k,v in r.items():
                if v*alpha>1e-5:w[k]=v*alpha/total
        return w
    def frame(self,n):
        w=self.weights(n)
        im=None
        for i,v in w.items():
            sample=self.registered(i)
            if im is None:im=sample*v
            else:cv.addWeighted(im,1.,sample,v,0.,dst=im)
        y,u,v=np.split(im,[1920*1080,1920*1080*5//4])
        y=y.reshape(1080,1920)
        u=u.reshape(540,960)
        v=v.reshape(540,960)
        y*=self.falloff
        luma=cv.resize(y,(960,540),interpolation=cv.INTER_AREA)
        warm=np.clip((luma-5.)/32.,0,1)
        u*=self.uvfall*(.165+.21*warm)
        v*=self.uvfall*(.142+.25*warm)
        u+=131.8-1.8*warm
        v+=126.0+1.3*warm
        y+=16+self.dither
        np.rint(im,out=im)
        return im.astype('uint8')
    def sample(self,frames,out):
        cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-s','1920x1080','-pixel_format','yuv420p','-color_range','tv','-colorspace','bt709','-framerate','60','-i','pipe:0','-vf','scale=720:405:in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24,tile=2x'+str((len(frames)+1)//2),'-frames:v','1',out]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
            for i in frames:
                f=self.frame(i)
                print(i, np.percentile(f[:1920*1080],[0,1,5,50,90,99,100]),flush=True)
                pipe.stdin.write(f.tobytes())
            pipe.stdin.close()
            assert pipe.wait()==0
    def render(self):
        cmd=['ffmpeg','-y','-v','error','-xerror','-nostdin','-f','rawvideo','-s','1920x1080','-pixel_format','yuv420p','-color_range','tv','-colorspace','bt709','-framerate','60','-i','pipe:0','-an',
        '-c:v','libx264','-threads','6','-preset','slow','-crf','15','-pix_fmt','yuv420p','-profile:v','high','-level:v','4.2',
        '-x264-params','keyint=120:min-keyint=120:scenecut=0:open-gop=0:aq-mode=3:aq-strength=0.80:deblock=-1,-1:ref=4:bframes=4:b-pyramid=normal',
        '-video_track_timescale','60000','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(OUT)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
            for i in range(FRAMES):
                if i%60==0:print(f'Exposing {i}/{FRAMES}',flush=True)
                pipe.stdin.write(self.frame(i).tobytes())
            pipe.stdin.close()
            assert pipe.wait()==0
        print('Encoded',OUT,OUT.stat().st_size,flush=True)
if __name__=='__main__':
    validate()
    if not Path('visual/camera.npy').exists():measure()
    obj=Finish()
    if '--test' in sys.argv:obj.sample([0,18,39,60,80,99],'visual/grade.png')
    else:obj.render()
