#!/usr/bin/env node
'use strict'
const fs=require('node:fs'),path=require('node:path'),png=require('./png.cjs')
const library=path.resolve(__dirname,'../assets'),maskFor=require('../assets/surface-masks.js')
const render=require('../assets/surface-channels.js')
const idx=require('../assets/surface-index.json').items
function create(r,w=512,h=512){
 if(!Number.isInteger(w)||!Number.isInteger(h)||w<2||h<2||w*h>33554432||!idx.some(x=>x.id===r.id))throw Error('Check image dimensions and material mask id')
 const data=render(idx.find(x=>x.id===r.id),r,w,h,maskFor(r.id,r.params))
 const encode=x=>png(Buffer.from(x.buffer,x.byteOffset,x.byteLength),w,h)
 return {image:encode(data.mask),lo:data.lo,hi:data.hi,mean:data.mean,
 normal:()=>encode(data.normal),pigment:()=>encode(data.pigment),state:()=>encode(data.state)}
}
module.exports=create
if(require.main===module){
 const [cmd,dir,dim]=process.argv.slice(2)
 if(cmd==='list'){console.log(idx.map(x=>[x.id,x.name,x.group,x.mode].join('\t')).join('\n'));process.exit()}
 if(!dir)throw Error('node surface_masks.cjs list | atlas folder [size] | recipe.json folder')
 const queue=cmd==='atlas'?idx.map(x=>({id:x.id,width:+dim||512})):JSON.parse(fs.readFileSync(cmd,'utf8').replace(/^\uFEFF/,''))
 const jobs=Array.isArray(queue)?queue:[queue]
 fs.mkdirSync(dir,{recursive:true})
 for(const r of jobs){
  const name=r.name||r.id
  if(!/^[a-zA-Z0-9_-]+$/.test(name))throw Error('Invalid output basename')
  const out=path.join(dir,name+'.png')
  const a=create(r,r.width||512,r.height||r.width||512)
  if(a.lo===a.hi&&r.params?.gain!==0)throw Error('Empty or uniform mask '+name)
  if(r.channels){
   const jobs=r.channels==='normal'?['normal']:['normal','pigment','state']
   if(fs.existsSync(out)||jobs.some(k=>fs.existsSync(path.join(dir,name+'-'+k+'.png'))))throw Error('Use a fresh destination')
   for(const key of jobs)fs.writeFileSync(path.join(dir,name+'-'+key+'.png'),a[key](),{flag:'wx'})
  }
  fs.writeFileSync(out,a.image,{flag:'wx'})
  console.log(name,a.lo,a.hi,a.mean.toFixed(5))
 }
}
