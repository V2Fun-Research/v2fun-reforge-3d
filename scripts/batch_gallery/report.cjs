/* node report.cjs OUTPUT_ROOT EVALUATIONS.json
 * Keep one real image per column/dimension. Format subjective grades separately
 * from measurements. Offline copy works without the project tree.
 */
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
let sharp
try{sharp=require('sharp')}catch{}
if(!process.argv[2]||!process.argv[3])throw Error('Usage: node report.cjs GALLERY EVALUATIONS.json')
const root=fs.realpathSync(process.argv[2])
function read(rel){
 if(!rel||typeof rel!=='string'||path.isAbsolute(rel)||rel.includes('\\')||rel.split('/').some(x=>['','..','.'].includes(x)))throw Error('Expected a local relative filename')
 const src=path.resolve(root,rel)
 if(!src.startsWith(root+path.sep)||fs.realpathSync(src)!==src||!fs.statSync(src).isFile())throw Error('Missing or unsafe path '+rel)
 return fs.readFileSync(src)
}
const catalog=JSON.parse(read('manifest.json')),doc=JSON.parse(fs.readFileSync(process.argv[3],'utf8').replace(/^\uFEFF/,''))
const labels=['V2Fun 直出','Astra 原生','Skill 生成'],keys=['v2fun','astra','full']
const axes=['原画还原度','白模整洁度','布线规整度','PBR 材质整体合理度','AO 合理度','BaseColor 丰富度','Roughness 合理度','Metallic 合理度','细节丰富度']
const shots=['main','clay','wire','pbr','ao','color','rough','metal','zoom']
const html=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')
const md=x=>html(x).replace(/([\\\[\]\x60*_#|!~])/g,'\\$1').replace(/\r?\n/g,'<br>')
const href=rel=>rel.split('/').map(x=>encodeURIComponent(x).replaceAll('(','%28').replaceAll(')','%29')).join('/')
const fmt=x=>x==null?'待评':x.toFixed(1)
const total=arr=>arr.includes(null)?'待评':(arr.reduce((n,x)=>n+Math.round(10*x),0)/90).toFixed(2)
const title=doc.title||'PBR 模型对比测试报告'
const intro=[...(doc.intro||[]),'每项满分 10 分，综合评分为九项等权平均，保留两位小数。分数来自美术评审。未评或缺少独立原画时保留空项，不按零分计。']
const M=['# '+md(title),...intro.map(md)]
const H=['<div id="intro"><h1>'+html(title)+'</h1>'+intro.map(s=>'<p>'+html(s)+'</p>').join('')+'</div>']
const menu=[],index=[],inventory=new Set()
let uses=0
async function picture(rel,alt,width){
 assert(!inventory.has(rel),'Reuse of an identical image path within the report: '+rel)
 inventory.add(rel);uses++
 let data=read(rel)
 let type=data.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex'))?'png':data[0]===255&&data[1]===216?'jpeg':null
 assert(type,'Need PNG or JPEG '+rel)
 if(sharp){
  data=await sharp(data).resize({width:width<300?510:width===620?980:1600,withoutEnlargement:true}).flatten({background:'#232629'}).jpeg({quality:width<300?89:92,chromaSubsampling:'4:4:4'}).toBuffer()
  type='jpeg'
 }
 return '<img width="'+width+'" alt="'+html(alt)+'" data-original="'+html(href(rel))+'" src="data:image/'+type+';base64,'+data.toString('base64')+'">'
}
const mdpic=(rel,alt)=>'!['+md(alt)+']('+href(rel)+')'
async function section(row,idx){
 const review=doc.reviews[row.id]
 assert(review&&review.scores?.length===3,'Missing scores for '+row.id)
 const no=String(idx+1).padStart(2,'0'),id='item_'+no
 const artLabel=row.reference_kind==='model-preview'?'模型参考视图':'原画'
 const caption=no+'　'+row.name
 const h1='1. '+artLabel+'及其 Prompt',h2='2. 生成结果速览',h3='3. V2Fun 直出 / Astra 原生 / Skill 生成 PBR 美术评分对比'
 const prompt=(review.prompt||'').trim()||'________'
 const overview=review.overview||path.posix.join(path.posix.dirname(row.art),'overview.png')
 const notes=[review.note,review.metrics,review.cue&&'细节行观察'+review.cue+'。'].filter(Boolean)
 assert(Array.isArray(review.costs)&&review.costs.length===3&&review.costs.every(x=>typeof x==='string'&&x.trim()),'One cost/time note per stage required')
 const lines=labels.map((label,i)=>label+'　'+review.costs[i])
 M.push('## '+md(caption),'### '+md(h1),'**Prompt**　'+md(prompt),mdpic(row.art,row.name+artLabel),'### '+md(h2),
   mdpic(overview,row.name+'四宫格对比'),lines.map(x=>'- '+md(x)).join('\n'),'### '+md(h3),...notes.map(md))
 const grid=['| 评分维度 | '+labels.join(' | ')+' |','| :--- | :---: | :---: | :---: |']
 const style=' style="border:1px solid #d8dde3;padding:8px;vertical-align:middle;text-align:center"'
 const content=['<section id="'+id+'"><h2>'+html(caption)+'</h2>',
  '<h3>'+html(h1)+'</h3><p><b>Prompt</b>　'+html(prompt).replace(/\r?\n/g,'<br>')+'</p>',
  await picture(row.art,row.name+artLabel,620),'<h3>'+html(h2)+'</h3>',await picture(overview,row.name+'四宫格对比',942),
  '<ul>'+lines.map(x=>'<li>'+html(x)+'</li>').join('')+'</ul>','<h3>'+html(h3)+'</h3>',...notes.map(s=>'<p>'+html(s)+'</p>'),
  '<table cellpadding="7" cellspacing="0" style="border-collapse:collapse;width:100%;table-layout:fixed"><thead><tr>'+['评分维度',...labels].map(x=>'<th'+style+'>'+x+'</th>').join('')+'</tr></thead><tbody>']
 const scores=review.scores.map(arr=>{
  assert(arr.length===9,'Nine ratings per stage')
  assert(arr.every(x=>x===null||(typeof x==='number'&&x>=0&&x<=10&&Math.abs(Math.round(x*10)-x*10)<1e-6)),'Ratings use at most one decimal')
  return arr.map((x,j)=>artLabel!=='原画'&&!j?null:x)
 })
 for(let j=0;j<9;j++){
  const dim=axes[j],cols=[dim]
  content.push('<tr><th'+style+'>'+dim+'</th>')
  for(let k=0;k<3;k++){
   const stage=row.stages[keys[k]],tag=shots[j]
   assert(stage&&stage.glb,'Real GLB reference required for '+keys[k])
   const rel=stage.shots?.[tag]||path.posix.join(path.posix.dirname(stage.glb),tag+'.png')
   const alt=row.name+' · '+labels[k]+' · '+dim
   const number=fmt(scores[k][j])
   cols.push('**'+number+'**<br>'+mdpic(rel,alt))
   content.push('<td'+style+'><b>'+number+'</b><br>'+await picture(rel,alt,224)+'</td>')
  }
  grid.push('| '+cols.join(' | ')+' |');content.push('</tr>')
 }
 const totals=scores.map(total)
 grid.push('| **综合评分** | '+totals.map(x=>'**'+x+'**').join(' | ')+' |')
 content.push('<tr style="background:#edf5f1"><th'+style+'><b>综合评分</b></th>'+totals.map(x=>'<td'+style+'><b>'+x+'</b></td>').join('')+'</tr></tbody></table></section>')
 M.push(grid.join('\n'));H.push(content.join(''));index.push({id:row.id,name:row.name,totals})
 menu.push('<a href="#'+id+'">'+no+' '+html(row.name)+'</a>')
}
;(async()=>{
 assert(catalog.items?.length>0)
 for(let i=0;i<catalog.items.length;i++)await section(catalog.items[i],i)
 assert.equal(uses,catalog.items.length*29)
 const template=fs.readFileSync(path.join(__dirname,'report.html.in'),'utf8')
 const page=template.replace('@@nav@@',()=>menu.join('')).replace('@@content@@',()=>H.join(''))
 fs.writeFileSync(path.join(root,'测试报告.md'),M.join('\n\n')+'\n')
 fs.writeFileSync(path.join(root,'飞书图文版.html'),page)
 console.log(JSON.stringify({items:index,images:uses,bytes:Buffer.byteLength(page)}))
})().catch(e=>{console.error(e);process.exitCode=1})
