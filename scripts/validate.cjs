'use strict'
const fs=require('fs'), path=require('path'), validate=require('../assets/validator')
async function main(){
 const root=path.resolve(process.argv[2])
 const dist=process.argv[3]==='--delivery'
 const name=dist?'asset.delivery.glb':'asset.glb'
 const b=fs.readFileSync(path.join(root,'exports',name))
 const g=JSON.parse(b.toString('utf8',20,20+b.readUInt32LE(12)))
 const result=await validate.validateBytes(new Uint8Array(b.buffer,b.byteOffset,b.byteLength),{uri:name,maxIssues:150})
 const missing=[],badNormal=[]
 for(const m of g.meshes)for(const p of m.primitives){
  const mat=g.materials?.[p.material]
  if(mat?.normalTexture && p.attributes.TANGENT==null) missing.push(m.name)
  if(p.attributes.NORMAL==null)badNormal.push(m.name)
 }
 const log={errors:result.issues.numErrors,warnings:result.issues.numWarnings,missingTangents:missing,missingNormals:badNormal,images:g.images?.length||0,meshes:g.meshes.length,materials:g.materials?.length,triangles:result.info?.totalTriangleCount}
 if(dist)log.sha256=require('node:crypto').createHash('sha256').update(b).digest('hex')
 fs.writeFileSync(path.join(root,'evidence',dist?'delivery-validation.json':'validation.json'),JSON.stringify({summary:log,report:result},null,2))
 console.log(JSON.stringify(log));console.log(result.issues.messages.slice(0,3))
 if(log.errors||missing.length||badNormal.length)process.exitCode=2
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
