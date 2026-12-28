// Offline gallery regression. node verify_triview.cjs Review.html OUTDIR
const path=require('node:path'),fs=require('node:fs'),{chromium}=require('playwright'),{pathToFileURL}=require('node:url'),assert=require('node:assert/strict')
const [src,dest,mode]=process.argv.slice(2)
fs.mkdirSync(dest,{recursive:true})
;(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.REVIEW_BROWSER||undefined,args:['--enable-unsafe-swiftshader','--disable-background-networking','--no-first-run']})
 try{
  const p=await browser.newPage({viewport:{width:1756,height:1048},offline:true})
  let errors=[]
  p.on('pageerror',e=>{errors.push(e.message.slice(0,154));console.log(errors.at(-1))})
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,170))})
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('network')})
  p.setDefaultTimeout(125000)
  await p.goto(pathToFileURL(path.resolve(src)).href)
  await p.waitForFunction(()=>+document.body.dataset.frame>0||document.getElementById('status').innerText.includes('失败'))
  assert.deepEqual(errors,[])
  assert(await p.evaluate(()=>document.querySelector('#drawing').naturalWidth>0))
  let count=0, series=[]
  async function wait(){
   await p.waitForFunction(v=>+document.body.dataset.frame>v,count)
   const [key,n,f]=await p.evaluate(()=>[+document.body.dataset.frame,...document.body.dataset.clip.split(',').map(Number)])
   count=key;assert(n>0&&f>n);series.push([count,n,f])
  }
  const capture=async(label)=>{await p.screenshot({path:path.join(dest,label+'.png')});console.log(label,series.at(-1))}
  const click=async(q,label)=>{await p.locator(q).click();await wait();if(label)await capture(label)}
  await wait();assert.equal(await p.locator('#zoom').textContent(),'100%');await capture('full')
  const views=await p.locator('[data-view]').count()
  for(let i=1;i<views;i++)await click('[data-view="'+i+'"]','view'+i)
  await click('[data-view="0"]')
  if(mode!=='quick'){
    await click('#showart','twowide')
    await click('#showart')
    await click('[data-view="1"]')
    for(let j=2;j<=7;j++)await click('#channel button:nth-child('+j+')','channel'+j)
    await click('#channel button:first-child')
    await click('#normals');await click('#normals')
    await click('#shadow','headNoShadow');await click('#shadow');if(views>5){await click('[data-view="5"]');await click('#shadow','baseNoShadow');await click('#shadow');await click('#channel button:nth-child(2)','baseColor');await click('#channel button:first-child')}
    await p.locator('#light').press('ArrowRight');await wait()
    await click('#plus');assert.equal(await p.locator('#zoom').textContent(),'125%');await click('#minus')
    await click('[data-view="0"]')
    for(let i=0;i<2;i++){
      const b=await p.locator('.pane').nth(i).boundingBox()
      await p.mouse.move(b.x+b.width*.57,b.y+b.height*.5);await p.mouse.down()
      await p.mouse.move(b.x+b.width*.69,b.y+b.height*.44,{steps:5});await p.mouse.up();await wait()
      await capture('orbit'+i)
    }
    await click('#spin');await wait();await p.click('#spin')
    await click('[data-view="0"]')
    await p.setViewportSize({width:390,height:844});await p.waitForTimeout(600);await capture('mobile')
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  }
  assert.deepEqual(errors,[])
  fs.writeFileSync(path.join(dest,'test.json'),JSON.stringify({views,series,errors}))
  console.log('PASS',count)
 }finally{await browser.close()}
})().catch(e=>{console.error(String(e).slice(0,290));process.exitCode=1})
