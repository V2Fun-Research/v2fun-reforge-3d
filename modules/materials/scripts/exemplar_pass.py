"""Evidence-linked Blender prepass before AO and median-constrained detail collection.
The adapter touches no image nodes, UVs, G endpoints, mask controls or other parts.
"""
from pathlib import Path
import json,hashlib
import numpy as np
import exemplar_relief as ex
import ao_response

def _digest(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()
def _read(p):return json.loads(Path(p).read_text('utf-8-sig'))

def validate_plan(doc):
    if not isinstance(doc,dict) or set(doc)-{'schema','slots'} or doc.get('schema')!='exemplar-relief-v1' or not isinstance(doc.get('slots'),dict) or not doc['slots']:
        raise ValueError('A slot-to-exemplar plan is required')
    for key,cfg in doc['slots'].items():
        if (not key or not isinstance(cfg,dict) or cfg.get('family') not in ex.RECIPES or
            not isinstance(cfg.get('source'),str) or not cfg['source'] or
            not isinstance(cfg.get('evidence'),str) or not cfg['evidence'].strip()):
            raise ValueError('Missing region evidence')
        if cfg.get('expose_metal') and not (cfg['family']=='coated' and cfg.get('substrate_note')):
            raise ValueError('Require explicit evidence of exposed conducting substrate')
        if not 0<=cfg.get('edge_mm',0)<=48:raise ValueError('Check edge scale in mm')
        if cfg.get('tracks_mm') and (not cfg.get('track_note') or cfg['family']=='woven'):
            raise ValueError('Require an observed class of directional scratches')
        def scalar(x,lo,hi):return type(x) in (int,float) and lo<=x<=hi
        def vec(v):return isinstance(v,list) and len(v)==3 and all(scalar(x,-1e8,1.e8) for x in v)
        if (set(cfg)-{'amount','source','family','seed','axis','aspect','period_mm','evidence','objects',
                      'edge_mm','tracks_mm','track_note','expose_metal','substrate_note','patches'} or
            not scalar(cfg.get('amount'),.0001,1.5) or not scalar(cfg.get('period_mm'),4.,100000.) or
            not scalar(cfg.get('aspect',1.),1.,5.) or not scalar(cfg.get('edge_mm',0),0.,48.) or
            type(cfg.get('seed'))!=int or cfg['seed']<0 or type(cfg.get('expose_metal',False))!=bool or
            ('axis' in cfg and (not vec(cfg['axis']) or np.linalg.norm(cfg['axis'])<1e-5))):
            raise ValueError('Check the registered grain, period, amplitude and options of '+key)
        if 'objects' in cfg and (not isinstance(cfg['objects'],list) or not cfg['objects'] or
            not all(isinstance(v,str) and v.strip() for v in cfg['objects'])):raise ValueError('Specify receiver names')
        if 'tracks_mm' in cfg:
            track=cfg['tracks_mm']
            if (not isinstance(track,list) or len(track)!=2 or not scalar(track[0],.025,10.) or
                not scalar(track[1],.1,500.) or track[1]<=4.*track[0]):
                raise ValueError('Review hairline and contact scales')
        if not isinstance(cfg.get('patches',[]),list):raise ValueError('Patches should be a list')
        for a in cfg.get('patches',[]):
            if (not isinstance(a,dict) or set(a)!={'mode','center_mm','radii_mm','object','strength','evidence'} or
                not isinstance(a['object'],str) or not a['object'] or not isinstance(a['evidence'],str) or
                not a['evidence'].strip() or a['mode'] not in ('rub','fade','deposit') or not vec(a['center_mm']) or
                not vec(a['radii_mm']) or min(a['radii_mm'])<=0. or not scalar(a['strength'],.001,1.)):
                raise ValueError('Review patch placement, mechanism and evidence')
    return doc

def _attribute(d,name):
    m=d.part.obj.data
    attr=m.attributes.get(name)
    if not attr:return np.zeros(len(d.p),'f')
    if attr.domain!='POINT' or attr.data_type!='FLOAT':raise TypeError(name)
    v=np.empty(len(m.vertices),'f');attr.data.foreach_get('value',v)
    return np.einsum('ij,ij->i',d.weights,v[d.vertices]).clip(-1,1)

def _turn(d,width):
    """Measure in scene metres from actual convex ridges, including long bevels."""
    if width<=0:return 0.
    from bend_field import MetricBends
    q=d.part
    if not hasattr(q,'relief_bends'):
        mesh=q.obj.data
        t=np.empty((len(mesh.loop_triangles),3),'i')
        mesh.loop_triangles.foreach_get('vertices',t.ravel())
        mat=np.asarray(q.obj.matrix_world)[:3,:3]
        q.relief_bends=MetricBends(q.p,t,np.sign(np.linalg.det(mat)))
    return q.relief_bends.sample(d.world,d.n,width)

class Pass:
    def __init__(self,root):
        self.root=Path(root)
        self.path=self.root/'evidence/relief-plan.json'
        self.plan=validate_plan(_read(self.path))
        self.source=_digest(self.path)
        self.code={k:_digest(Path(__file__).with_name(k)) for k in ('exemplar_pass.py','exemplar_relief.py','bend_field.py','metric_visibility.py','ao_response.py')}
        self.slots={}
        self.visibility={}
        self.donors={}
    def process(self,d):
        cfg=self.plan['slots'].get(d.mat)
        if not cfg or d.profile=='protected':return
        if cfg.get('objects') and d.obj not in cfg['objects']:return
        donor=ex.load_cc0(cfg['source'])
        self.donors[donor.key]=donor.stats
        one=np.ones(len(d.rough),'f')
        protected=np.broadcast_to(getattr(d,'protect',0.),one.shape)
        # Protect existing markings even when the source antialiases at their edges.
        valid=one*(protected<=0)
        seat=np.broadcast_to(getattr(d,'proximity',0.),one.shape).clip(0,1)
        slide=seat if d.turning else 0.
        dent=_attribute(d,'ImpactHeight')
        fold=_attribute(d,'FoldHeight')
        edge=_turn(d,cfg.get('edge_mm',0)*1e-3)
        r=ex.apply(donor,cfg,d.p,d.n,color=d.color,g=np.clip(d.rough,0,1),metal=np.clip(d.metal,0,1),
            receiver=d.obj,valid=valid,dent=dent,fold=fold,edge=edge,seat=0. if d.turning else seat,sliding=slide)
        ok=valid>0
        row=self.slots.setdefault(d.mat,dict(texels=0,eligible=0,objects=set(),source=donor.key,
              pigment=0,relief=0,fine=0,metal=0,tracks=0,lips=0,impacts=0,folds=0,patches=[0]*len(cfg.get('patches',[]))))
        for ix,x in enumerate(cfg.get('patches',())):
            if x['object']!=d.obj:continue
            coverage=np.max(ex.patch_field(d.p,d.obj,[x]),axis=0)
            row['patches'][ix]+=int(np.sum((coverage>.002)&ok))
        if np.any(r['signal'][~ok]) or np.any(r['height'][~ok]) or np.any(r['relief'][~ok]):
            raise AssertionError('A protected texel received relief')
        row['texels']+=len(one);row['eligible']+=int(ok.sum());row['objects'].add(d.obj)
        for key,test in [
             ('pigment',np.max(abs(r['color']-d.color),axis=1)>.002),
             ('relief',(np.linalg.norm(r['relief'],axis=1)>.006)|(abs(r['height'])>2.e-6)),
             ('fine',abs(r['signal'])>.15),('metal',abs(r['metal']-d.metal)>.012),
             ('tracks',r['track']>.12),('lips',r['shoulder']>.12),
             ('impacts',abs(dent)>.08),('folds',abs(fold)>.075)]:
            row[key]+=int(np.count_nonzero(test&ok))
        d.color[ok]=r['color'][ok]
        d.metal[ok]=r['metal'][ok]
        d.height[ok]+=r['height'][ok]
        d.relief[ok]+=r['relief'][ok]
        d.micro=np.clip(getattr(d,'micro',0.)+.79*r['signal'],-1.,1.).astype('f')
        # A cut or stain is never treated as occlusion. Keep the signed, measured
        # geometric support for a draped valley separate from the pigment.
        if d.profile in ('textile','leather'):
            support=np.maximum(0.,fold)*ex._s((1.-d.ao_raw-.055)*4.)*valid
            d.fold_support=np.maximum(getattr(d,'fold_support',0.),support)
    def compare_ao(self,d,ao,near,wide,final,**options):
        """Ablate ONLY the additional visibility remap, on identical covered samples."""
        old=ao_response.pack8(ao_response.grade(ao,near,wide,depth_gain=0.,**options))
        cur=ao_response.pack8(final)
        if (cur>old).any():raise AssertionError('Unintended lightening')
        row=self.visibility.setdefault(d.mat,dict(texels=0,darker=0,open_changed=0,old_sum=0,new_sum=0,
                                                    shadow_count=0,shadow_before=0,shadow_after=0))
        row['texels']+=len(cur)
        row['darker']+=int((cur<old).sum())
        row['open_changed']+=int(((cur!=old)&(near>=1.)&(wide>=1.)).sum())
        row['old_sum']+=int(old.sum());row['new_sum']+=int(cur.sum())
        mid=(old<230)&(old>60)
        row['shadow_count']+=int(mid.sum())
        row['shadow_before']+=int(old[mid].sum());row['shadow_after']+=int(cur[mid].sum())
        if row['open_changed']:raise AssertionError('Open surface modified')
    def finish(self,asset):
        if self.source!=_digest(self.path):raise ValueError('Changed material plan during bake')
        if set(self.slots)!=set(self.plan['slots']):raise ValueError('Unapplied receivers '+str(set(self.plan['slots'])-set(self.slots)))
        for k,v in self.slots.items():
            if not v['eligible'] or not v['pigment'] or not v['relief']:raise ValueError('Empty relief '+k)
            if not all(v['patches']):raise ValueError('Unregistered patch on '+k+' '+str(v['patches']))
            if set(self.plan['slots'][k].get('objects',[]))-v['objects']:raise ValueError('Missing requested part '+k)
            v['objects']=sorted(v['objects'])
        if any(_digest(Path(__file__).with_name(k))!=v for k,v in self.code.items()):
            raise ValueError('Pipeline changed during bake')
        doc=dict(schema=self.plan['schema'],asset=_digest(asset),plan=self.source,
             algorithms=self.code,
             depth_gain=ao_response.DEPTH_GAIN,donors=self.donors,slots=self.slots,visibility=self.visibility)
        (self.path.parent/'relief-result.json').write_text(json.dumps(doc,ensure_ascii=False,allow_nan=False,indent=2),'utf8')
        return doc
