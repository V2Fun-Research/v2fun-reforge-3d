"""Measure selected interfaces in a static GLB by paired signed normal probes (millimetres)."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from audit_coplanar import collect
from audit_surface_uv import read

def hits(t,origin,direction):
    a,b,c=t.transpose(1,0,2)
    u,v=b-a,c-a
    p=np.cross(direction,v)
    det=np.sum(p*u,axis=1)
    ok=np.abs(det)>1e-12
    inv=np.divide(1.,det,out=np.zeros_like(det),where=ok)
    s=origin-a
    x=np.sum(s*p,axis=1)*inv
    q=np.cross(s,u)
    y=(q@direction)*inv
    z=np.sum(v*q,axis=1)*inv
    return z[ok & (x>=-1e-7) & (y>=-1e-7) & (x+y<=1+1e-7)]

def measure(pair,parts):
    c,n=np.array(pair['center_mm'],float),np.array(pair['axis'],float)
    radius,limit,expected,tol=map(float,[pair['probe_radius_mm'],pair['window_mm'],pair['target_mm'],pair['tolerance_mm']])
    if (c.shape!=(3,) or n.shape!=(3,) or not np.isfinite([*c,*n,radius,limit,expected,tol]).all()
        or np.linalg.norm(n)<1e-9 or min(radius,limit,tol)<=0 or abs(expected)+tol>=limit
        or pair['from']==pair['to']):
        raise ValueError('Invalid measurement, tolerance or search window')
    n/=np.linalg.norm(n)
    u=np.cross(n,np.eye(3)[np.argmin(abs(n))])
    u/=np.linalg.norm(u)
    v=np.cross(n,u)
    sides=[]
    for key in ('from','to'):
        found=[p for p in parts if pair[key] in (p['name'],p['id'])]
        if len(found)!=1:raise ValueError('Require unique node name or index: '+str(pair[key]))
        p=found[0]
        sides.append(p['t'][np.all((p['lo']<=c+radius+limit)&(p['hi']>=c-radius-limit),axis=1)])
    samples=[c]+[c+r*radius*(u*np.cos(a)+v*np.sin(a)) for r in (.55,1.) for a in np.arange(12)*np.pi/6]
    if pair.get('mode','plane')=='radial':
        count=pair.get('samples',256)
        if type(count)!=int or not 16<=count<=4096:raise ValueError('Review circumference sample count')
        samples=[]
        for angle in np.arange(count)*2*np.pi/count:
            r=u*np.cos(angle)+v*np.sin(angle)
            samples.append((c+r*radius,r))
    elif pair.get('mode','plane')=='plane':samples=[(s,n) for s in samples]
    else:raise ValueError('Unknown interface mode')
    gaps=[];miss=[];anchors=[]
    for i,(o,direction) in enumerate(samples):
        aa,bb=[hits(t,o,direction) for t in sides]
        aa=aa[abs(aa)<=limit];bb=bb[abs(bb)<=limit]
        if not len(aa) or not len(bb):
            miss.append(i);continue
        anchors.append(float(aa.max()))
        gaps.append(float(bb.min()-aa.max()))
    err=max((abs(x-expected) for x in gaps),default=None)
    drift=max(map(abs,anchors),default=None)
    return dict(pair=pair,probes=len(samples),hits=len(gaps),missing=miss,min_mm=min(gaps,default=None),max_mm=max(gaps,default=None),
                max_error_mm=err,reference_plane_error_mm=drift,
                passed=not miss and err<=tol and drift<=tol)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for x in ('asset','plan','out'):ap.add_argument(x,type=Path)
    a=ap.parse_args()
    if a.out.suffix.lower()!='.json' or a.out.resolve() in (a.plan.resolve(),a.asset.resolve()):ap.error('Require separate JSON report')
    jobs=json.loads(a.plan.read_text(encoding='utf-8-sig'))['interfaces']
    if not isinstance(jobs,list) or not jobs:ap.error('Provide one or more physical interfaces')
    g,acc,_,_=read(a.asset)
    rep=dict(skipped=[],triangles=0,degenerate_nodes=[],zero_area=0)
    parts=collect(g,acc,rep)
    rows=[measure(row,parts) for row in jobs]
    passed=not rep['skipped'] and all(r['passed'] for r in rows)
    h=hashlib.sha256()
    with a.asset.open('rb') as src:
        for b in iter(lambda:src.read(1048576),b''):h.update(b)
    rep.update(interfaces=rows,passed=passed,sha256=h.hexdigest(),pose='static',planned_probes=sum(r['probes'] for r in rows))
    a.out.write_text(json.dumps(rep,ensure_ascii=False,allow_nan=False,indent=1),encoding='utf-8')
    print(len(rows),'interfaces;',sum(r['passed'] for r in rows),'passed;',sum(r['hits'] for r in rows),'paired probes')
    if not passed:raise SystemExit('Check missed surfaces, anchor drift, gap range and skipped nodes')
if __name__=='__main__':main()
