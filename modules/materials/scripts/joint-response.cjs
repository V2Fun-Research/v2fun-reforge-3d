#!/usr/bin/env node
'use strict'
// All coordinates refer to the assembled bind-pose scene. Pair rules are directional.
const fs=require('node:fs'),path=require('node:path'),{generate}=require('./project-roughness.cjs'),png=require('./png.cjs')
const must=(x,s)=>{if(!x)throw Error(s)}
const sat=x=>Math.min(1,Math.max(0,x)),smooth=x=>{x=sat(x);return x*x*(3-2*x)}
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]]
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
function normal(a,b,c){const n=cross(sub(b,a),sub(c,a)),d=Math.hypot(...n);return d>1e-16?n.map(v=>v/d):[0,0,0]}
const box=(p)=>[0,1,2].map(j=>Math.min(...p.map(a=>a[j]))).concat([0,1,2].map(j=>Math.max(...p.map(a=>a[j]))))
const apart=(a,b,e)=>a[0]>b[3]+e||a[3]<b[0]-e||a[1]>b[4]+e||a[4]<b[1]-e||a[2]>b[5]+e||a[5]<b[2]-e
function collect(buf,names){
 const meshes=new Map()
 generate(buf,{width:1,height:1,parts:Object.fromEntries([...names].map(n=>[n,{length:1}]))},{collect(name,P,idx){
   if(!meshes.has(name))meshes.set(name,[])
   const out=meshes.get(name)
   for(let i=0;i<idx.length;i+=3){
    const t=[P[idx[i]],P[idx[i+1]],P[idx[i+2]]],n=normal(...t)
    if(dot(n,n)>.5)out.push({t,n,box:box(t)})
   }
 }})
 return meshes
}
function slice(a,b,d,eps){
 const t=a.t,ds=t.map(p=>dot(b.n,sub(p,b.t[0]))),p=[]
 if(ds.every(v=>v>eps)||ds.every(v=>v< -eps))return
 for(let i=0;i<3;i++){
  const j=(i+1)%3
  if(Math.abs(ds[i])<=eps)p.push(dot(d,t[i]))
  else if(Math.abs(ds[j])>eps&&ds[i]*ds[j]<0){
   const h=ds[i]/(ds[i]-ds[j]);p.push(dot(d,t[i])*(1-h)+dot(d,t[j])*h)
  }
 }
 if(p.length>1)return [Math.min(...p),Math.max(...p)]
}
// Intersect non-coplanar triangles along their common line. No screen-space dilation.
function intersect(a,b,eps){
 if(apart(a.box,b.box,eps))return
 const v=cross(a.n,b.n),k=Math.hypot(...v)
 if(k<1e-5)return
 const d=v.map(c=>c/k),s=slice(a,b,d,eps)
 if(!s)return
 const t=slice(b,a,d,eps);if(!t)return
 const lo=Math.max(s[0],t[0]),hi=Math.min(s[1],t[1])
 if(hi-lo<=eps)return
 const step=cross(d,a.n),m=dot(sub(b.t[0],a.t[0]),b.n)/dot(step,b.n),p0=dot(d,a.t[0])
 const p=a.t[0].map((u,i)=>u+step[i]*m+d[i]*(lo-p0))
 return {p,d,len:hi-lo,n:a.n,o:b.n}
}
function lines(A,B,eps){
 const out=[]
 for(const a of A)for(const b of B){
  const s=intersect(a,b,eps);if(s)out.push(s)
 }
 return out
}

// Spatial hash in assembled rest coordinates. Use the best geometrically compatible
// line, never add a response per triangle or per duplicated edge.
const key=(a,b,c)=>Math.imul(a,73856093)^Math.imul(b,19349663)^Math.imul(c,83492791)
function indexSegments(segments,width,reach){
 const bins=new Map(),cell=width*.56,inv=1/cell
 const ordered=segments.slice().sort((a,b)=>b.len-a.len)
 for(const s of ordered){
  const q=s.p.map((a,k)=>a+s.d[k]*s.len)
  const b=box([s.p,q])
  const hi=b.slice(3).map(v=>Math.floor((v+width)*inv)),lo=b.slice(0,3).map(v=>Math.floor((v-width)*inv))
  must(hi.every((h,i)=>Number.isSafeInteger(h)&&Number.isSafeInteger(lo[i])&&h-lo[i]<4096)&&hi.reduce((p,h,i)=>p*(h-lo[i]+1),1)<2000000,'分区过长，请核对节点单位与影响宽度')
  for(let x=lo[0];x<=hi[0];x++)for(let y=lo[1];y<=hi[1];y++)for(let z=lo[2];z<=hi[2];z++){
   const k=key(x,y,z),b=bins.get(k)
   if(b)b.push(s);else bins.set(k,[s])
  }
 }
 return function distance(x,y,z,n){
  const local=bins.get(key(Math.floor(x*inv),Math.floor(y*inv),Math.floor(z*inv)))
  if(!local)return 1
  let best=width*width
  for(let k=0;k<local.length;k++){
   const s=local[k],d=s.d,p=s.p
   const nd=dot(n,s.n)
   if(nd<-.12)continue
   let a=x-p[0],b=y-p[1],c=z-p[2]
   const h=Math.max(0,Math.min(s.len,a*d[0]+b*d[1]+c*d[2]))
   a-=h*d[0];b-=h*d[1];c-=h*d[2]
   const dist=a*a+b*b+c*c
   if(dist>=best)continue
   // A back face close to the receiver in projection is not a joint.
   const depth=Math.abs(n[0]*a+n[1]*b+n[2]*c)
   if(depth>=reach)continue
   const v=dist*(1+.48*(1-Math.max(0,nd)))+width*width*smooth((depth/reach-.5)*2)
   if(v<best)best=v
  }
  return Math.sqrt(best)/width
 }
}
function hash(v){
 v=Math.imul(v^(v>>>16),0x7feb352d);v=Math.imul(v^(v>>>15),0x846ca68b)
 return ((v^(v>>>16))>>>0)/2147483648-1
}
function pair(a,b,f){return a+f*(b-a)}
function plane(h,u,v){return pair(pair(hash(h),hash(h+73856093),u),pair(hash(h+19349663),hash(h+93205756),u),v)}
function noise(x,y,z,seed){
 const i=Math.floor(x),j=Math.floor(y),k=Math.floor(z),h=key(i,0,0)+key(0,j,0)+key(0,0,k)+seed
 const a=smooth(x-i),b=smooth(y-j)
 return pair(plane(h,a,b),plane(h+83492791,a,b),smooth(z-k))
}
function response(ink,k,x,y,z,n,rule,dist){
 if(dist>=1)return
 const {seed,scale,root,patch,rub,core,lip,grain}=rule
 // Common 3D grain on both sides of the interface. Material gain is independent.
 const X=(2*x-y+2*z)/(3*scale),Y=(2*x+2*y-z)/(3*scale),Z=(-x+2*y+2*z)/(3*scale)
 const a=noise(X,Y,Z,seed),b=noise(X*3.4+.52*a,Y*3.4,Z*3.4,seed+29)
 const c=noise(X*9.1+.42*b,Y*9.1,Z*9.1,seed+58)*grain,d=noise(X*16.6,Y*16.6+.23*a,Z*16.6,seed+92)*grain
 const history=noise(.41*X+.33*a,.41*Y,.41*Z,seed+947)
 const exposure=smooth(.45+.84*history+.43*a+.25*b+.19*c)
 const t=dist*(1+.26*a+.21*b+.13*c+.11*d+.17*history)
 const coarse=smooth(.54+.63*a+.44*b+.40*c+.23*d)
 const fleck=smooth(.46-.27*a+.45*b+.62*c+.38*d),fall=1-smooth((dist-.62)/.38)
 const rootWeight=(1-smooth((t-.016)/core))*(.57+.43*fleck)*(.34+.66*exposure)
 const basin=(1-smooth((t-.07)/.86))*(.14+.86*coarse)*(.46+.54*fleck)*(.63+.37*exposure)
 const band=(t-lip)/Math.max(.081,lip*.41)
 const rubWeight=Math.exp(-band*band)*(.33+.67*fleck)*(1-.69*coarse)*(1-rootWeight)*(.96-.61*exposure)
 const w=255*fall
 ink[k]=Math.max(ink[k],Math.round(w*root*rootWeight))
 ink[k+1]=Math.max(ink[k+1],Math.round(w*patch*basin))
 ink[k+2]=Math.max(ink[k+2],Math.round(w*rub*rubWeight))
}
function masks(buf,cfg){
 const names=new Set(),maps=new Map(),rules=cfg.rules
 const num=(v,lo=0,hi=1)=>Number.isFinite(v)&&v>=lo&&v<=hi
 const list=l=>Array.isArray(l)&&l.length&&l.every(n=>typeof n==='string'&&n)
 must(Array.isArray(rules)&&rules.length,'至少给出一组有向部件配对')
 for(const r of rules){
   must(list(r.receivers)&&list(r.neighbors),'receivers 与 neighbors 使用精确节点名列表')
   for(const n of r.receivers.concat(r.neighbors))names.add(n)
   must(!r.receivers.some(n=>r.neighbors.includes(n)),'排除自身与同件配对')
 }
 const meshes=collect(buf,names),pairs=[]
 for(const r of rules){
   const width=r.width,reach=r.reach??width*.18,scale=r.scale??width*.48
   must(num(width,1e-9,1e9)&&num(reach,width*1e-6,width*2)&&num(scale,width*.01,width*20),'请检查接缝宽度、法向容差和纹理尺度')
   const texel=cfg.texel??0
   must(num(texel,0,1e9),'无效像素尺寸')
   const params={root:r.root??0,patch:r.patch??0,rub:r.rub??0,core:r.core??.22,lip:r.lip??.42,scale,seed:r.seed??17,grain:texel?smooth((scale/texel-12)/24):1}
   must([params.root,params.patch,params.rub].every(v=>num(v))&&num(params.core,.02,.92)&&num(params.lip,.06,.92)&&Number.isSafeInteger(params.seed),'通道幅度或归一化位置无效')
   for(const from of r.receivers){
    const group=maps.get(from)||[]
    let all=[]
    for(const to of r.neighbors){
     const segments=lines(meshes.get(from),meshes.get(to),Math.max(1e-10,Math.min(width*.00005,1e-6)))
     all.push(...segments);pairs.push({from,to,segments:segments.length,width})
    }
    if(all.length)group.push({params,distance:indexSegments(all,width,reach)})
    maps.set(from,group)
   }
 }
 const atlas=cfg.atlas??[...names];must(list(atlas)&&[...maps.keys()].every(k=>atlas.includes(k)),'图集必须包含接收件')
 const options={width:cfg.width,height:cfg.height,padding:cfg.padding,parts:Object.fromEntries(atlas.map(n=>[n,{length:1}]))}
 let affected=0
 const {field,report}=generate(buf,options,{paint(name){
   const use=maps.get(name)
   if(!use?.length)return
   let n
   return {begin(a,b,c){n=normal(a,b,c)},sample(out,k,x,y,z){
     for(const link of use)response(out,k,x,y,z,n,link.params,link.distance(x,y,z,n))
     if(out[k]+out[k+1]+out[k+2])affected++
   }}
 }})
 return {field,report:{...report,affectedBeforePadding:affected,pairs}}
}
function apply(input,field,settings={},allow){
 const {matte=.84,polish=.215}=settings
 must(Number.isFinite(matte)&&Number.isFinite(polish)&&polish>=0&&matte<=1&&matte>=polish,'粗糙度目标值应在 0 到 1 之间且有序')
 must(input.length%3===0&&input.length===field.length&&(!allow||allow.length===field.length),'贴图必须逐像素配准')
 const out=Buffer.from(input),mask=Buffer.from(field)
 let up=0,down=0
 for(let j=0;j<input.length;j+=3){
   if(allow)for(let k=j;k<j+3;k++)mask[k]=Math.round(mask[k]*allow[j]/255)
   const r=input[j+1]/255
   const a=mask[j]/255,b=mask[j+1]/255,c=mask[j+2]/255
   const v=r+Math.max(0,matte-r)*(1-(1-a)*(1-b))
   out[j+1]=Math.round(255*(v-Math.max(0,v-polish)*c))
   if(out[j+1]>input[j+1])up++
   if(out[j+1]<input[j+1])down++
 }
 return {orm:out,mask,stats:{up,down}}
}
module.exports={apply,masks,collect,lines,intersect,indexSegments}
function run(){
 const [model,recipe,folder,py='python']=process.argv.slice(2)
 must(model&&recipe&&folder,'node scripts/joint-response.cjs source.glb joints.json NEW_FOLDER [python]')
 must(!fs.existsSync(folder),'请改用新输出目录')
 const {spawnSync}=require('node:child_process')
 const cfg=JSON.parse(fs.readFileSync(recipe,'utf8').replace(/^\uFEFF/,'')),input={}
 const decoder=[
  'import sys,struct','from PIL import Image',
  'with Image.open(sys.argv[1],formats=["PNG"]) as im:',
  '    if im.mode!="RGB" or "transparency" in im.info or im.width*im.height>32000000 or getattr(im,"n_frames",1)!=1: raise ValueError("Require single opaque RGB PNG")',
  '    sys.stdout.buffer.write(struct.pack("<II",*im.size))',
  '    sys.stdout.buffer.write(im.tobytes())'
 ].join('\n')
 for(let key of cfg.allow?['orm','allow']:['orm']){
    if(typeof cfg[key]!=='string')throw Error('缺少 '+key+' 文件')
    const f=path.resolve(path.dirname(recipe),cfg[key]),header=Buffer.alloc(26),fd=fs.openSync(f,'r')
    try{fs.readSync(fd,header,0,26,0)}finally{fs.closeSync(fd)}
    if(!fs.statSync(f).isFile()||header[24]!==8||header[25]!==2)throw Error(key+' 只支持标准 RGB8 PNG')
    const data=spawnSync(py,['-I','-c',decoder,f],{maxBuffer:100*1024*1024,windowsHide:true})
    if(data.error||data.status!==0)throw Error(key+' PNG 读取失败。请检查格式、Python 和 Pillow。'+(data.error?.message||data.stderr?.toString().slice(-200)))
    const w=data.stdout.readUInt32LE(0),h=data.stdout.readUInt32LE(4)
    if(input.width!=null&&(w!==input.width||h!==input.height))throw Error('各图的宽高必须完全一致')
    input.width=w;input.height=h;input[key]=data.stdout.subarray(8)
 }

 must(input.width===cfg.width&&input.height===cfg.height,'尺寸与配对计划不一致')
 const {field,report}=masks(fs.readFileSync(model),cfg)
 const result=apply(input.orm,field,cfg,input.allow)
 fs.mkdirSync(folder)
 for(const [name,data] of [['ORM',result.orm],['Joints',result.mask]])fs.writeFileSync(path.join(folder,name+'.png'),png(data,input.width,input.height),{flag:'wx'})
 fs.writeFileSync(path.join(folder,'report.json'),JSON.stringify({...report,...result.stats},null,2),{flag:'wx'})
 console.log(report.affectedBeforePadding,result.stats)
}
if(require.main===module)try{run()}catch(e){console.error(e.message);process.exitCode=1}
