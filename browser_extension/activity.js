// Only inspect visible status controls in the conversation. Never inspect message prose.
function activityContext(doc,isVisible) {
  const projectNode=doc.querySelector('header [data-testid="project-name"],main [data-testid="project-name"],nav[aria-label*="readcrumb"] a[href*="/project"],header a[href*="/project/"]');
  const project=projectNode && isVisible(projectNode) ? projectNode.textContent.trim().slice(0,90) : '';
  function outsideChat(el){
    return el.closest('nav,aside,pre,code,textarea,[contenteditable=true],[data-message-author-role="user"],[data-testid="user-message"],.markdown,.prose');
  }
  const scope='main,[role="main"],[data-testid="conversation-panel"]';
  const turnSelector='[data-testid^="conversation-turn-"],[data-message-author-role],[data-testid="user-message"],[data-testid="assistant-message"]';
  const turns=Array.from(doc.querySelectorAll(turnSelector)).filter(el=>el.closest(scope)&&isVisible(el));
  const newest=turns.at(-1);
  function belongsToCurrentTurn(node){
    if(!newest)return true;
    const enclosing=node.closest(turnSelector);
    return !enclosing || enclosing===newest || enclosing.contains(newest) || newest.contains(enclosing);
  }
  let activity='',past=false;
  const sources='[role="status"],[data-testid*="tool-status"],[data-testid*="tool-activity"],[data-testid*="tool-summary"],[data-testid*="activity-summary"],button[aria-expanded],summary,[data-message-author-role="assistant"] button,[data-testid*="conversation-turn-"] [role="button"],main button';
  const candidates=Array.from(doc.querySelectorAll(sources)).reverse();
  for(const node of candidates) {
    if(!node.closest(scope)||outsideChat(node)||!isVisible(node)||!belongsToCurrentTurn(node))continue;
    const body=(node.innerText||node.textContent||'').trim().replace(/\s+/g,' ');
    const a=(node.getAttribute('aria-label')||'').trim();
    const label=(body.length<=240&&body?body:a).slice(0,240);
    if(!label)continue;
    const recognized=describeToolActivity(label);
    if(recognized){({activity,past}=recognized);break}
  }
  let progress=null;
  for(const node of Array.from(doc.querySelectorAll('progress,[role="progressbar"]')).reverse()){
    if(!node.closest(scope)||outsideChat(node)||!isVisible(node)||!belongsToCurrentTurn(node))continue;
    const container=node.closest('[data-testid*="task-progress"],[data-testid*="task-status"],[data-testid*="generation-progress"],[data-testid*="tool-status"]');
    const hint=[node.getAttribute('aria-label'),node.getAttribute('data-testid')].join(' ');
    if(!container && !/(?:task|generation|response|tool)[- _]?(?:progress|completion)|任務進度|生成進度|執行進度/i.test(hint))continue;
    const html=node.tagName==='PROGRESS',raw=node.getAttribute(html?'value':'aria-valuenow');
    const lo=html?0:Number(node.getAttribute('aria-valuemin')??0);
    const hi=Number(node.getAttribute(html?'max':'aria-valuemax')??(html?1:100));
    if(raw===null||raw.trim()==='')continue;
    const val=Number(raw);
    if(Number.isFinite(val)&&Number.isFinite(lo)&&Number.isFinite(hi)&&hi>lo&&val>=lo&&val<=hi){
      progress=Math.round((val-lo)*100/(hi-lo));break;
    }
  }
  return {project,activity,past,progress};
}
function describeToolActivity(label){
  const commands=label.match(/(?:^|[、,;· ]|and )(ran|running|executed|executing)\s+(\d{1,5})\s+commands?\b/i) ||
    label.match(/(已執行|正在執行|執行了?)\s*(\d{1,5})\s*(?:個|項|條)?(?:指令|命令)/);
  const parts=[];
  let past=/^(ran|used|explored|searched|read files?\b|executed|已|完成)/i.test(label);
  if(commands){
    past=/^(ran|executed|已執行|執行了)$/i.test(commands[1]);
    parts.push('執行 '+commands[2]+' 個指令');
  }
  const toolMatch=label.match(/(?:^|[、,;· ]|和)(?:used|using|使用(?:了)?)\s*([A-Za-z][\w .&+\-]*(?:(?:和|及|、)\s*[A-Za-z][\w .&+\-]*)*)/i);
  if(toolMatch){
    const list=toolMatch[1].split(/(?:\s+and\s+|和|及|、|,)/i).map(s=>s.trim()).filter(s=>s.length<=36&&!/^(explor|read |search|ran |writ|edit|execut)/i.test(s)).slice(0,4);
    if(list.length)parts.push('使用 '+list.join(' 和 '));
  }
  if(/(?:explor(?:ed|ing) files|檢視檔案|瀏覽檔案|探索檔案)/i.test(label))parts.push('查看檔案');
  else if(/^(?:read(?:ing)? (?:file|document)|讀取[文件檔])/i.test(label))parts.push('讀取檔案');
  if(/^(?:search(?:ing|ed)(?: the web| files)?\b|web search|搜尋)/i.test(label))parts.push('搜尋資料');
  if(!commands && /^(?:run(?:ning)? (?:code|command)|executing|執行程式)/i.test(label))parts.push('執行程式');
  if(/^(?:edit(?:ed|ing) files?|apply(?:ing)? patch|編輯檔案)/i.test(label))parts.push('編輯檔案');
  if(/^(?:thinking|reasoning|思考中)/i.test(label))parts.push('思考');
  if(!parts.length)return null;
  return {activity:parts.join('、').slice(0,150),past};
}
