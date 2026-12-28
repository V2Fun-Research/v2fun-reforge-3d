// Rebuild the catalog from the 40 legacy descriptors and four executable libraries.
const fs=require('fs'),path=require('path'),A=path.resolve(__dirname,'../assets')
const meta=require('../assets/surface-index.json').items.filter(i=>!i.id.includes('-')).map(a=>{
 const special={zip:1.3,chip:-.78,pore:-.63,scratch:-.63,pit:-.94,print:0,ink:.08,shelf:.1,smear:.12,finger:.08,polish:0,brush:.34,twill:.6,warp:.78,knurl:1.1,nap:.26}
 return {...a,relief:special[a.id]??.5,section:'经典'}
})
for(const [file,section] of [['events','痕迹'],['fiber','织物'],['mech','工业'],['nature','自然']]){
 for(const {fn,...item} of require('../assets/studio-'+file+'.js')()){
   if(typeof fn!=='function'||!Number.isFinite(item.relief)||!item.rule||!item.tags?.length||!item.name||!['局部','沿边','面内'].includes(item.mode)||!/^[a-z0-9_-]+$/.test(item.id))throw Error('Invalid: '+JSON.stringify(item))
   meta.push({...item,section})
 }
}
for(let k of ['id','name']){
 let seen=new Set()
 for(let a of meta){if(seen.has(a[k]))throw Error('duplicate '+a[k]);seen.add(a[k])}
}
console.log(meta.length)
if(meta.length<500)throw Error('Incomplete index')
fs.writeFileSync(path.join(A,'surface-index.json'),JSON.stringify({version:2,items:meta},null,1)+'\n')
