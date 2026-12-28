// Shared CPU compositor for an art-directed, UV-aligned finish.
// Input layers use RGBA bytes in image order. Material maps contain RGB bytes.
const ArtFit=(()=>{
 const clamp=x=>Math.max(0,Math.min(1,x)),mix=(a,b,x)=>a+(b-a)*x
 const linear=Array.from({length:256},(_,i)=>i<=10?i/3294.6:((i/255+.055)/1.055)**2.4)
 const encode=v=>Math.round(255*clamp(v<=.0031308?v*12.92:1.055*Math.pow(v,1/2.4)-.055))
 const hex=a=>'#'+a.map(x=>x.toString(16).padStart(2,'0')).join('')
 function sample(im,uv,r=2){
 if(!Array.isArray(uv)||uv.length!==2||!uv.every(x=>Number.isFinite(x)&&x>=0&&x<=1))throw Error('原画采样坐标须为 0 到 1 的 [x,y]')
 const x=Math.round(uv[0]*(im.width-1)),y=Math.round(uv[1]*(im.height-1)),rgb=[[],[],[]]
 for(let j=Math.max(y-r,0);j<Math.min(im.height,y+r+1);j++)for(let i=Math.max(x-r,0);i<Math.min(im.width,x+r+1);i++){
 let at=(j*im.width+i)*4
 if(im.data[at+3]<128)continue
 for(let c=0;c<3;c++)rgb[c].push(im.data[at+c])
 }
 if(!rgb[0].length)throw Error('采样区透明，请选取表面中间调')
 return hex(rgb.map(a=>a.sort((u,v)=>u-v)[a.length>>1]))
 }
 async function textures(src,slot,decode,from64){
 const {j,bin}=src,m=j.materials?.[slot],p=m?.pbrMetallicRoughness||{}
 if(!m)throw Error('无效的材质槽')
 const result={base:p.baseColorFactor||[1,1,1,1],rough:p.roughnessFactor??1,metal:p.metallicFactor??1,normal:m.normalTexture?.scale??1}
 for(let [key,ref] of [['colorMap',p.baseColorTexture],['ormMap',p.metallicRoughnessTexture],['normalMap',m.normalTexture]]){
 if(!ref)continue
 const t=j.textures?.[ref.index],im=j.images?.[t?.source],sam=j.samplers?.[t?.sampler]
 if((ref.texCoord||0)!==0||ref.extensions?.KHR_texture_transform||!im||Object.keys(t.extensions||{}).length||[sam?.wrapS,sam?.wrapT].some(w=>w!=null&&w!==10497))throw Error('纹理使用特殊采样、扩展或非 UV0。请在原软件中按原坐标分层。')
 const v=j.bufferViews?.[im.bufferView],start=v?.byteOffset||0
 const data=v?bin.subarray(start,start+v.byteLength):from64(im.uri.split(',')[1])
 result[key]=await decode(data)
 }
 return result
 }
 function number(x,fallback,limit=1){
 const n=x??fallback
 if(!Number.isFinite(n)||n<0||n>limit)throw Error('原画调校参数超出范围')
 return n
 }
 function compose(item,raw,src,plan,layers={}){
 const {mask,detail}=layers,{colorMap,ormMap,normalMap}=src,inputs=[colorMap,ormMap,normalMap,mask,detail].filter(Boolean)
 if(!/^#[0-9A-Fa-f]{6}$/.test(plan.target))throw Error('请先在原画中采集该区域的中间色')
 if((colorMap||ormMap||normalMap)&&!mask&&plan.wholeSurface!==true)throw Error('已有贴图，请提供 UV 遮罩，或核对后明确选择整槽处理')
 if(item.localized&&!mask)throw Error('局部风化需要 UV 遮罩')
 const width=Math.max(...inputs.map(a=>a.width),plan.size||0,512),height=Math.max(...inputs.map(a=>a.height),plan.size||0,512)
 if(!Number.isInteger(width)||!Number.isInteger(height)||width>4096||height>4096)throw Error('请在原软件处理大于 4K 的贴图')
 if(detail){let transparent=false;for(let i=3;i<detail.data.length;i+=4)if(detail.data[i]<255){transparent=true;break}if(!transparent)throw Error('细节层需要透明背景的 UV 图，勿直接使用原画')}
 const target=plan.target.slice(1).match(/../g).map(c=>linear[parseInt(c,16)])
 const strength=number(plan.tint,.48),texture=number(plan.texture,.18),light=number(plan.finish,.32),rough=number(plan.rough,item.rough)
 const relief=number(plan.normal,.14,2),scale=number(plan.repeat,1,32),rad=number(plan.rotation,0,360)*Math.PI/180,opacity=number(plan.detailOpacity,1)
 if(!scale)throw Error('纹理重复数必须大于零')
 const ca=Math.cos(rad),sa=Math.sin(rad),dim=Math.sqrt(raw.color.length/3)
 const color=new Uint8Array(width*height*3),orm=new Uint8Array(color.length),normal=new Uint8Array(color.length)
 const address=(im,x,y)=>4*(Math.floor(y*im.height)*im.width+Math.floor(x*im.width))
 const cover=(x,y)=>{if(!mask)return 1;let a=address(mask,x,y);return mask.data[a]*mask.data[a+3]/65025}
 const luma=(r,g,b)=>.2126*r+.7152*g+.0722*b
 let mean=0,count=0,ref=0
 // Normalize only the selected region. Flat pigment and relief are independent.
 for(let y=0;y<128;y++)for(let x=0;x<128;x++){
 const u=(x+.5)/128,v=(y+.5)/128,w=cover(u,v),i=colorMap?address(colorMap,u,v):0
 const [r,g,b]=src.base
 mean+=w*(colorMap?luma(r*linear[colorMap.data[i]],g*linear[colorMap.data[i+1]],b*linear[colorMap.data[i+2]]):luma(r,g,b));count+=w
 }
 if(count===0)throw Error('遮罩未选中足够像素')
 mean/=count
 for(let i=0;i<raw.color.length;i+=3)ref+=luma(raw.color[i],raw.color[i+1],raw.color[i+2])
 ref=Math.max(4,ref/(dim*dim))
 const wrap=u=>Math.floor((u-Math.floor(u))*dim)
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
 let u=(x+.5)/width,v=(y+.5)/height,z=(y*width+x)*3,w=cover(u,v)
 const ai=colorMap?address(colorMap,u,v):0,bi=ormMap?address(ormMap,u,v):0,ni=normalMap?address(normalMap,u,v):0
 const a=(u-.5)*scale,b=(v-.5)*scale,idx=(wrap(a*sa+b*ca+.5)*dim+wrap(a*ca-b*sa+.5))*3
 let grain=luma(raw.color[idx],raw.color[idx+1],raw.color[idx+2])/ref-1,stamp=detail?address(detail,u,v):0,alpha=detail?w*opacity*detail.data[stamp+3]/255:0
 const ratio=colorMap&&mean>.0003?Math.min(4,luma(...src.base.slice(0,3).map((q,k)=>q*linear[colorMap.data[ai+k]]))/mean):1
 for(let k=0;k<3;k++){
 const base=src.base[k]*(colorMap?linear[colorMap.data[ai+k]]:1)
 let painted=mix(base,target[k]*ratio,strength*w)*(1+grain*texture*w)
 if(alpha)painted=mix(painted,linear[detail.data[stamp+k]],alpha)
 color[z+k]=encode(painted)
 }
 const r=src.rough*(ormMap?ormMap.data[bi+1]/255:1),mt=src.metal*(ormMap?ormMap.data[bi+2]/255:1)
 orm[z]=ormMap?ormMap.data[bi]:255
 orm[z+1]=Math.round(255*clamp(mix(r,rough,light*w)+(raw.orm[idx+1]/255-item.rough)*texture*w))
 orm[z+2]=Math.round(255*clamp(plan.metal==null?mt:mix(mt,number(plan.metal,0),light*w)))
 let nx=normalMap?(normalMap.data[ni]/127.5-1)*src.normal:0,ny=normalMap?(normalMap.data[ni+1]/127.5-1)*src.normal:0,nz=normalMap?normalMap.data[ni+2]/127.5-1:1
 const tx=(raw.normal[idx]-127.5)/Math.max(1,raw.normal[idx+2]-127.5),ty=(raw.normal[idx+1]-127.5)/Math.max(1,raw.normal[idx+2]-127.5)
 nx+=w*relief*nz*(tx*ca-ty*sa);ny+=w*relief*nz*(tx*sa+ty*ca)
 let length=Math.hypot(nx,ny,nz)||1
 normal[z]=Math.round(127.5*(1+nx/length));normal[z+1]=Math.round(127.5*(1+ny/length));normal[z+2]=Math.round(127.5*(1+nz/length))
 if(w===0&&normalMap&&src.normal===1){normal[z]=normalMap.data[ni];normal[z+1]=normalMap.data[ni+1];normal[z+2]=normalMap.data[ni+2]}
 }
 return {color,orm,normal,width,height}
 }
 return {sample,textures,compose}
})()
if(typeof module!=='undefined')module.exports=ArtFit
