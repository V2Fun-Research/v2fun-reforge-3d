#!/usr/bin/env node
'use strict'
// Optional directional deposition screening. Produces a mask only, no baked lighting.
const fs=require('node:fs'),{collect}=require('./joint-response.cjs')
const {generate}=require('./project-roughness.cjs'),png=require('./png.cjs')
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]]
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
const must=(x,s)=>{if(!x)throw Error(s)}
function unit(v){const h=Math.hypot(...v);must(Number.isFinite(h)&&h>1e-15,'方向长度无效');return v.map(x=>x/h)}
function tree(tris){
 const lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x)
 for(const f of tris)for(let i=0;i<3;i++){lo[i]=Math.min(lo[i],f.box[i]);hi[i]=Math.max(hi[i],f.box[i+3])}
 if(tris.length<=8)return {lo,hi,leaf:tris.map(({t})=>[t[0],sub(t[1],t[0]),sub(t[2],t[0])])}
 const dims=hi.map((v,i)=>v-lo[i]),ax=dims.indexOf(Math.max(...dims))
 tris.sort((x,y)=>x.box[ax]+x.box[ax+3]-y.box[ax]-y.box[ax+3])
 const half=tris.length>>1
 return {lo,hi,left:tree(tris.slice(0,half)),right:tree(tris.slice(half))}
}
function trace(node,x,y,z,d,limit,eps){
 let min=eps,max=limit
 for(let i=0;i<3;i++){
  const q=i===0?x:i===1?y:z
  if(Math.abs(d[i])<1e-12){if(q<node.lo[i]||q>node.hi[i])return limit;continue}
  const a=(node.lo[i]-q)/d[i],b=(node.hi[i]-q)/d[i]
  min=Math.max(min,Math.min(a,b));max=Math.min(max,Math.max(a,b))
  if(max<min)return limit
 }
 if(!node.leaf)return trace(node.right,x,y,z,d,trace(node.left,x,y,z,d,limit,eps),eps)
 for(const [p,a,b] of node.leaf){
   const h=cross(d,b),det=dot(a,h)
   if(Math.abs(det)<1e-16)continue
   const s=[x-p[0],y-p[1],z-p[2]],u=dot(s,h)/det
   if(u<0||u>1)continue
   const q=cross(s,a),v=dot(d,q)/det
   if(v<0||v+u>1)continue
   const t=dot(b,q)/det
   if(t>eps&&t<limit)limit=t
 }
 return limit
}
function build(buf,cfg){
 const {receivers,blockers,toward=[0,1,0],spreadDegrees=14,distance}=cfg
 const valid=l=>Array.isArray(l)&&l.length>0&&l.every(n=>typeof n==='string'&&n.length>0)
 must(valid(receivers)&&valid(blockers)&&receivers.every(n=>!blockers.includes(n)),'接收件和遮挡件应分开指定')
 must(Array.isArray(toward)&&toward.length===3&&toward.every(Number.isFinite)&&Number.isFinite(spreadDegrees)&&spreadDegrees>=0&&spreadDegrees<=65&&Number.isFinite(distance)&&distance>0,'请检查来向、锥角与最大检测距离')
 const names=new Set([...receivers,...blockers]),atlas=cfg.atlas??[...names]
 must(valid(atlas)&&receivers.every(n=>atlas.includes(n)),'图集应包含所有接收件')
 const meshes=collect(buf,new Set(blockers)),tris=Array.from(meshes.values()).flat()
 must(tris.length>0,'遮挡件没有有效三角形')
 const bvh=tree(tris),d=unit(toward),l=unit(cross(d,Math.abs(d[0])>.7?[0,1,0]:[1,0,0])),u=cross(l,d)
 const rays=[d]
 if(spreadDegrees)for(let i=0;i<12;i++){
  const a=i*2.39996322973,t=Math.tan(Math.PI*spreadDegrees/180)*Math.sqrt((i+.5)/12)
  rays.push(unit(d.map((n,k)=>n+t*(l[k]*Math.cos(a)+u[k]*Math.sin(a)))))
 }
 let blocked=0
 const parts=Object.fromEntries(atlas.map(n=>[n,{length:1}]))
 const {field,report}=generate(buf,{width:cfg.width,height:cfg.height,padding:cfg.padding,parts},{paint(name){
   if(!receivers.includes(name))return
   let validRays
   return {begin(a,b,c){
    const n=cross(sub(b,a),sub(c,a)),size=Math.hypot(...n)
    validRays=rays.filter(v=>dot(n,v)>size*.025)
   },sample(data,i,x,y,z){
    let v=0
    if(!validRays.length)return
    for(const dir of validRays){
      const depth=trace(bvh,x,y,z,dir,distance,distance*1e-5)
      if(depth>=distance)continue
      const f=Math.min(1,(1-depth/distance)*4)
      v+=f*f*(3-2*f)
    }
    if(v>0)blocked++
    data[i]=data[i+1]=data[i+2]=Math.round(255*v/validRays.length)
   }}
 }})
 return {field,report:{...report,rays:rays.length,blockedBeforePadding:blocked}}
}
module.exports={tree,trace,build}
if(require.main===module)try{
 const [model,plan,dst]=process.argv.slice(2)
 must(model&&plan&&dst,'node scripts/shelter-field.cjs source.glb shelter.json new.png')
 must(!fs.existsSync(dst),'请使用新文件名')
 const cfg=JSON.parse(fs.readFileSync(plan,'utf8').replace(/^\uFEFF/,''))
 const {field,report}=build(fs.readFileSync(model),cfg)
 fs.writeFileSync(dst,png(field,cfg.width,cfg.height),{flag:'wx'})
 console.log(report)
}catch(e){console.error(e.message);process.exitCode=1}
