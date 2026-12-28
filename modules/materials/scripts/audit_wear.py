"""Measure registered high-frequency wear, from the nearest visible triangles only."""
from pathlib import Path
import argparse, json, hashlib
import numpy as np
import probe_surface as ps
import wear_field as wf
from audit_surface_uv import read

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def numbers(v):
    return json.loads(Path(v).read_text(encoding='utf-8-sig'))

def verify(cfg):
    if not cfg.get('events') or cfg['frame']!='blender_z_up':raise ValueError('Empty wear plan or invalid coordinate basis')
    seen=set()
    for ev in cfg['events']:
        if not ev['id'] or ev['id'] in seen or not ev['receivers'] or not ev['region']:raise ValueError('Declare unique field and visible parts')
        seen.add(ev['id'])
        basis=np.asarray(ev['frame'],float)
        if basis.shape!=(3,3) or not np.allclose(basis@basis.T,np.eye(3),atol=1.e-5):raise ValueError('Invalid rest basis')
        if len(ev['size_m'])!=3 or min(ev['size_m'])<=0 or not np.isfinite([ev['origin_m'],ev['size_m']]).all():raise ValueError('Invalid footprint')
        if not (0<ev['wavelength_m']<np.inf and 1<=ev['elongation']<=80 and 0<ev['strength']<=1 and .5<ev.get('art_weight',.8)<=1):raise ValueError('Invalid frequency or weight')
        if not (np.isfinite(ev['angle_deg']) and 0<=ev['angle_deg']<180):raise ValueError('Angle out of range')
        for k,shape,low,high in [('colors',(5,3),0,255),('depth_um',(5,),-np.inf,np.inf),('metallic',(5,),0,1),('roughness',(5,),0,1)]:
            f=np.asarray(ev[k],float)
            if f.shape!=shape or not np.isfinite(f).all() or f.min()<low or f.max()>high:raise ValueError('Invalid layer responses '+k)
        if not any(s['role']=='track' and s.get('directional',True) for s in ev['strips']):raise ValueError('No directional sample')
        if not any(s['role']=='track' and {'broad','normal_span','roughness_span'}<=set(s['limits']) for s in ev['strips']):raise ValueError('Measure macro contrast and physical response')
        for a in ev['strips']:
            for b in ev['strips']:
                if a['role']==b['role']:continue
                for key in ('art_box','box','cloud_box'):
                    x,y,r,t=a[key];i,j,u,v=b[key]
                    if max(x,i)<min(r,u) and max(y,j)<min(t,v):raise ValueError('Reserve overlaps track')
        roles=set()
        for r in ev['strips']:
            if r['node'] not in ev['receivers']:raise ValueError('Sample on wrong receiver')
            if r['role'] not in ('track','reserve'):raise ValueError('Register a marked track and untouched reserve')
            roles.add(r['role'])
            if min(r['box'][2]-r['box'][0],r['box'][3]-r['box'][1])<8:raise ValueError('Too few model pixels')
            if not 0.85<=r.get('min_visible',.95)<=1:raise ValueError('Insufficient visible support')
            if r['role']=='track':
                if not {'tone','fine','span','middle'}<=set(r['limits']):raise ValueError('Need tone and multiple frequency bands')
            elif 'tone' not in r['limits']:raise ValueError('Protect the reserve tone')
            for k,lim in r['limits'].items():
                if len(lim)!=2 or not np.isfinite(lim).all() or lim[0]>lim[1]:raise ValueError('Bad limits '+k)
        if roles!={'track','reserve'}:raise ValueError('Missing clean or marked sample')
        if not 0<ev['max_angle_deg']<90 or not 0<ev['min_coherence']<1:raise ValueError('Declare reference direction tolerances')
    return seen

def reference_fields(art,cloud,ev):
    # Validate the aligned full footprints plus independent assessment samples.
    pair=wf.template(wf.patch(art,ev['art_box']),wf.patch(cloud,ev['cloud_box']),ev)
    for s in ev['strips']:
        for src,key in ((art,'art_box'),(cloud,'cloud_box')):
            wf.patch(src,s[key])
    return pair

def hits(scene,box,name):
    if len({i for n,i,*_ in scene if n==name})!=1:raise ValueError('Missing or non-unique receiver '+name)
    owners,tri,weights=ps.first_hits(scene,box)
    visible=np.zeros(owners.shape,bool);counts={}
    for k in np.unique(owners):
        n=scene[k][0] if k>=0 else 'background'
        which=owners==k
        counts[n]=counts.get(n,0)+int(which.sum())
        if n==name:visible|=which
    return owners,tri,weights,visible,counts

def local_footprint(scene,owners,tri,w,valid,cam):
    """Back-project actual visible triangle hits into the intended physical patch."""
    z=np.zeros_like(valid,dtype=float)
    for k in np.unique(owners[valid]):
        i=owners==k
        z[i]=(scene[k][5][tri[i],:,2]*w[i]).sum(axis=1)
    eye=np.array(cam['eye_m'],float)
    ahead=ps.unit(cam['target_m']-eye)
    right=ps.unit(np.cross(ahead,cam['up']))
    up=np.cross(ahead,right)
    basis=np.array([right,up,ahead])
    return z,basis,eye

def placement(scene,owners,tri,w,valid,cam,ev,box):
    z,basis,eye=local_footprint(scene,owners,tri,w,valid,cam)
    y,x=np.indices(valid.shape)
    ij=np.stack([x[valid]+box[0]+.5,y[valid]+box[1]+.5],axis=1)
    ray=(ij-np.array(cam['size'])/2)/cam['focal_px']
    points=eye+np.column_stack((ray,np.ones(len(ray))))@basis*z[valid,None]
    q=(points-np.asarray(ev['origin_m']))@np.asarray(ev['frame']).T/ev['size_m']
    u,v,d=q.T
    coverage=float(np.mean((u>0)&(u<ev.get('fade_u',[0,1])[1])&(v>-.18)&(v<1)&(np.abs(d)<1)))
    mid=points.mean(axis=0)
    cv=(np.stack([mid,mid+np.array(ev['frame'][1])*.001])-eye)@basis.T
    delta=np.diff(cv[:,:2]/cv[:,2:],axis=0)[0]
    angle=float(np.degrees(np.arctan2(delta[1],delta[0]))%180)
    return dict(inside=coverage,projected_angle=angle,center_m=mid.tolist())

def audit(asset,art,plan,visibility_only=False):
    cfg=numbers(plan);verify(cfg)
    cam=cfg['camera']
    with ps.Image.open(art) as source:
        if list(wf.ImageOps.exif_transpose(source).size)!=cam['size']:raise ValueError("Re-register the camera and artwork")
    g,acc,pic,h=read(Path(asset))
    scene=list(ps.geometry(g,acc,cam))
    report=dict(sha256=h,art_sha256=sha(art),plan_sha256=sha(plan),visibility_only=visibility_only,events=[],passed=True)
    root=Path(plan).resolve().parent
    for ev in cfg['events']:
        cloud=(root/ev['cloud_view']).resolve()
        if not cloud.is_relative_to(root):raise ValueError('Cloud crop must be a local evidence file')
        reference_fields(art,cloud,ev)
        item=dict(id=ev['id'],region=ev['region'],strips=[],passed=True,cloud_view_sha256=sha(cloud))
        report['events'].append(item)
        for r in ev['strips']:
            x,y,u,v=r['box']
            if not (0<=x<u<=cam['size'][0] and 0<=y<v<=cam['size'][1]):raise ValueError('Invalid sampling bounds')
            owners,tri,w,valid,counts=hits(scene,r['box'],r['node'])
            row=dict(role=r['role'],node=r['node'],hits=counts,visible=float(valid.mean()),failures=[])
            item['strips'].append(row)
            if valid.mean()<r.get('min_visible',.95):row['failures'].append('receiver')
            if not row['failures'] and r['role']=='track':
                place=placement(scene,owners,tri,w,valid,cam,ev,r['box'])
                row['placement']=place
                if place['inside']<.8:row['failures'].append('outside_footprint')
                if r.get('directional',True) and abs((place['projected_angle']-ev['angle_deg']+90)%180-90)>ev['max_angle_deg']:
                    row['failures'].append('wrong_physical_axis')
            if not visibility_only and not row['failures']:
                rgb=np.zeros(w.shape,'f')
                mr=np.zeros(w.shape,'f')
                for k in np.unique(owners[valid]):
                    sel=owners==k
                    _,_,mat,attrs,ids,*_=scene[k]
                    values=(g,acc,pic,mat,attrs,ids[tri[sel]],w[sel])
                    rgb[sel]=ps.color(*values)
                    mr[sel]=ps.response(*values)
                for key,path in [('art',art),('cloud',cloud)]:
                    ref=wf.patch(path,r[key+'_box'])
                    # Bring both observations to the same normalized footprint before measuring bands.
                    if ref.shape!=rgb.shape:
                        if min(ref.shape[:2])<8:raise ValueError('Cannot resolve frequencies')
                        ref=np.asarray(ps.Image.fromarray(ref.astype('uint8')).resize((u-x,v-y),ps.Image.Resampling.BOX),'f')
                    row[key]=wf.summary(ref,ev['axis'])
                values=wf.summary(rgb,ev['axis'],valid)
                for i,k in enumerate(('normal','roughness','metallic')):
                    values[k+'_span']=float(np.ptp(np.percentile(mr[valid][:,i],[10,90])))
                row['model']=values
                for label,(lo,hi) in r['limits'].items():
                    if not lo<=values[label]<=hi:row['failures'].append(label)
                if r['role']=='track' and r.get('directional',True):
                    theta=ev['angle_deg']
                    ref=row['art']
                    # The plan cannot silently rotate a track or accept undifferentiated grain.
                    if ref['coherence']>=ev['min_coherence'] and abs((ref['angle']-theta+90)%180-90)>ev['max_angle_deg']:
                        row['failures'].append('reference_direction')
                    ratios=dict()
                    for k in ('fine','middle','span'):
                        ref_level=ref[k]
                        if ref_level<.5:continue
                        ratios[k]=values[k]/ref_level
                        if not .4<=ratios[k]<=1.85:row['failures'].append('reference_'+k)
                    row['ratios_to_art']=ratios
                    err=abs((values['angle']-theta+90)%180-90)
                    row['axis_error']=float(err)
                    if err>ev['max_angle_deg'] or values['coherence']<ev['min_coherence']:
                        row['failures'].append('direction')
            if row['failures']:report['passed']=item['passed']=False
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for arg in ('asset','art','plan','out'):ap.add_argument(arg,type=Path)
    ap.add_argument('--visibility-only',action='store_true')
    a=ap.parse_args()
    if a.out.resolve() in [p.resolve() for p in (a.asset,a.art,a.plan)] or a.out.suffix!='.json':ap.error('Use a fresh result path')
    result=audit(a.asset,a.art,a.plan,a.visibility_only)
    a.out.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    raise SystemExit(0 if result['passed'] else 1)
