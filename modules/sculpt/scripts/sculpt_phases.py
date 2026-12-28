"""Measure primary volume and secondary structure before detailing a new reconstruction."""
import os, subprocess,sys,hashlib,json,argparse
from pathlib import Path
from substrate import materials
PHASES=('primary','secondary')
REVIEW={'primary':('art','cloud','axis','mass','join','rigidity','protected'),
        'secondary':('art','cloud','flow','taper','negative_space','join','protected')}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def sha(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
        return h.hexdigest()
def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def write(path,data):
    tmp=path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    tmp.replace(path)
def decision(note,phase):
    require(isinstance(note,dict) and note.get('accepted') is True,'Review actual views and correct issues before accepting')
    for key in REVIEW[phase]:
        v=note.get(key)
        require(isinstance(v,str) and v.strip().lower() not in ('','-','…','...','ok','pass','yes','通过','待确认','无','todo','待补'),'Missing visual judgement '+key)
def signed(root,stage):
    hist={}
    for phase in PHASES:
        out=root/'evidence'/('forms-'+phase)
        key=out/'review.json'
        require(key.is_file(),'Complete sculpt phase first: '+phase)
        data=read(key)
        require(data['links']==links(root,phase,hist),'Changed input, mesh or assessment. Review '+phase+' again')
        decision(data['observations'],phase)
        hist[phase]=sha(key)
        if phase==stage:break
    return hist
def links(root,phase,history):
    e=root/'evidence';folder=e/('forms-'+phase)
    src=root/'assembly'/(phase+'.blend')
    cloud=root/'source-models/mesh.glb'
    cfg=e/'sculpt-forms.json'
    art=list((root/'original').glob('art.*'))
    require(len(art)==1,'Single original/art image required')
    report=read(folder/'forms.json')
    require(report['passed'] and report['candidate']['sha256']==sha(src) and report['cloud']['sha256']==sha(cloud) and
            report['plan_sha256']==sha(cfg) and report.get('phase')==phase and report['depth_sha256']==sha(folder/'depth.npz'),'Stale, failed or unmeasured '+phase)
    pictures={v['id']:sha(folder/('view-'+str(i)+'.png')) for i,v in enumerate(read(cfg)['views'])}
    require(set(pictures)==set(report['views']),'Missing projection')
    if phase=='secondary':
        prior=read(e/'forms-primary/forms.json')
        require(prior['candidate']['sha256']!=report['candidate']['sha256'] and prior['depth_sha256']!=report['depth_sha256'],
                'Secondary stage repeated primary. Check the geometry and views before continuing.')
        require(report.get('previous')==history.get('primary'),'Review primary volume before measuring secondary')
    result=dict(art=sha(art[0]),cloud=report['cloud']['sha256'],plan=sha(cfg),mesh=sha(src),report=sha(folder/'forms.json'),views=pictures,previous=history.copy())
    if phase=='secondary':
        from measure_layers import link
        token=link(root,phase)
        if token:result['layer_measurement']=token
        import assembly_delta
        integrity=assembly_delta.link(root,phase)
        if integrity:result['assembly']=integrity
    return result

def process(root,phase,blender,review):
    e=root/'evidence';plan=e/'sculpt-forms.json'; data=read(plan);materials(data)
    prev=signed(root,'primary') if phase=='secondary' else {}
    folder=e/('forms-'+phase);folder.mkdir(exist_ok=True,parents=True)
    if review:
        note=read(review);decision(note,phase)
        write(folder/'review.json',dict(links=links(root,phase,prev),observations=note))
        print('Recorded '+phase+' assessment.');return
    src=root/'assembly'/(phase+'.blend')
    require(src.is_file(),'Save a distinct '+str(src))
    args=[str(blender),'-b','--factory-startup','--disable-autoexec',str(src),'--python-exit-code','1','-P',str(Path(__file__).with_name('compare_forms.py')),'--',
          str(plan),str(root/'source-models/mesh.glb'),'@open',str(folder),phase,prev.get('primary','')]
    result=subprocess.run(args,cwd=root,env={k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')})
    if result.returncode not in (0,2) or not (folder/'forms.json').is_file():raise RuntimeError('Check Blender log')
    from plot_forms import render
    for i,v in enumerate(data['views']):
        render(plan,[folder],[v['id']],folder/('view-'+str(i)+'.png'),['V2Fun',phase.capitalize()])
    require(result.returncode==0,'Structural limit exceeded. Inspect the paired views and revise the volume.')
    if phase=='secondary':
        from measure_layers import link
        link(root,phase,blender)
        import assembly_delta
        if assembly_delta.link(root,phase,blender):assembly_delta.link(root,phase)
    print('Inspect the paired views, then record observations in '+str(folder))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('project',type=Path)
    p.add_argument('--stage',choices=PHASES,required=True)
    p.add_argument('--review',type=Path)
    p.add_argument('--blender',default='blender')
    a=p.parse_args()
    process(a.project.resolve(),a.stage,a.blender,a.review)
