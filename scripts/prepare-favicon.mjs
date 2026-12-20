import fs from "node:fs/promises";
import {createRequire} from "node:module";

// Encode the existing mascot as browser icons; preserve its artwork and alpha.
const sharp=createRequire(import.meta.resolve("next"))("sharp");
const source="public/mascots/01_chao_mung.png";
const sizes=[16,32,48,64];
const images=await Promise.all(sizes.map(size=>sharp(source).resize(size,size,{fit:"contain",background:{r:0,g:0,b:0,alpha:0}}).png().toBuffer()));
const directory=Buffer.alloc(6+16*sizes.length);
directory.writeUInt16LE(1,2);
directory.writeUInt16LE(sizes.length,4);
let offset=directory.length;
for(let i=0;i<sizes.length;i++){
  const start=6+16*i;
  directory[start]=directory[start+1]=sizes[i];
  directory.writeUInt16LE(1,start+4);
  directory.writeUInt16LE(32,start+6);
  directory.writeUInt32LE(images[i].length,start+8);
  directory.writeUInt32LE(offset,start+12);
  offset+=images[i].length;
}
await fs.writeFile("app/favicon.ico",Buffer.concat([directory,...images]));
await sharp(source).resize(96,96,{fit:"contain",background:{r:0,g:0,b:0,alpha:0}}).png().toFile("app/icon.png");
console.log("Mầm Mơ favicon ready: 16/32/48/64px ICO and 96px PNG.");
