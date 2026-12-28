const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),assert=require('assert/strict'),{pathToFileURL}=require('url')
const root=path.resolve(process.argv[2]||'.'),sharp=require('sharp'),results={}
;(async()=>{
 const chrome=await chromium.launch({headless:true,executablePath:process.env.REVIEW_BROWSER||process.env.V2FUN_BROWSER,args:['--enable-unsafe-swiftshader','--disable-background-timer-throttling','--no-first-run']})
 try{
 const p=await chrome.newPage({viewport:{width:1340,height:896}}),err=[]
 p.on('pageerror',e=>{console.log(e.message.slice(0,250));err.push(e.message.slice(0,180))})
 p.on("console",m=>{if(m.type()==="error"){console.log(m.text().slice(0,200));err.push('console')}})
 p.on("request",r=>{if(/^http/.test(r.url()))err.push('network')})
 const image=async()=>{await p.waitForFunction(()=>!!document.body.dataset.frame);return sharp(await p.locator('#canvas').screenshot({timeout:50000})).removeAlpha().raw().toBuffer()}
 const delta=async(id,key,expect=true)=>{
   const before=await image()
   await p.locator('#'+id).uncheck()
   const after=await image()
   let count=0,peak=0,sum=0
   assert.equal(before.length,after.length)
   for(let i=0;i<before.length;i+=3){
    const d=Math.max(...[0,1,2].map(j=>Math.abs(before[i+j]-after[i+j])))
    peak=Math.max(d,peak);sum+=d;if(d>0)count++
   }
   results[key]={changed:count,peak,mean:sum*3/before.length}
   if(expect)assert.ok(count>0,key+' had no effect')
   else assert.equal(count,0,key+' unexpectedly changed')
   await p.locator('#'+id).check()
 }
 const shot=async(name)=>{await p.screenshot({path:path.resolve(root,'evidence',name+'.jpg'),quality:88,timeout:50000})}
 await p.goto(pathToFileURL(path.resolve(root,'exports/Compare.html')).href,{timeout:50000})
 await p.waitForFunction(()=>document.body.dataset.frame>0||document.getElementById('status').textContent.includes('失败'),null,{timeout:90000})
 console.log(await p.locator('#meta').innerText(),err)
 await shot('viewer')
 const channel=async i=>{await p.locator('#channel button').nth(i).click()}
 const canColor=await p.locator('#pigment').isVisible()
 const canResponse=await p.locator('#response').isVisible()
 const canAO=await p.locator('#occlusion').isVisible()
 if(process.argv.includes('--assembly'))assert.ok(canResponse&&canAO)
 if(process.argv.includes('--color'))assert.ok(canColor)
 if(canColor)await delta('pigment','pbr_color')
 if(canAO)await delta('occlusion','pbr_ao')
 if(canResponse){
   await delta('response','pbr_left')
   await p.locator('#turn').evaluate(t=>{t.value=48;t.dispatchEvent(new Event("input"))})
   await delta('response','pbr_right')
   await p.locator('#turn').evaluate(t=>{t.value=-32;t.dispatchEvent(new Event("input"))})
 }
 await channel(4)
 if(canColor)await delta('pigment','unlit_color')
 await shot('colors')
 async function steps(id,options){
    if(!await p.locator('#'+id).isVisible())return
    let prev=await image()
    for(const opt of options){
      await p.locator('#'+id).selectOption(opt)
      const after=await image()
      let n=0
      for(let i=0;i<prev.length;i+=3)if(Math.abs(prev[i]-after[i])>=2)n++
      results[id+'_'+opt]=n
      prev=after
    }
 }
 await channel(5);await shot('occlusion')
 await steps('aoStep',['original','range','final'])
 await channel(3);await shot('metal')
 await channel(1);await shot('solid')
 await p.locator('#channel button').nth(2).click()
 await p.waitForFunction(()=>document.getElementById('turn').disabled)
 if(canResponse)await delta('response','roughness')
 await steps('rStep',['body','final'])
 await shot('rough')
 await p.locator('#channel button').first().click()
 await p.locator('#models button').first().click()
 assert.ok(await p.locator('#reference').isVisible())
 await p.locator('#models button').nth(1).click()
 await p.waitForFunction(()=>document.body.dataset.ready=='1',null,{timeout:40000})
 console.log(await p.locator('#meta').innerText(),err)
 await shot('cloud')
 await channel(5);results.cloud_ao_note=await p.locator('#note').innerText()
 await channel(4);await shot('cloud-pigment')
 await channel(0)
 await p.locator('#models button').nth(2).click()
 await p.waitForFunction(()=>document.body.dataset.ready=='2')
 await p.locator('#sweep').click();await p.waitForFunction(()=>+document.querySelector('#turn').value!==-32)
 await p.locator('#sweep').click()
 await p.locator('#reset').click()
 await p.setViewportSize({width:390,height:844});await shot('mobile')
 console.log('Done',JSON.stringify(results),err)
 fs.writeFileSync(path.resolve(root,'evidence','viewer-test.json'),JSON.stringify({...results,errors:err},null,2))
 assert.equal(err.length,0)
 }finally{await chrome.close()}
})().catch(e=>{console.error(e.message.slice(0,500));process.exitCode=1})
