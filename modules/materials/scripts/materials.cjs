// Shared by the local viewer and the Node CLI. No remote lookups.
const SurfaceKit=(()=>{
 const enc=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true}),align=n=>Math.ceil(n/4)*4
 const normalize=x=>String(x||'').normalize('NFKC').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/([a-zA-Z])(\d+)/g,'$1 $2').toLowerCase().replace(/[^a-z0-9\u3400-\u9fff]+/g,' ').trim()
 const aliasCache=new Map()
 function keyOf(key){if(!aliasCache.has(key))aliasCache.set(key,normalize(key));return aliasCache.get(key)}
 function test(s,key){let k=keyOf(key);return k&&(/[\u3400-\u9fff]/.test(k)?s.includes(k):(' '+s+' ').includes(' '+k+' '))}
 function parse(data){
 const arr=data instanceof Uint8Array?data:new Uint8Array(data),v=new DataView(arr.buffer,arr.byteOffset,arr.byteLength),get=i=>v.getUint32(i,true)
 if(arr.length<20||get(0)!==0x46546c67||get(4)!==2||get(8)!==arr.length||get(16)!==0x4e4f534a||get(12)%4)throw Error('需要有效的 GLB 2.0 文件')
 let end=20+get(12),j=JSON.parse(dec.decode(arr.subarray(20,end))),bin=new Uint8Array()
 if(end<arr.length){
 if(end+8>arr.length||get(end+4)!==0x004e4942||end+8+get(end)!==arr.length||get(end)%4)throw Error('不支持额外二进制块或不完整的 GLB')
 bin=arr.subarray(end+8)
 }
 if(j.asset?.version!=='2.0'||(j.buffers?.length||0)>1||j.buffers?.some(b=>b.uri!=null)||j.images?.some(b=>b.uri!=null&&!/^data:image\/(png|jpeg|webp);base64,/i.test(b.uri)))throw Error('请使用图像和几何数据内嵌的单文件 GLB 2.0')
 let size=j.buffers?.[0]?.byteLength||0
 if(bin.length<size||bin.length-size>3)throw Error('二进制块长度不一致')
 return {j,bin}
 }
 function pack(j,bin=new Uint8Array()){
 const js=enc.encode(JSON.stringify(j)),end=20+align(js.length),data=new Uint8Array(end+(bin.length?8+align(bin.length):0))
 const v=new DataView(data.buffer),set=(x,y)=>v.setUint32(x,y,true)
 set(0,0x46546c67);set(4,2);set(8,data.length);set(12,end-20);set(16,0x4e4f534a)
 data.fill(32,20,end);data.set(js,20)
 if(bin.length){set(end,align(bin.length));set(end+4,0x004e4942);data.set(bin,end+8)}
 return data
 }
 const srgb=v=>Math.round(255*(v<=.0031308?12.92*v:1.055*v**(1/2.4)-.055))
 const color=x=>x.slice(1).match(/../g).map(k=>parseInt(k,16))
 // Compare a 64 by 64 RGB sample, using average color, luma contrast and local directional variation.
 function profile(rgb){
 if(rgb.length!==64*64*3)throw Error('贴图样本尺寸无效')
 let sums=[0,0,0],y=new Float32Array(4096),mean=0,variance=0,dx=0,dy=0,spread=0
 for(let i=0;i<4096;i++){
 for(let h=0;h<3;h++)sums[h]+=rgb[i*3+h]/4096
 y[i]=.2126*rgb[i*3]+.7152*rgb[i*3+1]+.0722*rgb[i*3+2];mean+=y[i]/4096
 }
 for(let i=0;i<4096;i++){
 variance+=(y[i]-mean)**2/4096
 let a=i%64,b=i>>6
 if(a>0)dx+=Math.abs(y[i]-y[i-1])/4032
 if(b>0)dy+=Math.abs(y[i]-y[i-64])/4032
 if(a>3&&b>3)spread+=Math.abs(y[i]-y[i-260])/3600
 }
 return [...sums,Math.sqrt(variance),dx,dy,spread].map(x=>+x.toFixed(3))
 }
 function similarity(x,y){
 const dColor=Math.hypot(x[0]-y[0],x[1]-y[1],x[2]-y[2])
 const dFeature=Math.hypot(...x.slice(3).map((v,k)=>Math.log((v+1.8)/(y[3+k]+1.8))))
 return Math.exp(-dColor/109-.64*dFeature)
 }
 function analyze(j,cat,profiles={}){
 const usage=(j.materials||[]).map(()=>[]),meshUsers=(j.meshes||[]).map(()=>[])
 for(let [i,n] of (j.nodes||[]).entries())if(n.mesh!=null)meshUsers[n.mesh]?.push(n.name||'Node '+i)
 for(let [i,m] of (j.meshes||[]).entries())for(let p of m.primitives||[])if(p.material!=null){
 let names=meshUsers[i].length?meshUsers[i]:[m.name||'Mesh '+i]
 usage[p.material]?.push({names,mesh:m.name||'',uv:p.attributes?.TEXCOORD_0!=null,normal:p.attributes?.NORMAL!=null,tangent:p.attributes?.TANGENT!=null,vc:p.attributes?.COLOR_0!=null,mode:p.mode??4})
 }
 const pointers=(j.animations||[]).flatMap(a=>a.channels||[]).map(c=>c.target?.extensions?.KHR_animation_pointer?.pointer||'')
 return (j.materials||[]).map((m,i)=>{
 const p=m.pbrMetallicRoughness||{},arr=usage[i],users=[...new Set(arr.flatMap(a=>a.names))],shared=arr.length>1||arr.some(a=>a.names.length>1)
 const textures=[p.baseColorTexture,p.metallicRoughnessTexture,m.normalTexture,m.occlusionTexture].filter(Boolean).map(t=>j.textures?.[t.index]||{})
 const images=textures.map(t=>[t.name,j.images?.[t.source]?.name].filter(Boolean).join(' ')).join(' ')
 let name=m.name||'未命名 '+(i+1),s=normalize(name),side=normalize(images+' '+arr.map(x=>x.mesh).join(' ')+' '+users.join(' ')),all=s+' '+side
 const tint=p.baseColorFactor?.slice(0,3).map(srgb),ref=tint&&!p.baseColorTexture&&!tint.every(x=>x===255)?tint:null
 const rough=p.roughnessFactor,metal=p.metallicFactor,mapped=!!p.metallicRoughnessTexture,why=[],deny=[],canTile=arr.length>0&&arr.every(x=>x.uv&&x.normal&&x.mode===4)
 let special=cat.protect.find(k=>test(all,k))
 if(special)deny.push('保护词「'+special+'」')
 if(m.alphaMode&&m.alphaMode!=='OPAQUE'||p.baseColorFactor?.[3]<1)deny.push('存在透明或裁切')
 if(m.emissiveTexture||m.emissiveFactor?.some(x=>x>0))deny.push('发光材质')
 if(Object.keys(m.extensions||{}).length||Object.keys(p.extensions||{}).length||pointers.some(a=>a.startsWith('/materials/'+i+'/')))deny.push('扩展着色或动画材质')
 if(!arr.length)deny.push('无直接使用者')
 if(shared)why.push('共享材质，调整影响全部引用')
 if(mapped)why.push('已有金属粗糙度贴图，参数仅作乘数')
 if(arr.some(x=>x.vc))why.push('还有顶点颜色参与混合')
 if(j.extensionsUsed?.includes('KHR_materials_variants')||j.extensionsUsed?.includes('EXT_mesh_gpu_instancing'))why.push('含材质变体或实例，核对作用范围')
 const pixels=profiles[i]
 if(pixels&&pixels[3]>49)why.push('底色明暗跨度大，需检查是否为混合图集')
 let hits=cat.items.map(x=>{
 const match=x.strong.filter(k=>test(s,k)).sort((a,b)=>b.length-a.length)[0]
 const extra=x.strong.find(k=>test(side,k)),weak=x.weak.find(k=>test(all,k))
 const why=[],okMetal=!mapped&&metal!=null&&Math.abs(x.metal-metal)<.2,conflict=!mapped&&metal!=null&&Math.abs(x.metal-metal)>.5
 let rank=0
 if(match){rank+=60+Math.min(30,match.length)+(keyOf(match)===s?37:0);why.push('材质名含「'+match+'」')}
 if(extra){rank+=match?9:32;why.push('物件或图名含「'+extra+'」')}
 if(weak&&!match&&!extra){rank+=14;why.push('类别词「'+weak+'」')}
 if(okMetal){rank+=9;why.push(x.metal?'金属度吻合':'非金属特征吻合')}
 if(conflict){rank-=12;why.push('金属度冲突')}
 if(!mapped&&rough!=null){const diff=Math.abs(rough-x.rough);rank+=8*Math.max(0,1-2.6*diff);if(diff<.14)why.push('光泽接近')}
 if(ref){const dist=Math.hypot(...color(x.color).map((v,k)=>v-ref[k]));rank+=13*Math.max(0,1-dist/205);if(dist<68)why.push('底色接近')}
 if(pixels&&x.profile){const close=similarity(x.profile,pixels);rank+=32*close;if(close>.70)why.push('贴图颜色与纹理特征接近');else if(close>.37)why.push('贴图统计特征相似')}
 return {id:x.id,rank:Math.round(rank),match,extra,weak,okMetal,conflict,why}
 }).sort((a,b)=>b.rank-a.rank)
 let t=hits[0],ambiguous=hits.slice(1).some(h=>(h.match&&!normalize(t.match).includes(normalize(h.match)))||(h.extra&&!normalize(t.match).includes(normalize(h.extra))))
 if(!t.match)why.push('缺少明确的材质名称')
 if(cat.items.find(x=>x.id===t.id)?.localized)why.push('局部风化须对照原画定位')
 if(!t.match&&pixels)why.push('参考整张底色图，未分割图集')
 if(ambiguous)why.push('多个材质线索冲突')
 if(!t.okMetal&&!mapped)why.push(t.conflict?'金属度与候选冲突':'金属度证据不足')
 if(!mapped&&rough!=null&&Math.abs(rough-cat.items.find(x=>x.id===t.id).rough)>.53)why.push('光泽差异较大')
 const level=deny.length?'protected':why.length?'review':'auto'
 if(!pixels&&!t.match&&!t.extra&&!t.weak&&!ref&&metal==null&&rough==null)hits=[]
 return {slot:i,name,users,shared,level,canTile,mapped,hasTangents:arr.every(x=>x.tangent),why:deny.length?deny:[...why,...(hits[0]?.why||[])],candidates:deny.length?[]:hits.slice(0,3).map(({id,why})=>({id,why}))}
 })
 }
 function auto(j,cat){return analyze(j,cat).filter(x=>x.level==='auto').map(x=>({slot:x.slot,id:x.candidates[0].id,strength:.65}))}
 function unit(x){if(!Number.isFinite(x)||x<0||x>1)throw Error('参数须在 0 到 1 之间');return x}
 function apply(src,cat,changes,read){
 if(!Array.isArray(changes)||!changes.length)throw Error('没有可执行的调整')
 const j=structuredClone(src.j),list=analyze(j,cat),seen=new Set(),paths=new Map(),chunks=[src.bin]
 let length=src.bin.length
 function image(id,ch,artSlot){
 const key=(artSlot==null?'':'Art-'+artSlot+'-')+id+'-'+ch
 if(paths.has(key))return paths.get(key)
 const a=read(id,ch,artSlot)
 if(!a||a[0]!==137||a[1]!==80||a[2]!==78||a[3]!==71)throw Error(key+' 需要 PNG')
 const bufferView=(j.bufferViews??=[]).push({buffer:0,byteOffset:length,byteLength:a.length})-1
 const source=(j.images??=[]).push({name:key,bufferView,mimeType:'image/png'})-1
 const index=(j.textures??=[]).push({source})-1
 paths.set(key,index);chunks.push(a);length+=align(a.length);return index
 }
 for(const edit of changes){
 const {slot,id,mode='tune',strength=.65,rough,metal}=edit,x=cat.items.find(t=>t.id===id),row=list[slot]
 if(Object.keys(edit).some(k=>!['slot','id','mode','strength','rough','metal'].includes(k)))throw Error('存在未知参数')
 if(!Number.isInteger(slot)||!row||!x||seen.has(slot)||!['tune','tile','art'].includes(mode))throw Error('材质槽、操作或预设无效，或槽位重复')
 if(row.level==='protected')throw Error(row.name+' 属于保护材质')
 seen.add(slot)
 const m=j.materials[slot],p=m.pbrMetallicRoughness??={}
 if(mode==='tune'){
 unit(strength)
 const lerp=(start,end)=>Number((start+(unit(end)-start)*strength).toFixed(6))
 p.roughnessFactor=lerp(p.roughnessFactor??1,rough??x.rough)
 if(metal!=null||!row.mapped)p.metallicFactor=lerp(p.metallicFactor??1,metal??x.metal)
 }else{
 if(!row.canTile)throw Error(row.name+' 需要三角面、法线及 UV0')
 if('rough'in edit||'metal'in edit||'strength'in edit)throw Error('换贴图模式仅接受 slot、id 和 mode')
 const artSlot=mode==='art'?slot:undefined
 p.baseColorFactor=[1,1,1,1];p.baseColorTexture={index:image(id,'color',artSlot)}
 p.metallicRoughnessTexture={index:image(id,'orm',artSlot)};p.metallicFactor=p.roughnessFactor=1
 m.normalTexture={index:image(id,'normal',artSlot)}
 }
 }
 let data=src.bin
 if(chunks.length>1){
 data=new Uint8Array(length);let pos=0
 for(let a of chunks){data.set(a,pos);pos+=align(a.length)}
 if(!j.buffers)j.buffers=[{byteLength:length}];else j.buffers[0].byteLength=length
 }
 return pack(j,data)
 }
 return {analyze,parse,pack,apply,auto,profile}
})()
if(typeof module!=='undefined')module.exports=SurfaceKit
