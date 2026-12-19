"""Prepare a portable editor fixture and check exported Final Cut Pro 7 XML."""
from pathlib import Path
import xml.etree.ElementTree as ET
import sys
from urllib.parse import unquote,urlparse
folder=Path(__file__).resolve().parent/'sample'

def prepare():
    tree=ET.parse(folder/'edit.xml')
    for el in tree.iter('pathurl'):
        f=folder/Path(el.text).name
        if not f.is_file():raise FileNotFoundError(f)
        el.text=f.as_uri()
    path=folder/'native.xml'
    path.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+ET.tostring(tree.getroot(),encoding='utf-8'))
    print('Prepared',path)
    return path

def check(path):
    root=ET.parse(path).getroot()
    seq=root.find('.//sequence')
    if seq is None:raise ValueError('Expected legacy FCP XML sequence')
    if seq.findtext('rate/timebase')!='24' or seq.findtext('rate/ntsc','FALSE').upper()=='TRUE':raise ValueError('Expected 24 fps')
    files={e.get('id'):e.findtext('pathurl') for e in root.iter('file') if e.findtext('pathurl')}
    clips=seq.findall('./media/video/track/clipitem')
    expected=[('camera003.mp4',0,72,12,84),('camera001.mp4',72,144,36,108),('camera002.mp4',144,216,24,96)]
    if len(clips)!=3:raise ValueError('Wrong clip count')
    for c,want in zip(clips,expected):
        file=c.find('file')
        name=Path(unquote(urlparse(file.findtext('pathurl') or files[file.get('id')]).path)).name
        actual=(name,*(int(c.findtext(k)) for k in ['start','end','in','out']))
        if actual!=want:raise ValueError((actual,want))
    if not any(c.findtext('start')=='0' and c.findtext('end')=='216' for c in seq.findall('./media/audio/track/clipitem')):raise ValueError('Missing complete audio track')
    print('PASS XML structure and clip ranges:',path)
if __name__=='__main__':check(sys.argv[1] if len(sys.argv)>1 else prepare())
