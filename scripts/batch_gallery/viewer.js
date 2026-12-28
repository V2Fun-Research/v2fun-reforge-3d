gallery=(()=>{
  let T,OrbitControls,GLTFLoader,renderer,env,ready,pending=Promise.resolve(),revision=0
  let views=[],focus=null,linked=true,spinning=false,selectedChannel='pbr',request=0,previous=0,loading=null
  let wireBase='clay',edgeMode='source'
  let ambientOnly=false,mapAO=true
  const importedAO=new WeakMap()
  function ambientTools(){
    const active=displayMode!=='wire'&&selectedChannel==='pbr'
    $('ambientTools').hidden=!active
    $('ambientOnly').setAttribute('aria-pressed',String(ambientOnly))
    $('mapAo').setAttribute('aria-pressed',String(mapAO))
    $('mapAo').textContent=mapAO?'贴图 AO 开':'贴图 AO 关'
    $('light').disabled=active?ambientOnly:displayMode!=='wire'&&selectedChannel!=='clay'
  }
  function updateLighting(){
    ambientTools()
    for(const v of views)applyMode(v)
    invalidate()
  }
  const primitiveKeys=new WeakMap()
  const canvas=$('canvas'),V=(...args)=>new T.Vector3(...args)
  const cameraDefaults={eye:[0,0,4.25],target:[0,0,0],fov:36}
  __STUDIO__
  __TEXINFO__
  window.textureInspection=(index=views.length-1,height)=>{
    const v=views[index]
    if(!v)throw Error('Choose a loaded model')
    return textureInspectionRecord(renderer,v.camera,v.control.target,v.pivot,v.panel.view,v.panel.data.sha256,height)
  }
  async function prepare(){
    const [three,orbit,loader]=await Promise.all([import('three'),import('orbit'),import('load')])
    T=three;OrbitControls=orbit.OrbitControls;GLTFLoader=loader.GLTFLoader
    renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:'high-performance'})
    renderer.autoClear=false;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=.88
    env=softboxes()
    canvas.addEventListener('webglcontextlost',()=>{
      spinning=false;canvas.hidden=true
      for(const v of views)v.panel.failure('图形内存不足，请刷新页面')
    })
  }
  // A fresh same-origin iframe owns each script's parsed source, including all
  // base64 literals. Removing the iframe drops that realm after decompression.
  async function unpack(file,signal){
    const frame=make('iframe'),parts=[]
    frame.hidden=true;document.body.append(frame)
    let cancel
    try{
      await new Promise((resolve,reject)=>{
        cancel=()=>reject(signal.reason)
        signal.addEventListener('abort',cancel,{once:true})
        const doc=frame.contentDocument,script=doc.createElement('script')
        frame.contentWindow.addChunk=raw=>{
          if(signal.aborted)return
          if(Uint8Array.fromBase64)parts.push(Uint8Array.fromBase64(raw))
          else{
            const s=atob(raw),out=new Uint8Array(s.length)
            for(let j=0;j<s.length;j++)out[j]=s.charCodeAt(j)
            parts.push(out)
          }
        }
        script.onload=resolve;script.onerror=()=>reject(Error('Missing sidecar'))
        script.src=new URL(file.script,document.baseURI).href;doc.body.append(script)
      })
    }finally{
      signal.removeEventListener('abort',cancel)
      frame.remove()
    }
    signal.throwIfAborted()
    const bytes=new Uint8Array(file.size)
    const reader=new ReadableStream({
      pull(c){if(parts.length)c.enqueue(parts.shift());else c.close()}
    }).pipeThrough(new DecompressionStream('gzip'),{signal}).getReader()
    let offset=0
    for(;;){
      const {value,done}=await reader.read()
      if(done)break
      bytes.set(value,offset);offset+=value.byteLength
    }
    if(offset!==bytes.length)throw Error('Invalid GLB size')
    if(file.sha256&&globalThis.crypto?.subtle){
      const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
      if(Array.from(hash,n=>n.toString(16).padStart(2,'0')).join('')!==file.sha256)throw Error('GLB hash mismatch')
    }
    return bytes.buffer
  }
  async function parse(data){
    const manager=new T.LoadingManager()
    manager.setURLModifier(url=>{
      if(!/^(blob:|data:)/i.test(url))throw Error('External resources disabled')
      return url
    })
    let failed=false
    manager.onError=()=>{failed=true}
    const loader=new GLTFLoader(manager)
    // Directly decode in-memory image views. Three's default path creates a
    // blob URL and fetch per image, unreliable in a long offline session.
    // Leave sampler, texture transform and color space assignment to Three.
    let decodeError
    if(typeof createImageBitmap==='function')loader.register(parser=>{
      const fallback=parser.loadImageSource.bind(parser)
      const lanes=Array.from({length:3},()=>Promise.resolve())
      let next=0
      parser.loadImageSource=(index,decoder)=>{
        const spec=parser.json.images[index]
        if(spec.bufferView===undefined||!/^image\/(png|jpeg|webp)$/i.test(spec.mimeType))return fallback(index,decoder)
        const cached=parser.sourceCache[index]
        if(cached)return cached.then(tex=>tex.clone())
        const n=next++%lanes.length
        const task=lanes[n].then(async()=>{
          const view=await parser.getDependency('bufferView',spec.bufferView)
          const image=await createImageBitmap(new Blob([view],{type:spec.mimeType}),
            {imageOrientation:'none',premultiplyAlpha:'none',colorSpaceConversion:'none'})
          const tex=new T.Texture(image)
          tex.flipY=false
          tex.needsUpdate=true
          tex.userData={...(spec.extras||{}),mimeType:spec.mimeType}
          return tex
        })
        // loadTextureImage turns a rejected source into null, so also check
        // here to prevent ever displaying a wrongly untextured model.
        lanes[n]=task.then(()=>{},err=>{decodeError=err})
        parser.sourceCache[index]=task
        return task
      }
      return {name:'OfflineImageDecoder'}
    })
    const {scene,parser}=await loader.parseAsync(data,'')
    if(decodeError){release(scene);throw decodeError}
    if(failed){release(scene);throw Error('Texture error')}
    scene.traverse(obj=>{
      if(!obj.isMesh)return
      const ref=parser.associations.get(obj)
      if(ref?.meshes!=null&&ref.primitives!=null)primitiveKeys.set(obj,ref.meshes+':'+ref.primitives)
    })
    return scene
  }
  async function readEdges(data){
    if(!data?.size)return null
    const raw=Uint8Array.fromBase64?Uint8Array.fromBase64(data.mask):Uint8Array.from(atob(data.mask),c=>c.charCodeAt(0))
    const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))
    const bits=new Uint8Array(await new Response(stream).arrayBuffer())
    if(bits.length!==data.size)throw Error('Invalid source edge count')
    return bits
  }
  // Re-read a transiently unavailable local file once, before touching the viewport.
  // The short delay also lets the browser release decoded images from the last item.
  async function readPanel(panel,signal){
    for(let attempt=0;attempt<2;attempt++){
      signal.throwIfAborted()
      try{
        const bytes=await unpack(panel.data,signal)
        signal.throwIfAborted()
        return await parse(bytes)
      }catch(error){
        if(signal.aborted||attempt)throw error
        panel.tag.textContent='正在重新读取'
        await new Promise(resolve=>setTimeout(resolve,550))
      }
    }
  }
  function release(scene,variants=new Set()){
    const textures=new Set(),geoms=new Set(),bitmaps=new Set(),skeletons=new Set()
    scene.traverse(o=>{
      if(o.isInstancedMesh)o.dispose()
      if(o.geometry)geoms.add(o.geometry)
      if(o.skeleton)skeletons.add(o.skeleton)
      if(o.material)for(const m of [].concat(o.material))variants.add(m)
    })
    for(const material of variants){
      for(const tex of Object.values(material))if(tex?.isTexture&&tex!==env)textures.add(tex)
      material.dispose()
    }
    for(const texture of textures){
      if(texture.image?.close)bitmaps.add(texture.image)
      texture.dispose()
    }
    for(const b of bitmaps)b.close()
    for(const g of geoms)g.dispose()
    for(const s of skeletons)s.dispose()
    scene.clear()
  }
  function dispose(view){
    view.clearRough?.()
    view.control.dispose()
    view.panel.view.ondblclick=null
    const mats=new Set()
    for(const map of view.materials.values())for(const m of Object.values(map))mats.add(m)
    release(view.scene,mats)
    view.pivot.clear()
    view.meshes.length=0
    view.materials.clear()
  }
  function clear(){
    revision++
    loading?.abort()
    loading=null
    setSpin(false)
    canvas.hidden=true
    if(request)cancelAnimationFrame(request)
    request=0;previous=0
    for(const view of views)dispose(view)
    views=[];focus=null
    if(renderer){
      renderer.renderLists.dispose()
      renderer.setScissorTest(false);renderer.clear()
    }
    $('zoom').textContent='100%'
  }
  function build(model,panel,item,edgeBits){
    // A supplied matrix maps glTF Y-up coordinates to the shared comparison space.
    // Explicit cameras always operate in that space. Default framing normalizes
    // each uncalibrated model uniformly without changing its aspect or orientation.
    const pivot=new T.Group(),scene=new T.Scene()
    model.traverse(o=>{if(o.isLight)o.visible=false})
    pivot.add(model)
    if(panel.data.transform){
      pivot.matrix.fromArray(panel.data.transform);pivot.matrixAutoUpdate=false
    }else if(!item.camera){
      const box=new T.Box3().setFromObject(pivot,true),size=box.getSize(V())
      const k=2/Math.max(size.x,size.y,size.z)
      if(!Number.isFinite(k)||k<=0)throw Error('Invalid bounds')
      pivot.position.copy(box.getCenter(V())).multiplyScalar(-k);pivot.scale.setScalar(k)
    }
    scene.add(pivot)
    const bounds=new T.Box3().setFromObject(pivot,true)
    if(bounds.isEmpty()||!Number.isFinite(bounds.getSize(V()).length()))throw Error('Invalid geometry')
    scene.environment=env;scene.environmentIntensity=.55
    const key=new T.DirectionalLight(0xfff1de,2.05),rim=new T.DirectionalLight(0xd4e4ff,1.13)
    rim.position.set(1.55,1.6,-2.2);scene.add(key,rim)
    const settings=item.camera||cameraDefaults
    const camera=new T.PerspectiveCamera(settings.fov,1,.01,100)
    const base=V(...settings.eye).distanceTo(V(...settings.target))
    camera.position.copy(V(...settings.eye))
    const materials=new Map(),meshes=[]
    const topology=panel.data.topology,found=new Set(),counted=new Set()
    let validSource=!!topology,vertices=0,triangles=0
    model.traverse(obj=>{
      if(!obj.isMesh)return; if(!obj.geometry.attributes.normal)obj.geometry.computeVertexNormals()
      const originals=[].concat(obj.material)
      for(const m of originals){
        if(!materials.has(m))materials.set(m,{pbr:m})
          if(m.aoMap&&!importedAO.has(m))importedAO.set(m,m.aoMapIntensity??1)
        for(const name of ['map','normalMap','roughnessMap','metalnessMap','aoMap']){
          if(m[name])m[name].anisotropy=Math.min(renderer.capabilities.getMaxAnisotropy(),16)
        }
      }
      const geo=obj.geometry,primitive=primitiveKeys.get(obj)
      const count=(geo.index||geo.attributes.position).count/3
      if(!counted.has(primitive||geo)){
        counted.add(primitive||geo)
        vertices+=geo.attributes.position.count
        triangles+=count
      }
      let mask=null
      if(topology){
        if(!primitive)validSource=false
        const range=topology.ranges[primitive]
        if(range){
          found.add(primitive)
          const [start,n]=range
          if(!edgeBits||n!==count||start+n>edgeBits.length)validSource=false
          else mask=edgeBits.subarray(start,start+n)
        }
      }
      meshes.push({obj,originals,array:Array.isArray(obj.material),mask})
    })
    if(!meshes.length)throw Error('No meshes')
    const pane=panel.view
    pane.className='viewport model'
    const badge=make('div','badge');badge.hidden=true;pane.replaceChildren(badge)
    const control=new OrbitControls(camera,pane)
    control.target.copy(V(...settings.target));control.minDistance=.005*base;control.maxDistance=6*base
    control.zoomToCursor=true;control.autoRotateSpeed=1.4;control.update(0)
    const view={scene,pivot,camera,control,panel,key,rim,bounds,settings,base,materials,meshes,badge,
      closeup:item.closeup,detailPose:false,matchAspect:item.cameraAspect||(item.camera?16/9:1)}
    if(topology&&(triangles!==topology.triangles||found.size!==Object.keys(topology.ranges).length))validSource=false
    view.topology=validSource?topology:null
    view.stats={vertices,triangles}
    if(topology&&!validSource)console.warn('Unmatched source topology. Using GLB edges.',item.id,panel.index)
    control.addEventListener('start',()=>{setSpin(false);focus=view;invalidate()})
    control.addEventListener('change',()=>sync(view))
    pane.ondblclick=()=>{setSpin(false);focus=view;shot('initial')}
    panel.tag.textContent='三维';panel.tag.className='status ok'
    panel.tag.title=item.camera?'使用清单机位':'默认正面取景，未按'+item.artLabel+'标定'
    if(!panel.details.textContent)panel.details.textContent=panel.tag.title
    view.originalDetail={text:panel.details.textContent,title:panel.details.title,tag:panel.tag.title}
    if(linked&&focus)copyCamera(focus,view)
    if(!focus)focus=view
    mountLayers(view)
    views.push(view)
    relight();applyMode(view)
    canvas.hidden=false
    invalidate()
  }
// Optional artist proof. The GLB remains untouched and is the default view.
  // Replace the roughness sampler alone, retaining UV index, transforms, filters
  // and color space. Do not alias the occlusion and metallic samplers.
  function mountLayers(view){
    const files=view.panel.data.roughLayers
    if(!files?.length)return
    const original=new Map(),specs=new Map(files.map(f=>[f.name,f]))
    for(const [mat] of view.materials){
      const src=mat.roughnessMap
      const field=specs.get(mat.name)
      if(!src||!field||field.width!==src.image.width||field.height!==src.image.height){
        console.warn('Roughness review registration mismatch',mat.name)
        return
      }
      original.set(mat,src)
    }
    const ui=make('div','layerPreview')
    ui.setAttribute('aria-label','仅调整 Skill 版粗糙度')
    for(const evt of ['pointerdown','wheel','dblclick','keydown'])ui.addEventListener(evt,e=>e.stopPropagation())
    const caption=make('span');caption.textContent='粗糙度';ui.append(caption)
    view.panel.view.append(ui)
    let live=new Map(),controller=null,active=3,removed=false
    const buttons=[]
    const describe=['两项关闭，保留原工艺层','只查看遮挡与结构联动','只查看划痕和颗粒','原始 GLB 交付结果']
    const state=()=>{
      buttons.forEach((b,i)=>{
        b.setAttribute('aria-pressed',String(active===i))
        b.disabled=!!controller && i!==3
      })
      ui.dataset.mode=String(active)
      ui.setAttribute('aria-busy',String(!!controller))
    }
    const swap=overrides=>{
      for(const [mat,src] of original){
        mat.roughnessMap=overrides.get(mat.name)||src
        const cached=view.materials.get(mat)
        if(cached?.rough){cached.rough.dispose();delete cached.rough}
      }
      for(const x of live.values())x.dispose()
      live=overrides
    }
    const update=async mode=>{
      if(removed)return
      if(mode===active&&!controller&&caption.textContent==='粗糙度')return
      controller?.abort()
      controller=null
      // Restore first to release the previous GPU maps before allocating more.
      swap(new Map())
      active=3;caption.textContent='粗糙度';state();applyMode(view);invalidate()
      if(mode===3)return
      const run=new AbortController(),stage=new Map()
      controller=run;state()
      try{
        for(const [mat,src] of original){
          if(stage.has(mat.name))continue
          caption.textContent=(stage.size+1)+' / '+files.length
          const f=specs.get(mat.name)
          const planes=new Uint8Array(await unpack(f,run.signal))
          run.signal.throwIfAborted()
          const count=f.width*f.height,bytes=new Uint8Array(count*2)
          if(planes.length!==count*3)throw Error('Invalid roughness data')
          const delta=mode*count
          for(let i=0,k=1;i<count;i++,k+=2)bytes[k]=planes[i]+(mode?planes[delta+i]:0)
          const map=new T.DataTexture(bytes,f.width,f.height,T.RGFormat,T.UnsignedByteType)
          for(const key of ['flipY','channel','minFilter','magFilter','wrapS','wrapT','anisotropy','generateMipmaps','matrixAutoUpdate','rotation'])map[key]=src[key]
          for(const key of ['center','repeat','offset','matrix'])map[key].copy(src[key])
          map.colorSpace=T.NoColorSpace;map.needsUpdate=true
          stage.set(mat.name,map)
        }
        run.signal.throwIfAborted()
        swap(stage);active=mode
        caption.textContent='粗糙度'
        applyMode(view);invalidate()
      }catch(e){
        for(const tex of stage.values())tex.dispose()
        if(!run.signal.aborted&&!removed){
          caption.textContent='未载入';caption.title='请检查 Review.assets，当前显示完整模型'
          console.warn('Layer proof unavailable',e)
        }
      }finally{
        if(controller===run){controller=null;state()}
      }
    }
    ;['原层','仅 AO','仅细节','全开'].forEach((title,i)=>{
      const b=make('button');b.textContent=title;b.title=describe[i]
      b.dataset.endpoint=String(i);b.onclick=()=>update(i)
      ui.append(b);buttons.push(b)
    })
    state()
    view.roughUI=ui
    view.clearRough=()=>{removed=true;controller?.abort();swap(new Map());ui.remove()}
  }

  function material(m,channel){
    const common={side:m.side,toneMapped:false}
    if(channel==='clay')return new T.MeshStandardMaterial({color:0xa39e97,roughness:.76,metalness:0,side:m.side,flatShading:!!m.flatShading})
    if(channel==='color')return new T.MeshBasicMaterial({...common,map:m.map||null,color:m.color,vertexColors:m.vertexColors,
      alphaMap:m.alphaMap||null,transparent:m.transparent,opacity:m.opacity,alphaTest:m.alphaTest})
    const name={normal:'normalMap',metal:'metalnessMap',rough:'roughnessMap',ao:'aoMap'}[channel]
    const map=m[name]||null
    const output=new T.MeshBasicMaterial({...common,map})
    const f=Number(({metal:m.metalness,rough:m.roughness,ao:m.aoMapIntensity})[channel]??1).toFixed(7)
    const expression=channel==='rough'?'gl_FragColor.g*'+f:
               channel==='metal'?'gl_FragColor.b*'+f:
               channel==='ao'?'mix(1.0,gl_FragColor.r,'+f+')':null
    let fragment=expression?'gl_FragColor.rgb=vec3('+expression+');':''
    if((channel==='normal'||channel==='ao')&&!map)fragment='gl_FragColor.rgb=vec3(0.23,0.24,0.26);'
    output.customProgramCacheKey=()=>channel+fragment
    output.onBeforeCompile=s=>{
      s.fragmentShader=s.fragmentShader.replace('#include <colorspace_fragment>',fragment)
    }
    return output
  }
  // Expand positions only. The original indexed meshes (and their PBR attributes)
  // stay intact. Each mask bit marks an edge opposite one triangle corner.
  function wireGeometry(mesh){
    const src=mesh.obj.geometry,pos=src.attributes.position
    const index=src.index?.array,count=index?.length||pos.count
    const xyz=new Float32Array(count*3),bits=new Uint8Array(count)
    const deformed=mesh.obj.isSkinnedMesh||mesh.obj.morphTargetInfluences?.length,point=V()
    for(let i=0,k=0;i<count;i++){
      const j=index?index[i]:i
      if(deformed){
        mesh.obj.getVertexPosition(j,point)
        xyz[k++]=point.x;xyz[k++]=point.y;xyz[k++]=point.z
      }else{
        xyz[k++]=pos.getX(j);xyz[k++]=pos.getY(j);xyz[k++]=pos.getZ(j)
      }
    }
    if(mesh.mask){
      for(let i=0,j=0;i<mesh.mask.length;i++,j+=3)bits[j]=bits[j+1]=bits[j+2]=mesh.mask[i]
    }else bits.fill(7)
    const geo=new T.BufferGeometry()
    geo.setAttribute('position',new T.BufferAttribute(xyz,3))
    geo.setAttribute('edgeMask',new T.BufferAttribute(bits,1))
    if(src.boundingSphere&&!deformed)geo.boundingSphere=src.boundingSphere.clone()
    return geo
  }
  function wireMaterial(){
    return new T.ShaderMaterial({
      side:T.DoubleSide,forceSinglePass:true,transparent:true,depthTest:true,depthWrite:false,
      polygonOffset:true,polygonOffsetFactor:0,polygonOffsetUnits:-1,toneMapped:false,
      uniforms:{source:{value:false},overPaint:{value:false},stroke:{value:1}},
      vertexShader:`
        attribute float edgeMask;
        varying vec3 bary;
        flat varying float flags;
        void main(){
          int corner=gl_VertexID%3;
          bary=corner==0 ? vec3(1,0,0) : (corner==1 ? vec3(0,1,0) : vec3(0,0,1));
          flags=edgeMask;
          vec3 transformed=position;
          #include <project_vertex>
        }`,
      fragmentShader:`
        uniform bool source;
        uniform bool overPaint;
        uniform float stroke;
        varying vec3 bary;
        flat varying float flags;
        void main(){
          vec3 dx=dFdx(bary),dy=dFdy(bary);
          vec3 altitude=inversesqrt(max(dx*dx+dy*dy,vec3(1e-14)));
          vec3 d=bary*altitude;
          vec3 enabled=source ? mod(floor(flags/vec3(1.,2.,4.)),2.) : vec3(1.);
          // Fade subpixel lines instead of obscuring the entire high-poly surface.
          vec3 freq=mix(vec3(.21),vec3(1.),smoothstep(vec3(.55),vec3(3.4),altitude/stroke));
          vec3 ink=enabled*freq*(1.-smoothstep(vec3(.5*stroke-.56),vec3(.5*stroke+.56),d));
          float a=max(ink.x,max(ink.y,ink.z));
          if(a<.001)discard;
          vec3 color=overPaint ? vec3(.47,1.,.90) : vec3(.035,.083,.105);
          gl_FragColor=vec4(color,a*(overPaint?.91:.94));
        }`
    })
  }
  function updateWire(view){
    const {panel,meshes,topology,stats,originalDetail}=view
    const active=displayMode==='wire',original=active&&edgeMode==='source'&&!!topology
    if(active&&!view.ink){
      view.ink=wireMaterial()
      for(const mesh of meshes){
        const geo=wireGeometry(mesh)
        const lines=mesh.obj.isInstancedMesh?new T.InstancedMesh(geo,view.ink,mesh.obj.count):new T.Mesh(geo,view.ink)
        if(lines.isInstancedMesh)lines.instanceMatrix.copy(mesh.obj.instanceMatrix)
        lines.renderOrder=1000
        mesh.obj.add(lines)
        mesh.lines=lines
      }
    }
    if(view.ink){
      for(const mesh of meshes)mesh.lines.visible=active
      view.ink.uniforms.source.value=original
      view.ink.uniforms.overPaint.value=wireBase==='pbr'
    }
    if(!active){
      if(view.hasStats){
        panel.tag.className='status ok';panel.tag.textContent='三维'
        panel.tag.title=originalDetail.tag
        panel.details.textContent=originalDetail.text;panel.details.title=originalDetail.title
        view.hasStats=false
      }
      return
    }
    view.hasStats=true
    const desc=original?(topology.evaluated?'Blender 求值网格，含修改器结果':'Blender 源网格，未添加导出对角线'):(topology?'GLB 三角网格':'未验证源布线，仅显示 GLB 三角网格')+'，顶点包含 UV 和法线拆分'
    panel.tag.title=desc
    panel.tag.className='status ok '+(original?'src':'glb')
    panel.tag.textContent=original?(topology.evaluated?'Blender 求值':'Blender'):'GLB'
    const group=make('span','meshStats')
    const fields=original?[
      ['顶点',topology.vertices],['面',topology.tri+topology.quad+topology.ngon],['四边面',topology.quad]
    ]:[['顶点',stats.vertices],['三角面',stats.triangles],['网格',meshes.length]]
    for(const [label,value] of fields){
      const field=make('span','',label)
      field.append(make('b','',fmt(value)));group.append(field)
    }
    panel.details.replaceChildren(group)
    panel.details.title=desc+'\n'+(original?
      '顶点 '+fmt(topology.vertices)+'　边 '+fmt(topology.edges)+'\n三角面 '+fmt(topology.tri)+'　四边面 '+fmt(topology.quad)+'　多边面 '+fmt(topology.ngon):
      fields.map(([k,v])=>k+' '+fmt(v)).join('　'))
  }
  function applyMode(view){
    const mode=displayMode==='wire'?wireBase:selectedChannel
    const {meshes,badge,materials}=view
    if(view.roughUI)view.roughUI.hidden=displayMode==='wire'||!['pbr','rough'].includes(mode)
    view.scene.environmentIntensity=mode==='clay'?.19:.43
    view.key.intensity=mode==='clay'?2.8:1.86
    const isolate=displayMode!=='wire'&&mode==='pbr'&&ambientOnly
    view.rim.visible=view.key.visible=!isolate
    // Restore strength outside PBR, so raw channels and cached material
    // overrides always reflect the imported asset, regardless of toggle order.
    for(const source of materials.keys())if(importedAO.has(source)){
      source.aoMapIntensity=mode==='pbr'&&!mapAO?0:importedAO.get(source)
    }
    let missing=0
    for(const [source,cache] of materials){
      if(!cache[mode])cache[mode]=material(source,mode)
      const field={normal:'normalMap',ao:'aoMap',rough:'roughnessMap',metal:'metalnessMap'}[mode]
      if(field&&!source[field])missing++
    }
    for(const {obj,originals,array} of meshes){
      const list=originals.map(m=>materials.get(m)[mode])
      obj.material=array?list:list[0]
    }
    const scalar=mode==='rough'||mode==='metal',all=missing===materials.size
    view.pivot.visible=!all||scalar
    badge.hidden=!missing
    badge.textContent=scalar?(all?'无贴图，显示材质常量':'部分区域使用材质常量'):
      (all?'未提供':'深灰区域缺少')+(mode==='normal'?'法线贴图':'AO 贴图')
    updateWire(view)
  }
  function modeChanged(){
    const wire=displayMode==='wire'
    $('channels').hidden=wire
    $('wireTools').hidden=!wire
    ambientTools()
    $('info').textContent=wire?'滚轮放大检查网格 · W 切换布线':'拖动旋转 · 切换通道可检查几何与材质'
    $('info').title=$('info').textContent
    for(const v of views)applyMode(v)
    invalidate()
  }
  function channel(next){
    selectedChannel=next
    for(const b of $('channels').children)b.setAttribute('aria-pressed',b.dataset.channel===next)
    ambientTools()
    for(const view of views)applyMode(view)
    invalidate()
  }
  function relight(){
    const a=Number($('light').value)*Math.PI/180
    for(const view of views)view.key.position.set(-2.1,2.45,3).applyAxisAngle(V(0,1,0),a)
    invalidate()
  }
  function copyCamera(from,to){
    to.camera.position.copy(from.camera.position)
    to.camera.quaternion.copy(from.camera.quaternion)
    to.control.target.copy(from.control.target)
    to.detailPose=!!(from.detailPose&&to.closeup)
  }
  function sync(source){
    if(linked)for(const v of views)if(v!==source)copyCamera(source,v)
    invalidate()
  }
  function active(){
    return focus&&!focus.panel.card.hidden?focus:views.find(v=>!v.panel.card.hidden)
  }
  function shot(angle,all=false){
    setSpin(false)
    const chosen=active()
    for(const view of views){
      if(!linked&&!all&&view!==chosen)continue
      const {camera,control,settings,base}=view
      const dirs={front:[0,0,1],side:[1,0,0],back:[0,0,-1],top:[0,1,.00001]}
      control.target.copy(V(...settings.target))
      view.detailPose=!!(angle==='closeup'&&view.closeup)
      if(view.detailPose){
        control.target.copy(V(...view.closeup.target))
        camera.position.copy(V(...view.closeup.eye))
      }else if(dirs[angle])camera.position.copy(V(...dirs[angle])).setLength(base).add(control.target)
      else camera.position.copy(V(...settings.eye))
      control.update(0)
    }
    invalidate()
  }
  function zoom(factor){
    const v=active()
    if(!v)return
    const {camera,control}=v
    const d=T.MathUtils.clamp(control.getDistance()*factor,control.minDistance,control.maxDistance)
    camera.position.sub(control.target).setLength(d).add(control.target);control.update(0)
  }
  function setSpin(on){
    spinning=on
    if($('spin')){
      $('spin').setAttribute('aria-pressed',on);$('spin').textContent=on?'暂停旋转':'自动旋转'
    }
    if(on)invalidate()
  }
  function fitDepth(view){
    const {camera,bounds}=view
    const dir=camera.getWorldDirection(V()),half=bounds.getSize(V()).multiplyScalar(.5)
    const d=bounds.getCenter(V()).sub(camera.position).dot(dir)
    const span=Math.abs(dir.x)*half.x+Math.abs(dir.y)*half.y+Math.abs(dir.z)*half.z
    const radius=Math.max(1e-9,half.length())
    camera.near=Math.max(.00012*radius,.78*(d-span))
    camera.far=Math.max(camera.near+radius,d+span+.22*radius)
    camera.updateProjectionMatrix()
  }
  function invalidate(){
    if(!request&&views.length)request=requestAnimationFrame(draw)
  }
  function draw(time){
    request=0
    if(!renderer||!views.length)return
    const dt=Math.max(0,Math.min(.1,(time-previous)*.001));previous=time
    const v=active()
    if(v&&spinning&&!document.hidden){
      v.control.autoRotate=true;v.control.update(dt);v.control.autoRotate=false
      invalidate()
    }
    const w=board.clientWidth,h=board.clientHeight
    if(!w||!h)return
    const near=views.some(x=>!x.panel.card.hidden && (x.detailPose||x.camera.position.distanceTo(x.control.target)<.66*x.base))
    const ratio=Math.min(Math.max(devicePixelRatio||1,near?2:1),2,4096/w,4096/h,Math.sqrt(9000000/(w*h)))
    if(renderer.getPixelRatio()!==ratio)renderer.setPixelRatio(ratio)
    if(canvas.width!==Math.floor(w*ratio)||canvas.height!==Math.floor(h*ratio))renderer.setSize(w,h,false)
    renderer.setScissorTest(false);renderer.clear();renderer.setScissorTest(true)
    const rect=board.getBoundingClientRect()
    for(const view of views){
      if(view.panel.card.hidden)continue
      const pane=view.panel.view.getBoundingClientRect()
      if(!pane.width||!pane.height)continue
      const x=pane.left-rect.left,y=rect.bottom-pane.bottom
      const camera=view.camera
      if(view.ink)view.ink.uniforms.stroke.value=Number($('wireWidth').value)*ratio
      camera.aspect=pane.width/pane.height
      const scale=Math.min(1,camera.aspect/(view.detailPose?view.closeup.aspect:view.matchAspect))
      camera.fov=2*Math.atan(Math.tan((view.detailPose?view.closeup.fov:view.settings.fov)*Math.PI/360)/scale)*180/Math.PI
      fitDepth(view)
      renderer.setViewport(x,y,pane.width,pane.height)
      renderer.setScissor(x,y,pane.width,pane.height)
      renderer.render(view.scene,camera)
    }
    if(v){
      const ratio=v.detailPose?Math.tan(v.settings.fov*Math.PI/360)/Math.tan(v.closeup.fov*Math.PI/360):1
      $('zoom').textContent=Math.round(100*v.base*ratio/v.control.getDistance())+'%'
    }
  }
  function load(item,panels){
    const ticket=revision
    const controller=new AbortController()
    loading=controller
    $('link').disabled=panels.length<2
    $('nearView').hidden=!item.closeup
    ambientTools()
    // Keep at most one decode in flight, even when navigating quickly.
    pending=pending.then(async()=>{
      if(ticket!==revision)return
      if(!ready)ready=prepare()
      try{await ready}
      catch(error){
        console.error(error)
        if(ticket===revision){
          for(const panel of panels)panel.failure('请使用支持 WebGL 2 的新版浏览器')
          $('tools').hidden=$('bottomBar').hidden=true
        }
        return
      }
      for(const panel of panels){
        if(ticket!==revision)return
        let model
        try{
          model=await readPanel(panel,controller.signal)
          if(ticket!==revision){release(model);return}
          const edges=await readEdges(panel.data.topology).catch(()=>{
            panel.data.topology=null
            console.warn('Unusable source topology. Using GLB edges.',item.id,panel.index)
            return null
          })
          if(ticket!==revision){release(model);return}
          build(model,panel,item,edges)
        }catch(error){
          if(model)release(model)
          if(ticket!==revision)return
          console.error(error)
          panel.failure('模型载入失败，请检查 Review.assets')
        }
      }
      if(ticket===revision){
        loading=null
        $('link').disabled=views.length<2
        $('tools').hidden=$('bottomBar').hidden=!views.length
      }
    }).catch(console.error)
  }
  $('link').onclick=()=>{
    linked=!linked;$('link').setAttribute('aria-pressed',linked);$('link').textContent=linked?'联动':'独立'
    if(linked&&active())sync(active())
  }
  $('spin').onclick=()=>setSpin(!spinning)
  $('light').oninput=relight
  $('wireWidth').oninput=()=>{
    $('wireRead').textContent=Number($('wireWidth').value).toFixed(1)+' px'
    invalidate()
  }
  for(const key of ['edges','base']){
    const buttons=$('wireTools').querySelectorAll('[data-'+key+']')
    for(const b of buttons)b.onclick=()=>{
      for(const node of buttons)node.setAttribute('aria-pressed',b===node)
      if(key==='edges')edgeMode=b.dataset.edges
      else wireBase=b.dataset.base
      modeChanged()
    }
  }
  $('ambientOnly').onclick=()=>{ambientOnly=!ambientOnly;updateLighting()}
  $('mapAo').onclick=()=>{mapAO=!mapAO;updateLighting()}
  $('reset').onclick=()=>{ambientOnly=false;mapAO=true;updateLighting();shot('initial',true);$('zoom').textContent='100%';$('light').value='0';relight()}
  $('minus').onclick=()=>zoom(1.25);$('plus').onclick=()=>zoom(.8)
  for(const b of $('angles').children)b.onclick=()=>shot(b.dataset.angle)
  for(const b of $('channels').children)b.onclick=()=>channel(b.dataset.channel)
  new ResizeObserver(invalidate).observe(board)
  window.addEventListener('resize',invalidate)
  document.addEventListener('visibilitychange',invalidate)
  return {clear,load,invalidate,modeChanged}
})()
