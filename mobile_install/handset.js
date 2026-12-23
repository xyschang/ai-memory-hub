'use strict';
const VERSION='2.5';
const states=portraitStates;
function read(key,fallback){
 try{return JSON.parse(localStorage.getItem('hub:'+key))??fallback}catch{return fallback}
}
function write(key,value){localStorage.setItem('hub:'+key,JSON.stringify(value))}
function remember(kind,title,detail){
 const rows=read('memory',[]);rows.unshift({kind,title,detail,stamp:Date.now()/1000});write('memory',rows);historyList(rows)
}
const settings=read('settings',{lines:['我在這裡。','今天想一起做些什麼？'],pose:'idle',selected:{}});
settings.selected??={};
settings.stateLines??={};
let builtInLines={};
function messageLines(state){
 if(state==='shared')return settings.lines;
 const lines=settings.stateLines[state];
 return Array.isArray(lines)?(lines.length?lines:settings.lines):(builtInLines[state]||settings.lines);
}
function save(title,detail){write('settings',settings);remember('設定',title,detail)}
let database;
function db(){
 if(!database)database=new Promise((resolve,reject)=>{
  const op=indexedDB.open('memory-hub-gallery',1);
  op.onupgradeneeded=()=>op.result.createObjectStore('images',{keyPath:'id'});
  op.onsuccess=()=>resolve(op.result);op.onerror=()=>reject(op.error);
 });
 return database;
}
async function images(){const d=await db();return new Promise((resolve,reject)=>{
 const req=d.transaction('images').objectStore('images').getAll();req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);
})}
async function storeImage(file,slot){const d=await db();const item={slot,name:file.name,id:crypto.randomUUID(),file};
 await new Promise((resolve,reject)=>{const tx=d.transaction('images','readwrite');tx.objectStore('images').add(item);tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error)});return item;
}
const urls=new Map();let items=[];
function imageUrl(item){if(!urls.has(item.id))urls.set(item.id,URL.createObjectURL(item.file));return urls.get(item.id)}
function world(){
 const slots={};
 for(const item of items){if(settings.selected[item.slot]===item.id)slots[item.slot]={kind:'image',src:imageUrl(item)}}
 const state=settings.pose||'idle';
 snapshot={messages:messageLines(state),slots,providers:[],rooms:[],state};
 $('run').textContent='手機工作台';refreshStudio(snapshot);clock();
}
function poses(){
 $('poses').replaceChildren(...Object.entries(states).map(([key,name])=>{
  const b=document.createElement('button'),pic=document.createElement('img');
  pic.src='assets/'+(studio.character||'xiaozi')+'/'+key+'.png';pic.alt='';b.append(pic,document.createTextNode(name));
  b.setAttribute('aria-pressed',String(settings.pose===key&&!settings.selected.character_image));b.onclick=()=>{
   settings.pose=key;delete settings.selected.character_image;save('切換人物姿勢',name);
   world();closeSheet();showPage('home');
  };return b;
 }));
}
function gallery(){
 const slot=$('slot').value;
 const buttons=items.filter(i=>i.slot===slot).map(i=>{
  const b=document.createElement('button'),pic=document.createElement('img');pic.src=imageUrl(i);pic.alt='';
  b.append(pic,document.createTextNode(i.name));b.onclick=()=>{settings.selected[slot]=i.id;save('套用圖庫素材',i.name);world();poses();$('galleryStatus').textContent='已套用 '+i.name};return b;
 });
 $('gallery').replaceChildren(...buttons);$('galleryStatus').textContent=buttons.length?'點圖片即可套用。':'還沒有收藏圖片。';
}
let registration,installationProblem='', refreshing=false;
if('serviceWorker' in navigator){
 navigator.serviceWorker.addEventListener('controllerchange',()=>{if(refreshing)location.reload()});
 navigator.serviceWorker.register('./sw.js',{updateViaCache:'none'}).then(r=>{registration=r}).catch(()=>{installationProblem='無法啟用離線模式，請確認已登入並使用 Safari 或 Chrome 開啟固定網址。'});
}
async function checkUpdate(){
 const status=$('updateStatus');status.textContent='正在檢查已發布的版本…';
 try{
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),12000);
  let res;
  try{res=await fetch('version.json',{cache:'no-store',signal:controller.signal})}finally{clearTimeout(timer)}
  if(!res.ok)throw Error();
  const latest=(await res.json()).version;
  if(latest===VERSION){status.textContent='目前已是最新版本 v'+VERSION+'。 '+installationProblem;return}
  if(!registration){status.textContent='發現 v'+latest+'。重新開啟固定網址以載入新版。';return}
  await registration.update();
  const worker=registration.installing;
  if(worker&&worker.state!=='installed'&&worker.state!=='activated'){
   await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(Error()),20000);
    worker.addEventListener('statechange',()=>{if(['installed','activated','redundant'].includes(worker.state)){clearTimeout(timer);worker.state==='redundant'?reject(Error()):resolve()}});
   });
  }
  if(registration.waiting){refreshing=true;registration.waiting.postMessage('activate');status.textContent='正在套用 v'+latest+'…'}
  else location.reload();
 }catch{status.textContent='未能取得新版。請確認網路或登入狀態，再按一次檢查更新。'}
}
function setupSheet(id){
 if(id==='upgrade'){$('sheetBody').querySelector('.version').textContent='v'+VERSION;$('updateApp').onclick=checkUpdate}
 if(id==='link'){
  const field=$('lanUrl'), feedback=$('linkStatus');
  try{field.value=sessionStorage.getItem('hub-lan')||''}catch{}
  $('lanForm').onsubmit=event=>{
   event.preventDefault();
   try{
    const raw=field.value.trim();
    const u=new URL(/^[0-9.]+:[0-9]+\//.test(raw)?'http://'+raw:raw);
    const a=u.hostname.split('.').map(Number);
    const privateIPv4=a.length===4&&(a[0]===10||a[0]===192&&a[1]===168||
       a[0]===172&&a[1]>=16&&a[1]<=31||a[0]===169&&a[1]===254);
    const local=privateIPv4&&(u.protocol==='https:'||(u.protocol==='http:'&&(u.port||/^http:\/\/[0-9.]+:80\//i.test(raw))));
    const tunnel=u.protocol==='https:'&&!u.port&&/^[a-z0-9-]+\.[a-z0-9-]+\.ts\.net$/.test(u.hostname);
    if((!local&&!tunnel)||u.username||u.password||u.search||u.hash||!/^\/[\w-]{12,40}\/?$/.test(u.pathname))throw Error();
    if(!u.pathname.endsWith('/'))u.pathname+='/';
    // 避開 HTTPS 頁面的區網 fetch，直接導航至電腦即時頁面。
    try{sessionStorage.setItem('hub-lan',u.href)}catch{}
    feedback.textContent='正在開啟電腦即時畫面…';
    location.assign(u.href);
   }catch{feedback.textContent='請貼上電腦顯示的完整網址，包含連線代碼。'}
  };
 }
 if(id==='personal'){
  poses();gallery();$('slot').onchange=gallery;
  const scope=$('messageScope'),field=$('lines'),restoreLines=$('restoreStateLines');
  scope.replaceChildren(...Object.entries({shared:'共用',...states}).map(([key,name])=>new Option(name,key)));
  scope.value=settings.pose in states?settings.pose:'idle';
  const populate=()=>{
   const selected=scope.value,custom=settings.stateLines[selected];
   field.value=(Array.isArray(custom)?custom:messageLines(selected)).join('\n');
   restoreLines.hidden=selected==='shared';
  };
  scope.onchange=populate;populate();
  $('saveLines').onclick=()=>{
   const selected=scope.value,lines=field.value.split('\n').map(v=>v.trim().slice(0,100)).filter(Boolean);
   if(selected==='shared')settings.lines=lines;else settings.stateLines[selected]=lines;
   save('更新浮動句子',scope.selectedOptions[0].textContent);world();closeSheet();
  };
  restoreLines.onclick=()=>{
   delete settings.stateLines[scope.value];
   save('恢復內建狀態句',scope.selectedOptions[0].textContent);world();populate();
  };
  $('restore').onclick=()=>{const field=$('slot');delete settings.selected[field.value];save('還原預設素材',field.selectedOptions[0].textContent);world();poses();gallery()};
  $('upload').onchange=async e=>{
   const file=e.target.files[0],slot=$('slot').value;if(!file)return;
   const status=$('galleryStatus');
   try{if(!['image/png','image/gif','image/jpeg','image/webp'].includes(file.type))throw Error('請使用 PNG、JPEG、GIF 或 WebP。');
    const picture=new Image(),testUrl=URL.createObjectURL(file);picture.src=testUrl;try{await picture.decode()}finally{URL.revokeObjectURL(testUrl)}
    const item=await storeImage(file,slot);items.push(item);settings.selected[slot]=item.id;save('收藏並套用圖片',file.name);world();
    if(document.contains(status)){poses();gallery();status.textContent='已儲存在手機圖庫。'}
   }catch(err){status.textContent='未能儲存圖片。'+(err.message||'請檢查可用儲存空間。')}
  };
 }
}
$('quickUpdate').onclick=()=>{sheet('upgrade');checkUpdate()};
if(read('version','')!==VERSION){remember('版本','已開啟 v'+VERSION,'手機版');write('version',VERSION)}
$('rooms').textContent='可連到自己的電腦查看 Codex、Claude、Grok 或 Gemini 的即時任務。';
world();images().then(saved=>{items=saved;world();if($('gallery'))gallery()}).catch(()=>{});
fetch('messages.json').then(response=>{
 if(!response.ok)throw Error();
 return response.json();
}).then(data=>{builtInLines=data;world()}).catch(()=>{});
historyList(read('memory',[]));weatherText();if(weatherNote)sheet('weather');setInterval(clock,1000);
