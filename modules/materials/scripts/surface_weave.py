"""Optional UV0 detail treatments for fit_surface. Operate on linear PBR data only."""
import math
import numpy as np
import basecolor_layers as bc
import surface_detail as sd


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def number(v, low, high, label):
    require(type(v) in (int, float) and low <= v <= high, 'Check '+label)
    return float(v)


def window(s, region, root):
    h,w=region.shape
    return region*bc.mask(s.get('zone'),w,h,root,False)


def rebalance(rgb, original, region, s, root, review):
    """Attenuate baked chatter without shifting the mean dye or mixing across a mask."""
    q=s.get('rebalance')
    if q is None:return
    require(q.get('cause') and set(q)<=set('cause fine_px broad_px micro mid zone tile'.split()),'Explain rebalance')
    tile=q.get('tile',False)
    require(isinstance(tile,bool),'tile must be boolean')
    small=number(q['fine_px'],.4,48,'fine_px')
    large=number(q['broad_px'],small,128,'broad_px')
    a=number(q['micro'],0,1,'micro retention')
    b=number(q['mid'],0,1,'mid retention')
    mask=window(q,region,root)
    allowed=mask>1/255
    require(allowed.any(),'Empty rebalance mask')
    y=np.array(original.convert('L'))
    lo=bc.filtered(y,large,tile,allowed)
    mid=bc.filtered(y,small,tile,allowed)
    # Attenuate luma excursions. Preserve pigment ratios and alpha. No photograph relighting.
    target=lo+b*(mid-lo)+a*(y-mid)
    gain=bc.lin(np.clip(target,0,255)/255)/np.maximum(bc.lin(y.astype('f')/255),.001)
    rgb*=1+(mask*(np.clip(gain,.42,2.2)-1))[:,:,None]
    review['rebalance']=dict(**q,affected=int(allowed.sum()))


def recenter(rgb,region,s,root,review):
    """Match the clean patch chromaticity only. Do not stamp its value or details onto a stain."""
    items=s.get('recover_dye',[])
    if not items:return
    anchor=rgb.copy()
    report=[]
    for t in items:
        require(set(t)=={'cause','clean','zone','strength'} and t['cause'] and t['clean'] and t['zone'],'Identify clean dye and a target mask')
        weight=window(t,region,root)
        clean=bc.mask(t['clean'],region.shape[1],region.shape[0],root,False)
        take=(clean>.55)&(region>.5)&(weight<.06)&(anchor.max(2)<.985)&(anchor.mean(2)>.006)
        require(take.sum()>=16 and (weight>.05).any(),'Select a separate clean midtone patch of the same dye')
        amount=number(t['strength'],0,1,'dye correction')
        swatch=np.median(anchor[take],axis=0)
        weights=np.array([.2126,.7152,.0722],dtype='f')
        luma=rgb@weights
        chroma=swatch/(swatch@weights)
        shift=amount*weight
        for i in range(3):
            rgb[:,:,i]+=shift*(luma*chroma[i]-rgb[:,:,i])
        report.append(dict(**t,clean_srgb=np.rint(255*bc.srgb(swatch)).astype(int).tolist(),samples=int(take.sum())))
    review['recover_dye']=report


def yarn_height(w,h,nx,ny,style,seed,warp):
    """Periodic over / under pattern, row blocks bound peak memory for long strips."""
    r=np.random.default_rng(seed)
    row=r.random(nx,dtype='f')-.5
    col=r.random(ny,dtype='f')-.5
    out=np.empty((h,w),'f')
    x=(np.arange(w,dtype='f')+.5)/w
    X=x*(2*np.pi)
    for start in range(0,h,128):
        y=(np.arange(start,min(h,start+128),dtype='f')[:,None]+.5)/h
        Y=y*(2*np.pi)
        p=x*nx+warp*(.13*np.sin(3*Y+2*np.sin(3*X))+.053*np.sin(7*Y+np.sin(4*X)))
        q=y*ny+warp*(.14*np.sin(5*X+np.sin(4*Y))+.041*np.sin(9*X+np.sin(4*Y)))
        i=np.rint(p).astype('i')%nx
        j=np.rint(q).astype('i')%ny
        wx=.5+.5*np.cos(2*np.pi*p)
        wy=.5+.5*np.cos(2*np.pi*q)
        u=(.8*wx+.2*np.sqrt(np.maximum(0,wx)))*(1+.14*row[i])
        v=(.8*wy+.2*np.sqrt(np.maximum(0,wy)))*(1+.14*col[j])
        if style=='rib':
            hgt=.72*u+.28*v+.23*wx*np.cos(np.pi*q)*np.cos(np.pi*p)
        else:
            top=((i-j)%4<2) if style=='twill' else ((i+j)%2==0)
            hgt=np.where(top,u+.27*v*(1-wx),v+.27*u*(1-wy))
        out[start:start+len(y)]=hgt+.018*np.cos(2*np.pi*(2*p+q))
    return out


def weave(rgb, normal, rough, region, s, root, review):
    spec=s.get('weave')
    if spec is None:return
    require(spec.get('cause') and set(spec)<=set('cause pattern pitch_mm rotation relief color_stops roughness retain_micro zone seed drift'.split()),'Explain weave and check fields')
    kind=spec['pattern']
    require(kind in ('plain','twill','rib'),'Check pattern')
    rot=spec.get('rotation',0)
    require(rot in (0,90,180,270),'Use a quarter turn with continuous UV')
    r=number(spec.get('relief',.64),0,2,'weave relief')
    dye=number(spec.get('color_stops',.075),-.5,.5,'weave color_stops')
    dr=number(spec.get('roughness',-.021),-.15,.15,'weave roughness')
    retain=number(spec.get('retain_micro',1),0,1,'existing micro retention')
    drift=number(spec.get('drift',.65),0,1.5,'yarn drift')
    seed=spec.setdefault('seed',int(s.get('seed',0))+311)
    mask=window(spec,region,root)
    require(np.any(mask>.01),'Empty weave mask')
    h,w=region.shape
    span=s['span_mm']
    px=spec['pitch_mm']
    require(len(px)==2 and all(z>0 and math.isfinite(z) for z in px),'Two positive thread spacings in mm')
    wh=(w,h) if rot%180==0 else (h,w)
    length=span if rot%180==0 else span[::-1]
    period=4 if kind=='twill' else 2
    counts=[int(round(mm/p/period))*period for mm,p in zip(length,px)]
    require(min(counts)>=period,'Fewer than one repeat. Adjust working span')
    density=[n/c for n,c in zip(wh,counts)]
    require(min(density)>=3.0,'Undersampled yarn. Increase working resolution or use an averaged material response')
    yarn=yarn_height(*wh,*counts,kind,seed,drift)
    if rot:yarn=np.rot90(yarn,-rot//90)
    yarn-=yarn.mean()
    # The same phase feeds three independently weighted channels.
    rgb*=np.exp2(mask*yarn*dye)[:,:,None]
    rough+=mask*yarn*dr
    if retain<1:
        # Only suppress short wavelengths of the prior tangent field. Keep folds and bevels.
        radius=max(.65,min(32,min(density)*.41))
        for c in (0,1):
            plane=normal[:,:,c]
            low=(bc.filtered(np.rint(128+127*plane).clip(0,255).astype('uint8'),radius,True,mask>.005)-128)/127
            plane+=mask*(1-retain)*(low-plane)
        normal[:,:,2]=np.where(mask>0,np.sqrt(np.maximum(.0001,1-normal[:,:,0]**2-normal[:,:,1]**2)),normal[:,:,2])
        normal[:]=sd.unit(normal)
    if r:
        dx=(np.roll(yarn,1,axis=1)-np.roll(yarn,-1,axis=1))
        dy=(np.roll(yarn,-1,axis=0)-np.roll(yarn,1,axis=0))
        # +Y is upward in tangent space. Derive slopes after rotating the height field.
        slope=np.empty_like(normal)
        slope[:,:,0]=dx*min(3.5,w/span[0]*min(px)/5.6)
        slope[:,:,1]=dy*min(3.5,h/span[1]*min(px)/5.6)
        slope[:,:,2]=1
        sd.reorient(normal,sd.unit(slope),mask*r)
    review['weave']=dict(**spec,threads=counts,px_per_thread=density,actual_pitch_mm=[z/c for z,c in zip(length,counts)])


def stain_layers(spec):
    """Expand only a placed event. No per-asset material names, coordinates or default stains."""
    result=[]
    for g in spec.get('blood_events',[]):
        require(set(g)<=set('cause substrate zone center_uv radius_mm age wet wick opacity seed stain_tint coat_metal core satellites'.split()),'Unknown blood event option')
        require(g.get('cause') and g.get('zone'),'A blood event needs evidence and an enclosing UV mask')
        require(spec.get('unique_uv') is True,'Use a unique, non-mirrored UV surface for placed events')
        material=g.get('substrate')
        require(material in ('absorbent','sealed'),'Identify absorbent or sealed surface')
        porous=material=='absorbent'
        age=number(g.get('age',.8),0,1,'age')
        wet=number(g.get('wet',.05),0,1,'wet')
        wick=number(g.get('wick',.81 if porous else .09),0,1,'wick')
        strength=number(g.get('opacity',.88),.01,1,'opacity')
        core=number(g.get('core',.57),0,1,'core')
        seed=g['seed']
        require(type(seed) is int and 0<=seed<2147480000,'Seed outside range')
        span=spec['span_mm']
        def layer(uid,point,radius,weight,label,offset,relief):
            require(len(point)==len(radius)==2,'Expected u, v and two radii')
            u,v=[number(z,0,1,'UV coordinate') for z in point]
            x,y=[number(z,.001,1e6,'radius in mm') for z in radius]
            # JS pattern +v points down. Keep marks measured in physical axes, not image pixels.
            scale=(.18 if uid.startswith('fx-soak') else .15)*span[1]/y
            stretch=(x/span[0])/(y/span[1])
            require(.08<=scale<=48 and .05<=stretch<=20,'Pattern too small or distorted. Use a region-specific UV or manual mask')
            return dict(id=uid,cause=g['cause']+' / '+label,zone=g['zone'],
                params=dict(offsetX=u-.5,offsetY=.5-v,scale=scale,stretch=stretch,seed=seed+offset,softness=.8),
                opacity=weight,finish=dict(age=age,wet=wet,wick=wick,relief=relief),
                stain_tint=g.get('stain_tint',[1.,1.,1.]),coat_metal=g.get('coat_metal',False))
        point=g['center_uv'];radius=g['radius_mm']
        result.append(layer('fx-soak-1' if porous else 'fx-drops-1',point,radius,strength,'wick' if porous else 'film',0,.075 if porous else .24))
        if core:
            result.append(layer('fx-soak-1' if porous else 'fx-drops-1',point,[z*.49 for z in radius],strength*core,'core',137,.13 if porous else .32))
        for i,t in enumerate(g.get('satellites',[])):
            require(set(t)<=set('id center_uv radius_mm opacity'.split()),'Check satellite fields')
            uid=t.get('id','fx-drops-2')
            require(uid in ('fx-drops-1','fx-drops-2','fx-mist-1','fx-mist-2'),'Use a separate layer for other marks')
            require(max(t['radius_mm'])<max(radius),'Satellite should be smaller than the main stain')
            result.append(layer(uid,t['center_uv'],t['radius_mm'],strength*number(t.get('opacity',.64),.01,1,'satellite'), 'satellite',301+i,.15 if porous else .28))
    return result
