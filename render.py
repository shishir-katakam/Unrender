"""Render or reopen a reviewed project. Place its exported JSON beside the media."""
from unrender import *

def render(project,target=None,reopen=False):
    folder=project.resolve().parent
    data=json.loads(project.read_text(encoding='utf8'))
    f=data['fps']
    if type(f)!=int or not 1<=f<=60: raise ValueError('Invalid frame rate')
    pos=0
    parts=[]
    for s in data['shots']:
        a,b=s['start'],s['end']
        if a!=pos or type(b)!=int or b<=a:raise ValueError('Non-contiguous timeline')
        name,offset=(s['match']['file'],s['match']['offset']) if s['use'] else ('master.mp4',a)
        if not re.fullmatch(r'(master|camera[0-9]+|effect[0-9]+)\.mp4',name) or type(offset)!=int or offset<0 or offset+b-a>data['files'][name]['frames']:raise ValueError('Invalid source')
        parts.append((folder/name,offset,b-a))
        pos=b
    if pos!=data['files']['master.mp4']['frames']:raise ValueError('Incomplete timeline')
    if reopen:
        data['base']=folder.as_uri()+'/'
        if any(not re.fullmatch('[a-zA-Z0-9_-]+[.]wav',x) for x in data['tracks']):raise ValueError('Invalid track')
        write(folder,data)
    if not target:return
    if target.exists():raise FileExistsError(target)
    from tempfile import TemporaryDirectory
    video,_=probe(folder/'master.mp4')
    w,h=video['width'],video['height']
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for i,(source,start,length) in enumerate(parts):
            ff('-ss',f'{start/f:.9f}','-i',source,'-frames:v',length,'-vf',f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1','-preset','veryfast','-crf','16',tmp/f'{i}.mp4')
        (tmp/'list.txt').write_text(''.join(f"file '{i}.mp4'\n" for i in range(len(parts))))
        if data['tracks']:
            from sound import mix
            mix(folder,data,tmp/'audio.wav')
        audio=['-i',tmp/'audio.wav','-c:a','aac'] if data['tracks'] else []
        ff('-f','concat','-i',tmp/'list.txt',*audio,'-c:v','copy','-movflags','+faststart',target)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path)
    parser.add_argument('-o',type=Path)
    parser.add_argument('--reopen',action='store_true')
    args=parser.parse_args()
    if not args.o and not args.reopen:parser.error('Choose -o or --reopen')
    render(args.project,args.o,args.reopen)
