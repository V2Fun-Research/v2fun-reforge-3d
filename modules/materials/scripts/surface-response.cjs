#!/usr/bin/env node
'use strict'
// Composite opaque, registered RGB8 base color and ORM using per-surface state maps.
// Requires Node 18+ and Pillow for the CLI decoder. The in-memory API has no dependencies.
const fs=require('node:fs'),path=require('node:path'),{spawnSync}=require('node:child_process')
const clamp=x=>Math.max(0,Math.min(1,x)),byte=x=>Math.round(255*clamp(x)),lerp=(a,b,t)=>a+(b-a)*t
const lin=Array.from({length:256},(_,i)=>i<=10?i/3294.6:Math.pow((i/255+.055)/1.055,2.4))
const encode=x=>byte(x<=.0031308?12.92*x:1.055*Math.pow(x,1/2.4)-.055)
function check(o,keys,label){
 if(!o||typeof o!=='object'||Array.isArray(o))throw Error(label+' 必须是对象')
 for(let k of Object.keys(o))if(!keys.includes(k))throw Error(label+' 不支持 '+k)
}
function n(x,label,lo=0,hi=1){
 if(!Number.isFinite(x)||x<lo||x>hi)throw Error(label+' 参数超出范围或未填写')
 return x
}
function rgb(hex){
 if(typeof hex!=='string'||!/^#[0-9a-f]{6}$/i.test(hex))throw Error('请提供 #rrggbb 色值')
 return hex.slice(1).match(/../g).map(x=>lin[parseInt(x,16)])
}
function medium(obj,label){
 check(obj,['color','rough','metal'],label)
 return {c:rgb(obj.color),r:n(obj.rough,label+'.rough'),m:n(obj.metal,label+'.metal')}
}
function convert(input,plan){
 const {width,height,color,orm,state,detail,field}=input
 if(!Number.isInteger(width)||!Number.isInteger(height)||width<=0||height<=0||width*height>32000000)throw Error('无效的图像尺寸')
 for(let t of [color,orm,state,detail])if(!(t instanceof Uint8Array)||t.length!==3*width*height)throw Error('需要配准的 RGB8 贴图')
 if(field!=null&&(!(field instanceof Uint8Array)||field.length!==3*width*height))throw Error('粗糙度分层图必须与输入配准')
 if(plan.field!=null&&!field)throw Error('未传入粗糙度分层图')
 check(plan,['color','orm','state','detail','field','surfaces','dust'],'plan')
 check(plan.dust,['color','rough','amount'],'dust')
 const dust={c:rgb(plan.dust.color),r:n(plan.dust.rough,'dust.rough'),w:n(plan.dust.amount??1,'dust.amount')}
 const table=[],report={protectedPixels:0,regions:{}}
 if(!plan.surfaces||typeof plan.surfaces!=='object'||Array.isArray(plan.surfaces))throw Error('需要 surfaces 配置')
 for(const [id,o] of Object.entries(plan.surfaces)){
   if(!/^[1-9]\d{0,2}$/.test(id)||+id>255)throw Error('ID 须为 1–255 整数')
   check(o,['label','metal','roughOffset','roughGain','micro','abraded','polished','exposed','dust','colorGain','bands'],id)
   if(o.label!==undefined&&typeof o.label!=='string')throw Error('label 必须是字符串')
   const light=Array.isArray(o.colorGain)?o.colorGain:Array(3).fill(o.colorGain??1)
   if(light.length!==3)throw Error('colorGain 应为单值或三个线性乘数')
   light.forEach(x=>n(x,'colorGain',0,4))
   const bands=o.bands===undefined?[0,0,0]:o.bands
   if(!Array.isArray(bands)||bands.length!==3||[0,1,2].some(i=>!Number.isFinite(bands[i])||bands[i]<0||bands[i]>1))throw Error('bands 需要三个 0 到 1 的幅度')
   if(!field&&bands.some(x=>x!==0))throw Error('使用 bands 需要 field')
   const stats=report.regions[id]={name:o.label||id,pixels:0,abrasion:0,polish:0,exposure:0,deposition:0}
   table[+id]={
    bands,m:o.metal===undefined?-1:n(o.metal,id+'.metal'),offset:n(o.roughOffset??0,'roughOffset',-1,1),gain:n(o.roughGain??1,'roughGain',0,2),
    micro:n(o.micro??0,'micro'),cut:n(o.abraded,'abraded'),rub:n(o.polished,'polished'),
    sub:o.exposed===undefined?null:medium(o.exposed,'exposed'),dust:n(o.dust??1,'dust')*dust.w,light,tint:light.some(x=>x!==1),stats
   }
 }
 const paint=Buffer.from(color),packed=Buffer.from(orm),amount=Buffer.alloc(width*height)
 for(let j=0;j<color.length;j+=3){
   const id=state[j]
   if(!id){report.protectedPixels++;continue}
   const s=table[id]
   if(!s)throw Error('未定义的表面 ID '+id+'，请核实标签图是否经过插值')
   const expose=state[j+1]/255,d=state[j+2]/255*s.dust
   const score=detail[j]/255,polish=detail[j+1]/255,micro=(detail[j+2]-128)/128
   if(expose>0&&!s.sub)throw Error('表面 '+id+' 存在露底像素，需要 exposed 指定下层材质')
   const b=s.bands
   const broad=field?(b[0]*Math.max(-127,field[j]-128)+b[1]*Math.max(-127,field[j+1]-128)+b[2]*Math.max(-127,field[j+2]-128))/127:0
   let m=s.m<0?orm[j+2]/255:s.m,r=clamp(.5+s.gain*(orm[j+1]/255-.5)+s.offset+s.micro*micro+broad)
   // Fresh scoring has precedence over polishing. Exposed substrate and dust cover both.
   r=lerp(lerp(r,s.rub,polish),s.cut,score)
   if(expose>0){
     m=lerp(m,s.sub.m,expose)
     r=lerp(r,s.sub.r,expose)
   }
   amount[j/3]=byte(d)
   packed[j+1]=byte(lerp(r,dust.r,d))
   packed[j+2]=byte(m*(1-d))
   if(expose>0||d>0||s.tint)for(let k=0;k<3;k++){
     let v=lin[color[j+k]]*s.light[k]
     if(expose>0)v=lerp(v,s.sub.c[k],expose)
     paint[j+k]=encode(lerp(v,dust.c[k],d))
   }
   const t=s.stats;t.pixels++;t.abrasion+=score;t.polish+=polish;t.exposure+=expose;t.deposition+=d
 }
 for(const s of Object.values(report.regions))if(s.pixels)for(const key of ['abrasion','polish','exposure','deposition'])s[key]=+(s[key]/s.pixels).toFixed(6)
 return {width,height,color:paint,orm:packed,coverage:amount,report}
}
module.exports={convert}

function run(){
 const [recipe,folder,py='python']=process.argv.slice(2)
 if(!recipe||!folder)throw Error('node scripts/surface-response.cjs plan.json NEW_FOLDER [python]')
 if(fs.existsSync(folder))throw Error('为保留原件，输出目录应为新路径')
 const cfg=JSON.parse(fs.readFileSync(recipe,'utf8').replace(/^\uFEFF/,'')),input={}
 const decoder=[
  'import sys,struct','from PIL import Image',
  'with Image.open(sys.argv[1],formats=["PNG"]) as im:',
  '    if im.mode!="RGB" or "transparency" in im.info or im.width*im.height>32000000 or getattr(im,"n_frames",1)!=1: raise ValueError("Require single opaque RGB PNG")',
  '    sys.stdout.buffer.write(struct.pack("<II",*im.size))',
  '    sys.stdout.buffer.write(im.tobytes())'
 ].join('\n')
 for(let key of ['color','orm','state','detail',...(cfg.field===undefined?[]:['field'])]){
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
 const result=convert(input,cfg),png=require('./png.cjs')
 fs.mkdirSync(folder)
 for(const [name,k] of [['BaseColor','color'],['ORM','orm']])fs.writeFileSync(path.join(folder,name+'.png'),png(result[k],input.width,input.height),{flag:'wx'})
 fs.writeFileSync(path.join(folder,'coverage.json'),JSON.stringify(result.report,null,2),{flag:'wx'})
}
if(require.main===module)try{run()}catch(e){console.error(e.message);process.exitCode=1}
