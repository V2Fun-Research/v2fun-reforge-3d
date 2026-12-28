'use strict'
// No externalResourceFunction. A local model reference must be a self-contained GLB.
const fs = require('node:fs'), validator = require('../assets/validator')
async function main() {
  const data = fs.readFileSync(process.argv[2])
  const model = JSON.parse(data.toString('utf8', 20, 20 + data.readUInt32LE(12)))
  const unsupported = (model.extensionsRequired || []).filter(n =>
    /^(KHR_draco_mesh_compression|EXT_meshopt_compression|KHR_meshopt_compression|KHR_texture_basisu)$/.test(n))
  if (unsupported.length) throw new Error('Export an uncompressed GLB for the offline viewer: '+unsupported.join(', '))
  const {issues} = await validator.validateBytes(data, {uri:'mesh.glb',maxIssues:20000})
  if (issues.numErrors || issues.truncated) {
    throw new Error(JSON.stringify(issues.messages.filter(m=>m.severity===0).slice(0,4))+
      (issues.truncated ? ' Incomplete validation. Check the GLB export.' : ''))
  }
  console.log(JSON.stringify({errors:0,warnings:issues.numWarnings,
    codes:[...new Set(issues.messages.filter(m=>m.severity===1).map(m=>m.code))]}))
}
main().catch(e=>{ console.error(e.message);process.exitCode=1 })
