(() => {
  if (globalThis.memoryHubPoll) { globalThis.memoryHubPoll(true); return; }
  let path = '', previous = '', last = '', sent = 0;
  const stopIds = ['stop-button','stop-generating-button','stop-response','stop-generation','stop-streaming','stop-generating','stop-response-button'];
  const stopLabel = /^(?:stop(?: model response| responding| generating(?: response)?| generation| response| streaming| answering)?|cancel (?:task|generation)|停止(?:生成(?:回覆|回應|回答|回复|响应)?|回覆|回應|回答|產生回覆|回复|响应|輸出|输出)?|取消任務)$/i;
  function visible(el) {
    return !!(el.getClientRects().length && getComputedStyle(el).visibility!=='hidden' &&
      !el.closest('[hidden],[aria-hidden="true"],[inert]'));
  }
  function readState() {
    if (location.hostname==='chatgpt.com' && location.pathname.startsWith('/codex/')) {
      const badge = document.querySelector('[data-testid="task-status"],[data-testid="task-status-badge"]');
      if (badge && visible(badge)) {
        const value=(badge.getAttribute('data-state') || badge.textContent).trim().toLowerCase();
        const map={running:'running',working:'running',queued:'queued',completed:'complete',failed:'error', 'awaiting approval':'approval','needs review':'approval','待審核':'approval',
                   '執行中':'running','排隊中':'queued','已完成':'complete','失敗':'error'};
        if (map[value]) return map[value];
      }
    }
    const buttons = document.querySelectorAll('button,[role="button"]');
    for (const el of buttons) {
      if (el.closest('aside,nav,article,[data-message-author-role],pre,code') || !visible(el)) continue;
      const labels=['aria-label','title','mattooltip','data-tooltip'].map(k=>(el.getAttribute(k)||'').trim());
      if (stopIds.includes(el.dataset.testid) || labels.some(s=>stopLabel.test(s) &&
        (!/^(stop|停止)$/i.test(s) || el.closest('form,[data-testid*="composer"],[class*="composer"],[class*="input-area"]')))) return 'running';
    }
    return previous==='running' || previous==='stopped' ? 'stopped' : 'unknown';
  }
  function poll(force=false) {
    if (!chrome.runtime?.id) return;
    const current = location.pathname;
    if (current!==path) { previous=''; path=current; }
    const landing=landingPage(location.hostname,current);
    if (!landing && !roomPath(location.hostname,current,true)) {
      if (last!=='outside') chrome.runtime.sendMessage({op:'leave'}).catch(()=>{});
      last='outside'; return;
    }
    const state=landing?'page':readState();
    const title=document.title.trim().slice(0,140);
    let detail={};
    // 頁面缺少工具元件時仍可回報分頁標題與狀態。
    if (!landing) {try {detail=activityContext(document,visible);} catch {}}
    const {project,activity,past,progress}=detail;
    const fingerprint=JSON.stringify([path,state,title,project,activity,past,progress]);
    previous=state;
    if (!force && last===fingerprint && Date.now()-sent<15000) return;
    last=fingerprint; sent=Date.now();
    chrome.runtime.sendMessage({op:'sample',path,state,title,project,activity,past,progress}).then(reply=>{
      if (reply?.error && last===fingerprint) sent=0;
      if (reply?.disabled) {
        observer.disconnect();
        clearInterval(heartbeat);
        removeEventListener('pageshow',wake);
        document.removeEventListener('visibilitychange',wake);
        delete globalThis.memoryHubPoll;
      }
    }).catch(()=>{ if (last===fingerprint) sent=0; });
  }
  globalThis.memoryHubPoll = poll;
  // Immediate updates for changing controls; bounded scans even during streaming.
  let timer;
  const observer=new MutationObserver(()=>{
    if (!timer) timer=setTimeout(()=>{timer=null;poll();},400);
  });
  observer.observe(document.documentElement,{subtree:true,childList:true,attributes:true,
    attributeFilter:['aria-label','title','data-state','hidden','aria-hidden','data-testid','aria-valuenow','value']});
  const heartbeat=setInterval(()=>poll(),5000);
  const wake=()=>poll(true);
  addEventListener('pageshow',wake);
  document.addEventListener('visibilitychange',wake);

  poll(true);
})();
