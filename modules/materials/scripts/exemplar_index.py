"""Look up verified secondary texture sources by measured response, without network access.

Build using the same Blender as the bake. Search uses normal Python, manually
nominated process groups, and optional targets or a shortlist of candidate IDs.
"""
from pathlib import Path
import argparse,json,math,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import cc0_library as cc

INDEX=HERE.parent/'assets/exemplar-index.json'
SCHEMA='cc0-exemplar-index-v1'
FIELDS=('macro','meso','fine','roughness','roughness_sd','slope','correlation')

def identity():
    return {p.name:cc.sha(p) for p in (cc.ROOT/'catalog.js',cc.ROOT/'licenses.csv',
                                      HERE/'exemplar_relief.py',HERE/'exemplar_index.py')}
def check(ok,reason):
    if not ok:raise ValueError(reason)
def records():
    return {k:r for k,r in cc.inventory().items() if r['kind']=='pbr' and
            r['license']=='CC0-1.0' and cc.CORE<=set(r['channels'])}

def build(output):
    import bpy
    from exemplar_relief import load_cc0
    check(not output.exists() and not output.is_symlink(),'Use a new JSON output file')
    check(output.suffix=='.json','Expected a .json file')
    files=identity()
    items={}
    for key in sorted(records()):
        stats=load_cc0(key).stats
        items[key]=stats
        if len(items)%10==0:print('Extracted',len(items),'tiles',flush=True)
    check(files==identity(),'Inputs changed while measuring the library')
    data=dict(schema=SCHEMA,files=files,blender=bpy.app.version_string,items=items)
    validate(data,records())
    with output.open('x',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)
    print('Indexed',len(items),'PBR exemplars',flush=True)

def metrics(row):
    return dict(zip(FIELDS,[*row['bands_rms'],row['roughness_median'],row['roughness_sigma'],
                             row['slope_rms'],row['pigment_roughness_correlation']]))

def validate(doc,registered):
    check(doc['schema']==SCHEMA and doc['files']==identity(),'Regenerate stale exemplar index in Blender')
    check(doc['items'].keys()==registered.keys() and registered,'Registration mismatch')
    for k,item in doc['items'].items():
        vals=metrics(item)
        check(item['source']==k and cc.validsha(item['signature']) and len(item['bands_rms'])==3 and
            item['size']==registered[k]['channels']['Color']['pixels'] and
            all(type(a) in (int,float) and math.isfinite(a) for a in vals.values()) and
            all(v>=0 for n,v in vals.items() if n!='correlation') and
            abs(vals['correlation'])<=1.0001 and vals['roughness']<=1 and vals['roughness_sd']<=.5001,
            'Invalid material statistics '+k)
    return doc['items']

def rank(registered,items,targets,*,groups=(),ids=(),exclude=(),limit=5):
    # Use perceptual ratios for positive amplitudes and numeric differences for
    # roughness and signed correlation. No automatic changes to a receiver.
    check(bool(groups or ids),'Nominate candidate groups or IDs after reviewing the artwork')
    known={v[n] for v in registered.values() for n in ('group','category')}
    check(not set(groups)-known and not set(ids)-registered.keys() and not set(exclude)-registered.keys(),
          'Unknown group or ID, or non-PBR source')
    check(type(limit)==int and limit>=1,'Specify a positive integer limit')
    for n,v in targets.items():
        check(n in FIELDS and type(v) in (int,float) and math.isfinite(v) and v>=(-1 if n=='correlation' else 0)
              and (n in ('macro','meso','fine','slope') or v<=(.5 if n=='roughness_sd' else 1.)),
              'Invalid target '+n)
    def distance(n,v,target):
        if n=='correlation':return (v-target)/.4
        if n=='roughness':return (v-target)/.15
        return math.log2((v+.005)/(target+.005))
    results=[]
    for key,item in registered.items():
        if ((groups and item['group'] not in groups and item['category'] not in groups)
            or (ids and key not in ids) or key in exclude):continue
        vals=metrics(items[key])
        value=(sum(distance(n,vals[n],t)**2 for n,t in targets.items())/max(1,len(targets)))**.5
        results.append(dict(source=key,group=item['group'],category=item['category'],
                            distance=round(value,6) if targets else None,
                            metrics={n:round(v,6) for n,v in vals.items()},asset=item['asset']))
    check(results,'No eligible candidates. Review the group or use a declared local material.')
    return sorted(results,key=lambda v:(v['distance'] or 0.,v['source']))[:limit]

def main(argv):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--build',type=Path)
    ap.add_argument('--index',type=Path,default=INDEX)
    ap.add_argument('--group',action='append',default=[],help='Approved English group or Chinese category, repeatable')
    ap.add_argument('--candidate',action='append',default=[])
    ap.add_argument('--exclude',action='append',default=[])
    ap.add_argument('--like',help='Use another CC0 material as parameter target, excluding that exact source')
    ap.add_argument('--limit',type=int,default=5)
    ap.add_argument('--summary',action='store_true')
    for k in FIELDS:ap.add_argument('--'+k.replace('_','-'),type=float)
    a=ap.parse_args(argv)
    if a.build:return build(a.build)
    registered=records()
    indexed=validate(json.loads(a.index.read_text('utf8')),registered)
    if a.summary:
        print(json.dumps(dict(materials=len(indexed),groups=sorted({v['group'] for v in registered.values()}))))
        return
    if a.like:
        check(a.like in registered,'Invalid target exemplar')
        cc.verify_item(registered[a.like])
        a.exclude.append(a.like)
    params=metrics(indexed[a.like]) if a.like else {}
    params.update({k:getattr(a,k) for k in FIELDS if getattr(a,k) is not None})
    result=rank(registered,indexed,params,groups=a.group,ids=a.candidate,exclude=a.exclude,limit=a.limit)
    for row in result:cc.verify_item(registered[row['source']])
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__':main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
