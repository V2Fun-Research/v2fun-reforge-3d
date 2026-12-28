const V=(...p)=>new T.Vector3(...p);
function softboxes(){
 const w=512,h=256,data=new Float32Array(w*h*4);
 const panels=[
  [1,.63,.26,.42,.9,1.4,-.055],[-1,.04,.07,.5,1.2,1.7,.01],[-.23,.51,-1,.8,.87,1.62,-.055],[-1,2,.8,1.1,.32,3.1,.035],[1.3,.6,1.5,.26,1.6,1.2,-.04],
  [-2,.72,1.6,.27,1.0,1.9,.05],[.2,.35,-1.5,2.5,.105,2.1,.065],
  [0,1.25,-.7,1.8,.22,3.7,-.08],[0,-1.65,.75,2.1,.23,1.6,.04],
  [.04,.055,1,1.12,.33,.59,-.03],[.65,-.4,-1,.26,1.5,1.18,0]
 ].map(([x,y,z,s,t,p,k])=>{
  let d=V(x,y,z).normalize(),l=V().crossVectors(V(0,1,0),d).normalize(),u=V().crossVectors(d,l);
  return {d,l,u,s,t,p,k}
 });
 let i=0;
 for(let j=0;j<h;j++)for(let q=0;q<w;q++){
  const a=(q/w-.5)*2*Math.PI,b=(j/h-.5)*Math.PI;
  const d=V(Math.cos(a)*Math.cos(b),Math.sin(b),Math.sin(a)*Math.cos(b));
  let r=.054+.10*Math.max(0,d.y)+.14*Math.max(0,-d.y),g=r*1.02,bl=r*1.08;
  for(let p of panels){
   let f=d.dot(p.d);if(f<.001)continue;
   let x=Math.abs(d.dot(p.l))/p.s/f,y=Math.abs(d.dot(p.u))/p.t/f;
   let n=p.p*Math.max(0,Math.min(1,6-5*Math.max(x,y)));
   r+=n*(1+p.k);g+=n;bl+=n*(1-p.k)
  }
  data[i++]=r;data[i++]=g;data[i++]=bl;data[i++]=1;
 }
 const tex=new T.DataTexture(data,w,h,T.RGBAFormat,T.FloatType);tex.mapping=T.EquirectangularReflectionMapping;tex.needsUpdate=true;
 const pmrem=new T.PMREMGenerator(renderer);let m=pmrem.fromEquirectangular(tex);tex.dispose();pmrem.dispose();return m.texture
}
