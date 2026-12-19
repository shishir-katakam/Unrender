from sound import *
from unrender import ff,write
from render import render
import tempfile,shutil
def test(folder):
    for name in ['master.mp4','review.webm','camera001.webm','camera002.webm','camera003.webm','camera001.mp4','camera002.mp4','camera003.mp4']:
        shutil.copy(Path('sample')/name,folder/name)
    p=json.loads(Path('sample/project.json').read_text())
    p['base']='./'
    n=RATE*9
    t=np.arange(n)/RATE
    voice=np.zeros((n,2))
    for start,speaker in [(0,'slt'),(4,'kal')]:
        f=folder/(speaker+'.wav')
        ff('-f','lavfi','-i',f'flite=text=The sound of the ocean follows the morning light:voice={speaker}',f)
        x=decode(f)[:RATE*4]
        voice[start*RATE:start*RATE+len(x)]=x
        f.unlink()
    bed=np.column_stack([np.sin(2*np.pi*t*k)*.06 for k in [330,440]])
    noise=np.random.default_rng(4).normal(0,.003,bed.shape)
    hits=noise.copy()*0
    hits[RATE*3:RATE*3+1800]=noise[RATE*3:RATE*3+1800]*45
    save(folder/'mix.wav',voice+bed+hits+noise)
    separate(folder,p,[[4,9]])
    speech=decode(folder/'dialogue.wav')
    assert np.allclose(decode(folder/'speaker_a.wav')[4*RATE+360:],0)
    assert np.allclose(decode(folder/'speaker_b.wav')[:4*RATE-360],0)
    assert np.std(speech)>.005
    for name,truth in [('dialogue',voice),('music',bed),('effects',hits),('ambience',noise)]:
        x=decode(folder/(name+'.wav'))
        print(name,'correlation',round(np.corrcoef(x.flatten(),truth.flatten())[0,1],3))
    mix(folder,p,folder/'sum.wav')
    print('Recombined MAE',abs(decode(folder/'sum.wav')-decode(folder/'mix.wav')).mean())
    assert abs(decode(folder/'sum.wav')-decode(folder/'mix.wav')).mean()<.0001
    (folder/'sum.wav').unlink()
    wet=voice*.7;wet[9600:]+=voice[:-9600]*.25
    pred,taps=transfer(voice,wet,voice)
    assert abs(pred-wet).max()<1e-5
    print('Echo recovered',taps)
    p['peaks']=[float(min(1,np.max(abs(z))*2)) for z in np.array_split(voice+bed+hits,700)]
    p['captions']=[]
    write(folder,p)
    p['mixer']={name:0 for name in p['tracks']}
    path=folder/'silent.json';path.write_text(json.dumps(p))
    render(path,folder/'muted.mp4')
    assert abs(decode(folder/'muted.mp4')).max()<.001
    path.unlink();(folder/'muted.mp4').unlink()
    print('Mute to MP4 passed')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:test(Path(d))
