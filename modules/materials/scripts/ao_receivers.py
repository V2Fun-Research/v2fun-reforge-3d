"""Connect AssemblyResponse evidence to the last AO/roughness layer, by receiving face."""
import numpy as np
import ao_response as ar

def parse(plan):
    spec=plan.get('ao_response',{})
    if not isinstance(spec,dict) or set(spec)-{'amount','strength','contact_lift','depth_gain','receivers'}:
        raise ValueError('Allowed ao_response fields: amount, strength, contact_lift, depth_gain, receivers')
    for k in ('amount','strength','depth_gain'):
        if type(spec.get(k,1.)) not in (float,int) or not 0<=spec.get(k,1.)<=1:raise ValueError(k+' outside 0..1')
    ar._lift(spec.get('contact_lift',ar.CONTACT_LIFT))
    rows=spec.get('receivers',[])
    if not isinstance(rows,list) or len(rows)>254:raise ValueError('Use at most 254 receiver rules per atlas')
    for row in rows:
        if not isinstance(row,dict) or set(row)-{'group','materials','profile','art','confidence','art_box','evidence'}:
            raise ValueError('Unknown receiver option')
        if row.get('group') not in plan['groups'] or row.get('profile') not in ar.PROFILES:
            raise ValueError('Unknown group or material response')
        if 'materials' in row and (not isinstance(row['materials'],list) or not row['materials'] or
                                   not all(isinstance(s,str) and s for s in row['materials'])):
            raise ValueError('Use an exact list of material slot names')
        if not isinstance(row.get('evidence'),str) or not row['evidence'].strip():
            raise ValueError('Describe the material and supporting geometry')
        art=row.get('art',0.);conf=row.get('confidence',0.)
        if any(type(x) not in (int,float) for x in (art,conf)) or not (-1<=art<=1 and 0<=conf<=1):
            raise ValueError('Invalid art guidance')
        if art or conf:
            box=row.get('art_box')
            if not (isinstance(box,list) and len(box)==4 and all(type(k)==int and k>=0 for k in box)
                    and box[0]<box[2] and box[1]<box[3] and conf>0):
                raise ValueError('Provide a registered artwork rectangle and confidence for a nonzero hint')
    return rows

def tag(copy,source,groups,rows,hits):
    """Called only on the temporary, pre-join copy. Hard boundaries survive multi-material meshes."""
    from surface_fields import neighborhood
    mesh=copy.data
    if mesh.color_attributes.get('AOReceiver'):raise ValueError('Reserved color attribute AOReceiver')
    data=np.zeros((len(mesh.loops),4),dtype='f')
    data[:,2:]=1.
    mi=np.empty(len(mesh.polygons),'i')
    lengths=np.empty_like(mi)
    mesh.polygons.foreach_get('material_index',mi)
    mesh.polygons.foreach_get('loop_total',lengths)
    material=np.repeat(mi,lengths)
    valley=None
    for code,row in enumerate(rows,1):
        if source.name not in groups[row['group']]:continue
        indices=[i for i,s in enumerate(source.material_slots) if 'materials' not in row or s.material.name in row['materials']]
        mask=np.isin(material,indices)
        if not mask.any():continue
        if np.any(data[mask,0]!=0):raise ValueError('Overlapping AO receiver rules on '+source.name)
        hits.add(code)
        data[mask,0]=code/255.
        if row['profile'] in ('textile','leather'):
            if valley is None:
                mat=source.matrix_world
                nmat=mat.to_3x3().inverted_safe().transposed()
                normal=np.asarray([(nmat@v.normal).normalized() for v in mesh.vertices],dtype='f')
                world=np.asarray([mat@v.co for v in mesh.vertices],dtype='f')
                curve=neighborhood(mesh,world,normal)
                vi=np.empty(len(mesh.loops),dtype='i')
                mesh.loops.foreach_get('vertex_index',vi)
                valley=ar._s(curve[vi],.004,.105)
            data[mask,1]=valley[mask]
    attr=mesh.color_attributes.new(name='AOReceiver',type='FLOAT_COLOR',domain='CORNER')
    attr.data.foreach_set('color',data.ravel())

def finish(orm, valid, geometric, field, rows, guide, spec, spatial=None):
    """RGB8 inputs. Preserve an exact baseline and write only the authorized R and G values."""
    if orm.dtype!=np.uint8 or orm.shape!=valid.shape+(3,) or valid.dtype!=bool:
        raise ValueError('Use a linear RGB8 ORM and Boolean surface mask')
    if any(a.dtype!=np.uint8 or a.shape!=orm.shape for a in (geometric,field)):
        raise ValueError('Misaligned AO or contact fields')
    if rows and (guide is None or guide.shape!=orm.shape or guide.dtype!=np.uint8 or
                 np.any(valid & ((guide[:,:,2]<240)|(guide[:,:,0]>len(rows))))):
        raise ValueError('Invalid face registration')
    ctrl=orm.copy()
    ctrl[:,:,2]=0
    stats=dict(schema='ao-response-v1',amount=spec.get('amount',1.),strength=spec.get('strength',1.),
               depth_gain=spec.get('depth_gain',ar.DEPTH_GAIN),contact_lift=ar._lift(spec.get('contact_lift',ar.CONTACT_LIFT)),receivers=rows,changed_ao=0,rougher=0,smoother=0,signal_pixels=0,outside=0)
    found=set()
    for i in range(0,len(orm),192):
        sl=slice(i,i+192)
        src=ctrl[sl]
        allowed=valid[sl]
        if not allowed.any():continue
        if rows:code=guide[sl,:,0]
        else:code=np.zeros(allowed.shape,dtype='u1')
        contact=(field[sl,:,:2].astype('f')-127.5)/255.
        # Respect the sign and the evidence of the authored relationship.
        seat=np.clip((contact[:,:,0]-.005)*7.5,0,1)
        slide=np.clip((-contact[:,:,1]-.005)*7.5,0,1)
        if spatial is not None:
            seat=np.maximum(seat,spatial[sl,:,0]/255.)
            slide=np.maximum(slide,spatial[sl,:,1]/255.)
        for j in np.unique(code[allowed]):
            # When explicit rules exist every unassigned face is protected.
            if not j and rows:continue
            row=rows[int(j)-1] if j else {}
            found.add(int(j))
            mask=allowed & (code==j)
            # Unlabelled receivers still have a geometric field. Only a measured
            # seat, rub or cloth fold can authorize a signed roughness change.
            if not mask.any():continue
            profile=row.get('profile','neutral')
            if profile=='protected':continue
            a,g=src[mask,:2].astype('f').T/255.
            n,w=geometric[sl][mask,:2].astype('f').T/255.
            f=guide[sl,:,1][mask]/255. if rows and profile in ('textile','leather') else 0.
            result=ar.apply(a,g,n,w,profile=profile,art=row.get('art',0.),confidence=row.get('confidence',0.),
                            fixed=seat[mask],sliding=slide[mask],fold=f,
                            amount=stats['amount'],strength=stats['strength'],contact_lift=stats['contact_lift'],depth_gain=stats['depth_gain'])
            orm[sl,:,0][mask]=ar.pack8(result.ao)
            orm[sl,:,1][mask]=ar.pack8(result.roughness)
            src[:,:,2][mask]=np.where(result.support>0,np.maximum(1,ar.pack8(result.support)),0)
        shifted=orm[sl,:,1].astype('i2')-src[:,:,1]
        stats['outside']+=int(np.sum((shifted!=0)&(src[:,:,2]==0)))
        stats['changed_ao']+=int(np.sum(orm[sl,:,0]!=src[:,:,0]))
        stats['rougher']+=int(np.sum(shifted>0))
        stats['smoother']+=int(np.sum(shifted<0))
        stats['signal_pixels']+=int(np.count_nonzero(src[:,:,2]))
    if stats['outside']:raise ValueError('Roughness leaked outside authorized mask')
    if set(range(1,len(rows)+1))-found:raise ValueError('Receiver too small or missing in bake. Refine the atlas.')
    return ctrl,stats
