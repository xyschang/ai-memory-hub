"""經桌面啟動的區網畫面與需另行配對的手機交辦。"""
import errno
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
import time
from http.cookies import SimpleCookie, CookieError
from http.client import HTTPConnection, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from companion import sprite, STATES, CHARACTERS, SCENES, scene_file, label, selected_key, conversation_line, portrait_state
import journal
import human_review
from ai_link import read_status, room_label
from hub_storage import messages_for_state
from remote_access import RemoteAccess
from version_info import MOBILE_LIVE

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'mobile'
SLOTS = ('character_bg_image','system_bg_image')
MEDIA = {'.png','.jpg','.jpeg','.webp','.bmp','.gif','.mp4','.webm','.mov','.avi','.mkv','.m4v'}
# 固定白名單供手機讀取人物圖檔。
CHARACTER_FILES = {sprite(state,who,animated):ROOT/sprite(state,who,animated)
                   for who in CHARACTERS for state in STATES for animated in (False,True)}
CHARACTER_FILES.update({sprite('idle',who,portrait=True):ROOT/sprite('idle',who,portrait=True) for who in CHARACTERS})


def addresses():
    """優先採用有預設閘道的區網介面，再列出其他可選介面。"""
    candidates = []
    if os.name == 'nt':
        try:
            routes = subprocess.run(['route.exe', 'PRINT', '-4'], capture_output=True,
                                    text=True, errors='replace', timeout=3,
                                    creationflags=subprocess.CREATE_NO_WINDOW).stdout
            rows = []
            for line in routes.splitlines():
                fields = line.split()
                if len(fields) == 5 and local_address(fields[3]) and fields[4].isdigit():
                    rows.append((fields[0] != '0.0.0.0', int(fields[4]), fields[3]))
            candidates.extend(ip for _, _, ip in sorted(rows))
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',9))  # Route lookup only; no packet is sent.
            candidates.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        candidates.extend(row[4][0] for row in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET))
    except OSError:
        pass
    candidates = list(dict.fromkeys(x for x in candidates if local_address(x)))
    return sorted(candidates, key=lambda ip: ip.startswith('169.254.'))


def local_address(ip):
    try:
        addr=ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return any(addr in net for net in PRIVATE_NETS)


PRIVATE_NETS = tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','169.254.0.0/16'))


def config():
    try:
        data=json.loads((ROOT/'AI_Memory_Hub_settings.json').read_text(encoding='utf8'))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}


def media_path(cfg, key):
    raw=cfg.get(key)
    if not isinstance(raw,str) or not raw:
        return None
    path=(ROOT/raw).resolve()
    if path.suffix.lower() not in MEDIA or not any(path.is_relative_to(ROOT/d) for d in ('assets','media_library')):
        return None
    return path if path.is_file() else None


def status(external=None):
    online,providers,rooms=read_status()
    cfg=config()
    slots={}
    for key in SLOTS:
        path=media_path(cfg,key)
        if path:
            version=path.stat().st_mtime_ns
            kind='video' if path.suffix.lower() in {'.mp4','.webm','.mov','.avi','.mkv','.m4v'} else 'image'
            slots[key]={'src':f'media/{key}?v={version}', 'kind':kind}
    if not rooms and not providers and isinstance(external,dict):
        name=str(external.get('provider') or external['title'])
        providers=[name]
        rooms=[dict(provider=name,title=str(external['task']),project=str(external.get('project') or ''),state=external.get('state','unknown'),activity=str(external.get('activity') or ''),progress=external.get('progress'),seen=external.get('observed',0))]
    state=rooms[0]['state'] if rooms else 'idle'
    visual_state=portrait_state(state)
    key=selected_key(cfg)
    slots['character_image']={'src':sprite(visual_state,key,portrait=True),'kind':'image'}
    if 'character_bg_image' not in slots:
        slots['character_bg_image']={'src':scene_file(cfg.get('scene_id','cafe')), 'kind':'image'}
    positions=cfg.get('speech_positions') or {}
    msgs=messages_for_state(cfg, visual_state)
    return dict(online=online,providers=providers,
        rooms=[dict(provider=r['provider'],title=r['title'],state=r['state'],label=room_label(r),
                    activity=r.get('activity',''),past=r.get('past',False),
                    progress=r.get('progress') if r['state']!='stale' else None,seen=r['seen'],
                    **({'task_id':r['task_id'],'review_version':r['review_version']} if 'task_id' in r else {}))
               for r in rooms],
        characterKey=key,characterName=label(cfg,key),companionId=key,
        names={code:label(cfg,code) for code in CHARACTERS},state=state,scene=cfg.get('scene_id','cafe'),
        speechAnchor=positions.get(key),liveSpeech=conversation_line(rooms[0] if rooms else None),
        history=[{k:event[k] for k in ('stamp','kind','title')} | {'detail':''}
                 for event in journal.entries() if event['kind'] in ('任務','Studio 任務','版本')],slots=slots,messages=msgs if isinstance(msgs,list) else [],theme=cfg.get('theme','星夜紫'),
        scale=cfg.get('character_scale',1),x=cfg.get('character_offset_x',0),y=cfg.get('character_offset_y',0))


def tailscale_origin():
    """讀取已登入的 Tailscale 裝置名稱，避免手機網址手動抄錯。"""
    cli = shutil.which('tailscale')
    if not cli and os.name=='nt':
        exe = Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Tailscale'/'tailscale.exe'
        cli = str(exe) if exe.is_file() else None
    if not cli:
        raise ValueError('在電腦安裝並登入 Tailscale 後，即可偵測私人 HTTPS 網址。')
    command = subprocess.run([cli,'status','--json'],capture_output=True,timeout=5,
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        report = json.loads(command.stdout)
        name = report['Self']['DNSName'].rstrip('.').lower()
    except (KeyError,TypeError,ValueError) as exc:
        raise ValueError('無法讀取 Tailscale 狀態。請確認電腦已登入。') from exc
    if command.returncode or report.get('BackendState')!='Running' or not re.fullmatch(
            r'[a-z0-9-]+\.[a-z0-9-]+\.ts\.net',name):
        raise ValueError('請讓電腦連上私人網路，並在 Tailscale 啟用 MagicDNS。')
    return 'https://'+name


def lan_tls(certificate, key):
    """使用操作者指定且手機已信任的 PEM 金鑰對。"""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certificate,key,password='')
    return context


class PreviewServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address = os.name != 'nt'

    def __init__(self, ip, port=8786, *, fallback=False, external=None, https_origin='', tls=None, review_project=None):
        if not (ip=='127.0.0.1' or local_address(ip)):
            raise ValueError('請輸入目前 Wi-Fi 或家用區域網路的 IPv4 位址。')
        if ip!='127.0.0.1' and tls is None:
            raise ValueError('同 Wi-Fi 需要受信任的 HTTPS 憑證與金鑰。')
        if tls is not None and https_origin:
            raise ValueError('私人轉送及直接 HTTPS 請擇一。')
        self.tls = tls
        self.review_project = review_project or (lambda:None)
        self.external = external or (lambda: None)
        # 異地模式只在回送介面接受轉送，由私有 HTTPS 閘道對外驗證裝置。
        if https_origin and (ip!='127.0.0.1' or not re.fullmatch(
                r'https://[a-z0-9-]+\.[a-z0-9-]+\.ts\.net', https_origin)):
            raise ValueError('請貼上 Tailscale Serve 提供的 https://裝置.網域.ts.net 網址。')
        self.remote = RemoteAccess()
        self.prefix='/'+secrets.token_urlsafe(14)+'/'
        self.peer_lock = threading.Lock()
        self.last_peer = None
        self.worker = None
        try:
            super().__init__((ip, port), PreviewHandler)
        except OSError as exc:
            occupied = exc.errno in (errno.EADDRINUSE, 10048, 10013) or getattr(exc, 'winerror', None) in (10048, 10013)
            if not fallback or not port or not occupied:
                raise
            # 固定埠被占用時，用系統分配的埠生成同一組網址和 QR。
            super().__init__((ip, 0), PreviewHandler)
        scheme = 'https' if tls else 'http'
        self.origin = https_origin or f'{scheme}://{ip}:{self.server_port}'
        self.url = self.origin + self.prefix

    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def finish_request(self, request, client_address):
        if self.tls is None:
            return super().finish_request(request, client_address)
        request.settimeout(8)
        try:
            with self.tls.wrap_socket(request, server_side=True) as secured:
                super().finish_request(secured,client_address)
        except (OSError,ssl.SSLError):
            return

    def verify_request(self, request, client_address):
        ip = client_address[0]
        return ip == '127.0.0.1' or local_address(ip)

    def start(self):
        if self.worker is None:
            self.worker = threading.Thread(target=self.serve_forever, kwargs={'poll_interval': .15}, daemon=True)
            self.worker.start()
        return self

    def stop(self):
        self.remote.revoke()
        if self.worker is not None:
            self.shutdown()
            self.worker.join()
            self.worker = None
        self.server_close()

    def probe(self):
        """從電腦直接檢查 HTTP 端點，避開系統瀏覽器及代理設定。"""
        if self.tls is not None:
            # 只探測自己啟動的服務。手機瀏覽器仍需自行驗證信任鏈及名稱。
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname=False
            context.verify_mode=ssl.CERT_NONE
            connection=HTTPSConnection(*self.server_address,timeout=3,context=context)
        else:
            connection=HTTPConnection(*self.server_address,timeout=3)
        try:
            connection.request('GET', self.prefix + 'health')
            response = connection.getresponse()
            if response.status != 200 or json.load(response).get('service') != 'memory-hub':
                raise OSError('無法讀取本機服務回應。')
        finally:
            connection.close()

    def probe_gateway(self):
        """另行檢查 Tailscale 入口是否真的轉送到這次服務。"""
        if not self.origin.startswith('https://'):
            raise ValueError('目前使用的是同 Wi-Fi 連線。')
        target = urlsplit(self.origin)
        connection = HTTPSConnection(target.hostname,timeout=5)
        try:
            connection.request('GET',self.prefix+'health')
            response = connection.getresponse()
            if response.status!=200 or json.load(response).get('service')!='memory-hub':
                raise OSError('私人 HTTPS 尚未轉送到本次服務。請使用面板上的 Serve 指令。')
        finally:
            connection.close()

    def mark_peer(self, ip, forwarded_identity=''):
        if ip == '127.0.0.1' and self.tls is None and self.origin.startswith('https://') and forwarded_identity:
            ip = '私人 HTTPS'
        if ip != self.server_address[0]:
            with self.peer_lock:
                self.last_peer = ip, time.time()

    def peer(self):
        with self.peer_lock:
            return self.last_peer


class PreviewHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(12)
        super().setup()

    def log_message(self,*args):
        pass

    def end_headers(self):
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        super().end_headers()

    def do_HEAD(self):
        self.serve(False)

    def do_GET(self):
        try:
            self.serve(True)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError,TimeoutError):
            pass

    def send_json(self, status_code, data, body=True, *, cookie=None):
        # 所有回應均使用統一的 no-store 標頭。
        payload = json.dumps(data,ensure_ascii=False).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(payload)))
        if cookie:
            self.send_header('Set-Cookie',cookie)
        self.end_headers()
        if body:
            self.wfile.write(payload)

    def bearer(self):
        value = self.headers.get('Authorization','')
        match = re.fullmatch(r'Bearer ([A-Za-z0-9_-]{43})',value)
        return match[1] if match else ''

    def can_read(self):
        try:
            cookie=SimpleCookie(self.headers.get('Cookie',''))
            token=cookie.get('mh_view')
            return bool(token and re.fullmatch(r"[A-Za-z0-9_-]{43}",token.value)
                        and self.server.remote.can_read(token.value))
        except CookieError:
            return False

    def do_POST(self):
        try:
            self.write_request()
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError,TimeoutError):
            pass

    def write_request(self):
        # 一般 QR 仍是唯讀。寫入只在已知頁面來源、配對完成後接受。
        path = urlsplit(self.path).path
        prefix = self.server.prefix
        if path not in (prefix+'pair',prefix+'submit',prefix+'review-decision'):
            self.send_json(404,{'error':'連結已失效。'})
            return
        if self.headers.get('Origin')!=self.server.origin:
            self.send_json(403,{'error':'來源與本次手機連線網址不同。'})
            return
        if self.headers.get_content_type()!='application/json' or self.headers.get('Transfer-Encoding'):
            self.send_json(415,{'error':'交辦格式不符。'})
            return
        length = self.headers.get('Content-Length','')
        if not re.fullmatch(r'\d{1,4}',length) or not 0<int(length)<=8192:
            self.send_json(413,{'error':'交辦內容過長或為空白。'})
            return
        try:
            data = json.loads(self.rfile.read(int(length)))
            if not isinstance(data,dict):
                raise ValueError()
        except (UnicodeError,ValueError):
            self.send_json(400,{'error':'交辦內容無法解析。'})
            return
        remote = self.server.remote
        if path==prefix+'pair':
            credentials = remote.pair(data.get('pin'),credentials=True)
            if credentials:
                read,write,review = credentials
                cookie=f'mh_view={read}; Path={prefix}; HttpOnly; SameSite=Strict'
                if self.server.origin.startswith('https://'):
                    cookie+='; Secure'
                self.send_json(200,{'token':write,'reviewToken':review},cookie=cookie)
            else:
                self.send_json(403,{'error':'配對碼錯誤、過期或已使用。請在電腦重新取得。'})
        elif path==prefix+'review-decision':
            actor=remote.review_actor(self.bearer())
            if not self.can_read() or not actor:
                self.send_json(403,{'error':'這台手機未取得人工審核權限。'})
                return
            if data.get('action') not in human_review.DECISIONS:
                self.send_json(400,{'error':'手機審核僅接受批准、拒絕或退回修訂。'})
                return
            try:
                result=human_review.apply(data.get('id'),data.get('version'),data.get('action'),
                                          data.get('reason'),actor,folder=self.server.review_project())
            except human_review.ReviewConflict as exc:
                self.send_json(409,{'error':str(exc)})
            except ValueError as exc:
                self.send_json(400,{'error':str(exc)})
            except journal.MemoryUnavailable as exc:
                self.send_json(503,{'error':str(exc)})
            else:
                self.send_json(200,result)
        else:
            self.send_json(*remote.submit(self.bearer(),data.get('action'),data.get('text'),data.get('id')))

    def serve(self, body):
        path=urlsplit(self.path).path
        if path == self.server.prefix.rstrip('/'):
            # 保留有效的連線代碼，補齊首頁尾端斜線以便載入相對路徑素材。
            self.send_response(307)
            self.send_header('Location', self.server.prefix)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        public_icon = path in ('/apple-touch-icon.png','/apple-touch-icon-precomposed.png')
        if not public_icon and not path.startswith(self.server.prefix):
            # 舊代碼僅能看到重連指引，無法取得目前代碼或任務資料。
            page = """<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>重新連接電腦</title>
<style>body{background:#181722;color:#eeeaf7;font:17px/1.65 system-ui;margin:9vh auto;padding:24px;max-width:32em}h1{font-size:26px}small{color:#bfb3d1}</style>
<main><small>Memory Hub · 電腦即時畫面</small><h1>請重新掃描電腦上的 QR Code</h1>
<p>手機已連到 Memory Hub。這個網址缺少目前有效的連線代碼。</p>
<p>在電腦打開「設定 → 一般 → 電腦即時畫面」，保持測試執行中。用 iPhone 相機掃描畫面上的 QR Code。</p>
<p>若從手機 App 開啟，請將「本次電腦即時網址」完整貼到連線欄位，取代先前的網址。</p></main></html>""".encode('utf-8')
            self.send_response(404)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(page)))
            self.end_headers()
            if body:
                self.wfile.write(page)
            return
        route=path[len(self.server.prefix):]
        protected = route=='status' or route.startswith(('media/','reviews'))
        if protected and not self.can_read():
            error={'error':'請在電腦產生配對碼，並先授權這部手機。','remoteControl':self.server.remote.state()}
            self.send_json(403,error,body)
            return
        if route=='version.js':
            data=('const LIVE_VERSION = '+json.dumps(MOBILE_LIVE)+';').encode('utf8')
            self.send_response(200)
            self.send_header('Content-Type','text/javascript; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            if body:
                self.wfile.write(data)
            return
        if route == 'health':
            data = b'{"service":"memory-hub"}'
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            if body:
                self.wfile.write(data)
            return
        if route=='status':
            snapshot=status(self.server.external())
            project=self.server.review_project()
            if project:
                try:
                    snapshot['nextReview']=next((row for row in human_review.listing(project)
                        if row['state']!=human_review.DECISIONS['reject']),None)
                except journal.MemoryUnavailable:
                    snapshot['nextReview']=None
            self.send_json(200,dict(snapshot,remoteControl=self.server.remote.state()),body)
            if body:
                self.server.mark_peer(self.client_address[0],self.headers.get('Tailscale-User-Login',''))
            return
        if route=='reviews':
            try:
                self.send_json(200,{'rows':human_review.listing(self.server.review_project())},body)
            except journal.MemoryUnavailable as exc:
                self.send_json(503,{'error':str(exc)},body)
            return
        if route.startswith('reviews/'):
            actor=self.server.remote.review_actor(self.bearer())
            if not actor:
                self.send_json(403,{'error':'需要電腦授予人工審核權限。'},body)
                return
            try:
                download=re.fullmatch(r'reviews/([0-9a-f-]+)/approved/([1-9][0-9]{0,8})',route)
                if download:
                    task_id,version=download.groups()
                    project=self.server.review_project()
                    if not project:
                        self.send_json(409,{'error':'請先在電腦選擇專案。'},body)
                        return
                    document=human_review.approved_document(task_id,int(version),project)
                    self.send_json(200,{'name':f'{task_id}-v{version}.md','content':document},body)
                    return
                item=human_review.detail(route.split('/',1)[1],self.server.review_project())
                if item:
                    from task_followup import latest_changes
                    item['changes']=latest_changes(item)
            except human_review.ReviewConflict as exc:
                self.send_json(409,{'error':str(exc)},body)
            except journal.MemoryUnavailable as exc:
                self.send_json(503,{'error':str(exc)},body)
            else:
                self.send_json(200 if item else 404,item or {'error':'沒有此審核項目。'},body)
            return
        if route=='remote-result':
            report = self.server.remote.report(self.bearer())
            self.send_json(200 if report else 403,report or {'error':'手機授權已失效。'},body)
            return
        files={'':WEB/'index.html','mobile.css':WEB/'mobile.css','mobile.js':WEB/'mobile.js','folds.jpg':ROOT/'assets/folds.jpg'}
        files.update({name:WEB/name for name in ('studio.js','studio.css','prompts.json','messages.json','remote.js','review.js')})
        files.update(CHARACTER_FILES)
        files.update({scene_file(scene):ROOT/scene_file(scene) for scene in SCENES})
        file=WEB/'apple-touch-icon.png' if public_icon else files.get(route)
        if route in {'sprite/'+s+'.png' for s in STATES}:
            file=ROOT/'assets'/'xiaozi'/route.split('/')[1]
        if route.startswith('media/') and route[6:] in SLOTS:
            file=media_path(config(),route[6:])
        if not file or not file.is_file():
            self.send_error(404)
            return
        with file.open('rb') as stream:
            size=file.stat().st_size
            start,end=0,size-1
            raw=self.headers.get('Range')
            if raw:
                match=re.fullmatch(r'bytes=(\d*)-(\d*)',raw)
                if match and any(match.groups()):
                    a,b=match.groups()
                    start=int(a) if a else max(0,size-int(b))
                    end=min(int(b),size-1) if a and b else size-1
                else:
                    start=size
                if start>end or start>=size:
                    self.send_response(416)
                    self.send_header('Content-Range',f'bytes */{size}')
                    self.end_headers()
                    return
            self.send_response(206 if raw else 200)
            self.send_header('Content-Type',mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            self.send_header('Accept-Ranges','bytes')
            if raw:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            count=end-start+1
            self.send_header('Content-Length',str(count))
            self.end_headers()
            if body:
                stream.seek(start)
                while count:
                    chunk=stream.read(min(65536,count))
                    if not chunk:break
                    self.wfile.write(chunk)
                    count-=len(chunk)
