"""Fix zero-length tangent directions in a Blender GLB. Preserve all valid frames and mesh data."""
import struct, json, math, sys, argparse
from pathlib import Path
def repair(path,out):
    b=bytearray(path.read_bytes())
    magic,version,n,l,t=struct.unpack_from('<4sIII4s',b,0)
    if (magic,version,n,t)!=(b'glTF',2,len(b),b'JSON') or b[24+l:28+l]!=b'BIN\0':raise ValueError('Expected standard GLB')
    g=json.loads(b[20:20+l]); base=l+28
    def acc(idx):
        x=g['accessors'][idx]; view=g['bufferViews'][x['bufferView']]
        if x['componentType']!=5126 or view['buffer']!=0 or 'sparse' in x or view.get('extensions'):raise ValueError('Only uncompressed float streams')
        return base+view.get('byteOffset',0)+x.get('byteOffset',0),view.get('byteStride',12 if x['type']=='VEC3' else 16),x['count']
    changed={}
    done=set()
    for mesh in g['meshes']:
        for p in mesh['primitives']:
            attrs=p['attributes']
            if 'TANGENT' not in attrs or attrs['TANGENT'] in done:continue
            done.add(attrs['TANGENT'])
            to,ts,num=acc(attrs['TANGENT']);no,ns,norms=acc(attrs['NORMAL'])
            if norms!=num:raise ValueError('Tangent count differs')
            for i in range(num):
                x,y,z,w=struct.unpack_from('<4f',b,to+i*ts)
                if x*x+y*y+z*z>1e-14:continue
                a,c,d=struct.unpack_from('<3f',b,no+i*ns)
                if not (.998<math.hypot(a,c,d)<1.002):raise ValueError('Correct source normals first')
                # Pick an orthogonal vector on a zero-area UV wedge.
                u,v,q=(-c,a,0) if abs(d)<.9 else (d,0,-a)
                k=1/math.hypot(u,v,q)
                struct.pack_into('<4f',b,to+i*ts,u*k,v*k,q*k,-1 if w<0 else 1)
                key=mesh.get('name','unnamed')
                changed[key]=changed.get(key,0)+1
    if path.resolve()==out.resolve():raise ValueError('Use a new output path')
    out.write_bytes(b)
    print(json.dumps({'repaired_zero_tangents':changed},ensure_ascii=False))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();repair(a.input,a.output)
