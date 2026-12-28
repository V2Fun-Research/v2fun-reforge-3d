// No baked thumbnails or imported imagery. Shared by both offline catalogs.
function proceduralGallery(engine,generate,paint){
 const cache=new Map(),active=new Map(),pending=new Map()
 let worker,busy=false
 function start(){
  const next=pending.entries().next().value
  if(!next||busy)return
  const [element,item]=next
  pending.delete(element)
  if(!element.isConnected){start();return}
  if(cache.has(item.id)){element.src=cache.get(item.id);observer.unobserve(element);start();return}
  busy=true
  if(worker)worker.postMessage(item)
  else requestAnimationFrame(()=>finish(item,generate(item)))
 }
 function finish(item,data){
  const src=paint(item,data)
  cache.set(item.id,src)
  for(const [el,it] of active)if(it.id===item.id){
    if(el.isConnected)el.src=src
    observer.unobserve(el);active.delete(el);pending.delete(el)
  }
  busy=false
  start()
 }
 try{
  const workerCode=engine+'\n;self.onmessage=e=>self.postMessage([e.data,('+generate.toString()+')(e.data)])'
  const url=URL.createObjectURL(new Blob([workerCode],{type:'text/javascript'}))
  try{worker=new Worker(url)}finally{URL.revokeObjectURL(url)}
  worker.onmessage=e=>finish(...e.data)
  worker.onerror=()=>{worker.terminate();worker=null;busy=false;for(const [el,item] of active)pending.set(el,item);start()}
 }catch{worker=null}
 const observer=new IntersectionObserver(entries=>{
  for(const {target,isIntersecting} of entries){
   if(!active.has(target))continue
   if(isIntersecting)pending.set(target,active.get(target))
   else pending.delete(target)
  }
  start()
 },{rootMargin:'140px'})
 function reset(){
  observer.disconnect();active.clear();pending.clear()
 }
 function watch(el,item){
  if(cache.has(item.id))el.src=cache.get(item.id)
  else {active.set(el,item);observer.observe(el)}
 }
 return {reset,watch}
}
module.exports=proceduralGallery
if(require.main===module){
 const fs=require('node:fs'),path=require('node:path'),base=path.join(__dirname,'../assets')
 const items=require('../assets/surface-index.json').items
 const code=['studio-events.js','studio-fiber.js','studio-mech.js','studio-nature.js','surface-masks.js','surface-channels.js','surface-orbit.js'].map(f=>fs.readFileSync(path.join(base,f),'utf8')).join('\n;\n')
 const html=fs.readFileSync(path.join(base,'surface.html.in'),'utf8').replace('__ENGINE__',()=>code)
   .replace('__GALLERY__',()=>proceduralGallery.toString()).replace('__DATA__',()=>JSON.stringify(items).replaceAll('<','\\u003c'))
 fs.writeFileSync(path.join(base,'Surface-Library.html'),html)
 console.log(items.length,html.length)
}
