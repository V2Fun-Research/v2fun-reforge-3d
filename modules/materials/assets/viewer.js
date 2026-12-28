import * as T from 'three'
import {OrbitControls} from 'three/orbit'
import {GLTFLoader} from 'three/gltf'
const $=id=>document.getElementById(id),icon=id=>'<svg><use href="#s-'+id+'"/></svg>',lookup=id=>cat.items.find(i=>i.id===id)
const esc=s=>String(s??'').replace(/[<>&"']/g,k=>'&#'+k.charCodeAt(0)+';')
const num=x=>String(cat.items.indexOf(x)+1).padStart(3,'0')
const decode=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
function save(name,b,type='application/octet-stream'){
 const url=URL.createObjectURL(new Blob([b],{type})),a=document.createElement('a')
 a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),15000)
}
let timer
function toast(msg){$('toast').hidden=false;$('toast').textContent=msg;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,3900)}
function png(rgb,n=cat.size,h=n){
 const canvas=document.createElement('canvas');canvas.width=n;canvas.height=h
 const cx=canvas.getContext('2d'),img=cx.createImageData(n,h),d=img.data
 for(let a=0,b=0;a<rgb.length;a+=3,b+=4){d[b]=rgb[a];d[b+1]=rgb[a+1];d[b+2]=rgb[a+2];d[b+3]=255}
 cx.putImageData(img,0,0);return decode(canvas.toDataURL().split(',')[1])
}
// Store ZIP for PNGs, with CRC-32 and UTF-8 names.
function zip(parts){
 let blocks=[],directories=[],offset=0
 function crc(data){let c=-1;for(let b of data){c^=b;for(let j=0;j<8;j++)c=(c>>>1)^((c&1)?0xedb88320:0)}return (c^-1)>>>0}
 const header=(...nums)=>{let a=new Uint8Array(nums.length*2),v=new DataView(a.buffer);nums.forEach((n,i)=>v.setUint16(i*2,n,true));return a}
 for(const [key,b]of Object.entries(parts)){
 const name=new TextEncoder().encode(key),s=b.length,k=crc(b)
 const info=[20,2048,0,0,33,k,k>>>16,s,s>>>16,s,s>>>16,name.length,0]
 let h=header(0x4b50,0x0403,...info),c=header(0x4b50,0x0201,20,...info,0,0,0,0,0,offset,offset>>>16)
 blocks.push(h,name,b);directories.push(c,name);offset+=h.length+name.length+s
 }
 let n=directories.length/2,l=directories.reduce((a,d)=>a+d.length,0)
 return new Blob([...blocks,...directories,header(0x4b50,0x0605,0,0,n,n,l,l>>>16,offset,offset>>>16,0)],{type:'application/zip'})
}
let renderer,orbit,selected=cat.items[0],group='全部材质',modelMode=false,favorites=new Set(),flat=false,current,live,settings
let original=null,rows=[],slot=0,edits=new Map(),modelScene,modelCamera,modelDist,showOriginal=false,nameGLB='',revision=0
try{favorites=new Set(JSON.parse(localStorage.getItem('surface-stars-v2')||'[]').filter(lookup))}catch{}
try{renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})}catch{}
// Project the static, evaluated bounds on the optical axis. Fit once for all linked views.
function fitDepth(camera,box){
 if(!box||box.isEmpty())return
 const dir=camera.getWorldDirection(new T.Vector3())
 const center=box.getCenter(new T.Vector3()).sub(camera.position).dot(dir)
 const size=box.getSize(new T.Vector3()),r=Math.max(1e-9,size.length()*.5)
 const half=.5*(Math.abs(dir.x)*size.x+Math.abs(dir.y)*size.y+Math.abs(dir.z)*size.z)
 const min=center-half,max=center+half
 const near=Math.max(.00009*r, min>0 ? .78*min : .00016*r)
 const far=Math.max(near+2*r, max+.15*r)
 if(!Number.isFinite(far+near))return
 camera.near=near;camera.far=far;camera.updateProjectionMatrix()
}
const studio=new T.Scene(),camera=new T.PerspectiveCamera(33,1,.01,60)
const sphere=new T.Mesh(new T.SphereGeometry(1,112,80)),plane=new T.Mesh(new T.PlaneGeometry(2,2))
studio.add(sphere,plane)
function light(scene){
 scene.environment=studio.environment;scene.environmentIntensity=.77
 scene.add(new T.HemisphereLight(0xfff9f4,0x928789,.41))
 let key=new T.DirectionalLight(0xfff5eb,2.47);key.position.set(-5,7,3.3);scene.add(key)
 let rim=new T.DirectionalLight(0xbcd6ff,1.25);rim.position.set(2,2,-3);scene.add(rim)
}
if(renderer){
 renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.NeutralToneMapping;renderer.toneMappingExposure=.75
 studio.environment=makeLightMap(renderer);light(studio)
}
function texture(data,n,srgb=false){
 const rgba=new Uint8Array(n*n*4)
 for(let i=0,j=0;i<data.length;i+=3,j+=4){rgba[j]=data[i];rgba[j+1]=data[i+1];rgba[j+2]=data[i+2];rgba[j+3]=255}
 const tex=new T.DataTexture(rgba,n,n,T.RGBAFormat)
 if(srgb)tex.colorSpace=T.SRGBColorSpace
 tex.flipY=true;tex.wrapS=tex.wrapT=T.RepeatWrapping;tex.magFilter=T.LinearFilter;tex.minFilter=T.LinearMipMapLinearFilter;tex.generateMipmaps=true;tex.anisotropy=4;tex.needsUpdate=true
 return tex
}
function mat(raw,n){
 const orm=texture(raw.orm,n),map=texture(raw.color,n,true),normalMap=texture(raw.normal,n)
 return new T.MeshStandardMaterial({map,normalMap,metalnessMap:orm,roughnessMap:orm,metalness:1,roughness:1})
}
function release(m){if(!m)return;for(let t of new Set([m.map,m.normalMap,m.roughnessMap]))t?.dispose();m.dispose()}
function geometry(m){
 sphere.visible=!flat;plane.visible=flat;sphere.material=plane.material=m
 for(let tex of [m.map,m.roughnessMap,m.normalMap])tex.repeat.set(flat?1:2,1)
}
function render(){
 if(!renderer)return
 const target=$(modelMode?'modelStage':'ballStage'),cameraNow=modelMode?modelCamera:camera,sc=modelMode?modelScene:studio
 if(!cameraNow||!sc||!target.clientWidth)return
 const w=target.clientWidth,h=target.clientHeight
 const scale=Math.min(window.devicePixelRatio||1,2)
 if(renderer.domElement.width!==Math.floor(w*scale)||renderer.domElement.height!==Math.floor(h*scale)){renderer.setPixelRatio(scale);renderer.setSize(w,h)}
 cameraNow.aspect=w/h;cameraNow.updateProjectionMatrix();if(modelMode)fitDepth(cameraNow,sc.userData.depthBounds);renderer.render(sc,cameraNow)
}
let spinFrame=0,lastTime=0
function spinStep(now){
 if(!orbit?.autoRotate)return
 orbit.update(Math.min((now-lastTime)/1000,.1))
 lastTime=now;spinFrame=requestAnimationFrame(spinStep)
}
function ballSpin(on){
 cancelAnimationFrame(spinFrame)
 if(orbit)orbit.autoRotate=on
 $('ballSpin').textContent=on?'暂停旋转':'自动旋转'
 $('ballSpin').classList.toggle('active',on)
 $('ballSpin').setAttribute('aria-pressed',String(on))
 if(on){lastTime=performance.now();spinFrame=requestAnimationFrame(spinStep)}
}
$('ballSpin').onclick=()=>ballSpin(!orbit.autoRotate)
$('ballHome').onclick=()=>{ballSpin(false);resetCamera()}
function mount(){
 ballSpin(false)
 $('ballTools').hidden=!renderer||modelMode||flat
 if(!renderer)return
 const target=$(modelMode?'modelStage':'ballStage'),cam=modelMode?modelCamera:camera
 orbit?.dispose();renderer.domElement.remove()
 if(!cam)return
 target.append(renderer.domElement)
 orbit=new OrbitControls(cam,renderer.domElement);orbit.enablePan=modelMode;orbit.enableRotate=!flat||modelMode
 if(!modelMode&&!flat){
  orbit.autoRotateSpeed=4
  orbit.addEventListener('start',()=>ballSpin(false))
 }
 orbit.addEventListener('change',render)
 resetCamera()
}
function resetCamera(){
 if(!renderer||!orbit||modelMode&&!modelCamera)return
 const cam=modelMode?modelCamera:camera
 orbit.target.set(0,0,0)
 if(modelMode){const el=$('modelStage');cam.position.set(.26,.15,1).normalize().multiplyScalar(modelDist*Math.max(1,.93*el.clientHeight/Math.max(1,el.clientWidth)));orbit.minDistance=modelDist*.03;orbit.maxDistance=modelDist*6}
 else{cam.position.set(0,0,flat?3.43:4.3);orbit.minDistance=1.15;orbit.maxDistance=10}
 orbit.update();render()
}
new ResizeObserver(render).observe($('ballStage'));new ResizeObserver(render).observe($('modelStage'))
function slider(parent,label,id,val,max,fn){
 let row=document.createElement('label');row.className='slider';row.innerHTML='<span>'+label+'</span><input id="'+id+'" type="range" min="0" step="0.01" max="'+max+'" value="'+val+'"><output>'+val.toFixed(2)+'</output>';parent.append(row)
 $(id).oninput=()=>{let t=Number($(id).value);row.lastChild.textContent=t.toFixed(2);fn(t)}
}
function star(id){
 if(favorites.has(id))favorites.delete(id);else favorites.add(id)
 try{localStorage.setItem('surface-stars-v2',JSON.stringify([...favorites]))}catch{}
 $('fav').classList.toggle('faved',favorites.has(selected.id));groups();grid()
}
function groups(){
 const groupBtn=(key,count,ico)=>'<button data-group="'+key+'" class="'+(key===group?'active':'')+'">'+ico+key+'<small>'+count+'</small></button>'
 $('groupAll').innerHTML=groupBtn('全部材质',cat.items.length,icon('grid'))+groupBtn('我的收藏',favorites.size,icon('book'))
 $('groups').innerHTML=cat.groups.map(g=>{
 let items=cat.items.filter(x=>x.group===g)
 return groupBtn(g,items.length,'<i style="background-image:linear-gradient(140deg,#fff4,transparent 40%,#2113),linear-gradient(35deg,'+items[1].color+','+items[0].color+')"></i>')
 }).join('')
 $('navLib').querySelectorAll('button').forEach(b=>b.onclick=()=>{group=b.dataset.group;$('search').value='';groups();grid();$('gridArea').scrollTop=0})
}
// One offscreen sphere, reused across the visible rows. No imported texture files.
let sample
function thumbnail(item,raw){
 const n=192
 if(renderer&&sample===undefined){
  try{
   const gpu=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true})
   gpu.setSize(n,n,false)
   gpu.toneMapping=renderer.toneMapping;gpu.toneMappingExposure=renderer.toneMappingExposure
   const scene=new T.Scene(),cam=new T.PerspectiveCamera(33,1,.01,60)
   cam.position.z=4.3
   light(scene);scene.environment=makeLightMap(gpu)
   const swatch=new T.Mesh(sphere.geometry)
   scene.add(swatch)
   sample={gpu,scene,cam,swatch}
  }catch{sample=false}
 }
 if(sample){
  const {gpu,scene,cam,swatch}=sample
  const m=mat(raw,n)
  for(const tex of [m.map,m.roughnessMap,m.normalMap])tex.repeat.set(2,1)
  swatch.material=m
  gpu.render(scene,cam)
  release(m)
  return gpu.domElement.toDataURL('image/webp',.9)
 }
 return URL.createObjectURL(new Blob([png(raw.color,n)],{type:'image/png'}))
}
const swatches=proceduralGallery(tile.toString(),item=>tile(item,192),thumbnail)
function grid(){
 swatches.reset()
 const term=$('search').value.toLowerCase().trim()
 let items=cat.items.filter(x=>(group==='全部材质'||group===x.group||group==='我的收藏'&&favorites.has(x.id))&&[x.name,x.id,x.en,x.group,...x.strong,...x.weak,x.note].join(' ').toLowerCase().includes(term))
 $('heading').textContent=group;$('total').textContent=items.length
 $('grid').innerHTML=items.map(x=>'<article data-id="'+x.id+'" tabindex="0" class="card '+(x===selected?'selected':'')+'"><div class="art"><img alt="" draggable="false"><span class="num">'+num(x)+'</span><button class="save '+(favorites.has(x.id)?'faved':'')+'" aria-label="收藏 '+esc(x.name)+'">'+icon('book')+'</button></div><div class="copy"><b>'+esc(x.name)+'</b><small>'+esc(x.en)+'</small></div></article>').join('')||'<p style="grid-column:1/-1">这里还没有材质。试试其他分类或关键词。</p>'
 for(let a of $('grid').children)if(a.dataset.id){
 let x=lookup(a.dataset.id)
 swatches.watch(a.querySelector('img'),x)
 a.onclick=e=>{if(e.target.closest('button'))return star(x.id);choose(x)}
 a.onkeydown=e=>{if(e.target===a&&e.key==='Enter')choose(x)}
 }
}
function tuned(){
 const orm=current.orm.slice(),normal=current.normal.slice(),gain=settings.normal,delta=(settings.rough-selected.rough)*255
 for(let k=0;k<orm.length;k+=3){
 orm[k+1]=Math.max(0,Math.min(255,Math.round(orm[k+1]+delta)));orm[k+2]=Math.round(settings.metal*255)
 if(gain===1)continue
 let x=(normal[k]-127.5)*gain,y=(normal[k+1]-127.5)*gain,z=normal[k+2]-127.5,t=127.5/Math.hypot(x,y,z)
 normal[k]=Math.round(127.5+t*x);normal[k+1]=Math.round(127.5+t*y);normal[k+2]=Math.round(127.5+t*z)
 }
 return {color:current.color,orm,normal}
}
function refresh(){
 if(!renderer)return
 const dst=live.roughnessMap.image.data,src=current.orm
 for(let i=0,k=0;i<src.length;i+=3,k+=4){dst[k+1]=Math.round(Math.max(0,Math.min(255,src[i+1]+255*(settings.rough-selected.rough))));dst[k+2]=settings.metal*255}
 live.roughnessMap.needsUpdate=true;live.normalScale.setScalar(settings.normal);render()
}
function choose(x){
 selected=x;settings={rough:x.rough,metal:x.metal,normal:1}
 document.querySelectorAll('.card').forEach(el=>el.classList.toggle('selected',x.id===el.dataset.id))
 $('serial').textContent=x.group+'   /   '+num(x);$('title').textContent=x.name;$('en').textContent=x.en
 $('note').textContent=x.note;$('span').textContent='参考幅宽 '+x.span+' mm'
 $('params').innerHTML=''
 for(let [key,title]of [['rough','粗糙度'],['metal','金属度'],['normal','法线强度']])slider($('params'),title,key,settings[key],key==='normal'?2:1,v=>{settings[key]=v;refresh()})
 $('fav').classList.toggle('faved',favorites.has(x.id))
 current=tile(x,cat.size)
 if(!renderer){$('fallback')?.remove();let img=new Image();img.id='fallback';swatches.watch(img,x);$('ballStage').append(img);$('shape').hidden=true;return}
 release(live);live=mat(current,cat.size);geometry(live);render()
}
function setFlat(v){flat=v;geometry(live);$('flat').classList.toggle('active',v);$('ball').classList.toggle('active',!v);$('ballStage').classList.toggle('flat',v);mount()}
$('search').oninput=()=>{grid();$('gridArea').scrollTop=0}
$('flat').onclick=()=>setFlat(true);$('ball').onclick=()=>setFlat(false)
$('fav').onclick=()=>star(selected.id);$('reset').onclick=()=>choose(selected)
$('download').onclick=()=>{
 let raw=tuned(),files={}
 for(const k in raw)files[selected.id+'-'+k+'.png']=png(raw[k])
 files['preset.json']=new TextEncoder().encode(JSON.stringify({id:selected.id,name:selected.name,spanMM:selected.span,settings,channels:['sRGB color','Linear ORM','OpenGL +Y normal'],baked:true},null,2))
 save(selected.id+'-PBR.zip',zip(files),'application/zip')
}
let artImage=null,picks=new Map()
async function decodeImage(data){
 const bitmap=await createImageBitmap(new Blob([data]),{colorSpaceConversion:'none',premultiplyAlpha:'none'})
 if(bitmap.width*bitmap.height>32000000){bitmap.close();throw Error('请使用不超过 3200 万像素的图像')}
 const frame=document.createElement('canvas');frame.width=bitmap.width;frame.height=bitmap.height
 const ctx=frame.getContext('2d');ctx.drawImage(bitmap,0,0);bitmap.close()
 return ctx.getImageData(0,0,frame.width,frame.height)
}
$('guideBtn').onclick=()=>$('guideFile').click()
$('guideFile').onchange=async e=>{
 let file=e.target.files[0];e.target.value='';if(!file)return
 try{
 artImage=await decodeImage(await file.arrayBuffer())
 let cv=$('reference');cv.width=artImage.width;cv.height=artImage.height
 cv.getContext('2d').putImageData(artImage,0,0)
 $('guide').hidden=false;$('guideBtn').lastChild.textContent='更换原画'
 picks.clear();panel();resetCamera()
 }catch(e){toast(e.message)}
}
$('clearGuide').onclick=()=>{
 artImage=null;picks.clear();$('guide').hidden=true;$('reference').width=1
 $('guideBtn').lastChild.textContent='导入原画';panel();resetCamera()
}
function guideStatus(){
 const pick=picks.get(slot)
 $('targetLine').innerHTML=pick?'<i style="background:'+pick.target+'"></i>'+pick.target+' · 可重新取色':'点选当前区域的中间色，避开高光和阴影'
}
$('reference').onclick=e=>{
 if(!rows[slot]||rows[slot].level==='protected')return toast('请先选择可编辑的材质槽')
 try{
 const box=e.target.getBoundingClientRect(),uv=[(e.clientX-box.x)/box.width,(e.clientY-box.y)/box.height]
 const target=ArtFit.sample(artImage,uv)
 picks.set(slot,{target,uv});guideStatus()
 if($('pigment')){$('pigment').value=target;$('hex').textContent=target;$('apply').disabled=false;$('apply').textContent='按原画应用到当前材质槽'}
 else toast('已记录取色，请从目标列表选择基材')
 }catch(error){toast(error.message)}
}
function artControls(x,row,prev){
 const keep=prev?.mode==='art'&&prev.id===x.id?prev.config:{}
 const pick=picks.get(slot),target=pick?.corrected||pick?.target||x.color
 const box=$('set')
 box.innerHTML='<div class="fitrow"><b>校正底色</b><input id="pigment" type="color" value="'+target+'"><code id="hex">'+target+'</code></div>'
 $('pigment').oninput=()=>{$('hex').textContent=$('pigment').value;if(pick)pick.corrected=$('pigment').value}
 for(let [key,label,start,limit] of [['tint','调色量',.48,1],['texture','纹理量',.18,1],['repeat','重复次数',1,12],['rotation','角度 °',0,360],['rough','粗糙度',x.rough,1],['finish','光泽混合',.32,1],['normal','凹凸强度',.14,1.5]]){
 slider(box,label,'fit-'+key,keep[key]??start,limit,()=>{})
 if(key==='repeat')$('fit-repeat').min=.01
 if(key==='rotation')$('fit-rotation').step=1
 }
 const wrap=document.createElement('div')
 wrap.innerHTML='<div class="fitrow"><label>UV 遮罩 · 白色区域生效<input type="file" accept="image/png" id="uvMask"></label><label>UV 细节 · 透明背景 PNG<input type="file" accept="image/png" id="uvDetail"></label></div><div class="hint" id="kept"></div><div class="fitrow"><label><input type="checkbox" id="whole"> 已核对图案，允许处理整槽</label>'+(row.shared?'<label><input type="checkbox" id="sharedOK"> 确认所有使用者一起调整</label>':'')+'</div>'
 box.append(wrap);$('whole').checked=!!keep.wholeSurface
 if(prev?.layers?.mask||prev?.layers?.detail){
 $('kept').innerHTML='沿用上一轮的'+(prev.layers.mask?'遮罩':'')+(prev.layers.detail?'细节层':'')+'。<label><input type="checkbox" id="clearLayers">取消沿用</label>'
 }
 slider(box,'细节强度','fit-detailOpacity',keep.detailOpacity??1,1,()=>{})
 $('apply').disabled=!pick
 $('apply').textContent=pick?'按原画应用到当前材质槽':'请先在原画上取色'
 $('explain').textContent='先在原画取色，再校正亮暗。纹理只参与表面起伏和相对明暗，原金属度保留。已有贴图时请上传 UV 遮罩或明确选择整槽处理。'
}
async function applyArt(entry,prev){
 const id=entry.slot,config={target:$('pigment').value,wholeSurface:$('whole').checked}
 if($('sharedOK')&&!$('sharedOK').checked)throw Error('请核对共享材质影响范围')
 for(let key of ['tint','texture','repeat','rotation','rough','finish','normal','detailOpacity'])config[key]=Number($('fit-'+key).value)
 const maskFile=$('uvMask').files[0],detailFile=$('uvDetail').files[0],reuse=!$('clearLayers')?.checked
 const src=original,model=await ArtFit.textures(src,id,decodeImage,decode),layers={}
 for(const [name,file]of [['mask',maskFile],['detail',detailFile]])layers[name]=file?await decodeImage(await file.arrayBuffer()):reuse?prev?.layers?.[name]:null
 if(src!==original||slot!==id)throw Error('当前模型或材质槽已经改变')
 const x=lookup(entry.id),out=ArtFit.compose(x,tile(x,cat.size),model,config,layers)
 let maps={}
 for(const k of ['color','orm','normal'])maps[k]=png(out[k],out.width,out.height)
 return {...entry,config,layers,maps}
}
function stageEntries(next){
 const jobs=[...next.values()].map(e=>e.mode==='art'?{id:e.id,slot:e.slot,mode:e.mode}:e)
 return SurfaceKit.apply(original,cat,jobs,(id,ch,which)=>which==null?sourceMap(id,ch):next.get(which).maps[ch])
}

const labels={auto:'可微调',review:'待确认',protected:'保护'}
function mode(v){
 modelMode=v
 for(let id of ['gridArea','navLib','libInfo'])$(id).hidden=v
 for(let id of ['model','navModel','matchInfo'])$(id).hidden=!v
 $('browse').classList.toggle('active',!v);$('models').classList.toggle('active',v)
 if(v)panel()
 else grid()
 mount()
}
$('browse').onclick=()=>mode(false);$('models').onclick=()=>mode(true)
$('load').onclick=$('open').onclick=()=>$('file').click()
// Build the demo in memory from Three primitives. Pack a GLB through the
// same local code path as user imports so matching and export stay testable.
function demoStage(){
 const gltf={asset:{version:'2.0'},scene:0,scenes:[{nodes:[]}],nodes:[],materials:[],meshes:[],accessors:[],bufferViews:[]}
 const chunks=[]
 let size=0
 function attr(a,positions=false){
  const array=a.array,data=new Uint8Array(array.buffer,array.byteOffset,array.byteLength)
  const bufferView=gltf.bufferViews.push({buffer:0,byteOffset:size,byteLength:data.length})-1
  const spec={bufferView,count:a.count,type:['','SCALAR','VEC2','VEC3','VEC4'][a.itemSize],
    componentType:array instanceof Float32Array?5126:array instanceof Uint32Array?5125:5123}
  if(positions){
   const box=new T.Box3().setFromBufferAttribute(a)
   spec.min=box.min.toArray();spec.max=box.max.toArray()
  }
  chunks.push({data,offset:size});size=(size+data.length+3)&~3
  return gltf.accessors.push(spec)-1
 }
 function add(name,g,translation,color,metallicFactor,roughnessFactor){
  const baseColorFactor=[...new T.Color(color).toArray(),1]
  const material=gltf.materials.push({name,pbrMetallicRoughness:{baseColorFactor,metallicFactor,roughnessFactor}})-1
  const {position,normal,uv}=g.attributes
  const attributes={POSITION:attr(position,true),NORMAL:attr(normal),TEXCOORD_0:attr(uv)}
  const mesh=gltf.meshes.push({name,primitives:[{attributes,indices:attr(g.index),material}]})-1
  gltf.scenes[0].nodes.push(gltf.nodes.push({name,translation,mesh})-1)
  g.dispose()
 }
 add('Walnut',new T.BoxGeometry(3.75,.26,1.32),[0,-.18,0],'#815038',0,.54)
 add('Brushed_Steel',new T.BoxGeometry(3.52,.1,1.18),[0,-.36,0],'#adb7bf',1,.42)
 const ball=()=>new T.SphereGeometry(.51,48,32)
 add('Brass',ball(),[-1.13,.46,0],'#c39959',1,.31)
 add('Vermilion_Lacquer',ball(),[0,.46,0],'#ab3927',0,.48)
 add('Glass',ball(),[1.13,.46,0],'#91b8c1',0,.19)
 const bin=new Uint8Array(size)
 for(const part of chunks)bin.set(part.data,part.offset)
 gltf.buffers=[{byteLength:size}]
 return SurfaceKit.pack(gltf,bin)
}
$('try').onclick=$('demo').onclick=()=>openModel(demoStage(),'材质展台.glb')
$('file').onchange=async e=>{let f=e.target.files[0];e.target.value='';if(f)openModel(new Uint8Array(await f.arrayBuffer()),f.name)}
document.ondragover=e=>e.preventDefault()
document.ondrop=async e=>{e.preventDefault();const f=e.dataTransfer.files[0];if(f)openModel(new Uint8Array(await f.arrayBuffer()),f.name)}
$('frame').onclick=resetCamera
function panel(){
 if(modelMode)swatches.reset()
 guideStatus();$('auto').hidden=!!artImage
 const host=$('matchInfo'),row=rows[slot],ready=!!original
 $('counts').textContent=' · '+rows.length
 $('status').textContent=ready?'已调整 '+edits.size+' / '+rows.length+' 个材质槽':'尚未导入'
 $('auto').disabled=!rows.some(r=>r.level==='auto'&&!edits.has(r.slot))
 $('auto').textContent='批量微调'+(ready?' ('+rows.filter(r=>r.level==='auto'&&!edits.has(r.slot)).length+')':'')
 $('export').disabled=$('compare').disabled=!edits.size
 $('frame').disabled=!modelCamera
 $('compare').classList.toggle('active',showOriginal);$('compare').textContent=showOriginal?'返回调整版':'查看原版'
 $('slots').innerHTML=rows.map(r=>'<button class="'+r.level+(r.slot===slot?' active':'')+'"><b title="'+esc(r.name)+'">'+esc(r.name)+'</b><small><span>'+labels[r.level]+'</span>'+(edits.has(r.slot)?' · 已调整':'')+'</small></button>').join('')
 ;[...$('slots').children].forEach((b,k)=>b.onclick=()=>{slot=k;panel()})
 if(!row){host.innerHTML='<div class="tagline">原画与模型</div><h2>从基材校准到细节</h2><p>导入模型和原画，选中材质槽后在原画上取中间色。对照纹理方向、尺度和光泽，再按 UV 遮罩叠加细节。</p><p>透明、发光和特殊着色材质会被保护。原文件始终保留。</p>';return}
 let prev=edits.get(slot)
 let top='<span class="pill '+row.level+'">'+labels[row.level]+'</span><h2 title="'+esc(row.name)+'">'+esc(row.name)+'</h2><p>'+esc(row.why.join(' · '))+'</p>'
 if(row.level==='protected'){host.innerHTML=top+'<p>此槽位保留原样。需要调整时，请在原始着色器中单独处理。</p>';return}
 host.innerHTML=top+(row.candidates.length?'<div class="tagline">候选基材 · 按原画核对</div><div id="suggest">'+row.candidates.map(c=>'<button data-choice="'+c.id+'" title="'+esc(c.why.join(' · '))+'"><img alt="">'+esc(lookup(c.id).name)+'</button>').join('')+'</div>':'')+
 '<div class="tagline">目标材质</div><select id="preset" aria-label="目标材质"><option value="">手动选择材质</option>'+cat.groups.map(g=>'<optgroup label="'+g+'">'+cat.items.filter(x=>x.group===g).map(x=>'<option value="'+x.id+'">'+esc(x.name)+'</option>').join('')+'</optgroup>').join('')+'</select>'+
 '<div class="tagline">应用方式</div><select id="method" aria-label="应用方式"><option value="tune">微调参数 · 保留配色与贴图</option><option value="tile" '+(row.canTile?'':'disabled')+'>替换整套贴图'+(row.canTile?'':' · 缺少 UV0 或法线')+'</option></select>'+
 '<div id="set"></div><p id="explain"></p><button class="primary wide" id="apply">应用到当前材质槽</button><button id="undo" class="wide" '+(prev?'':'disabled')+'>还原此槽位</button>'
 for(const b of host.querySelectorAll('[data-choice]'))swatches.watch(b.querySelector('img'),lookup(b.dataset.choice))
 $('preset').value=prev?.id||row.candidates[0]?.id||''
 if(artImage){
  $('method').innerHTML='<option value="art">按原画调校 · 叠加细节</option>'
  if(!row.canTile){$('apply').hidden=true;$('explain').textContent='缺少 UV0 或法线。先在原软件检查投影、坐标及着色器。'}
 }else $('method').value=prev?.mode==='art'?'tune':prev?.mode||'tune'
 function changed(){
 let x=lookup($('preset').value),tune=$('method').value==='tune'
 document.querySelectorAll('[data-choice]').forEach(b=>b.classList.toggle('active',x?.id===b.dataset.choice))
 $('set').innerHTML='';$('apply').disabled=!x
 if(!x){$('explain').textContent='没有充分线索时需要手选目标材质。';return}
 if(artImage){if(row.canTile)artControls(x,row,prev);else $('apply').disabled=true;return}
 if(tune){
 let keep=prev?.id===x.id?prev:null
 slider($('set'),'混合量','strength',keep?.strength??.65,1,()=>{})
 slider($('set'),row.mapped?'粗糙乘数':'粗糙度','rTarget',keep?.rough??x.rough,1,()=>{})
 if(!row.mapped)slider($('set'),'金属度','mTarget',keep?.metal??x.metal,1,()=>{})
 }
 const q=original.j.materials[slot].pbrMetallicRoughness||{}
 $('explain').textContent=(tune?'原始粗糙度 '+(q.roughnessFactor??1).toFixed(2)+'，金属度 '+(q.metallicFactor??1).toFixed(2)+'。'+(row.mapped?'已有贴图，仅调整粗糙乘数。':'按混合量靠近目标值。'):'覆盖底色、金属粗糙度和法线绑定，沿 UV0 平铺。保留已有 AO。参考幅宽 '+x.span+' mm。'+(row.hasTangents?'':'模型未带切线，需在目标端检查法线接缝。'))+(row.shared?' 会影响全部共享部件。':'')
 }
 $('method').onchange=$('preset').onchange=changed
 document.querySelectorAll('[data-choice]').forEach(b=>b.onclick=()=>{$('preset').value=b.dataset.choice;changed()})
 changed()
 $('apply').onclick=async()=>{
 let entry={slot,id:$('preset').value,mode:$('method').value}
 if(entry.mode==='art'){try{entry=await applyArt(entry,prev)}catch(e){toast(e.message);return}}
 if(entry.mode==='tune'){entry.strength=+$('strength').value;entry.rough=+$('rTarget').value;if($('mTarget'))entry.metal=+$('mTarget').value}
 let next=new Map(edits);next.set(slot,entry);update(next,false)
 }
 $('undo').onclick=()=>{let next=new Map(edits);next.delete(slot);update(next,false)}
}
let bytes,finalBytes,cache=new Map()
function sourceMap(id,ch){
 if(!cache.has(id)){
 const raw=tile(lookup(id),cat.size)
 if(cache.size>8)cache.delete(cache.keys().next().value)
 cache.set(id,Object.fromEntries(Object.keys(raw).map(k=>[k,png(raw[k])])))
 }
 return cache.get(id)[ch]
}
function discard(scene){
 if(!scene)return
 let unique=new Set();scene.traverse(o=>{if(o.geometry)unique.add(o.geometry);if(!o.material)return
 for(let m of [o.material].flat()){unique.add(m);for(let i in m)if(m[i]?.isTexture)unique.add(m[i])}})
 for(let x of unique)x.dispose()
}
async function show(data,reset,ticket){
 if(!renderer){$('empty').hidden=false;$('empty').textContent='当前环境缺少 WebGL 2，仍可匹配、调整并导出。';return}
 const mgr=new T.LoadingManager()
 mgr.setURLModifier(url=>{if(!/^(blob:|data:image\/)/i.test(url))throw Error('只支持内嵌资源');return url})
 const gltf=await new GLTFLoader(mgr).parseAsync(data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength),'')
 let root=gltf.scene
 if(ticket!==revision){discard(root);return}
 const bounds=new T.Box3().setFromObject(root)
 if(bounds.isEmpty()){discard(root);throw Error('默认场景没有可预览的几何体')}
 const center=bounds.getCenter(new T.Vector3()),radius=Math.max(.0001,bounds.getSize(new T.Vector3()).length()/2)
 let holder=new T.Group();holder.add(root);holder.position.copy(center).multiplyScalar(-1)
 root.traverse(o=>{if(o.isMesh&&o.material)o.userData.surfaceIndex=gltf.parser.associations.get(o.material)?.materials})
 discard(modelScene);modelScene=new T.Scene();modelScene.add(holder);modelScene.userData.depthBounds=new T.Box3().setFromObject(holder,true);light(modelScene)
 if(reset||!modelCamera){
 modelDist=radius*3.15
 modelCamera=new T.PerspectiveCamera(34,1,radius*.01,radius*8)
 if(modelMode)mount()
 }
 $('empty').hidden=true;render()
}
async function inspectMaps(src){
 const {j,bin}=src,profiles={},seen=new Map()
 const frame=document.createElement('canvas');frame.width=frame.height=64
 const ctx=frame.getContext('2d',{willReadFrequently:true});ctx.imageSmoothingEnabled=false
 for(let [slot,m]of (j.materials||[]).entries()){
 let pt=m.pbrMetallicRoughness?.baseColorTexture,idx=j.textures?.[pt?.index]?.source,img=j.images?.[idx]
 if(!img)continue
 try{
 if(seen.has(idx)){profiles[slot]=seen.get(idx);continue}
 const view=j.bufferViews?.[img.bufferView],start=view?.byteOffset||0
 let raw=view?bin.subarray(start,start+view.byteLength):decode(img.uri.split(',')[1])
 let bitmap=await createImageBitmap(new Blob([raw],{type:img.mimeType||'image/png'}))
 ctx.clearRect(0,0,64,64);ctx.drawImage(bitmap,0,0,64,64);bitmap.close()
 let data=ctx.getImageData(0,0,64,64).data,rgb=new Uint8Array(12288)
 for(let a=0,i=0;a<rgb.length;a+=3,i+=4){rgb[a]=data[i];rgb[a+1]=data[i+1];rgb[a+2]=data[i+2]}
 profiles[slot]=SurfaceKit.profile(rgb);seen.set(idx,profiles[slot])
 }catch{}
 }
 return profiles
}
async function openModel(data,label){
 const rev=++revision
 try{
 let src=SurfaceKit.parse(data),suggestions=SurfaceKit.analyze(src.j,cat,await inspectMaps(src))
 if(!suggestions.length)throw Error('没有可编辑的材质槽')
 await show(data,true,rev)
 if(rev!==revision)return
 original=src;nameGLB=label;rows=suggestions;slot=0;picks.clear();edits=new Map();bytes=finalBytes=data
 showOriginal=false;$('filename').textContent=label;mode(true)
 }catch(e){toast('无法打开。'+e.message)}
}
async function update(next,compare){
 const rev=++revision
 try{
 const data=next.size?(next===edits?finalBytes:stageEntries(next)):bytes
 await show(compare?bytes:data,false,rev)
 if(rev!==revision)return
 finalBytes=data;edits=next;showOriginal=compare;panel()
 }catch(e){toast('没有应用。'+e.message)}
}
$('compare').onclick=()=>update(edits,!showOriginal)
$('auto').onclick=()=>{
 const changes=new Map(edits)
 for(let r of rows)if(r.level==='auto'&&!changes.has(r.slot))changes.set(r.slot,{slot:r.slot,id:r.candidates[0].id,strength:.65})
 update(changes,false)
}
$('export').onclick=()=>save(nameGLB.replace(/\.glb$/i,'')+'-refined.glb',finalBytes,'model/gltf-binary')
let point
$('modelStage').onpointerdown=e=>{point=[e.clientX,e.clientY]}
$('modelStage').onpointerup=e=>{
 if(!point||!modelScene||Math.hypot(point[0]-e.clientX,point[1]-e.clientY)>4)return
 const b=$('modelStage').getBoundingClientRect(),ray=new T.Raycaster()
 ray.setFromCamera(new T.Vector2(2*(e.clientX-b.left)/b.width-1,1-2*(e.clientY-b.top)/b.height),modelCamera)
 const index=ray.intersectObject(modelScene,true).find(i=>i.object.userData.surfaceIndex!=null)?.object.userData.surfaceIndex
 if(rows[index]){slot=index;panel();$('slots').children[slot]?.scrollIntoView({block:'nearest'})}
}
groups();grid();choose(selected);mount()
if(!renderer)toast('未启用 WebGL 2，当前仅显示静态预览。贴图导出和材质匹配仍可用。')
