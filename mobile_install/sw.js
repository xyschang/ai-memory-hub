const CACHE='memory-hub-shell-2.5';
const files=['./','./index.html','./mobile.css','./mobile.js','./handset.js','./manifest.webmanifest','./folds.jpg','./apple-touch-icon.png','./icon192.png','./icon512.png','./studio.css','./studio.js','./prompts.json','./messages.json',...['cafe','observatory','garden'].map(k=>'./assets/scenes/'+k+'.jpg'),...['xiaozi','arei','xiaolin','ling','xiaonai','tuer'].flatMap(person=>['./assets/'+person+'/portrait-idle.webp',...['idle','running','complete','approval','error','queued'].flatMap(state=>['png','webp'].map(ext=>'./assets/'+person+'/'+state+'.'+ext))])];
self.addEventListener('install',event=>event.waitUntil((async()=>{
 const cache=await caches.open(CACHE);
 for(const f of files){
  const r=await fetch(f,{cache:'reload',redirect:'error'});
  if(!r.ok)throw Error('Installation incomplete');
  if((f==='./'||f==='./index.html')&&!(await r.clone().text()).includes('id="poses"'))throw Error('Sign in required');
  await cache.put(f,r);
 }
})()));
self.addEventListener('message',e=>{if(e.data==='activate')e.waitUntil(self.skipWaiting())});
self.addEventListener('activate',event=>event.waitUntil((async()=>{
 for(const key of await caches.keys())if(key.startsWith('memory-hub-shell-')&&key!==CACHE)await caches.delete(key);
 await self.clients.claim();
})()));
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET')return;
 const url=new URL(event.request.url),base=new URL(self.registration.scope);
 if(url.origin!==base.origin)return;
 const match=files.find(path=>new URL(path,base).pathname===url.pathname);
 if(match)event.respondWith(caches.open(CACHE).then(c=>c.match(match)).then(cached=>cached||fetch(event.request)));
});
