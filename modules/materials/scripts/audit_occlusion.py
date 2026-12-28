"""Measure physical AO controls from the assembly bake. Work on data values, never display gamma."""
import json,argparse
from pathlib import Path
import numpy as np
from PIL import Image

def measure(folder):
    r=json.loads((folder/'response.json').read_text(encoding='utf-8-sig'))
    v=r['occlusion']
    pixels=np.asarray(Image.open(folder/'AOCompare.png').convert('RGB'))
    if pixels.shape[:2]!=(r['size'],r['size']):raise ValueError('Control size mismatch')
    a,b,c=(255-pixels[:,:,i] for i in range(3))
    last=c
    layer=r.get('ao_response')
    if layer is not None:
        control=np.asarray(Image.open(folder/'AOLayer.png').convert('RGB'))
        if control.shape!=pixels.shape:raise ValueError('AO layer control size mismatch')
        c=255-control[:,:,0]
    ratios=np.array(r['expanded_distances'])/np.array(r['distance_scene_units'])
    upper=min(120,int(v['knee']*255/v['contrast']-.5))
    mid=(b>=16)&(b<=upper)
    count=int(mid.sum())
    ratio=float(np.median(c[mid]/b[mid])) if count else None
    failures=[]
    if not np.allclose(ratios,v['range']):failures.append('sampling radii')
    # RGB8 quantization can drop the unrounded illumination deficit below half a code.
    if np.any(c[b==0]>np.ceil(v['contrast']*.5)):failures.append('open surface bias')
    if v['contrast']!=1 and np.max(c)>np.ceil(v['limit']*255):failures.append('crushed occlusion')
    if count and np.max(np.abs(b[mid]*float(v['contrast'])-c[mid]))>.5*(1+v['contrast'])+.001:failures.append('midrange amplification')
    if np.count_nonzero(a!=last)!=r['ao_changes']:failures.append('stale control')
    if failures:raise ValueError('Check: '+', '.join(failures))
    rough=np.asarray(Image.open(folder/'RoughCompare.png').convert('RGB'))
    if layer is not None:
        final=np.asarray(Image.open(folder/'AssemblyORM.png').convert('RGB'))
        base=np.asarray(Image.open(folder/'ControlORM.png').convert('RGB'))
        if not np.array_equal(final[:,:,0],pixels[:,:,2]) or not np.array_equal(final[:,:,1],rough[:,:,2]):
            raise ValueError('Controls do not represent the final ORM')
        if not np.array_equal(final[:,:,2],base[:,:,2]):raise ValueError('Metal channel changed')
        if not np.array_equal(final[:,:,0],base[:,:,0]):raise ValueError('AO control is inconsistent')
        endpoint=final[:,:,1]
        if 'rough_detail' in layer:
            from audit_rough_detail import Meter
            info=layer['rough_detail']
            marks=np.asarray(Image.open(folder/'RoughDetail.png').convert('RGB'))
            routes=np.asarray(Image.open(folder/'RoughNodes.png').convert('RGB'))
            if marks.shape!=control.shape or routes.shape!=control.shape:raise ValueError('Bad control size')
            ids=routes[:,:,0].astype('i4')+256*routes[:,:,1].astype('i4')
            if ids.max()>len(info['parts']) or not ids.any():raise ValueError('Invalid receiver ID')
            base_delta=marks[:,:,1].astype('i2')-control[:,:,1]
            if not np.array_equal(base_delta,endpoint.astype('i2')-marks[:,:,0]) or np.any((base_delta!=0)&(marks[:,:,2]==0)):
                raise ValueError('Micro layer leaked')
            for name,rec in info['materials'].items():
                nodes=[int(i) for i,slot in info['parts'].items() if slot==name]
                chosen=np.isin(ids,nodes)
                meter=Meter()
                meter.feed(control[:,:,1][chosen],endpoint[chosen],marks[chosen],routes[chosen])
                result=meter.result()
                if result['texels']!=rec['texels'] or result['nodes']!=rec['nodes'] or result['raised']!=rec['rougher'] or result['lowered']!=rec['smoother']:
                    raise ValueError('Incorrect active detail totals')
            endpoint=marks[:,:,0]
        change=endpoint.astype('i2')-control[:,:,1]
        counts={'rougher':int(np.sum(change>0)),'smoother':int(np.sum(change<0)),
                'changed_ao':int(np.sum(last!=c)),'signal_pixels':int(np.count_nonzero(control[:,:,2])),
                'outside':int(np.sum((change!=0)&(control[:,:,2]==0)))}
        if counts['outside'] or any(counts[k]!=layer[k] for k in counts):
            raise ValueError('Stale or leaking AO response')
        if (layer['strength']==0 and change.any()) or (layer['amount']==0 and counts['changed_ao']):
            raise ValueError('Disabled channel changed')
    if np.any(rough[:,:,2]<rough[:,:,1]) and not (r.get('surface_rules')==0):
        # A negative exposure can come from legacy authored data, distinguish it from dry deposition.
        nonmonotone=int(np.count_nonzero(rough[:,:,2]<rough[:,:,1]))
    else:nonmonotone=0
    return dict(status='measured' if count else 'insufficient_midtones',radius_ratios=ratios.tolist(),
        sample_count=count,middle_codes=[16,upper],median_darkness_gain=ratio,expanded_mid_gain=v['contrast'],
        white_open_max_code_shift=int(c[b==0].max(initial=0)),minimum_final_visibility=int(255-last.max()),ao_layer=layer,
        counts_including_padding_above_10pct=[int(np.count_nonzero(x>=26)) for x in (a,b,last)],
        changed_by_range=int(np.count_nonzero(a!=b)),changed_by_curve=int(np.count_nonzero(b!=c)),
        roughness_at_or_above_249=[int(np.count_nonzero(rough[:,:,i]>=249)) for i in range(3)],
        lowered_in_last_step=nonmonotone)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('textures',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    summary=measure(a.textures)
    a.out.write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(summary)
