'use strict'
const fs=require('fs'),path=require('path'),A=path.resolve(__dirname,'../assets')
const {isMainThread,workerData,Worker}=require('node:worker_threads')
const idx=require('../assets/surface-index.json').items
if(!isMainThread){
 const create=require('./surface_masks.cjs'),folder=workerData.folder
 for(let i=workerData.start;i<idx.length;i+=workerData.stride){
  let item=idx[i]
  if(workerData.only.length&&!workerData.only.includes(item.id))continue
  const a=create(item,512)
  if(a.hi-a.lo<16)throw Error('Insufficient range for '+item.id+' '+a.lo+' '+a.hi)
  fs.writeFileSync(path.join(folder,'masks',item.id+'.png'),a.image)
  fs.writeFileSync(path.join(folder,'surface-normals',item.id+'.png'),a.normal())
 }
}else{
 if(!process.argv[2])throw Error('build_swatches.cjs <fresh-project-output> [id ...]')
 const folder=path.resolve(process.argv[2]),skill=path.resolve(A,'../../..')
 if(folder===skill||folder.startsWith(skill+path.sep))throw Error('Choose an output directory outside this skill')
 fs.mkdirSync(folder)
 for(const name of ['masks','surface-normals'])fs.mkdirSync(path.join(folder,name))
 const stride=8
 for(let i=0;i<stride;i++)new Worker(__filename,{workerData:{start:i,stride,folder,only:process.argv.slice(3)}})
}
