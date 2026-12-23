"""Local native-messaging registration and sanitized browser snapshots."""
import base64
import hashlib
import json
import os
import shlex
import sys
import time
import uuid
from pathlib import Path

import journal
from hub_storage import save_json

ROOT = Path(__file__).resolve().parent
EXTENSION = ROOT / 'browser_extension'
RUNTIME = ROOT / '.browser_status'
HOST = 'com.memoryhub.chat'
HOST_VERSION = '2.1'
URLS = {'Codex': 'https://chatgpt.com/codex', 'Claude': 'https://claude.ai/',
        'Grok': 'https://grok.com/', 'Gemini': 'https://gemini.google.com/app'}
LABELS = {'page':'已連接 · 等待開啟對話','idle':'待機','approval':'待審核','running': '生成中', 'stopped': '生成已停止', 'unknown': '狀態未確認',
          'complete': '已完成', 'error': '失敗', 'queued': '排隊中', 'stale': '更新中斷'}

# 人工狀態屬於工作室。瀏覽器回報仍只允許既有 LABELS。
REVIEW_LABELS = {'approval':'待人工審核','revision_requested':'退回修訂',
                 'rejected':'人工已拒絕','approved':'人工已批准'}


def room_label(room):
    state=room['state']
    if room.get('provider')=='Studio Agent' and state in REVIEW_LABELS:
        label=REVIEW_LABELS[state]
        version=room.get('review_version')
        return f'{label} · v{version}' if type(version) is int else label
    return LABELS.get(state,'狀態未確認')
TTL = 150


def extension_id():
    key = json.loads((EXTENSION/'manifest.json').read_text(encoding='utf8'))['key']
    digest = hashlib.sha256(base64.b64decode(key)).hexdigest()[:32]
    return ''.join(chr(97+int(n,16)) for n in digest)


def register_host():
    host_script = ROOT/'native_host.py'
    exe = Path(sys.executable)
    if os.name == 'nt':
        import winreg
        exe = exe.with_name('python.exe') if exe.name.lower() == 'pythonw.exe' else exe
        launcher = ROOT/'start_native.cmd'
        launcher.write_bytes(('@echo off\r\n@chcp 65001 >nul\r\nsetlocal DisableDelayedExpansion\r\n"'
                              + str(exe).replace('%','%%') + '" "%~dp0native_host.py"\r\n').encode('utf8'))
        manifests = [ROOT/(HOST+'.json')]
    else:
        launcher = ROOT/'start_native.sh'
        launcher.write_text('#!/bin/sh\nexec '+shlex.quote(str(exe))+' '+shlex.quote(str(host_script))+'\n')
        launcher.chmod(0o700)
        config = Path(os.getenv('XDG_CONFIG_HOME', Path.home()/'.config'))
        dirs = [config/d for d in ('chromium','google-chrome','microsoft-edge')]
        if sys.platform == 'darwin':
            parent = Path.home()/'Library/Application Support'
            dirs = [parent/d for d in ('Google/Chrome','Microsoft Edge','Chromium')]
        manifests = [d/'NativeMessagingHosts'/(HOST+'.json') for d in dirs]
    for manifest in manifests:
        manifest.parent.mkdir(parents=True,exist_ok=True)
        save_json(manifest,dict(name=HOST,description='Memory Hub',path=str(launcher),type='stdio',
                                allowed_origins=['chrome-extension://'+extension_id()+'/']))
    if os.name == 'nt':
        for browser in (r'Google\Chrome',r'Microsoft\Edge'):
            path = 'Software\\'+browser+'\\NativeMessagingHosts\\'+HOST
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,path) as key:
                winreg.SetValueEx(key,'',0,winreg.REG_SZ,str(manifests[0]))


class BrowserSession:
    def __init__(self):
        RUNTIME.mkdir(mode=0o700,exist_ok=True)
        self.path = RUNTIME/(uuid.uuid4().hex+'.json')
        self.rooms = {}
        self.providers = []

    def update(self, msg):
        op = msg['op']
        now = time.time()
        if op == 'hello':
            self.providers = [name for name in URLS if name in msg['providers']]
            self.rooms = {k:r for k,r in self.rooms.items() if r['provider'] in self.providers}
        elif op == 'room':
            tab = str(int(msg['tab']))
            provider, state = msg['provider'], msg['state']
            if provider not in self.providers or state not in LABELS or state == 'stale':
                raise ValueError('Unknown room or status')
            title = ' '.join(str(msg['title']).split())[:140] or '未命名聊天室'
            old = self.rooms.get(tab,{})
            thread=hashlib.sha256(str(msg.get('thread',title))[:2048].encode()).hexdigest()
            project=' '.join(str(msg.get('project') or '').split())[:90]
            activity=' '.join(str(msg.get('activity') or '').split())[:150]
            past=msg.get('past') is True
            value=msg.get('progress')
            progress=value if type(value) in (int,float) and 0<=value<=100 else None
            # Only meaningful changes can promote a conversation. Polls refresh liveness.
            same=all(old.get(k)==v for k,v in (('thread',thread),('state',state),('title',title),('project',project),('activity',activity),('past',past),('progress',progress)))
            changed=old['changed'] if same else now
            if (old.get('thread'),old.get('state'))!=(thread,state):
                journal.task(provider,thread,state,title)
            self.rooms[tab] = dict(thread=thread,project=project,activity=activity,past=past,progress=progress,provider=provider,state=state,title=title,seen=now,changed=changed)
        elif op == 'close':
            self.rooms.pop(str(int(msg['tab'])),None)
        elif op != 'ping':
            raise ValueError('Unsupported message')
        save_json(self.path,dict(seen=now,providers=self.providers,rooms=self.rooms))

    def close(self):
        self.path.unlink(missing_ok=True)


def read_status(now=None):
    now = time.time() if now is None else now
    providers, rooms = set(), []
    online = False
    for path in RUNTIME.glob('*.json'):
        try:
            data = json.loads(path.read_text(encoding='utf8'))
            if now-data['seen'] > TTL:
                continue
            online = True
            providers.update(p for p in data['providers'] if p in URLS)
            for tab,row in data['rooms'].items():
                if row['provider'] not in URLS or row['state'] not in LABELS:
                    continue
                state = 'stale' if now-row['seen'] > TTL else row['state']
                rooms.append(dict(row, state=state, id=path.stem+':'+tab))
        except (OSError,TypeError,ValueError,KeyError,AttributeError):
            continue
    from team_feed import rooms as studio_rooms, PROVIDER
    agent_rows=studio_rooms(now,all_recent=True)
    rooms.extend(agent_rows)
    # 共同可見清單最多 50 筆。會話的連線狀態與歷史事件另有保存。
    rooms = [row for row in rooms if row['changed'] > now-86400]
    rooms.sort(key=lambda row:(row['state']=='stale',row['state']=='page',-row['changed'],row['id']))
    rooms = rooms[:50]
    return online, [p for p in URLS if p in providers] + ([PROVIDER] if agent_rows else []), rooms
