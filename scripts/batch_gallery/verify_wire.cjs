'use strict'
// node verify_wire.cjs OUTPUT_ROOT [id ...]  (offline, no screenshot writes)
const {withGallery}=require('./screenshots.cjs')
const assert=require('node:assert/strict')
const [root,...ids]=process.argv.slice(2)
if(!root)throw Error('Pass the folder containing manifest.json and Review.html')
withGallery(root,async(page,entries)=>{
  for(const id of ids)assert(entries.some(row=>String(row.id)===id),'Unknown identifier '+id)
  await page.click('[data-show=wire]')
  let tested=0
  for(const [index,row] of entries.entries()){
    if(ids.length&&!ids.includes(String(row.id)))continue
    const n=Object.values(row.stages||{}).filter(st=>st?.glb).length
    if(!n)continue
    const expected=await page.evaluate(i=>{
      jumpTo(items[i])
      return selection.stages.filter(s=>s.script).map(s=>s.topology||null)
    },index)
    assert.equal(expected.length,n,'GLB missing or invalid for '+row.id)
    await page.waitForFunction(n=>document.querySelectorAll('#board .meshStats').length===n||document.querySelector('#board .warn'),n,{timeout:180000})
    const read=()=>page.evaluate(()=>[...document.querySelectorAll('#board .meshStats')].map(node=>[
      node.closest('.footnote').querySelector('.status').textContent,
      ...[...node.querySelectorAll('b')].map(b=>Number(b.textContent.replaceAll(',','')))
    ]))
    const source=await read()
    assert.deepEqual(source.map(r=>r[0]),expected.map(rec=>rec?(rec.evaluated?'Blender 求值':'Blender'):'GLB'))
    for(const [i,rec] of expected.entries())if(rec)assert.deepEqual(source[i].slice(1),[rec.vertices,rec.tri+rec.quad+rec.ngon,rec.quad])
    await page.click('[data-edges=glb]')
    const tris=await read()
    for(const [i,rec] of expected.entries()){
      assert.equal(tris[i][0],'GLB')
      assert(tris[i][1]>0&&tris[i][2]>0&&tris[i][3]>0)
      if(rec)assert.equal(tris[i][2],rec.triangles)
    }
    await page.click('[data-edges=source]')
    await page.click('[data-base=pbr]')
    await page.locator('#wireWidth').fill('1.4')
    assert.equal(await page.textContent('#wireRead'),'1.4 px')
    await page.click('[data-angle=side]')
    await page.click('#plus')
    await page.waitForFunction(()=>$('zoom').textContent!=='100%')
    const zoom=await page.textContent('#zoom')
    await page.keyboard.press('w')
    assert.equal((await read()).length,0)
    await page.keyboard.press('w')
    assert.equal(await page.textContent('#zoom'),zoom)
    assert.deepEqual(await read(),source)
    await page.click('[data-base=clay]')
    await page.click('#spin')
    await page.click('#reset')
    assert.equal(await page.textContent('#zoom'),'100%')
    tested+=n
    console.log('OK',row.id,'sources:',source.map(s=>s[0]).join(', '),'GLB triangles:',tris.map(s=>s[2]).join(', '))
  }
  assert(tested,'No 3D models to test')
}).catch(e=>{console.error(e);process.exitCode=1})
