// Periodic surface functions. Coordinates increase right and down.
// RGB = sRGB pigment, ORM = 1, roughness, metallic, tangent normal = +Y.
function tile(item,n=512){
const id=item.base||item.id,{fx,rough,metal,relief}=item,units=item.units+(['weft','perlage','tie','swirl','cane'].includes(fx)?item.units%2:0),accent=item.accent?.slice(1).match(/../g).map(t=>parseInt(t,16)),{abs,min,max,floor,sqrt,imul,hypot}=Math
const pi=2*Math.PI, s=t=>Math.sin(pi*t),c=t=>Math.cos(pi*t),f=x=>x-floor(x),wave=x=>abs(f(x)-.5)*2
const sat=t=>min(1,max(t,0)),mix=(a,b,k)=>a+(b-a)*k,step=(x,d=.08)=>{let a=sat(.5+x/d);return a*a*(3-2*a)}
let seed=7
for(let e of item.id)seed=(imul(seed,31)+e.charCodeAt(0))|0
function hash(x,y,z=0){let k=imul(x,374761393)+imul(y,668265263)+imul(z,1597334677)+seed|0;k=imul(k^k>>>13,1274126177);return ((k^k>>>16)>>>0)/2147483648-1}
function noise(u,v,w,h=w,z=0){
 const x=f(u)*w,y=f(v)*h,a=floor(x),b=floor(y),d=(a+1)%w,e=(b+1)%h,t=x-a,k=y-b,i=t*t*(3-2*t)
 return mix(mix(hash(a,b,z),hash(d,b,z),i),mix(hash(a,e,z),hash(d,e,z),i),k*k*(3-2*k))
}
let gap,cell,dist
function cells(u,v,w,h=w,jitter=1){
 const x=f(u)*w,y=f(v)*h;let d=1e5,r=1e5
 for(let j=floor(y)-1;j<=floor(y)+1;j++)for(let i=floor(x)-1;i<=floor(x)+1;i++){
 const a=(i+w)%w,b=(j+h)%h,dx=x-i-.5-.45*jitter*hash(a,b,21),dy=y-j-.5-.45*jitter*hash(a,b,37),p=dx*dx+dy*dy
 if(p<d){r=d;d=p;cell=hash(a,b,51)}else if(p<r)r=p
 }
 dist=sqrt(d);gap=sqrt(r)-dist
}
const rgb=new Uint8Array(n*n*3),orm=new Uint8Array(rgb.length),normal=new Uint8Array(rgb.length),heights=new Float32Array(n*n)
const pigment=item.color.slice(1).match(/../g).map(t=>parseInt(t,16))
const byte=x=>Math.round(255*sat(x)),thin=(x,r=.1)=>max(0,1-abs(x)/r)
for(let y=0;y<n;y++)for(let x=0;x<n;x++){
 const u=(x+.5)/n,v=(y+.5)/n,i=y*n+x,q=i*3
 const a=noise(u,v,4),b=noise(u,v,11),d=noise(u,v,28),e=noise(u,v,68),g=noise(u,v,146),k=noise(u,v,251),j=hash(x,y,82)
 const grain=.48*g+.42*k+.24*j,F=.45*a+.28*b+.17*d+.10*e,t=u+.053*a+.016*b+.004*d, w=v+.042*b+.011*d+.004*e
 let H=grain*.54,A=1+.04*grain,R=grain*.08,C=0,D=0,shade=0,ink=[0,0,0],M=metal
 const mark=(tone,p)=>{ink=tone;shade=sat(p)}
 let l,o,p,r,h,m,hh,X,Y,Z,S,E
 switch(id){
 case 'steel':case 'brass':case 'alum':case 'nickel':case 'copper':case 'gold':case 'chrome':case 'titanium':
 l=noise(u,v,5,238)*.6+noise(u,v,17,133)*.4
 if(id==='alum')l=.48*l+.36*s(v*116)+.36*s(v*42+1.3*c(u))
 if(id==='nickel')l=.62*l+.55*noise(u,v,180,7)
 if(id==='copper'||id==='gold')l=.55*l+.58*noise(u+v,v-u,7,195)
 if(id==='titanium')C=.13*F+.023*s(v*8+.7*F)
 if(id==='chrome'||id==='gold')l*=.22
 H=l+.18*grain; A=1+.14*l+.02*F;R=l*(id==='steel'?.235:.142)+.054*F;break
 case 'gunmetal':H=grain+.1*e;A=1+.095*grain;R=.185*grain;break
 case 'iron':case 'basalt':case 'cement':case 'plaster':
 p=step(.64*e+.5*g+.19*k-(id==='basalt'?.39:.61),.23)
 H=.32*F+.31*grain+.21*e-p;A=1+.117*F+.068*grain-.42*p+(id==='iron'?.07*e:0)
 R=.09*F+.14*p+.07*grain;break
 case 'zinc':case 'bronze':
 cells(u+.002*g,v+.003*e,id==='zinc'?24:16)
 H=id==='bronze'?.7*(1-gap)-dist*dist:.3*cell+.26*gap
 A=1+cell*(id==='zinc'?.19:.068)+.045*grain;R=.115*cell+.06*grain;break
 case 'walnut':case 'oak':case 'bamboo':case 'pine':case 'maple':case 'teak':case 'ash':case 'ebony':case 'endgrain':case 'plywood':
 X=u+.017*a+.01*b+.018*s(v)+.001*d
 l=noise(X,v,119,6)+.42*noise(X,v,225,28)
 p=X*18+.41*a
 if(id==='bamboo'){p=u*53+.15*b;l=noise(u,v,211,7)+.47*hash(floor(u*12),7);A-=.15*thin(wave(u*12+.5),.061)}
 if(id==='pine'){p=X*12+1.35*F;cells(u,v,3,2);A-=.47*thin(dist,.088);p+=.74*thin(dist,.15)}
 if(id==='maple'){p=X*36;A+=.104*s(v*24+F*2);l*=.32}
 if(id==='teak'){p=X*31;A+=noise(X,v,65,4)*.15}
 if(id==='ash')p=X*9+1.1*F
 if(id==='ebony'){l*=.72;p=X*29}
 if(id==='endgrain')p=hypot(u-.5,v-.5)*39+F*1.21
 if(id==='plywood'){p=u*18+.02*a;l=.67*noise(u,v,5,171)+s(p)}
 m=(.5+.5*c(p+.06*d))**4
 r=step(noise(X,v,185,37)-.56,.3)
 H=-.49*m+.28*l-.32*r+.15*grain
 A+=.116*l-(id==='walnut'?.235:.143)*m+.07*a+.027*grain-(id==='oak'||id==='ash'?.21:.06)*r
 C=.048*F+.027*l;R=.05*m+.06*r+.046*l;break
 case 'char':case 'bark':case 'leather':case 'nappa':case 'raku':case 'crack':case 'salt':
 l=id==='char'||id==='bark';m=id==='raku';h=id==='nappa'||id==='leather'
 o=h?38:m?12:l?21:7
 cells(u+.024*F+.002*g,v+.021*b+.004*d,l?o*1.2|0:o,l?5:o)
 p=thin(gap,m?.068:l?.16:h?.24:.08)
 r=thin(gap,.38)
 H=(id==='salt'?1:-1)*(.54*p+.44*r)+.25*cell+.21*grain+(l?.37*noise(t,v,130,12):0)
 A+= (id==='salt'?.16:m?-.64:h?-.22:-.52)*p+(h?.039:.10)*cell+.057*F+(l?.12*noise(t,v,76,9):0)
 R=.13*p+.045*grain+.035*cell;break
 case 'paint':case 'ceramic':case 'powder':case 'abs':case 'rubber':case 'silicone':case 'enamel':case 'soft':case 'pearl':case 'coated':case 'bedliner':
 p=step(.7*g+.51*k-.79,.12)
 if(id==='paint')H=.58*e+.3*g+.1*k
 if(id==='ceramic'){H=.48*F+.16*e;A+=.119*F;C=.05*b}
 if(id==='powder'){H=.75*grain+.53*p;A+=.051*g+.067*p}
 if(id==='rubber'){H=.26*e+.62*grain;A+=.07*grain+.023*e}
 if(id==='silicone'){H=.21*e-.22*p;A-=.1*p}
 if(id==='soft'){H=.35*grain+.19*g;A+=.036*F}
 if(id==='enamel'){H=.14*e-.6*p;A-=.42*p}
 if(id==='pearl'){H=.37*grain;A+=.125*p+.07*j;C=.063*F}
 if(id==='bedliner'){H=.84*step(e+.3*g,.54)+.32*grain;A+=.085*e}
 if(id==='coated'){H=.54*noise(u,v,51,134);A+=.026*F}
 R=H*.095;break
 case 'foam':case 'cork':case 'rag':case 'pulp':
 cells(t,w,id==='cork'?45:65)
 p=thin(dist,.34);H=.55*gap-.74*p+.22*grain+.16*d;A+=(id==='cork'?.25:.08)*cell+.06*d-(id==='foam'?.5:.18)*p;R=H*.09;break
 case 'epoxy':case 'onyx':case 'marble':case 'linoleum':
 p=u-v+.23*a+.11*b+.039*d+.012*e+.003*g
 if(id==='marble'){l=thin(s(1.5*p),.21);o=thin(s(3*p+.4*b),.16);A+=.08*F-.32*l-.14*o-.08*thin(a+.5*b,.24);C=.038*b;H=l*.21+.05*e}
 else {l=s(p*(id==='onyx'?8:4));A+=.15*l+.19*F+.07*s(17*p);C=.085*l;H=.14*l+.25*e}
 R=.073*(H+F);break
 case 'linen':case 'denim':case 'canvas':case 'cotton':case 'satin':case 'carbon':case 'kevlar':case 'tweed':case 'mesh':case 'linenpaper':case 'loop':
 o={linen:66,denim:72,canvas:44,cotton:96,satin:90,carbon:24,kevlar:38,tweed:48,mesh:18,linenpaper:60,loop:34}[id]
 h=['linen','canvas','cotton','tweed','loop'].includes(id)
 X=u*o+(h?.18*d+.14*e:0);Y=v*o+(h?.16*e+.07*g:0)
 if(id==='loop')Y+=.5*(floor(X)%2)
 Z=(floor(X)-floor(Y)+o*2)
 p=id==='satin'?Z%5<1:id==='denim'||id==='carbon'?Z%4<2:Z%2
 l=Math.sin(Math.PI*f(X));r=Math.sin(Math.PI*f(Y))
 m=(p?l:r);H=.73*m+.27*l*r+.22*grain
 A+=(m-.7)*.31+.082*grain
 if(id==='mesh'){A*=.18+.82*max(l,r);H*=1.7}
 if(id==='carbon'||id==='kevlar'){A+=.18*(p?1:-1)+.14*c((p?X:Y)*5);H+=.086*c((p?X:Y)*5)}
 if(id==='denim')A+=p?-.08:.205
 if(id==='tweed'){A+=.24*hash(floor(p?X:Y)%o,p)+.09*c(u*6)+.15*c(v*6);C=.17*(p?1:-1)}
 if(id==='canvas'||id==='linen')A+=.13*hash(floor(p?X:Y)%o,p)
 if(id==='loop')H+=.28*c(X)*s(Y)
 R=.094*(.64-H);break
 case 'knit':
 X=u*26;Y=v*29+wave(X)*.57
 H=.45*s(Y)+.29*c(X*2)+.18*grain-.51*wave(X)
 A+=.315*H+.093*grain;R=.081*H;break
 case 'velvet':case 'wool':case 'suede':case 'carpet':case 'felt':case 'moss':case 'peat':case 'lichen':
 l=noise(u+v,v,185,52);o=noise(u,v-u,43,223)
 H=.42*l+.33*o+.49*grain+.16*e
 A+=.17*H+.12*F;C=.038*b;R=.085*H
 if(id==='wool')A+=.062*s((u+v)*40)
 if(id==='velvet'){A+=.15*noise(u,w,11,29)+.1*a;H*=.47}
 if(id==='suede')A+=.09*noise(u,v,53,31)
 if(id==='carpet'){H+=.37*e;A+=.15*grain}
 if(id==='moss'||id==='peat'||id==='lichen'){
 p=step(.31*d+.26*e+.32*b+.31*a+.18*g,.23)
 H+=.39*p+.3*d;A+=.48*(p-.5)+.24*e+.09*g;C+=.147*d-.13*p;D=.15*e
 if(id==='lichen')mark([75,75,58],1-p)
 if(id==='peat')A+=.25*thin(l-.8,.23)
 }break
 case 'slate':case 'travertine':case 'sandstone':case 'adobe':case 'sand':case 'crepe':
 l=noise(u,v+.016*F,5,71);o=noise(u,v,12,139)
 H=.28*l+.21*d+.45*grain;A+=.12*l+.06*o+.12*F+.074*grain;R=H*.11
 if(id==='slate'){l=noise(u+.02*e,v+.025*a,7,31);H+=.44*step(l)+.35*l;A+=.12*l}
 if(id==='adobe'){A+=.13*hash(floor(f(v+.014*F)*14),9);C+=.07*F}
 if(id==='travertine'){p=step(noise(u,v,47,193)+.38*l-.735,.11);A-=.43*p;H-=p}
 if(id==='sand'){p=u*9+.7*a+.21*b;H+=2.7*s(p)+.85*c(2*p);A+=.06*s(p)}
 if(id==='crepe'){p=s(t*42);H+=.31*p+.51*noise(t,v,171,6);A+=.081*p}
 break
 case 'earth':case 'mud':case 'snow':case 'stucco':case 'lime':case 'micro':case 'clay':
 H=.59*F+.17*d+.21*e+.34*grain;A+=.18*H+.041*grain;R=.11*H
 if(id==='earth'){A+=.14*e+.12*grain;H+=.23*g}
 if(id==='mud'){p=step(.04-F,.23);H=mix(H,-.31,p);A-=.22*p;R+=.31*(.48-p)}
 if(id==='snow'){A+=.097*j;H+=.51*F;C=-.04*F}
 if(id==='stucco'){H+=.53*step(g*.5+e,.56);A+=.056*e}
 if(id==='lime')A+=.09*noise(u,w,7,44)
 if(id==='micro')A+=.084*noise(t,w,8,15)
 if(id==='clay'){p=step(g+k-.99,.13);H-=p*.42;A-=.19*p}
 break
 case 'asphalt':case 'terrazzo':case 'granite':case 'gravel':case 'dash':case 'sports':case 'cobbles':
 l={asphalt:82,terrazzo:30,granite:67,gravel:32,dash:43,sports:80,cobbles:10}[id]
 cells(u+.0015*g,v+.002*e,l,l,id==='cobbles'?.4:1)
 o=cell;r=step(gap-.135,.09);p=gap
 H=.44*r+.26*o+.29*grain;A+=r*o*.36+.077*grain-.265*(1-r);R=.137*H
 if(id==='asphalt')A+=.21*grain+.099*e
 if(id==='granite'){A+=.17*g+.12*e;C=.06*o}
 if(id==='gravel'||id==='cobbles'){H+=.71*gap;A+=.15*gap;C=.085*o}
 if(id==='sports')mark(o>.82?[207,183,108]:[44,54,66],sat((abs(o)-.74)*7)*r)
 if(id==='terrazzo'){H=.11*r+.07*g;A=1+.04*F;mark(o>.55?[173,99,61]:o>.21?[224,217,188]:o>-.27?[77,108,104]:[69,61,58],step(gap-.34,.065))}
 break
 case 'kraft':case 'news':case 'washi':case 'recycled':case 'vellum':
 l=noise(u+v,v,91,205);h=id==='washi'?31:89
 p=step(noise(u,v+u,211,h)-.64,.2)+step(noise(u-v,v,h,197)-.79,.19)
 H=.39*grain+.34*p+.14*e;A+=.065*F+.079*l+.033*g-p*(id==='washi'?-.1:.16);R=.078*H
 if(id==='recycled'){A+=.12*g;C=.085*e}
 if(id==='news')A+=.047*s(129*u)*c(129*v)
 if(id==='vellum'){A+=.23*F+.093*e;C=.095*b}
 break
 case 'card':case 'ribbed':case 'corrug':case 'slats':
 l=id==='card'?16:id==='slats'?18:id==='ribbed'?21:9
 p=c(u*l);r=step(p+.71,.23)
 H=.21*grain+1.1*r+.16*p;A+=.06*grain-.55*(1-r);R=.11*(1-r)+.04*grain
 if(id==='slats')A+=.147*noise(u,v,192,7)+.071*hash(floor(f(u+.5/l)*l),2)
 if(id==='corrug'){H=3*p+.1*g;A=1+.055*p+.04*grain}
 if(id==='card'){p=thin(s(16*u)*.35+f(v*8)-.5,.07)+thin(wave(v*8)-1,.12);A=.38+.75*p+.081*grain;H=p}
 break
 case 'brick':case 'paver':case 'block':case 'tile':case 'shingle':case 'mosaic':case 'quarry':case 'checker':case 'tactile':case 'basket':case 'parquet':
 o={brick:6,paver:8,block:5,tile:6,shingle:9,mosaic:14,quarry:4,checker:6,tactile:2,basket:4,parquet:8}[id]
 r=['brick','paver','block','tile'].includes(id)
 X=u*o;Y=v*(r?2*o:id==='shingle'?6:o)
 if(r||id==='shingle')X+=.5*(floor(Y)%2)
 l=hash(floor(X)%o,floor(Y));h=id==='basket'&&(floor(X)+floor(Y))%2
 if(h)[X,Y]=[Y,X]
 if(id==='basket')X*=4
 if(id==='parquet'){
 X=u*o+v*o;Y=v*o-u*o
 let I=floor(X),J=floor(Y);h=f((I+J)/8)>=.5
 if(h){[X,Y]=[Y,X];[I,J]=[J,I]}
 Y=(Y+I-(h?4:0))/4;l=hash(f(I/o)*o|0,floor(f(Y/2)*2))
 }
 p=min(1-wave(X),(1-wave(Y))/(r?2:id==='basket'||id==='parquet'?4:1))
 Z={brick:.079,paver:.091,block:.047,tile:.038,shingle:.037,mosaic:.113,quarry:.035,checker:.021,tactile:.021,basket:.04,parquet:.052}[id]
 m=step(p-Z,Z*1.46)
 H=(1-m)*-1.5+.12*grain;A=1+.14*l+.065*F;R=.036*l+.047*grain
 ink=[79,72,65];shade=1-m
 if(r||id==='mosaic'||id==='quarry'){ink=id==='paver'?[69,65,60]:[198,188,166];H+=.21*e+.16*grain;A+=.12*grain+.06*d}
 if(id==='tile'||id==='mosaic'){H=-1.2*(1-m)+.043*e;A=1+.18*l+.052*b;R+=.54*(1-m)}
 if(id==='checker'){if((floor(X)+floor(Y))%2)A*=.265;A+=.07*F;H=-.75*(1-m)+.04*e}
 if(id==='shingle'||id==='basket'||id==='parquet'){A+=.154*noise(h?v:u,h?u:v,196,7);ink=[50,36,28];if(id==='shingle'){H+=f(Y);A-=.21*(1-f(Y))}}
 if(id==='tactile'){l=step(.56-hypot(wave(X*6),wave(Y*6)),.17);H+=1.8*l;A+=.14*l}
 break
 case 'acoustic':case 'grip':case 'punch':case 'diamond':case 'hex':case 'knurl':case 'machined':case 'vinyl':case 'g10':
 if(id==='machined'){p=hypot(u-.5,v-.5)*170;H=.39*c(p)+.19*grain;A+=.09*s(p);R=.11*c(p)+.04*grain;break}
 if(id==='knurl'){H=.82*(wave((u+v)*23)+wave((u-v)*23));A+=.17*(H-.93);R=.09*grain;break}
 if(id==='vinyl'){cells(t,v,51,22);H=.67*gap+.24*grain;A+=.12*cell+.13*gap;R=.1*H;break}
 if(id==='g10'){p=wave(t*33);H=.23*c(92*u)*c(92*v)+.31*p;A+=.31*(p-.5)+.082*grain;R=.081*H;break}
 if(id==='hex'){
 X=u*15;Y=v*18

 X=u*15;Y=v*18;o=floor(Y)
 p=2*min(...[o-1,o,o+1].map(z=>{let dx=wave(X-.5*z)*.5,dy=abs(Y-z)*.866;return max(dx,.5*dx+.866*dy)}))
 m=step(p-.818,.136);H=.92*m+.12*g;A+=.49*m-.27;R=.093*(1-m);break
 }
 l=id==='acoustic'?32:id==='diamond'?9:id==='punch'?16:25
 Y=v*(id==='diamond'?14:l+(l%2))
 X=u*l+.5*(floor(Y)%2)
 p=wave(X);r=wave(Y)
 if(id==='diamond'){X=f(X)-.5;Y=(f(Y)-.5)*.7;p=(X+Y*(floor(v*14)%2?1:-1))*2.1;r=(X-Y*(floor(v*14)%2?1:-1))*7}
 h=hypot(p,r);m=step((id==='diamond'?.82:id==='acoustic'?.39:.64)-h,.18)
 H=(id==='diamond'||id==='grip'?1:-1)*m*(1.22-.51*h)+.13*grain;A+=.06*grain+(id==='diamond'||id==='grip'?.13:-.79)*m
 R+=.11*(1-m);break
 default:throw Error('Missing recipe '+id)
 }
 if(fx){
 // Secondary finish. Use integral periods and wrapped UVs at every boundary.
 let n0=units,x0=u*n0,y0=v*n0,px0=f(x0)-.5,py0=f(y0)-.5
 let ax=abs(px0)*2,ay=abs(py0)*2,ix=floor(x0),iy=floor(y0),tone=hash(ix,iy,75)
 let mask=0,bump=0,varnish=0,joint=0,lightness=0,z0,zz,W,band,aa,bb,delta
 const second=accent||pigment
 H*=.67;A=1+(A-1)*.78;shade*=.72
 switch(fx){
 case 'lap':case 'line':case 'diag':case 'layer':case 'drag':case 'ribbon':case 'band':case 'ripple':case 'rib':case 'growth':
 z0=fx==='lap'?noise(u+v,v-u,8,n0):fx==='drag'?noise(t,v,n0,4):fx==='ribbon'?s(x0+F*1.45):fx==='layer'?c(y0+.13*a):fx==='band'?s(y0+.63*a+.22*b):fx==='line'?noise(u,v,n0,7):fx==='diag'?s(x0+y0):fx==='growth'?c(x0+F*1.85+.3*s(v)):fx==='ripple'?s(y0+.47*b+.13*d):c(x0)
 lightness=z0*(fx==='lap'?.038:.11)
 if(accent)mask=step(z0-.48,.68)*.74
 bump=z0*(fx==='ripple'||fx==='rib'?1.12:fx==='lap'?.076:.32);varnish=z0*.093
 if(fx==='growth'){lightness-=.16*thin(z0+.9,.24);bump+=.25*noise(t,v,115,13)}
 break
 case 'sun':case 'turn':case 'swirl':case 'guilloche':case 'perlage':case 'agate':case 'eye':case 'tie':
 aa=u-.5;bb=v-.5
 if(fx==='perlage'||fx==='swirl'||fx==='tie'){aa=f(x0+.5*(iy%2))-.5;bb=py0}
 z0=hypot(aa,bb)
 if(fx==='sun')zz=s(Math.atan2(bb,aa)/pi*n0)*sat(10*min(u,v,1-u,1-v))
 if(fx==='turn')zz=c(z0*n0)
 if(fx==='perlage')zz=s(z0*13)+.48*s(z0*5)
 if(fx==='swirl')zz=s(z0*19+.63*F)
 if(fx==='tie')zz=c(z0*4+.58*F+.12*e)
 if(fx==='guilloche')zz=c(x0+1.3*c(v*4))*.5+c(y0+1.3*c(u*4))*.5
 if(fx==='agate'||fx==='eye'){
 cells(u+.022*F,v+.023*b,fx==='eye'?n0:3,fx==='eye'?3:3)
 zz=fx==='eye'?c(9*dist+.4*a)*sat(1-3*dist):s(n0*(.76*dist+.17*F)+.06*d)
 if(fx==='eye')lightness-=.24*thin(dist,.145)
 }
 if(accent)mask=step(zz-.22,.53)*.84
 lightness+=zz*.096;bump=zz*(fx==='eye'?.24:.11);varnish=.105*zz;break
 case 'fossil':case 'frost':case 'flake':case 'pebble':case 'hammer':case 'pit':case 'quill':case 'chip':case 'fracture':case 'scute':
 cells(u+.031*F/n0*6+.0015*e,v+.019*b/n0*6+.0017*d,n0,fx==='scute'?n0*2:n0,fx==='scute'?.26:.99)
 if(fx==='frost'){mask=step(cell+.23*e-.31,.4)*step(.61-dist+.16*g,.21);lightness=.19*mask;bump=.34*mask}
 if(fx==='fossil'){mask=step(cell-.29,.1)*thin(dist-.23,.13);lightness=.35*mask;bump=.35*mask}
 if(fx==='flake'){mask=step(cell-.52,.09)*step(gap-.115,.15);lightness=.22*cell+.17*mask;bump=.16*cell;varnish=cell*.15}
 if(fx==='chip'){mask=step(cell-.21,.22)*step(gap-.15,.11);lightness=.13*cell-.074*mask;bump=.37*mask}
 if(fx==='pebble'||fx==='hammer'){mask=step(cell-.52,.19)*step(gap-.14,.16);lightness=cell*.12-.18*thin(gap,.12);bump=(fx==='pebble'?1:-1)*(.53*gap+.54*step(gap-.15,.29)-.52*dist*dist)}
 if(fx==='pit'||fx==='quill'){mask=step(.205-dist,.155)*step(cell+.46,.15);lightness=mask*(fx==='pit'?-.32:-.135);bump=mask*(fx==='pit'?-.85:.83)}
 if(fx==='fracture'||fx==='scute'){mask=thin(gap,fx==='scute'?.21:.11);lightness=.063*cell-.25*mask;bump=.38*gap-.78*mask}
 break
 case 'lace':case 'fade':case 'spray':case 'fiber':case 'crust':case 'cloud':case 'oxide':case 'fleck':
 z0=noise(u,v,n0)+.63*d+.29*g+.46*b
 if(fx==='lace'){mask=thin(c((u-v+.26*a+.09*b+.03*d+.008*g)*n0),.183);lightness=-.22*mask;bump=.17*mask}
 if(fx==='spray'||fx==='fleck'){mask=step(.44*noise(u,v,n0)+.47*g+.5*k-(fx==='spray'?.64:.47),.14);lightness=-.22*mask;bump=.48*mask;varnish=.13*mask}
 if(fx==='fiber'){
 aa=noise(u+v,v,176,n0);bb=noise(u,v-u,n0,192)
 mask=sat(step(aa-.61,.21)+step(bb-.64,.23))
 lightness=(aa+bb)*.14-.063*mask;bump=.23*(aa+bb)+.34*mask
 }
 if(fx==='fade'||fx==='cloud'){mask=step(z0-.23,1.12)*.67;lightness=.133*z0;bump=.12*z0;varnish=.085*z0}
 if(fx==='crust'||fx==='oxide'){
 mask=step(z0+.21*e+.15*k-.32,.25)
 lightness=.088*z0+.072*g;bump=.59*mask+.25*e
 if(fx==='oxide'){M=mask;varnish=-.38*mask+.105*k;bump=-.86*mask+.34*(1-mask)*grain}
 }
 break
 case 'ashlar':case 'bond':case 'square':case 'plank':case 'deck':case 'lapwall':case 'kitkat':
 X=x0;Y=y0
 if(fx==='bond'||fx==='ashlar'){Y*=2;X+=fx==='bond'?(floor(Y)%2)*.5:hash(floor(Y),20)*.48+.013*e}
 if(fx==='plank'){Y=v*3+hash(ix,7)*.5+.5}
 if(fx==='kitkat')Y=v*3
 zz=fx==='deck'?1-ax:fx==='lapwall'?1-ay:min(1-wave(X),1-wave(Y))
 joint=1-step(zz-(fx==='kitkat'?.085:.043),.056)
 if(fx==='lapwall'){bump+=.83*f(y0);lightness-=.095*f(y0)}
 tone=hash(floor(X+n0)%n0,floor(Y+(fx==='plank'?3:n0*2))%(fx==='plank'?3:n0*2))
 mask=joint;lightness+=tone*.105-.39*joint;bump-=.94*joint;varnish+=.16*joint
 break
 case 'quilt':case 'tuft':case 'diamond':
 aa=wave(x0+y0);bb=wave(y0-x0)
 mask=step(max(aa,bb)-.9,.093);zz=(1-aa*aa)*(1-bb*bb)
 if(fx==='tuft'){delta=thin(hypot(aa,bb),.24);mask=max(mask,delta);bump-=1.5*delta}
 bump+=(fx==='diamond'?.45:2.65)*zz-.52*mask;lightness+=.15*zz-.19*mask
 if(fx==='diamond'&&accent)mask=((floor(x0+y0)+floor(y0-x0)+n0*2)%2)*.76+.15*mask
 break
 case 'weft':case 'cane':case 'rope':case 'waffle':case 'pucker':case 'pyramid':
 if(fx==='pyramid'){bump=2.55*(1-max(ax,ay));lightness=.19*bump-.32;break}
 if(fx==='waffle'){mask=step(max(ax,ay)-.71,.29);bump=mask*.85;lightness=.21*mask-.08;break}
 if(fx==='pucker'){bump=.51*s(x0)*c(y0)+.15*grain;mask=step(c(x0),.27)*.58;break}
 if(fx==='rope'){z0=s(x0*2+.49*s(v*4)+.35*c(y0*2));bump=.54*z0;lightness=.14*z0;mask=step(z0-.51,.45);break}
 aa=1-ax*ax;bb=1-ay*ay
 zz=(ix+iy)%2
 bump=.74*(zz?aa:bb)+.34*aa*bb
 lightness=.34*bump-.175+.034*s(7*(zz?x0:y0))
 mask=zz*.51
 if(fx==='cane'){W=min(ax,ay,abs(ax+ay-1));mask=step(W-.21,.065);bump=.9*(1-mask);lightness-=.21*mask}
 break
 case 'honey':
 zz=y0*(n0%2?(n0+1)/n0:1)
 W=1e5
 for(let row=floor(zz)-1;row<floor(zz)+2;row++){
 aa=wave(x0-row*.5)*.5;bb=abs(zz-row)*.8660254
 W=min(W,2*max(aa,.5*aa+.8660254*bb))
 }
 mask=step(W-.84,.09);bump=(item.group==='工业纹理'?-1:1)*-.92*mask;lightness=.08*W-.27*mask
 break
 case 'holes':case 'dot':case 'penny':case 'scale':
 X=wave(x0+.5*(iy%2));Y=ay
 if(n0%2)X=ax
 if(fx==='scale'){
 aa=f(y0+.31*c(x0));mask=thin(aa-.5,.071);bump=.95*aa-.39*mask;lightness=.14*aa-.29*mask
 }else{
 W=hypot(X,Y);mask=step((fx==='penny'?.91:fx==='dot'?.47:.42)-W,.11)
 if(fx==='penny')mask=1-mask
 bump=(fx==='dot'?.29:-.91)*mask;lightness=(fx==='dot'?.046:-.32)*mask}
 break
 case 'chevron':case 'stripe':case 'cross':case 'window':case 'pin':case 'plaid':case 'hound':case 'grid':
 if(fx==='chevron')mask=step(c(y0+.52*ax),.17)
 if(fx==='stripe')mask=step(c(y0),.11)
 if(fx==='pin')mask=step(ax-.86,.074)
 if(fx==='cross'||fx==='window'||fx==='grid')mask=step(max(ax,ay)-(fx==='window'?.9:fx==='cross'?.74:.63),.14)
 if(fx==='plaid')mask=sat(.46*(step(ax-.49,.07)+step(ay-.49,.07))+.2*thin(ax-.19,.09)+.2*thin(ay-.19,.09))
 if(fx==='hound'){aa=f(x0);bb=f(y0);mask=aa<.5&&bb<.5?1:aa>.5&&bb>.5?0:step(s(2*(aa-bb)),.19)}
 bump=mask*(fx==='grid'?.79:fx==='cross'?.44:.12);lightness=(fx==='grid'?-.3:-.115)*mask
 if(fx==='grid'&&accent)mask=1-mask
 break
 case 'pv':case 'trace':
 if(fx==='pv')mask=max(step(max(ax,ay)-.968,.03),.57*step(wave(x0*17)-.85,.1),step(wave(y0*2)-.96,.065))
 else{
 z0=max(abs(px0+.12),abs(py0-.1))
 mask=max(thin(z0-.19,.037),thin(z0-.34,.029),step(.102-hypot(px0-.21,py0+.24),.04))
 if(tone<0)mask=max(mask,thin(ay-.28,.051)*step(ax-.2))
 else mask=max(mask,thin(ax-.43,.05)*step(ay-.3))
 }
 bump=.22*mask;varnish=-.105*mask;break
 case 'octagon':case 'star':case 'rosette':case 'tri':case 'fan':case 'circle':case 'plus':case 'key':case 'check':case 'wave':case 'petal':case 'pinwheel':
 z0=hypot(ax,ay);zz=Math.atan2(py0,px0)/pi
 if(fx==='octagon')mask=step(ax+ay-1.44,.049)
 if(fx==='star')mask=step(.67+.244*c(zz*8)-z0,.046)
 if(fx==='rosette')mask=sat(step(.59+.22*c(zz*6)-z0,.033)-step(.275+.068*c(zz*6)-z0,.03)+thin(z0-.116,.067)+thin(z0-.931,.028))
 if(fx==='petal')mask=step(.56+.32*c(zz*4)-z0,.034)
 if(fx==='tri')mask=step(px0+py0,.03)
 if(fx==='fan')mask=step(c(hypot(px0,py0+.5)*4),.15)
 if(fx==='key')mask=step(c(max(ax,ay)*2.5),.15)
 if(fx==='circle')mask=step(abs(z0-.57)-.205,.055)
 if(fx==='plus')mask=step(.345-min(ax,ay),.037)
 if(fx==='check')mask=(ix+iy)%2
 if(fx==='wave')mask=step(c(y0+.23*c(x0)),.1)
 if(fx==='pinwheel')mask=step(s(zz*4),.12)
 joint=step(max(ax,ay)-.956,.054)
 bump=.09*mask-.76*joint;lightness=-.24*joint;varnish=.19*joint;break
 default:throw Error('Unknown finish '+fx)
 }
 H+=bump;A+=lightness;R+=varnish+.027*bump
 if(accent&&mask>0)mark(second.map(val=>val*(1+.05*grain+.06*F)),mask)
 }

 heights[i]=H
 for(let ch=0;ch<3;ch++)rgb[q+ch]=byte(mix(pigment[ch]*(A+[C,D,-C][ch]),ink[ch],shade)/255)
 orm[q]=255;orm[q+1]=byte(rough+R);orm[q+2]=byte(M)
}
const strength=relief*2.23*n/512
for(let y=0;y<n;y++)for(let x=0;x<n;x++){
 const i=(y*n+x)*3,dx=strength*(heights[y*n+(x+n-1)%n]-heights[y*n+(x+1)%n]),dy=strength*(heights[(y+1)%n*n+x]-heights[(y+n-1)%n*n+x]),z=.5/hypot(dx,dy,1)
 normal[i]=byte(.5+dx*z);normal[i+1]=byte(.5+dy*z);normal[i+2]=byte(.5+z)
}
return {color:rgb,orm,normal}
}
if(typeof module!=='undefined')module.exports=tile
