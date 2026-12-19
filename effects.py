"""Conservative transition and global effect fitting on RGB thumbnails."""
import numpy as np

def transitions(frames,fps):
    # Look for sustained changes bounded by comparatively quiet frames.
    if len(frames)<7:return []
    delta=np.zeros(len(frames)+1)
    for i in range(1,len(frames),512):
        x=frames[i-1:i+512].astype(np.int16)
        delta[i:i+len(x)-1]=np.abs(np.diff(x,axis=0)).mean((1,2,3))
    edges=np.flatnonzero(np.diff((delta>1.1).astype(int)))
    events=[]
    for a,b in edges.reshape(-1,2):
        n=int(b-a)
        if not 5<=n<=fps*3:continue
        x=frames[a:b+1].astype(float)
        left,right=x[0],x[-1]
        change=np.abs(right-left).mean()
        if change<17 or delta[a+1:b+1].max()>change*.43:continue
        t=np.linspace(0,1,n+1)[:,None,None,None]
        models={'dissolve':t}
        for axis,dim in [('x',16),('y',10)]:
            coord=np.arange(dim).reshape((1,1,16,1) if axis=='x' else (1,10,1,1))
            for key,grid in zip(('right','left') if axis=='x' else ('down','up'),[coord,dim-1-coord]):
                models['wipe'+key]=np.clip(t*dim-grid,0,1)
        error,kind=min((float(np.abs(x-(left+(right-left)*m)).mean()/change),k) for k,m in models.items())
        if error>.12:continue
        if kind=='dissolve':
            if left.max()<12:kind='fade-in'
            elif right.max()<12:kind='fade-out'
        events.append(dict(start=int(a+1),end=int(b),kind=kind,residual=round(error,4)))
    return events

def fitted_match(shot,sources,baseline,match,fps):
    if not sources or len(shot)<6 or (baseline and baseline['error']<3):return baseline
    # Compare normalized colour structure, then fit gain + bias on held-out frames.
    best=baseline
    def norm(x):
        x=x.astype(np.float32)
        return np.clip((x-x.mean((1,2),keepdims=True))/np.maximum(6,x.std((1,2),keepdims=True))*34+128,0,255).astype('uint8')
    normalized={k:norm(v) for k,v in sources.items()}
    for flip in [False,True]:
        y=shot[:,:,::-1] if flip else shot
        m=match(norm(y),normalized,fps)
        if not m:continue
        src=sources[m['file']][m['offset']:m['offset']+len(y)].astype(float)
        x=src[::2].reshape(-1,3)
        target=y[::2].reshape(-1,3)
        gain=np.clip(((x-x.mean(0))*(target-target.mean(0))).mean(0)/np.maximum(x.var(0),1),.35,2.5)
        bias=np.clip(target.mean(0)-x.mean(0)*gain,-95,95)
        err=float(np.abs(np.clip(src[1::2]*gain+bias,0,255)-y[1::2]).mean())
        if err<8 and (not best or err<best['error']*.65):
            m.update(error=round(err,2),review=True,fx=dict(flip=flip,gain=gain.round(4).tolist(),bias=bias.round(3).tolist()))
            best=m
    return best

def grade_filter(fx):
    filters=['hflip'] if fx['flip'] else []
    channels=[f"{c}='clip(val*{float(g)}+({float(b)}),0,255)'" for c,g,b in zip('rgb',fx['gain'],fx['bias'])]
    filters.extend(['format=rgb24','lutrgb='+':'.join(channels),'format=yuv420p'])
    return ','.join(filters)
