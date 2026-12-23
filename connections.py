"""Connection setup. Providers handle account sign-in in their official browser tabs."""
import os
import shutil
import subprocess
import sys
import json
import webbrowser
from pathlib import Path
from sheets import Sheet
from ai_link import EXTENSION, URLS, register_host


def browser_exe(name):
    if os.name == 'nt':
        suffix = 'Google/Chrome/Application/chrome.exe' if name=='Chrome' else 'Microsoft/Edge/Application/msedge.exe'
        return next((str(Path(root)/suffix) for var in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA')
                     if (root:=os.getenv(var)) and (Path(root)/suffix).is_file()), None)
    names = ('google-chrome','chromium','chromium-browser') if name=='Chrome' else ('microsoft-edge','microsoft-edge-stable')
    return next((path for item in names if (path:=shutil.which(item))),None)


def show_setup(app):
    panel=Sheet(app,'連接 AI',app.palette)
    def message(s):panel.status.set(s)
    def open_page(url):
        name=app.settings.get('link_browser','Chrome')
        try:
            exe=browser_exe(name)
            if exe:subprocess.Popen([exe,url])
            elif sys.platform=='darwin':
                subprocess.Popen(['open','-a','Google Chrome' if name=='Chrome' else 'Microsoft Edge',url])
            elif url.startswith('https://') and webbrowser.open(url):message('已開啟預設瀏覽器，請確認使用安裝擴充功能的設定檔。')
            else:message('請在 '+name+' 的網址列開啟 '+url)
        except OSError as exc:message(str(exc))
    def valid_folder():
        try:
            mf=json.loads((EXTENSION/'manifest.json').read_text(encoding='utf8'))
            if mf.get('manifest_version')!=3:raise ValueError()
            return True
        except (OSError,ValueError):
            message('找不到可讀的 browser_extension/manifest.json。請重新完整解壓縮 ZIP。')
            return False
    def copy_path():
        if valid_folder():
            app.clipboard_clear();app.clipboard_append(str(EXTENSION))
            message('已複製路徑，最後一層是 browser_extension。')
    def folder():
        if not valid_folder():return
        try:
            if os.name=='nt':os.startfile(EXTENSION)
            else:subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(EXTENSION)])
        except OSError:message('請使用「複製正確路徑」，再貼到檔案總管的網址列。')
    def install():
        if not valid_folder():return
        try:register_host()
        except (OSError,ValueError) as exc:message('無法註冊連接器：'+str(exc));return
        copy_path()
        open_page('edge://extensions/' if app.settings.get('link_browser')=='Edge' else 'chrome://extensions/')
    def select(name):
        app.settings['link_browser']=name;app.save_settings();render('安裝')
    def official(name):
        app.settings['show_demo']=False;app.save_settings();open_page(URLS[name])
    def render(page):
        panel.clear()
        for tab in ('安裝','登入','排除問題'):
            panel.button(tab,lambda n=tab:render(n),tab==page,panel.menu,'left')
        if page=='安裝':
            panel.text('1　選擇平常登入的瀏覽器',True)
            r=panel.row()
            for n in ('Chrome','Edge'):panel.button(n,lambda n=n:select(n),n==app.settings.get('link_browser'),r,'left')
            panel.text('2　載入擴充功能',True)
            panel.text('先按下方按鈕，把連接器指到目前的 App。再於瀏覽器開啟「開發人員模式」，從本版載入 browser_extension。')
            panel.text('載入後重新整理要追蹤的聊天室，再點擴充功能的「重新連接」。')
            panel.button('註冊並開啟擴充功能頁',install,True)
            panel.text('3　選取這個資料夾',True)
            panel.text(str(EXTENSION),accent=True)
            panel.text('這個視窗只列資料夾是正常的。在視窗按 Alt+D，貼上完整路徑，按 Enter，再按右下角「選取資料夾」。瀏覽器會自行讀取其中的 manifest.json；檔案總管可以查看它。')
            panel.button('複製正確路徑',copy_path);panel.button('在檔案總管開啟資料夾',folder)
            panel.button('已完成安裝，前往登入　›',lambda:render('登入'),True)
        elif page=='登入':
            panel.text('選擇 AI 並登入官方網站',True)
            panel.text('使用剛安裝擴充功能的同一個瀏覽器設定檔。登入後，請進入一個實際聊天室。')
            for name in URLS:panel.button(name,lambda n=name:official(n))
            panel.text('讓聊天室出現在任務頁',True)
            panel.text('點瀏覽器的拼圖 → Memory Hub →「連接」。允許該網站後，回到任務頁；已授權的服務會出現對應分頁。')
            panel.text('若是一般 ChatGPT 網址中的 Codex 工作對話，請在該分頁選「追蹤此 Codex 工作聊天室」。')
        else:
            for title,desc in [
                ('資訊清單檔案遺失或無法讀取','若選到 AI_Memory_Hub_v2.0、看到 app.py，請再進入 browser_extension 一層。不要選 ZIP 或 manifest.json 檔案本身。'),
                ('找不到 browser_extension','用檔案總管對 ZIP 選「解壓縮全部」。啟動解壓後的 App，再按「開啟資料夾」。'),
                ('擴充功能就緒，桌面卻未連線','「連接器已就緒」只表示瀏覽器找到了本機程式。若同時有新舊版本，請關閉舊 App；用這個新版重新註冊，載入新版 browser_extension，重新整理聊天室，再點重新連接。'),
                ('已安裝但連接器離線','若曾移動或升級資料夾，回「安裝」重新註冊，並在擴充功能頁載入新版的 browser_extension。確認瀏覽器與設定檔一致，再重新整理聊天室。'),
                ('登入後仍然沒有任務','請進入對話而非網站首頁，按拼圖 → Memory Hub → 連接並保留分頁。若顯示「狀態未確認」，目前網頁沒有可辨識的生成訊號。'),
                ('看不到開發人員模式','確認開啟的是電腦版 Chrome 或 Edge 的擴充功能頁。公司政策可能限制安裝，請向管理員確認。'),
                ('我正在 iPhone 上測試','電腦負責讀取已授權的聊天室。從「設定 → 手機測試」開啟區域網路預覽，即可在手機查看任務。')]:
                panel.text(title,True);panel.text(desc)
    render('安裝')
