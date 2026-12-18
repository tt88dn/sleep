"""Instrumental checks on decoded AAC, including deliberate negative controls on in-memory copies."""
from inspect_media import *
import numpy as np
from scipy import fft, signal, ndimage
RATE=48000
def dbpower(x):return 10*np.log10(np.maximum(x,1.e-30))
def dbamp(x):return 2*dbpower(x)
def f(x):return round(float(x),6)
def stats(x):
    return {k:f(v) for k,v in zip(('minimum','p01','median','p99','maximum'),np.percentile(x,[0,1,50,99,100]))}
def levels(x):return np.sqrt(np.mean(x*x,axis=0,dtype='d'))
def crosscheck(a):
    return f(np.sum(a[:,0]*a[:,1],dtype='d')/np.sqrt(np.sum(a[:,0]**2,dtype='d')*np.sum(a[:,1]**2,dtype='d')))
def loudness(x,cut,fi,fo):
    chunks=[]; sigs=set(); maxdiff=np.zeros(2);peak=0.
    for k in range(0,len(x),RATE):
        v=x[k:k+RATE]
        assert np.isfinite(v).all()
        sigs.add(hashlib.sha256(v.tobytes()).digest())
        chunks.append(np.mean(v.reshape(100,480,2)**2,axis=1,dtype='d'))
        peak=max(peak,np.max(np.abs(v)))
        maxdiff=np.maximum(maxdiff,np.abs(np.diff(x[max(0,k-1):k+RATE],axis=0)).max(axis=0))
    rms2=np.vstack(chunks)
    b=rms2[cut[0]*100:cut[1]*100]
    mean=np.sqrt(b.mean())
    all_db=dbpower(b)
    mono=b.mean(axis=1)
    def windows(n):
        return dbpower(mono[:len(mono)//n*n].reshape(-1,n).mean(axis=1))
    dropped=np.sum(all_db< -60,axis=0)
    hops={}
    for h in (1,10,100,300,1000):
        vals=windows(h)
        hops[str(h*10)+'ms']=dict(count=len(vals),rms_dbfs=stats(vals),std_db=f(np.std(vals)))
    env=windows(5)
    def modulation(x):
        y=x-x.mean()
        win=np.hanning(len(x))
        a=np.abs(fft.rfft(y*win))*2/win.sum()
        hz=fft.rfftfreq(len(x),1/20)
        ids=np.where((hz>=.05)&(hz<=8.))[0]
        k=ids[np.argmax(a[ids])]
        return {'peak_modulation_db':f(a[k]),'frequency_hz':f(hz[k]),'method':'Hann amplitude spectrum of 50 ms RMS in dB from 0.05 to 8 Hz'}
    def ramp(secs,tail):
        n=round(secs*100)
        env=np.sqrt(np.mean((rms2[::-1] if tail else rms2)[:n],axis=1))/mean
        t=(np.arange(n)+.5)*.01
        ideal=.5-.5*np.cos(np.pi*t/secs)
        smooth=ndimage.gaussian_filter1d(env,4)
        return {'duration_s':secs,'measured_from':'end' if tail else 'start','rms_10ms_vs_raised_cosine_correlation':f(np.corrcoef(env,ideal)[0,1]),
            'smoothed_rms_sigma40ms_vs_raised_cosine':f(np.corrcoef(smooth,ideal)[0,1]),
            'smoothed_50_percent_time_s':f(t[np.where(smooth>.5)[0][0]]),
            'edge_100ms_dbfs':f(dbpower(np.mean((rms2[::-1] if tail else rms2)[:10]))),
            'sample_at_edge_abs_max':float(np.max(np.abs(x[-1 if tail else 0])))}
    result={'body_analysis_start_s':cut[0],'body_analysis_end_exclusive_s':cut[1],
        'whole_file_peak_dbfs':f(dbamp(peak)),'max_abs_adjacent_step_LR':list(map(f,maxdiff)),
        'nonfinite_samples':0,'distinct_one_second_stereo_digests':len(sigs),'one_second_blocks':len(x)//RATE,
        'body_10ms_windows_below_minus_60_dbfs_LR':dropped.tolist(),
        'body_10ms_minimum_dbfs_LR':list(map(f,all_db.min(axis=0))),'body_level_windows':hops,
        'envelope_line':modulation(env),'fade_in':ramp(fi,False),'fade_out':ramp(fo,True)}
    assert not dropped.any() and len(sigs)==len(x)//RATE and peak<.99
    assert result['fade_in']['smoothed_rms_sigma40ms_vs_raised_cosine']>.99 and result['fade_out']['smoothed_rms_sigma40ms_vs_raised_cosine']>.99
    return result

def seams(x):
    sec=len(x)//RATE
    positions=np.arange(8,sec,8)*RATE
    def discontinuity(q):
        d=np.abs(x[q]-x[q-1])
        return {'edges':len(q),'abs_step_l':stats(d[:,0]),'abs_step_r':stats(d[:,1]),'largest_step_dbfs':f(dbamp(d.max()))}
    jumps=[]; corr=[]; points=[]
    for p in positions:
        left=x[p-12000:p]; right=x[p:p+12000]
        delta=np.abs(dbamp(levels(left))-dbamp(levels(right)))
        jumps.append(delta)
        points.append([int(p//RATE),*map(f,delta),*map(f,np.abs(x[p]-x[p-1]))])
        a=x[p-RATE*8:p,0]; b=x[p:p+RATE*8,0]
        corr.append(np.corrcoef(a,b)[0,1])
    control=discontinuity(np.arange(133, len(x), 1021))
    pic=discontinuity(positions)
    aac=discontinuity(np.arange(1024,len(x),1024))
    ola=discontinuity(np.arange(32768,len(x),32768))
    assert max(abs(np.array(corr)))<.1
    assert max(pic['largest_step_dbfs'],aac['largest_step_dbfs'],ola['largest_step_dbfs'])< -18.
    return dict(method='Absolute sample delta at every 8 s picture join, 1024-sample AAC edge and 32768-sample synthesis hop. Comparison positions use a coprime 1021-sample stride. Neighbour level windows are 250 ms on either side.',
        picture_edges=pic,aac_edges=aac,synthesis_edges=ola,control=control,absolute_250ms_level_difference_db_LR=[stats(column) for column in np.array(jumps).T],
        worst_level_edge=points[int(np.argmax(np.max(jumps,axis=1)))],worst_sample_edge=points[int(np.argmax(np.max(np.array(points)[:,3:],axis=1)))],
        edge_fields=['second','delta_l_db','delta_r_db','step_l','step_r'],correlation_of_consecutive_8s_left_blocks=stats(corr))

def line_test(power):
    v=dbpower(power)
    local=ndimage.median_filter(v,size=17,mode='reflect')
    diff=v-local
    ids=signal.find_peaks(diff,distance=6)[0]
    ids=ids[(ids>=35)&(ids<=14500)]
    ids=ids[np.argsort(diff[ids])[::-1]]
    return {'strongest_bin_hz':int(ids[0]),'prominence_db':f(diff[ids[0]]),'bins_over_8db':int(np.sum(diff[ids]>8.)),
            'top_five_hz_and_db':[[int(i),f(diff[i])] for i in ids[:5]]}

def spectral(x,cut):
    left,end=cut
    n=end-left
    win=np.hanning(RATE).astype('f')
    scale=2/(np.sum(win**2,dtype='d')*RATE)
    total=np.zeros((4,RATE//2+1),'d')
    zs=[]
    for off in range(left,end,24):
        i=min(off+24,end)
        b=x[off*RATE:i*RATE].reshape(-1,RATE,2)
        X=fft.rfft(b*win[None,:,None],axis=1)
        a,c=X[:,:,0],X[:,:,1]
        # Mono checks and the inverted-channel control use the same equations.
        block=np.array([np.sum(np.abs(spec)**2,axis=0,dtype='d')*scale for spec in [a,c,(a+c)*.5,(a-c)*.5]])
        total+=block
        if i-off>=16:
            line=line_test(block[2]/(i-off))
            zs.append({'from_s':off,'to_s':i,**line})
    avg=total/n
    def retention(low,high):
        band=avg[:,low:high+1].sum(axis=1)
        l,r,m,bad=dbpower(band)
        ref=dbpower(np.mean(band[:2]))
        def gate(mixed):
            return bool((mixed-l)>=-1.5 and (mixed-r)>=-1.5)
        result={'hz':[low,high],'left_dbfs':f(l),'right_dbfs':f(r),'mono_dbfs':f(m),
                'mono_minus_left_db':f(m-l),'mono_minus_right_db':f(m-r),'mono_minus_mean_channel_power_db':f(m-ref),
                'retention_pass':gate(m),'inverted_R_control_mono_dbfs':f(bad),'control_minus_mean_channel_power_db':f(bad-ref),
                'inverted_R_control_passed_retention':gate(bad)}
        assert gate(m) and not gate(bad) and bad-ref< -10.
        return result
    motor=[retention(*a) for a in [(45,155),(50,70),(105,133),(155,202),(211,262)]]
    lines={key:line_test(q) for key,q in zip(['L','R','mono'],avg[:3])}
    # Validate the screening algorithm on a copy of 16 s of decoded mono with a known pilot.
    original=x[left*RATE:(left+16)*RATE].mean(axis=1,dtype='d')
    control=original+10**(-46/20)*np.sin(2*np.pi*917*np.arange(len(original))/RATE)
    trial=np.mean(np.abs(fft.rfft(control.reshape(-1,RATE)*win,axis=1))**2,axis=0)*scale
    test=line_test(trial)
    assert test['strongest_bin_hz']==917 and test['prominence_db']>8.
    assert all(line['bins_over_8db']==0 for line in lines.values())
    octaves={str(int(c)):f(dbpower(avg[2,int(np.ceil(c/np.sqrt(2))):int(np.ceil(c*np.sqrt(2)))].sum())) for c in (31.25,62.5,125,250,500,1000,2000,4000,8000,16000)}
    return {'method':'Mean one-sided power from non-overlapping 1 s Hann spectra, 1 Hz bins. Evaluate local maxima 35 Hz to 14.5 kHz against a centered 17-bin median. Flag above 8 dB. Bin prominence does not establish audibility.',
       'seconds_averaged':n,'narrow_lines':lines,'shorter_blocks_at_least_16s':len(zs),
       'strongest_local_block':max(zs,key=lambda ts:ts['prominence_db']),'local_block_alerts_over_8db':sum(z['bins_over_8db'] for z in zs),
       'positive_control_only_in_memory':{'tone_hz':917,'peak_dbfs':-46,'detected':test},
       'mono_octave_levels_dbfs':octaves,'motor_bands':motor,
       'mono_test':'Arithmetic mean L+R divided by two. Pass when mono loses at most 1.5 dB against each channel. Compare with a deliberate polarity reversal of R using the identical gate on (L-R)/2. No control is written into either programme.'}

def lagcheck(x,cut):
    # Low-pass via a block average solely as a test for repeated low/mid-band waveforms.
    a=x[cut[0]*RATE:cut[1]*RATE]
    s=np.mean(a.reshape(-1,32,2),axis=(1,2),dtype='d')
    s-=s.mean()
    m=len(s)
    first=150
    last=min(m//2,180*1500)
    n=fft.next_fast_len(m+last+1)
    p=np.abs(fft.rfft(s,n))**2
    q=fft.irfft(p,n)[:last+1]
    q=q/q[0]*m/(m-np.arange(len(q)))
    k=first+np.argmax(np.abs(q[first:]))
    assert abs(q[k])<.09
    return {'method':'Autocorrelation of decoded mono averaged over groups of 32 samples. Relative overlap correction. Screening resolution is 1/1500 s.',
       'minimum_lag_s':f(first/1500),'maximum_lag_s':f(last/1500),'maximum_absolute_correlation':f(abs(q[k])),
       'at_lag_s':f(k/1500),'correlation_at_video_period':f(q[8*1500])}
def run_audio(preview):
    name='preview' if preview else 'master'
    path=media(preview)
    record=json.loads(Path('audio',name+'-measurement.json').read_text())
    assert identity(path)==record['file']
    decoded=Path('audio',name+'-decoded.f32')
    assert identity(decoded)==record['decoded_pcm']
    x=np.memmap(decoded,dtype='<f4',mode='r').reshape(-1,2)
    sec=24 if preview else 3600
    assert x.shape==(sec*RATE,2)
    cut,fi,fo=((2,22),1.25,1.75) if preview else ((5,3591),5.,9.)
    record['level_and_fade']=loudness(x,cut,fi,fo)
    record['seams']=seams(x)
    record['spectrum']=spectral(x,cut)
    record['repeat_screen']=lagcheck(x,cut)
    record['stereo_correlation']=crosscheck(x[cut[0]*RATE:cut[1]*RATE])
    record['method_limit']='Instrumental measurements of decoded AAC only. No human listening assessment. A line screen, waveform comparison and boundary tests cannot exclude all perceptual artifacts.'
    record['status']='pass' if record['spectrum']['local_block_alerts_over_8db']==0 else 'review'
    save(BASE/(name+'-audio.json'),record)
    print(name,record['status'],record['repeat_screen'],record['spectrum']['motor_bands'][0],flush=True)
if __name__=='__main__':run_audio('--preview' in sys.argv)

