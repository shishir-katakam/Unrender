from unrender import *
from tempfile import TemporaryDirectory
def demo(out):
    with TemporaryDirectory() as d:
        d=Path(d)
        raw=[]
        for i,color in enumerate(['0x134b55','0x913921','0x45349a']):
            p=d/f'Roll {i+1}.mp4'
            raw.append(p)
            ff('-f','lavfi','-i',f'color=c={color}:s=960x540:r=24:d=5','-vf',f"drawgrid=w=60:h=60:t=1:c=white@0.13,drawtext=text=0{i+1}:fontsize=248:x=55:y=65:fontcolor=white,drawtext=text=UNRENDER   /   MOTION STUDY:fontsize=17:x=70:y=33:fontcolor=white,drawtext=text=+:fontsize=125:x=420+340*sin(t*2.4):y=180+115*cos(t*3):fontcolor=0xd6fe52,drawtext=text='%{{n}}':fontsize=60:x=800:y=40:fontcolor=white",p)
        final=d/'Showreel.mp4'
        ff('-i',raw[2],'-i',raw[0],'-i',raw[1],'-f','lavfi','-i','sine=frequency=220:duration=9','-filter_complex',";".join(f"[{i}:v]trim=start_frame={s}:end_frame={s+72},setpts=PTS-STARTPTS[v{i}]" for i,s in enumerate([12,36,24]))+";[v0][v1][v2]concat=n=3:v=1:a=0,drawtext=text='Follow the motion':fontsize=36:fontcolor=white:box=1:boxcolor=black:boxborderw=8:x=(w-tw)/2:y=442[out];[3:a]volume=0.24,afade=t=out:st=8:d=1[a]",'-map','[out]','-map','[a]',final)
        return build(final,raw,out,lang='eng' if shutil.which('tesseract') else None)
if __name__=='__main__':demo(sys.argv[1])
