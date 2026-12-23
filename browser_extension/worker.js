importScripts('sites.js');
let port = null;
let connected = false;
let starting = null;
let lastError = '';
let hostVersion='';
const acknowledged=new Set();
const reported = new Set();
async function origins() {
  const allowed = (await chrome.permissions.getAll()).origins || [];
  return Object.keys(sites).filter(h => allowed.includes('https://'+h+'/*'));
}
async function link() {
  if (starting) return starting;
  if (port) return port;
  starting = (async () => {
    const hosts = await origins();
    const next = chrome.runtime.connectNative('com.memoryhub.chat');
    port = next;
    next.onMessage.addListener(reply => {
      if (port !== next) return;
      connected = reply.ok;
      hostVersion=reply.version||'';
      if(reply.ok && Number.isInteger(reply.tab) && reported.has(reply.tab))acknowledged.add(reply.tab);
      lastError = reply.ok ? '' : 'App 無法寫入狀態，請確認資料夾權限。';
    });
    next.onDisconnect.addListener(() => {
      const reason = chrome.runtime.lastError?.message;
      if (port !== next) return;
      port = null; connected = false; reported.clear();acknowledged.clear();
      lastError = reason || '本機連線已關閉';
    });
    next.postMessage({op:'hello', providers:hosts.map(h=>sites[h])});
    return next;
  })();
  try { return await starting; } finally { starting = null; }
}
async function send(data) {
  const target = await link();
  target.postMessage(data);
}
function scriptId(host) { return 'hub-'+host.replaceAll('.','-'); }
async function sync() {
  const hosts = await origins();
  // 本機程式離線時也完成授權與注入。已開啟的分頁會在下次心跳恢復回報。
  try { await send({op:'hello',providers:hosts.map(h=>sites[h])}); }
  catch (error) { lastError=String(error); }
  const registered=await chrome.scripting.getRegisteredContentScripts();
  const desired=hosts.map(host=>({
    id:scriptId(host),matches:['https://'+host+'/*'],
    js:['sites.js','activity.js','watch.js'],runAt:'document_idle'
  }));
  const obsolete=registered.filter(script=>!desired.some(entry=>entry.id===script.id));
  if (obsolete.length) await chrome.scripting.unregisterContentScripts({ids:obsolete.map(script=>script.id)});
  for (const entry of desired) {
    const previous=registered.find(script=>script.id===entry.id);
    if (!previous) await chrome.scripting.registerContentScripts([entry]);
    else if (String(previous.js)!==String(entry.js) || String(previous.matches)!==String(entry.matches) ||
             previous.runAt!==entry.runAt) await chrome.scripting.updateContentScripts([entry]);
    // 關閉或正在換頁的分頁不應中止其他已授權分頁的安裝。
    const open=await chrome.tabs.query({url:entry.matches[0]});
    await Promise.allSettled(open.map(tab=>chrome.scripting.executeScript({target:{tabId:tab.id},files:entry.js})));
  }
}
// Serialize permission changes, startup, and popup setup.
let pending = Promise.resolve();
function reconcile(reconnect=false) {
  pending = pending.catch(()=>{}).then(async()=>{
    if (reconnect) {
      // 手動重新連接時重開本機管道，讓新版登錄位置立即生效。
      if (starting) await starting.catch(()=>{});
      const previous=port;
      port=null;connected=false;hostVersion='';lastError='';
      reported.clear();acknowledged.clear();
      previous?.disconnect();
    }
    await sync();
  });
  return pending;
}
chrome.runtime.onInstalled.addListener(()=>reconcile().catch(()=>{}));
chrome.runtime.onStartup.addListener(()=>reconcile().catch(()=>{}));
chrome.permissions.onAdded.addListener(()=>reconcile().catch(()=>{}));
chrome.permissions.onRemoved.addListener(change=>{
  if (change.origins?.some(pattern=>pattern==='https://chatgpt.com/*')) {
    forgetCodex().catch(()=>{});
  }
  reconcile().catch(()=>{});
});
chrome.tabs.onRemoved.addListener(tab => {
  acknowledged.delete(tab);
  chrome.storage.session.remove('codex-'+tab);
  if (reported.delete(tab) && port) port.postMessage({op:'close',tab});
});
chrome.tabs.onUpdated.addListener((tab, change) => {
  if(change.status==='loading')acknowledged.delete(tab);
  if (change.status==='loading' && reported.delete(tab) && port) port.postMessage({op:'close',tab});
});
setInterval(()=>{
  if (port) send({op:'ping'}).catch(error=>{lastError=String(error);});
},20000);

// 使用者手動指定的工作對話以路徑雜湊保存，網站仍須有授權。
async function markedRoomKey(path) {
  const value=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(path));
  return 'codex-room-'+Array.from(new Uint8Array(value), byte=>byte.toString(16).padStart(2,'0')).join('');
}
async function forgetCodex() {
  const saved=Object.keys(await chrome.storage.local.get(null)).filter(key=>key.startsWith('codex-room-'));
  const previous=Object.keys(await chrome.storage.session.get(null)).filter(key=>key.startsWith('codex-'));
  await Promise.all([chrome.storage.local.remove(saved),chrome.storage.session.remove(previous)]);
}

async function handle(msg, sender) {
  if (sender.tab && ['sample','leave'].includes(msg.op)) {
    const tab = sender.tab.id;
    const url = new URL(sender.url);
    if (url.protocol!=='https:' || !sites[url.hostname] || !(await origins()).includes(url.hostname)) return {disabled:true};
    if (msg.op==='leave') { if (reported.delete(tab) && port) port.postMessage({op:'close',tab}); return; }
    const key = 'codex-'+tab;
    // SPA 可能在非同步讀取授權時換頁，使用內容腳本回報的 HTTP 同站路徑。
    const manual = url.hostname==='chatgpt.com' && roomPath(url.hostname,msg.path,true) &&
                   !roomPath(url.hostname,msg.path,false);
    let marked = false;
    if (manual) {
      const saved = await markedRoomKey(msg.path);
      marked = (await chrome.storage.local.get(saved))[saved] === true ||
               (await chrome.storage.session.get(key))[key]===msg.path;
    }
    if (!roomPath(url.hostname,msg.path,marked) && !landingPage(url.hostname,msg.path)) {
      if (reported.delete(tab) && port) port.postMessage({op:'close',tab});
      return;
    }
    reported.add(tab);
    await send({op:'room',tab,provider:sites[url.hostname],state:msg.state,title:msg.title,thread:msg.path,project:msg.project,activity:msg.activity,past:msg.past,progress:msg.progress});
    return;
  }
  if (sender.url!==chrome.runtime.getURL('popup.html')) return;
  if (msg.op==='setup') {
    if (msg.mark && (await origins()).includes('chatgpt.com')) {
      const tab = await chrome.tabs.get(msg.tab);
      const url = new URL(tab.url);
      if (url.origin==='https://chatgpt.com' && url.pathname===msg.mark &&
          roomPath(url.hostname,url.pathname,true) && !roomPath(url.hostname,url.pathname,false)) {
        const saved=await markedRoomKey(url.pathname);
        await chrome.storage.local.set({[saved]:true});
      }
    }
    await reconcile(true);
  } else if (msg.op==='check') {
    await link();
  }
  return {connected,lastError,hostVersion,roomSeen:acknowledged.has(msg.tab)&&reported.has(msg.tab)};
}
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
  handle(msg,sender).then(value=>reply(value || {}),err=>reply({error:String(err)}));
  return true;
});
