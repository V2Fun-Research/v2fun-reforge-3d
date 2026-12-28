/* Offline procedural mask engine. Surface-local coordinates, no baked lighting. */
'use strict'
function studioStore(){
 if(!studioStore.data){
  const browser=typeof module==='undefined'
  const fns=browser?[eventCatalog,fiberCatalog,mechCatalog,natureCatalog]:['events','fiber','mech','nature'].map(n=>require('./studio-'+n+'.js'))
  studioStore.data=new Map(fns.flatMap(f=>f()).map(a=>[a.id,a]))
 }
 return studioStore.data
}
function maskFor(id,params={}){
 const p={seed:41,scale:1,angle:0,density:1,gain:1,stretch:1,softness:1,offsetX:0,offsetY:0,...params}
 for(const [key,[lo,hi]] of Object.entries({seed:[0,2147483647],scale:[.08,48],angle:[-360,360],density:[.05,5],gain:[0,2],stretch:[.05,20],softness:[.1,4],offsetX:[-20,20],offsetY:[-20,20]}))
  if(!Number.isFinite(p[key])||p[key]<lo||p[key]>hi)throw Error('Parameter outside limits '+key)
 if(Object.keys(p).length!==9)throw Error('Unrecognized mask parameter')
 const {sin,cos,exp,pow,abs,floor,min,max,sqrt,round,atan2,PI}=Math,tau=2*PI,frac=x=>x-floor(x),cl=x=>min(1,max(0,x)),sq=x=>x*x,bell=x=>exp(-x*x)
 const k=p.seed|0,S=p.scale,theta=p.angle*PI/180,A=cos(theta),B=sin(theta),D=p.density,F=p.softness
 function rand(x,y,s=0){let z=Math.imul(x,16384173)^Math.imul(y,362437337)^Math.imul(k+s,19349663);z=Math.imul(z^(z>>>16),0x7feb352d);z=Math.imul(z^(z>>>15),0x846ca68b);return ((z^(z>>>16))>>>0)/4294967296}
 function noise(x,y,s=0){let i=floor(x),j=floor(y),a=x-i,b=y-j;a=a*a*(3-2*a);b=b*b*(3-2*b)
 return (1-b)*((1-a)*rand(i,j,s)+a*rand(i+1,j,s))+b*((1-a)*rand(i,j+1,s)+a*rand(i+1,j+1,s))}
 const smooth=t=>{t=cl(t);return t*t*(3-2*t)},edge=(x,cut,width)=>smooth(.5+(x-cut)/(width*F)),line=(t,w)=>bell((t-round(t))/(w*F)),wave=t=>.5+.5*cos(t*tau)
 function vor(x,y){
  let u=floor(x),v=floor(y),a=5,b=5
  for(let i=u-1;i<=u+1;i++)for(let j=v-1;j<=v+1;j++){
   const d=sq(x-i-.09-.82*rand(i,j))+sq(y-j-.09-.82*rand(i,j,1))
   if(d<a){b=a;a=d}else if(d<b)b=d
  }
  return [sqrt(a),sqrt(b)-sqrt(a)]
 }
 if(id.includes('-')&&studioStore().has(id)){
   const fn=studioStore().get(id).fn({rand,noise,vor,cl,smooth,edge,line,bell,wave,frac,D,F,k})
   return (u,v)=>{const dx=u-.5-p.offsetX,dy=v-.5-p.offsetY
    return cl(fn((dx*A+dy*B)*S/p.stretch,(-dx*B+dy*A)*S)*p.gain)}
 }
 const ox=rand(1,1)*89,oy=rand(7,5)*47
 return function(u,v){
 const dx=u-.5-p.offsetX,dy=v-.5-p.offsetY
 let x=(dx*A+dy*B)*S/p.stretch,y=(-dx*B+dy*A)*S
 const X=x+ox,Y=y+oy,L=noise(X*4,Y*4),M=noise(X*18,Y*18,7),G=noise(X*88,Y*88,9),P=noise(X*281,Y*281,32)
 const h=.48*L+.29*M+.16*G+.07*P,q=(L-.5)*.028+(M-.5)*.009,g=D*22,U=X*g+.27*M,V=Y*g+.3*G
 const r=sqrt(x*x+y*y),t=atan2(y,x),l=abs(y+q),f=.32+.48*G+.20*P
 let a=0
 switch(id){
 case 'warp':a=.16+.74*(sin(PI*U)*sin(PI*V)>0?wave(U):wave(V))*(.65+.48*G);break
 case 'twill':a=(.15+.48*wave((U+V)/2)+.35*wave(1.5*V))*(.71+.38*M);break
 case 'braid':a=(.13+.66*wave(U+1.05*abs(frac(V/3)-.5)*3)+.2*wave(V*2))*(.7+.3*G);break
 case 'slub':a=edge(noise(X*9,Y*133*D)+.21*G,.82,.23)*f;break
 case 'nap':a=edge(noise((X+q)*25,(Y+q)*110*D)+.22*M,.67,.3)*(.31+.69*L);break
 case 'leather':{let [c,d]=vor((X+q)*19*D,(Y+q)*24*D);a=(1-bell(d/.095))*f*(1-.4*c);break}
 case 'wood':a=.63*noise(X*3,(y+1.7*q+sin(x*7)*.018+oy)*78*D)+.31*noise(2*X,163*Y*D)+.06*P;break
 case 'endgrain':a=(.5+.46*sin((r+q+.02*sin(t*4))*210*D+ox))*(.38+.64*M);break
 case 'vein':a=line((Y+q*8)*4*D+1.2*L,.038)*(.4+.6*G);break
 case 'pore':a=edge(noise(84*D*X,84*D*Y)+.15*P,.935,.17)*(.54+.46*M);break
 case 'brush':a=.46*noise(3*X,230*Y*D)+.33*noise(12*X,79*Y*D)+.21*noise(2*X,Y*33*D);break
 case 'turn':a=.49*wave((r+.0008*M)*85*D+ox)+.32*noise(r*225*D,oy)+.19*M;break
 case 'peen':{let [c,d]=vor(X*12*D,Y*12*D);a=(.24+.58*bell(c/.38)+.17*bell(d/.08))*(.72+.33*M);break}
 case 'knurl':a=pow((wave((X+Y)*g)*wave((X-Y)*g)),.32)*(.79+.21*P);break
 case 'mesh':a=1-edge(Math.hypot(frac(U+.5*(floor(V)%2)-.27*M)-.5,frac(V-.3*G)-.5),.31,.055);break
 case 'seam':case 'pairseam':{let b=id==='seam'?y:abs(y)-.083;let z=frac(U*.6)-.5;a=.76*bell((b+.004*(M-.5))/(.009*F))*edge(.38,abs(z),.08)+.56*bell(b/.018)*bell((abs(z)-.405)/.08);break}
 case 'zip':{let b=abs(y),z=abs(frac(x*15*D+.5*(y>0)+ox)-.5);a=(1-edge(z,.21+.155*bell((b-.026)/.016),.06))*(1-edge(b,.076,.009))*f+.33*bell((b-.091)/.008);break}
 case 'weld':a=(.32+.57*line((x-4*y*y+q*.12)*14*D,.21)+.19*M)*(1-edge(l,.095,.052));break
 case 'bolt':a=.79*line(r*.999+.665,.009)+.45*bell((r-.297)/.008)+.85*(1-edge(l,.027,.012))*(1-edge(abs(x),.216,.011))+.19*M*(1-edge(r,.31,.03));break
 case 'scratch':{let j=floor(Y*D*15),b=frac(Y*D*15)-.52+(rand(2,j)-.5)*x*.82; a=bell((b+.025*(G-.5))/(.024+.026*F))*edge(noise(X*4,j),.43,.26)*f;break}
 case 'arc':a=line((r+.0012*G)*29*D+ox,.048)*edge(noise(r*50,3*t),.41,.24)*bell((r-.32)/.17)*f;break
 case 'rub':a=bell((y+q+.026*sin(x*12))/.084)*bell(x/.29)*(.17+.87*noise(X*6,Y*117*D));break
 case 'fray':a=edge(l,.01,.02)*(1-edge(l,.018+.112*noise(X*124*D,Y*7),.01))*f;break
 case 'chip':a=edge(h+.095*noise(X*52,Y*47),.685-.067*(D-1),.059);break
 case 'pit':a=edge(.5*G+.34*P+.16*L,.798-.061*(D-1),.077);break
 case 'crackle':a=bell(vor((X+q)*7*D,(Y+q)*7*D)[1]/(.032*F))*edge(L+.5*M,.38,.4);break
 case 'print':a=edge(.33*M+.37*G+.22*P+.08*L,.355+.071*(D-1),.151)*(.69+.31*M);break
 case 'polish':a=bell((y+.035*sin(x*6+oy)+q)/(.146*F))*(.53+.46*noise(X*8,Y*41*D))*bell(x/.44);break
 case 'powder':a=edge(.21*L+.22*M+.36*noise(11*X,8*Y,42)+.21*P,.508-.084*(D-1),.245)*(.41+.59*P);break
 case 'shelf':a=bell((y+.8*q)/(.037+.135*M))*f*edge(h,.337-.11*(D-1),.44);break
 case 'streak':a=edge(noise(60*D*(X+.27*q),Y*2)+.31*M,.9,.15)*(.26+.64*L)*edge(y+L,.36,.31);break
 case 'tide':a=bell((r-.323-q*2.1)/(.013*F))*(.32+.68*G)+.16*(1-edge(r-q,.33,.05))*h;break
 case 'wick':a=(1-edge(r-.076*noise(8*X,Y*165*D)-q*3,.231,.11))*(.42+.58*f);break
 case 'splash':a=Math.max((1-edge(r-q*3,.15,.03))*f,edge(G+.18*M,.911-.051*(D-1),.074)*bell(r/.37),edge(M,.864,.07)*bell(r/.245));break
 case 'oxide':a=edge(h,.52-.09*(D-1),.18)*(.39+.37*G+.24*P)+edge(G+.36*L,1.22,.092)*.47;break
 case 'smear':a=bell(x/.45)*edge(noise(X*3,(Y+q+sq(x)*.15)*38*D)+.32*L,.53,.47)*bell(y/.17);break
 case 'finger':{let d=Math.hypot(x*1.32+.17*y,y+.21*x*x);a=line((d+.0012*M+.006*sin(3*t))*31*D+ox,.215)*bell(d/.32)*f;break}
 case 'ink':a=bell(y/.128)*(1-edge(abs(x),.25+.21*noise(9*X,Y*110),.07))*edge(noise(4*X,Y*87*D)+.48*L,.45,.27)*f;break
 case 'stripe':a=edge(cos(tau*5*D*(x+y)+ox),0,.14);break
 default:throw Error('Unknown asset '+id)
 }
 return cl(a*p.gain)
 }
}
if(typeof module!=='undefined')module.exports=maskFor
