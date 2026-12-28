/* Thread, cloth and leather masks. Coordinates follow the grain of the panel.
   Edge patterns repeat in x, leaving the width of the binding independent. */
function fiberCatalog(){
 const items=[], {abs:a,min,max,floor,round,sin,cos,sqrt,exp,PI,atan2}=Math
 const tau=PI*2, sq=t=>t*t, r=(x,y)=>sqrt(x*x+y*y), c=t=>t-round(t)
 const mod=(t,n)=>t-n*floor(t/n), tri=t=>1-4*a(c(t)), sign=t=>t<0?-1:1
 const diam=(x,y)=>a(x)+a(y), box=(x,y)=>max(a(x),a(y)), polar=(x,y)=>atan2(y,x)/tau

 function seg(x,y,x0,y0,x1,y1){
  const u=x1-x0,v=y1-y0,t=min(1,max(0,((x-x0)*u+(y-y0)*v)/(u*u+v*v)))
  return r(x-x0-t*u,y-y0-t*v)
 }
 let group,mode
 function add(id,name,tags,relief,rule,n,m,make){
  const modeAtCreation=mode
  items.push({id:'fib-'+id,name,group,mode,tags:tags.split(' '),rule,relief,fn:E=>{
   const {cl,edge,bell,noise,D,F,rand}=E, softness=.48+.52*F
   const b=(d,w)=>bell(d/(w*softness)), fill=(d,w)=>1-edge(d,w,w*.36)
   const band=(x,w)=>fill(a(c(x)),w), thread=(x,w)=>b(c(x),w)
   const f=make({...E,b,fill,band,thread})
   const dx=n*(modeAtCreation==='局部'?D**.28:D)
   const dy=m*(modeAtCreation==='面内'?D:modeAtCreation==='局部'?D**.28:1)
   const ox=rand(9,3)*13,oy=rand(4,5)*17
   return (x,y)=>{
    const v=cl(f(x*dx,y*dy))
    if(v<=0)return 0
    return cl(v*(.95+.1*noise(x*73+ox,y*75+oy,41)))
   }
  }})
 }
 // A weave plan chooses the yarn crossing over its neighbour at each pick.
 group='机织组织';mode='面内'
 function draft(id,name,tags,rule,n,m,warp,wx,wy){
  add(id,name,tags,.42,rule,n,m,({b,wave})=>(x,y)=>{
   const i=round(x),j=round(y),up=warp(i,j)
   const h=b(c(x),wx),v=b(c(y),wy)
   return up?max(h*(.82+.18*wave(y)),.43*v*(1-h)):max(v*(.82+.18*wave(x)),.43*h*(1-v))
  })
 }
 draft('oxford','牛津方平纹','衬衣 双股 经纬','每两根合股，交点保留细缝。',20,16,(i,j)=>(floor(i/2)+floor(j/2))&1,.32,.32)
 draft('rep','横棱府绸','棉织 横向罗纹 细经粗纬','顺布边排细经纱，横棱按纬向校准。',27,12,(i,j)=>(i+floor(j/2))&1,.23,.47)
 draft('satin','五枚经缎','缎面 浮长 丝绸','浮线沿经向延伸，降低法线强度。',20,20,(i,j)=>mod(i+2*j,5)!==0,.39,.22)
 draft('broken','破斜纹','牛仔 错位斜纹 粗纺','斜纹每四列断开，沿裁片统一错位方向。',24,18,(i,j)=>mod(j+[0,1,2,3,1,0,3,2][mod(i,8)],4)<2,.36,.22)
 draft('point','菱形斜纹','菱格 提花 织锦','让斜线在菱角回折，四角保持相同相位。',24,24,(i,j)=>a(mod(i,8)-4)+a(mod(j,8)-4)<4,.25,.4)
 add('leno','绞纱纱罗','纱窗 透孔 纱巾',.5,'绞经绕过纬纱，透明度另按孔隙制作。',10,14,({b,thread})=>(x,y)=>{
  const u=c(x),d=.27*sin(PI*y)
  return max(b(u-d,.081),.82*b(u+d,.081),.63*thread(y,.13))
 })
 add('pique','珠地网眼','运动衫 凸粒 网眼布',.55,'小孔按行交错，小于一个纹素时减弱孔边。',15,13,({b,wave})=>(x,y)=>{
  const u=c(x+round(y)/2),v=c(y)
  return b(r(u,v*1.23)-.31,.145)*(.66+.34*wave(x*2+y))
 })
 add('waffle','蜂巢华夫格','浴巾 凹格 蜂巢织物',.68,'保留方格凹心，外框沿布边走向排列。',6,6,({b,wave})=>(x,y)=>{
  const u=a(c(x)),v=a(c(y)),h=max(u,v)
  return (.8*b(h-.42,.105)+.32*b(h-.24,.079))*(.7+.3*wave(7*min(u,v)))
 })
 add('seersucker','泡泡纱条','皱布 夏装 褶泡',.74,'平条与起皱条交替，皱幅随经纱张力变化。',5,12,({noise,wave,band})=>(x,y)=>{
  const t=band(x+.024*sin(y*3),.29)
  return t*wave(y+noise(x*4,y*.8))*.83+.17*wave(x*8)
 })
 add('ripstop','防撕裂加筋格','帐篷 尼龙 加固线',.34,'粗筋成对铺设，格内底纱减弱。',5,5,({b,wave})=>(x,y)=>{
  const u=a(c(x)),v=a(c(y))
  return max(.23*wave(x*6)*wave(y*6),b(u-.057,.036),b(v-.057,.036)*.9)
 })

 group='针织线圈'
 const knit=(u,v,b)=>b(a(c(u))-.2-.15*tri(v),.108)
 add('jersey','平针正面','针织衫 线圈 正针',.66,'针脚尖端同向，按成衣下摆校准。',12,12,({b,wave})=>(x,y)=>{
  const u=a(c(x))
  return b(c(y-1.15*u),.143)*(.7+.3*wave(x))
 })
 add('purl','反针横结','毛线 反面 珠针',.66,'横向弧结相扣，避免当作独立珠粒。',11,13,({b})=>(x,y)=>{
  const u=c(x+round(y)*.5),v=c(y)
  return b(v-.17+1.7*u*u,.158)*b(u,.46)
 })
 add('rib','双罗纹袖口','领口 弹力 罗纹',.7,'两列正针形成凸棱，伸缩方向横跨棱线。',16,12,({b,wave})=>(x,y)=>{
  const h=wave((x-.5)/4)
  return .32*h+(.22+.5*h)*b(c(y-1.1*a(c(x))),.17)
 })
 add('moss','桂花针','米粒针 正反交替 毛衣',.8,'正反针错开一列，保留颗粒间小凹口。',12,12,({b})=>(x,y)=>{
  const u=c(x),v=c(y)
  return (round(x)+round(y))&1?b(v+.1-1.1*a(u),.14):b(r(u*.76,v*1.35)-.21,.16)
 })
 add('cable-knit','交叉麻花针','绞花 毛衣 粗针',1,'交叉处按上下股遮挡，外侧留反针底。',3,3,({b,wave})=>(x,y)=>{
  const u=c(x),d=.22*sin(tau*y),s=sign(cos(tau*y))
  return max(b(u-s*d,.142)*(.68+.32*wave(y*7-3*a(u-s*d))),.59*b(u+s*d,.14),.28*b(u,.5)*wave(y*9))
 })
 add('netknit','漏针花孔','镂空 针织披肩 网针',.7,'用左右并针围住叶片形花孔。',6,5,({b,wave})=>(x,y)=>{
  const u=a(c(x+round(y)*.5)),v=c(y)
  return max(b(u-.35*sq(cos(PI*v)),.094)*(.73+.27*wave(y*6)),.39*knit(x*3,y*4,b)*b(u-.48,.15))
 })
 add('brioche','元宝针','双面针 厚针围巾 蓬松',.88,'拉长的针圈内保留细股，列间错半针。',9,7,({b})=>(x,y)=>{
  const u=c(x),v=c(y+.5*round(x))
  return max(b(r(u,v*.72)-.292,.105),.53*b(u,.12)*b(v,.33))
 })
 add('crochet','钩针扇贝花','钩花 罩衫 花簇',.78,'扇根收束，扇弧与上一行花簇相接。',5,6,({b,wave})=>(x,y)=>{
  const u=c(x+round(y)*.5),v=c(y)-.39,h=r(u,.68*v)
  return max(b(h-.51,.085),b(h-.32,.24)*wave(15*polar(u,v)))
 })
 add('bobble','爆米花针','立体球 毛线球 绒结',1.1,'球结错行分布，球面保留并股纹。',5,6,({b,wave})=>(x,y)=>{
  const u=c(x+.5*round(y)),v=c(y)
  return max(b(r(u,v),.29)*(.75+.25*wave(4*u+v*v)),.37*knit(x*3,y*2,b))
 })
 add('chevron-knit','波浪镂空针','波形下摆 花边针 织片',.73,'波峰加针，在波谷集中减针。',3,7,({b,thread,wave})=>(x,y)=>{
  const v=y+.46*cos(tau*x)
  return max(.91*thread(v,.14),.58*knit(x*7,v*2,b)*(1-wave(v)))
 })

 group='绒面与散纤'
 add('terry','毛巾卷圈','毛圈布 浴巾 绒圈',.68,'线圈随绒向略偏斜，圈心留空。',17,15,({rand,b})=>(x,y)=>{
  const i=round(x),j=round(y),v=c(y)+.13*(rand(i,j)-.5)
  return b(r(c(x)+v*(rand(i,j,2)-.5),.8*v)-.255,.11)
 })
 add('corduroy','灯芯绒沟','条绒 植绒 裤料',.78,'绒条连续，沟底短毛密度低。',12,1,({b,noise})=>(x,y)=>
  b(c(x)+.05*(noise(x,y*13)-.5),.3)*(.51+.6*noise(6*x,y*107)))
 add('felt','毡化纤维','羊毛毡 毡帽 压绒',.27,'多方向纤维交错，避免形成规则经纬。',1,1,({noise,edge})=>(x,y)=>
  edge(max(noise(9*x,63*y),noise(9*y,63*x,4),noise(7*(x+y),62*(x-y),2)),.705,.37))
 add('boucle','圈圈纱结','泰迪绒 花式纱 外套',.62,'不规则绒团以卷曲细股相连。',13,13,({vor,b,noise})=>(x,y)=>{
  const [d,e]=vor(x,y)
  return max(b(d-.24-.094*noise(6*x,6*y),.089),.47*b(e,.12))
 })
 add('flock','短绒倒伏斑','植绒 沙发 倒毛',.25,'顺手扫过的方向分组改变粗糙度。',1,1,({noise,edge})=>(x,y)=>{
  const n=noise(x*6,y*4)
  return edge(n+.32*noise(71*x+7*n,y*11),.62,.44)
 })
 add('shetland','长毛束尖','长绒 仿毛皮 毛束',.64,'沿重力方向梳毛，束尖收细。',21,7,({rand,edge,b})=>(x,y)=>{
  const i=round(x),v=mod(y+rand(i,0),1),u=c(x)-.19*v*sin(i*74+y)
  return b(u,.45-.34*v)*edge(v,.08,.18)*(1-edge(v,.89,.22))
 })
 add('tweed','粗花呢彩结','呢料 粗纺 彩点',.34,'彩纱短节叠在混纺底上，结点稀疏。',18,22,({rand,b,wave})=>(x,y)=>{
  const v=c(y+round(x)*.5)
  return max(.31*wave(x*.5+y)*wave(y*1.4),rand(round(x),round(y+round(x)*.5))<.24?b(r(c(x),v+.46*c(x)),.274):0)
 })
 add('wisp','拉丝绒梢','刷毛 毛毯 毛羽',.36,'弯曲毛束保留长短变化，避免画死高光。',1,1,({noise,edge})=>(x,y)=>{
  const u=x+.083*noise(4*x,5*y)
  return edge(noise(87*u,y*4)+.17*noise(185*u,12*y),.593,.34)
 })
 add('tuft','簇绒割圈','地毯 地垫 割绒',.74,'束根排成行，顶部向外散开。',11,12,({b,rand,wave})=>(x,y)=>{
  const u=c(x),v=c(y),d=r(u,v)
  return b(d-.29,.2)*(.44+.56*wave(7*polar(u,v)+rand(round(x),round(y))+d))
 })
 add('pilling','起球绒粒','毛球 摩擦起球 滚毛',.58,'只在接触摩擦区叠加，保留大小不同的毛球。',14,14,({vor,b,noise})=>(x,y)=>{
  const [d]=vor(x,y),w=noise(3*x,3*y)
  return b(d,.06+.22*w)*(.67+.4*noise(7*x,7*y))
 })

 group='皮革压纹'
 add('gator','鳄腹方鳞','鳄鱼皮 箱包 压花',.73,'腹鳞宽扁，鳞列在弯折区收窄。',5,8,({b,noise})=>(x,y)=>{
  const v=y+.14*noise(x*2,y*3),u=x+.42*round(v)+.15*noise(x,y*4)
  return b(box(c(u),c(v))**4,.049)*(.69+.33*noise(7*x,9*y))
 })
 add('python','蟒皮覆鳞','蛇纹 鳞片 蛇皮',.64,'鳞尖沿皮张纵向，鳞根相互遮叠。',11,10,({wave,edge})=>(x,y)=>{
  const u=c(x+.5*round(y)),v=c(y)
  return (1-edge(v+a(u)*1.49,.44,.18))*(.34+.66*wave(u))*(.83+.31*v)
 })
 add('quill','鸵鸟毛孔','毛根凸点 鸵鸟皮 皮包',.65,'保留毛根突起与偏心小孔。',8,8,({b,rand})=>(x,y)=>{
  const i=round(x),j=round(y),u=c(x)+.28*(rand(i,j)-.5),v=c(y)+.27*(rand(i,j,4)-.5)
  return b(r(u,v),.23)*(1-b(r(u-.043,v+.053),.077))
 })
 add('ray','珍珠鱼皮','魟鱼皮 珠粒皮 鲨革',.62,'中脊附近的珠粒较大，两侧收细。',18,18,({vor,b})=>(x,y)=>{
  const [d,e]=vor(x*(1-.35*b(x,3)),y)
  return b(d,.4)*(1-b(e,.07))
 })
 add('saffiano','十字压花革','交叉纹 包袋 压印',.37,'两组斜压线相交，交叉点轻微错开。',14,12,({thread,wave})=>(x,y)=>max(thread(x+y,.13),(.54+.31*wave(x))*thread(x-y,.16)))
 add('epi','水波压纹革','波纹皮 箱包 压纹',.42,'长波水平连续，短压线在波谷断开。',6,21,({noise,thread,edge})=>(x,y)=>{
  const v=y+.98*noise(x,y*.4)
  return max(thread(v,.2),.61*thread(v*2,.23)*edge(noise(x*4,y),.52,.13))
 })
 add('nappa','细褶软羊皮','纳帕革 软革 皱褶',-.32,'仅保留浅细褶，减少大面积深沟。',9,14,({vor,b,noise})=>(x,y)=>{
  const u=x+.37*noise(x*2,y*2),v=y+.2*sin(x*4)
  return max(b(vor(u,v)[1],.088),.36*b(vor(2*u,3*v)[1],.095))
 })
 add('crease','折弯皮褶','鞋面 褶线 反复弯折',-.47,'褶弧横跨鞋面弯折区，两端淡出。',1,1,({b,thread,noise})=>(x,y)=>b(r(x,y*1.55),.35)*thread(15*(y+.67*x*x)+.69*noise(7*x,11*y),.11))
 add('brogue','燕尾雕孔','布洛克 皮鞋 鞋面孔',-.85,'成对小孔夹在主孔之间，沿拼接走向铺排。',5,6,({fill})=>(x,y)=>max(fill(r(c(x),c(y)),.173),fill(r(c(x+.5),a(c(y))-.116),.079)))
 add('tooling','花瓣压皮','皮雕 压花 皮具',-.69,'花瓣轮廓压入皮面，花心单独收口。',4,4,({b})=>(x,y)=>{
  const u=c(x+.5*round(y)),v=c(y),d=r(u,v)
  return max(b(d-.27-.119*cos(6*atan2(v,u)),.04),b(d-.085,.039))
 })

 group='绗缝软包'
 add('chester','菱格拉扣','沙发 拉点 菱形软包',-.94,'扣点处褶线收拢，格心保持饱满。',3,3,({b,thread})=>(x,y)=>{
  const u=c(x+y),v=c(x-y),d=r(u,v)
  return max(b(d,.12),.65*b(min(a(u),a(v)),.054),b(d,.33)*thread(8*polar(u,v),.127))
 })
 add('puff','方格棉包','棉被 棉服 鼓包',1.07,'四周收紧，中间填充量最高。',4,5,({wave,F})=>(x,y)=>(wave(x)*wave(y))**(.32/(.5+.5*F)))
 add('channel','羽绒分仓','羽绒服 横向绗线 充绒',.93,'分仓沿横向走线，两侧留浅皱。',1,6,({noise,wave,F})=>(x,y)=>{
  const v=y+.15*noise(5*x,y),w=wave(v)
  return w**(.54/(.5+.5*F))*(.92+.32*(1-w)*(noise(77*x,y*3)-.5))
 })
 add('hex-quilt','六角绗缝','蜂窝 内衬 绗线',-.65,'相邻六边共用一条缝线。',6,3.4641,({b})=>(x,y)=>{
  const u=a(c(x)),v=a(c(y))
  return b(min(max(u,.5*u+1.5*v),max(.5-u,1-.5*u-1.5*v))-.5,.043)
 })
 add('onion','葫芦绗线','军装 内胆 曲线绗缝',-.7,'连续弧线在细腰处接近。',6,3,({thread})=>(x,y)=>thread(x-.422*cos(tau*y)*sign(cos(PI*x)),.075))
 add('shell','扇弧绗线','鱼鳞绗缝 羽绒被 贝壳',-.77,'半圆弧顶错开半个仓宽。',4,7,({b})=>(x,y)=>b(r(c(x+round(y)*.5),.55*(c(y)-.51))-.484,.047))
 add('pinch','捏褶拉花','枕套 抽点 玫瑰褶',-.88,'褶线围绕拉点轻微旋拧。',4,4,({b,thread})=>(x,y)=>{
  const u=c(x),v=c(y),d=r(u,v)
  return max(b(d,.087),thread(7*polar(u,v)+1.67*d,.134)*b(d,.34))
 })
 add('log-quilt','回框拼布','拼布 回字形 木屋格',-.5,'方框按拼条宽度递进，缝角对齐。',3,3,({b,wave})=>(x,y)=>{
  const u=c(x),v=c(y),q=box(u,v)
  return b(min(a(q-.44),a(q-.26),a(q-.09)),.03)*(.68+.32*wave((u+v)*14))
 })
 add('wedding','连环绗圈','拼被 连环图案 双环',-.62,'弧段相交位置保持单层压线。',4,4,({b})=>(x,y)=>max(b(r(c(x),c(y))-.458,.038),b(r(c(x+.5),c(y+.5))-.458,.038)))
 add('smock','抽褶蜂巢','童装 手工抽褶 胸褶',.97,'上下两行束点交替，褶量在中间释放。',9,5,({b,wave})=>(x,y)=>{
  const s=round(x)&1?1:-1
  return max(b(c(x)+s*.346*cos(PI*y),.18),.56*wave(x)*wave(y))
 })

 group='手缝与锁边';mode='沿边'
 // The repeat length is measured along the stitch line. v is across the hem.
 function seam(id,name,tags,rule,n,make){add(id,name,tags,.73,rule,n,8,make)}
 seam('saddle','斜马鞍针','皮件 斜缝 双针','针孔顺斜线两端落针。',10,({b})=>(x,y)=>b(seg(c(x),y,-.36,-.14,.36,.14),.084))
 seam('cross','十字缝','棒球 皮革 交叉针','两条线交叠处保留上下层次。',7,({b})=>(x,y)=>max(b(seg(c(x),y,-.38,-.42,.38,.42),.082),.76*b(seg(c(x),y,.38,-.42,-.38,.42),.082)))
 seam('zig','曲折缝','锯齿线 弹力缝 之字针','两边针孔交替，拉伸方向沿线。',6,({b})=>(x,y)=>b(y-.38*tri(x),.132))
 seam('blanket','毯边锁针','包边 毛毯 毯子针','横线贴边，针脚向布内延伸。',10,({b,fill})=>(x,y)=>max(b(y-.36,.064),b(c(x)-.13*y,.082)*fill(a(y),.38)))
 seam('chain','链式绣线','锁链针 辫子绣 环针','针圈前端套住下一圈根部。',6,({b})=>(x,y)=>b(r(c(x)*.56,y)-.268,.078))
 seam('feather','羽毛缝','枝叶绣 羽毛针 叶形','左右斜针交替汇入中线。',6,({b})=>(x,y)=>max(b(y,.06),b(seg(c(x+.25*sign(y)),a(y),-.31,.43,.31,0),.075)))
 seam('flatlock','绷缝包线','运动服 四针 平锁','直线限制两侧，底线跨接。',8,({b})=>(x,y)=>max(b(a(y)-.46,.069),.73*b(y-.46*tri(x),.143),.49*b(c(x),.065)*b(y,.43)))
 seam('fly','飞鸟针','缀花 飞针 Y形','叉针下方留一截固定线。',7,({b})=>(x,y)=>b(min(seg(a(c(x)),y,0,.1,.39,-.37),seg(c(x),y,0,.1,0,.4)),.079))
 seam('knot','法式结粒','小结 粒绣 结粒针','结粒沿线分开，中心保留旋入点。',9,({b,thread})=>(x,y)=>{
  const u=c(x),d=r(u,y)
  return b(d,.29)*(.49+.55*thread(5*d+polar(u,y),.268))
 })
 seam('couch','盘金钉线','绳绣 钉线绣 盘绣','短线横压绳股，按弯曲处加密。',8,({b,fill,wave})=>(x,y)=>max(.73*b(y,.145)*(.7+.3*wave(x*4+y*3)),b(c(x),.094)*fill(a(y),.278)))


 group='绳结与编带'
 seam('hawser','三股捻绳','麻绳 缆绳 搓绳','沿绳轴排捻向，外轮廓随绳股起伏。',6,({b,wave,fill})=>(x,y)=>{
  const t=x-.63*y
  return fill(a(y),.53+.05*cos(tau*t))*(.43+.55*wave(t))*(.8+.2*wave(6*t+y))
 })
 seam('braid3','三股发辫','辫绳 发束 麻花辫','左右两股交替压过中间股。',4,({b})=>(x,y)=>{
  let v=0
  for(let i=0;i<3;i++){
   const t=tau*(x+i/3),w=y-.41*sin(t)
   v=max(v,b(w,.26)*(.73+.27*cos(t)))
  }
  return v
 })
 seam('square-knot','平结串','编绳 手环 平结','外环包住中心双股，连接处留缝。',5,({b})=>(x,y)=>max(b(r(c(x),a(y)*.62-.208)-.328,.092),.67*b(a(y)-.11,.073)))
 seam('snake-knot','蛇结','挂绳 结绳 蛇腹','横向结头错位压住外圈。',7,({b})=>(x,y)=>max(b(r(c(x)*.74,a(y)-.24)-.29,.11),.65*b(c(x+y*.5),.23)*b(y,.42)))
 seam('fishtail','鱼尾编','扁绳 鱼骨编 伞绳','绳股斜向中缝，左右错半股。',9,({b,fill,wave})=>(x,y)=>fill(a(y),.59)*(.18+.8*wave(x-a(y)*1.37+(y>0?.5:0)))*(.72+.28*b(a(y)-.34,.2)))
 seam('cord-wrap','缠把绳','绑扎 缠绕 握把','缠线在两侧转向，末端单独处理。',13,({fill,wave})=>(x,y)=>fill(a(y),.51)*(.19+.79*wave(x+.48*y+.9*y*y))*(1-.83*y*y))
 mode='面内'
 add('cargo','货网绳结','渔网 网兜 菱形网',.9,'交点固定结头，孔区另接透明度。',5,5,({b,thread,wave})=>(x,y)=>{
  const u=c(x+y),v=c(x-y)
  return max(.66*thread(x+y,.077),.76*thread(x-y,.077),b(r(u,v),.215)*(.72+.28*wave(6*u)))
 })
 add('cane','八角藤编','椅面 藤席 藤网',.66,'成对经纬限制八角孔，斜藤跨过窄缝。',5,5,({b,thread})=>(x,y)=>max(.69*b(a(c(x))-.392,.057),.72*b(a(c(y))-.392,.057),thread(x+y-.5,.069),.91*thread(x-y-.5,.068)))
 add('plait','竹篾席纹','篮编 草席 扁篾',.73,'扁条交替，保留篾片纵向细纤维。',8,8,({b,wave})=>(x,y)=>{
  const u=(round(x)+round(y))&1?c(x):c(y)
  return b(u**4,.034)*(.69+.23*wave(u*5))
 })
 add('macrame','菱形花结网','挂毯 编结 流苏网',.8,'以并股斜线围成大菱形，中心挂小结。',3,3,({b})=>(x,y)=>{
  const u=c(x+y),v=c(x-y)
  return max(b(a(u)-.061,.036),.78*b(a(v)-.061,.036),b(diam(u,v)-.694,.068))
 })

 group='蕾丝与饰边';mode='沿边'
 seam('picot','齿圈花边','牙边 蕾丝 袖口','小圈根部与贴边带相接。',11,({b})=>(x,y)=>max(b(r(c(x),y-.1)-.318,.069),b(y+.19,.076)))
 seam('fringe','穗束流苏','披肩 穗子 窗帘','束头靠近缝边，末端沿重力散开。',7,({b,fill,wave})=>(x,y)=>{
  const u=c(x),v=(y+.75)*.62
  return max(b(r(u,y+.52),.15),fill(a(u),.09+.32*max(0,v))*fill(a(v-.5),.49)*(.49+.49*wave(5*u/(.46+v*v))))
 })
 seam('pompom','绒球花边','小毛球 窗帘 滚边','短绳下接绒球，球底保留毛边。',7,({b,noise})=>(x,y)=>max(b(y+.47,.071),b(c(x),.054)*b(y+.24,.25),b(r(c(x),y-.15),.342)*(.56+.5*noise(11*x,12*y))))
 seam('ruffle','荷叶边','裙边 褶边 波浪边','固定边收紧，外缘放宽并形成波浪。',6,({b,wave,edge})=>(x,y)=>{
  const u=x+.14*sin(y*4)
  return edge(y,-.53,.085)*(1-edge(y,.44+.22*cos(tau*u),.075))*(.25+.74*wave(u))
 })
 seam('pearls','串珠镶边','珠链 珍珠 珠饰','大小珠交替，珠间保留穿线。',5,({b})=>(x,y)=>max(b(r(c(x),y),.263),b(r(c(x+.5),y),.132),.29*b(y,.045)))
 seam('greek','回纹织带','回字边 提花带 织唛','回折直角与边沿平行。',5,({b})=>(x,y)=>{
  const u=c(x)
  return b(min(seg(u,y,-.5,.47,.34,.47),seg(u,y,.34,.47,.34,-.44),seg(u,y,.34,-.44,-.29,-.44),seg(u,y,-.29,-.44,-.29,.17),seg(u,y,-.29,.17,.04,.17),seg(u,y,.04,.17,.04,-.13),seg(u,y,.5,.47,.5,-.44)),.065)
 })
 seam('lace','扇叶蕾丝','花边 蕾丝裙 披肩','花扇根部对齐布边，外弧配小孔。',4,({b,thread})=>(x,y)=>{
  const u=c(x),v=(y+.51)*.55,d=r(u,v)
  return max(b(y+.51,.066),v>0?max(b(d-.443,.039),thread(18*polar(u,v),.118)*b(d-.25,.19),b(d-.21,.044)):0)
 })
 seam('ricrac','波形花带','蛇形带 波浪饰带 曲边','弯道压低织条宽度的变化。',5,({b,wave})=>(x,y)=>b(y-.34*sin(tau*x),.218)*(.69+.31*wave(x*10+y*4)))
 seam('bunting','三角牙边','旗边 牙子 锯齿边','三角尖朝向外缘，根部连成整条。',7,({edge,b})=>(x,y)=>edge(y,-.38,.08)*(1-edge(y,.56-1.9*a(c(x)),.065))*(.63+.35*b(y-.36+1.9*a(c(x)),.077)))
 seam('leaf-border','藤叶绣边','花边 叶片 绣带','叶尖朝向走线前方，两侧交错。',5,({b,fill})=>(x,y)=>{
  const u=c(x+(y>0?.25:0)),v=a(y)-.27
  return max(b(y,.052),fill(r(u*1.1,v-u*.74),.29)*(1-.79*b(v-u*.74,.044)))
 })

 group='服装格纹';mode='面内'
 function dye(id,name,tags,rule,n,m,make){add(id,name,tags,0,rule,n,m,make)}
 dye('gingham','野餐方格','维希格 衬衫 桌布','经纬染色相交处加深。',6,6,({band})=>(x,y)=>.5*(band(x,.25)+band(y,.25)))
 dye('tartan','苏格兰格','格裙 羊毛 格子呢','主格宽带与细格线分开调色。',3,3,({band,thread})=>(x,y)=>max(.41*(band(x,.19)+band(y,.19)),thread(x-.32,.035),thread(y+.32,.035),.6*thread(2*x,.033)))
 dye('hound','犬牙格','千鸟格 大衣 经典格','锯齿端保持阶梯轮廓。',5,5,({frac,band})=>(x,y)=>{
  const u=frac(x),v=frac(y)
  return (u<.5)===(v<.5)?+(u<.5):band(x-y,.25)
 })
 dye('argyle','菱格袜纹','阿盖尔 针织背心 菱纹','实菱形上叠细斜线，交点落在菱心。',4,3,({edge,thread})=>(x,y)=>max(.69*(1-edge(diam(c(x),c(y)),.5,.039)),thread(x-y,.046),thread(x+y,.046)))
 dye('glen','威尔士亲王格','格伦格 西服 小格','紧密小格与疏条组成宽窄分区。',2,2,({band})=>(x,y)=>{
  const s=t=>a(c(t))<.25?band(12*t,.22):band(6*t,.15)
  return .5*(s(x)+s(y))
 })
 dye('window','窗框格','窗格纹 正装 边框','疏格细线内留较大净面。',4,3,({thread})=>(x,y)=>max(thread(x,.046),thread(y,.039)))
 dye('chalk','粉笔条','条纹西装 粉笔纹 西裤','线条轻微断续，沿裤管顺直。',9,1,({b,noise})=>(x,y)=>b(c(x)+.045*noise(x,y*43),.089)*(.32+.77*noise(x*4,y*67)))
 dye('awning','遮阳篷条','帆布 宽窄条 海滩椅','宽色条一侧配两根窄线。',4,1,({band,thread})=>(x,y)=>max(.79*band(x,.171),thread(x-.264,.029),thread(x-.352,.029)))
 dye('ikat','经向絣纹','伊卡特 扎经染 晕边','染纱错位沿经向拉出毛边。',4,4,({noise,edge})=>(x,y)=>{
  const v=y+.36*noise(36*x,3*y)
  return 1-edge(a(diam(c(x),c(v))-.37),.123,.049)
 })
 dye('space-dye','竹节段染','空间染 段染线 彩纱','色段错开，接头沿纬向过渡。',3,19,({rand,edge,b})=>(x,y)=>{
  const j=round(y),u=x+rand(j,0)
  return b(c(y),.389)*edge(c(u),rand(round(u),j)*.45-.26,.19)
 })


 group='印染花型'
 dye('polka','错行波点','圆点 复古印花 连衣裙','相邻行错开半格，保持圆点比例。',7,7,({fill})=>(x,y)=>fill(r(c(x+round(y)*.5),c(y)),.237))
 dye('sprig','枝芽碎花','碎花 裙料 枝叶','花枝左右交替，印在布料底纹上。',5,5,({b,fill})=>(x,y)=>{
  const u=c(x+.5*round(y)),v=c(y)
  return max(b(seg(u,v,-.15,.37,.06,-.16),.025),fill(r(u-.06,v+.18),.137+.045*cos(5*atan2(v+.18,u-.06))),b(r((u-.081)*.6,v-.12+u*.5),.092),b(r((u+.12)*.59,v-.065-u*.66),.076))
 })
 dye('leopard','豹斑印花','豹纹 兽纹 斑环','斑环留开口，内部保留少量染色。',7,8,({vor,noise,b,edge})=>(x,y)=>{
  const [d,e]=vor(x+.21*noise(4*x,5*y),y+.18*noise(5*x,4*y))
  return max(.22*b(d,.25),b(e-.13,.13)*edge(noise(x*4,y*5),.34,.34))
 })
 dye('zebra','斑马纹','黑白兽纹 条斑 野性','条纹随局部弧度转向并分叉。',1,1,({noise,edge})=>(x,y)=>edge(sin(56*x+9*noise(5*x,4*y)+4*sin(7*y+6*x))+.97*noise(11*x,5*y),.54,.31))
 dye('shibori','扎染雪花','扎结染 印染 冰花','结扎中心放射，保留天然洇边。',3,3,({noise,b,wave})=>(x,y)=>{
  const u=c(x),v=c(y),d=r(u,v)+.097*noise(11*x,11*y)
  return max(b(d-.31,.067),b(d-.13,.061))*(.54+.46*wave(17*polar(u,v)+d))
 })
 dye('paisley','腰果花','佩斯利 水滴纹 方巾','弯尾顺着布面，内外两层保留间距。',4,4,({b})=>(x,y)=>{
  const u=c(x),v=c(y),d=r(u+.095-1.17*v*v,v*.69)-.228-.259*v
  return max(b(d,.032),b(d+.105,.029),b(r(u+.08,v-.16),.065))
 })
 dye('fans','青海波印花','水波纹 和服 扇纹','扇弧逐行交错，内圈依次缩小。',4,7,({b})=>(x,y)=>{
  const u=c(x+.5*round(y)),v=c(y),d=r(u,.51*(v-.5))
  return b(min(a(d-.13),a(d-.278),a(d-.426)),.028)
 })
 dye('star','四芒星散花','星光 夜空 闪星','大星错位，小点填充空隙。',5,5,({fill})=>(x,y)=>max(fill(sqrt(a(c(x)))+sqrt(a(c(y))),.585),fill(r(c(x+.5),c(y+.5)),.066)))
 dye('hearts','桃心印花','爱心 童装 睡衣','心尖向下，凹口和两瓣保持分明。',5,5,({fill})=>(x,y)=>{
  const u=a(c(x+.5*round(y))),v=c(y)
  return max(fill(r(u-.113,v+.11),.19),fill(diam(u,v*1.02),.301))
 })
 dye('block','木版菱花','木刻 版印 印花布','轮廓保留手刻缺口，格心叠小花。',4,4,({b,noise,fill})=>(x,y)=>{
  const u=a(c(x)),v=a(c(y))
  return max(b(u+v-.434,.039),fill(r(u-.112,v-.112),.098),b(r(u,v),.058))*(.47+.63*noise(23*x,25*y))
 })

 group='刺绣与贴饰';mode='局部'
 function badge(id,name,tags,rule,make,relief=.78){add(id,name,tags,relief,rule,1,1,make)}
 badge('rosette','绣花章','胸花 花朵 刺绣','花瓣缎面针沿径向排开。',({b,wave,fill})=>(x,y)=>{
  const d=r(x,y),p=polar(x,y)
  return max(b(d,.072),fill(d,.263+.113*cos(7*p*tau))*(.4+.59*wave(67*p))*(1-fill(d,.093)))
 })
 badge('shield','盾形布章','臂章 盾牌 徽章','双道绣线勾边，中心可叠独立标记。',({b,wave})=>(x,y)=>{
  const d=max(a(x)+2.5*max(0,y)**2,-y-.076*a(x),y-.092)
  return max(b(d-.294,.026)*(.61+.39*wave(7*x+39*y)),b(d-.237,.012))
 })
 badge('sun','太阳放射绣','放射纹 射线 太阳花','长短针交错，中心一圈压边。',({b,thread,wave})=>(x,y)=>{
  const p=polar(x,y),d=r(x,y)
  return max(thread(28*p,.17)*b(d-.25,.066+.069*wave(14*p)),b(d-.113,.017))
 })
 badge('laurel','月桂叶环','枝叶 花环 叶冠','叶尖沿花环外展，顶部留口。',({b,edge})=>(x,y)=>{
  const d=r(x,y),p=polar(a(x),y)+.25
  return edge(p,.064,.032)*max(b(d-.296,.011),b(r((d-.296)*.49,c(p*23+.91*a(d-.296))*.21),.037))
 })
 badge('bow','蝴蝶结贴花','缎带 领花 饰结','结心遮住两翼根部，带尾分开。',({b,fill,wave})=>(x,y)=>{
  const u=a(x)
  return max(fill(r(x,y),.079),fill(r((u-.22)*.71,y-.04+.32*u),.073+.184*u)*b(u,.48)*(.66+.34*wave(y*17)),b(seg(u,y,.043,.057,.184,.336),.047))
 })
 badge('leaf','羽状叶绣','单叶 叶脉 平绣','叶脉两侧针向对称，边缘收尖。',({b,fill,wave})=>(x,y)=>{
  const u=a(x+.14*y)
  return max(b(seg(x+.14*y,y,0,-.35,0,.383),.011),fill(u+.44*a(y)+.65*y*y,.199)*(.44+.56*wave(31*(y+.74*u))))
 })
 badge('seal','圆形绣标','圆章 包边 校服','内圈虚线与外圈密锁边分开。',({b,band,wave})=>(x,y)=>{
  const d=r(x,y),p=polar(x,y)
  return max(b(d-.319,.029)*(.53+.47*wave(76*p)),b(d-.25,.011)*band(23*p,.32))
 })
 badge('star-patch','五角星贴布','星章 布贴 星形','缝线沿五个角转折，内芯留织纹。',({b,fill,wave})=>(x,y)=>{
  const t=tau*(.1-a(c(5*(polar(x,y)+.25)))/5),d=r(x,y)*cos(t+PI*.2)
  return max(b(d-.122,.013),fill(d,.111)*(.29+.22*wave(43*x)))
 })
 badge('knot-flower','四环盘扣花','盘花 如意结 绳扣','四个绳圈交叠，结心收紧。',({b})=>(x,y)=>max(b(r(a(x)-.17,y)-.147,.021),.73*b(r(x,a(y)-.17)-.147,.025),b(r(x,y),.054)))
 badge('darn','织补针脚','补丁 织补 补洞','补线两端不齐，交叉线跨过破口。',({b,rand,edge})=>(x,y)=>{
  const u=x*17,v=y*21
  return max(b(c(u),.19)*edge(.29+.103*rand(round(u),3),a(y)+.37*a(x),.04)*edge(.25,a(x),.03),.68*b(c(v),.15)*edge(.27,a(y)+.45*a(x),.05))
 })

 group='服装结构'
 badge('button','四孔衣扣','纽扣 衬衣扣 扣眼','靠近镜头时给扣缘补实际厚度。',({b,fill})=>(x,y)=>{
  const d=r(x,y)
  return max(b(d-.267,.038),.62*fill(d,.28)*(1-fill(r(a(x)-.071,a(y)-.071),.036)))
 },1.1)
 badge('eyelet','包线气眼','鸡眼 穿绳孔 金属环','外圈有缠线，孔心另开透明。',({b,wave})=>(x,y)=>{
  const d=r(x,y)
  return max(b(d-.195,.052)*(.59+.41*wave(48*polar(x,y))),b(d-.139,.013))
 })
 badge('buttonhole','圆头扣眼','锁眼 西装 凤眼','圆头朝向受力端，另一端打枣固定。',({b,wave})=>(x,y)=>max(b(r(x+.23,y)-.079,.022),b(seg(x,a(y),-.18,.039,.264,.039),.027)*(.61+.39*wave(39*x)),b(seg(x,y,.266,-.064,.266,.064),.025)))
 badge('bar','加固套结','打枣 袋口 加固线','短密缝横压受力处，末端圆收。',({b,wave})=>(x,y)=>b(seg(x,y,-.256,0,.256,0),.083)*(.51+.48*wave(x*36+2*y)))
 badge('pocket','尖底袋明线','衬衫 胸袋 贴袋','袋口双折线，袋底沿尖角走针。',({b,band})=>(x,y)=>{
  const u=a(x),d=min(seg(u,y,.273,-.292,.273,.202),seg(u,y,.273,.202,0,.344),seg(u,y,0,-.208,.273,-.208))
  return max(b(d,.009)*band((u+y)*28,.34),b(seg(u,y,0,-.284,.273,-.284),.016))
 })
 badge('corset','交叉穿带','鞋带 束腰 背带','穿孔沿两侧排列，鞋带交替压过。',({b,fill})=>(x,y)=>{
  const v=y*6
  return fill(a(y),.376)*max(b(r(a(x)-.226,c(v)*.165)-.043,.013),b(seg(x,c(v+.5)*.167,-.206,-.082,.206,.082),.019),.7*b(seg(x,c(v+.5)*.167,.206,-.082,-.206,.082),.019))
 })
 badge('patch-x','方框交叉固缝','背带 加固 框叉缝','叉线端点落在加固框的四个角。',({b,band})=>(x,y)=>max(b(box(x,y)-.289,.011)*band(28*(x+y),.361),b(seg(a(x),a(y),0,0,.289,.289),.01)*band(35*x,.34)))
 mode='面内'
 add('knife','顺向百褶','褶裙 刀褶 百褶裙',.91,'连续倒向同一边，下摆略放宽。',8,1,({frac,b})=>(x,y)=>{
  const u=frac(x*exp(-.26*y))
  return (.18+.77*u)*(.98-.79*b(u,.115))
 })
 add('boxpleat','工字褶','箱褶 制服 反褶',.93,'两条折边对称，褶底比面料窄。',4,1,({b,fill})=>(x,y)=>{
  const u=a(c(x+.037*sin(4*y+x)))
  return max(.66*fill(u,.317),b(u-.311,.048),.41*b(u-.499,.067))
 })
 add('gather','松紧带抽皱','腰头 皱褶 蓬裙',.87,'腰部褶间距密，离开固定线后逐渐舒展。',12,1,({noise,wave,b})=>(x,y)=>{
  const u=x+.8*noise(x*.6,y*4)
  return max(wave(u)*b(y,.293),b(a(y)-.069,.015))
 })
 return items
}
if(typeof module!=='undefined')module.exports=fiberCatalog


