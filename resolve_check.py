"""Run with DaVinci Resolve scripting access and the imported fixture open."""
def check(app):
    timeline=app.GetProjectManager().GetCurrentProject().GetCurrentTimeline()
    base=timeline.GetStartFrame()
    clips=timeline.GetItemListInTrack('video',1)
    actual=[(x.GetMediaPoolItem().GetName(),x.GetStart()-base,x.GetDuration(),x.GetLeftOffset()) for x in clips]
    expected=[('camera003.mp4',0,72,12),('camera001.mp4',72,72,36),('camera002.mp4',144,72,24)]
    if actual!=expected:raise ValueError(actual)
    audio=timeline.GetItemListInTrack('audio',1)
    if not audio or audio[0].GetDuration()!=216:raise ValueError('Check audio')
    print('PASS Resolve timeline ranges')
if __name__=='__main__':
    import DaVinciResolveScript as dvr
    check(dvr.scriptapp('Resolve'))
