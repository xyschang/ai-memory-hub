(async()=>{
  const el=id=>document.getElementById(id);
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  const url = new URL(tab?.url || 'about:blank');
  const name=sites[url.hostname], pattern='https://'+url.hostname+'/*';
  const manual=name==='Codex' && /^\/(?:g\/[^/]+\/)?c\/[^/]+/.test(url.pathname);
  const info=el('info'), btn=el('enable'), remove=el('remove'), status=el('status');
  async function refresh(){
    const allowed= name && await chrome.permissions.contains({origins:[pattern]});
    info.textContent=name ? '在本機顯示 '+name+' 已開啟的聊天室標題與生成狀態。' : '請先開啟 Codex、Claude、Grok 或 Gemini 的官方聊天室。';
    btn.hidden=!name;
    btn.textContent=manual?'追蹤此 Codex 工作聊天室':(allowed?'重新連接 '+name:'連接 '+name);
    remove.hidden=!allowed;
    let r=await chrome.runtime.sendMessage({op:'check',tab:tab.id});
    const repair='請在桌面「瀏覽器連線 → 安裝」重新註冊，再重新整理聊天室。';
    if (r.connected) {
      const version=chrome.runtime.getManifest().version;
      status.textContent=r.hostVersion!==version?'已連到另一版本的連接器。'+repair:
        r.roomSeen?'本分頁已回報給桌面連接器。':'桌面連接器已就緒，等待這個聊天室回報。';
    } else {
      const detail=r.error||r.lastError;
      status.textContent=detail?'未連到桌面。'+repair+'（'+detail+'）':'正在確認本機連線…';
    }
  }
  btn.onclick=async()=>{
    try{
      if (!await chrome.permissions.request({origins:[pattern]})) {status.textContent='未授權此網站';return;}
      const r=await chrome.runtime.sendMessage({op:'setup',tab:tab.id,mark:manual?url.pathname:null});
      if (r.error) {status.textContent=r.error;return;}
      await refresh();setTimeout(refresh,600);
    }catch(err){status.textContent=String(err);}
  };
  remove.onclick=async()=>{
    try {
      await chrome.permissions.remove({origins:[pattern]});
      await refresh();
    } catch (error) { status.textContent=String(error); }
  };
  await refresh();setTimeout(refresh,600);
})();
