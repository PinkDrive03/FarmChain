import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import ts from 'typescript';
const exports={};
const compiled=ts.transpileModule(fs.readFileSync('lib/customer.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
vm.runInNewContext(compiled,{exports,URL,fetch:()=>{throw Error('unexpected network');}});
assert.equal(exports.traceCode('https://farmchain.example/trace/BATCH-123'),'BATCH-123');
assert.equal(exports.traceCode(' abc-123 '),'ABC-123');
assert.throws(()=>exports.traceCode('javascript:alert(1)'));
assert.throws(()=>exports.traceCode('https://outside.example/pay/BATCH-123'));
assert.throws(()=>exports.traceCode('<script>'));
const events={};let claimed=false,intercepted=false,network=0;
const offline={offline:true};
const worker={self:{location:{origin:'https://farmchain.example'},clients:{claim:async()=>{claimed=true;}},skipWaiting:()=>{},addEventListener:(type,fn)=>events[type]=fn},URL,
 caches:{open:async()=>({addAll:async()=>{}}),keys:async()=>[],match:async key=>key==='/consumer/offline.html'?offline:undefined,delete:async()=>true},
 fetch:async()=>{network++;throw Error('offline');}};
vm.runInNewContext(fs.readFileSync('public/consumer-sw.js','utf8'),worker);
let pending;events.activate({waitUntil:p=>pending=p});await pending;assert(claimed);
events.fetch({request:{url:'https://farmchain.example/api/consumer/public/trace/BATCH-123',method:'GET',mode:'cors'},respondWith:()=>intercepted=true});
assert.equal(intercepted,false);assert.equal(network,0);
let response;events.fetch({request:{url:'https://farmchain.example/trace/BATCH-123',method:'GET',mode:'navigate'},respondWith:p=>response=p});
assert.equal(await response,offline);assert.equal(network,1);
assert(!fs.readFileSync('public/consumer-sw.js','utf8').includes('cache.put('));
console.log('Consumer parser and offline service worker: 11 checks passed. API responses are never cached.');
