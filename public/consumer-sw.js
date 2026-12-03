/* Public consumer shell only. Never cache a passport, response, auth or API request. */
const CACHE="farmchain-consumer-shell-v2";
const SHELL=["/consumer/offline.html","/consumer/icon-192.png","/consumer/icon-512.png","/consumer/icon-maskable.png"];
self.addEventListener("install",event=>{event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL)));self.skipWaiting();});
self.addEventListener("activate",event=>{event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith("farmchain-consumer-shell-")&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));});
self.addEventListener("fetch",event=>{
 const url=new URL(event.request.url);
 if(event.request.method!=="GET"||url.origin!==self.location.origin)return;
 if(url.pathname.startsWith("/api/"))return;
 if(event.request.mode==="navigate"&&/^\/trace(?:\/|$)/.test(url.pathname)){
  event.respondWith(fetch(event.request,{cache:"no-store"}).catch(()=>caches.match("/consumer/offline.html")));return;
 }
 if(SHELL.includes(url.pathname))event.respondWith(caches.match(event.request).then(cached=>cached||fetch(event.request)));
});
