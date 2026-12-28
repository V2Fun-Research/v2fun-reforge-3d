"""Plot the sampled geometry buffers, not the textured surfaces. Python, Pillow + NumPy."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont

def shade(z,span):
    m=np.isfinite(z)
    d=np.where(m,z,0.)*len(z)/span
    def shift(j,i):
        return np.where(np.roll(m,(j,i),(0,1)),np.roll(d,(j,i),(0,1)),d)
    def normal(axis):
        a=shift(*axis)-d
        b=d-shift(-axis[0],-axis[1])
        return np.where(abs(a)<abs(b),a,b)
    a,b=normal((0,1)),normal((1,0))
    light=np.clip((.65-.46*a-.61*b)/np.sqrt(a*a+b*b+1),0,1)
    occ=np.zeros_like(d)
    for n in (1,3,7,16,32):
        for j,i in ((0,1),(0,-1),(1,0),(-1,0)):
            occ+=np.clip((shift(n*j,n*i)-d)/n-.12,0,1)
    tone=(.36+.63*light**.8)*np.exp(-occ*.073)
    rgb=np.clip(tone[:,:,None]*[232,229,216],0,255)
    rgb[~m]=[31,35,42]
    return Image.fromarray(rgb.astype('uint8'))

def render(plan,paths,ids,out,labels):
    paths=[Path(p) for p in paths]
    data=json.loads(Path(plan).read_text(encoding='utf-8-sig'))
    sets=[]
    for p in paths:
        rep=json.loads((p/'forms.json').read_text(encoding='utf-8'))
        assert hashlib.sha256(Path(plan).read_bytes()).hexdigest()==rep['plan_sha256']
        assert hashlib.sha256((p/'depth.npz').read_bytes()).hexdigest()==rep['depth_sha256']
        sets.append(np.load(p/'depth.npz',allow_pickle=False))
    rows=[]
    for k,v in enumerate(data['views']):
        if v['id'] not in ids:continue
        raw=[sets[0]['cloud'+str(k)]]+[s['candidate'+str(k)] for s in sets]
        rows.append([shade(z,v['span']) for z in raw])
    assert rows and len(labels)==len(rows[0])
    width=max(250,max(r[0].width for r in rows))
    big=Image.new('RGB',(20+(width+12)*len(labels)+8,78+sum(r[0].height+12 for r in rows)),(18,21,27))
    draw=ImageDraw.Draw(big)
    face=next((Path(p) for p in ('C:/Windows/Fonts/msyh.ttc','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf') if Path(p).is_file()),None)
    font=ImageFont.truetype(str(face),19) if face else ImageFont.load_default()
    for i,label in enumerate(labels):
        x=20+(width+12)*i
        draw.text((x,22),label,font=font,fill=(153,222,191) if i==len(labels)-1 else (230,231,234))
        draw.rectangle((x,57,x+width-1,58),fill=(98,167,144) if i==len(labels)-1 else (54,62,73))
    y=70
    for row in rows:
        for i,item in enumerate(row):
            x=20+(width+12)*i
            draw.rectangle((x,y,x+width-1,y+item.height-1),fill=(31,35,42))
            big.paste(item,(x+(width-item.width)//2,y))
        y+=row[0].height+12
    big.save(out)

if __name__=='__main__':
    plan,out,ids,*paths=sys.argv[1:]
    render(plan,paths,ids.split(','),out,['V2Fun']+['Build '+str(i+1) for i in range(len(paths))])
