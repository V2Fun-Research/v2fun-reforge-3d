"""Single-application ribbon for a projected, tapered ridge or cut. Blender + NumPy."""
import math

import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree


def need(ok, msg):
    if not ok:
        raise ValueError('profile: '+msg)


def scalar(x):
    need(type(x) in (float,int) and math.isfinite(x), 'expected finite scalar')
    return float(x)


def values(x,n):
    if type(x) in (float,int):
        return np.full(n,scalar(x))
    need(isinstance(x,list) and len(x)==n, 'array length must match anchors')
    return np.array([scalar(a) for a in x])


def norm(x):
    length=np.linalg.norm(x)
    need(length>1e-11, 'ambiguous turn or normal, split the stroke')
    return x/length


def smooth(x):
    x=np.clip(x,0.,1.)
    return x*x*(3.-2.*x)


def frames(brush,points,ray,reach,width):
    # Keep real corners, resample by global arc length. Collinear anchors only
    # change explicit width/depth controls, never the number of brush stamps.
    seg=np.diff(points,axis=0)
    lens=np.linalg.norm(seg,axis=1)
    need(np.all(lens>1e-10),'coincident path anchors')
    s=np.r_[0.,np.cumsum(lens)]
    directions=seg/lens[:,None]
    corners=np.linalg.norm(np.diff(directions,axis=0),axis=1)>1e-6
    count=max(2,math.ceil(s[-1]/(.23*width)))
    need(count<=24000,'split an extremely long or fine stroke')
    stations=np.unique(np.r_[np.linspace(0.,s[-1],count+1),s[1:-1][corners]])
    stations=stations[np.r_[True,np.diff(stations)>1e-6*width]]
    coords=np.column_stack([np.interp(stations,s,p) for p in points.T])
    tree=brush.bvh()
    path=[]; normals=[]
    for p in coords:
        q,n,face,_=tree.ray_cast(Vector(p-reach*ray),Vector(ray),2*reach)
        need(face is not None and np.dot(n,ray)<-.16,'ray missed, hit back or grazed the surface')
        path.append(np.asarray(q))
        tri=brush.tris[face]
        a,b,c=brush.co[tri]
        uv=np.linalg.lstsq(np.array([b-a,c-a]).T,np.asarray(q)-a,rcond=None)[0]
        normals.append(norm(np.r_[1-uv.sum(),uv]@brush.vn[tri]))
    path=np.array(path)
    ds=np.linalg.norm(np.diff(path,axis=0),axis=1)
    need(ds.min()>width*1e-7 and ds.max()<width*.85,'discontinuous path or grazing view')
    normals=np.array(normals)
    need(np.min(normals@(-ray))>.15,'surface folded relative to the ray')
    return path,normals,stations,s,np.r_[0.,np.cumsum(ds)]


def cross_section(tree,q,n,axis,r,reach):
    # Probe the actual surface on either side of the stroke before and after moving vertices.
    heights=[]; faces=[]
    for u in np.linspace(-1.14,1.14,39):
        _,normal,face,dist=tree.ray_cast(Vector(q+axis*r*u+n*reach),Vector(-n),2.*reach)
        need(face is not None and normal.dot(Vector(n))>.04,'cross-section missed or grazed, change reach or split')
        heights.append(reach-dist);faces.append(face)
    return np.array(heights),np.array(faces)


def half_height(y):
    peak=int(np.argmax(y));half=y[peak]*.5
    need(half>0,'no height change of expected sign')
    def edge(d):
        j=peak
        while 0<=j+d<len(y) and y[j+d]>=half:
            j+=d
        need(0<=j+d<len(y),'unbounded cut, check crossing strokes or masks')
        return j+d*(y[j]-half)/(y[j]-y[j+d])
    return (edge(1)-edge(-1))*.06,float(y[peak])


def sculpt_profile(brush,step,R,translation,unit):
    allowed={'type','points_m','ray','reach_m','radius_m','depth_m','left_lip_m',
             'right_lip_m','taper_m','min_segments','protect'}
    need(not set(step)-allowed,'unknown fields '+str(set(step)-allowed))
    raw=step['points_m']
    need(isinstance(raw,list) and len(raw)>=2,'use at least two anchors')
    def local(p):
        need(isinstance(p,list) and len(p)==3,'expected three world coordinates')
        return R.T@(values(p,3)/unit-translation)
    points=np.array([local(p) for p in raw])
    need(isinstance(step.get('ray'),list),'supply a front-to-surface ray')
    direction=norm(R.T@values(step['ray'],3))
    radii=values(step['radius_m'],len(raw))/unit
    depths=values(step['depth_m'],len(raw))/unit
    lips=[values(step.get(a+'_lip_m',0.),len(raw))/unit for a in ('left','right')]
    need(radii.min()>0 and (depths.min()>0 or depths.max()<0),'positive widths and same-sign nonzero depths required')
    reach=scalar(step.get('reach_m',float(radii.max()*unit)))/unit
    need(reach>max(np.max(np.abs(p)) for p in (depths,*lips)),'reach must cover displacement')
    taper=values(step.get('taper_m',[float(radii[0]*unit),float(radii[-1]*unit)]),2)/unit
    need(taper.min()>0,'two positive taper lengths required')
    minimum=step.get('min_segments',4)
    need(type(minimum)==int and minimum>=3,'min_segments must be at least 3')
    co=brush.co
    mask=np.clip(brush.mask.copy(),0.,1.)
    for item in step.get('protect',[]):
        need(set(item)=={'center_m','radius_m'},'protect requires center_m and radius_m')
        r=scalar(item['radius_m'])/unit
        need(r>0,'mask radius must be positive')
        mask=np.maximum(mask,smooth((1.-np.linalg.norm(co-local(item['center_m']),axis=1)/r)*4))
    moved=np.zeros(len(co))
    probes=[]
    resolution=[]
    hidden=0
    for mirror in ([1,-1] if brush.symmetry_x else [1]):
        flip=np.array([mirror,1,1])
        ray=direction*flip
        P,N,u,s,d=frames(brush,points*flip,ray,reach,radii.min())
        need(taper.sum()<=d[-1],'taper longer than stroke')
        control=np.array([np.interp(u,s,p) for p in (radii,depths,*lips)])
        def fade(t):
            return smooth(t/taper[0])*smooth((d[-1]-t)/taper[1])
        # Local candidates only. A single nearest segment owns each vertex.
        margin=1.75*radii.max()
        ids=np.flatnonzero(np.all((co>=P.min(0)-margin)&(co<=P.max(0)+margin),axis=1))
        need(len(ids)>0,'no nearby vertices, subdivide locally')
        kd=KDTree(len(ids))
        for j in ids:kd.insert(Vector(co[j]),int(j))
        kd.balance()
        near=np.full(len(co),np.inf)
        amp=np.zeros(len(co))
        for i,(a,b) in enumerate(zip(P,P[1:])):
            ab=b-a
            found=kd.find_range(Vector((a+b)*.5),1.71*max(control[0,i:i+2])+.5*np.linalg.norm(ab))
            if not found:continue
            k=np.array([idx for _,idx,_ in found])
            t=np.clip((co[k]-a)@ab/(ab@ab),0.,1.)
            v=co[k]-a-t[:,None]*ab
            ds=np.linalg.norm(v,axis=1)
            keep=ds<near[k]
            k,t,v,ds=k[keep],t[keep],v[keep],ds[keep]
            if len(k)==0:continue
            near[k]=ds
            w,h,left,right=control[:,i,None]*(1.-t)+control[:,i+1,None]*t
            ramp=fade(d[i]*(1.-t)+d[i+1]*t)
            x=ds/(w*(.38+.62*ramp))
            side=v@np.cross(N[i]+N[i+1],ab)*mirror
            lip=np.where(side>=0,left,right)
            normal_ok=(brush.vn[k]@(N[i]+N[i+1])>.4)&(brush.vn[k]@ray<-.12)
            amp[k]=ramp*(-h*(1.-smooth(x))+lip*(1.-smooth(abs(x-1.17)/.52)))*normal_ok
        amp*=(1.-mask)
        tree=brush.bvh()
        # Reject vertices on another layer, even if that layer has the same facing.
        eps=max(2e-8,1e-6*reach,2e-7*np.abs(co[ids]).max())
        for j in np.flatnonzero(abs(amp)>1e-11):
            if tree.ray_cast(Vector(co[j]-ray*reach),Vector(ray),max(0.,reach-eps))[2] is not None:
                amp[j]=0.;hidden+=1
            elif amp[j]<-eps:
                n=brush.vn[j]
                need(tree.ray_cast(Vector(co[j]-eps*n),Vector(-n),-amp[j])[2] is None,
                     'cut reaches another layer, reduce depth or protect the thin area')
        pick=abs(amp)>abs(moved)
        moved[pick]=amp[pick]
        # Resolve the projected size of actual mesh triangles, not just probe pixel spacing.
        for i in range(1,len(d)-1):
            ramp=fade(d[i])
            if ramp<.62:continue
            q,n=P[i],N[i]
            axis=norm(np.cross(n,P[i+1]-P[i-1]))
            r=control[0,i]*(.38+.62*ramp)
            H,faces=cross_section(tree,q,n,axis,r,reach)
            tris=brush.tris[faces[10:29]]
            weight=mask[tris]
            if weight.min()>=.999:continue
            edge=np.max(np.ptp((co[tris]-q)@axis,axis=1))
            need(edge>1e-12,'degenerate triangles')
            resolution.append(float(r/edge))
            need(r/edge>=minimum-.0001,
                 f'insufficient mesh resolution at {d[i]*unit:.6g} m: {r/edge:.2f} spans across width, need {minimum}. Subdivide locally.')
            if weight.max()<.01 and ramp>.95:
                probes.append((q,n,axis,r,reach,H,-control[1,i]*ramp,mirror,d[i]))
    need(probes,'no unmasked full-width stations, shorten tapers or split path')
    candidate=co+moved[:,None]*brush.vn
    tri=brush.tris[(abs(moved[brush.tris])>0).any(axis=1)]
    def face_normals(p):
        a,b,c=p[tri].transpose(1,0,2)
        return np.cross(b-a,c-a)
    need(len(tri)>0 and ((face_normals(co)*face_normals(candidate)).sum(1)>0).all(),
         'empty stroke or inverted face, adjust depth or local density')
    brush.co[:]=candidate
    brush._normals()
    rows=[]
    for q,n,axis,r,limit,H,h,mirror,distance in probes:
        after,_=cross_section(brush.bvh(),q,n,axis,r,limit)
        ratio,peak=half_height((after-H)*np.sign(h))
        need(.58<=ratio<=1.52 and .57<=peak/abs(h)<=1.44,
             f'profile lost at {distance*unit:.6g} m: width ratio {ratio:.3f}, depth ratio {peak/abs(h):.3f}')
        rows.append(dict(position_m=float(distance*unit),mirrored=mirror<0,
                         target_width_m=float(r*unit),width_m=float(ratio*r*unit),
                         target_height_m=float(h*unit),height_m=float(np.sign(h)*peak*unit)))
    return {'cross_sections':rows,'min_spans':min(resolution),'occluded':hidden}

