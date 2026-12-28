"""Recorded sculpture decisions only. These do not infer material from color."""
def materials(plan):
    table=plan.get('materials',{})
    if not isinstance(table,dict) or not table:raise ValueError('Identify substrate and construction before sculpting')
    used=set()
    for v in plan['views']:
        m=v.get('materials')
        if not isinstance(m,list) or not m or not set(m)<=set(table):raise ValueError('Link each view to the visible substrates')
        used.update(m)
    if used!=set(table):raise ValueError('Unobserved material groups')
    for tag,record in table.items():
        for field in ('substrate','evidence','construction','direction','relief','surface_only','protect'):
            s=record.get(field)
            if not isinstance(s,str) or s.lower().strip() in ('','-','...','ok','tbd','todo','pass','待补','待定'):
                raise ValueError(tag+' missing physical basis: '+field)
        objects=record.get('objects')
        if not isinstance(objects,list) or not objects or len(objects)!=len(set(objects)) or not all(isinstance(n,str) and n.strip() for n in objects):
            raise ValueError(tag+' needs specific working meshes')
        shells=record.get('single_shell',[])
        if not isinstance(shells,list) or set(shells)-set(objects):raise ValueError('Only mark continuous targets as single_shell')
    return table
