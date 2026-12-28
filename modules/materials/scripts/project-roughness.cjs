#!/usr/bin/env node
'use strict'
// Static triangle meshes sharing one unique, untransformed UV0 atlas. No external URIs.
const fs=require('node:fs'),path=require('node:path')
const {createField}=require('./roughness-field.cjs'),encode=require('./png.cjs')
const must=(ok,msg)=>{if(!ok)throw Error(msg)}
const vec=(a,n=3)=>Array.isArray(a)&&a.length===n&&a.every(Number.isFinite)
const sat=x=>Math.min(1,Math.max(0,x))
function transform(node,parent){
 const s=node.scale??[1,1,1],t=node.translation??[0,0,0],q=node.rotation??[0,0,0,1]
 must(vec(s)&&vec(t)&&vec(q,4)&&Math.abs(Math.hypot(...q)-1)<.001,'异常节点变换')
 const [x,y,z,w]=q
 const m=node.matrix??[
  (1-2*y*y-2*z*z)*s[0],2*(x*y+z*w)*s[0],2*(x*z-y*w)*s[0],0,
  2*(x*y-z*w)*s[1],(1-2*x*x-2*z*z)*s[1],2*(y*z+x*w)*s[1],0,
  2*(x*z+y*w)*s[2],2*(y*z-x*w)*s[2],(1-2*x*x-2*y*y)*s[2],0,...t,1
 ]
 must(vec(m,16),'节点矩阵无效')
 return (a,b,c)=>parent(m[0]*a+m[4]*b+m[8]*c+m[12],m[1]*a+m[5]*b+m[9]*c+m[13],m[2]*a+m[6]*b+m[10]*c+m[14])
}
function generate(buf,recipe,hooks=null){
 const {width:W,height:H,padding=4,parts}=recipe,L=W*H
 must(Number.isSafeInteger(W)&&Number.isSafeInteger(H)&&W>0&&H>0&&L<=32000000&&Number.isInteger(padding)&&padding>=0&&padding<=64,'检查尺寸和扩边')
 must(parts&&typeof parts==='object'&&!Array.isArray(parts)&&Object.keys(parts).length>0,'请指定唯一节点名与分区设置')
 must(buf.toString('ascii',0,4)==='glTF'&&buf.readUInt32LE(4)===2&&buf.readUInt32LE(8)===buf.length&&buf.toString('ascii',16,20)==='JSON','仅支持 GLB 2')
 const sep=20+buf.readUInt32LE(12),doc=JSON.parse(buf.subarray(20,sep)),data=buf.subarray(sep+8)
 must(buf.toString('ascii',sep+4,sep+8)==='BIN\0'&&doc.buffers.length===1&&doc.buffers[0].uri==null&&data.length>=doc.buffers[0].byteLength,'仅支持内嵌二进制数据')
 function read(id,n){
  const a=doc.accessors[id],v=doc.bufferViews[a.bufferView],type=a.componentType,size={5121:1,5123:2,5125:4,5126:4}[type]
  must(!a.sparse&&!a.normalized&&!v.extensions&&v.buffer===0&&(n===1?[5121,5123,5125].includes(type):type===5126)&&a.type===(n===1?'SCALAR':'VEC'+n),'需要常规浮点顶点或无符号索引')
  const str=v.byteStride??(n*size),start=(v.byteOffset??0)+(a.byteOffset??0),end=(v.byteOffset??0)+v.byteLength
  must(str>=n*size&&a.count>=1&&start>=0&&end<=data.length&&start+str*(a.count-1)+n*size<=end,'属性越界')
  return Array.from({length:a.count},(_,i)=>{
   const off=start+i*str
   if(n===1)return data.readUIntLE(off,size)
   const out=Array.from({length:n},(_,j)=>data.readFloatLE(off+j*4))
   must(vec(out,n),'无效顶点')
   return out
  })
 }
 const field=Buffer.alloc(L*3,hooks?0:128),seen=new Uint8Array(L),done=new Set(),visited=new Set()
 let count=0,overlaps=0,empty=0
 function visit(id,parent){
  must(!visited.has(id),'节点图存在循环或多重父级')
  visited.add(id)
  const node=doc.nodes[id],xf=transform(node,parent)
  for(const child of node.children||[])visit(child,xf)
  if(node.mesh==null||!Object.hasOwn(parts,node.name))return
  must(!done.has(node.name),'选中节点名重复 '+node.name);done.add(node.name)
  const cfg=parts[node.name],zones=cfg.zones??[],bias=cfg.bias??0,activity=cfg.activity??1
  must(Number.isFinite(bias)&&Math.abs(bias)<=1&&Number.isFinite(activity)&&activity>=0&&activity<=1&&Array.isArray(zones),'检查整体偏移与强度')
  for(const z of zones)must(vec(z.center)&&vec(z.radius)&&z.radius.every(x=>x>0)&&Number.isFinite(z.bias)&&Math.abs(z.bias)<=1,'区域应有中心、正半径、-1 至 1 偏移')
  must(node.skin==null&&!node.extensions?.EXT_mesh_gpu_instancing,'先固化实例或骨骼姿态')
  const write=createField(cfg)
  for(const prim of doc.meshes[node.mesh].primitives){
   must((prim.mode??4)===4&&!prim.targets&&!prim.extensions?.KHR_draco_mesh_compression,'仅支持未压缩静态三角形')
   const mr=doc.materials?.[prim.material]?.pbrMetallicRoughness?.metallicRoughnessTexture
   must((mr?.texCoord??0)===0&&!mr?.extensions?.KHR_texture_transform,'数据图应使用无变换 UV0')
   const P=read(prim.attributes.POSITION,3).map(v=>xf(...v))
   const T=read(prim.attributes.TEXCOORD_0,2).map(([x,y])=>{must(Math.min(x,y)>=0&&Math.max(x,y)<=1,'UV 超出单图集');return [x*W,y*H]})
   const idx=prim.indices==null?P.map((_,i)=>i):read(prim.indices,1)
   must(P.length===T.length&&idx.length%3===0&&idx.every(i=>i<P.length),'索引无效')
   if(hooks?.collect){hooks.collect(node.name,P,idx,prim.material);continue}
   const paint=hooks?.paint(node.name,prim.material)
   for(let j=0;j<idx.length;j+=3){
    const a=idx[j],b=idx[j+1],c=idx[j+2],[x0,y0]=T[a],[x1,y1]=T[b],[x2,y2]=T[c]
    if(paint?.begin)paint.begin(P[a],P[b],P[c])
    const ex=x1-x0,ey=y1-y0,fx=x2-x0,fy=y2-y0,d=ex*fy-ey*fx
    if(Math.abs(d)<1e-9){empty++;continue}
    const xmin=Math.floor(Math.min(x0,x1,x2)),xmax=Math.ceil(Math.max(x0,x1,x2)),ymax=Math.ceil(Math.max(y0,y1,y2))
    let hit=false
    for(let v=Math.floor(Math.min(y0,y1,y2));v<ymax;v++)for(let u=xmin;u<xmax;u++){
     const dx=u+.5-x0,dy=v+.5-y0,r=(dx*fy-dy*fx)/d,t=(ex*dy-ey*dx)/d,l=1-r-t
     if(Math.min(r,t,l)< -1e-8)continue
     hit=true
     const i=v*W+u,inside=Math.min(r,t,l)>1e-7
     if(seen[i]){if(seen[i]===2&&inside)overlaps++;continue}
     seen[i]=inside?2:1;count++
     const x=l*P[a][0]+r*P[b][0]+t*P[c][0],y=l*P[a][1]+r*P[b][1]+t*P[c][1],z=l*P[a][2]+r*P[b][2]+t*P[c][2]
     if(hooks){if(paint)paint.sample(field,3*i,x,y,z);continue}
     let shift=bias
     for(const v of zones){
      const [cx,cy,cz]=v.center,[rx,ry,rz]=v.radius
      shift+=v.bias*Math.exp(-(((x-cx)/rx)**2+((y-cy)/ry)**2+((z-cz)/rz)**2))
     }
     write(field,3*i,x,y,z,Math.max(-1,Math.min(1,shift)),activity)
    }
    if(!hit)empty++
   }
  }
 }
 for(const node of doc.scenes[doc.scene??0].nodes)visit(node,(x,y,z)=>[x,y,z])
 for(const n of Object.keys(parts))must(done.has(n),'缺少指定网格 '+n)
 if(hooks?.collect)return done
 must(count>0&&!overlaps,'没有覆盖或存在 UV 重叠像素 '+overlaps)
 if(padding){
   const q=new Uint32Array(L)
   let top=0,head=0
   for(let i=0;i<L;i++)if(seen[i])q[top++]=i
   function fill(i,j){
    if(seen[j])return
    seen[j]=1;q[top++]=j
    field[3*j]=field[3*i];field[3*j+1]=field[3*i+1];field[3*j+2]=field[3*i+2]
   }
   for(let pass=0;pass<padding;pass++){
    const last=top
    while(head<last){
     const i=q[head++],x=i%W
     if(x>0)fill(i,i-1);if(x+1<W)fill(i,i+1)
     if(i>=W)fill(i,i-W);if(i+W<L)fill(i,i+W)
    }
   }
 }
 return {field,report:{nodes:done.size,pixels:count,overlaps,trianglesWithoutTexelCenters:empty,padding}}
}
module.exports={generate}
if(require.main===module)try{
 const [model,plan,dst]=process.argv.slice(2)
 must(model&&plan&&dst,'node scripts/project-roughness.cjs input.glb layout.json new.png')
 must(!fs.existsSync(dst),'使用新的输出文件名')
 const r=JSON.parse(fs.readFileSync(plan,'utf8').replace(/^\uFEFF/,''))
 const {field,report}=generate(fs.readFileSync(model),r)
 fs.writeFileSync(dst,encode(field,r.width,r.height),{flag:'wx'})
 console.log(JSON.stringify(report))
}catch(e){console.error(e.message);process.exitCode=1}
