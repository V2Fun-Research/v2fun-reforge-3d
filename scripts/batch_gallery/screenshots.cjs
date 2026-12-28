// node screenshots.cjs ROOT [id ...]  or  python build_gallery.py ROOT --screenshots
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const {pathToFileURL} = require('node:url')
const assert = require('node:assert/strict')

async function withGallery(root,run,hash=''){
  const browser = await require('playwright').chromium.launch({
    executablePath:process.env.REVIEW_BROWSER || process.env.CHROME_PATH || undefined,headless:true,
    args:['--enable-unsafe-swiftshader','--disable-background-timer-throttling']
  })
  try{
    const page = await browser.newPage({viewport:{width:1680,height:1020},deviceScaleFactor:1,offline:true})
    const errors = []
    page.setDefaultTimeout(90000)
    page.on('pageerror',e=>errors.push(e.message.slice(0,250)))
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,250))})
    page.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('External URL requested')})
    const url = pathToFileURL(path.join(root,'Review.html'))
    url.hash = hash
    await page.goto(url.href)
    const manifest = JSON.parse(fs.readFileSync(path.join(root,'manifest.json'),'utf8').replace(/^\uFEFF/,''))
    const actual = await page.evaluate(()=>items.map(it=>[it.category,it.id]))
    assert.deepEqual(actual,manifest.items.map(it=>[it.category||'未分类',String(it.id)]),'Rebuild Review.html from this manifest first')
    await run(page,manifest.items)
    assert.deepEqual(errors,[],'Offline browser errors: '+errors.join(' | '))
  }finally{
    await browser.close()
  }
}

async function waitForPictures(page){
  await page.evaluate(async()=>{
    const pics = Array.from(document.querySelectorAll('#board img.full'))
    if(pics.length!==labels.length+1)throw Error('Missing artwork or render for '+selection.id)
    await Promise.all([...pics.map(p=>p.decode()),document.fonts.ready])
    if(pics.some(p=>!p.complete || !p.naturalWidth))throw Error('Image failed for '+selection.id)
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
  })
}

function destination(root,item){
  const art = fs.realpathSync(path.resolve(root,item.art))
  const rel = path.relative(root,art)
  if(!rel || rel==='..' || rel.startsWith('..'+path.sep) || path.isAbsolute(rel))
    throw Error('Invalid artwork path: '+item.id)
  const target=path.join(path.dirname(art),'同机位对比.png')
  if(path.relative(art,target)==='')throw Error('Screenshot would overwrite artwork')
  return target
}

async function screenshots(folder,ids=[]){
  const root = fs.realpathSync(folder)
  await withGallery(root,async(page,entries)=>{
    assert(entries.length,'No artwork in manifest')
    for(const id of ids)assert(entries.some(it=>String(it.id)===id),'Unknown artwork '+id)
    const targets = new Map()
    entries.forEach((item,index)=>{
      if(ids.length&&!ids.includes(String(item.id)))return
      const file = destination(root,item)
      assert(!targets.has(file),'Two originals would use the same comparison file: '+file)
      targets.set(file,index)
    })
    // Use the single-item layout without changing the on-disk gallery or its manifest.
    await page.evaluate(()=>{
      if(displayMode!=='still')throw Error('No still images')
      $('app').classList.add('single')
    })
    for(const [file,index] of targets){
      const id = entries[index].id
      const selected = await page.evaluate(index=>{
        jumpTo(items[index])
        const totals = $('totals').querySelectorAll('b')
        totals[0].textContent=selection.art?'1':'0'
        totals[1].textContent=String(countModels(selection))
        return items.indexOf(selection)
      },index)
      assert.equal(selected,index)
      await waitForPictures(page)
      const png = await page.screenshot({type:'png',animations:'disabled',fullPage:true})
      assert.equal(png.readUInt32BE(16),1680)
      assert(png.readUInt32BE(20)>=1020)
      const part = file+'.'+process.pid+'.part'
      fs.writeFileSync(part,png,{flag:'wx'})
      fs.renameSync(part,file)
      console.log('OK',id,path.relative(root,file))
    }
  })
}

module.exports={withGallery,waitForPictures,screenshots}
if(require.main===module){
  const [folder,...ids]=process.argv.slice(2)
  if(!folder)throw Error('Usage: node screenshots.cjs ROOT [id ...]')
  screenshots(folder,ids).catch(e=>{console.error(e);process.exitCode=1})
}
