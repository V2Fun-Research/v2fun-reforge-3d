'use strict'
// Coherent, signed roughness offsets in rest-space coordinates. No external dependencies.
function saturate(v){return Math.max(0,Math.min(1,v))}
function smooth(v){return v*v*(3-2*v)}
function hash(v){
 v=Math.imul(v^(v>>>16),0x7feb352d)
 v=Math.imul(v^(v>>>15),0x846ca68b)
 return ((v^(v>>>16))>>>0)/2147483648-1
}
function mix(x,y,f){return x+(y-x)*f}
function plane(i,u,v){
 return mix(mix(hash(i),hash(i+73856093),u),mix(hash(i+19349663),hash(i+93205756),u),v)
}
function noise(x,y,z,seed){
 const i=Math.floor(x),j=Math.floor(y),k=Math.floor(z)
 const u=smooth(x-i),v=smooth(y-j),w=smooth(z-k)
 const h=(Math.imul(i,73856093)+Math.imul(j,19349663)+Math.imul(k,83492791)+seed)|0
 return mix(plane(h,u,v),plane(h+83492791,u,v),w)
}
const pack=x=>Math.round(128+127*Math.max(-1,Math.min(1,x)))
// length defines the large-scale cell size, in the same units as the xyz samples.
// direction is an optional long axis for intermediate streaks. The broad zone remains 3D.
function createField({length,seed=0,direction=[1,0,0],stretch=1,texel=0}){
 if(!(length>0&&Number.isFinite(length))||!Number.isSafeInteger(seed)||!(stretch>=1&&stretch<=20)||!Number.isFinite(stretch)||!Number.isFinite(texel)||texel<0)throw Error('检查空间尺度、随机种子、方向拉伸与像素尺寸')
 if(!Array.isArray(direction)||direction.length!==3||!direction.every(Number.isFinite))throw Error('方向需要三个有限数')
 const norm=Math.hypot(...direction)
 if(!(norm>1e-10&&Number.isFinite(norm)))throw Error('方向长度无效')
 const [a,b,c]=direction.map(v=>v/norm),inv=1/length
 const id=Math.imul(seed,0x7a143595)
 const band=f=>smooth(saturate((length/(Math.max(1e-12,texel)*f)-2)/3))
 const m=band(5),s=band(13),t=band(31),u=band(60)
 return function write(bytes,j,x,y,z,bias=0,activity=1){
   if(!Number.isFinite(x+y+z+bias+activity)||activity<0||activity>1||bias< -1||bias>1)throw Error('无效采样位置、接触偏移或强度')
   if(activity===0){bytes[j]=bytes[j+1]=bytes[j+2]=128;return}
   x*=inv;y*=inv;z*=inv
   // Orthonormal rotation keeps the lattice from aligning with the part's main faces.
   const X=(2*x-y+2*z)/3,Y=(2*x+2*y-z)/3,Z=(-x+2*y+2*z)/3
   const w=noise(X*2.35+1.67,Y*2.35-4.1,Z*2.35+2.3,id+21)
   const l=noise(X+.47+.36*w,Y-.37-.24*w,Z+.76+.2*w,id+5)
   const base=bias+(.78*l+.24*w)*(.85-.45*Math.abs(bias))
   const along=(a*x+b*y+c*z)*(1/stretch-1)
   const A=X+along*(2*a-b+2*c)/3,B=Y+along*(2*a+2*b-c)/3,C=Z+along*(-a+2*b+2*c)/3
   const mid=m*noise(A*5.1+.68*w,B*5.1-.54*w,C*5.1+.81*l,id+47)
   const mottled=s*noise(A*13+.82*mid+.4*l,B*13-.72*mid,C*13+.44*w,id+73)
   const grit=t*noise(31*X+.61*mid,31*Y+.59*mottled,31*Z-.56*l,id+94)
   const speck=u*noise(X*60.7,Y*60.7,Z*60.7,id+117)
   // Broken patches grow inside loose clusters. Quiet areas retain the underlying surface.
   const cluster=smooth(saturate(.41+.51*w+.47*l+.26*Math.abs(bias)+.24*mid))
   const coarse=mid*.81+mottled*.48
   const patch=(.24+.76*cluster)*(coarse+(.52*grit+.28*speck)*smooth(saturate(.95-1.7*Math.abs(coarse))))
   const fine=(.16+.84*cluster)*(.74*grit+.47*speck+.19*mottled)
   bytes[j]=pack(activity*base);bytes[j+1]=pack(activity*patch);bytes[j+2]=pack(activity*fine)
 }
}
module.exports={createField}
