'use strict';
const $=id=>document.getElementById(id);
const themes={'深海藍':['#101c2b','#172a3e','#253d52','#b6e6fb'],'櫻花粉':['#2d202a','#3c2939','#53374a','#ffc5db'],'霧白':['#f1eff4','#fff','#eae6ef','#654e80']};
let snapshot={}, tab='', lastSlots='', start=Date.now(), msgKey='', focusBefore=null, weatherNote='', updateTimer, fetching=false;
function savedWeather(){try{return JSON.parse(localStorage.getItem('hub-apple-weather'))}catch{return null}}
function weatherText(){
 const w=savedWeather();
 const age=w?Date.now()-w.at:Infinity;
 $('weatherValue').textContent=w?(age>3600000?'上次 · ':'')+w.value:'所在地天氣';
 return weatherNote || (w?'上次查詢　'+new Date(w.at).toLocaleString('zh-TW')+'　'+w.value:'點下方按鈕，讓 Apple 天氣依 iPhone 當前位置查詢。');
}
const params=new URLSearchParams(location.search);
if(params.has('wx')){
 const result=(params.get('result')||'').trim().slice(0,120);
 if(params.get('wx')==='ok' && result){
  try{localStorage.setItem('hub-apple-weather',JSON.stringify({value:result,at:Date.now()}))}catch{weatherNote='無法儲存。這次的天氣為 '+result}
 }else{weatherNote=params.get('wx')==='cancel'?'已取消。可再次點選更新。':'沒有收到天氣，請檢查捷徑名稱、定位權限及最後的文字動作。'}
 history.replaceState(null,'',location.pathname);
}
function sheet(id){
 focusBefore=document.activeElement;
 $('sheetTitle').textContent={connect:'連接 AI',weather:'所在地天氣',phone:'手機測試',posePreview:'角色狀態預覽',remote:'手機交辦'}[id];
 $('sheetBody').replaceChildren($(id).content.cloneNode(true));
 if(id==='weather'){
  $('reading').textContent=weatherText();
  const base=location.origin+location.pathname;
  const args=new URLSearchParams({name:'Memory Hub 天氣','x-success':base+'?wx=ok','x-cancel':base+'?wx=cancel','x-error':base+'?wx=error'});
  $('getWeather').href='shortcuts://x-callback-url/run-shortcut?'+args.toString().replace(/\+/g,'%20');
 }
 if(id==='posePreview')setupPosePreview();
 if(id==='remote')setupRemote();
 $('overlay').hidden=false;document.body.classList.add('modal');document.querySelector('main').inert=true;$('sheetBody').scrollTop=0;$('done').focus();
}
function closeSheet(){$('overlay').hidden=true;document.body.classList.remove('modal');document.querySelector('main').inert=false;focusBefore?.focus()}
$('done').onclick=closeSheet;$('overlay').onclick=e=>{if(e.target===$('overlay'))closeSheet()};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('overlay').hidden)closeSheet()});
$('weatherChip').onclick=()=>sheet('weather');
document.querySelectorAll('[data-sheet]').forEach(b=>b.onclick=()=>sheet(b.dataset.sheet));
function showPage(id,taskId=null){
 for(const page of ['home','tasks','artGallery','memory','review','prefs'])$(page).hidden=page!==id;
 const home=id==='home';document.body.classList.toggle('innerPage',!home);
 for(const n of document.querySelectorAll('[data-nav]')){
  if(n.dataset.nav===(id==='artGallery'?'prefs':id))n.setAttribute('aria-current','page');
  else n.removeAttribute('aria-current');
 }
 if(id==='artGallery')updateGallery();
 if(id==='review')loadHumanReviews(taskId);
 window.scrollTo(0,0);
}
document.querySelectorAll('[data-nav]').forEach(b=>b.onclick=()=>showPage(b.dataset.nav));
$('galleryNav').onclick=()=>showPage('artGallery');
$('pairBanner').onclick=()=>sheet('remote');
function board(){
 const providers=snapshot.providers||[],rows=snapshot.rooms||[];
 if(!providers.includes(tab))tab=providers[0]||'';
 $('providers').replaceChildren(...providers.map(name=>{
  const b=document.createElement('button');b.textContent=name;b.classList.toggle('active',name===tab);b.setAttribute('aria-pressed',String(name===tab));b.onclick=()=>{tab=name;board()};return b;
 }));
 const items=rows.filter(r=>r.provider===tab).map(r=>{
  const row=document.createElement('div'),title=document.createElement('strong'),meta=document.createElement('small');
  row.className='room';title.textContent=r.title;meta.textContent=r.label+'　·　'+new Date(r.seen*1000).toLocaleTimeString('zh-TW',{hour:'2-digit',minute:'2-digit'});
  row.append(title,meta);
  if(r.task_id){
   row.dataset.taskId=r.task_id;
   const id=document.createElement('small');
   id.className='task-id';id.textContent=r.task_id;row.append(id);
  }
  if(!r.task_id||['running','queued','stale','error'].includes(r.state))row.append(taskProgress(r));
  if(r.activity){const note=document.createElement('p');note.textContent=(r.past?'最近已執行 · ':'活動 · ')+r.activity;row.append(note)}
  return row;
 });
 if(!items.length){const p=document.createElement('p');p.textContent=tab?'等待這個 AI 的聊天室回報。':'前往「連接 AI」，在電腦上授權第一個聊天室。';items.push(p)}
 $('rooms').replaceChildren(...items);
 const top=rows[0];$('provider').textContent=top?.provider||'Memory Hub';$('run').textContent=top?.label||(providers.length?'已連接':'待連接');
 $('task').textContent=top?.title||(providers.length?'等待聊天室回報':'前往任務頁連接 AI 聊天室');
}
function historyList(rows){
 const list=$('historyList');
 list.replaceChildren(...(rows||[]).map(row=>{
  const card=document.createElement('div'),label=document.createElement('small'),title=document.createElement('strong'),detail=document.createElement('p');
  card.className='room';label.textContent=row.kind+' · '+new Date(row.stamp*1000).toLocaleString('zh-TW');
  title.textContent=row.title;detail.textContent=row.detail;card.append(label,title,detail);return card;
 }));
 if(!list.children.length)list.textContent='設定變更與已確認完成的任務會出現在這裡。';
}
function media(s){
 const slots=s.slots||{},key=JSON.stringify(slots);
 if(key!==lastSlots){lastSlots=key;
  for(const [name,parent] of [['character_image','person'],['character_bg_image','back'],['system_bg_image','wallLayer']]){
   const layer=$(parent),v=slots[name];layer.replaceChildren();
   if(v){const el=document.createElement(v.kind==='video'?'video':'img');
    if(v.kind==='video'){el.autoplay=true;el.playsInline=true;el.muted=true;el.loop=true}else el.alt='';
    el.src=v.src;layer.append(el);}
  }
 }
 $('person').style.setProperty('--scale',String(s.scale||1));$('person').style.setProperty('--dx',(s.x/3.56||0)+'%');$('person').style.setProperty('--dy',(s.y/5.19||0)+'%');
}
function clock(){
 const d=new Date();$('clock').textContent=d.toLocaleTimeString('zh-TW',{hour:'2-digit',minute:'2-digit',hour12:false});
 $('date').textContent=d.toLocaleDateString('zh-TW',{month:'long',day:'numeric',weekday:'long'});
 bubbleClock();
}
async function update(){
 if(fetching)return;
 clearTimeout(updateTimer);fetching=true;
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),8000);
 try{
  const r=await fetch('status',{cache:'no-store',signal:controller.signal});
  $('pairBanner').hidden=r.status!==403;
  if(r.status===403){
   snapshot={state:'idle',...await r.json()};clearMobileGrant();refreshStudio(snapshot);
   $('nextReview').hidden=true;
   historyList([]);clearHumanReviews();board();$('offline').hidden=true;$('run').textContent='待配對';
   $('task').textContent='請在電腦產生配對碼。';paintRemote();return;
  }
  if(!r.ok)throw Error();
  const s=await r.json();const changed=JSON.stringify([snapshot.providers,snapshot.rooms])!==JSON.stringify([s.providers,s.rooms]);
  const reconnected=$('offline').hidden===false;
  const next=s.nextReview, shortcut=$('nextReview');
  shortcut.hidden=!next;
  if(next){
    shortcut.textContent=next.state+' · v'+next.version+'　'+next.title+' ›';
    shortcut.onclick=()=>showPage('review',next.task_id);
  }
  snapshot=s;mobilePaired=true;refreshStudio(s);historyList(s.history);refreshRemote();
  if(reconnected&&!$('review').hidden)loadHumanReviews();
  const colors=themes[s.theme]||['#191820','#292733','#332f3e','#d4bef1'];
  const light=s.theme==='霧白';
  const props={'--bg':colors[0],'--surface':colors[1],'--card':colors[2],'--accent':colors[3],'--text':light?'#24222d':'#faf7ff','--sub':light?'#60596c':'#c2bacb','--muted':light?'#e6dcef':'#49414f','--line':light?'#d9d4df':'#4a4353','--ink':light?'#ffffff':'#30243d'};
  for(const [k,v] of Object.entries(props))document.documentElement.style.setProperty(k,v);
  if(changed||!$('offline').hidden)board();$('offline').hidden=true;clock();
 }catch{refreshStudio({state:'idle'});snapshot={state:'idle'};homeProgress({state:'stale'});$('reviewList').textContent='連線中斷，等待新的任務狀態。';$('connectionInfo').textContent='桌面已離線 · v'+LIVE_VERSION;snapshot.liveSpeech='';snapshot.providers=[];snapshot.rooms=[];board();historyList([]);clearHumanReviews();$('offline').hidden=false;$('run').textContent='已離線';$('task').textContent='等待桌面恢復連線';$('rooms').textContent='連線中斷，等待新的聊天室狀態。'}
 finally{if(!$('offline').hidden)$('nextReview').hidden=true;clearTimeout(timeout);fetching=false;updateTimer=setTimeout(update,3000)}
}
document.addEventListener('DOMContentLoaded',()=>{clock();weatherText();if(weatherNote)sheet('weather');update();setInterval(clock,1000)});
