"""Pack read-only, on-demand roughness alternatives for a verified local GLB.
Export only the three byte planes. Mask identifiers and project paths stay private.
"""
import base64,hashlib,json,zlib
from pathlib import Path
try:
    import numpy as np
    from PIL import Image
except ImportError as exc:
    raise ImportError('Batch roughness layers require NumPy and Pillow. Install both in the gallery Python environment.') from exc

def pack(project,dest,asset_sha):
    import ao_gate
    root=Path(project).resolve()
    signatures=ao_gate.verify(root,asset_sha,strict=True)
    if not signatures:raise ValueError('No AO and detail controls')
    doc=json.loads((root/'evidence/ao-response.json').read_text('utf-8-sig'))
    if doc['asset_sha256']!=asset_sha or not doc.get('rough_detail'):raise ValueError('Wrong roughness source')
    output=[]
    for j,(name,rec) in enumerate(doc['controls'].items()):
        filename='rough-'+asset_sha[:26]+'-'+str(j)+'.js'
        f=dest/filename
        tmp=f.with_suffix('.part')
        stream=zlib.compressobj(level=4,wbits=31)
        h=hashlib.sha256()
        def emit(data):
            if data:fp.write(b'addChunk("'+base64.b64encode(data)+b'");\n')
        with Image.open(root/rec['control']) as ao,Image.open(root/rec['detail']) as fine,tmp.open('wb') as fp:
            if ao.mode!='RGB' or fine.mode!='RGB' or ao.size!=fine.size:raise ValueError('Mismatched roughness source')
            w,height=ao.size
            # Unsigned modular differences reconstruct integral endpoints exactly.
            # Split into planes to avoid noisy base codes polluting sparse residuals.
            for i in range(3):
                for y in range(0,height,112):
                    box=(0,y,w,min(height,y+112))
                    base=np.asarray(ao.crop(box))[:,:,1]
                    part=base if i==0 else np.subtract(np.asarray(fine.crop(box))[:,:,i-1],base,dtype='u1')
                    raw=part.tobytes()
                    h.update(raw)
                    emit(stream.compress(raw))
            emit(stream.flush())
        for label in ('control','detail'):
            path=root/rec[label]
            with path.open('rb') as inp:
                control_hash = hashlib.sha256()
                for chunk in iter(lambda: inp.read(1048576), b''):
                    control_hash.update(chunk)
                if control_hash.hexdigest() != signatures[rec[label]]:raise ValueError('Control changed during packing')
        tmp.replace(f)
        output.append(dict(name=name,script=dest.name+'/'+filename,size=w*height*3,sha256=h.hexdigest(),width=w,height=height))
    return output
