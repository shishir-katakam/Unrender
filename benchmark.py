"""Two real screen captures plus controlled combinations of photographic material."""
from tempfile import TemporaryDirectory
from unrender import *
from effects import transitions

def benchmark(root,images):
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        rolls=[]
        for i,name in enumerate(['Text_Ext_Moment_of_truth.gif','Smiles_Format.gif']):
            path=d/f'screen{i}.mp4'
            ff('-i',root/name,'-vf','fps=15,scale=640:540,setsar=1','-pix_fmt','yuv420p',path)
            rolls.append(path)
        movie=d/'mix.mp4'
        ff('-i',rolls[1],'-i',rolls[0],'-filter_complex','[0:v]trim=start_frame=31:end_frame=91,setpts=PTS-STARTPTS[a];[1:v]trim=start_frame=20:end_frame=80,setpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=1:a=0','-crf','23',movie)
        data=build(movie,rolls,d/'screen',threshold=13)
        print('Screen cuts',[(s['start'],s['end'],s['match']) for s in data['shots']],flush=True)
        for a in [0,60]:
            s=next(s for s in data['shots'] if s['start']<=a<s['end'])
            print('Screen expected',a,'source',2 if not a else 1,'offset',31 if not a else 20,'actual',s['match'],flush=True)
        clips=[]
        for i,name in enumerate(['flower.jpg','china.jpg']):
            path=d/f'photo{i}.mp4'
            ff('-loop','1','-framerate','24','-i',images/name,'-vf',"scale=640:360,setsar=1,drawtext=text='%{n}':fontsize=28:x=20:y=20:fontcolor=white:box=1:boxcolor=black",'-t','5','-pix_fmt','yuv420p',path)
            clips.append(path)
        for kind in ['fade','wipeleft','wiperight','wipeup','wipedown']:
            path=d/(kind+'.mp4')
            ff('-filter_complex_threads','1','-i',clips[0],'-i',clips[1],'-filter_complex',f'[0]trim=start_frame=12:end_frame=84,setpts=PTS-STARTPTS,fps=24[a];[1]trim=start_frame=20:end_frame=92,setpts=PTS-STARTPTS,fps=24[b];[a][b]xfade=transition={kind}:duration=0.5:offset=2.5,format=yuv420p',path)
            data=build(path,clips,d/kind)
            print(kind,[(s['start'],s['end'],s['transition'],s['match']) for s in data['shots']],flush=True)
        path=d/'grade.mp4'
        ff('-i',clips[1],'-vf','trim=start_frame=10:end_frame=90,setpts=PTS-STARTPTS,hflip,eq=brightness=0.08:contrast=0.85',path)
        data=build(path,clips,d/'grade')
        print('grade',data['shots'],flush=True)
        a=fingerprints(d/'grade/master.mp4').astype(float)
        b=fingerprints(d/'grade/effect0.mp4')
        print('Fitted error',np.abs(a-b).mean(),'raw error',np.abs(a-fingerprints(d/'grade/camera002.mp4')[10:90]).mean())
if __name__=='__main__':
    import sklearn
    benchmark(Path(sys.argv[1] if len(sys.argv)>1 else '/usr/share/inkscape/extensions/docs/tutorial/resources'),Path(sklearn.__file__).parent/'datasets/images')
