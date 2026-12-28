/* The actual layer compiler and the offline viewer share this renderer.
   RGB buffers. +Y tangent normals, top-left image origin. State packs opacity / target R / film. */
'use strict'
function surfaceMaps(asset,job,w,h,pattern){
 const input=job.finish||{},p={age:.72,wet:.13,wick:.52,relief:asset.relief??.5,...input}
 if(Object.keys(p).length!==4||![p.age,p.wet,p.wick].every(x=>Number.isFinite(x)&&x>=0&&x<=1)||!Number.isFinite(p.relief)||Math.abs(p.relief)>4)throw Error('Invalid surface response')
 const {min,max,abs,round,sqrt}=Math,cl=x=>min(1,max(0,x)),byte=x=>round(cl(x)*255)
 const n=w*h,field=new Float32Array(n),high=new Float32Array(n)
 const [mask,normal,pigment,state]=Array.from({length:4},()=>new Uint8Array(n*3))
 let lo=255,hi=0,total=0
 for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++,i++){
  const a=pattern((x+.5)/w,(y+.5)/h),b=byte(a)
  if(!Number.isFinite(b))throw Error('Non-finite mask '+asset.id)
  mask.fill(b,3*i,3*i+3);field[i]=a
  lo=min(lo,b);hi=max(hi,b);total+=b
 }
 const sample=(src,x,y)=>src[min(h-1,max(0,y))*w+min(w-1,max(0,x))]
 const mix=(a,b,t)=>a+(b-a)*t
 const age=p.age,wick=p.wick,wet=p.wet
 const lift=Math.max(1,round(Math.min(w,h)*(.001+wick*.007)))
 for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++,i++){
  const a=field[i],q=i*3
  high[i]=a
  if(asset.blood){
   const nx=lift*2,halo=.25*(sample(field,x+nx,y)+sample(field,x-nx,y)+sample(field,x,y-lift)+sample(field,x,y+lift))
   const broad=.25*(sample(field,x+lift,y+lift)+sample(field,x-lift,y-lift)+sample(field,x-lift,y+lift)+sample(field,x+lift,y-lift))
   const edge=cl(1.8*(a-broad*.58-halo*.42)),bleed=cl((.45*halo+.55*broad-a)*2.1)
   const core=cl(.77*a+.23*broad),dark=cl(core*.9+edge*.5*age)
   const hue=cl(.51+age*.31-bleed*.4)
   pigment[q]=round(mix(174-48*age,94-44*age,dark))
   pigment[q+1]=round(mix(56+9*age,9+11*age,dark))
   pigment[q+2]=round(mix(50-10*age,18-6*age,dark))
   const film=cl((core-.14)*1.45)*(1-.63*wick)
   state[q]=byte(cl(1-Math.pow(1-cl(a*1.13),1.39)+wick*bleed*.41)*(1-.045*wick))
   state[q+1]=byte(.47+.23*age+.085*edge+.08*bleed-wet*(.25+.22*core)+.052*(hue-.65))
   state[q+2]=byte(film)
   high[i]=(a*(1-.68*wick)+.43*edge*age)*(1+.29*wet)
  }else{
   pigment[q]=round(176-93*a);pigment[q+1]=round(151-91*a);pigment[q+2]=round(124-81*a)
   state[q]=byte(a);state[q+1]=byte(.43+.29*a)
  }
 }
 for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++,i++){
  const dx=(sample(high,x-1,y)-sample(high,x+1,y))*p.relief*w/460
  const dy=(sample(high,x,y+1)-sample(high,x,y-1))*p.relief*h/460
  const inv=1/sqrt(1+dx*dx+dy*dy)
  normal[3*i]=round(128+127*dx*inv);normal[3*i+1]=round(128+127*dy*inv);normal[3*i+2]=round(128+127*inv)
 }
 return {mask,normal,pigment,state,lo,hi,mean:total/(255*n)}
}
if(typeof module!=='undefined')module.exports=surfaceMaps
