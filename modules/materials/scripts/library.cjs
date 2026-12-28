#!/usr/bin/env node
'use strict'
const fs=require('node:fs'),path=require('node:path'),kit=require('./materials.cjs'),cat=require('../assets/catalog.json')
const [cmd,file,plan,out]=process.argv.slice(2)
const save=(p,d)=>fs.writeFileSync(p,d,{flag:'wx'}),bake=require('./tiles.cjs'),png=require('./png.cjs')
let cache
function read(id,c,artSlot){
 if(artSlot!=null)throw Error('原画调校请使用 scripts/artwork.cjs')
 if(cache?.id!==id)cache={id,maps:bake(cat.items.find(x=>x.id===id),cat.size)}
 return png(cache.maps[c],cat.size)
}
const json=x=>JSON.stringify(x,null,2)+'\n'
function main(){
 if(cmd==='bake'){
 const rows=cat.items.filter(x=>x.id===file||file==='all'),n=Number(out||cat.size)
 if(!plan||!rows.length||![512,1024,2048].includes(n))throw Error('bake <id|all> <new-directory> [512|1024|2048]')
 fs.mkdirSync(plan)
 for(const x of rows){
 const maps=bake(x,n)
 for(const channel in maps)save(path.join(plan,x.id+'-'+channel+'.png'),png(maps[channel],n))
 }
 console.log(rows.length+' sets, '+n+' px');return
 }
 if(cmd==='list'){for(let x of cat.items.filter(x=>!file||JSON.stringify(x).toLowerCase().includes(file.toLowerCase())))console.log([x.id,x.group,x.name,x.en,x.rough,x.metal,x.span+'mm'].join('\t'));return}
 if(!['match','auto','apply'].includes(cmd)||!file||cmd==='apply'&&!out||cmd==='auto'&&!plan)throw Error('node scripts/library.cjs list [term] | bake <id|all> new-directory [512|1024|2048] | match input.glb [report.json [samples.json]] | auto input.glb new.glb | apply input.glb edits.json new.glb')
 const src=kit.parse(fs.readFileSync(file))
 if(cmd==='match'){
 let profiles={}
 if(out){
 const sampler=JSON.parse(fs.readFileSync(out,'utf8'))
 for(const i in sampler)if(/^\d+$/.test(i))profiles[i]=kit.profile(Buffer.from(sampler[i],'base64'))
 }
 const materials=kit.analyze(src.j,cat,profiles),suggested=materials.filter(x=>x.level==='auto').map(x=>({slot:x.slot,id:x.candidates[0].id,strength:.65}))
 const report={materials,suggested}
 if(plan)save(plan,json(report));else process.stdout.write(json(report))
 return
 }
 const edits=cmd==='auto'?kit.auto(src.j,cat):JSON.parse(fs.readFileSync(plan,'utf8').replace(/^\uFEFF/,''))
 if(!edits.length&&cmd==='auto'){console.log('没有适合自动调整的材质。源文件未改变，未写入新文件。');return}
 const data=kit.apply(src,cat,edits,read)
 kit.parse(data); save(cmd==='auto'?plan:out,data)
 process.stdout.write(json({file:cmd==='auto'?plan:out,edits}))
}
try{main()}catch(e){console.error(e.message);process.exitCode=1}
