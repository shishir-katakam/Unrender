"""Unrender • recover an editable timeline from a finished video."""
import argparse, json, subprocess as sp, sys, shutil, re, webbrowser
from pathlib import Path
from fractions import Fraction
from difflib import SequenceMatcher
import numpy as np
from effects import transitions,fitted_match,grade_filter

def run(*args):
    return sp.check_output(list(map(str,args)))

def ff(*args):
    return run('ffmpeg','-nostdin','-loglevel','error','-y',*args)

def probe(path):
    streams=json.loads(run('ffprobe','-v','error','-show_streams','-of','json',path))['streams']
    video=next((s for s in streams if s['codec_type']=='video' and not s['disposition']['attached_pic']),None)
    if not video: raise ValueError('No video stream in '+str(path))
    return video,any(s['codec_type']=='audio' for s in streams)

def fingerprints(path):
    raw=ff('-i',path,'-vf','scale=16:10:flags=area','-pix_fmt','rgb24','-f','rawvideo','-')
    return np.frombuffer(raw,np.uint8).reshape(-1,10,16,3)

def cuts(frames,fps,threshold):
    # Suppress one-frame flashes and high-motion runs.
    delta=np.zeros(len(frames))
    for i in range(1,len(frames),500):
        block=frames[i-1:i+500].astype(np.int16)
        delta[i:i+500]=np.abs(np.diff(block,axis=0)).mean((1,2,3))
    points=[0]
    for i in np.flatnonzero(delta>=threshold):
        if i-points[-1]<max(2,fps*.12) or len(frames)-i<2: continue
        nearby=np.r_[delta[max(0,i-5):i],delta[i+1:i+6]]
        if delta[i]<2*np.median(nearby)+6: continue
        if i>=2 and delta[i-1]>=threshold and np.abs(frames[i-2].astype(int)-frames[i]).mean()<threshold*.55: continue
        if np.abs(frames[i-1].astype(int)-frames[min(i+1,len(frames)-1)]).mean()<threshold*.55: continue
        points.append(int(i))
    return points+[len(frames)]

def match(shot,sources,fps):
    # Coarse temporal search, followed by dense verification of the best candidates.
    n=len(shot)
    if not sources or n<5:return None
    offsets=np.linspace(1,n-2,7,dtype=int)
    def errors(src,idx,off):
        result=np.zeros(len(idx))
        for k in off:
            result+=np.abs(src[idx+k].astype(np.int16)-shot[k]).mean((1,2,3))
        return result/len(off)
    best=[]
    for key,src in sources.items():
        count=len(src)-n+1
        if count<1:continue
        scores=np.concatenate([errors(src,np.arange(i,min(i+2048,count)),offsets) for i in range(0,count,2048)])
        i=int(scores.argmin())
        best.append((float(scores[i]),key,i))
        scores[max(0,i-fps//2):i+fps//2+1]=np.inf
        j=int(scores.argmin())
        if np.isfinite(scores[j]):best.append((float(scores[j]),key,j))
    if not best:return None
    dense=np.linspace(0,n-1,min(n,41),dtype=int)
    ranked=sorted((float(errors(sources[key],np.array([i]),dense)[0]),key,i) for _,key,i in sorted(best)[:6])
    err,key,i=ranked[0]
    if err>22:return None
    ambiguous=len(ranked)>1 and ranked[1][0]-err<2.5
    return dict(file=key,offset=i,error=round(err,2),review=bool(ambiguous or err>7))

def ocr(path,fps,lang):
    proc=sp.Popen(['ffmpeg','-v','error','-i',str(path),'-vf','fps=2,scale=960:540,crop=960:162:0:378,format=gray','-f','rawvideo','-'],stdout=sp.PIPE)
    rows=[]
    k=0
    while data:=proc.stdout.read(960*162):
        txt=sp.run(['tesseract','stdin','stdout','-l',lang,'--psm','6'],input=b'P5\n960 162\n255\n'+data,stdout=sp.PIPE,stderr=sp.PIPE,check=True).stdout.decode().strip()
        txt=' '.join(txt.split())
        if len(txt)>2:
            if rows and rows[-1]['end']==k/2 and SequenceMatcher(None,txt,rows[-1]['text']).ratio()>.78:
                rows[-1]['end']+=.5
            else:rows.append(dict(start=k/2,end=k/2+.5,text=txt))
        k+=1
    if proc.wait():raise ValueError('OCR decode failed')
    return rows

def build(movie,raw,out,threshold=32,lang=None,stems=False):
    out=Path(out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    v,audio=probe(movie)
    rate=Fraction(v['avg_frame_rate'] or '30') if v['avg_frame_rate']!='0/0' else Fraction(30)
    fps=max(1,min(60,round(rate)))
    sources={}
    files={}
    for i,p in enumerate([movie,*raw]):
        print('Preparing',Path(p).name,flush=True)
        name='master.mp4' if i==0 else f'camera{i:03}.mp4'
        dest=out/name
        ff('-i',p,'-map','0:V:0','-an','-vf',f'fps={fps},pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-crf','16','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',dest)
        frames=fingerprints(dest)
        if not len(frames):raise ValueError('No frames')
        if i:sources[name]=frames
        else:master=frames
        files[name]=dict(label=Path(p).name,frames=len(frames))
    video,_=probe(out/'master.mp4')
    events=transitions(master,fps)
    points=set(cuts(master,fps,threshold))
    for e in events:
        points={x for x in points if not e['start']<=x<=e['end']}
        points.update([e['start'],e['end']])
    points=sorted(points)
    shots=[]
    for start,end in zip(points,points[1:]):
        event=next((e for e in events if e['start']==start),None)
        shot=master[start:end]
        m=None if event else fitted_match(shot,sources,match(shot,sources,fps),match,fps)
        if m and 'fx' in m:
            name=f"effect{start}.mp4"
            original=m['file']
            ff('-i',out/original,'-vf',f"trim=start_frame={m['offset']}:end_frame={m['offset']+len(shot)},setpts=PTS-STARTPTS,"+grade_filter(m['fx']),'-crf','16',out/name)
            files[name]=dict(label='Grade · '+files[original]['label'],frames=len(shot))
            m.update(original=original,sourceIn=m['offset'],file=name,offset=0)
        shots.append(dict(start=start,end=end,match=m,use=bool(m and not m['review']),transition=event))
    merged=[]
    for shot in shots:
        prev=merged[-1] if merged else None
        l=prev and prev['match']
        r=shot['match']
        if l and r and l['file']==r['file'] and l['offset']+prev['end']-prev['start']==r['offset'] and not (shot['transition'] or prev['transition']):
            prev['end']=shot['end']
            l['review'] |= r['review']
            l['error']=max(l['error'],r['error'])
            prev['use']=not l['review']
        else:merged.append(shot)
    shots=merged
    for i,s in enumerate(shots):
        e=s['transition']
        if not e or i==0 or i+1==len(shots):continue
        before,after=shots[i-1],shots[i+1]
        l,r=before['match'],after['match']
        if not l or not r or 'fx' in l or 'fx' in r or e['kind'].startswith('fade-'):continue
        n=s['end']-s['start']
        li=l['offset']+before['end']-before['start']
        ri=r['offset']-n
        if ri<0 or li+n>files[l['file']]['frames']:continue
        name=f"effect{s['start']}.mp4"
        w,h=video['width'],video['height']
        prep=lambda idx,j:f"[{idx}:v]trim=start_frame={j}:end_frame={j+n},setpts=PTS-STARTPTS,scale={w}:{h},setsar=1[v{idx}];"
        weight=f"N/{n+1}"
        if e['kind']!='dissolve':
            coord={'wiperight':'X/W','wipeleft':'1-X/W','wipeup':'1-Y/H','wipedown':'Y/H'}[e['kind']]
            weight=f"lt({coord},{weight})"
        ff('-filter_complex_threads','1','-i',out/l['file'],'-i',out/r['file'],'-filter_complex',prep(0,li)+prep(1,ri)+f"[v0][v1]blend=all_expr='A+(B-A)*({weight})'",'-crf','16',out/name)
        rebuilt=fingerprints(out/name)
        if len(rebuilt)!=n:continue
        err=float(np.abs(rebuilt.astype(float)-master[s['start']:s['end']]).mean())
        files[name]=dict(label='Rebuilt '+e['kind'],frames=n)
        s['match']=dict(file=name,offset=0,review=True,error=round(err,2))
    print(len(shots),'shots detected',flush=True)
    tracks=[]
    if audio:
        ff('-i',movie,'-map','0:a:0','-ar','48000','-ac','2','-af','aresample=async=1:first_pts=0,apad','-t',len(master)/fps,'-rf64','auto',out/'mix.wav')
        tracks=['mix.wav']
        if stems:
            print('Separating audio with Demucs',flush=True)
            sp.check_call([sys.executable,'-m','demucs.separate','-n','htdemucs','--two-stems','vocals','-o',str(out/'separated'),str(out/'mix.wav')])
            tracks=[]
            for stem in ['vocals','no_vocals']:
                ff('-i',out/'separated'/'htdemucs'/'mix'/(stem+'.wav'),'-ar','48000','-ac','2',out/(stem+'.wav'))
                tracks.append(stem+'.wav')
    # Mux review proxy for accurate audio scrubbing.
    ff('-i',out/'master.mp4',*(['-i',out/'mix.wav','-c:a','aac'] if audio else []),'-vf','scale=min(960\\,iw):-2','-preset','veryfast','-crf','23',out/'review.mp4')
    captions=[]
    if lang:
        print('Reading lower-third text',flush=True)
        captions=ocr(out/'master.mp4',fps,lang)
        for row in captions:row['end']=min(row['end'],len(master)/fps)
    data=dict(fps=fps,width=video['width'],height=video['height'],shots=shots,files=files,tracks=tracks,captions=captions,base=out.as_uri()+'/')
    if audio:
        sound=np.frombuffer(ff('-i',out/'mix.wav','-ac','1','-ar','4000','-f','s16le','-'),'<i2').astype(float)
        peaks=np.array([np.max(np.abs(x),initial=0) for x in np.array_split(sound,700)])
        data['peaks']=(peaks/max(1,peaks.max())).round(3).tolist()
    write(out,data)
    return data

def proxies(out,data):
    for name in ['review.mp4',*data['files']]:
        if name=='master.mp4':continue
        ff('-i',out/name,'-vf','scale=min(960\\,iw):-2','-c:v','libvpx-vp9','-deadline','realtime','-cpu-used','6','-crf','30','-b:v','0','-c:a','libopus',out/Path(name).with_suffix('.webm'))
    data['webm']=True
    write(out,data)

def write(out,data):
    js=json.dumps(data,ensure_ascii=False).replace('<','\\u003c')
    (out/'project.json').write_text(js,encoding='utf8')
    template=Path(__file__).with_name('studio.html').read_text(encoding='utf8')
    (out/'index.html').write_text(template.replace('/*PROJECT*/',js),encoding='utf8')
    print('Open',out/'index.html',flush=True)

def main():
    if len(sys.argv)==1:
        import tkinter as tk
        from tkinter import filedialog as fd,messagebox as msg
        root=tk.Tk();root.withdraw()
        movie=fd.askopenfilename(title='Choose the finished video')
        if not movie:return
        raw=fd.askopenfilenames(title='Choose source clips or Cancel to skip')
        out=fd.asksaveasfilename(title='Name a NEW output folder',initialfile='Unrender project')
        if not out:return
        lang='eng' if shutil.which('tesseract') and msg.askyesno('Captions','Scan English captions? This adds processing time.') else None
        try:build(movie,raw,out,lang=lang)
        except Exception as exc:msg.showerror('Unrender',str(exc));raise
        webbrowser.open((Path(out)/'index.html').as_uri())
        return
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('movie',type=Path)
    p.add_argument('--raw',type=Path,nargs='*',default=[])
    p.add_argument('-o','--out',type=Path,required=True)
    p.add_argument('--threshold',type=float,default=32)
    p.add_argument('--ocr',metavar='LANG')
    p.add_argument('--stems',action='store_true')
    p.add_argument('--webm',action='store_true')
    args=p.parse_args()
    data=build(args.movie,args.raw,args.out,args.threshold,args.ocr,args.stems)
    if args.webm:proxies(args.out,data)
if __name__=='__main__':main()
