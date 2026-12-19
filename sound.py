"""Local audio estimates, source-assisted effects and timeline mixing."""
import json, re, subprocess, argparse, math
from pathlib import Path
import numpy as np
from scipy import signal,ndimage
from scipy.io import wavfile

RATE=48000

def decode(path):
    b=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-ac','2','-ar',str(RATE),'-f','f32le','-'])
    return np.frombuffer(b,'<f4').reshape(-1,2)

def save(path,x):
    wavfile.write(path,RATE,np.rint(np.clip(x,-1,1)*32767).astype('int16'))

def decompose(x):
    """Complementary time-frequency masks. Speech assumes a central image."""
    f,t,z=signal.stft(x.T,RATE,nperseg=2048,noverlap=1536)
    mid=z.mean(axis=0)
    side=(z[0]-z[1])/2
    mag=np.abs(mid)
    steady=ndimage.median_filter(mag,(1,49))
    sharp=ndimage.median_filter(mag,(15,1))
    tonal=np.minimum(1,steady/(mag+1e-8))
    center=mag**2/(mag**2+4*np.abs(side)**2+1e-15)
    voiceband=((f>=85)&(f<7600))[:,None]
    transient=sharp**2/(sharp**2+mag**2+1e-15)
    speech=voiceband*center*(1-tonal**2)*(1-.85*transient)
    fx=(1-tonal)*np.sqrt(transient)
    def back(a):
        return signal.istft(a,RATE,nperseg=2048,noverlap=1536)[1].T[:len(x)]
    dialog=back(np.stack([mid*speech]*2))
    rest=z-mid[None]*speech
    level=np.abs(rest)
    floor=np.percentile(level,28,axis=-1,keepdims=True)
    room=np.minimum(1,1.65*floor/(level+1e-10))*np.minimum(1,ndimage.median_filter(floor,(1,15,1))*4/(floor+1e-10))
    ambience=back(rest*room)
    hits=back(rest*(1-room)*fx)
    return dialog,x-dialog-hits-ambience,hits,ambience

def speaker_gate(dialog,turns):
    # Two pitch groups for alternating voices, or explicit ranges in seconds.
    gate=np.zeros(len(dialog),dtype=np.float32)
    if turns is not None:
        for a,b in turns:
            if not 0<=a<b<=len(dialog)/RATE+.001:raise ValueError('Invalid speaker B times')
            gate[round(a*RATE):round(b*RATE)]=1
    else:
        pitches=[]
        for i in range(0,len(dialog),4800):
            x=dialog[i:i+4800:4].mean(1)
            if len(x)<360 or np.std(x)<.001:continue
            x=signal.sosfilt(signal.butter(4,500,fs=12000,output='sos'),x)
            c=signal.correlate(x,x,method='fft')[len(x)-1:]
            peaks=signal.find_peaks(c[36:160])[0]+36
            if len(peaks):
                j=peaks[c[peaks].argmax()]
                if c[j]>.28*c[0]:pitches.append((i,12000/j))
        if len(pitches)>=4:
            times,hz=np.array(pitches).T
            lo,hi=np.percentile(hz,[20,80])
            if hi>lo*1.25:
                values=ndimage.median_filter(hz,size=3)>(lo+hi)/2
                gate[:]=np.interp(np.arange(len(gate)),times+2400,values.astype(float))>.5
    return ndimage.uniform_filter1d(gate,720)[:,None]

def separate(folder,data,turns=None):
    x=decode(folder/'mix.wav')
    parts=[np.empty_like(x) for _ in range(4)]
    for i in range(0,len(x),RATE*8):
        start=max(0,i-RATE)
        end=min(len(x),i+RATE*8)
        for dest,y in zip(parts,decompose(x[start:end+RATE])):
            dest[i:end]=y[i-start:end-start]
    dialogue,music,fx,ambience=parts
    b=dialogue*speaker_gate(dialogue,turns)
    tracks={'speaker_a':dialogue-b,'speaker_b':b,'music':music,'effects':fx,'ambience':ambience}
    save(folder/'dialogue.wav',dialogue)
    for name,values in tracks.items():save(folder/(name+'.wav'),values)
    data['tracks']=[n+'.wav' for n in tracks]
    data['mixer']={n:1 for n in data['tracks']}
    data['estimated']=True

def mix(folder,data,target):
    n=round(data['shots'][-1]['end']*RATE/data['fps'])
    out=np.zeros((n,2),np.float32)
    for name in data['tracks']:
        if not re.fullmatch('[a-zA-Z0-9_-]+[.]wav',name):raise ValueError('Unsafe track')
        gain=float(data.get('mixer',{}).get(name,1))
        if not 0<=gain<=2:raise ValueError('Invalid level')
        if not gain:continue
        x=decode(folder/name)[:n]
        out[:len(x)]+=x*gain
    save(target,out/max(1,float(np.abs(out).max())))

def transfer(dry,wet,new):
    """Fit sparse delay taps to aligned reference audio and apply to replacement."""
    n=min(len(dry),len(wet),RATE*30)
    x=dry[:n].mean(1).astype(float)
    y=wet[:n].mean(1).astype(float)
    if x@x<1e-8:raise ValueError('Silent reference')
    taps=[]
    residual=y.copy()
    for _ in range(6):
        corr=signal.correlate(residual,x,method='fft')[n-1:n+min(RATE,n//2)]
        lag=int(np.argmax(abs(corr)))
        if lag in taps or abs(corr[lag])<.015*(x@x):break
        taps.append(lag)
        design=np.stack([np.pad(x[:n-k],(k,0)) for k in taps],axis=1)
        weights=np.linalg.lstsq(design,y,rcond=None)[0]
        residual=y-design@weights
    if not taps or np.linalg.norm(residual)>.5*np.linalg.norm(y):raise ValueError('Reference is not a close gain/echo match')
    out=np.zeros_like(new)
    for k,g in zip(taps,weights):
        if k<len(new):out[k:]+=g*new[:len(new)-k]
    return out,dict(zip(taps,map(float,weights)))

if __name__=='__main__':
    from unrender import write
    parser=argparse.ArgumentParser()
    parser.add_argument('project',type=Path)
    parser.add_argument('--separate',action='store_true')
    parser.add_argument('--speaker-b',type=Path,help='JSON array of [start,end] pairs in seconds')
    parser.add_argument('--replace',nargs=2,metavar=('TRACK','FILE'))
    parser.add_argument('--reference',nargs=2,metavar=('DRY','WET'))
    parser.add_argument('--output',type=Path)
    a=parser.parse_args()
    folder=a.project.resolve().parent
    data=json.loads(a.project.read_text(encoding='utf8'))
    if a.separate or a.speaker_b:
        separate(folder,data,json.loads(a.speaker_b.read_text()) if a.speaker_b else None)
    if a.replace:
        name,path=a.replace
        if name not in data['tracks'] or not re.fullmatch('[a-zA-Z0-9_-]+[.]wav',name):raise ValueError('Choose an existing track')
        x=decode(path)
        if a.reference:
            x,taps=transfer(*map(decode,a.reference),x)
            print('Delay samples and gains',taps)
        new='replacement_'+name
        save(folder/new,x)
        data['tracks'][data['tracks'].index(name)]=new
        data.setdefault('mixer',{})[new]=data['mixer'].get(name,1)
    if a.output:
        if a.output.exists() or a.output.suffix.lower()!='.wav':raise ValueError('Choose a new WAV')
        mix(folder,data,a.output)
    if a.separate or a.speaker_b or a.replace:write(folder,data)
