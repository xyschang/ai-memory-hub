import os
import getpass
import ssl
import queue
import subprocess
import threading
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import ttk

from phone_preview import PreviewServer,addresses,tailscale_origin
from sheets import Sheet
import weather
from phone_preview import lan_tls


from companion import APP_URL
from qr_encoder import QRCode, QRErrorCorrectLevel

def qr_matrix(url):
    code=QRCode(None,QRErrorCorrectLevel.M)
    code.addData(url);code.make()
    n=code.getModuleCount()
    return [[False]*(n+8) for _ in range(4)] + [[False]*4+list(row)+[False]*4 for row in code.modules] + [[False]*(n+8) for _ in range(4)]

def draw_qr(panel,url):
    matrix=qr_matrix(url);unit=5;size=len(matrix)*unit
    qr=tk.Canvas(panel.body,width=size,height=size,bg='white',highlightthickness=0)
    qr.pack(pady=6)
    for y,row in enumerate(matrix):
        for x,on in enumerate(row):
            if on:qr.create_rectangle(x*unit,y*unit,(x+1)*unit,(y+1)*unit,fill='black',outline='')

class DeviceTools:
    def __init__(self,app):
        self.app=app
        self.server=None
        self.jobs=queue.Queue()
        self.revision=0
        self.pending=False
        self.last_attempt=float('-inf')
        self.result=None
        self.problem=''
        self.panel=None
        self.status_widget=None
        self.phone_status=None
        self.pairing_status=None  # 保存目前手機面板的授權提示元件。
        app.after(150,self.tick)

    def work(self,operation,done):
        def run():
            try:value,error=operation(),''
            except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
                value,error=None,str(exc) or '尚無可用資料'
            except Exception as exc:
                value,error=None,str(exc) or '查詢失敗'
            self.jobs.put((done,value,error))
        threading.Thread(target=run,daemon=True).start()

    def tick(self):
        while not self.jobs.empty():
            fn,value,error=self.jobs.get_nowait();fn(value,error)
        if self.app.settings['weather_mode'] in ('auto','city') and not self.pending and time.monotonic()-self.last_attempt>=900:
            self.refresh()
        if self.server and self.phone_status:
            panel, widget = self.phone_status
            if self.app.sheet is panel and widget.winfo_exists():
                peer = self.server.peer()
                if peer:
                    ip, seen = peer
                    label = '區網裝置已同步' if time.time()-seen < 15 else '最後同步'
                    widget.configure(text=f'{label} · {ip} · {datetime.fromtimestamp(seen):%H:%M:%S}')
        if self.server and self.pairing_status:
            panel, widget, code = self.pairing_status
            if self.app.sheet is panel and widget.winfo_exists():
                state = self.server.remote.state()
                captions = {'off':'手機交辦關閉。一般 QR 仍可唯讀查看。',
                            'pairing':f'配對碼 {code} · 3 分鐘內輸入於手機',
                            'paired':'手機已授權，最長 8 小時，可隨時撤銷。'}
                text = captions[state]
                if state=='pairing' and not code:
                    text = '有一組待配對的碼，可重新產生。'
                if widget.cget('text')!=text:
                    widget.configure(text=text)
        self.app.after(250,self.tick)

    def refresh(self):
        mode=self.app.settings['weather_mode']
        if mode not in ('auto','city'):return
        place=self.app.settings.get('weather_place')
        self.revision+=1;rev=self.revision
        self.pending=True;self.problem='';self.last_attempt=time.monotonic()
        def query():
            if mode=='auto':
                lat,lon=weather.location();label='目前位置'
            else:
                if not isinstance(place,list) or len(place)!=3:raise ValueError('請重新選擇城市。')
                lat,lon,label=place
            return weather.forecast(lat,lon,label)
        def done(data,error):
            if self.revision!=rev:return
            self.pending=False;self.problem=error
            if data:self.result=data
            self.update_weather_view()
            self.app.draw()
        self.work(query,done)
        self.update_weather_view()

    def summary(self):
        if self.pending:return '查詢天氣中'
        if self.problem:return '天氣待更新'
        return self.result['summary'] if self.result else '所在地天氣'

    def update_weather_view(self):
        if not self.panel or self.app.sheet is not self.panel or not self.status_widget:return
        text='尚未查詢。可使用 Windows 定位，或輸入城市。'
        if self.result:
            d=self.result;text=f"{d['place']}　{d['summary']}\nOpen-Meteo · {d['time'].replace('T',' ')}（當地）"
        if self.pending:text='正在查詢所在地天氣…'
        elif self.problem:text='本次查詢失敗。'+self.problem+('\n上次資料：'+text if self.result else '')
        self.status_widget.configure(text=text)

    def weather_sheet(self):
        app=self.app
        p=self.panel=Sheet(app,'所在地天氣',app.palette)
        self.status_widget=p.text('',True)
        self.update_weather_view()
        def auto():
            app.settings['weather_mode']='auto';app.settings['weather_place']=None
            app.save_settings();self.result=None;self.refresh()
        p.text('允許後，使用 Windows 定位，將約略座標傳給 Open-Meteo 查詢溫度。每次開啟 App 及使用期間每 15 分鐘重新取得位置。')
        p.button('使用電腦目前位置',auto,True)
        p.text('城市查詢',True)
        p.text('無法定位時，輸入城市名稱並選擇地點，例如「新竹」或 Hsinchu。')
        entry=p.entry()
        matches=p.row();search_seq=0
        def search():
            nonlocal search_seq
            name=entry.get().strip()
            if not name:p.status.set('請先輸入城市。');return
            for w in matches.winfo_children():w.destroy()
            search_seq+=1;seq=search_seq;p.status.set('正在搜尋城市…')
            def found(items,error):
                if app.sheet is not p or seq!=search_seq:return
                p.status.set(error or ('請選擇下方地點。' if items else '找不到地點，可換英文城市名再試。'))
                def choose(item):
                    app.settings['weather_mode']='city';app.settings['weather_place']=list(item)
                    app.save_settings();self.result=None;p.status.set('');self.refresh()
                    p.view.yview_moveto(0)
                for item in items or []:
                    p.button(item[2],lambda v=item:choose(v),parent=matches)
            self.work(lambda:weather.cities(name),found)
        p.button('搜尋城市',search);entry.bind('<Return>',lambda e:search())
        p.text('電腦的天氣軟體',True)
        p.text('完整預報使用 Windows 天氣。未安裝時開啟 MSN 天氣網頁，可在該服務設定目前位置。')
        p.button('開啟系統天氣',lambda:self.work(weather.open_native,
                 lambda value,error:p.status.set(error or value) if app.sheet is p else None))
        def disable():
            self.revision+=1;self.pending=False;self.result=None;self.problem=''
            app.settings.update(weather_mode='off',weather_place=None);app.save_settings()
            self.update_weather_view();app.draw()
        p.button('關閉自動查詢',disable)

    def install_sheet(self):
        app=self.app;p=Sheet(app,'手機安裝與更新',app.palette)
        p.text('用 iPhone 相機掃描',True)
        draw_qr(p,APP_URL)
        p.text('手機 App 固定網址',True)
        p.text(APP_URL,accent=True)
        def copy():
            app.clipboard_clear();app.clipboard_append(APP_URL);p.status.set('已複製手機 App 固定網址。')
        p.button('複製 App 網址',copy)
        p.text('用 Safari 開啟後點「分享 → 加入主畫面」，如有「打開為網頁 App」請開啟。之後從桌面圖示開啟，在「設定 → 檢查更新」取得已發布的新版本。')
        p.button('連到這台電腦的即時畫面',self.phone_sheet)

    def phone_sheet(self):
        app=self.app;p=Sheet(app,'手機測試',app.palette)

        def verify(server):
            p.status.set('正在檢查電腦上的 HTTP 服務…')
            def checked(_, error):
                if app.sheet is p and self.server is server:
                    p.status.set(('電腦自測失敗：'+error) if error else
                                 '電腦自測通過。手機開啟後，下方會顯示同步時間。')
            self.work(server.probe, checked)

        def render():
            p.clear()
            if self.server:
                server = self.server
                p.text('本次電腦即時網址 · 私有 HTTPS' if server.origin.startswith('https:') and not server.tls else '本次電腦即時網址 · 同 Wi-Fi HTTPS',True)
                p.text(server.url,accent=True)
                def copy():
                    app.clipboard_clear();app.clipboard_append(server.url);p.status.set('已複製本次測試網址。')
                p.button('複製測試網址',copy,True)
                draw_qr(p, server.url)
                self.phone_status = p, p.text('已啟動本機轉送端。請在手機開啟私有 HTTPS 網址。' if server.origin.startswith('https:') and not server.tls else
                                              '等待已配對的手機第一次同步。', True)
                if server.server_port != 8786:
                    p.text(f'已使用備用連接埠 {server.server_port}。請使用本頁 QR 或完整網址。')
                p.button('用電腦瀏覽器開啟', lambda: webbrowser.open(server.url))
                p.button('重新檢查電腦服務', lambda: verify(server))
                if server.origin.startswith('https:') and not server.tls:
                    command = f'tailscale serve http://127.0.0.1:{server.server_port}'
                    p.text('在電腦執行下方指令，讓私人 HTTPS 連到這次的 App。手機須登入同一個 Tailscale 私人網路。')
                    p.text(command,accent=True)
                    def copy_command():
                        app.clipboard_clear()
                        app.clipboard_append(command)
                        p.status.set('已複製 Serve 指令。請貼到電腦的終端機，啟動後再檢查 HTTPS。')
                    def check_gateway():
                        p.status.set('正在檢查私人 HTTPS 入口…')
                        def checked(_,error):
                            if app.sheet is p and self.server is server:
                                p.status.set('私人 HTTPS 已連到 App，可用手機行動網路掃碼。' if not error
                                             else '私人 HTTPS 入口尚未就緒。'+error)
                        self.work(server.probe_gateway,checked)
                    p.button('複製 Serve 指令',copy_command)
                    p.button('檢查私人 HTTPS 入口',check_gateway)
                p.text('手機裝置授權',True)
                p.text('配對後可讀取摘要。寫入及人工審核需在電腦另外授權。')
                allow_write=tk.BooleanVar(value=True)
                allow_review=tk.BooleanVar(value=False)
                ttk.Checkbutton(p.body,text='允許手機交辦',variable=allow_write).pack(anchor='w',padx=8)
                ttk.Checkbutton(p.body,text='允許手機以目前 Windows 使用者身分審核',variable=allow_review).pack(anchor='w',padx=8)
                pair_text = p.text('',accent=True)
                self.pairing_status = p,pair_text,''
                def pair():
                    code = server.remote.start_pairing(write=allow_write.get(),review=allow_review.get(),
                                                       reviewer=getpass.getuser()+'（配對手機）')
                    self.pairing_status = p,pair_text,code
                    pair_text.configure(text=f'配對碼 {code} · 3 分鐘內使用')
                def revoke():
                    server.remote.revoke()
                    self.pairing_status = p,pair_text,''
                    p.status.set('已撤銷手機交辦授權。')
                p.button('產生手機配對碼',pair,True)
                p.button('撤銷手機授權',revoke)
                def stop():
                    server.stop()
                    self.server = self.phone_status = None
                    self.pairing_status = None
                    render()
                p.button('停止手機測試',stop)
            else:
                p.text('在同一個私人 Wi-Fi 測試',True)
                p.text('電腦可連同一台路由器的網路線。開始後，持有本次網址的區網裝置可查看聊天室標題、已套用素材和浮動訊息。')
                p.text('電腦的區域網路 IPv4 位址',True)
                entry = ttk.Combobox(p.body)
                entry.pack(fill='x', padx=8, pady=5, ipady=4)
                p.text('優先列出有預設閘道的區網網卡。也可直接選擇或輸入目前 Wi-Fi／乙太網路的 IPv4。')
                p.text('同 Wi-Fi 加密憑證',True)
                p.text('請填入 PEM 憑證與私鑰檔案路徑。手機須信任憑證，且 IPv4 須列在憑證 SAN。')
                p.text('憑證 PEM')
                certificate=p.entry()
                p.text('私鑰 PEM')
                key=p.entry()
                p.text('異地連線 · 私人 Tailscale HTTPS',True)
                p.text('手機與電腦在不同網路時可用。兩台裝置需登入同一私人網路。')
                gateway = p.entry()
                def discover():
                    p.status.set('正在檢查 Tailscale…')
                    def fill(value,error):
                        if app.sheet is p and gateway.winfo_exists():
                            if value:
                                gateway.delete(0,'end');gateway.insert(0,value)
                            p.status.set(error or '已帶入電腦的私人 HTTPS 網址。')
                    self.work(tailscale_origin,fill)
                p.button('自動偵測私人網址',discover)
                def found(ips, _):
                    if app.sheet is p and entry.winfo_exists():
                        entry.configure(values=ips or ())
                        if ips and not entry.get().strip():
                            entry.set(ips[0])
                        if not ips:
                            p.status.set('未偵測到區網 IPv4。請連上路由器後重新偵測，或手動輸入。')
                def start(private):
                    try:
                        origin = gateway.get().strip().rstrip('/').lower() if private else ''
                        if private and not origin:
                            raise ValueError('請先偵測或貼上私人 HTTPS 網址。')
                        ip = '127.0.0.1' if origin else entry.get().strip()
                        if not origin and ip.startswith('127.'):
                            raise ValueError('請選擇電腦的區網網卡。')
                        if not private and (not certificate.get().strip() or not key.get().strip()):
                            raise ValueError('請先選擇手機已信任的憑證 PEM 與私鑰 PEM。')
                        context=None if private else lan_tls(certificate.get().strip(),key.get().strip())
                        self.server = PreviewServer(ip,fallback=True,external=lambda:app.external_task,
                                                    https_origin=origin,tls=context,
                                                    review_project=lambda:app.master.cfg['folder']).start()
                    except (OSError,ValueError,ssl.SSLError) as exc:
                        p.status.set('服務啟動失敗。請確認位址屬於這台電腦的區網網卡。 '+str(exc))
                        return
                    render()
                    verify(self.server)
                p.button('連線 · 同 Wi-Fi',lambda:start(False),True)
                p.button('連線 · 手機在外網',lambda:start(True),True)
                p.button('重新偵測區網網卡', lambda: self.work(addresses, found))
                self.work(addresses, found)
            p.text('連不上時',True)
            p.text('用手機 Safari 或 Chrome 開啟完整 http 網址（含連接埠與連線代碼）。停止或重啟後請重新掃碼。')
            p.text('若電腦自測通過且手機仍逾時，檢查私人網路防火牆是否允許 Python、手機是否使用訪客 Wi-Fi 或 VPN、路由器是否開啟裝置隔離。')
            if os.name == 'nt':
                def network():
                    try:
                        os.startfile('ms-settings:network-status')
                    except OSError as exc:
                        p.status.set(str(exc))
                p.button('開啟 Windows 網路設定', network)
        render()

    def close(self):
        if self.server:self.server.stop()
