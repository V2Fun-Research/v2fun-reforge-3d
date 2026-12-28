'use strict'
// Match the exact bytes being embedded, never pair meshes by filename alone.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto')
const {spawnSync}=require('node:child_process')
const {gzipSync,gunzipSync}=require('node:zlib')
const os=require('node:os')
const hash=data=>crypto.createHash('sha256').update(data).digest('hex')
const sibling=(file,suffix)=>path.join(path.dirname(file),path.parse(file).name+suffix)
const read=file=>fs.readFileSync(path.join(__dirname,'../assets',file),'utf8')
const check=(ok,reason)=>{if(!ok)throw Error(reason)}
function encode(record,data,blend){
  check(record.version===1&&record.sha256===hash(data),'GLB 已变化')
  check(/^[0-9a-f]{64}$/.test(record.blend_sha256),'缺少源文件摘要')
  if(blend)check(hash(fs.readFileSync(blend))===record.blend_sha256,'Blender 工程已变化')
  const doc=JSON.parse(data.toString('utf8',20,20+data.readUInt32LE(12)))
  const counts={},chunks=[],output={ranges:{},size:0,evaluated:!!record.evaluated}
  for(const k of ['vertices','edges','tri','quad','ngon']){
    check(Number.isSafeInteger(record[k])&&record[k]>=0,'无效布线统计')
    output[k]=record[k]
  }
  let total=0,hidden=0
  doc.meshes.forEach((m,i)=>m.primitives.forEach((p,j)=>{
    const n=doc.accessors[p.indices??p.attributes.POSITION].count/3
    check((p.mode??4)===4&&Number.isSafeInteger(n)&&n>0,'仅支持三角网格')
    counts[i+':'+j]=n
    total+=n
  }))
  for(const [key,value] of Object.entries(record.masks)){
    const n=counts[key]
    check(Number.isSafeInteger(n),'未知网格编号')
    const bytes=gunzipSync(Buffer.from(value,'base64'),{maxOutputLength:n})
    check(bytes.length===n,'布线数据长度异常')
    for(const mask of bytes){
      check(mask<=7,'无效边标记')
      hidden+=3-[0,1,1,2,1,2,2,3][mask]
    }
    output.ranges[key]=[output.size,n]
    output.size+=n
    chunks.push(bytes)
  }
  check(total===record.triangles || record.triangles===undefined,'三角面数变化')
  check(output.vertices>0 && total>=output.tri+2*output.quad+3*output.ngon &&
    hidden===2*(total-output.tri-output.quad-output.ngon),'源面及对角线数量不符')
  if(output.size)output.mask=gzipSync(Buffer.concat(chunks),{level:4}).toString('base64')
  return output
}
function source(file,data){
  if(process.env.REVIEW_WIRE_FALLBACK===path.resolve(file))return null
  const cache=sibling(file,'.wire.json'),blend=sibling(file,'.blend')
  const hasBlend=fs.existsSync(blend)&&fs.lstatSync(blend).isFile()
  if(fs.existsSync(cache)&&fs.lstatSync(cache).isFile()){
    try{return encode(JSON.parse(fs.readFileSync(cache,'utf8')),data,hasBlend?blend:null)}
    catch(err){console.warn('WIRE_CACHE_INVALID',path.basename(file),err.message.slice(0,80))}
  }
  if(!hasBlend)return null
  // Standalone use does not write into the input directory. finalize.py makes
  // a reusable cache beside the actual export before building linked views.
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'review-wire-'))
  const dest=path.join(dir,'edges.json')
  try{
    const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>!/^V2FUN_/i.test(k)))
    const result=spawnSync(process.env.REVIEW_BLENDER||'blender',
      ['-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
       '-P',path.join(__dirname,'wire_source.py'),'--',blend,file,dest],
      {windowsHide:true,stdio:'ignore',env})
    check(result.status===0,'检查 REVIEW_BLENDER 或源网格匹配')
    return encode(JSON.parse(fs.readFileSync(dest,'utf8')),data,blend)
  }catch(err){
    console.warn('WIRE_GLB_ONLY',path.basename(file),err.message.slice(0,100))
    return null
  }finally{
    if(fs.existsSync(dest))fs.unlinkSync(dest)
    fs.rmdirSync(dir)
  }
}
function fields(records){
  return {WIRECSS:read('wire.css'),WIREBAR:read('wire.html.in'),
    WIREJS:read('wire.js').replace('/*WIRE_DATA*/',()=>JSON.stringify(records).replaceAll('<','\\u003c'))}
}
module.exports={fields,source,encode}
