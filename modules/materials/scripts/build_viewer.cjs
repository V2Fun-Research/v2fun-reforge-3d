// Offline viewer for procedural recipes. No image cache or example GLB needed.
const fs=require('node:fs'),path=require('node:path')
const text=f=>fs.readFileSync(path.join(__dirname,'..',f),'utf8'),asset=f=>text('assets/'+f)
const cat=JSON.parse(asset('catalog.json'))
const safe=x=>JSON.stringify(x).replace(/</g,'\\u003c')
const scripts=[text('scripts/materials.cjs'),text('scripts/reference.cjs'),text('scripts/tiles.cjs'),
  'const cat='+safe(cat)+';',require('./build_surfaces.cjs').toString(),
  'function makeLightMap(renderer){\n'+asset('lights.js')+'\nreturn softboxes()}',asset('viewer.js')].join('\n')
const words={css:asset('style.css'),vendor:asset('vendor.json'),license:asset('THREE-LICENSE.txt'),scripts}
const html=asset('viewer.html.in').replace(/@@(\w+)@@/g,(_,key)=>words[key])
fs.writeFileSync(process.argv[2]||'Material-Library.html',html,{flag:'wx'})
