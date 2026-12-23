var sites = {
  'chatgpt.com': 'Codex', 'claude.ai': 'Claude', 'grok.com': 'Grok', 'gemini.google.com': 'Gemini'
};
function landingPage(host,path) {
  const homes={'chatgpt.com':/^\/codex\/?$/, 'claude.ai':/^\/(?:new\/?)?$/, 'grok.com':/^\/$/, 'gemini.google.com':/^\/(?:u\/\d+\/)?(?:app\/?)?$/};
  return homes[host]?.test(path) || false;
}
function roomPath(host, path, marked) {
  if (host === 'chatgpt.com') {
    return /^\/codex\/(?:cloud\/)?(?:tasks?|t)\/[^/]+/.test(path) ||
      (marked && /^\/(?:g\/[^/]+\/)?c\/[^/]+/.test(path));
  }
  if (host === 'claude.ai') return /^\/(?:chat|code(?:\/session)?)\/[^/]+/.test(path);
  if (host === 'grok.com') return /^\/(?:c|chat)\/[^/]+/.test(path);
  if (host === 'gemini.google.com') return /^\/(?:u\/\d+\/)?app\/[^/]+/.test(path);
  return false;
}
