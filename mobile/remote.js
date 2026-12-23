'use strict';

// 寫入與審核憑證只留在本頁記憶體。讀取使用受保護的工作階段 Cookie。
let mobileToken = '';
let mobileReviewToken = '';
let mobilePaired = false;
let remoteReadOnly = false;
function clearMobileGrant(){mobilePaired=false;remoteReadOnly=false;mobileToken=mobileReviewToken='';remoteLast=remoteRetry=null;}
let remoteLast = null;
let remoteRetry = null;
let remotePolling = false;

async function remoteCall(route, data, bearer = mobileToken) {
  const headers = {};
  if (bearer) headers.Authorization = 'Bearer ' + bearer;
  if (data) headers['Content-Type'] = 'application/json';
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(route, {
      method: data ? 'POST' : 'GET', body: data ? JSON.stringify(data) : undefined,
      headers, cache: 'no-store', signal: controller.signal
    });
    const result = await response.json();
    if (!response.ok) {
      if (response.status === 403 && route === 'remote-result') {
        mobileToken = '';
        remoteLast = remoteRetry = null;
      }
      throw Error(result.error || '電腦暫時無法接收。');
    }
    return result;
  } finally {
    clearTimeout(timer);
  }
}

function paintRemote() {
  const state = $('remoteState');
  if (!state || !document.contains(state)) return;
  state.textContent = mobilePaired ? (mobileToken ? '已授權讀取與交辦。' : '已授權讀取。') :
    snapshot.remoteControl === 'pairing' ? '請輸入電腦顯示的配對碼。' :
    '請在電腦的「手機即時畫面」產生配對碼。';
  $('pairForm').hidden = mobilePaired && Boolean(mobileToken || mobileReviewToken) || (mobilePaired && remoteReadOnly);
  $('remoteCompose').hidden = !mobileToken;
  if (remoteLast) $('remoteOutcome').textContent = remoteLast.message;
  const queued = ['waiting', 'submitted'].includes(remoteLast?.state);
  $('remoteSubmit').disabled = queued;
}

async function refreshRemote() {
  paintRemote();
  if (!mobileToken || remotePolling || !$('remoteState') || $('overlay').hidden) return;
  remotePolling = true;
  try {
    const result = await remoteCall('remote-result');
    remoteLast = result.request;
    paintRemote();
  } catch (error) {
    paintRemote();
    if ($('remoteOutcome')) $('remoteOutcome').textContent = error.message || '等待電腦重新連線。';
  } finally {
    remotePolling = false;
  }
}

function setupRemote() {
  const pair = $('pairForm'), compose = $('remoteCompose'), outcome = $('remoteOutcome');
  pair.onsubmit = async event => {
    event.preventDefault();
    const button = pair.querySelector('button');
    button.disabled = true;
    try {
      const result = await remoteCall('pair', {pin: $('remotePin').value.trim()});
      mobileToken = result.token;
      mobileReviewToken = result.reviewToken;
      mobilePaired = true;
      remoteReadOnly = !mobileToken && !mobileReviewToken;
      $('pairBanner').hidden = true;
      update();
      if(!$('review').hidden)loadHumanReviews();
      remoteRetry = remoteLast = null;
      outcome.textContent = '配對完成。';
    } catch (error) {
      outcome.textContent = error.message || '配對暫時失敗。';
    } finally {
      button.disabled = false;
      paintRemote();
    }
  };
  compose.onsubmit = async event => {
    event.preventDefault();
    const field = $('remoteText'), text = field.value.trim(), action = $('remoteAction').value;
    if (!text) return;
    if (!remoteRetry || remoteRetry.text !== text || remoteRetry.action !== action) {
      const bytes = crypto.getRandomValues(new Uint8Array(16));
      const id = Array.from(bytes, n => n.toString(16).padStart(2, '0')).join('');
      remoteRetry = {id, text, action}; // 斷線重送同一則交辦時沿用識別碼。
    }
    const button = $('remoteSubmit');
    button.disabled = true;
    try {
      remoteLast = await remoteCall('submit', remoteRetry);
      remoteRetry = null;
      field.value = '';
    } catch (error) {
      outcome.textContent = error.message || '連線中斷，可再次送出。';
    } finally {
      paintRemote();
    }
  };
  paintRemote();
  refreshRemote();
}
