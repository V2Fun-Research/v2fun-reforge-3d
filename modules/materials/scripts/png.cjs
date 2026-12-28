const zlib=require('node:zlib')
function word(x){const b=Buffer.alloc(4);b.writeUInt32BE(x>>>0);return b}
function crc(bytes){if(zlib.crc32)return zlib.crc32(bytes)
 let h=-1;for(const k of bytes){h^=k;for(let j=0;j<8;j++)h=h&1?0xedb88320^(h>>>1):h>>>1}return h^-1
}
function chunk(name,b){
 const payload=Buffer.concat([Buffer.from(name),b])
 return Buffer.concat([word(b.length),payload,word(crc(payload))])
}
module.exports=(rgb,n,height=n)=>{
 if(n*height*3!==rgb.length)throw Error('Invalid RGB tile')
 const stride=n*3,raw=Buffer.alloc(height*(1+stride))
 for(let y=0;y<height;y++){
 const src=y*stride,dst=y*(stride+1)
 raw[dst]=1
 for(let i=0;i<stride;i++)raw[dst+i+1]=rgb[src+i]-(i>=3?rgb[src+i-3]:0)
 }
 return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',Buffer.concat([word(n),word(height),Buffer.from([8,2,0,0,0])])),chunk('IDAT',zlib.deflateSync(raw)),chunk('IEND',Buffer.alloc(0))])
}
