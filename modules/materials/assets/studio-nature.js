/* Natural surface masks. All coordinates are in texture space. */
'use strict'
function natureCatalog(){
 const items=[]
 const {abs:a,floor,round,min,max,sqrt,sin,cos,atan2,PI}=Math,T=2*PI
 const sq=x=>x*x,h=(x,y)=>sqrt(x*x+y*y),d=x=>x-round(x)
 const w=x=>.5+.5*cos(T*x),b=(x,r)=>Math.exp(-sq(x/r)),l=(x,r)=>b(d(x),r)
 const c=x=>min(1,max(0,x)),e=(x,r)=>{let t=c(.5+x/r);return t*t*(3-2*t)}
 const stagger=(x,y)=>d(x+.5*round(y))
 // Fold rays into a single sector. u points outwards and v measures distance across it.
 function sector(x,y,count){
  const t=T/count*d(atan2(y,x)*count/T),r=h(x,y)
  return [r*cos(t),r*sin(t)]
 }
 // A pair of offset, jittered rows of ellipses with variable aspect and width.
 function seed(x,y,R){
  let i=round(x+.5*round(y)),j=round(y)
  return [stagger(x,y)+.24*(R(i,j,21)-.5),d(y)+.22*(R(i,j,22)-.5),R(i,j,23)]
 }
 let group
 function add(id,name,tags,relief,rule,paint,mode='面内'){
  const family=group
  items.push({id:'nat-'+id,name,tags:tags.split(' '),group:family,mode,rule,relief,fn(E){
   const {noise:n,vor:v,rand:R,cl,D,F}=E
   const ox=R(5,17,301)*43,oy=R(-7,1,302)*67
   const f=mode==='面内'?D:sqrt(D),contrast=Math.pow(F,-.32)
   // z and p are signed warp fields at two octaves. Keep each stamp near its anchor.
   return (X,Y)=>{
    const u=X*f,t=Y*f,z=n(4*u+ox,4*t+oy,13)-.5,p=n(23*u+ox,23*t+oy,17)-.5
    const val=paint(u+.006*z,t+.004*p,z,p,n,v,R)
    return cl(.5+(cl(val)-.5)*contrast)
   }
  }})
 }
 const local='局部',along='沿边'
 group='木材切面'
 add('cathedral','山形木纹','弦切 木板 山纹',.26,'拱尖顺着木板长边排布。',(x,y,z,p,n)=>{
  let t=(y+2.8*x*x+.07*z+.012*p)*8
  return .72*l(t,.14)+.38*n(x*37,t*3)
 })
 add('knot','节疤绕纹','木结 枝节 松木',-.36,'将纹理中心落在枝条穿出处。',(x,y,z,p)=>{
  let r=h(1.6*x,y+.04*z),u=x*(1-.87*b(r,.27))
  return max(.9*b(r,.096),l(17*(r+.01*p),.17)*b(r,.25),l(16*u+z,.13)*e(r-.16,.12))
 },local)
 add('birdseye','鸟眼枫斑','鸟眼枫 木瘤 芽痕',.18,'分散小眼，避开规则板缝。',(x,y,z,p,n,v)=>{
  let r=v(x*6+z*.3,y*7)[0]
  return max(b(r,.115),.8*b(r-.25,.055),.52*l(19*x+.53*b(r,.35)+z,.18))
 })
 add('oak-ray','橡木银纹','髓射线 径切 白橡',0,'亮片横穿纵向导管，保留木底。',(x,y,z,p,n)=>e(n(6*x,(y+.28*x+.04*z)*47)+p*.24-.66,.17)*(.88+.22*p)+.19*n(54*x,4*y))
 add('ribbon','交错带纹','沙比利 桃花心 交错纹',0,'深浅交替带跟随木材纵轴。',(x,y,z,p,n)=>{
  let t=x*6+.4*z
  return .68*e(cos(T*t),.7)+.32*n(48*x+2*y*sin(T*t),y*3)
 })
 add('fiddle','琴背波纹','虎纹枫 卷曲木 吉他',.16,'让横波穿过连续的细纵丝。',(x,y,z,p,n)=>{
  let t=12*y+.48*sin(5*x)+z
  return .68*w(t)+.34*n(x*52+sin(t*T),4*y)
 })
 add('medulla','木芯放射线','原木 横断面 木髓',-.28,'以髓心为极点，控制裂线数量。',(x,y,z,p,n)=>{
  let r=h(x,y),t=atan2(y,x)/T
  return max(l(t*37+.1*p,.085)*e(n(cos(t*T)*21,sin(t*T)*21)+r-.53,.29),.41*l(13*r+z,.12),b(r,.053))
 },local)
 add('ring-pore','环孔材导管','榆木 橡木 早材',-.56,'粗孔沿早材带密集分布。',(x,y,z,p,n,v)=>{
  let t=7*(y+.1*z+.21*x*x)
  return max(l(t,.25)*e(.29-v(x*27,t*5)[0],.14),.47*l(t-.27,.072))
 })
 add('burl','树瘤旋涡','瘿木 根雕 旋花',.12,'保留不规则旋涡的尺度变化。',(x,y,z,p,n,v)=>{
  let [r,k]=v(x*3.8+z*1.4,y*2.6+p*.23)
  return .72*w(3.6*r+2*z+.24*p)+.29*b(k,.13)
 })
 add('spalt','腐朽界线','菌纹 腐木 黑线木',0,'黑色菌界只染色，保留底层纤维。',(x,y,z,p,n)=>{
  let t=n(4*x+2*z,3*y+z)+.14*p+.05*(n(76*x,21*y)-.5)
  return b(t-.52,.052)+.35*e(t-.52,.14)
 })

 group='树皮与茎秆'
 add('pine-bark','松皮纵裂','树干 纵沟 老树皮',-.88,'主裂顺干生长，横裂较浅。',(x,y,z,p,n,v)=>{
  let u=x+.085*z+.018*p
  return max(b(v(11*u,3*y)[1],.145),.46*e(n(u*40,6*y)-.57,.3))
 })
 add('birch','桦皮横斑','白桦 皮孔 树皮',-.27,'横斑沿树围展开，疏密分区。',(x,y,z,p,n,R,r)=>{
  let j=round(29*y),u=x*3+r(2,j)
  return e(.19*r(round(u),j)+.04-a(d(u)),.06)*b(d(y*29)+z*.22,.1+.19*r(5,j))+.15*n(x*5,y*21)
 })
 add('plane','悬铃木剥斑','法桐 脱皮 树干',-.28,'将脱落斑与新生表皮分层。',(x,y,z,p,n)=>{
  let s=n(6*x+1.4*z,6*y+p*.57)+.23*p
  return .28*e(s-.28,.06)+.39*e(s-.51,.05)+.33*e(s-.73,.05)
 })
 add('cork','软木颗粒','栓皮 软木塞 木屑',.41,'颗粒间夹暗隙，压制面减弱起伏。',(x,y,z,p,n,v)=>{
  let [r,k]=v(x*17+z*.6,y*21)
  return e(k-.073,.11)*(.16+.83*n(x*13+r,y*11)+.25*p)
 })
 add('palm','棕榈叶基','椰树 鳞状树干 棕树',.93,'叶基尖端顺着脱落方向排列。',(x,y,z,p,n)=>{
  let u=5*x+z*.22,t=8*y+.72*a(d(u))+.21*p
  return e(.36-a(d(t)),.12)*(.98-.97*a(d(u))-.33*d(t))+.12*n(47*x,12*y)
 })
 add('bamboo','竹节环脊','竹竿 节间 竹丝',.74,'对齐真实竹节，节点两边保留纵丝。',(x,y,z,p,n)=>{
  let t=y+.034*z+.05*x*x
  return max(b(t+.027,.018),.72*b(t-.022,.011),.44*n(x*43+z,3*y)*e(a(t)-.047,.03))
 },along)
 add('areole','仙人掌刺座','肉质茎 棱脊 仙人球',.72,'刺座沿肋峰分布，长刺另做几何。',(x,y,z,p)=>{
  let u=5*x+.16*z,t=8*y+round(u)*.46,r=h(d(u),d(t)*.66)
  return max(.45*w(u),b(r,.13),.82*b(r-.17,.046))
 })
 add('reed','芦苇鞘痕','茎节 草秆 禾草',-.32,'斜向叶鞘在茎节附近收拢。',(x,y,z,p,n)=>{
  let u=d(4*x+.13*z),t=y*3+u*1.8+.85*u*u
  return max(l(t,.067),.7*b(a(u)-.49,.03),.39*n(62*x,2*y)*w(t))
 })
 add('root','气根分叉','树根 攀援 藤根',.96,'根系由上向下分叉，主根略粗。',(x,y,z,p)=>{
  let u=x+.063*z+.008*p,s=.018+.022*max(0,.32-y)
  return max(b(u,s),b(u-.62*(y+.3),s*.56)*e(y+.3,.05),b(u+.48*(y+.18),s*.6)*e(y+.18,.06),b(u-.17*(y-.02),s*.57)*e(y-.02,.05))
 },local)
 add('resin','树脂挂滴','琥珀 松脂 树液',.91,'沿重力方向拉长，滴端保留鼓包。',(x,y,z,p,n,v,R)=>{
  let u=5*x,j=round(u),t=y-.63*(R(6,j)-.5),r=d(u)+.23*z
  return max(b(h(r,3*t),.29),b(r,.09+.1*R(3,j))*e(-t,.03)*e(t+.36,.19))
 },local)

 group='岩层与石材'
 add('strata','砂岩层理','砂岩 沉积岩 岩壁',.41,'层带跟随沉积面起伏。',(x,y,z,p,n)=>{
  let t=y+.045*z+.013*p
  return .62*n(1.4*x,t*37)+.49*l(t*8,.12)
 })
 add('fold','片麻岩褶皱','变质岩 褶曲 石带',.3,'压褶处保留细密暗带。',(x,y,z,p,n)=>w(y*6+1.55*sin(7*x+z*2+y*4)+.29*p)*(.86+.32*z))
 add('slate','板岩劈理','页岩 薄片 岩板',-.68,'片缝顺着石板的剥离方向。',(x,y,z,p,n,v)=>{
  let t=y+.21*x+.04*z
  return max(b(v(3*x,t*15)[1],.094),e(n(7*x,36*t)-.61,.12)*.55)
 })
 add('travertine','洞石带孔','石灰华 石灰岩 孔洞',-.94,'凹孔在沉积带内成簇。',(x,y,z,p,n,v)=>e(.32-v(18*x,26*y+z)[0]+.2*p,.14)*e(n(3*x,8*y)+.4*z-.38,.28)+.22*n(x,28*y))
 add('granite','花岗岩晶斑','长石 黑云母 麻石',.21,'颗粒多级混合，磨面压低起伏。',(x,y,z,p,n,v)=>{
  let s=n(29*x,32*y)+.46*p
  return .45*e(s-.38,.07)+.55*e(s-.71,.12)+.23*b(v(13*x,14*y)[0],.28)
 })
 add('breccia','角砾胶结','碎石 角砾岩 岩屑',.43,'棱角碎块之间露出胶结物。',(x,y,z,p,n,v)=>{
  let [r,g]=v(6*x+p*.19,6*y+z*.19)
  return e(g-.15,.07)*(.83+.39*z-.25*r)+.32*b(g,.036)
 })
 add('vesicle','火山气孔','浮石 熔岩 多孔玄武岩',-1.13,'大孔之间穿插细小气泡。',(x,y,z,p,n,v)=>max(e(.23+z*.22-v(8*x,8*y)[0],.09),.81*b(v(27*x,28*y)[0],.2)))
 add('karst','溶蚀沟槽','喀斯特 石灰岩 水蚀',-.9,'顺坡延伸，深沟两侧留缓肩。',(x,y,z,p,n)=>b(n(x*13+2*z+.48*p,y*3)-.5,.13)*(.8+.45*z))
 add('marble','大理石乱脉','云石 石纹 矿脉',0,'主脉周围带出断续细纹。',(x,y,z,p,n)=>{
  let t=n(3*x+z+p*.29,3*y+2*z)+.14*p
  return max(b(t-.52,.052),.53*b(t-.68,.037),.44*b(t-.52,.21))
 })
 add('basalt','玄武岩柱端','柱状节理 六角石 岩柱',-.92,'依柱端大小调整缝宽。',(x,y,z,p,n,v,R)=>{
  let u=x*6+.17*z,t=y*6+.17*p
  let f=(x,y)=>max(a(d(x)),.5*a(d(x))+.866*1.732*a(d(y/1.732)))
  return e(min(f(u,t),f(u+.5,t+.866))-.441,.08)+.19*z
 })

 group='矿物与宝石'
 add('agate','玛瑙同心带','玉髓 缠丝 宝石',0,'沿晶洞外缘逐层包裹。',(x,y,z,p,n)=>{
  let t=h(x+.11*z,y*1.28+.02*p)*11
  return .41*w(t)+.38*n(t*2,1)+.38*l(t-.27,.064)
 },local)
 add('malachite','孔雀石眼','铜矿 眼状矿纹 绿矿',0,'多个斑眼彼此挤压。',(x,y,z,p,n,v)=>{
  let r=v(3*x+.24*z,3*y+.12*p)[0]
  return .58*w(r*5)+.42*w(r*2.4)
 })
 add('quartz','水晶棱柱','石英 晶簇 晶面',.82,'晶面保持平整，尖端方向错开。',(x,y,z,p,n,v,R)=>{
  let u=6*x,i=round(u),t=d(y*2+R(i,4)),s=d(u),j=t+.38-.45*a(s)
  return e(j,.03)*e(.42-a(s),.04)*(.45+.31*(s>0)+.22*(j<.13))
 })
 add('pyrite','黄铁矿方晶','立方晶 黄铁矿 矿石',.91,'方晶面保留交替条纹。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(x*7,y*7,R),k=max(a(u),a(t))
  return e(.23+.16*r-k,.042)*(.42+.32*(a(u)>a(t))+.28*w(5*(r>.5?u:t)))
 })
 add('mica','云母闪片','片晶 花岗石 亮片',.29,'利用片状分布控制光泽。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(x*12,y*16,R)
  return e(.13+.21*r-a(t+(.7-r)*u)-.33*a(u),.06)*(.52+.48*r)
 })
 add('rutile','发晶针束','金红石 针晶 水晶',0,'针束包裹在晶体内部。',(x,y,z,p,n)=>max(l((x+.38*y)*11,.053)*e(n(x*17,2*y)-.35,.21),l((x-.69*y)*8,.043)*e(n(x*15,y*6)-.47,.2)))
 add('geode','晶洞内壁','紫晶洞 空腔 晶簇',.88,'碎晶只沿空腔内壁聚集。',(x,y,z,p,n,v)=>{
  let r=h(x,y*1.15)+.13*z+.028*p
  return max(b(r-.41,.022),b(r-.314,.089)*e(v(24*x,24*y)[1]-.065,.1))
 },local)
 add('jade','玉石飘花','翡翠 玉髓 色根',0,'色根随云絮聚散，压低表面起伏。',(x,y,z,p,n)=>e(n(6*x+3*z,3*y+z)+.34*z+.24*p-.59,.24)*(.92+.3*p))
 add('opal','蛋白石碎彩','欧泊 火彩 宝石',0,'碎彩作为分区遮罩，另设角度响应。',(x,y,z,p,n,v)=>{
  let [r,g]=v(x*11+z,y*15+p*.28)
  return e(n(x*5,y*4)+.1*p-.42,.22)*e(g-.04,.08)*(.56+.46*w(r*.67))
 })
 add('stalactite','钟乳石流帘','钙华 石幔 洞穴',.84,'层叠垂幔朝重力方向展开。',(x,y,z,p,n)=>{
  let u=x*9+z,t=y*4-.68*w(u)-z
  return .51*w(u)+.52*l(t,.18)
 })

 group='沙土与地貌'
 add('dune','沙丘脊线','沙漠 风成 沙脊',.82,'统一背风陡坡的朝向。',(x,y,z,p)=>{let t=d(5*y+1.4*z+.07*p);return t<.28?(t+.5)/.78:(.5-t)/.22})
 add('ripple','潮滩沙波','滩涂 沙纹 浅滩',.54,'分叉波纹沿潮流转折。',(x,y,z,p,n)=>.76*w(y*16+1.4*n(3*x,6*y)+.21*p)+.25*n(x*55,y*57))
 add('clay','干泥翘边','泥裂 干涸 黏土',.73,'突出泥片卷边，裂隙处留暗。',(x,y,z,p,n,v)=>{
  let g=v(5*x+.37*z,5*y+.22*p)[1]
  return e(g-.055,.06)*(.25+.78*b(g-.111,.11)+.32*p)
 })
 add('loam','团粒壤土','田土 土块 耕地',.93,'土团中夹杂疏松细粒。',(x,y,z,p,n,v)=>max(b(v(14*x+z,14*y)[0],.33)*e(z+.21,.26),.66*n(x*45,y*48)*e(p+.13,.22)))
 add('gravel','河床卵石','砾石 鹅卵石 河滩',1.06,'卵石之间留砂砾缝。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(7*x+z*.18,9*y,R)
  return sqrt(c(1-sq(h(u,t+.44*u*(r-.5))/(.25+.21*r))))
 })
 add('saltpan','盐滩棱边','盐碱地 盐壳 盐湖',.64,'交汇处堆积更厚的结晶。',(x,y,z,p,n,v)=>{
  let [r,g]=v(x*4+p*.1,y*4+z*.23)
  return b(g,.093+.1*r)*(.73+.55*p)+.24*e(n(x*64,y*59)-.65,.09)
 })
 add('terrace','梯田等高线','山坡 等高 地形',.69,'田埂围绕坡面高程展开。',(x,y,z,p,n)=>{
  let t=(y+.72*z+.065*p)*7
  return .74*l(t,.11)+.29*(d(t)+.5)
 })
 add('furrow','翻耕垄沟','农田 犁沟 土垄',1.13,'顺耕作方向铺开，打散土块边界。',(x,y,z,p,n)=>e(w(8*x+.34*z+.17*p)-.49,.31)*(.75+.42*p)+.2*n(x*36,y*29))
 add('rill','雨蚀冲沟','冲刷 坡面 水道',-.98,'支沟沿坡面汇入主沟。',(x,y,z,p,n)=>{
  let u=x+.16*z+.032*p
  return max(b(u,.033),b(d(6*(y-a(u)*1.4+z*.16)),.075)*b(u,.31))
 },local)
 add('crater','撞击环坑','陨石坑 月表 火山口',.88,'外圈堆积喷出物，坑底留空。',(x,y,z,p,n)=>{
  let r=h(x,y)+.054*z+.018*p,t=atan2(y,x)
  return max(b(r-.236,.038),b(r-.26,.129)*e(n(27*cos(t),27*sin(t))-.53,.3)*e(r-.23,.04))
 },local)

 group='水面与水迹'
 add('caustic','水底焦散','泳池 折射 水光',0,'用于照明遮罩，保持底面法线。',(x,y,z,p,n,v)=>{
  let [r,g]=v(x*6+.52*sin(12*y)+z*.7,y*6+.38*sin(15*x)+z*.53)
  return b(g,.107)*(.74+.49*r)+.38*b(g,.32)
 })
 add('drop','落水涟漪','雨滴 同心波 水环',.43,'从落点向外逐渐衰减。',(x,y,z,p)=>{
  let r=h(x,y)+.005*z
  return w(r*12-2*r*r)*b(r-.148,.29)
 },local)
 add('crosswave','交叠波场','干涉 水面 双波源',.34,'两处波源处于同一水面。',(x,y,z)=>sq(.5*cos(61*h(x-.23,y))+.5*cos(61*h(x+.23,y)+z)))
 add('foam','浪花泡沫','海浪 白沫 泡膜',.46,'泡膜聚在浪尖，保留大小气孔。',(x,y,z,p,n,v)=>{
  let g=v(x*12+z,14*y)[1]
  return e(z+.34*p+.08,.22)*max(b(g,.14),.66*b(v(x*38,y*36)[1],.087))
 })
 add('meniscus','贴壁弯月面','水边 液面 液膜',.53,'对准容器内壁接触线。',(x,y,z,p)=>{let t=y+.04*z+.009*p;return max(b(t,.024),e(t,.017)*.64*b(t,.138))},along)
 add('surf','浪花前缘','沙滩 海岸 潮沫',.37,'泡沫在水线内侧断续展开。',(x,y,z,p,n,v)=>{
  let t=y+.32*z+.067*p+.071*sin(13*x)
  return max(b(t,.023),e(t,.04)*b(t,.22)*e(.18-v(x*22,24*y)[1]+p*.34,.16))
 },along)
 add('droplet','凝露水珠','冷凝 露水 水滴',1.05,'水珠中间鼓起，向边缘收紧。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(10*x,10*y,R)
  return c(1-sq(h(u,t)/(.075+.27*r*r)))**.31
 })
 add('waterfall','瀑布流丝','瀑布 水帘 急流',.45,'细丝在下落方向分束。',(x,y,z,p,n)=>e(n(27*x+z*.8,3*y)+.31*z-.48,.16)*(.54+.55*n(71*x+y,6*y)))
 add('whirlpool','水面旋流','涡流 漩涡 河面',.4,'旋臂围绕中心收拢。',(x,y,z,p)=>{
  let r=h(x,y)
  return l(r*8+atan2(y,x)*5/T+.29*z,.19)*b(r-.234,.24)
 },local)
 add('wake','船尾波','船迹 尾流 航道',.52,'尖端朝船头，波列向后展开。',(x,y,z,p,n)=>{
  let u=y+.39,t=a(x)-.48*u+.018*z
  return e(u,.06)*b(t,.088)*(.36+.64*w(16*(u+.85*t)+.28*p))
 },local)

 group='冰霜与积雪'
 add('snowflake','六枝雪晶','雪花 冰晶 霜花',.64,'单枚晶体可用于近景特写。',(x,y)=>{
  let [u,t]=sector(x,y,6),v=a(t)
  return max(b(v,.012)*e(.421-u,.026),b(d((u-1.21*v)*9),.094)*e(.405-u-v*.47,.02)*e(.129-v,.033))
 },local)
 add('frost','窗霜羽枝','玻璃 冰花 树挂',.56,'羽枝从低温边缘向内生长。',(x,y,z,p,n)=>{
  let u=d(4*x+1.2*y+.34*z),v=y+.3*z
  return max(b(u,.06),l(19*v-2.85*a(u)+p*.29,.14)*e(.38-a(u)+p*.23,.12))
 })
 add('icicle','冰挂尖锥','冰柱 屋檐 冰凌',1.2,'尖锥向下，外轮廓另配几何。',(x,y,z,p,n,v,R)=>{
  let u=x*8,t=(y+.32)/(.26+.54*R(round(u),2))
  return e(t,.05)*c((1-t)*1.5-3.4*a(d(u)+.083*z))**.43
 },along)
 add('glacier','冰川裂隙','冰隙 冰原 冰河',-1.1,'裂隙在受拉带成排展开。',(x,y,z,p,n)=>{
  let t=y*8+z+.31*p+1.36*x*x
  return b(d(t),.071+.12*n(x*7,round(t)))*e(n(x*4,round(t))-.29,.16)
 })
 add('pack','浮冰断片','冰排 海冰 冰块',.72,'浮冰块之间保留开阔水道。',(x,y,z,p,n,v)=>{
  let [r,g]=v(x*4+z*.24,y*5+p*.1)
  return e(g-.15-z*.23,.05)*e(z+.29,.16)*(.86+.19*p)
 })
 add('ice-air','封冻气泡','湖冰 气柱 冰泡',0,'气泡在透明冰层内部叠放。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(4*x,11*y,R),s=h(u,t*.86)
  return max(.53*b(s,.23),b(s-.19-r*.14,.046))*e(n(6*x,3*y)-.34,.21)
 })
 add('snowbank','檐边积雪','积雪 雪檐 覆雪',1.21,'积雪在朝上的边缘连成厚带。',(x,y,z,p,n)=>e(.11+.19*z+.098*p-a(y+.057*z),.08)*(.92+.25*p),along)
 add('sastrugi','风蚀雪脊','风吹雪 雪垄 风积',.83,'梭形脊线顺强风延伸。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(x*2.3,y*11+z*.74,R)
  return b(t-u*u*.91,.08+.25*(u+.5))*e(.43-a(u),.19)
 })
 add('hoar','针状白霜','白霜 霜针 冻雾',.61,'针晶成簇，底层保留空隙。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(8*x,8*y,R),[s,q]=sector(u,t,7)
  return b(q,.048)*e(.23+.19*r-s,.09)
 })
 add('blackice','冰面放射裂','冰湖 冰裂 破冰',-.57,'裂线从承压中心向外延伸。',(x,y,z,p,n)=>{
  let r=h(x,y),s=atan2(y,x)/T
  return max(l(s*11+z*.97+p*.19,.058),l(r*6+z*.31,.049)*e(n(8*x,7*y)-.4,.2))*b(r,.47)
 },local)

 group='叶片与植被'
 add('pinnate','羽状叶脉','叶筋 树叶 侧脉',.41,'主脉顺叶柄，次脉逐渐收细。',(x,y,z,p)=>{
  let u=a(x+.03*z)
  return max(b(u,.014),l((y+.64*u+.68*u*u+.011*p)*9,.087)*b(u,.32))
 },local)
 add('lotus','荷叶辐脉','莲叶 叶脉 荷塘',.42,'以叶柄着生点为放射中心。',(x,y,z,p,n,v)=>{
  let s=atan2(y,x)/T,r=h(x,y)
  return max(l(s*19+.37*z,.1),.45*b(v(20*x,20*y)[1],.11))*e(.47-r,.04)
 },local)
 add('grass','草叶平行脉','禾本科 细脉 草茎',.32,'由叶基到叶尖平行延伸。',(x,y,z,p,n)=>{
  let u=x*7+z*.35
  return max(l(u,.11),.62*l(u*4,.17),.29*n(x*72,y*4))
 })
 add('fern','蕨叶羽片','蕨类 羽叶 林下',.49,'沿中轴交替排布小叶片。',(x,y,z,p)=>{
  let u=a(x),t=y+.42*u+u*u*.26
  return max(b(x,.014),b(d(10*t+.36*(x>0)),.31)*e(.34+.46*y-.6*y*y+.028*z-u,.09))
 },local)
 add('monstera','龟背竹裂孔','天南星科 叶孔 热带',-.5,'裂孔顺叶脉排列，镂空另接透明度。',(x,y,z,p)=>{
  let u=a(x+.023*z),t=d(6*(y+.51*u)+.42*(x<0))
  return max(e(.16-h(u-.139,t*.47)*2,.04),e(u-.23,.05)*b(t,.124))
 },local)
 add('ginkgo','银杏扇脉','扇叶 叉状 叶脉',.38,'叶脉从叶柄分叉至扇缘。',(x,y,z,p)=>{
  let r=h(x,y-.32),t=atan2(x,.32-y)
  return e(.73-r,.04)*e(1.19-a(t),.02)*max(l(6*t+.24*z,.1),l(12*t+.48*z,.14)*e(r-.34,.04))
 },local)
 add('reticle','网状细脉','叶肉 叶脉 细胞',.34,'主网内部再铺细小支脉。',(x,y,z,p,n,v)=>max(b(v(8*x+z,9*y)[1],.098),.57*b(v(28*x+p,31*y)[1],.12)))
 add('lichen','地衣轮斑','岩生地衣 树衣 斑块',.46,'边缘浅裂，中心保留裸露区。',(x,y,z,p,n,v)=>{
  let r=v(3*x+z*.5+p*.32,3*y+z*.24)[0]
  return max(b(r-.32,.072),.48*e(.31-r,.06))*(.88+.37*p)
 })
 add('moss','绒苔团簇','苔藓 青苔 潮湿',.87,'短绒团在潮湿区聚集。',(x,y,z,p,n,v)=>e(z+.47*p+.04,.28)*(.28+.81*b(v(31*x,33*y)[0],.46)))
 add('ivy','藤蔓对叶','常春藤 蔓生 叶片',.54,'让茎蔓顺攀爬路线起伏。',(x,y,z,p)=>{
  let u=x-.14*sin(y*8),v=d(5*y+1.23*a(u)+.5*(u>0))
  return max(b(u,.012),e(.31-a(v)-sq((a(u)-.136)*4),.075))
 },local)

 group='花果与种子'
 add('citrus','柑橘油胞','橙皮 柚皮 油腺',-.46,'小油胞夹在起伏果皮间。',(x,y,z,p,n,v)=>{
  let r=v(21*x,21*y)[0]
  return b(r,.19)+.46*b(r-.29,.079)+.16*z
 })
 add('melon','哈密瓜网纹','甜瓜 瓜皮 果皮',.63,'网纹隆起，交界处略增厚。',(x,y,z,p,n,v)=>b(v(x*10+z+.55*p,y*7+p*.56)[1],.125)*(.96+.38*p))
 add('strawberry','草莓籽窝','瘦果 草莓 果粒',-.62,'籽窝围住凸起的小籽。',(x,y,z,p,n,v,R)=>{
  let [u,t]=seed(9*x,7*y,R)
  return b(h(u*1.36,t)-.22,.092)
 })
 add('pineapple','菠萝果眼','凤梨 果眼 鳞状',.83,'斜向相连的果眼中留出芽点。',(x,y,z,p)=>{
  let u=d(4*x+6*y),t=d(4*x-6*y)
  return max(e(.44-max(a(u),a(t)),.1)*(.82+.38*(u-t))*e(h(u,t)-.19,.08),b(h(u,t),.09))
 })
 add('slice','柑橘瓣膜','橙子 横切面 果肉',.37,'瓣膜延伸到外皮内侧。',(x,y,z,p,n,v)=>{
  let [u,t]=sector(x,y,10),r=h(x,y)
  return max(b(r-.417,.026),e(.411-r,.02)*max(b(t+.009*z,.01),b(r,.065),.37*b(v(34*u,63*t)[1],.13)))
 },local)
 add('sunflower','葵花籽盘','葵花 向日葵 螺旋',.72,'籽粒按两组螺旋交织。',(x,y,z,p)=>{
  let s=atan2(y,x)/T,r=h(x,y)
  return e(.463-r,.025)*b(h(d(13*s+8*r),d(21*s-12*r)),.358)
 },local)
 add('kiwi','猕猴桃籽环','奇异果 果心 种子',.23,'深色种子围绕浅色髓心。',(x,y,z,p,n,v,R)=>{
  let t=atan2(y,x)*27/T,r=h(x,y)
  return max(b(h(d(t),10*(r-.21-.09*R(round(t),6))),.256),.41*l(t,.13)*b(r-.28,.11))
 },local)
 add('pomegranate','石榴籽粒','浆果 果粒 果肉',.88,'籽粒挤压处保留薄膜。',(x,y,z,p,n,v)=>{
  let [r,g]=v(x*9+z*.28,y*7+.32*z)
  return c(g*6)**.62*(1-.61*r*r)
 })
 add('daisy','雏菊舌瓣','菊花 花瓣 花盘',.63,'花瓣从花盘边缘向外舒展。',(x,y,z,p,n,v)=>{
  let [u,t]=sector(x,y,17),r=h(x,y)
  return max(e(.123-r,.019)*b(v(x*38,y*38)[0],.36),e(1-h((u-.275)/.184,t/.052),.17)*(.65+.33*b(t,.014)))
 },local)
 add('pollen','花粉刺粒','花药 花粉 刺球',.51,'近景保留颗粒边缘短刺。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(5*x+.31*z,6*y+.5*z,R)
  return e(.267+.094*w(atan2(t,u)*10/T)+.052*r-h(u,t),.061)*(.75+.58*p)
 })

 group='兽皮与毛发'
 add('zebra','斑马条带','斑马 兽皮 条纹',0,'条带随躯干弧度偏转。',(x,y,z,p,n)=>e(sin(48*x+7*z+5*y*y+.23*p),.48))
 add('tiger','虎皮尖纹','老虎 虎斑 条纹',0,'斑纹从背脊向体侧收尖。',(x,y,z,p,n,v,R)=>{
  let u=x*6+1.9*y*y+.83*z
  return e(.155-.53*y+.34*(R(round(u),2)-.5)-a(d(u)+p*.12),.069)
 })
 add('leopard','豹纹玫瑰斑','花豹 豹斑 兽纹',0,'环斑保留不闭合缺口。',(x,y,z,p,n,v)=>{
  let r=v(6*x+z*.48,6*y+p*.19)[0]
  return b(r-.29-p*.1,.105)*e(n(18*x,16*y)-.27,.19)
 })
 add('giraffe','长颈鹿斑块','长颈鹿 兽斑 网纹',0,'斑块之间留浅色网带。',(x,y,z,p,n,v)=>e(v(5*x+.39*z,4*y+.23*p)[1]-.145,.084))
 add('cow','奶牛云斑','牛皮 荷斯坦 奶牛',0,'大块斑纹边缘留少量碎斑。',(x,y,z,p,n)=>e(n(4*x+z*.68,4*y+p*.19,41)+.36*z+.12*p-.49,.056))
 add('fawn','幼鹿背斑','梅花鹿 白斑 鹿皮',0,'白点沿背脊两侧成行。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(7*(a(x)+y*y*.22-.16),10*y,R)
  return b(h(u,t),.12+.19*r)*e(a(x)-.092,.04)
 })
 add('fur','针毛分束','狼毛 皮草 毛流',.54,'粗针毛随下层绒毛分束。',(x,y,z,p,n)=>{
  let u=x+.11*z+.23*y*y
  return max(.55*n(22*u,5*y),e(n(u*69,11*y)-.61,.24))
 })
 add('whorl','毛流旋心','发旋 毛发 头皮',.48,'发束绕旋心改变方向。',(x,y,z,p,n)=>{
  let t=atan2(y,x)+h(x,y)*5+.23*z
  return n(26*cos(t),26*sin(t))*e(h(x,y)-.024,.042)
 },local)
 add('fleece','羊毛卷束','羊羔毛 绒卷 卷毛',.73,'卷束间留暗缝，避免整面发亮。',(x,y,z,p,n,v,R)=>{
  let [u,t]=seed(8*x,8*y,R)
  return l(h(u,t)*3.4+atan2(t,u)/T+.14*p,.22)*e(.48-h(u,t),.14)
 })
 add('hide','象皮褶沟','象皮 厚皮 皱褶',-.81,'主皱褶围绕关节弯折。',(x,y,z,p,n,v)=>{
  let u=y+.48*x*x+.092*z+.026*p
  return max(l(8*u,.097),.51*b(v(17*x,21*u)[1],.11))
 })

 group='鳞片与甲羽'
 add('carp','鲤鱼圆鳞','鱼鳞 圆鳞 鲤鱼',.54,'鳞片下弧沿鱼身叠压。',(x,y,z,p)=>{
  let u=x*6,t=y*7,k=round(t)
  let gap=1
  for(let i=k-1;i<=k;i++)gap=min(gap,a(t-i-.47*sqrt(c(1-sq(2*d(u+i*.5))))))
  return b(gap,.064)
 })
 add('snake','蛇腹横鳞','爬虫 腹板 蛇皮',.69,'腹板横贯腹面，中间略宽。',(x,y,z,p)=>{
  let t=12*(y+.29*x*x+.013*z)
  return e(.42-a(d(t)),.09)*(.73+.46*d(t))*e(.42-a(x),.12)
 })
 add('viper','蝮蛇菱鳞','蛇皮 背鳞 蛇纹',.66,'每片菱鳞中央带纵脊。',(x,y)=>{
  let u=d(6*x+4*y),t=d(6*x-4*y)
  return e(.45-max(a(u),a(t)),.089)*(.36+.62*b(u+t,.21))
 })
 add('croc','鳄鱼背甲','鳄鱼皮 骨板 甲片',.98,'方形甲板中部保留硬脊。',(x,y,z,p,n,v,R)=>{
  let u=d(5*x+.19*z),t=d(7*y+.21*z)
  return e(.43-max(a(u),a(t))+.054*p,.083)*(.49+.54*b(u,.12)*b(t,.31))
 })
 add('turtle','龟甲生长纹','龟壳 盾片 甲壳',.69,'生长纹贴合盾片轮廓。',(x,y,z,p,n,v)=>{
  let g=v(3*x,3*y)[1]
  return e(g-.051,.05)*(.47+.53*l(g*6,.18))
 })
 add('feather','羽轴斜枝','羽毛 鸟羽 羽枝',.52,'羽枝沿中央羽轴向两侧斜伸。',(x,y,z,p,n)=>{
  let u=a(x+.024*z)
  return max(b(u,.015),l((y+.91*u+.024*z)*23,.23)*e(.31-.86*y*y-u,.04))
 },local)
 add('peacock','孔雀眼羽','尾羽 翠羽 眼斑',0,'内斑略向羽根偏移。',(x,y,z,p)=>{
  let r=h(1.36*x,y+.05)+.017*p
  return max(b(r-.355,.035),b(r-.235,.062),e(.16-h(1.3*x,y-.047+.06*cos(x*20)),.024))
 },local)
 add('quill','羽端横斑','横斑 羽尖 飞羽',0,'深浅横斑沿羽轴两侧错开。',(x,y,z,p)=>e(w(6*(y+.56*a(x)+.014*p)+.31*(x>0))-.46,.12)*e(.37-a(x)-.52*y*y,.06),local)
 add('wing','蝶翼鳞粉','蝴蝶 粉鳞 翅膀',.4,'翅鳞末端保留齿状轮廓。',(x,y,z,p)=>{
  let u=11*x,t=8*y,s=stagger(u,t)
  return e(.39-a(s),.066)*e(.34+.096*cos(25*s)-a(d(t)),.067)*(.69+.31*w(4*s))
 })
 add('carapace','甲虫鞘翅','甲壳虫 虫翅 鞘翅',-.63,'点刻纵列对称分布在翅缝两侧。',(x,y,z,p)=>{
  let u=a(x)
  return max(b(u,.014),b(h(d((u+.23*y*y)*12),d(y*18)),.218),.45*l(u*12+2.76*y*y,.09))
 },local)

 group='贝壳与海生物'
 add('scallop','扇贝放射肋','扇贝 贝壳 海贝',.94,'放射肋从铰合端展开。',(x,y,z,p)=>{
  let r=h(x,y-.36),t=atan2(x,.36-y)
  return e(.763-r,.036)*e(.91-a(t),.04)*(.74*w(t*9)+.32*l(r*17,.136))
 },local)
 add('oyster','牡蛎层唇','生蚝 牡蛎 贝壳',.8,'壳层不均匀叠生。',(x,y,z,p)=>{
  let r=h(1.5*x,y)+.16*z+.04*p
  return e(.451-r,.052)*(.72*l(r*15,.151)+.51*(d(r*15)+.5))
 },local)
 add('nautilus','鹦鹉螺隔室','螺旋 贝壳 螺室',.61,'隔室宽度随螺旋向外增大。',(x,y,z,p)=>{
  let r=h(x,y),t=atan2(y,x)/T,s=Math.log(r+.001)*1.51-t
  return max(l(s,.061),.72*l(t*22+.68*sq(d(s)),.092))*e(.456-r,.062)
 },local)
 add('cowrie','宝螺齿沟','宝螺 齿纹 海贝',-.64,'齿沟在壳口两侧相对排列。',(x,y,z,p)=>{
  let u=a(x+.11*y*y)
  return max(b(u,.026),l(15*y+u*1.76,.151)*b(u,.157))*e(.42-a(y),.05)
 },local)
 add('urchin','海胆疣粒','海胆 棘座 海生物',.84,'疣粒沿步带呈放射状排列。',(x,y,z,p)=>{
  let [u,t]=sector(x,y,10),r=h(t,d(7*u)/7)
  return max(b(r,.029),.69*b(r-.045,.009))*e(.47-u,.027)
 },local)
 add('starfish','海星棘沟','海星 五腕 管足',.64,'步带沟从中心延伸到五腕。',(x,y)=>{
  let [u,t]=sector(x,y,5)
  return e(.131-u*.25-a(t),.024)*e(.459-u,.026)*max(.44,b(a(t)-.032,.019)*w(18*u))
 },local)
 add('brain','脑珊瑚回沟','珊瑚 石珊瑚 脑纹',.86,'连续回沟之间留出圆钝脊。',(x,y,z,p,n,v)=>{
  let [r,g]=v(6*x+z*.83,6*y+z*.78)
  return b(g-.216,.127)*(.85+.24*w(r*11))
 })
 add('polyp','珊瑚虫杯','花珊瑚 珊瑚 礁石',.92,'杯口隔片围绕中央凹心。',(x,y,z,p,n,v,R)=>{
  let [u,t]=seed(5*x,5*y,R),r=h(u,t)
  return max(b(r-.355,.048),b(r-.242,.152)*w(atan2(t,u)*14/T))
 })
 add('barnacle','藤壶锥口','海蛎 附着物 礁石',1.18,'锥口中空，基部相互挤压。',(x,y,z,p,n,v,R)=>{
  let [u,t,r]=seed(6*x,7*y,R),k=h(u,t)/(.53+.47*r)
  return e(k-.146,.069)*e(.447-k,.34)*(.83+.19*w(atan2(t,u)*7/T))
 })
 add('kelp','海带波褶','海草 海藻 裙带菜',.53,'带状褶边顺水流方向弯曲。',(x,y,z,p)=>{
  let u=d(3*x+.43*sin(y*8)+.55*z)
  return e(.29+.105*w(y*13+u)-a(u),.068)*(.52+.42*b(u,.043)+.28*w(y*12+u*2))
 })
 return items
}
if(typeof module!=='undefined')module.exports=natureCatalog
