from unrender import *
from tempfile import TemporaryDirectory
with TemporaryDirectory() as temp:
    files=[Path('sample')/f'camera00{i}.mp4' for i in (1,2,3)]
    movie=Path(temp)/'Reconstruction.mp4'
    ff('-filter_complex_threads','1','-i',files[0],'-i',files[1],'-i',files[2],'-filter_complex',"[0:v]trim=start_frame=8:end_frame=80,setpts=PTS-STARTPTS,fps=24[a];[1:v]trim=start_frame=16:end_frame=88,setpts=PTS-STARTPTS,fps=24[b];[a][b]xfade=transition=fade:duration=0.5:offset=2.5,format=yuv420p[v];[2:v]trim=start_frame=10:end_frame=82,setpts=PTS-STARTPTS,hflip,eq=brightness=0.08:contrast=0.85[c];[v][c]concat=n=2:v=1:a=0",'-r','24',movie)
    out=Path(sys.argv[1])
    p=build(movie,files,out)
    print(p['shots'],flush=True)
    p['base']='./'
    proxies(out,p)
