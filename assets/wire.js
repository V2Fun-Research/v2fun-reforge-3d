// Offline layer shared by the three model viewers. Never mutate GLB attributes.
// The edge mask is ordered like Blender's loop triangles (bit i opposite corner i).
const wire=(()=>{
 const sourceData=/*WIRE_DATA*/
 const button=$('wireToggle'),tools=$('wireTools'),width=$('wireWidth')
 const views=[],fmt=n=>n.toLocaleString('zh-CN')
 let active=false,source=true,paint=false,refresh
 const uniforms={edgeSource:{value:true},edgePaint:{value:false},edgeStroke:{value:1}}
 const patch=shader=>{
   Object.assign(shader.uniforms,uniforms)
   shader.vertexShader='attribute float boundaryBits;\nvarying vec3 edgeBary;\nflat varying float edgeFlags;\n'+
     shader.vertexShader.replace('#include <project_vertex>',`
       #include <project_vertex>
       int edgeCorner=gl_VertexID%3;
       edgeBary=edgeCorner==0 ? vec3(1,0,0) : (edgeCorner==1 ? vec3(0,1,0) : vec3(0,0,1));
       edgeFlags=boundaryBits;
     `)
   shader.fragmentShader=`
     uniform bool edgeSource;
     uniform bool edgePaint;
     uniform float edgeStroke;
     varying vec3 edgeBary;
     flat varying float edgeFlags;
   `+shader.fragmentShader.replace('#include <colorspace_fragment>',`
     #include <colorspace_fragment>
     vec3 dxEdge=dFdx(edgeBary),dyEdge=dFdy(edgeBary);
     vec3 altEdge=inversesqrt(max(dxEdge*dxEdge+dyEdge*dyEdge,vec3(1e-14)));
     vec3 enabledEdge=edgeSource ? mod(floor(edgeFlags/vec3(1.,2.,4.)),2.) : vec3(1.);
     vec3 freqEdge=mix(vec3(.21),vec3(1.),smoothstep(vec3(.55),vec3(3.4),altEdge/edgeStroke));
     vec3 inkEdge=enabledEdge*freqEdge*(1.-smoothstep(vec3(.5*edgeStroke-.56),vec3(.5*edgeStroke+.56),edgeBary*altEdge));
     float alphaEdge=max(inkEdge.x,max(inkEdge.y,inkEdge.z));
     gl_FragColor.rgb=mix(gl_FragColor.rgb,edgePaint ? vec3(.47,1.,.90) : vec3(.035,.083,.105),alphaEdge*.94);
   `)
 }
 async function bind(index,gltf,pane){
   const info=sourceData[index],meshes=[],keys=new Set()
   let bytes,ok=!!info,vertices=0,triangles=0
   if(info?.size){
     const raw=Uint8Array.fromBase64?Uint8Array.fromBase64(info.mask):Uint8Array.from(atob(info.mask),c=>c.charCodeAt(0))
     const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))
     bytes=new Uint8Array(await new Response(stream).arrayBuffer())
     if(bytes.length!==info.size)throw Error('布线数据不完整')
   }
   const unique=new Set()
   gltf.scene.traverse(obj=>{
     if(!obj.isMesh)return
     const geometry=obj.geometry,ref=gltf.parser.associations.get(obj)
     const count=geometry.index?.count??geometry.attributes.position.count
     const key=ref?.meshes+':'+ref?.primitives,range=info?.ranges[key]
     if(ref?.meshes==null||ref?.primitives==null||count%3||range&&range[1]!==count/3)ok=false
     keys.add(key)
     if(!unique.has(geometry)){
       unique.add(geometry)
       vertices+=geometry.attributes.position.count
       triangles+=count/3
     }
     meshes.push({obj,geometry,count,range})
   })
   if(info&&Object.keys(info.ranges).some(k=>!keys.has(k)))ok=false
   const tag=document.createElement('div')
   tag.className='wireStats';tag.hidden=true;pane.append(tag)
   const v={info:ok?info:null,tag,meshes,vertices,triangles,bytes}
   views.push(v)
   return v
 }
 function release(v){
   for(const m of v.meshes){
     m.obj.geometry=m.geometry
     if(m.expanded){m.expanded.dispose();m.expanded=null}
   }
   for(const mat of v.materials?.values()||[])mat.dispose()
   v.materials=null
   v.tag.hidden=true
 }
 function render(v){
   // The caller first restores the requested channel's material on each mesh.
   if(!active){if(v.materials)release(v);return}
   const {tag,info,meshes,bytes,vertices,triangles}=v
   const useSource=source&&!!info
   if(v.materials&&v.paint!==paint){
     for(const mat of v.materials.values())mat.dispose()
     v.materials=null
   }
   v.paint=paint
   v.materials??=new Map()
   for(const m of meshes){
     if(!m.expanded){
       // Keep deformation, UVs, vertex colours and tangents for the material pass.
       const geom=m.geometry.index?m.geometry.toNonIndexed():m.geometry.clone()
       const bits=new Uint8Array(m.count)
       if(info&&m.range){
         const [start,n]=m.range
         for(let i=0,j=0;i<n;i++,j+=3)bits[j]=bits[j+1]=bits[j+2]=bytes[start+i]
       }else bits.fill(7)
       geom.setAttribute('boundaryBits',new T.BufferAttribute(bits,1))
       m.expanded=geom
     }
     m.obj.geometry=m.expanded
     const base=m.obj.material
     if(!v.materials.has(base)){
       const mat=paint?base.clone():new T.MeshStandardMaterial({side:base.side,color:0xbab8ad,roughness:.75})
       mat.onBeforeCompile=patch
       mat.customProgramCacheKey=()=>'gallery-wire-v1'
       v.materials.set(base,mat)
     }
     const mat=v.materials.get(base)
     if(paint&&mat.normalMap!==base.normalMap){mat.normalMap=base.normalMap;mat.needsUpdate=true}
     m.obj.material=mat
   }
   uniforms.edgeSource.value=source
   uniforms.edgePaint.value=paint
   uniforms.edgeStroke.value=Number(width.value)*renderer.getPixelRatio()
   tag.dataset.origin=useSource?'source':'glb'
   tag.hidden=false
   const count=useSource?info.tri+info.quad+info.ngon:triangles
   const fields=useSource?
     [info.evaluated?'Blender 求值':'Blender','顶点 '+fmt(info.vertices),'面 '+fmt(count),'四边面 '+fmt(info.quad)]:
     [info?'GLB':'仅 GLB','顶点 '+fmt(vertices),'三角面 '+fmt(triangles),'网格 '+fmt(meshes.length)]
   tag.replaceChildren(...fields.map((s,i)=>{
     const el=document.createElement(i?'span':'b');el.textContent=s;return el
   }))
   tag.title=fields.join('，')+(useSource?'，边 '+fmt(info.edges)+'，三角面 '+fmt(info.tri)+'，多边面 '+fmt(info.ngon)+'。共享网格只计一次。':'。顶点包含 UV 和法线拆分。')
   tag.setAttribute('aria-label',tag.title)
 }
 function set(value){
   active=value
   button.setAttribute('aria-pressed',active)
   tools.hidden=!active;$('wireHint').hidden=active
   for(const b of tools.querySelectorAll('button')){
     b.setAttribute('aria-pressed',b.dataset.edge?(b.dataset.edge==='source')===source:(b.dataset.base==='pbr')===paint)
   }
   $('channel').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',!active&&mode===[...$('channel').children].indexOf(b)))
   if(!active)for(const v of views)if(v.materials)release(v)
   refresh()
 }
 function mount(redraw){
   refresh=redraw
   button.disabled=false;button.onclick=()=>set(!active)
   $('channel').addEventListener('click',e=>{if(active&&e.target.closest('button'))set(false)},true)
   for(const b of tools.querySelectorAll('button'))b.onclick=()=>{
     if(b.dataset.edge)source=b.dataset.edge==='source'
     else paint=b.dataset.base==='pbr'
     set(true)
   }
   width.oninput=()=>{
     $('wireRead').textContent=Number(width.value).toFixed(1)+' px'
     uniforms.edgeStroke.value=Number(width.value)*renderer.getPixelRatio()
     dirty=true
   }
   window.addEventListener('keydown',e=>{
     if(e.repeat||e.altKey||e.ctrlKey||e.metaKey||e.target.isContentEditable||e.target.matches?.('textarea,select,input:not([type=range]):not([type=checkbox])'))return
     if(e.key.toLowerCase()==='w'){e.preventDefault();button.click()}
   })
   if(new URLSearchParams(location.search).get('view')==='wire')set(true)
 }
 return {bind,render,mount,views,get active(){return active},get paint(){return paint}}
})()
