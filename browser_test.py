from demo import demo
from render import render
from unrender import *
from playwright.sync_api import sync_playwright
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
with TemporaryDirectory() as tmp:
    folder=Path(tmp)/'media'
    p=demo(folder)
    proxies(folder,p)
    assert [s['start'] for s in p['shots']]==[0,72,144]
    assert [(s['match']['file'],s['match']['offset']) for s in p['shots']]==[('camera003.mp4',12),('camera001.mp4',36),('camera002.mp4',24)]
    if shutil.which('tesseract'):assert p['captions'][0]['text']=='Follow the motion'
    errors=[]
    with sync_playwright() as client:
        browser=client.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1320,'height':900})
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((folder/'index.html').as_uri())
        page.wait_for_function('v.readyState>=2',timeout=7000)
        page.click('#source button')
        page.evaluate('seek(40)')
        page.wait_for_timeout(400)
        page.screenshot(path='preview.png',full_page=True)
        page.click('#split')
        assert page.locator('#list button').count()==4
        page.click('#undo')
        page.click('#join')
        assert page.locator('#list button').count()==2
        page.click('#undo')
        for i in [1,2]:
            page.locator('#list button').nth(i).click()
            page.click('#source button')
        for ext in ['mlt','xml','json']+(['srt'] if p['captions'] else []):
            page.select_option('#format',ext)
            with page.expect_download() as dl:page.click('#save')
            dest=folder/('edit.'+ext)
            dl.value.save_as(dest)
            if ext=='mlt':assert len(ET.parse(dest).findall(".//playlist[@id='video']/entry"))==3
            if ext=='xml':assert [e.text for e in ET.parse(dest).findall('.//video/track/clipitem/in')]==['12','36','24']
            if ext=='srt':assert '00:00:09,000' in dest.read_text()
        page.set_viewport_size({'width':390,'height':840})
        assert page.evaluate('document.documentElement.scrollWidth<=390')
        assert not errors,errors
        browser.close()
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
    print('PASS: boundaries, source IDs and offsets, review, exports, mobile width, render, silent input, flash suppression')
