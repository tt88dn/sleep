"""Check the AAC against a fresh deterministic PCM synthesis without a stored source waveform."""
from inspect_media import *
from inspect_audio import np, stats, dbpower, f
sys.path.insert(0,'audio')
import air

def compare(preview):
    name='preview' if preview else 'master'
    n=24 if preview else 3600
    fi,fo=(1.25,1.75) if preview else (5.,9.)
    decoded=Path('audio',name+'-decoded.f32')
    audio_report=json.loads((BASE/(name+'-audio.json')).read_text())
    assert identity(decoded)==audio_report['decoded_pcm']
    assert identity(media(preview))==audio_report['file']
    a=np.memmap(decoded,'<f4',mode='r').reshape(-1,2)
    sums=np.zeros((4,2),'d')
    lengths=[]; corr=[]; worst=[]; offsets=[]
    digest=hashlib.sha256()
    for j,block in enumerate(air.stream(n,air.GAIN_DB,fi,fo)):
        digest.update(block)
        x=np.frombuffer(block,'<f4').reshape(-1,2)
        start=j*air.HOP
        y=a[start:start+len(x)]
        def total(t):return np.sum(t,axis=0,dtype='d')
        exact=total(x*y)
        xx=total(x*x); yy=total(y*y); err=total((x-y)**2)
        sums+=np.stack((xx,yy,exact,err))
        if start>=fi*air.RATE and start+len(x)<=(n-fo)*air.RATE:
            values=exact/np.sqrt(xx*yy)
            corr.append(values)
            v=total(x[1:-1]*y[1:-1])
            b=total(x[1:-1]*y[2:]); c=total(x[1:-1]*y[:-2])
            offsets.append(np.maximum(b,c)>=v)
        lengths.append(len(x))
        if j%1000==0:print(name,'aligning sample',start,flush=True)
    assert sum(lengths)==n*air.RATE==len(a)
    xx,yy,xy,err=sums
    assert np.min(corr)>.95 and not np.any(offsets)
    report={'file':audio_report['file'],'decoded_pcm':audio_report['decoded_pcm'],'source_f32le_sha256':digest.hexdigest(),
            'samples_per_channel_compared':sum(lengths),'zero_lag_correlation_LR':list(map(f,xy/np.sqrt(xx*yy))),
            'source_to_residual_db_LR':list(map(f,dbpower(xx/err))),
            'body_hop_correlation_LR':[stats(v) for v in np.array(corr).T],
            'tested_full_body_blocks':len(corr),'hop_samples':air.HOP,'body_blocks_preferring_adjacent_offset':int(np.sum(np.any(offsets,axis=1))),
            'method':'Regenerate the complete pre-AAC stereo waveform including fades. Compare every decoded sample on the exact timeline. In every complete non-fade synthesis hop, compare the dot product at zero lag with both one-sample alternatives. No time shifting or gain compensation.',
            'status':'pass'}
    save(BASE/(name+'-alignment.json'),report)
    print(name,report['zero_lag_correlation_LR'],report['source_to_residual_db_LR'],flush=True)
if __name__=='__main__':compare('--preview' in sys.argv)

