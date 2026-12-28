"""Render a self-contained, private study page from a local study_maps.py recipe. Do not package private references into a Skill."""
from pathlib import Path
import sys,json,base64
from PIL import Image
from study_maps import run
tpl="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>从参考图读材质</title>
<style>
*{box-sizing:border-box}body{background:#171918;color:#eeeae1;margin:0 auto;font:15px/1.65 system-ui,"Microsoft Yahei",sans-serif;max-width:1580px;padding:26px 4vw 44px}
header,.row,nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}header{padding-bottom:18px;border-bottom:1px solid #454a44}
h1,h2,p{margin:0}h1{font-size:23px;font-weight:550}h2{font-size:19px;margin-bottom:8px}.k,small{font:12px/1.8 ui-monospace,monospace;letter-spacing:1px;color:#d4b890}
button{font:inherit;font-size:14px;padding:8px 14px;color:#d4d6cd;background:#2a2d2a;border:1px solid transparent;cursor:pointer;border-radius:6px}button:hover{border-color:#d8b890}button.on{background:#f0d3a4;color:#352915}
article{display:grid;grid-template-columns:minmax(0,1.85fr) minmax(285px,1fr);gap:26px;margin:22px 0 18px}#fig{position:relative;line-height:0;align-self:center}#fig img{width:100%;border-radius:8px}#fig b{position:absolute;border:2px solid #fff0b2;box-shadow:0 0 0 1.4px #25251e;border-radius:2px;pointer-events:none}#fig i{position:absolute;top:-18px;left:0;color:#141411;background:#ffe2a5;font:11px/16px monospace;padding:0 3px;border-radius:2px;white-space:nowrap}
#pick{justify-content:start;gap:7px;padding-bottom:17px;border-bottom:1px solid #41453f}#pick button{padding:5px 11px;font-size:13px}#more{margin-top:16px}#more p{color:#c5c7bf;margin-bottom:14px}
#stats{display:grid;gap:7px}.cell{display:grid;grid-template-columns:76px 1fr;gap:12px;padding:9px;background:#242725;border-radius:7px}.window{border-radius:4px;width:76px;height:58px;object-fit:contain;background:#191b19}strong{font-size:13px;font-weight:600}.cell p{font:12px/1.4 monospace;margin:0!important}footer{border-top:1px solid #41453f;color:#acb0a7;font-size:13px;padding-top:14px}
@media(max-width:920px){article{grid-template-columns:1fr}nav{gap:6px}header{justify-content:start}body{padding:20px 4vw}button{padding:6px 10px}}
</style>
<header><div><div class=k>PBR &nbsp; / &nbsp; MATERIAL STUDY</div><h1>从参考图读材质</h1></div><nav id=sheets></nav></header>
<article><div id=fig><img id=src alt="参考图与取样范围"></div><div><nav id=pick></nav><div id=more><h2 id=heading></h2><p id=note></p><div id=stats></div></div></div></article>
<footer>框线标出取样位置。明度一栏显示截图灰阶的第 10、50、90 百分位，RGB 为各通道中位数。数值只适合比较本图的分布，受显示变换、压缩和照明影响，不能直接填入材质参数。未经标注的通道保留描述性名称。</footer>
<script id=data type="application/json">__DATA__</script>
<script>
const d=JSON.parse(document.getElementById('data').textContent),$=s=>document.getElementById(s)
function node(k,o,t){let v=document.createElement(k);o.appendChild(v);if(t!=null)v.textContent=t;return v}
function group(id,keys,names,cb){
 let nav=$(id);nav.replaceChildren()
 for(let k of keys){let b=node('button',nav,names[k]||k);b.onclick=()=>{[...nav.children].forEach(x=>x.className='');b.className='on';cb(k)}}
 nav.firstChild.click()
}
function sheet(k){
 let img=$('src');img.onload=()=>group('pick',Object.keys(d.regions).filter(j=>Object.values(d.regions[j].channels)[0].source==k),d.names,show);img.src=d.images[k]
}
function show(n){
 let img=$('src'),r=d.regions[n]
 $('heading').textContent=d.names[n]||n;$('note').textContent=r.comment;$('stats').replaceChildren()
 document.querySelectorAll('#fig b').forEach(t=>t.remove())
 for(let [ch,s] of Object.entries(r.channels)){
  let [x,y,u,v]=s.box,w=img.naturalWidth,h=img.naturalHeight,b=node('b',$('fig'))
  b.style.cssText='left:'+x*100/w+'%;top:'+y*100/h+'%;width:'+(u-x)*100/w+'%;height:'+(v-y)*100/h+'%'
  node('i',b,d.labels[ch]||ch)
  let c=node('div',$('stats'));c.className='cell';let a=node('canvas',c);a.className='window'
  a.width=u-x;a.height=v-y;a.getContext('2d').drawImage(img,x,y,u-x,v-y,0,0,u-x,v-y)
  let line=node('div',c)
  node('strong',line,d.labels[ch]||ch)
  node('p',line,'明度  '+s.luma_codes.join(' / '));node('p',line,'RGB   '+s.rgb_median.join(' / '))
 }
}
group('sheets',Object.keys(d.images),d.titles,sheet)
</script></html>"""
if __name__=='__main__':
    f,out=map(Path,sys.argv[1:])
    cfg=json.loads(f.read_text(encoding='utf-8-sig'))
    obj=run(cfg,f.parent);obj['images']={}
    for name in ('names','titles','labels'):obj[name]=cfg.get(name,{})
    for key in set(r['source'] for v in obj['regions'].values() for r in v['channels'].values()):
        p=f.parent/cfg['sources'][key]
        with Image.open(p) as im:
            if im.format not in ['PNG','JPEG','WEBP']:raise ValueError('Use a PNG, JPEG or WebP reference')
            mime=Image.MIME[im.format]
        obj['images'][key]='data:'+mime+';base64,'+base64.b64encode(p.read_bytes()).decode('ascii')
    for v in obj['regions'].values():
        if len({r['source'] for r in v['channels'].values()})!=1:raise ValueError('The viewer needs one sheet per region. Use study_maps.py for cross-image pairs.')
    obj['images']={k:obj['images'][k] for k in cfg['sources'] if k in obj['images']}
    out.write_text(tpl.replace('__DATA__',json.dumps(obj,ensure_ascii=False).replace('<','\\u003c')),encoding='utf-8')
