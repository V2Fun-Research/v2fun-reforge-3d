// Portable side-by-side GLB viewer. The embedded models are lossless copies.
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const wire=require('./wire.cjs')
const { gzipSync } = require('node:zlib')
const args=process.argv.slice(2)
if(args.length<1||args.length>2)throw Error("node triview.cjs PROJECT [TITLE]")
const project=path.resolve(args[0]), title=args[1]||"模型审阅"
const input=name=>{
 const f=fs.realpathSync(path.resolve(project,name))
 if(!f.startsWith(fs.realpathSync(project)+path.sep))throw Error("Source outside project")
 return f
}
const before=input("source-models/mesh.glb"),after=input("exports/asset.glb"),out=path.join(project,"exports","Review.html")
const img=fs.readdirSync(input('original')).find(f=>/^art\.(png|jpe?g)$/i.test(f))
if(!img)throw Error('Missing original image')
const src=input('original/'+img)
const meta='evidence/inputs.json'
const inputs=fs.existsSync(path.join(project,meta))?JSON.parse(fs.readFileSync(input(meta),'utf8').replace(/^\uFEFF/,'')):{}
const profile=fs.existsSync(path.join(project,'evidence/review-profile.json'))?JSON.parse(fs.readFileSync(input('evidence/review-profile.json'),'utf8')):{}
const safe=v=>JSON.stringify(v).replaceAll('<','\\u003c')
const assets=path.resolve(__dirname,'..','assets')
const read = file => fs.readFileSync(path.join(assets,file),'utf8')
const imports = {}
for (const [key, file] of Object.entries({
  three:'three.module.js', core:'three.core.js', orbit:'OrbitControls.js', load:'GLTFLoader.js',
  rect:'RectAreaLightUniformsLib.js', rectLib:'RectAreaLightTexturesLib.js', geo:'BufferGeometryUtils.js'
})) {
  const src = read('three/' + file).replaceAll('./three.core.js', 'core')
    .replaceAll('../utils/BufferGeometryUtils.js', 'geo').replaceAll('./RectAreaLightTexturesLib.js', 'rectLib')
  imports[key] = 'data:text/javascript;charset=utf-8;base64,' + Buffer.from(src).toString('base64')
}
function pack(file) {
  const glb = fs.readFileSync(file)
  if (glb.toString('ascii', 0, 4) !== 'glTF' || glb.readUInt32LE(4) !== 2 ||
      glb.readUInt32LE(8) !== glb.length || glb.toString('ascii', 16, 20) !== 'JSON') throw Error('Invalid GLB: '+file)
  const json = JSON.parse(glb.toString('utf8', 20, 20 + glb.readUInt32LE(12)))
  if ([...(json.buffers || []), ...(json.images || [])].some(obj => obj.uri && !/^data:/i.test(obj.uri))) {
    throw Error('GLB must use embedded resources: '+file)
  }
  if ((json.extensionsRequired || []).some(ext => /meshopt|draco|basisu/.test(ext))) {
    throw Error('Export an uncompressed GLB without external decoders: '+file)
  }
  return {digest:require("node:crypto").createHash("sha256").update(glb).digest("hex"),topology:wire.source(file,glb),length:glb.length, data:gzipSync(glb, { level:1 })}
}
// Share the existing studio setup with the single-asset comparison page.
const studio = read('review.html.in').match(/function softboxes\(\)\s*\{[\s\S]*?\n\}/)
if (!studio) throw Error('Studio environment missing from review.html.in')
const models = [pack(before), pack(after)]
const values = {
  TEXINFO:read('texture-inspection.js'), TEXHASH:JSON.stringify(models.map(m=>m.digest)),
  ...wire.fields(models.map(m=>m.topology)),
  IMPORTS: JSON.stringify({imports}), STUDIO: studio[0],
  TITLE:title.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;'),
  PROFILE:safe(profile),
  ARTLABEL:inputs.reference_kind==='model-preview'?'模型参考视图':'原画',
  SOURCELABEL:inputs.provenance==='codex-import'?'V2Fun 导入':'V2Fun',
  ART:'data:image/'+(/png$/i.test(img)?'png':'jpeg')+';base64,'+fs.readFileSync(src).toString('base64'),
  LICENSE:read('three/LICENSE')
}
const parts = read('triview.html.in').replace(/__([A-Z]+)__/g, (token,key)=>values[key]??token).split('__MODELS__')
if (parts.length !== 2) throw Error('Invalid template')
fs.mkdirSync(path.dirname(path.resolve(out)), {recursive:true})
const fd = fs.openSync(out, 'w')
try {
  fs.writeFileSync(fd, parts[0])
  // Keep binary script tags small. The browser releases each chunk after decoding it.
  const chunk = 3 * 1024 * 1024
  models.forEach(({length, data}, i) => {
    for (let start = 0; start < data.length; start += chunk) {
      fs.writeFileSync(fd, '<script type="application/octet-stream" data-glb="'+i+'" data-size="'+length+'">')
      fs.writeFileSync(fd, data.toString('base64', start, start + chunk))
      fs.writeFileSync(fd, '</script>\n')
    }
  })
  fs.writeFileSync(fd, parts[1])
} finally {
  fs.closeSync(fd)
}
console.log(out, fs.statSync(out).size)
