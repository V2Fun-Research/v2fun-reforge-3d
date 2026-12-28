#!/usr/bin/env node
'use strict'
// Usage: node scripts/artwork.cjs in.glb art.json out.glb [python]
const fs=require('node:fs'),path=require('node:path'),{spawnSync}=require('node:child_process')
const K=require('./materials.cjs'),Fit=require('./reference.cjs'),png=require('./png.cjs'),tile=require('./tiles.cjs'),cat=require('../assets/catalog.json')
const [input,recipe,output,python='python']=process.argv.slice(2)
const py=[
'import sys,io,struct',
'from PIL import Image,ImageOps',
'with Image.open(io.BytesIO(sys.stdin.buffer.read()),formats=("PNG","JPEG","WEBP")) as im:',
'    if im.width*im.height>32000000: raise ValueError("Image too large")',
'    im=ImageOps.exif_transpose(im).convert("RGBA")',
'    sys.stdout.buffer.write(struct.pack("<II",*im.size))',
'    sys.stdout.buffer.write(im.tobytes())'
].join('\n')
function decode(bytes){
 const result=spawnSync(python,['-I','-c',py],{input:bytes,maxBuffer:140*1024*1024,windowsHide:true})
 if(result.error||result.status!==0)throw Error('图像解码失败，请检查文件以及 Python 和 Pillow。'+(result.error?.message||result.stderr.toString().slice(-200)))
 const a=result.stdout
 return {width:a.readUInt32LE(),height:a.readUInt32LE(4),data:a.subarray(8)}
}
async function main(){
 if(!input||!recipe||!output)throw Error('node scripts/artwork.cjs input.glb art.json output.glb [python]')
 const src=K.parse(fs.readFileSync(input)),manifest=JSON.parse(fs.readFileSync(recipe,'utf8').replace(/^\uFEFF/,'')),rows=K.analyze(src.j,cat)
 const image=f=>decode(fs.readFileSync(path.resolve(path.dirname(recipe),f)))
 const ref=image(manifest.reference),jobs=manifest.edits,edits=[],summary=[],data=new Map()
 if(!Array.isArray(jobs)||!jobs.length)throw Error('需要原画调校计划')
 const allowed=new Set('slot id evidence sample target mask detail detailOpacity texture tint finish rough normal metal repeat rotation size wholeSurface sharedOK'.split(' '))
 for(let job of jobs){
 const {slot,id}=job,row=rows[slot],item=cat.items.find(x=>x.id===id)
 if(!row||!Number.isInteger(slot)||!item||data.has(slot))throw Error('无效或重复的材质槽或预设')
 if(Object.keys(job).some(k=>!allowed.has(k)))throw Error('调校计划含未知参数')
 if(!job.evidence?.trim())throw Error('请记录原画中该区域可见的表面与细节')
 if(!row.canTile||row.level==='protected'||row.shared&&job.sharedOK!==true)throw Error(row.name+' 需要检查适用范围、特殊着色及 UV')
 const sampled=Fit.sample(ref,job.sample),target=job.target||sampled
 const orig=await Fit.textures(src,slot,decode,b=>Buffer.from(b,'base64'))
 const layers={mask:job.mask?image(job.mask):null,detail:job.detail?image(job.detail):null}
 const fit=Fit.compose(item,tile(item,cat.size),orig,{...job,target},layers),maps={}
 for(let ch of ['color','orm','normal'])maps[ch]=png(fit[ch],fit.width,fit.height)
 data.set(slot,maps);edits.push({slot,id,mode:'art'})
 summary.push({slot,name:row.name,id,sampled,target,size:[fit.width,fit.height],mask:!!job.mask,detail:!!job.detail,evidence:job.evidence})
 }
 const result=K.apply(src,cat,edits,(id,key,slot)=>data.get(slot)[key])
 K.parse(result);fs.writeFileSync(output,result,{flag:'wx'});console.log(JSON.stringify({file:output,summary},null,2))
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
