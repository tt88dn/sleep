"""Read AAC directly from the public-facing mix, retaining sample precision for measurements."""
from pathlib import Path
from inspect_media import *
def extract(preview):
    path=media(preview); label='preview' if preview else 'master'
    pcm=Path('audio',label+'-decoded.f32')
    sec=24 if preview else 3600
    cmd=['ffmpeg','-nostdin','-hide_banner','-y','-xerror','-err_detect','explode','-i',str(path),'-map','0:a:0','-vn']
    p=subprocess.run(cmd+['-af','ebur128=peak=true:framelog=verbose','-c:a','pcm_f32le','-f','f32le',str(pcm)],check=True,text=True,capture_output=True)
    assert pcm.stat().st_size==sec*48000*8
    log=p.stderr.split('Summary:')[-1]
    result={name:float(re.search(key+r':\s+([+-]?[\d.]+)',log).group(1)) for name,key in [('integrated_lufs','I'),('range_lu','LRA'),('true_peak_dbtp','Peak')]}
    print(label,result,flush=True)
    # Confirm the analysis tap has the same decoded bytes as a direct AAC decode.
    test=subprocess.run(cmd+['-c:a','pcm_f32le','-f','hash','-hash','sha256','-'],check=True,text=True,capture_output=True)
    actual=identity(pcm)
    assert test.stdout.strip().split('=')[1]==actual['sha256']
    save(Path('audio',label+'-measurement.json'),dict(file=identity(path),decoded_pcm=actual,decoded_samples_per_channel=sec*48000,
        ebu_r128=result,ffmpeg_ebur128_log=log.split('[out')[0].strip(),aac_strict_decode_exit_code=p.returncode,agrees_with_direct_decode=True))
if __name__=='__main__': extract('--preview' in sys.argv)

