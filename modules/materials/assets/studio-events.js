/* Surface events. Each family has four separate geometric constructions. */
'use strict'
function eventCatalog(){
 const items=[]
 const groups=[
 ['drops','血渍 · 落滴','单滴毛边 多滴相接 斜落拖尾 干滴深环','滴落 血滴','局部',.44,'主滴颜色最浓，边缘与卫星点保留材质透色'],
 ['flow','血渍 · 流挂','单线凝滴 分汊流痕 多股不等长流挂 包边下渗','流挂 重力','局部',.49,'按重力和毛细通道确定流向，末端局部堆积'],
 ['wipe','血渍 · 擦印','横向擦开 弧形抹痕 指腹拖擦 折返擦拭','擦拭 迁色','局部',.21,'浓的一端与擦净路径分离，沿受力方向断续'],
 ['soak','血渍 · 吸附','织物浸润 线迹洇色 交织渗染 折角吸色','吸附 渗色 布面','局部',.14,'让底纹穿过渗入区，微法线只留给表面残留'],
 ['mist','血渍 · 飞溅','扇面细溅 甩落点链 局部雾点 侧向飞点','飞溅 斑点','局部',.34,'区分落点大小和密度，主次有别'],
 ['clot','血渍 · 干结','龟裂结痂 剥落残斑 多层干斑 磨去中心','干涸 结痂','局部',.82,'干斑分深芯、浅渗、收缩边和零散残屑'],
 ['oil','油脂与水迹','油污擦痕 指尖油膜 润滑环 油污甩线','油迹 机油','局部',.09,'薄膜以粗糙度为主，顺接触位置控制'],
 ['water','油脂与水迹','杯底水圈 错位双圈 水垢边界 连珠水滴','水渍 潮湿 水垢','局部',.28,'水垢与水膜应有不同的光泽'],
 ['run','油脂与水迹','雨淋竖痕 缝口滴漏 玻璃流道 扇形冲刷','雨水 水道 冲刷','沿边',.23,'对齐重力方向，源头落在真正的开口'],
 ['mud','沉积与侵蚀','下沿泥斑 溅泥团块 嵌泥裂缝 泥浆龟裂','泥浆 泥块','局部',1,'厚处需调整介质，边缘保留破碎感'],
 ['rust','沉积与侵蚀','锈蚀簇 钉头锈晕 锈水拖线 边缘锈皮','锈蚀 氧化','局部',.82,'从涂层破口和积水起始，保留完好的底层'],
 ['salt','沉积与侵蚀','盐析晶点 多重潮线 粉化浮边 斑驳结霜','泛白 盐析 风化','局部',.63,'成因决定沉积边界，检查颗粒尺寸'],
 ['dust','沉积与侵蚀','斜向风积 角落压尘 掸扫残留 凹槽粉尘','积灰 落尘','沿边',.13,'与可达性和擦扫遮罩相交，密闭区不自动积尘'],
 ['burn','沉积与侵蚀','烟熏羽流 炭化裂边 火星散点 灼环','烧灼 烟熏','局部',.35,'仅按原画热损伤范围加色，焦痕不能作阴影'],
 ['scuff','使用痕迹','鞋跟弧擦 交叉擦花 宽窄擦带 折线擦痕','擦伤 摩擦','局部',-.45,'方向跟随运动轨迹，局部压亮或磨粗'],
 ['score','使用痕迹','扇状刀痕 并列细划 碎裂划线 单道深槽','深划 刮痕 刻痕','局部',-.84,'沟芯与翻起边缘分开，控制最大深度'],
 ['wear','使用痕迹','包角掉色 斑点磕边 断续磨边 双唇擦亮','磨边 掉漆','沿边',-.38,'对齐真实凸缘，再判断是否磨穿'],
 ['chip','使用痕迹','层片剥漆 鳞状破损 崩口碎块 外圈起泡','剥落 漆膜 起泡','局部',-.76,'确认涂层和基底的材质后调整金属度'],
 ['impact','使用痕迹','放射裂纹 网裂中心 星状磕痕 凹坑碎屑','磕碰 凹坑','局部',-1,'中心压痕与向外衰减的碎裂分开表现'],
 ['fold','软体压痕','牵拉扇褶 束口褶线 交叉压褶 叠压波折','褶皱 牵拉','局部',.83,'沿受力布置次级压褶，轮廓由几何表达'],
 ['ink','涂绘与印记','缺墨滚涂 干刷飞白 尖锋收笔 交叉笔触','笔触 油墨','局部',.17,'按笔势显示底材，避开受保护标识'],
 ['paint','涂绘与印记','厚涂堆脊 喷涂溢边 漆层流坠 遮蔽撕边','涂装 喷涂','沿边',.56,'按遮蔽边界与涂层厚度处理'],
 ['print','涂绘与印记','双色网点 线状网屏 错版半调 碎边印泥','网点 褪色','面内',.12,'限制在已有印刷区，近看再分辨网点'],
 ['glue','涂绘与印记','方贴胶痕 圆签残胶 封条撕痕 胶珠挤出','残胶 胶带','局部',.32,'先确定贴附范围，底色保留局部残胶'],
 ['sand','颗粒与残留','碎砂散布 冲积细沙 足迹压砂 扫帚细路','尘沙 颗粒','局部',.63,'用接触路径区分散落与压实'],
 ['flake','颗粒与残留','粉屑团块 金属碎屑 碎箔散点 毛絮缠结','残屑 碎片','面内',.78,'零散成组，保留大片空白'],
 ['moss','颗粒与残留','苔斑绒边 裂缝青苔 岩面地衣 沿边霉菌','霉菌 苔藓','局部',.84,'依据水分与材质判断位置，保持物体原有轮廓'],
 ['press','软体压痕','扣件挤压 弹带勒痕 缝孔压陷 环形压痕','压陷 勒痕','沿边',-.74,'由真实接触范围限定，不复制 AO 灰度']
 ]
 for(let [kind,group,names,tags,mode,relief,rule] of groups) names.split(' ').forEach((name,j)=>{
 const blood=group.startsWith('血渍')
 items.push({id:'fx-'+kind+'-'+(j+1),name,group,tags:[...tags.split(' '),...(blood?['血渍','血迹','blood']:[])],mode,relief,rule,blood,
 fn:({rand,noise,vor,cl,smooth,edge,line,bell,wave,frac,D,F,k})=>{
 const {sin,cos,atan2,hypot,abs,max,min,pow,floor,sqrt}=Math,pi=Math.PI,b=bell
 const spots=(x,y,scale,cut=.66)=>{let i=floor(x*scale),l=floor(y*scale),m=rand(i,l)
 if(m<cut)return 0
 let a=frac(x*scale)-.22-.56*rand(i,l,6),c=frac(y*scale)-.22-.56*rand(i,l,3)
 return b(hypot(a,c)/(.06+.19*rand(i,l,9)))*(.62+.38*m)}
 const arc=(d,v,w)=>b((d-v)/w)
 return (x,y)=>{
 const X=x*D,Y=y*D,r=hypot(x,y),t=atan2(y,x),n=noise(X*7,Y*7,1),m=noise(X*27,Y*27,9),g=noise(X*108,Y*108,6)
 const q=.048*(n-.5)+.019*(m-.5)+.008*(g-.5),u=x+q,v=y+q,R=r+q,
 f=.48*n+.33*m+.19*g,z=.58+.25*m+.17*g,thread=noise(X*6,Y*129),salt=spots(X,Y,23),
 w=.018*F,halo=(d,a)=>1-smooth(.5+(d-a)/w),blob=(d,a)=>cl(.88*halo(d,a)+.11*b(d/Math.max(.00001,a*1.25))+.12*arc(d,a,.016)),stripe=(d,a)=>b(d/a),drop=(ix,iy,sz)=>blob(hypot(u-ix,v-iy),sz),
 tail=(xx,yy,len,wd)=>max(stripe(xx+.009*sin(27*y),wd*(1.1-.41*yy))*halo(abs(yy-len*.5),len*.5),blob(hypot(xx,yy-len),wd*1.87))
 let h=0
 switch(kind){
 case 'drops':{
 let d=R+(.013*sin(15*t+3*n)+.009*cos(21*t))*D
 h=j===0?max(blob(d+.012*(g-.5),.149),salt*b(r/.32)):j===1?max(blob(hypot(u+.117,v+.061)+q*1.8,.083),blob(hypot(u-.054,v-.03)+q*1.7,.127),.81*drop(.21,.16,.029),.71*drop(-.21,.138,.042),salt*.84*b(r/.31)):j===2?max(drop(-.15,.03,.125),blob(hypot(.37*u,v+.12*x),.08-.1*x),.84*drop(.294,-.028,.041)):max(.44*blob(R,.226),arc(R,.21,.022),.79*arc(R,.172,.008)*m)
 break}
 case 'flow':
 h=j===0?max(drop(0,-.26,.1),tail(u,y+.26,.56,.026)):j===1?max(tail(u+.06,y+.33,.60,.022),tail(u-.52*y-.02,y+.127,.33,.014),.77*drop(-.06,-.3,.078)):j===2?max(...[-.26,-.119,0,.054,.25].map((a,i)=>tail(u-a,v+.3,.2+.46*rand(i,5),.013+.016*rand(i,8)))):max(halo(abs(v+.214),.037)*b(x/.42),tail(u+.12,v+.21,.47,.029),tail(u-.16,v+.21,.235,.02),.71*b((v+.19)/.113)*b(x/.35)*thread)
 break
 case 'wipe':{
 const drag=(a,c,d)=>b(c/d)*(.48+.52*noise(a*5,c*97*D))*(.24+.76*halo(abs(a+.12),.293+.17*thread))*b(a/.41)
 h=j===0?drag(u,v+.065*sin(7*x),.112)*(.4+.6*thread):j===1?drag(u,v+.99*x*x-.066,.08):j===2?max(...[-.14,-.04,.071,.162].map((a,i)=>max(drag(x-.052*i,v-a+.054*x,.038),drop(-.32+.049*i,a,.037)))):max(drag(u,v+.27*x-.05,.063),drag(-u,v-.29*x+.055,.078))
 break}
 case 'soak':{
 const bleed0=noise(5*X+5.1,6*Y-8.6,12),bleed1=noise(13*X+3.73,13*Y+4.1,49)
 const weave=noise(103*X,6*Y,21)
 const irregular=.16*(bleed0-.5)+.095*(bleed1-.5)+.63*q+.023*(thread+weave-1)+.017*(g-.5)
 const d0=min(hypot(x*1.19,y+.012)-.17,hypot(x+.137,y+.078)-.094,hypot(x-.108,y-.113)-.126,hypot(x+.048,y-.189)-.077,hypot(x-.169,y+.121)-.065)+irregular
 const rim=1-edge(d0+.017*(g-.5),.012,.066),center=1-edge(d0+.016*(m-.5),-.052,.049),fray=halo(d0+.077*(weave+thread-1),.021)
 h=j===0?max(.113*fray+.434*rim*(.72+.28*thread)+.51*center*(.56+.33*n+.11*bleed1)+.145*g*rim,.87*salt*b(r/.39)):j===1?b((y+2*q)/.129)*(.47+.34*line(X*11,.25)+.28*thread):j===2?max(b(y/.049)*b(x/.385),b(x/.072)*b(y/.39),blob(r+q*3,.17)*(.4+.6*thread)):b((abs(u+.19)+abs(v-.23))/.38)*(.4+.6*edge(f,.43,.16))
 break
 }
 case 'mist':
 h=j===0?max(drop(-.29,.0,.053),max(spots(X,Y,34,.52),spots(X*1.2,Y*1.7,13,.63))*halo(abs(y)+q*3,.165+.44*x)*b((x+.09)/.45)):j===1?max(salt*.55,spots(X,Y,14,.11)*b((y+1.46*x*x-.13)/.085),drop(.06,.12,.035)):j===2?max(spots(X,Y,58,.25),spots(X,Y,18,.77))*b(r/.28):max(spots(X*1.4,Y*3,9,.37)*b((y+.29*x)/.23),salt*.5)
 break
 case 'clot':{
 let d=vor(X*14,Y*14)[1]
 h=j===0?blob(R,.219)*edge(d,.047,.049)*z:j===1?blob(r+q*3,.228)*edge(f+.12*g,.49,.17):j===2?max(.39*drop(-.107,.078,.218),.65*drop(.017,-.103,.244),drop(.147,.09,.135)):blob(R,.252)*max(.095,edge(R+.2*f,.301,.077))
 break}
 case 'oil':h=[thread*b(v/.083)*b(u/.46),blob(hypot(u,v*.76),.16)*(.4+.6*line(R*42,.18)),arc(R,.252,.034)*z,arc(R,.236,.115)*edge(noise(t*57,R*3),.61,.13)][j];break
 case 'water':h=[arc(R,.278,.014)*z,max(arc(R,.21,.011),arc(hypot(u-.121,v-.086),.193,.022)),b((v+.068*sin(12*x))/.036)*g,max(spots(X,Y,8,.18),spots(X,Y,21,.63))][j];break
 case 'run':{
 let a=noise(X*44,Y*2),c=noise(X*14,Y*3)
 h=[edge(a,.61,.21)*c,tail(u-.048,y+.32,.61,.032)*z+b((v+.33)/.067)*c,b((x+.034*sin(y*15)+q)/.12)*(.3+.7*a),b(x/(.25+.39*y))*noise(X*68/(y+.72),Y*6)][j];break}
 case 'mud':h=[edge(v+.32*f,.37,.12),max(.67*salt,drop(.13,-.019,.184)*z,drop(-.13,.147,.083)),edge(.077,vor(X*5,Y*5)[1],.11)*z,edge(vor(X*9,Y*9)[1],.084,.05)*edge(f,.4,.11)*z][j];break
 case 'rust':h=[edge(f,.55,.095)*z,arc(r+q*3,.162,.07)*z,max(arc(R,.116,.036),b((x+q)/.08)*b((y-.23)/.19)*thread),edge(.116+q*3,abs(v),.06)*edge(m+.4*n,.59,.18)][j];break
 case 'salt':h=[spots(X,Y,35,.3)*edge(n,.37,.13),line(11*(r+q*2),.12)*b(R/.33)*z,b((v-.05*sin(12*x))/.112)*(.17+.83*g),edge(f+.18*wave(t*16),.67,.15)*b(y/.4)][j];break
 case 'dust':h=[noise(5*X,34*(Y+.54*X))*b(v/.27),b(max(abs(u+.28),abs(v-.27))/.183)*z,max(0,f-.56*line((Y+.52*x*x)*13,.29)),line((Y+q*.37)*4,.14)*f][j];break
 case 'burn':h=[b((x+.13*sin(y*7)+q*4)/(.27-.37*y))*b((y-.14)/.45)*f,edge(f+.09*g,.47,.09)*b((y+3*q)/.15),spots(X,Y,21,.65)*b(r/.4)+.46*b(R/.13),arc(R,.27,.051)*(.3+.7*m)][j];break
 case 'scuff':h=[arc(R,.36,.039)*b((t-1.9)/.7)*g,max(line((Y+X)*11,.096),line((Y-.62*X)*18,.12))*b(r/.31),max(b((v-.105)/.009),b((v+.021)/.08)*thread)*b(x/.39),b((v-.8*abs(x)+.176)/.026)*z][j];break
 case 'score':h=[line((t+.17*r)*4.1*D,.095)*b((r-.223)/.115)*z,line((Y+.27*X)*23,.102)*b(r/.235)*z,b((v+.133*sin(8*x))/.014)*edge(m,.48,.13),b((y+.42*x+.2*x*x+.19*q)/.008)*b(x/.35)][j];break
 case 'wear':h=[arc(max(abs(u),abs(v)),.28,.047)*b((x+.27)/.2)*b((y+.27)/.24),b((v+.19)/.1)*max(salt,spots(X,Y,15,.43)),b((y+q)/.023)*edge(f,.49,.19),max(b((v-.051)/.019),b((v+.051)/.017))*z][j];break
 case 'chip':{
 const [a,c]=vor((X+q)*9,Y*19)
 h=[edge(a+.18*n,.45,.078)*(.51+.49*thread)*edge(noise(6*X,13*Y),.41,.15),edge(.107,c,.095)*edge(n,.5,.094),edge(.213+q*2,r,.05)*(.41+.59*edge(c,.05,.039)),arc(a,.272,.091)*edge(n,.55,.2)][j];break}
 case 'impact':{
 let sp=arc(R,.20,.016)
 h=[line((t+.098*m)*2.56*D,.057)*b(R/.262),b(r/.208)*b(vor(X*19,Y*19)[1]/.06),blob(R-.067*wave(t*1.43),.075),max(drop(0,0,.097),salt*arc(r,.23,.14),.45*sp)][j];break}
 case 'fold':h=[line(5*(t+.3*r+q)*D,.16)*b((r-.168)/.23),line((x+q)*12*D+y*.64,.26)*b(y/.235),max(b((v+.57*u)/.049),b((u-.42*v)/.033))*b(r/.334),line((y+.095*cos(6*u)+q)*5*D,.25)*z][j];break
 case 'ink':h=[halo(abs(y),.18)*edge(f+.33*thread,.51,.12),b(v/.17)*edge(thread,.63,.12),b((v+.078*sin(7*x))/(.102-.19*x))*b(x/.41)*z,max(thread*b(y/.137),noise(X*80,Y*7)*b(u/.156))*b(r/.33)][j];break
 case 'paint':h=[wave(v*26)*halo(abs(v),.174)*(.34+.66*thread),edge(v+g*.13,.13,.32),max(edge(v,-.275,.039)*halo(v,-.143),tail(u+.16,y+.18,.44,.048),tail(u-.093,y+.19,.332,.025)),edge(v+q*4+.09*thread,0,.027)][j];break
 case 'print':h=[wave(X*32)*wave(Y*32),line(Y*37+.28*wave(X*5),.17)*z,cl(wave(23*(X+Y))*wave(19*(Y-X))+.54*wave(16*Y)*wave(20*X)),halo(max(abs(u),abs(v)),.27)*edge(g+.5*n,.41,.27)][j];break
 case 'glue':h=[arc(max(abs(u),abs(1.3*v)),.26,.065)*f,blob(R,.243)*edge(f,.48,.17),b((v+.17*x+.044*sin(21*x))/.148)*edge(thread+.33*m,.55,.11)*halo(abs(u),.27+.07*g),b((y+.034*sin(x*18)+q)/.038)*z][j];break
 case 'sand':h=[salt,edge(g+.25*wave(12*(Y+q)),.64,.14),blob(hypot(u*1.5,v),.318)*line(Y*12+abs(X)*4,.25)*z,line(27*(Y+x*x*.17),.15)*edge(f,.43,.13)][j];break
 case 'flake':h=[edge(m+.28*g,.81,.13),spots(6*X,Y,13,.43),edge(.29,abs(frac(X*22)-.5)+abs(frac(Y*22)-.5),.096)*edge(n,.53,.13),line(Y*29+2*noise(X*9,Y*4),.11)*m][j];break
 case 'moss':h=[blob(hypot(x+.22,y*.87)+q*6,.223)*(.16+.84*g),b(vor(X*3,Y*4)[1]/.125)*f,edge(noise(4*X+3,8*Y+7)+.35*f,.75,.14)*(.44+.56*wave(g*2.2))*edge(vor(38*X,41*Y)[1],.077,.051),b((v+q*3)/.14)*max(salt,edge(g,.67,.14))][j];break
 case 'press':h=[b(max(abs(u*1.31),abs(v))/.161),b((v+.03*sin(8*x))/.077),line(X*13,.241)*b((y+q*.4)/.028),b((r-.17)/.039)*z][j];break
 }
 return cl(h)
 }
 }})
 })
 return items
}
if(typeof module!=='undefined')module.exports=eventCatalog
