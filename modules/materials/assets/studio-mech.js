/* Industrial surface masks. Distances use 100 design units per nominal swatch.
   Positive relief raises the marked area. White never implies illumination. */
function mechCatalog(){
 const {abs:A,min:lo,max:hi,round:I,floor:floor,sin,cos,sqrt,atan2,PI}=Math
 const TAU=2*PI,rad=(x,y)=>sqrt(x*x+y*y),wrap=(x,p)=>x-p*I(x/p)
 // Signed distance to a rounded rectangle and a flat-sided hexagon.
 function box(x,y,w,h,r=0){
   x=A(x)-w+r; y=A(y)-h+r
   return lo(hi(x,y),0)+rad(hi(0,x),hi(0,y))-r
 }
 function hex(x,y){return hi(A(y),.8660254*A(x)+.5*A(y))}
 function seg(x,y,a,b,c,d){
   x-=a;y-=b;c-=a;d-=b
   const t=lo(1,hi(0,(x*c+y*d)/(c*c+d*d)))
   return rad(x-t*c,y-t*d)
 }
 const all='面内',spot='局部',rim='沿边',items=[]
 let group
 function add(id,name,mode,tags,relief,rule,recipe){
   items.push({id:'mec-'+id,name,group,mode,tags:tags.split(' '),rule,relief,
     fn(E){
       const {F,D,cl,smooth}=E,scale=mode===all?D:1
       const width=mode===all?1:D**.36
       const aa=1/(1.12*F)
       const S=(d,r=0)=>smooth(.5+(r*width-d)*aa)
       const L=(d,r=1)=>S(A(d),r)
       const B=(x,y,w,h,r)=>S(box(x,y,w,h,r))
       const N=(n,min=2)=>hi(min,I(n*D))
       const paint=recipe({...E,S,L,B,N,width})
       return (x,y)=>cl(paint(x*(100*scale),y*(100*scale)))
     }
   })
 }
 group='铣削刀路'
 add('face-mill','平行面铣弧',all,'面铣刀 进给 铝板',-.34,'弧心沿刀具进给方向平移，弱化接刀处',({line,noise})=>(x,y)=>{
   const v=wrap(y,25),t=x-sqrt(256-v*v)
   return (.34+.66*line(t/3.5,.19))*(.67+.33*noise(t*.2,y*.1))*(1-.6*A(v)/12.5)
 })
 add('pocket','型腔等距刀路',all,'数控 铣槽 内角',-.48,'拐角留出刀具半径，避开侧壁',({L,S})=>(x,y)=>{
   const d=box(wrap(x,50),wrap(y,50),21,18,8)
   return hi(L(d,1.45),S(d,-2)*L(wrap(d+1,4.3),.73))
 })
 add('ball-end','球刀残留脊',all,'球头铣刀 曲面加工 波峰',.38,'沿走刀方向排布细脊，按步距调密度',({smooth,F})=>(x,y)=>{
   const v=wrap(y,6),u=wrap(x+I(y/6)*1.6,4)
   return smooth((v*v+.72*u*u)/10.5/F**.45)
 })
 add('slot-feed','往复槽铣纹',all,'往返铣削 进刀 退刀',-.45,'让相邻刀带的进给方向相反',({B,L})=>(x,y)=>{
   let v=wrap(y,10),u=wrap((I(y/10)&1?-x:x)+I(y/10)*5,25)
   return B(u,v,11.5,4,4)*hi(.25,.95*L(wrap(u+.142*v*v,4.2),.8),L(A(v)-3.4,.53))
 })
 add('boring','螺旋镗纹',spot,'镗孔 螺旋进给 端面',-.32,'对准圆孔轴心，控制螺距以保留中孔',({S,line,N})=>{
   const n=N(8)
   return (x,y)=>{const r=rad(x,y)
     return S(r-46)*S(8-r)*hi(.96*line(r*n/38-atan2(y,x)/TAU,.18),.7*line((r-8)/38,.035))}
 })
 add('saw-band','带锯断面纹',all,'锯切 锯齿 断料',-.43,'顺锯带行程拉长细纹，缩小表面起伏',({noise,line})=>(x,y)=>{
   const t=y+.7*sin(.12*x)+.85*noise(.05*x,.45*y)
   return hi(line(t/6+.14*noise(.05*x,3*y),.135),.56*line((t-.5)/2.35,.21))*(.45+.55*noise(.08*x,.42*y))
 })
 group='研磨与压纹'
 add('perlage','鱼鳞圆磨纹',all,'机芯 珍珠纹 圆刷',.22,'按圆刷直径叠压，保持同排覆盖顺序',({wave,S})=>(x,y)=>{
   let j=floor(y/12.5+.5),v=y-j*12.5,u=wrap(x-j*10,20),r=rad(u,v)
   if(rad(10-A(u),v-12.5)<11.5)r=rad(10-A(u),v-12.5)
   return S(r-11.5)*(.17+.83*wave(r/3))
 })
 add('hone','珩磨交叉纹',all,'汽缸 缸套 油膜',-.26,'随缸孔展开排布，两道磨痕保留断续',({noise,line})=>(x,y)=>{
   const t=y+.17*sin(.27*x)
   return hi(line((t-.37*x)/4,.135)*(.15+.85*noise(.07*x,t-.37*x)),line((t+.37*x)/5,.148)*(.18+.82*noise(t+.37*x,.07*x)))
 })
 add('scrape','铲刮月牙斑',all,'刮研 导轨 蓄油',-.47,'在导轨接触面错列浅凹，保持平顶连片',({S,rand})=>(x,y)=>{
   let i=I(x/12.5),j=I(y/10),u=wrap(x,12.5),v=wrap(y,10)+(.5-rand(i,j))*1.6+(i&1?.38:-.38)*u
   return S(rad(u,v+4)-6.8)*S(6.2-rad(u,v+6.7))*S(A(u)-5.6)*(.57+.43*rand(i,j,41))
 })
 add('guilloche','机刻玑镂花',spot,'波玑纹 表盘 交叠花线',-.29,'围绕表盘轴心定相，保留中心标识区',({N,L,S})=>{
   const n=N(8,3)
   return (x,y)=>{const r=rad(x,y),a=n*atan2(y,x)
     return hi(L(r-46,1.1),L(r-10,.94),L(A(r-28)-15*A(sin(a)),1.08),.68*L(A(r-28)-9*A(cos(a)),.86))*S(r-48)}
 })
 add('flute','放射拉槽',spot,'太阳纹 刻槽 旋钮',-.5,'按轴心放射，槽口由内向外渐宽',({line,N,S,L})=>{
   const n=N(24,3)
   return (x,y)=>{const r=rad(x,y)
     return hi(S(11-r)*S(r-45)*line(n*atan2(y,x)/TAU,.21),L(r-8,1.3))}
 })
 add('waffle','方锥冲压纹',all,'压花 金字塔 机壳',.86,'保持方锥四面斜率一致，限制顶面亮斑',({S,smooth,F})=>(x,y)=>{
   const d=hi(A(wrap(x,12.5)),A(wrap(y,12.5)))
   return S(d-5.8)*smooth((6-d)/(4.4*F**.35))
 })
 group='握持滚花'
 add('splines','平顶直齿滚花',all,'直纹 键齿 把手',.77,'沿握柄轴线校准沟槽，留平齿顶',({S,L})=>(x,y)=>{
   const d=A(wrap(x,6.25))
   return hi(S(d-1.4),.49*S(d-2.22),.26*L(d-2.5,.34))
 })
 add('rope-knurl','绳边斜齿',rim,'斜滚花 旋盖 边圈',.81,'围绕盖缘排齿，上下各留一道止口',({D,L,S})=>(x,y)=>{
   const v=A(y)
   return hi(L(v-12,1.45),S(v-9)*L(wrap(x*D+.48*y,7),1.64))
 })
 add('pyramid-cut','截顶菱齿',all,'网纹滚花 菱面 防滑柄',.81,'限制滚花顶宽，避免深谷连成黑块',({smooth,F})=>(x,y)=>{
   const d=hi(A(wrap(x+y*.64,10)),A(wrap(x-y*.64,10)))
   return smooth((4.54-d)/(2.2*F**.4))
 })
 add('barley','麦粒握纹',all,'菱形压纹 麦穗 手柄',.68,'麦粒轴向跟随握持区，错开相邻排',({S})=>(x,y)=>{
   const u=wrap(x,10),v=wrap(y+I(x/10)*6.25,12.5)
   return S(rad(1.49*u,v)-5)*(.28+.72*(1-A(u)*.29))
 })
 add('grip-notch','指槽断齿',all,'错齿 护套 抓握',.77,'横向止滑齿错位排列，给指槽留空隙',({B})=>(x,y)=>{
   let u=wrap(x,25),v=wrap(y+I(x/25)*5,10)
   return hi(B(u,v,8,2.65,1.9),.6*B(12.5-A(u),v,1.67,3.9,1.4))
 })
 add('thumb-pad','拇指弧槽',spot,'拇指托 按钮 压槽',-.69,'弧槽限在接触垫内，不跨出按键边界',({S,L,N})=>{
   const n=N(7)
   return (x,y)=>hi(L(box(x,y,40,34,20),1.4),S(box(x,y,33,27,15))*L(wrap(y-.011*x*x,54/n),1.55))
 })
 group='防滑花板'
 // Change the long axis on adjacent tiles without changing plate spacing.
 function plate(p,stamp){return (x,y)=>{
   const a=wrap(x,p),b=wrap(y,p)
   return (I(x/p)+I(y/p))&1?stamp(b,a):stamp(a,b)
 }}
 add('rice-plate','柳叶单筋板',all,'花纹钢板 单条筋 船舶',.96,'顺板材压延方向排叶，保留筋尖渐收',({S})=>(x,y)=>{
   const j=I(y/10),u=wrap(x-12.5*j,25),v=wrap(y,10)
   return S(A(v)+u*u*.026-3.05)
 })
 add('twin-plate','双筋交替板',all,'铝板 双条筋 脚踏',.92,'双筋成对压制，邻组方向交替',({B})=>plate(100/6,(u,v)=>B(u,A(v)-2.53,6.95,1.45,1.35)))
 add('five-plate','五条筋花板',all,'五筋铝板 楼梯 踏步',.89,'整组按板宽排布，外侧短筋留边',({B})=>plate(25,(u,v)=>B(u,wrap(v,4.7),10.9-.30*A(v),1.22,1.1)))
 add('lozenge','菱框凸点板',all,'凸菱 花钢板 防滑台',1,'保持菱框相连，实心凸点置于框心',({L,S})=>(x,y)=>{
   const u=A(wrap(x,25)),v=A(wrap(y,20))
   return hi(L(.8*u+v-10,1.28),.82*S(rad(lo(u,12.5-u),lo(v,10-v))-2.47))
 })
 add('button-plate','圆台防滑板',all,'凸台 压模 地板',.89,'凸台边缘做圆角过渡，注意相邻间距',({L,S})=>(x,y)=>{
   let r=rad(wrap(x+6.25*I(y/12.5),12.5),wrap(y,12.5))
   return hi(S(r-3.25),.49*L(r-4.45,.69))
 })
 add('grater','翻边齿孔板',all,'冲齿 钢踏步 排水',1.1,'齿峰朝外，通孔另用透明或实体处理',({S,L})=>(x,y)=>{
   const u=wrap(x,20),v=wrap(y,20),r=rad(u,v)
   return hi(S(r-6.4-1.58*cos(8*atan2(v,u)))*S(3.7-r),.57*L(rad(10-A(u),10-A(v))-2.38,.72))
 })
 group='橡胶胎纹'
 add('tractor','拖拉机人字胎',all,'农机 越野 牵引',1.3,'对齐轮胎中心线，核对胎肩排泥方向',({S,L})=>(x,y)=>{
   const u=wrap(x,50),v=wrap(y-.63*A(u)+(u>0?3:-3),20)
   return S(A(u)-23)*S(1.2-A(u))*L(v,3.8+.056*A(u))
 })
 add('road-tire','公路胎排水纹',all,'汽车 纵沟 细割纹',-.93,'纵沟沿滚动方向，肩部横槽通向外侧',({L,S})=>(x,y)=>{
   const u=A(wrap(x,50)),v=wrap(y-.52*u,12.5)
   return hi(L(u-7,1.74),L(u-16,1.28),S(6-u)*L(v,1.44),.56*S(11-u)*L(A(v)-3.4,.61))
 })
 add('mud-block','越野块状胎',all,'胎块 泥地 厚胶',1.23,'在胎块之间留出泥槽，减少细纹深度',({B})=>(x,y)=>{
   const i=I(x/20),u=wrap(x,20),v=wrap(y+i*10,20)
   return B(u,v+(i&1?-.28:.28)*u,8.1,6.6,2.43)*(1-.7*B(A(u)-7,v,3,1.52,.4))
 })
 add('sipes','雪地折线割纹',all,'冬季胎 刀槽 排雪',-.8,'浅折线分布在胎块内，主排雪沟保持更深',({L,S})=>(x,y)=>{
   const u=wrap(x,25),v=wrap(y+I(x/25)*12.5,25)
   return hi(S(10.8-A(u)),S(10.98-A(v)),.63*L(wrap(v-.69*(A(wrap(u,8))-2),5),.82))
 })
 add('boot-lug','鞋底多向齿',all,'登山靴 鞋底胶 十字块',1.07,'按受力区域裁切，前掌与后跟单独定向',({B,S})=>(x,y)=>{
   const u=A(wrap(x,20)),v=A(wrap(y,20))
   return hi(B(lo(u,v),hi(u,v),3,8,1.4),S(A(10-u)+A(10-v)-4.8))
 })
 add('drain-mat','疏水胶垫',all,'排水垫 橡胶圈 孔垫',.94,'环肋间的连筋压低，保留圆心排水孔',({L})=>(x,y)=>{
   let u=wrap(x,20),v=wrap(y,20)
   return hi(L(rad(u,v)-6.35,1.99),.62*L(lo(A(u),A(v)),1.46)*(hi(A(u),A(v))>6?1:0))
 })

 group='冲孔筛板'
 function tile(p,q,stamp,shift=0){return (x,y)=>stamp(wrap(x+I(y/q)*shift,p),wrap(y,q),I(y/q))}
 add('oblong','错排腰形孔',all,'冲孔 长圆孔 筛板',-1,'顺物料流向布长孔，核对端头半径',({B})=>tile(100/3,12.5,(u,v)=>B(u,v,13.6,3.64,3.58),50/3))
 add('square-die','圆角方筛孔',all,'滤网 冲模 方孔',-1,'按筛孔宽度定桥宽，角部留冲模圆角',({B})=>tile(10,10,(u,v)=>B(u,v,3.53,3.53,1)))
 add('hex-punch','蜂窝冲孔',all,'冲网 六方孔 蜂巢',-1,'按对边距离匹配孔距，避免细桥断裂',({S})=>tile(100/7,12.5,(u,v)=>S(hex(v,u)-5.35),50/7))
 add('keyhole','葫芦挂孔',all,'钥匙孔 背挂板 挂钩',-1,'大孔朝向装入端，窄颈按固定方向校准',({S,B})=>tile(20,25,(u,v)=>hi(S(rad(u,v-3.9)-5.4),B(u,v+2,2.57,7.5,2.4))))
 add('tri-punch','对顶三角孔',all,'三角穿孔 音箱 冲压',-1,'三角尖端避开板边，保留连续横梁',({S})=>tile(10,100/6,(u,v,j)=>{v*=j&1?1:-1;return S(hi(.866*A(u)-.42*v-2.67,v-3.6,A(u)-4.24))}))
 add('satellite','梅花复合孔',all,'大小孔 透声板 音响',-.93,'将小孔排在主孔之间，保持孔桥连贯',({S})=>tile(20,20,(u,v)=>hi(S(rad(u,v)-5.52),S(rad(A(u)-7,A(v)-7)-1.94),S(rad(10-A(u),v)-1.9))))
 group='通风格栅'
 add('louvre','百叶折片',all,'风口 百叶窗 冲压舌',.97,'叶片朝排风侧渐高，侧边保留支撑',({B})=>tile(50,10,(u,v)=>B(u,v,21,3.7,2)*(.56+.115*v)))
 add('fish-gill','鳃式散热口',spot,'进气孔 弧叶 机盖',-.9,'各排开口逐渐收窄，弧口沿气流排列',({L,S,N})=>{const p=72/N(6);return (x,y)=>S(A(y)-36)*S(A(x)-32+.29*y)*L(wrap(y+.006*x*x,p),3-.04*A(x))})
 add('fan-guard','同心风扇护网',spot,'风机 圆栅 风罩',.97,'在轮毂外布同心钢丝，校正四条支撑',({S,L,N})=>{let p=34/N(5);return (x,y)=>{let r=rad(x,y);return S(r-46)*hi(S(r-12),L(wrap(r-11,p),1.27),L(A(x)-A(y),2))}})
 add('vane','旋流风道',spot,'叶轮 径向风口 旋片',-.96,'以轮毂为中心排弯叶，按旋向镜像',({S,L,N})=>{let n=N(11);return (x,y)=>{let r=rad(x,y);return hi(L(r-8,1.6),S(r-44)*S(13-r)*L(14*wrap(n*(atan2(y,x)+.023*r)/TAU,1),3.55))}})
 add('fin','散热片断桥',all,'冷排 翅片 散热器',1.12,'翅片顺风道，分段接缝交替错开',({B,L})=>tile(100/12,25,(u,v)=>hi(B(u,v,1.9,9.8,.85),.63*L(A(v)-11.47,.92)),50/12))
 add('speaker','圆形音孔阵',spot,'扬声器 面罩 听筒',-.88,'孔心收在圆边之内，缩小边缘孔径',({S,L,N})=>{let p=84/N(11);return (x,y)=>{let u=wrap(x,p),v=wrap(y,p),r=rad(x-u,y-v);return hi(L(rad(x,y)-46,1),S(rad(u,v),3.3-.042*r)*S(r-42))}})
 group='金属网片'
 add('expand','拉伸钢板网',all,'菱形网 扩张网 拉网',.96,'网孔长轴跟随拉伸工序，节点保留重叠',({L,B})=>tile(25,12.5,(u,v)=>hi(.77*L(.63*hi(0,A(u)-2)+A(v)-6.25,1.18),B(u,6.25-A(v),2,1.4,.7))))
 add('wire','编织丝网',all,'钢丝网 编织 过滤',.78,'经纬交替压叠，不把交点画成焊疤',({L})=>(x,y)=>{let u=wrap(x,10),v=wrap(y,10);if((I(x/10)+I(y/10))&1){let t=u;u=v;v=t}return hi(L(u,1.42),.73*L(v,1.42)*(1-L(u,2.7)))})
 add('weld-mesh','焊点钢筋网',all,'点焊 钢筋栅 围栏',1,'杆件相交处单独保留焊核圆斑',({L,S})=>tile(20,20,(u,v)=>hi(.52*L(u,1.52),.64*L(v,1.5),S(rad(u,v)-3.24))))
 add('crimp','轧花波纹网',all,'轧波 金属筛 粗丝',.94,'交点处波峰相扣，波距服从杆间距',({L})=>(x,y)=>hi(L(wrap(x-2*sin(.314159*y),12.5),1.56),.78*L(wrap(y+2*sin(.251327*x),10),1.39)))
 add('chain-link','勾花围网',all,'铁丝网 勾丝 护栏',.88,'菱格交点保留绞丝弯钩，注意挂网方向',({L})=>tile(20,25,(u,v)=>hi(L(u-(10-.8*A(v)),1.18),.72*L(u+(10-.8*A(v)),1.18)*(.4+.6*L(A(u)-5,3.6)))))
 add('bar-grate','承重扁钢栅',all,'格栅板 地沟盖 横杆',1.17,'主肋沿承重跨度排布，横撑低于主肋',({L})=>tile(10,25,(u,v)=>hi(L(u,1.62),.5*L(v,1.36),.72*L(A(u)-3,.51))))
 group='钣金面板'
 add('chamfer','切角舱盖',spot,'机甲 检修盖 斜角',-.79,'四角倒切，固定孔留在板框内侧',({S,L})=>(x,y)=>{x=A(x);y=A(y);return hi(L(hi(x-46,y-37,(x+y-71)*.707),1.27),S(rad(x-34,y-26),2.63),.5*L(box(x,y,28,20,4),.92))})
 add('access','内嵌拉手盖',spot,'拉环 凹把手 检修门',-.89,'把手靠开合边，给手指留出凹位',({L,B})=>(x,y)=>hi(L(box(x,y,42,40,7),1.26),B(x,y-17,25,11,5)*(1-.88*B(x,y-12,21,3,2)),.66*B(A(x)-24,y+36,9,2,1)))
 add('cross-rib','十字斜撑压筋',spot,'油桶 冲压 加强筋',1,'四条筋终止于圆角框，中心留平区',({L,B,S})=>(x,y)=>hi(L(box(x,y,43,43,7),2),B(x,y,37,37,7)*S(7-rad(x,y))*L(A(x)-A(y),3.5)))
 add('corrugate','梯形压型板',all,'彩钢板 瓦楞 波峰板',1.06,'排水坡向顺长肋，低谷加浅加强筋',({S,L})=>tile(25,25,(u,v)=>hi(S((A(u)-5)*.24),.28*L(A(u)-10,.92))))
 add('panel-grid','拼接壁板',all,'舱壁 分缝 检修板',-.77,'各板接缝对齐，短槽只放在转角',({L,B,S})=>tile(50,50,(u,v,j)=>hi(L(box(u,v,23,23,2),.97),L(v+6,1.06),B(u+12,v-16,6,1.36,.6),S(rad(A(u)-17,v+14)-1.6)),25))
 add('capsule-hatch','椭圆检修口',spot,'法兰盖 舱口 圆头门',-.82,'两端半圆连续，螺栓沿密封边排列',({S,L})=>(x,y)=>hi(L(box(x,y,45,31,30),1.47),.66*L(box(x,y,32,18,18),1.24),S(rad(A(x)-15,A(y)-24),2.75),S(rad(A(x)-38,y),2.75)))
 group='装配接缝'
 add('rivet','双排错铆',rim,'铆钉 机翼 蒙皮',.76,'沿搭接边错开钉距，避免铆钉越界',({D,S})=>(x,y)=>{let r=rad(wrap(x*D+(y<0?8:0),16),A(y)-6);return hi(S(r,2.25),.48*S(r,3.63))})
 add('piano','长排铰链',rim,'合页 钢琴铰链 转轴',1.17,'铰筒对齐转轴，分清两侧叶片',({D,B,S,L})=>(x,y)=>{let u=x*D,v=wrap(u,12);return hi(B(v,y,5.55,5,1),.5*B(v,y-(I(u/12)&1?7:-7),5.12,6,1),L(rad(wrap(u,24),A(y)-17)-2,.91))})
 add('fold','咬合折边',rim,'板缝 翻边 锁边',.85,'沿薄板边界延展，压合处降低厚度',({L,S,D})=>(x,y)=>hi(.31*L(y+2,4),L(y-4,1.65),.73*L(y+8,1.7)*S(A(wrap(x*D,24))-7)))
 add('dovetail','燕尾拼缝',rim,'榫槽 锁扣 阶梯缝',-.77,'燕尾榫宽端指向被连接件',({D,L})=>(x,y)=>{let u=A(wrap(x*D,25));return hi(L(hi(A(y)-7,A(u-6.25-.28*y)),1.2),L(y-7,1.18)*L(u,8.2),L(y+7,1.18)*L(12.5-u,8.2))})
 add('staple','骑缝搭扣',rim,'卡扣 钢夹 固定片',.88,'跨缝压住两块面板，保留夹片空心区',({D,B,S})=>(x,y)=>{let u=wrap(x*D,20);return hi(B(u,y,5,12,2)*(1-B(u,y,2.25,6,1)),.7*S(rad(u,A(y)-9),2.1))})
 add('gasket','密封压条',rim,'橡胶条 密封圈 胶边',.78,'沿门框布置并保证压条连续',({D,L})=>(x,y)=>hi(L(y,3.76),.67*L(A(y)-7.5,1.62),.55*L(rad(wrap(x*D,25),y)-4.9,.94)))

 group='焊接与铆接'
 add('spot-weld','电阻点焊',rim,'焊核 压痕 点焊枪',-.56,'焊点沿搭接区压入，边缘不过度锐化',({D,L,S})=>(x,y)=>{let r=rad(wrap(x*D,20),y);return hi(.72*S(r,4.4),L(r-6.22,.84))})
 add('stitch-weld','断续角焊',rim,'间断焊 小焊段 角缝',.82,'保留焊段间距，收弧处略微变浅',({D,B,line})=>(x,y)=>{let u=wrap(x*D,32);return B(u,y,11,4.7,4)*(.45+.55*line((u+.13*y*y)/4,.27))})
 add('weave-weld','摆动焊道',rim,'之字焊 焊波 堆焊',.91,'横摆轨迹围绕接缝，防止焊趾过宽',({D,L})=>(x,y)=>hi(.27*L(y,7.3),L(y-7*sin(.42*x*D),2.21)))
 add('plug-weld','塞焊填孔',rim,'圆焊缝 塞孔焊 焊疤',.66,'孔内留填充波纹，焊趾止于外缘',({D,S,line})=>(x,y)=>{let u=wrap(x*D,25),r=rad(u,y);return S(r,9)*(.39+.61*line(r/3.5-atan2(y,u)/TAU,.24))})
 add('blind-rivet','抽芯铆钉',spot,'拉铆钉 钉帽 断芯',.88,'让断芯孔对准铆帽中心，控制翻边高度',({L,S})=>(x,y)=>{let r=rad(x,y);return hi(.63*L(r-38,2),S(r-32)*S(9-r),.44*S(r,5))})
 add('braze','钎焊漫边',rim,'锡焊 焊锡 焊脚',.67,'焊料贴合接触线，沿边缘形成不规则弯月面',({D,noise,S,L})=>(x,y)=>{let t=A(y+2)-2-11*noise(x*D*.1,y*.08);return hi(.68*L(y+5,1.12),S(t)*(.35+.65*S(t*.29+1)))})
 group='紧固件槽口'
 function cap(slot){return e=>{const cut=slot(e);return (x,y)=>hi(.72*e.L(rad(x,y)-39,1.77),cut(x,y))}}
 add('cross-drive','十字沉头槽',spot,'螺丝 十字批头 沉孔',-.94,'槽臂止于沉头内，交点保留锥形扩口',cap(({B,S})=>(x,y)=>hi(B(lo(A(x),A(y)),hi(A(x),A(y)),5,25,1.3),S(A(x)+A(y),13))))
 add('six-lobe','内梅花防拆槽',spot,'星形螺丝 六瓣 防盗',-1,'中心防拆柱不随凹槽下陷',cap(({S})=>(x,y)=>{let r=rad(x,y);return S(r-21-4.4*cos(6*atan2(y,x)))*S(5.4-r)}))
 add('allen','内六角深孔',spot,'六方套筒 圆柱头 螺栓',-1,'六方面与螺帽同心，外圈保留倒角',cap(({S,L})=>(x,y)=>hi(S(hex(x,y),18),.42*L(hex(x,y)-22,1.42),L(rad(x,y)-34,.85))))
 add('wing','三翼槽',spot,'三叉 防拆螺丝 机壳',-.95,'三条槽臂偏置，注意装配面旋向',cap(({S,B})=>(x,y)=>hi(S(rad(x,y),8),B(x-12,y+4,14,4,1),B(.866*y-.5*x-12,4-.866*x-.5*y,14,4,1),B(-.866*y-.5*x-12,4+.866*x-.5*y,14,4,1))))
 add('spanner','双孔端面槽',spot,'蛇眼 防盗螺钉 双针',-.91,'双孔等距分布在轴心两侧',cap(({S,L})=>(x,y)=>hi(S(rad(A(x)-18,y),6.85),.43*L(rad(x,y)-28,1.2))))
 add('square-drive','方孔塞头',spot,'方榫 油塞 堵头',-.88,'方孔居中，六角外轮廓沿轴端对齐',({B,L})=>(x,y)=>hi(B(x,y,14,14,2),L(hex(x,y)-36,2),.55*L(hex(x,y)-31,1.16)))
 group='轴端零件'
 function polar(n,shape){return (x,y)=>{const r=rad(x,y),a=wrap(atan2(y,x),TAU/n);return shape(r*cos(a),r*sin(a),r,x,y)}}
 add('flange','等距法兰孔',spot,'管接盘 螺栓孔 法兰',-1,'孔心置于同一节圆，避开内外密封圈',({L,S,N})=>polar(N(8,3),(u,v,r)=>hi(S(rad(u-34,v),4.45),L(r-45,1.42),L(r-23,1.27),S(r-16))))
 add('gear','开键槽齿轮',spot,'齿圈 键槽 传动',1.21,'校正齿数与轴径，轮廓近景用实体齿',({B,S,N})=>polar(N(16,4),(u,v,r,x,y)=>hi(S(r-37),B(u-39,v,6,5-.21*(u-39),1.25))*S(13-r)*(1-B(x,y+15,4,5,1))))
 add('lock-washer','内齿止动垫圈',spot,'防松 垫片 内爪',.91,'内爪朝轴心，外圈保持平整',({S,B,N})=>polar(N(12,3),(u,v,r)=>hi(S(r-43)*S(32-r),B(u-27,v,7,4.5,1))))
 add('circlip','外卡簧',spot,'挡圈 轴卡 弹性垫片',.89,'开口朝可拆装方向，保留钳孔间隙',({L,S})=>(x,y)=>{x=A(x);let d=rad(x-13,y+31);return hi(L(rad(x,y)-36,5)*S(lo(-y,7-x)),S(d,9))*S(4-d)})
 add('bearing','滚珠轴承端面',spot,'钢珠 滚道 轴承',1,'钢珠中心位于两道滚道之间',({S,L,N})=>polar(N(10,3),(u,v,r)=>hi(.76*L(r-42,4),.76*L(r-14,4),S(rad(u-28,v),7.36))))
 add('castle','开槽六角螺母',spot,'锁紧螺母 城堡螺帽 销槽',1,'销槽指向轴心，六角平面对准扳手位',({S,L})=>(x,y)=>{let r=rad(x,y);return S(hex(x,y)-37)*S(16-r)*(1-.85*S(27-r)*L(lo(A(x),A(.5*A(x)-.866*A(y))),3.65))})
 group='管线与卡箍'
 add('hose','波纹护管',rim,'软管 波纹套 线缆',1,'波纹横跨管径，管壁沿边缘圆滑收束',({D,S,wave})=>(x,y)=>S(A(y)-10-2*wave(x*D/7))*(.29+.71*wave(x*D/7)))
 add('clamp','抱箍锁紧片',rim,'卡箍 水管 固定夹',.94,'喉箍垂直管线，压低箍带交接处',({D,B,L})=>(x,y)=>{let u=wrap(x*D,50);return hi(.53*L(y,8.5),B(u,y,5,14,1),.76*B(u,y+14,9,3,1))})
 add('cable','排线束带',rim,'排线 扎带 扎线',.78,'平行导线沿轴铺开，绑带压住整束',({D,B,L,S})=>(x,y)=>hi(.68*L(wrap(y,5),1.72)*S(A(y)-12),B(wrap(x*D,38),y,2.1,14,1)))
 add('threads','外螺纹接头',rim,'螺距 管接头 丝扣',.93,'螺纹留退刀槽，避免延伸至扳手位',({D,L,S,B})=>(x,y)=>hi(.44*L(y,9),S(A(x)-27)*S(A(y)-11)*L(wrap(x*D-.19*y,6),1.52),B(A(x)-33,y,4,14,1)))
 add('elbow','直角弯管',spot,'管线 弯头 连接管',.92,'弯管内外弧同心，端头套环贴合直管',({L,B})=>(x,y)=>hi(.74*L(rad(hi(0,x+20),hi(0,20-y))-31,8),B(x+34,y+11,4,12,1),B(x-11,y-34,12,4,1)))
 add('tee','三通管件',spot,'管道 分流 三通',1,'分支与主管连通，端口套环等宽',({B})=>(x,y)=>hi(.69*B(x,y+12,46,8,1),.69*B(x,y-13,8,25,1),B(A(x)-31,y+12,4,12,1),B(x,y-32,12,4,1)))
 group='电路连接'
 add('trace','转折走线',all,'印制板 铜线 电路板',.38,'斜接铜线平行转角，保留线间距',({L})=>(x,y)=>L(wrap(y+lo(9,hi(-9,25-A(wrap(x,100)))),8),1.28))
 add('via','过孔焊盘',all,'通孔 铜环 电路板',.49,'铜环环绕通孔，走线在孔心前结束',({L,S})=>tile(25,20,(u,v)=>hi(L(rad(u,v)-4.48,1.8),S(u+4)*L(v,1.5)),12.5))
 add('contacts','金手指触片',rim,'插槽 触点 镀金',.37,'沿插入方向留圆角导入端',({B,D})=>(x,y)=>{let u=x*D;return B(wrap(u,8),y,2.72,13+(I(u/8)&1?2:-2),1.8)})
 add('chip','方形芯片引脚',spot,'集成电路 芯片 封装',.76,'引脚分列四边，圆点标明首脚位置',({S,B,N})=>{const p=48/N(8);return (x,y)=>{let u=lo(A(x),A(y)),v=hi(A(x),A(y));return hi(.54*B(x,y,29,29,2)*S(3.4-rad(x+21,y+21)),S(u-24)*B(wrap(u+p/2,p),v-36,1.62,7,1))}})
 add('coil','方形平面线圈',spot,'电感 蚀刻 线圈',.53,'线圈保持连续，内外端点留焊盘',({L,N,S})=>{let n=N(5);return (x,y)=>{let r=hi(A(x),A(y)),t=atan2(y,x)/TAU;return hi(S(6-r)*S(r-41)*L(7*wrap(r*n/34-t,1),1.58),S(rad(x-7,y),3.6),S(rad(x-41,y),3.6))}})
 add('socket','双排针座',rim,'插针 排母 接插件',.65,'针脚对齐插座，孔距与外框同步',({D,B})=>(x,y)=>{let u=wrap(x*D,13),v=A(y)-6.5;return B(u,v,6.1,6.1,1.4)*(1-B(u,v,2.96,2.96,.75))})

 group='量具刻度'
 add('ruler','分度直尺',rim,'毫米尺 刻线 标尺',-.4,'以长刻线为起点匹配物体尺寸',({D,L,B})=>(x,y)=>{let u=x*D,j=I(u/5),h=j%10===0?12:j%5===0?9:5;return hi(L(y-11,1),B(wrap(u,5),11-y-h,.87,h))})
 add('dial','仪表扇形刻度',spot,'指针表 速度计 分度',0,'扇形缺口朝下，轴心对应指针',({N,L,S})=>{let n=N(8)*5;return (x,y)=>{let a=atan2(x,-y)*n/4.8,r=rad(x,y);return S(A(a)-n/2-.36)*hi(L(r-44,1),S(r-41)*S((I(a)%5?35:28)-r)*L(6*wrap(a,1),.98))}})
 add('encoder','码盘开窗',spot,'编码器 光栅 码盘',-1,'扇形窗口使用整数分区，内圈保留索引',({N,S,L,B})=>{let n=N(30);return (x,y)=>hi(L(rad(x,y)-35,9)*L(8*wrap(atan2(y,x)*n/TAU,1),1.95),B(x,y-18,3,5),S(rad(x,y),8))})
 add('target','同心对位靶',spot,'对心 校准 靶标',0,'交点与安装中心重合，外圈分段留白',({L,S})=>(x,y)=>{let r=rad(x,y);return hi(L(r-22,1.65),L(r-37,1.28),S(r,5),L(lo(A(x),A(y)),1.2)*S(r-47))})
 add('level','液位分段窗',spot,'仪器 油量 液位计',0,'刻度沿观察窗排布，确认上下方向',({L,B,N})=>{let p=72/N(9);return (x,y)=>hi(L(box(x,y,14,45,10),1.84),B(x,y-14,7,24,6),B(x-25,wrap(y,p),6,1.39)*B(x-25,y,9,37))})
 add('meter','阶梯电平条',spot,'音量 信号 仪器',0,'列高沿读数增大，栏间保持等距',({B,N})=>{let p=84/N(8);return (x,y)=>{let u=wrap(x+p/2,p),h=20+.36*(x-u);return B(x,y,42,42)*B(u,y-36+h,p*.34,h,.82)}})
 // Each polyline is measured in the same coordinates as the analytic masks.
 function draw(id,name,tags,rule,paths,detail,weight=2.8){
   add(id,name,spot,tags,0,rule,e=>{
     const fill=detail&&detail(e)
     return (x,y)=>{
       let d=200
       for(let j=0;j<paths.length;j++){
         const a=paths[j]
         for(let i=2;i<a.length;i+=2)d=lo(d,seg(x,y,a[i-2],a[i-1],a[i],a[i+1]))
       }
       return hi(e.S(d,weight),fill?fill(x,y):0)
     }
   })
 }
 group='导向符号'
 draw('forward','直行箭头','通行 地面 导向','箭头指向通行方向',[[0,38,0,-36],[-25,-10,0,-36,25,-10]],null,6)
 draw('turn-arrow','折向箭头','转弯 流向 右转','折点对齐实际转向位置',[[-24,38,-24,-13,34,-13],[13,-34,34,-13,13,8]],null,5)
 draw('split','分流箭头','分叉 分向 指路','两侧箭头对应实际分支',[[0,39,0,5,-32,-27],[-32,-7,-32,-27,-12,-27],[0,5,32,-27],[12,-27,32,-27,32,-7]],null,4)
 draw('return','回转箭头','返程 掉头 回路','回转口保持开敞',[[-24,35,-24,-13,-14,-27,14,-27,24,-13,24,30],[10,14,24,30,38,14]],null,4.6)
 draw('expand-arrows','双向伸缩','距离 伸展 宽度','双箭头沿可移动轴线放置',[[-41,0,41,0],[-24,-17,-41,0,-24,17],[24,-17,41,0,24,17]],null,4.5)
 draw('spin','旋转方向','旋拧 旋向 回转','确认观察面后再定旋向',[[14,-27,36,-7,40,-32]],({L,S})=>(x,y)=>L(rad(x,y)-34,3)*S(lo(x,y+8)))
 group='警示边带'
 add('chevron','连续导向尖纹',rim,'物流 传送带 箭纹',0,'尖端按输送方向布置',({D,L})=>(x,y)=>L(wrap(x*D+.72*A(y),17),4)*L(y,14))
 add('check','方格终点带',rim,'棋盘赛道 方格旗 终点',0,'方格按赛道宽度等比分配',({D,B})=>(x,y)=>B(wrap(x*D+5*I(y/5),10),y,2.5,12.5))
 add('dash','双线虚实带',rim,'停车线 车道 虚线',0,'实线侧与虚线侧需按场景定向',({D,B,L})=>(x,y)=>hi(L(y+5,2.5),B(wrap(x*D,25),y-5,7,2.5)))
 add('saw','三角警戒齿',rim,'锯齿 边界 尖角',0,'三角尖端统一指向边界一侧',({D,S,L})=>(x,y)=>hi(S(A(wrap(x*D,20))*2-y-10)*S(y-10),L(y-15,1.4)))
 add('reflector','反光块边带',rim,'车身 反光条 断块',0,'反光色块独立调节粗糙度',({D,B,L})=>(x,y)=>hi(B(wrap(x*D,30),y,11,5,1.3),L(A(y)-9,1)))
 add('warning','三角警叹号',spot,'警示 感叹号 注意',0,'置于平整可读区域，避免遮挡',({L,S,B})=>(x,y)=>hi(L(hi(.866*A(x)-.5*y-21,y-33),3),B(x,y-1,3.3,13,3),S(rad(x,y-22),4)))
 group='控制面板'
 draw('power','电源开关','开机 启动 按钮', '圆弧上方开口与竖线居中',[[0,-39,0,1]],({L,S})=>(x,y)=>L(rad(x,y-2)-32,4)*S(lo(13-A(x),y)),4)
 draw('earth','接地标识','地线 接线 端子','对齐端子，保留横线长短层级',[[0,-36,0,5],[-34,5,34,5],[-23,17,23,17],[-11,29,11,29]],null,3.6)
 draw('plus-minus','正负极','电池 极性 电极','按接线位置调整正负顺序',[[-41,0,-9,0],[-25,-16,-25,16],[10,0,40,0]],null,3.7)
 draw('flash','闪电折标','电气 电压 电力','保留闪电尖角和周围留白',[[15,-40,-24,7,2,7,-14,41,25,-7,-2,-7,15,-40]])
 draw('pause-play','播放暂停','媒体 按键 播放器','播放三角朝右，暂停双线平行',[[-37,-25,-37,25,0,0,-37,-25],[17,-25,17,25],[34,-25,34,25]],null,4)
 draw('eject','弹出按键','退盘 弹出 控制键','保持三角底边与下横线平行',[[-34,12,0,-27,34,12,-34,12],[-34,28,34,28]],null,4)
 group='包装定位'
 draw('up','向上搬运标','包装箱 朝上 运输','成对箭头朝向包装顶部',[[-35,32,35,32],[-18,20,-18,-32],[-30,-18,-18,-32,-6,-18],[18,20,18,-32],[6,-18,18,-32,30,-18]])
 draw('glass','易碎杯标','玻璃杯 易碎品 包装','杯脚朝下，杯身内保留折痕',[[-24,-34,24,-34,21,-3,10,8,-10,8,-21,-3,-24,-34],[0,8,0,34],[-16,34,16,34],[5,-33,-5,-21,4,-18,-3,-7]])
 draw('umbrella','防潮伞标','怕雨 货箱 雨伞','伞面上方留雨滴间距',[[-37,1,-30,-13,-14,-22,0,-24,14,-22,30,-13,37,1,-37,1],[0,1,0,30,-8,36,-16,30],[-28,-38,-32,-30],[2,-41,-2,-33],[32,-38,28,-30]])
 draw('crop','裁切角标','对位 印刷 裁切线','直角内侧对齐裁切边界',[],({B})=>(x,y)=>hi(B(A(x)-33,A(y)-26,11,1.85),B(A(y)-33,A(x)-26,11,1.85)))
 add('register','四色套准位',spot,'套色 印刷 对位圆',0,'每个色版分别检查象限与轮廓重合',({L,S})=>(x,y)=>hi(L(rad(x,y)-35,2),S(rad(x,y)-29)*S(-x*y)))
 add('barcode','包装条纹码',spot,'条码 标签 物流',0,'仅作非扫描示意，真实编码需单独生成',({N,B,rand})=>{let p=86/N(36);return (x,y)=>{let j=I(x/p);return B(x,y,43,28)*B(wrap(x,p),y,p*(.13+.34*rand(j,11)),A(j)%7?21:27)}})
 return items
}
if(typeof module!=='undefined')module.exports=mechCatalog


