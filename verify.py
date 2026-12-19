from demo import demo
from render import render
from unrender import *

from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
with TemporaryDirectory() as tmp:
    folder=Path(tmp)/'media'
    p=demo(folder)
    assert [s['start'] for s in p['shots']]==[0,72,144]
    assert [(s['match']['file'],s['match']['offset']) for s in p['shots']]==[('camera003.mp4',12),('camera001.mp4',36),('camera002.mp4',24)]
    if shutil.which('tesseract'):assert p['captions'][0]['text']=='Follow the motion'
    sp.check_call(['node','check.cjs',folder])
    assert len(ET.parse(folder/'edit.mlt').findall(".//playlist[@id='video']/entry"))==3
    assert [e.text for e in ET.parse(folder/'edit.xml').findall('.//video/track/clipitem/in')]==['12','36','24']
    if p['captions']:assert '00:00:09,000' in (folder/'edit.srt').read_text()
    if shutil.which('melt'):
        sp.check_call(['melt',folder/'edit.mlt','-consumer','avformat:'+str(folder/'mlt.mp4'),'vcodec=libx264','acodec=aac','real_time=-1'],stderr=sp.DEVNULL)
        assert len(fingerprints(folder/'mlt.mp4'))==216
        assert probe(folder/'mlt.mp4')[1]
        assert np.abs(np.frombuffer(ff('-i',folder/'mlt.mp4','-map','0:a','-f','s16le','-'),'<i2')).max()>100
    render(folder/'edit.json',folder/'rebuilt.mp4',True)
    rebuilt=fingerprints(folder/'rebuilt.mp4')
    assert len(rebuilt)==216
    assert probe(folder/'rebuilt.mp4')[1]
    for i,s in enumerate(p['shots']):
        m=s['match']
        ref=fingerprints(folder/m['file'])[m['offset']:m['offset']+72]
        assert np.abs(ref.astype(int)-rebuilt[i*72:i*72+72]).mean()<2
    q=build(folder/'camera001.mp4',[],folder/'silent')
    assert not q['tracks'] and len(q['shots'])==1
    flash=np.zeros((30,10,16,3),np.uint8);flash[10]=255
    assert cuts(flash,24,30)==[0,30]
    print('PASS: boundaries, source IDs and offsets, review, exports, render, silent input, flash suppression')
