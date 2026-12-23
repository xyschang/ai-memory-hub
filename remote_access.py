"""手機授權、單次 AI 問答及專案交辦佇列。"""
from dataclasses import dataclass
import secrets
from threading import Lock
from time import monotonic

PAIR_LIFETIME = 180  # 配對碼的有效秒數。
SESSION_LIFETIME = 8 * 3600  # 連線逾時後需要重新配對。
MAX_TEXT = 1000  # 避免透過手機送出過長的交辦內容。
MAX_REQUESTS = 200  # 每次配對的請求上限，保留全部識別碼防止重複派工。
ACTIONS = ('question', 'ask', 'project', 'extract')  # 舊客戶端的 ask 繼續使用模型判斷意圖。


@dataclass(frozen=True)
class RemoteRequest:
    """在 HTTP 執行緒與 Tk 主執行緒之間傳遞的交辦資料。"""
    id: str
    action: str
    text: str


class RemoteAccess:
    """配對資料只存在記憶體，停止服務時整組丟棄。"""

    def __init__(self, clock=monotonic):
        self.clock = clock  # 注入時鐘後可驗證過期行為。
        self.lock = Lock()  # 防止 HTTP 與桌面同時修改授權。
        self._clear()

    def _clear(self):
        # 在持有鎖時清除授權、重試次數及尚未交辦的內容。
        self.pin = self.token = self.read_token = self.review_token = ''
        self.grants = (False,False)
        self.reviewer = ''
        self.pair_until = self.session_until = 0
        self.attempts = 0
        self.pending = None
        self.status = None
        self.sent = {}

    def start_pairing(self, *, write=True, review=False, reviewer=''):
        with self.lock:
            self._clear()  # 產生新碼會撤銷舊手機。
            self.grants = (bool(write),bool(review and reviewer))
            self.reviewer = reviewer
            self.pin = f'{secrets.randbelow(100_000_000):08d}'
            self.pair_until = self.clock() + PAIR_LIFETIME
            return self.pin

    def revoke(self):
        with self.lock:
            self._clear()

    def _session_active(self):
        return bool(self.read_token) and self.clock() < self.session_until

    def _authorized(self, token):
        return self._session_active() and bool(self.token) and secrets.compare_digest(self.token, token)

    def can_read(self, token):
        with self.lock:
            return self._session_active() and secrets.compare_digest(self.read_token,token)

    def review_actor(self, token):
        with self.lock:
            if self._session_active() and self.review_token and secrets.compare_digest(self.review_token,token):
                return self.reviewer
            return None

    def state(self):
        with self.lock:
            if self._session_active():
                return 'paired'
            return 'pairing' if self.pin and self.clock() < self.pair_until else 'off'

    def pair(self, pin, *, credentials=False):
        if not isinstance(pin, str) or len(pin)!=8 or not pin.isascii() or not pin.isdecimal():
            return None
        with self.lock:
            if not self.pin or self.clock() >= self.pair_until:
                return None
            self.attempts += 1  # 同一組配對碼限五次嘗試。
            accepted = secrets.compare_digest(self.pin, pin)
            if accepted or self.attempts >= 5:
                self.pin = ''
            if not accepted:
                return None
            self.read_token = secrets.token_urlsafe(32)
            self.token = secrets.token_urlsafe(32) if self.grants[0] else ''
            self.review_token = secrets.token_urlsafe(32) if self.grants[1] else ''
            self.session_until = self.clock() + SESSION_LIFETIME
            if credentials:
                return self.read_token,self.token,self.review_token
            return self.token or self.read_token

    def submit(self, token, action, text, request_id):
        if (action not in ACTIONS or not isinstance(text,str) or not 0<len(text.strip())<=MAX_TEXT
                or not isinstance(request_id,str) or not 16<=len(request_id)<=48
                or not request_id.isascii() or not request_id.isalnum()):
            return 400, {'error':'請輸入有效的手機交辦內容。'}
        with self.lock:
            if not self._authorized(token):
                return 403, {'error':'手機授權已失效，請重新配對。'}
            # 重送同一個請求只回傳舊狀態，不重複交辦。
            if request_id in self.sent:
                return 202,dict(self.sent[request_id])
            if len(self.sent)>=MAX_REQUESTS:
                return 409,{'error':'這次配對的交辦次數已達上限，請重新配對。'}
            if self.status and self.status['state'] in ('waiting','submitted'):
                return 409, {'error':'等本次手機交辦結束後再提交。'}
            self.pending = RemoteRequest(request_id,action,text.strip())
            self.status = {'id': request_id,'state':'waiting','message':'等待電腦接收。'}
            self.sent[request_id] = self.status
            return 202, dict(self.status)

    def take(self):
        with self.lock:
            request, self.pending = self.pending, None
            return request if self._session_active() else None

    def finish(self, request, state, message):
        with self.lock:
            if self.status and self.status['id']==request.id:
                self.status.update(state=state,message=message)

    def report(self, token):
        with self.lock:
            if not self._authorized(token):
                return None
            return {'request':dict(self.status) if self.status else None}
