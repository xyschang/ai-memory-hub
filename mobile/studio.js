'use strict';
const roster={xiaozi:'小紫',arei:'阿澪',xiaolin:'小凜',ling:'零',xiaonai:'小奈',tuer:'兔兒'};
const scenery={cafe:'雨巷咖啡館',observatory:'日出觀星台',garden:'月光溫室',folds:'原有漸層'};
const portraitStates={idle:'待機',running:'執行中',complete:'已完成',approval:'待審核',error:'錯誤',queued:'排隊中'};
const motions=Object.keys(portraitStates);
function portraitFile(person,state){
 const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
 return 'assets/'+person+'/'+(reduced?state+'.png':state==='idle'?'portrait-idle.webp':state+'.webp');
}
const installedView=document.documentElement.dataset.mode==='installed';
const prefsKey='hub:studio:desktop:'+location.hostname;
function loadStudio(){
 // 優先保留本機網址的舊偏好；新設定在目前來源寫入。
 try{return JSON.parse(localStorage.getItem(prefsKey)||localStorage.getItem('hub:studio:desktop:'+location.host))||{}}catch{return {}}
}
const studio=loadStudio();
studio.names??={};studio.positions??={};
function persistStudio(title,detail){
 try{localStorage.setItem(prefsKey,JSON.stringify(studio));if(installedView&&title)remember('設定',title,detail)}
 catch{ $('studioStatus').textContent='這個瀏覽器目前無法儲存設定。' }
}
function displayName(key,s){
 return studio.names[key]||s.names?.[key]||roster[key]||s.characterName||'自選人物';
}
function sceneUrl(key){return key==='folds'?'folds.jpg':'assets/scenes/'+key+'.jpg'}
let previewState='', previewLines={};
function choosePreview(state){
 previewState=state;closeSheet();showPage('home');refreshStudio(snapshot);clock();
}
function setupPosePreview(){
 $('poses').replaceChildren(...Object.entries(portraitStates).map(([key,label])=>{
  const button=document.createElement('button');
  button.textContent=label;button.setAttribute('aria-pressed',String(previewState===key));
  button.onclick=()=>choosePreview(key);return button;
 }));
 $('resumeLive').onclick=()=>choosePreview('');
 fetch('messages.json').then(response=>{
  if(!response.ok)throw Error();
  return response.json();
 }).then(data=>{previewLines=data;clock()}).catch(()=>{});
}
$('poseBadge').onclick=()=>choosePreview('');
let activeKey='',lastChoices='',drag=null,currentScene='',lastState={};
function currentChoices(s){
 const result=Object.keys(roster).map(id=>[id,displayName(id,s)]);
 if(installedView){
  for(const it of items.filter(it=>it.slot==='character_image'))result.push([it.id,studio.names[it.id]||it.name]);
 }else{
  result.unshift(['follow','跟隨電腦']);
 }
 return result;
}
function taskProgress(room){
 if(room?.task_id&&['approval','revision_requested','rejected','approved'].includes(room.state)){
  const status=document.createElement('small');
  status.textContent=room.activity||room.label;
  return status;
 }
 const group=document.createElement('div'), track=document.createElement('div'),fill=document.createElement('span'),caption=document.createElement('small');
 group.className='progressGroup';track.className='progressTrack';
 const numeric=room && room.state!=='stale' && typeof room.progress==='number' && Number.isFinite(room.progress) && room.progress>=0 && room.progress<=100;
 track.setAttribute('role','progressbar');track.setAttribute('aria-label','任務進度');
 let message;
 if(numeric){
  const percent=Math.round(room.progress);
  fill.style.width=percent+'%';track.setAttribute('aria-valuenow',String(percent));message='任務進度 '+percent+'%';
 }else if(room?.state==='running'){
  track.classList.add('indeterminate');message='執行中 · 等待 AI 回報百分比';
 }else if(room?.state==='complete'){
  fill.style.width='100%';message='AI 已回報完成';
 }else{
  message=room ? ({queued:'已排隊，等待開始',approval:'等待審核',stale:'連線中斷，等待新的進度',error:'任務異常',stopped:'生成已停止'}[room.state]||'等待 AI 回報進度') : (installedView?'連線至電腦即時畫面可查看進度':'等待聊天室回報');
 }
 track.setAttribute('aria-valuetext',message);caption.textContent=message;track.append(fill);group.append(track,caption);return group;
}
let progressSignature='';
function homeProgress(room){
 const key=JSON.stringify([room?.state,room?.progress,room?.review_version,room?.activity]);
 if(key!==progressSignature){progressSignature=key;$('homeProgress').replaceChildren(taskProgress(room))}
}
function refreshStudio(s){
 lastState=s;homeProgress(s.rooms?.[0]);
 const choices=currentChoices(s);
 const preference=installedView ? (settings.selected.character_image||studio.character) : studio.character;
 // 舊版手機可能保存服裝人物 ID，失效選擇回到「跟隨電腦」。
 const selected=choices.some(([id])=>id===preference)?preference:choices[0][0];
 const actual=selected==='follow'?(Object.hasOwn(roster,s.characterKey)?s.characterKey:'arei'):selected;
 activeKey=actual;
 const charSelect=$('characterPicker'), hash=JSON.stringify(choices);
 if(hash!==lastChoices){charSelect.replaceChildren(...choices.map(([key,name])=>new Option(name,key)));lastChoices=hash}
 charSelect.value=selected;
 currentScene=studio.scene||(installedView?'cafe':'follow');
 const slots={...s.slots};
 const converted={approved:'complete',rejected:'error',revision_requested:'approval',stale:'error'}[s.state]||s.state;
 const state=previewState||(motions.includes(converted)?converted:'idle');
 const person=Object.hasOwn(roster,actual)?actual:previewState?'arei':'';
 if(person)slots.character_image={src:portraitFile(person,state),kind:'image'};
 $('poseBadge').hidden=!previewState;
 if(previewState)$('poseBadge').textContent='預覽 · '+portraitStates[previewState]+'  ×';
 if(currentScene!=='follow' && !(installedView && settings.selected.character_bg_image))slots.character_bg_image={src:sceneUrl(currentScene),kind:'image'};
 if(installedView){
  $('provider').textContent=choices.find(([id])=>id===actual)?.[1]||'工作台';
  $('task').textContent='目前姿勢 · '+states[state];
 }
 // 手機維持全身構圖，縮放與位移由手機畫面管理。
 media({...s,slots,scale:1,x:0,y:0});
 applyPersonOffset();
 const reviews=(s.rooms||[]).filter(room=>room.state==='approval');
 const reviewList=$('reviewList');reviewList.replaceChildren();
 for(const room of reviews){
  const row=document.createElement('article');row.className='room';
  const name=document.createElement('strong');name.textContent=room.title;
  const state=document.createElement('small');state.textContent=room.provider+' · '+(room.activity||room.label||'等待審核');
  row.append(name,state);reviewList.append(row);
 }
 if(!reviews.length)reviewList.textContent=installedView?'開啟電腦即時畫面即可查看待審核任務。':'目前沒有回報待審核的任務。';
 $('connectionInfo').textContent=(installedView?'手機模式':String((s.providers||[]).length)+' 個 AI 已連接')+' · v'+LIVE_VERSION;
 setBubblePosition();updateGallery();
 const count=(s.rooms||[]).filter(r=>r.state==='running').length, badge=$('taskCount');
 badge.hidden=!count;badge.textContent=String(count);
}
function setBubblePosition(){
 const w=$('world'),bubble=$('speech');
 if(bubble.hidden||!w.clientWidth||!bubble.offsetWidth)return;
 const saved=studio.positions[activeKey]||(!installedView&&(!studio.character||studio.character==='follow')&&lastState.speechAnchor)||[.76,.22];
 const pad=10,width=bubble.offsetWidth,height=bubble.offsetHeight;
 const cx=Math.max(pad+width/2,Math.min(w.clientWidth-pad-width/2,saved[0]*w.clientWidth));
 const cy=Math.max(57+height/2,Math.min(w.clientHeight-17-height/2,saved[1]*w.clientHeight));
 bubble.style.left=cx+'px';bubble.style.top=cy+'px';bubble.classList.toggle('leftSide',cx<w.clientWidth/2);
}
function bubbleClock(){
 const state=previewState||snapshot.state||'idle';
 const lines=(previewState?previewLines[state]:snapshot.messages)||[];
 const notice=previewState?'':snapshot.liveSpeech||'';
 // 保留即時播報，十秒後顯示一條狀態句。任務內容變動時不用重頭輪播。
 const key=JSON.stringify([state,Boolean(notice),lines]);
 if(key!==msgKey){msgKey=key;start=Date.now()}
 const elapsed=Math.floor((Date.now()-start)/1000);
 const sentence=lines.length?lines[Math.floor(elapsed/20)%lines.length]:'';
 const text=elapsed%20<10?(notice||sentence):(notice?sentence||notice:'');
 if(text || !drag)$('speech').textContent=text;
 $('speech').hidden=!text&&!drag;
 setBubblePosition();
}
const bubbleEl=$('speech');
bubbleEl.addEventListener('pointerdown',e=>{
 if(e.button!==0)return;
 const rect=bubbleEl.getBoundingClientRect();
 drag={id:e.pointerId,dx:e.clientX-rect.left-rect.width/2,dy:e.clientY-rect.top-rect.height/2,key:activeKey};
 bubbleEl.setPointerCapture(e.pointerId);
});
bubbleEl.addEventListener('pointermove',e=>{
 if(!drag||e.pointerId!==drag.id||activeKey!==drag.key)return;
 const b=$('world').getBoundingClientRect();
 studio.positions[activeKey]=[(e.clientX-b.left-drag.dx)/b.width,(e.clientY-b.top-drag.dy)/b.height].map(v=>Math.max(0,Math.min(1,v)));
 setBubblePosition();
});
function endDrag(e){if(!drag||e.pointerId!==drag.id)return;drag=null;persistStudio();setBubblePosition()}
bubbleEl.addEventListener('pointerup',endDrag);bubbleEl.addEventListener('pointercancel',endDrag);
bubbleEl.addEventListener('keydown',e=>{
 const steps={ArrowUp:[0,-.04],ArrowDown:[0,.04],ArrowLeft:[-.04,0],ArrowRight:[.04,0]};
 if(!steps[e.key])return;e.preventDefault();
 const pos=studio.positions[activeKey]||[.76,.22];studio.positions[activeKey]=pos.map((v,i)=>Math.max(0,Math.min(1,v+steps[e.key][i])));
 setBubblePosition();persistStudio();
});
window.addEventListener('resize',setBubblePosition);
$('characterPicker').onchange=e=>{
 const id=e.target.value;
 if(installedView){
  if(roster[id]){studio.character=id;delete settings.selected.character_image}
  else settings.selected.character_image=id;
  write('settings',settings);persistStudio('切換人物',e.target.selectedOptions[0].text);world();
 }else{studio.character=id;persistStudio();refreshStudio(snapshot)}
};
function updateGallery(){
 if($('artGallery').hidden)return;
 const active=currentScene||'cafe';
 const select=$('scenery');
 if(!select.options.length){
  if(!installedView)select.add(new Option('跟隨電腦','follow'));
  for(const [key,name] of Object.entries(scenery))select.add(new Option(name,key));
 }
 select.value=active;
 const scene=active==='follow'?(snapshot.scene||'cafe'):active;
 $('sceneSample').src=(active==='follow'&&snapshot.slots?.character_bg_image?.kind==='image')?snapshot.slots.character_bg_image.src:sceneUrl(scene);
 $('nickname').placeholder=displayName(activeKey,snapshot);
}
$('scenery').onchange=e=>{
 studio.scene=e.target.value;
 if(installedView){delete settings.selected.character_bg_image;write('settings',settings)}
 persistStudio('切換人物背景',e.target.selectedOptions[0].text);
 if(installedView)world();else refreshStudio(snapshot);
};

$('nickSave').onclick=()=>{
 const value=$('nickname').value.trim();if(!value){$('studioStatus').textContent='請先輸入人物名稱。';return}
 studio.names[activeKey]=value;persistStudio('修改人物名稱',value);
 $('nickname').value='';refreshStudio(snapshot);$('studioStatus').textContent='人物選單已更新。';
};
$('resetSpeech').onclick=()=>{delete studio.positions[activeKey];persistStudio('重設對話框位置',displayName(activeKey,snapshot));setBubblePosition();$('studioStatus').textContent='已恢復角色右上方的位置。'};
let promptSpec;
async function buildPrompt(){
 try{
  if(!promptSpec){const r=await fetch('prompts.json');if(!r.ok)throw Error();promptSpec=await r.json()}
  $('promptOutput').value='角色：'+($('subject').value.trim()||'我的角色')+'。'+promptSpec.medium[$('medium').value]+promptSpec.style[$('artStyle').value]+promptSpec.layout;
 }catch{$('copyNotice').textContent='讀取提示詞失敗，請重新連線再展開。'}
}
$('promptDetails').ontoggle=()=>{if($('promptDetails').open)buildPrompt()};
for(const id of ['medium','artStyle','subject'])$(id).addEventListener('input',buildPrompt);
$('copyPrompt').onclick=async()=>{
 const field=$('promptOutput');if(!field.value)await buildPrompt();if(!field.value)return;
 try{if(!navigator.clipboard)throw Error();await navigator.clipboard.writeText(field.value);$('copyNotice').textContent='已複製，可貼到作圖 AI。'}
 catch{field.focus();field.select();$('copyNotice').textContent=document.execCommand('copy')?'已複製，可貼到作圖 AI。':'已選取文字，請使用系統的「複製」。'}
};

let movingPerson=null;
function applyPersonOffset(){
 const xy=studio.offsets?.[activeKey]||[0,0];
 $('person').style.translate=xy[0]+'% '+xy[1]+'%';
}
const figure=$('person');
figure.addEventListener('pointerdown',e=>{
 if(e.button!==0)return;
 const [x,y]=studio.offsets?.[activeKey]||[0,0];
 movingPerson={id:e.pointerId,key:activeKey,x,y,startX:e.clientX,startY:e.clientY};
 figure.setPointerCapture(e.pointerId);
});
figure.addEventListener('pointermove',e=>{
 const d=movingPerson;if(!d||d.id!==e.pointerId||d.key!==activeKey)return;
 studio.offsets??={};
 studio.offsets[activeKey]=[d.x+(e.clientX-d.startX)*100/figure.clientWidth,d.y+(e.clientY-d.startY)*100/figure.clientHeight].map(v=>Math.max(-35,Math.min(35,v)));
 applyPersonOffset();
});
for(const ev of ['pointerup','pointercancel'])figure.addEventListener(ev,e=>{
 if(movingPerson?.id===e.pointerId){movingPerson=null;persistStudio()}
});
$('centerPerson').onclick=()=>{if(studio.offsets)delete studio.offsets[activeKey];applyPersonOffset();persistStudio()};
