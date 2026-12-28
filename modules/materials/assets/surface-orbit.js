/* Orthographic sphere renderer. Each pixel intersects the actual unit sphere.
   The object rotates under a fixed studio light. No network or GPU required. */
function surfaceOrbit($){
 const canvas=$('orbit'),ctx=canvas.getContext('2d')
 const {sin,cos,PI,atan2,asin,sqrt,min,max,floor,exp,hypot}=Math
 let yaw=0,pitch=0,zoom=1,running=false,frame=0,previous=0,texture
 const pointers=new Map()
 const clamp=(v,a,b)=>min(b,max(a,v))
 const pixels=ctx.createImageData(canvas.width,canvas.width)

 // Precompute preview albedo (approximately linear), tangent vectors and roughness.
 // Keep these buffers independent of the raw channels used by the PNG exporter.
 function update(size,color,normal,roughness,local,blood){
  const texels=new Float32Array(size*size*7)
  for(let i=0,p=0;i<size*size;i++,p+=7){
   for(let k=0;k<3;k++){
    texels[p+k]=color[4*i+k]**2
    texels[p+3+k]=(normal[3*i+k]-128)/127
   }
   texels[p+6]=roughness[i]/255
  }
  texture={size,texels,local,blood}
  paint()
 }
 function shade(img){
  const {size,texels,local,blood}=texture,n=img.width,out=img.data
  const radius=n*.436*zoom,c=cos(pitch),s=sin(pitch)
  // Rear hemisphere is deliberately bare for local decals. For full-surface
  // samples mirror the U coordinate AND its tangent to avoid an edge mismatch.
  const angle=yaw/PI,sample=new Float32Array(7)
  const bare=blood?[141**2,119**2,100**2,0,0,1,.79]:[176**2,151**2,124**2,0,0,1,.43]
  out.fill(0)
  for(let j=0;j<n;j++){
   const y=(n*.5-j-.5)/radius,r2=1-y*y
   if(r2<=0)continue
   const span=sqrt(r2)*radius
   for(let i=max(0,Math.ceil(n*.5-.5-span));i<min(n,n*.5-.5+span);i++){
    const x=(i+.5-n*.5)/radius,z=sqrt(max(0,r2-x*x)),idx=(j*n+i)*4
    // Undo the X rotation, then subtract yaw in longitude space.
    const h=y*c+z*s,f=z*c-y*s,inv=1/sqrt(max(1e-12,x*x+f*f))
    let u=.5+atan2(x,f)/PI-angle
    u-=2*floor((u+.5)*.5)
    const back=u<0||u>1
    let m=bare
    if(!back||!local){
     m=sample
     if(back)u=u<0?-u:2-u
     const a=clamp(u*size-.5,0,size-1),b=clamp((.5-asin(clamp(h,-1,1))/PI)*size-.5,0,size-1)
     const ix=floor(a),iy=floor(b),dx=a-ix,dy=b-iy
     const tl=(iy*size+ix)*7,tr=tl+(ix<size-1?7:0)
     const bl=tl+(iy<size-1?size*7:0),br=bl+tr-tl
     const w0=(1-dx)*(1-dy),w1=dx*(1-dy),w2=(1-dx)*dy,w3=dx*dy
     for(let k=0;k<7;k++)m[k]=texels[tl+k]*w0+texels[tr+k]*w1+texels[bl+k]*w2+texels[br+k]*w3
    }
    // Tangent = normalized cross(rotated north, geometric normal).
    // Bitangent = cross(N,T), pointing up for OpenGL +Y normal maps.
    const tx=f*inv,ty=s*x*inv,tz=-c*x*inv
    const du=back?-m[3]:m[3],dv=m[4],dn=m[5]
    let nx=du*tx+dv*(y*tz-z*ty)+dn*x
    let ny=du*ty+dv*(z*tx-x*tz)+dn*y
    let nz=du*tz+dv*(x*ty-y*tx)+dn*z
    const len=1/sqrt(max(1e-8,nx*nx+ny*ny+nz*nz))
    nx*=len;ny*=len;nz*=len
    // Broad key, cooler rim and a roughness-dependent softbox highlight.
    const key=max(0,-.51*nx+.68*ny+.5268*nz)
    const rim=max(0,.82*nx+.36*ny-.445*nz)
    const diffuse=.31+.13*ny+.92*key
    const nh=max(0,-.292*nx+.389*ny+.8736*nz)
    const spread=.009+.32*m[6]**4
    const lobe=spread/(spread+max(0,1-nh*nh))
    const spec=65535*(.017*lobe*lobe*key/spread+.115*rim**4+.072*(1-clamp(nz,0,1))**4)
    out[idx]=sqrt(m[0]*(diffuse+.45*rim)+spec)
    out[idx+1]=sqrt(m[1]*(diffuse+.57*rim)+spec)
    out[idx+2]=sqrt(m[2]*(diffuse+.77*rim)+1.04*spec)
    out[idx+3]=255*min(1,z*z*radius*.5)
   }
  }
 }
 function paint(){
  if(!texture||canvas.hidden)return
  shade(pixels);ctx.putImageData(pixels,0,0)
 }
 function request(){if(!frame)frame=requestAnimationFrame(animate)}
 function animate(now){
  frame=0
  if(running){
   if(previous)yaw=(yaw+min(now-previous,100)*.00042)%(2*PI)
   previous=now
   request()
  }
  paint()
 }
 function spin(on){
  running=on;previous=0
  $('spin').textContent=on?'暂停旋转':'自动旋转'
  $('spin').setAttribute('aria-pressed',String(on))
  $('spin').classList.toggle('on',on)
  if(on)request()
 }
 function stop(){spin(false)}
 function move(dx,dy,factor=1){
  stop()
  yaw=(yaw+dx)%(2*PI);pitch=clamp(pitch+dy,-PI/2,PI/2)
  zoom=clamp(zoom*factor,.65,4)
  $('zoomRead').textContent=Math.round(100*zoom)+'%'
  request()
 }
 function reset(){yaw=pitch=0;zoom=1;move(0,0)}
 function snapshot(target,n){
  target.width=target.height=n
  const dst=target.getContext('2d'),img=dst.createImageData(n,n)
  shade(img);dst.putImageData(img,0,0)
 }
 $('home').onclick=canvas.ondblclick=reset
 $('spin').onclick=()=>spin(!running)
 $('smaller').onclick=()=>move(0,0,1/1.16)
 $('larger').onclick=()=>move(0,0,1.16)
 canvas.onpointerdown=e=>{
  if(e.button!==0||pointers.size>=2)return
  stop();canvas.setPointerCapture(e.pointerId)
  pointers.set(e.pointerId,e)
 }
 const distance=(a,b)=>hypot(a.clientX-b.clientX,a.clientY-b.clientY)
 canvas.onpointermove=e=>{
  const last=pointers.get(e.pointerId)
  if(!last)return
  pointers.set(e.pointerId,e)
  if(pointers.size===2){
   const other=Array.from(pointers.values()).find(p=>p!==e)
   move(0,0,max(1,distance(e,other))/max(1,distance(last,other)))
  }else{
   const gain=2.7/(canvas.clientWidth*zoom)
   move((e.clientX-last.clientX)*gain,(e.clientY-last.clientY)*gain)
  }
 }
 canvas.onlostpointercapture=canvas.onpointerup=canvas.onpointercancel=e=>pointers.delete(e.pointerId)
 canvas.addEventListener('wheel',e=>{
  e.preventDefault()
  move(0,0,exp(-clamp(e.deltaY*(e.deltaMode?16:1),-200,200)*.0015))
 },{passive:false})
 canvas.onkeydown=e=>{
  const keys={ArrowLeft:[-.15,0],ArrowRight:[.15,0],ArrowUp:[0,-.15],ArrowDown:[0,.15],'+':[0,0,1.16],'=':[0,0,1.16],'-':[0,0,1/1.16]}
  if(e.key==='Home')reset()
  else if(e.key===' ')spin(!running)
  else if(Object.hasOwn(keys,e.key))move(...keys[e.key])
  else return
  e.preventDefault()
 }
 return {update,reset,stop,snapshot}
}
