// Embed two models and a single drawing. The portable page does not fetch network assets.
'use strict'
const fs=require('fs'),path=require('path')
const root=path.resolve(process.argv[2]),assets=path.resolve(__dirname,'../assets'),vendor=path.join(assets,'three')
const map={three:'three.module.js',core:'three.core.js',orbit:'OrbitControls.js',load:'GLTFLoader.js',rect:'RectAreaLightUniformsLib.js',rectLib:'RectAreaLightTexturesLib.js',geo:'BufferGeometryUtils.js'}
const imports={}
for(const [key,file] of Object.entries(map)){
 const m=fs.readFileSync(path.join(vendor,file),'utf8').replaceAll('./three.core.js','core').replaceAll('../utils/BufferGeometryUtils.js','geo').replaceAll('./RectAreaLightTexturesLib.js','rectLib')
 imports[key]='data:text/javascript;charset=utf-8;base64,'+Buffer.from(m).toString('base64')
}
const meta=path.join(root,'evidence','inputs.json')
const inputs=fs.existsSync(meta)?JSON.parse(fs.readFileSync(meta,'utf8').replace(/^\uFEFF/,'')):{}
const preview=inputs.reference_kind==='model-preview'
const title=(process.argv[3]||(preview?'模型对照':'原画与模型')).replace(/[^\p{L}\p{M}\p{N} .·_｜-]/gu,'').slice(0,80)
const art=fs.readdirSync(path.join(root,'original')).find(f=>/^art\.(png|jpe?g)$/.test(f))
const read=f=>fs.readFileSync(path.join(root,f))
async function proxy(data){
 if(!process.argv.includes('--compact'))return data
 // Only the browser copy changes. Requires optional node module sharp.
 const sharp=require('sharp')
 const n=data.readUInt32LE(12),json=JSON.parse(data.toString('utf8',20,20+n))
 if(json.buffers.length!==1||json.extensionsRequired?.length||json.extensionsUsed?.some(e=>/texture_transform|meshopt|draco/.test(e)))return data
 const imgs=new Map((json.images||[]).map(o=>[o.bufferView,o]))
 const preserve=new Set()
 for(const m of json.materials||[]){
  for(const slot of [m.occlusionTexture,m.pbrMetallicRoughness?.metallicRoughnessTexture,m.pbrMetallicRoughness?.baseColorTexture]){
   if(slot)preserve.add(json.images[json.textures[slot.index].source].bufferView)
  }
 }
 const buffers=[]
 let size=0
 for(let i=0;i<json.bufferViews.length;i++){
  const view=json.bufferViews[i],offset=28+n+(view.byteOffset||0)
  let buf=data.subarray(offset,offset+view.byteLength)
  if(imgs.has(i)&&!preserve.has(i)){
   const im=imgs.get(i)
   if(!['image/jpeg','image/png'].includes(im.mimeType))return data
   const src=sharp(buf,{limitInputPixels:150000000}),meta=await src.metadata(),lim=process.env.REVIEW_MAX?+process.env.REVIEW_MAX:1792
   if(meta.width>lim||meta.height>lim||!meta.hasAlpha){
    const o=src.resize(lim,lim,{fit:'inside',withoutEnlargement:true})
    if(meta.hasAlpha){buf=await o.png().toBuffer();im.mimeType='image/png'}
    else{buf=await o.jpeg({quality:93,chromaSubsampling:'4:4:4'}).toBuffer();im.mimeType='image/jpeg'}
   }
  }
  view.byteOffset=size;view.byteLength=buf.length;const pad=(4-buf.length%4)%4
  buffers.push(buf,Buffer.alloc(pad));size+=buf.length+pad
 }
 json.buffers[0].byteLength=size
 const j=Buffer.from(JSON.stringify(json)),len=Math.ceil(j.length/4)*4,head=Buffer.alloc(28+len,32)
 head.write('glTF',0);head.writeUInt32LE(2,4);head.writeUInt32LE(head.length+size,8);head.writeUInt32LE(len,12);head.write('JSON',16);j.copy(head,20)
 head.writeUInt32LE(size,len+20);head.write('BIN\0',len+24)
 return Buffer.concat([head,...buffers])
}
const wire=require('./wire.cjs')
async function run(){
 const src=fs.readFileSync(path.join(assets,'review.html.in'),'utf8')
 const values={TITLE:title,ART:read('original/'+art).toString('base64'),MIME:art.endsWith('.png')?'image/png':'image/jpeg',IMPORTS:JSON.stringify({imports})}
 values.ARTLABEL=preview?'模型参考视图':'原画'
 values.ARTNOTE=preview?'模型参考视图由导入的模型渲染生成。':'原画用于核对形体、结构和材质。'
 values.SOURCELABEL=inputs.provenance==='codex-import'?'V2Fun 导入':'V2Fun 参考'
 const records=[]
 for(const [key,f] of [['CLOUD','source-models/mesh.glb'],['FINAL','exports/asset.glb']]){
  const data=read(f)
  records.push(wire.source(path.join(root,f),data))
  values[key]=(await proxy(data)).toString('base64')
 }
 Object.assign(values,wire.fields(records))
 const controls={colors:{}}
 const present=f=>fs.existsSync(path.join(root,f))
 if(present('Textures/ControlORM.png')){
  if(!present('evidence/verification.json')||JSON.parse(read('evidence/verification.json')).sha256!==require('crypto').createHash('sha256').update(read('exports/asset.glb')).digest('hex'))throw Error('Run check_response.py on this exact GLB before embedding the control map')
  const verify=JSON.parse(read('evidence/verification.json'))
  if(verify.controlled?.occlusion_audit){
   for(const [key,file] of [['aoabc','AOCompare'],['roughabc','RoughCompare']]){
    const raw=read('Textures/'+file+'.png')
    if(verify.controlled[file+'_sha256']!==require('crypto').createHash('sha256').update(raw).digest('hex'))throw Error('Control map changed after validation')
    controls[key]='data:image/png;base64,'+raw.toString('base64')
   }
  }
  controls.orm='data:image/png;base64,'+read('Textures/ControlORM.png').toString('base64')
 }
 if(present('Color/basecolor.json')){
  const resolved=present('Color/resolved-plan.json')?JSON.parse(read('Color/resolved-plan.json')):{}
  for(const [name,rec] of Object.entries(JSON.parse(read('Color/basecolor.json')))){
   // Check that the selected original is the actual input of this pass. Never follow
   // arbitrary recipe paths outside the project or embed an unrelated matching name.
   const isName=t=>typeof t==='string'&&/^[^.:\\/][^:\\/]*$/.test(t)&&t!=='..'
   const candidates=['Textures']
   if(isName(resolved.source)) candidates.push(resolved.source)
   if(isName(rec.control_file)) candidates.unshift('Color/controls')
   for(const folder of new Set(candidates)){
    if(!present(folder)||!fs.statSync(path.join(root,folder)).isDirectory())continue
    const self=fs.realpathSync(root)+path.sep
    for(const f of fs.readdirSync(path.join(root,folder))){
     if(!/\.(png|jpg|jpeg)$/i.test(f)||!(f===rec.source_file||f===rec.control_file||path.parse(f).name===path.parse(rec.file).name))continue
     const loc=fs.realpathSync(path.join(root,folder,f))
     if(!loc.startsWith(self)||!fs.statSync(loc).isFile())continue
     const buf=fs.readFileSync(loc)
     if(require('crypto').createHash('sha256').update(buf).digest('hex')===rec.source_sha256){
      controls.colors[name]='data:image/'+(f.toLowerCase().endsWith('.png')?'png':'jpeg')+';base64,'+buf.toString('base64')
      break
     }
    }
    if(controls.colors[name])break
   }
   if(!controls.colors[name])throw Error('Missing original Base Color for '+name)
  }
 }
 values.CONTROLS=JSON.stringify(controls).replaceAll('<','\\u003c')
 let page=src.replace(/__([A-Z]+)__/g,(_,k)=>values[k])+'\n<!--\nThree.js\n'+fs.readFileSync(path.join(vendor,'LICENSE'),'utf8')+'\n-->\n'
 if(process.argv.includes('--compact'))page=page.replace('拖动旋转　·','预览法线等贴图已压缩　·　拖动旋转　·')
 fs.writeFileSync(path.join(root,'exports/Compare.html'),page)
 console.log('Compare.html',page.length)
}
run().catch(e=>{console.error(e.message);process.exitCode=1})
