"""Preserve original float tangents on an otherwise identical static GLB.
Use before stamping the final export. Standard Python, no image decoder.
This operation refuses changes to materials, UVs, positions, normals or layout.
"""
import json,struct,math,hashlib
from pathlib import Path

def frozen_tangents(confirmed,draft):
    confirmed,draft=Path(confirmed),Path(draft)
    if confirmed.resolve()==draft.resolve() or confirmed.samefile(draft):raise ValueError('Choose a separate export')
    def header(f):
        magic,ver,n,j,typ=struct.unpack('<4sIIII',f.read(20))
        if magic!=b'glTF' or typ!=0x4e4f534a or ver!=2:raise ValueError('Expected GLB 2.0')
        doc=json.loads(f.read(j))
        length,ty=struct.unpack('<II',f.read(8))
        if ty!=0x004e4942 or length!=n-28-j or f.seek(0,2)!=n:raise ValueError('Invalid buffer')
        if len(doc['buffers'])!=1 or 'uri' in doc['buffers'][0] or doc.get('animations') or doc.get('skins'):raise ValueError('Expected embedded static GLB')
        for v in doc['bufferViews']:
            if v.get('buffer',0)!=0 or v.get('byteOffset',0)<0 or v['byteLength']<1 or v.get('byteOffset',0)+v['byteLength']>length:raise ValueError('Invalid view')
        spans=sorted((v.get('byteOffset',0),v.get('byteOffset',0)+v['byteLength']) for v in doc['bufferViews'])
        if any(a[1]>b[0] for a,b in zip(spans,spans[1:])):raise ValueError('Shared byte ranges are unsupported')
        return doc,j+28
    def buf(fp,h,v):
        fp.seek(h+v.get('byteOffset',0));return fp.read(v['byteLength'])
    changes=[];peak=0.;corners=0
    with confirmed.open('rb') as before,draft.open('rb') as after:
        a,ha=header(before);b,hb=header(after)
        def structure(d):return {k:v for k,v in d.items() if k not in ('buffers','bufferViews')}
        if structure(a)!=structure(b) or len(a['bufferViews'])!=len(b['bufferViews']):
            raise ValueError('Export structure or assignments changed. Inspect the export.')
        pics={i['bufferView'] for i in a['images']}
        ids={p['attributes']['TANGENT'] for m in a['meshes'] for p in m['primitives'] if 'TANGENT' in p['attributes']}
        ts={}
        for i,att in enumerate(a['accessors']):
            ix=att['bufferView']
            if ix in pics or 'sparse' in att:raise ValueError('Invalid or sparse attribute')
            if i in ids:
                if att['type']!='VEC4' or att['componentType']!=5126 or att.get('byteOffset',0):raise ValueError('Expected a packed VEC4 tangent')
                ts[ix]=att['count']
        if any(att['bufferView'] in ts for i,att in enumerate(a['accessors']) if i not in ids):raise ValueError('Interleaved attributes are unsupported')
        for i,(v,w) in enumerate(zip(a['bufferViews'],b['bufferViews'])):
            if i in pics:continue
            if {k:x for k,x in v.items() if k!='byteOffset'}!={k:x for k,x in w.items() if k!='byteOffset'}:
                raise ValueError('Buffer layout differs')
            x,y=buf(before,ha,v),buf(after,hb,w)
            if x==y:continue
            if i not in ts or len(x)!=16*ts[i] or v.get('byteStride',16)!=16:raise ValueError('Unexpected non-tangent change')
            for s,t in zip(struct.iter_unpack('<4f',x),struct.iter_unpack('<4f',y)):
                if s==t:continue
                if not all(math.isfinite(u) for u in s+t) or s[-1]!=t[-1]:raise ValueError('Tangent handedness changed')
                diff=math.dist(s,t)
                if diff>0.00025:raise ValueError('Tangent drift exceeds export roundoff')
                peak=max(peak,diff);corners+=1
            changes.append((hb+w.get('byteOffset',0),x))
    # No writes during validation. Re-apply the exact approved tangent vectors only.
    if changes:
        with draft.open('r+b') as dest:
            for off,data in changes:
                dest.seek(off);dest.write(data)
    return {'restored_tangent_vectors':corners,'max_drift':peak}
