"""Compare the real source and the actual published-format mux over a ten-second motion window."""
from inspect_media import *
from inspect_audio import stats, f
import numpy as np
from scipy import fft
sys.path.insert(0,'visual')
import work
from register import SRC,P,cv

def read_roi(path):
    # Area reduction is purely a measurement step. Preserve Y code values.
    cmd=['ffmpeg','-v','error','-xerror','-threads','4','-ss','10','-i',str(path),'-frames:v','600','-filter_threads','1',
         '-vf','scale=640:360:flags=area:in_range=tv:out_range=tv,format=yuv420p,extractplanes=y','-fps_mode','passthrough','-f','rawvideo','-']
    return np.frombuffer(subprocess.check_output(cmd),dtype='u1').reshape(600,360,640)

def ring(v,cx,cy,r1,r2):
    t=np.linspace(0,2*np.pi,360,endpoint=False)[:,None]
    r=np.linspace(r1,r2,18)[None,:]
    ratio=.46; phi=.31
    xx=cx+r*np.cos(t)*np.cos(phi)-r*ratio*np.sin(t)*np.sin(phi)
    yy=cy-r*np.cos(t)*np.sin(phi)-r*ratio*np.sin(t)*np.cos(phi)
    return v[:,np.rint(yy).astype('i'),np.rint(xx).astype('i')].astype('f')
def phase(q):
    t=np.linspace(0,2*np.pi,360,endpoint=False)
    y=q.mean(axis=2,dtype='d')
    y=(y-np.median(y,axis=0))/np.maximum(y.std(axis=0),2)
    z=y@np.exp(3j*t)
    return np.unwrap(np.angle(z))*180/(3*np.pi)
def motion(v,cx,cy,fps,offset):
    q=ring(v,cx,cy,115,202)
    theta=phase(q); d=np.diff(theta)
    y=np.mean(q,axis=(1,2))
    whole=np.mean(v,axis=(1,2))
    change=np.abs(np.diff(q,axis=0))
    mad=change.mean(axis=(1,2))
    local95=np.percentile(change,95,axis=(1,2))
    movie=q.reshape(len(q),-1)[:,::3]
    ac=(movie-movie.mean(axis=0))*np.hanning(len(movie))[:,None]
    p=(np.abs(fft.rfft(ac,axis=0))**2).mean(axis=1)
    hz=fft.rfftfreq(len(q),1/fps)
    peak_hz=f(hz[1+np.argmax(p[1:])])
    spec={str(hz0)+'hz_up_pct':f(100*np.sum(p[hz>=hz0])/np.sum(p[1:])) for hz0 in [5.,8.,12.]}
    sy={}
    for lo,hi in [(100,155),(108,189),(115,202),(64,210),(55,85)]:
        temp=np.diff(phase(ring(v,cx,cy,lo,hi)))
        sy[f'{lo}-{hi}']={'negative_or_zero_steps':int(np.sum(temp<=0)),'degrees_per_frame':stats(temp)}
    result={'frame_count':len(v),'tested_step_count':len(v)-1,'nominal_fps':fps,'from_seconds':offset,'center_xy':[cx,cy],
       'degrees_per_sample_proxy':stats(d),'nonpositive_outer_steps':int((d<=0).sum()),
       'apparent_degrees_traversed':f(theta[-1]-theta[0]),'apparent_blade_pass_hz':f((theta[-1]-theta[0])*fps/(len(d)*120)),
       'dominant_temporal_bin_hz':peak_hz,'temporal_luma_energy':spec,'blade_Y':stats(q),'blade_mean_Y':stats(y),
       'absolute_mean_blade_Y_step':stats(np.abs(np.diff(y))),'whole_frame_mean_Y':stats(whole),
       'absolute_whole_frame_mean_Y_step':stats(abs(np.diff(whole))),
       'blade_mean_absolute_pixel_delta':stats(mad),'blade_pixel_delta_p95_per_frame':stats(local95),
       'sensitivity_by_ring':sy}
    if offset==10:
        k=359  # Picture changes from output frame 959 to 960, i.e. the 16 s wrap.
        result['wrap']={'seconds':16,'before_after_frames':[959,960],'phase_step_degrees_proxy':f(d[k]),'mean_absolute_blade_pixel_delta':f(mad[k]),
            'p95_absolute_blade_pixel_delta':f(local95[k]),'absolute_mean_blade_Y_step':f(abs(y[k+1]-y[k])),
            'absolute_whole_frame_mean_Y_step':f(abs(whole[k+1]-whole[k])),
            'ratio_vs_median_blade_delta':f(mad[k]/np.median(mad)),
            'phase_steps_5_before_through_5_after':list(map(f,d[k-5:k+6])),
            'blade_deltas_5_before_through_5_after':list(map(f,mad[k-5:k+6]))}
        assert d[k]>0 and mad[k]<np.percentile(mad,99)*1.15
    return result,theta

def analysis():
    work.validate()
    a=np.memmap(P,'u1',mode='r').reshape(-1,360,640)[:300]
    master=read_roi(media(False)); preview=read_roi(media(True))
    assert np.array_equal(master,preview)
    digest=hashlib.sha256(master.tobytes()).hexdigest()
    s,ph_src=motion(a,349,186,30000/1001,0)
    m,ph_out=motion(master,355,192,60,10)
    obj=object.__new__(work.Finish)
    src_z=np.exp(3j*np.deg2rad(ph_src))
    est=[]
    for n in range(600,1200):
        weights=obj.weights(n)
        est.append(sum(src_z[i]*alpha for i,alpha in weights.items()))
    residual=np.exp(3j*np.deg2rad(ph_out))/np.array(est)
    raw=np.rad2deg(np.angle(residual))/3
    errors=raw-np.median(raw)
    assert not (m['nonpositive_outer_steps'] or s['nonpositive_outer_steps'])
    assert m['temporal_luma_energy']['8.0hz_up_pct'] < s['temporal_luma_energy']['8.0hz_up_pct']
    report={'files':{k:identity(v) for k,v in [('source',SRC),('preview',media(True)),('master',media(False))]},
        'comparison':{'source':'First 300 decoded native file frames, 0 through 9.9766 seconds, including all frames contributing to the edit.',
            'mux':'Frames 600 through 1199, [10,20) s including the wrap at 16 s and the forward overlap through about 18.56 s.',
            'matching_masters':'All 600 downscaled luma planes are byte identical for preview and master. The digest covers their 640 × 360 limited-range Y planes in order.',
            'downscaled_Y_sha256':digest,
            'method':'At 640 × 360 sample 360 directions and 18 radii across an ellipse with axis ratio 0.46 and major axis tilted 0.31 radians. Use radii 115 through 202 pixels for the outer blade. Subtract the temporal median at each angle and normalize by temporal deviation with a floor of two codes. Unwrap the phase of the third angular Fourier harmonic and divide by three. Compute temporal power per sampled position using a Hann window. Per-step changes are at each file’s native cadence.',
            'limits':'The phase tracks appearance in sampled film. It cannot identify sensor frame rate, physical RPM, shutter, direction before sampling, or undo aliasing. Radial angles are approximate under perspective. The near-hub ring includes hardware and almost uniform surfaces. Some near-hub proxy steps go backwards in both files, so that ring is unsuitable for tracking the moving blade. Reported separately for sensitivity. No claim of flicker safety.',
            'source_phase_mapping':'At each output sample, apply the actual temporal exposure and overlap weights to the threefold source phase, then subtract a constant median offset from the difference to the output proxy.',
            'source_to_edit_absolute_phase_error_degrees':stats(np.abs(errors))},
        'source':s,'export':m,'status':'pass'}
    save(BASE/'blade-motion.json',report)
    print('Source',s['degrees_per_sample_proxy'],s['temporal_luma_energy'])
    print('Edit',m['degrees_per_sample_proxy'],m['temporal_luma_energy'],m['wrap'])
    print('Absolute phase error',stats(np.abs(errors)))
if __name__=='__main__':analysis()

