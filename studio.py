import json
import queue
from collections import deque
import random
import threading
import time
import uuid
import webbrowser
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont
from tkinter.scrolledtext import ScrolledText
from PIL import Image, ImageTk, ImageOps
from ai_link import read_status
from actor_art import actor_frame
from companion import CHARACTERS, STATUS_LABELS
from character_library import BASE_CHARACTERS, preset_character
import journal
from version_info import PRODUCT, EDITION
import studio_ui
from engine import (ROOT, LOCAL, API, CHATGPT, EXTRACT, CLOUD_KEYS, cloud_key, set_openai_session_key,
                    probe_provider, save, run, route, answer_question)
from studio_motion import ACTIONS, StudioMotion
from social_dialogue import generate_exchange
from team_feed import STATE as TASK_STATES, PROVIDER as STUDIO_PROVIDER

BG='#191823'; PANEL='#2b2839'; TEXT='#f5edf7'; MUTED='#c0b1cb'; GOLD='#ffd8a4'
GOAL='把這份版本更新紀錄整理成給客戶看的說明，再請另一位成員核對。'
PATH=ROOT/'work'/'settings.json'
APPEARANCES = {label: code for code, label in CHARACTERS.items()}
NEW_MEMBERS = ('零', '小奈')
BROWSER_APPEARANCES = {'Codex':'零', 'Claude':'小凜', 'Grok':'小紫', 'Gemini':'小奈'}


class StudioButton(tk.Button):
    """保留鍵盤與滑鼠的原生按鈕行為，漸變顯示懸停與按壓。"""
    def __init__(self, parent, *, primary=False, **opts):
        self.base = '#594762' if primary else '#40364b'
        self.fill = self.base
        self.effect = None
        super().__init__(parent, bg=self.base, activebackground=self.base, fg=TEXT,
                         activeforeground=TEXT, disabledforeground=MUTED, bd=0, relief='flat',
                         highlightthickness=1, highlightbackground='#61536a',
                         highlightcolor='#dfb8de', cursor='hand2', **opts)
        for event, color in {'<Enter>':'#6a5376', '<Leave>':self.base,
                             '<ButtonPress-1>':'#815f83', '<ButtonRelease-1>':'#6a5376',
                             '<FocusIn>':'#63506d', '<FocusOut>':self.base}.items():
            self.bind(event, lambda _, target=color: self.fade(target), add='+')
        self.bind('<Destroy>', self.cancel_effect, add='+')

    def cancel_effect(self, _=None):
        if self.effect:
            self.after_cancel(self.effect)
            self.effect = None

    def fade(self, target):
        self.cancel_effect()
        if self['state'] == 'disabled':
            return
        start, end = self.winfo_rgb(self.fill), self.winfo_rgb(target)
        def step(index):
            self.fill = '#%02x%02x%02x' % tuple(round((a+(b-a)*index/5)/257) for a,b in zip(start,end))
            self.configure(bg=self.fill, activebackground=self.fill)
            self.effect = self.after(18, step, index+1) if index<5 else None
        step(1)


def read(p,default):
    try:return json.loads(p.read_text(encoding='utf-8'))
    except (FileNotFoundError,ValueError):return default

def use_preset_members(settings):
    # 將舊服裝人物的外觀映射回原角色。成員 ID、名牌、職責和 AI 綁定隨原設定保留。
    settings.pop('scene_outfits', None)
    settings.pop('profile_settings', None)
    for member in settings['members']:
        previous = member.get('character_id')
        code = preset_character(previous)
        if code and code != previous:
            member.update(character_id=code, appearance=BASE_CHARACTERS[code])


class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f'Memory Hub Studio  /  {PRODUCT} {EDITION}')
        self.geometry('1220x780');self.minsize(930,640);self.configure(bg=BG)
        self.cfg=read(PATH,dict(scene='客廳',folder=str(ROOT/'project'),provider=LOCAL,model='qwen3',members=[
            dict(name='撰稿員',appearance='小紫',role='撰寫',provider=LOCAL,model='qwen3'),dict(name='核對員',appearance='小凜',role='核對',provider=LOCAL,model='qwen3')]))
        use_preset_members(self.cfg)
        for m in self.cfg['members']:
            m.setdefault('id',uuid.uuid4().hex)
        # 新角色加入既有團隊，保留原成員、職責與供應者。之後可在人物卡移出。
        if not self.cfg.get('new_members_added'):
            names = {member['name'] for member in self.cfg['members']}
            names.add(self.cfg.get('alias','阿澪'))
            for name in NEW_MEMBERS:
                if name not in names:
                    self.cfg['members'].append(dict(name=name, appearance=name, role='NPC', provider='NPC',
                                                    model='', id=uuid.uuid4().hex))
            self.cfg['new_members_added'] = True
        # 只遷移一次。使用者移出兔兒後，下次啟動保留該決定。
        if not self.cfg.get('tuer_added'):
            occupied = {self.cfg.get('alias','阿澪'), *(m['name'] for m in self.cfg['members'])}
            if not any(m.get('appearance') == '兔兒' for m in self.cfg['members']):
                name = '兔兒' if '兔兒' not in occupied else next(
                    f'兔兒 {n}' for n in range(2, len(occupied)+2) if f'兔兒 {n}' not in occupied)
                self.cfg['members'].append(dict(name=name, appearance='兔兒', role='NPC', provider='NPC',
                                                model='', id=uuid.uuid4().hex))
            self.cfg['tuer_added'] = True
        save(PATH,self.cfg)
        self.metrics=tk.StringVar()
        self.chatting=False;self.generation=0;self.bubbles={};self.actor_images={};self.glance=tk.StringVar(value="等待任務");self.monitor=None;self.artkey=None;self.activity_rows=[];self.browser_guests={}
        self.backgrounds={k:Image.open(ROOT/"assets"/f).convert("RGB") for k,f in [("辦公室","office.jpg"),("客廳","lounge.jpg")]}
        self.q=queue.Queue();self.busy=False;self.active='';self.motion=StudioMotion()
        self.actor_states = {}
        self.social_status = tk.StringVar(value="尚未取得角色 AI 回覆。")
        self.last_social = float("-inf")
        self.remote_work = None
        self.remote_message = ''
        self.remote_error = False
        style=ttk.Style(self);style.theme_use('clam')
        style.configure('TButton',padding=(10,7),background='#453953',foreground=TEXT,borderwidth=0)
        style.map('TButton',background=[('pressed','#7c5c81'),('active','#655376')])
        studio_ui.install_theme(self)
        from monitor import MemoryHub
        from sheets import rounded
        self.rounded = rounded
        self.events = []
        self.columnconfigure(0, weight=2, uniform='studio')
        self.columnconfigure(1, weight=1, uniform='studio')
        self.rowconfigure(0, weight=1)
        left = tk.Frame(self, bg=BG)
        left.grid(row=0, column=0, sticky='nsew', padx=(16,4), pady=(12,16))
        head = tk.Frame(left, bg=BG)
        head.pack(fill='x', pady=(0,9))
        families = set(tkfont.families(self))
        script = 'Segoe Print' if 'Segoe Print' in families else 'Georgia'
        brush = 'DFKai-SB' if 'DFKai-SB' in families else 'Microsoft JhengHei'
        tk.Label(head,text='M e m o r y   H u b',bg=BG,fg='#fff4eb',
                 font=(script,15,'bold italic')).pack(side='left')
        tk.Label(head,text='  /  工 作 室',bg=BG,fg='#f8d8bd',
                 font=(brush,15,'bold')).pack(side='left')
        self.menu_button = StudioButton(head,text='工作室選單  ▾',command=self.open_workspace_menu,padx=9,pady=5)
        self.menu_button.pack(side='right')
        tk.Label(head,textvariable=self.metrics,bg=BG,fg=MUTED,font=('Microsoft JhengHei',9)).pack(side='right',padx=8)
        nav = tk.Frame(left,bg=BG)
        nav.pack(fill='x',pady=(0,10))
        for i,(title, action) in enumerate((('任務監看',self.open_browser_tasks),('專案對話',self.transcript),
                                            ('人物圖鑑',self.open_characters),('小工具  ▾',self.open_tools))):
            nav.columnconfigure(i,weight=1,uniform='nav')
            button = StudioButton(nav,text=title,width=1,pady=8,command=action,primary=(i==0))
            button.grid(row=0,column=i,sticky='ew',padx=(0,4))
            if i==3:
                self.tools_button = button
        # 首頁待辦固定在場景上方。角色位置與一般問答不因任務更新而移動。
        self.next_step=StudioButton(left,text='讀取專案待辦…',command=self.open_inbox,anchor='w',padx=12,pady=7)
        self.next_step.pack(fill='x',pady=(0,8))
        self.canvas=tk.Canvas(left,bg=PANEL,highlightthickness=0)
        self.canvas.pack(fill='both',expand=True)
        self.monitor=MemoryHub(self)
        self.monitor.grid(row=0,column=1,sticky='nsew',padx=(2,5))
        self.monitor.end_splash()
        self.compose=tk.Frame(self.monitor.canvas,bg='#332f3d',padx=6,pady=4)
        self.entry=tk.Text(self.compose,height=2,width=8,bg='#332f3d',fg=TEXT,insertbackground=TEXT,
                           relief='flat',wrap='word',font=('Microsoft JhengHei',10))
        self.entry.pack(side='left',expand=True,fill='both')
        self.entry.bind('<Control-Return>',lambda event:self.send(direct=True))
        self.project_button=StudioButton(self.compose,text='專案交辦',command=lambda:self.send(project_task=True),padx=4)
        self.project_button.pack(side='right',fill='y')
        self.send_button=StudioButton(self.compose,text='問 AI',command=lambda:self.send(direct=True),primary=True,padx=7)
        self.send_button.pack(side='right',fill='y')
        self.latest=tk.Button(self.monitor.canvas,bg='#493f50',fg=TEXT,activeforeground=TEXT,
                              activebackground='#55475c',relief='flat',anchor='w',justify='left',
                              command=self.current_transcript,padx=7,pady=5,font=('Microsoft JhengHei',9))
        self.previous=tk.Label(self.monitor.canvas,bg='#65535a',fg=TEXT,anchor='w',justify='left',
                               padx=7,pady=3,font=('Microsoft JhengHei',9))
        self.hint=tk.Label(self.entry,text='輸入對話…',bg='#332f3d',fg=MUTED,font=('Microsoft JhengHei',10))
        self.hint.bind('<Button-1>',lambda _:self.entry.focus_set())
        for event in ('<FocusIn>','<FocusOut>','<KeyRelease>'):
            self.entry.bind(event,lambda _:self.update_hint(),add='+')
        self.update_hint()
        self.monitor.home_overlay=self.layout_chat
        if journal.check():
            journal.release('Memory Hub Studio '+PRODUCT)
        else:
            self.after_idle(self.monitor.show_memory_issue)
        self.reload_chat();self.poll_hub();self.tick();self.after(100,self.drain)
        self.protocol('WM_DELETE_WINDOW',self.close);self.after(20000,self.social)

    def open_monitor(self, action):
        hub=self.monitor
        if hub.sheet:hub.sheet.close()
        if action=='gallery':
            hub.run_action('page:設定');hub.run_action('settings_tab:media')
        else:hub.run_action(action)

    def update_hint(self):
        if self.focus_get() is self.entry or self.entry.get('1.0','end').strip():self.hint.place_forget()
        else:self.hint.place(x=1,y=1)

    def layout_chat(self):
        hub=self.monitor
        if hub.sheet or hub.page!='首頁' or hub.splash:
            self.compose.place_forget();self.latest.place_forget();self.previous.place_forget();return
        left,_,right,bottom=hub.char_box()
        x,y=hub.pos(left+8,bottom-9)
        edge,_=hub.pos(right-8,bottom)
        width=max(60,int(edge-x))
        self.compose.place(x=x,y=y,width=width,anchor='sw')
        visible = list(self.quick_thread) if self.quick_visible else self.thread
        if visible:
            last=visible[-1]
            msg=' '.join(last['text'].split('\n紀錄：')[0].split())
            self.latest.configure(text=last['who']+'  ·  '+msg[:44]+('…' if len(msg)>44 else ''),
                                  wraplength=width-22)
            self.latest.place(x=x,y=y-self.compose.winfo_reqheight()-6,width=width,anchor='sw')
        else:self.latest.place_forget()
        if len(visible)>=2 and visible[-1]['who']!='你':
            prev=next((item for item in reversed(visible[:-1]) if item['who']=='你'),None)
            if prev:
                msg=' '.join(prev['text'].split())
                self.previous.configure(text='你  ·  '+msg[:32]+('…' if len(msg)>32 else ''),wraplength=width-42)
                self.previous.place(x=edge,y=y-self.compose.winfo_reqheight()-self.latest.winfo_reqheight()-12,
                                    width=width-16,anchor='se')
                return
        self.previous.place_forget()

    def transcript(self):
        return studio_ui.transcript(self,Path(self.cfg['folder']).name,self.thread)

    def current_transcript(self):
        if self.quick_visible:
            return studio_ui.transcript(self,'本次使用期間',self.quick_thread,title='AI 問答')
        return self.transcript()

    def open_workspace_menu(self):
        # 常用的場景與工作流程在這裡，裝置和素材集中到小工具。
        studio_ui.action_panel(self,self.menu_button,'工作室選單',[
            ('切換客廳／辦公室','',self.scene),
            ('角色動作與狀態預覽','步行、轉身、交流與六種人物狀態',self.show_actions),
            ('模型與專案設定','選 AI、測試連線及設定角色交流方式',self.settings),
            ('逐位人物步態驗收','播放並逐格查看正面、背面和裙襬幅度',lambda:webbrowser.open((ROOT/'步態驗收'/'開始驗收.html').as_uri())),
            ('任務紀錄','查看資料來源、結果與核對',self.history),
            ('由 AI 判斷交辦或筆記','依右側輸入框內容交給經理判斷並保存專案紀錄',self.send),
        ])

    def open_tools(self):
        studio_ui.action_panel(self,self.tools_button,'小工具',[
            ('瀏覽器連線','查看已開啟聊天室的任務進度',lambda:self.open_monitor('setup_ai')),
            ('手機即時畫面','區網檢視、配對及手機交辦',lambda:self.open_monitor('phone_sheet')),
            ('素材圖庫','人物、背景與 AI 作圖提示詞',lambda:self.open_monitor('gallery')),
            ('專案記憶','查看本機記事與完成紀錄',lambda:self.open_monitor('page:記憶')),
            ('所在地天氣','預報及定位選項',lambda:self.open_monitor('weather_sheet')),
            ('本機摘錄與核對','使用已選專案文件驗證流程',self.local_run),
        ])

    def open_characters(self,selected=None):
        selected = selected or self.monitor.settings.get('companion_id','arei')
        return studio_ui.character_collection(self,selected if selected in CHARACTERS else 'arei')

    def add_profile(self,code):
        # 已入場的同一位人物打開配置。第一次入場以其人物檔預填設定。
        for i,member in enumerate(self.cfg['members']):
            if member.get('character_id')==code:
                return self.member(i)
        return self.member(None,character_id=code)

    def use_profile_portrait(self,code):
        hub = self.monitor
        previous = dict(hub.settings)
        hub.settings['companion_id'] = preset_character(code, 'arei')
        if not hub.save_settings():
            hub.settings = previous
            return False
        hub.release_sources()
        self.open_monitor('page:首頁')
        return True

    def local_run(self):
        if self.busy:return
        if not self.entry.get('1.0','end').strip():self.entry.insert('1.0',GOAL)
        self.send(True);self.update_hint()

    def event(self,who,text):
        self.events.append((who,text))
        self.events=self.events[-3:]
        if who:
            self.bubbles[who]=(text,time.monotonic()+8)

    def poll_hub(self):
        self.refresh_next_step()
        online,providers,rows=read_status()
        from team_feed import today_metrics
        finished,decisions,revision=today_metrics()
        self.metrics.set(f'今日批准 {finished} · 自主派工 {decisions} · 待修訂 {revision}')
        self.activity_rows=rows
        # 已授權的瀏覽器服務依連線狀態入場。點來賓可查看任務監看。
        self.browser_guests = {provider: BROWSER_APPEARANCES[provider] for provider in providers
                               if provider in BROWSER_APPEARANCES}
        self.system_online = online
        if rows:
            top=rows[0];self.glance.set(top['provider']+'  ·  '+top['title']+'  /  '+(top.get('activity') or top['state']))
        else:self.glance.set('等待瀏覽器聊天室或新的 Agent 交辦')
        self.after(2000,self.poll_hub)
    def social(self):
        # 啟用後定期啟動交流，任一時間只允許一組。
        self.after(75000,self.social)
        if self.cfg.get('social'):
            self.request_social()

    def request_social(self, selected=None):
        now = time.monotonic()
        if self.busy or self.chatting or (selected is None and now-self.last_social<45):
            return '目前有工作或角色交流正在處理。'
        profiles = {'阿澪':dict(label=self.cfg.get('alias','阿澪'),role='協調',
                              provider=self.cfg['provider'],model=self.cfg['model'])}
        profiles.update({m['name']:dict(m,label=m['name']) for m in self.cfg['members']})
        mode = self.cfg.get('social_mode','共用 Ollama' if self.cfg.get('social') else '共用經理 AI')
        if mode in ('共用 Ollama','共用經理 AI'):
            provider = LOCAL if mode=='共用 Ollama' else self.cfg['provider']
            name = self.cfg.get('social_model','qwen3') if mode=='共用 Ollama' else self.cfg['model']
            for profile in profiles.values():
                profile.update(provider=provider,model=name)
        profiles = {key:value for key,value in profiles.items()
                    if value['provider'] in (LOCAL,*CLOUD_KEYS) and value['model']}
        if len(profiles)<2 or (selected is not None and selected not in profiles):
            self.social_status.set('請先為至少兩位角色設定可用的 AI 與模型。')
            return self.social_status.get()
        names = (selected, random.choice([key for key in profiles if key!=selected])) if selected else tuple(random.sample(list(profiles),2))
        self.chatting = True
        self.last_social = now
        generation,scene = self.generation,self.cfg['scene']
        self.social_status.set('正在等候兩位角色的 AI 輪流回覆。')

        def generate():
            try:
                lines = generate_exchange(*(profiles[key] for key in names),scene)
                self.q.put(('social',generation,(names,lines)))
            except Exception as exc:
                self.q.put(('social_error',generation,str(exc)))
            finally:
                self.q.put(('social_end','',''))
        threading.Thread(target=generate,daemon=True).start()
        return self.social_status.get()

    def label(self,parent,text,size=12,bg=PANEL):
        return tk.Label(parent,text=text,font=('Microsoft JhengHei',size,'bold'),bg=bg,fg=TEXT,anchor='w')
    def reload_chat(self):
        # 切換專案或模型時清除暫存，避免將上一個對話帶到新供應者。
        self.quick_thread=deque(maxlen=10)
        self.quick_visible=False
        self.hist=read(ROOT/'work'/'conversations.json',{});self.thread=self.hist.setdefault(self.cfg['folder'],[])
        self.source_rows=None
        self.layout_chat()

    def refresh_next_step(self):
        import human_review as review
        from task_followup import source_requests
        folder=self.cfg['folder']
        try:
            if self.source_rows is None:
                review.reconcile(folder)
                self.source_rows=source_requests(folder)
            rows=review.listing(folder,with_reason=True)
        except journal.MemoryUnavailable as exc:
            self.next_step.configure(text=str(exc))
            self.inbox_rows=[]
            return
        labels={review.PENDING:'查看待審稿',review.DECISIONS['return']:'依退回理由修訂',
                review.DECISIONS['approve']:'取得批准文件'}
        ranked=[dict(r,action=labels[r['state']]) for r in rows if r['state'] in labels]
        registered={r['task_id'] for r in rows}
        self.inbox_rows=[dict(r,action='補資料') for r in self.source_rows if r['task_id'] not in registered]+ranked
        if self.inbox_rows:
            first=self.inbox_rows[0]
            version=f" v{first['version']}" if 'version' in first else ''
            self.next_step.configure(text=f"{self.cfg.get('alias','阿澪')}  ·  {first['action']}{version}　{first['title'][:36]}　›")
        else:
            self.next_step.configure(text='目前沒有待處理任務　·　查看專案待辦')

    def open_inbox(self):
        from engine import resume_sources
        from review_panel import open_review
        self.source_rows=None
        self.refresh_next_step()
        d=tk.Toplevel(self)
        d.title('專案待辦與取件')
        folder=self.cfg['folder']
        items=list(self.inbox_rows)
        view=tk.Listbox(d,width=70,height=min(12,max(3,len(items))),exportselection=False)
        view.pack(fill='both',expand=True,padx=10,pady=8)
        for row in items:
            version=f" v{row['version']}" if 'version' in row else ''
            view.insert('end',row['action']+version+'　'+row['title'])
        note=ttk.Label(d,text='目前沒有待辦。' if not items else '',wraplength=530)
        note.pack(fill='x',padx=10)
        bar=ttk.Frame(d)
        bar.pack(padx=8,pady=8)
        def act(kind):
            selection=view.curselection()
            if not selection:return
            row=items[selection[0]]
            if row['action']!='補資料':
                d.destroy()
                open_review(self,row['task_id'])
                return
            if folder!=self.cfg['folder']:
                note.configure(text='目前專案已切換，請重新開啟待辦。')
                return
            path=row['source']
            if kind=='file':
                path=filedialog.askopenfilename(parent=d,filetypes=[('UTF-8 文件','*.txt *.md')])
            elif kind=='folder':
                path=filedialog.askdirectory(parent=d)
            if not path:return
            def work(emit):
                _,result=resume_sources(row['task_id'],folder,path,emit)
                if result['status']=='受阻':
                    raise ValueError(result['events'][-1]['text'])
                return '原任務已送審，請在首頁查看草稿。'
            def finished(message):
                if not d.winfo_exists():return
                note.configure(text=message)
                if message=='原任務已送審，請在首頁查看草稿。':
                    row.update(action='查看待審稿',state='待人工審核')
                    index=selection[0]
                    view.delete(index)
                    view.insert(index,'查看待審稿 v1　'+row['title'])
                    view.selection_set(index)
                    select()
            if self.start_followup(work,finished):
                row['source']=path
                note.configure(text='正在重新檢索與核對…')
        buttons=[]
        for kind in ('retry','file','folder'):
            button=ttk.Button(bar,command=lambda k=kind:act(k))
            button.pack(side='left',padx=3)
            buttons.append(button)
        def select(_=None):
            if not view.curselection():
                for b in buttons:b.pack_forget()
                return
            row=items[view.curselection()[0]]
            missing=row['action']=='補資料'
            if missing:
                note.configure(text='上次檢索位置　'+row['source'])
            else:
                reason=row.get('return_reason')
                note.configure(text=row['state']+('　上次退回原因：'+reason if reason else ''))
            for i,(b,label) in enumerate(zip(buttons,('重新搜尋' if missing else row['action'],'加入參考檔','改選資料夾'))):
                b.configure(text=label)
                if missing or i==0:b.pack(side='left',padx=3)
                else:b.pack_forget()
        if items:view.selection_set(0)
        select()
        view.bind('<<ListboxSelect>>',select)
        return d

    def start_followup(self,work,finished):
        if not self.editable():return False
        self.busy=True
        self.active='阿澪'
        self.quick_visible=False
        self.send_button.configure(state='disabled',text='處理中')
        self.project_button.configure(state='disabled')
        def worker():
            try:
                message=work(lambda who,line:self.q.put(('event',who,line)))
            except Exception as exc:
                message=str(exc)
            self.q.put(('say','阿澪',message))
            self.q.put(('agent_probe',finished,message))
            self.q.put(('done','',''))
        threading.Thread(target=worker,daemon=True).start()
        return True
    def say(self,who,text):
        self.thread.append(dict(who=who,text=text))
        save(ROOT/'work'/'conversations.json',self.hist)
        self.layout_chat()
    def close(self):
        if self.busy:messagebox.showinfo('工作中','等待目前工作結束後即可關閉。');return
        if self.monitor is not None and self.monitor.winfo_exists():self.monitor.on_close()
        self.destroy()
    def editable(self):
        if self.busy:messagebox.showinfo('執行中','請等這次交辦結束後再調整團隊。');return False
        return True
    def scene(self):
        self.cfg['scene']='客廳' if self.cfg['scene']=='辦公室' else '辦公室';save(PATH,self.cfg)

    def show_actions(self):
        dialog = tk.Toplevel(self)
        dialog.title('角色動作與狀態預覽')
        dialog.transient(self)
        dialog.geometry(f'+{self.winfo_rootx()+max(12,self.winfo_width()-375)}+{self.winfo_rooty()+80}')
        names = {'阿澪': self.cfg.get('alias','阿澪')}
        names.update({member['name']: member['name'] for member in self.cfg['members']})
        selected = tk.StringVar(value=names['阿澪'])
        ttk.Combobox(dialog, textvariable=selected, values=list(names.values()), state='readonly').pack(
            fill='x', padx=14, pady=12)
        result = tk.StringVar(value='選擇角色後，可在場景中直接觀看動作或狀態。')
        buttons = ttk.Frame(dialog)
        buttons.pack(padx=12)
        def play(action):
            name = next(key for key, label in names.items() if label == selected.get())
            if action=='ai-talk':
                result.set(self.request_social(name))
                return
            ready = self.motion.play(name,action,time.monotonic(),preset=action=='talk')
            if not ready:
                result.set('角色正在工作，或目前沒有可交流的對象。')
            else:
                result.set('正在走向其他角色，抵達後會輪流說話。' if action=='talk' else '已送出動作。')
        for label, action in ACTIONS.items():
            caption = '預設交流' if action=='talk' else label
            StudioButton(buttons,text=caption,command=lambda value=action: play(value),padx=8,pady=6).pack(
                side='left', padx=2)
        StudioButton(dialog,text='AI 生成交流',command=lambda:play('ai-talk'),primary=True,padx=8,pady=6).pack(pady=(8,3))
        ttk.Label(dialog,textvariable=self.social_status,wraplength=365).pack(padx=12)
        ttk.Label(dialog,text='角色狀態預覽').pack(pady=(12,5))
        statuses = ttk.Frame(dialog)
        statuses.pack(padx=12)
        def preview(state):
            name = next(key for key, label in names.items() if label == selected.get())
            if self.motion.show_status(name, state, time.monotonic()):
                result.set('已恢復即時顯示。' if state=='live' else f'正在預覽「{STATUS_LABELS[state]}」，8 秒後恢復即時。')
            else:
                result.set('角色正在執行任務，請選擇其他角色。')
        for i, (state, label) in enumerate(STATUS_LABELS.items()):
            StudioButton(statuses,text=label,command=lambda value=state:preview(value),padx=7,pady=5).grid(
                row=i//3,column=i%3,sticky='ew',padx=2,pady=2)
        ttk.Button(dialog,text='恢復即時',command=lambda:preview('live')).pack(pady=(6,0))
        ttk.Label(dialog, textvariable=result).pack(padx=12,pady=11)

    def settings(self):
        if not self.editable():return
        d=tk.Toplevel(self,bg=BG)
        d.title('AI 連線與專案')
        d.transient(self)
        d.grab_set()
        ttk.Label(d,text='選擇 AI 並測試連線',font=('Microsoft JhengHei',14,'bold')).pack(padx=16,pady=(12,2))
        data={}
        for key,title,opts in [('provider','工作室 AI 提供者',[LOCAL,API,CHATGPT]),('model','模型名稱',[]),('folder','專案資料夾（UTF-8 TXT、MD）',[])]:
            ttk.Label(d,text=title).pack(anchor='w',padx=14,pady=(9,0));v=tk.StringVar(value=self.cfg[key]);data[key]=v
            w=ttk.Combobox(d,textvariable=v,values=opts,state='readonly') if opts else ttk.Entry(d,textvariable=v,width=50)
            w.pack(fill='x',padx=14)
        def browse():
            folder=filedialog.askdirectory(parent=d)
            if folder:data['folder'].set(folder)
        ttk.Button(d,text='選擇資料夾',command=browse).pack()
        provider_help=tk.StringVar()
        ttk.Label(d,textvariable=provider_help,wraplength=450,justify='left').pack(padx=12,pady=5)
        key_field = ttk.Entry(d, show='●', width=48)
        key_status = tk.StringVar(value='已取得 API 金鑰。' if cloud_key(CHATGPT) else '可貼上本次 API 金鑰，或由 OPENAI_API_KEY 讀取。')
        ttk.Label(d, text='OpenAI API 金鑰（僅本次啟動使用）').pack()
        key_field.pack(padx=12,pady=3)
        check_row = ttk.Frame(d)
        check_row.pack()
        def forget_key():
            key_field.delete(0, 'end')
            set_openai_session_key('')
            key_status.set('已恢復讀取 OPENAI_API_KEY。')
        def check():
            name, key = data['model'].get().strip(), key_field.get().strip()
            if not name:
                key_status.set('請先填模型名稱。')
                return
            provider = data['provider'].get()
            roles=[alias.get().strip() or '阿澪']
            for member in self.cfg['members']:
                shared=provider==CHATGPT and all_roles.get() and member['role'] in ('撰寫','核對') and member['provider']!='NPC'
                if shared or (member['provider'],member.get('model'))==(provider,name):
                    roles.append(member['name'])
            key_status.set(f'正在測試 {provider}…')
            check_button.configure(state='disabled')
            def work():
                try:
                    reply=probe_provider(provider,name,key or None)
                    result=f'{provider} · {name}　回覆「{str(reply).strip()[:100]}」\n使用角色：'+ '、'.join(roles)
                except Exception as exc:
                    result=f'{provider} · {name}　測試失敗。{exc}'
                self.q.put(('agent_probe', finish, result))
            def finish(result):
                if d.winfo_exists():
                    key_status.set(result)
                    check_button.configure(state='normal')
            threading.Thread(target=work, daemon=True).start()
        check_button = ttk.Button(check_row, text='測試所選 AI', command=check)
        check_button.pack(side='left', padx=4)
        ttk.Button(check_row, text='清除本次金鑰', command=forget_key).pack(side='left', padx=4)
        ttk.Label(d, textvariable=key_status, wraplength=490).pack(padx=12,pady=4)
        all_roles = tk.BooleanVar(value=self.cfg.get('agent_all_roles', True))
        ttk.Checkbutton(d, text='使用 ChatGPT Agent 時，撰寫與核對也使用經理的模型',
                        variable=all_roles).pack(padx=12)
        ttk.Label(d,text='經理顯示名稱').pack()
        alias=ttk.Entry(d);alias.insert(0,self.cfg.get('alias','阿澪'));alias.pack()
        social=tk.BooleanVar(value=self.cfg.get('social',False))
        ttk.Checkbutton(d,text='待機時讓 AI 角色自主對話',variable=social).pack()
        ttk.Label(d,text='角色交流使用的 AI').pack()
        mode = tk.StringVar(value=self.cfg.get('social_mode','共用 Ollama' if self.cfg.get('social') else '共用經理 AI'))
        ttk.Combobox(d,textvariable=mode,values=('共用經理 AI','角色各自 AI','共用 Ollama'),state='readonly').pack()
        local_label=ttk.Label(d,text='共用 Ollama 的模型名稱')
        local_name=ttk.Entry(d);local_name.insert(0,self.cfg.get('social_model','qwen3'))
        def provider_fields(*_):
            provider = data['provider'].get()
            provider_help.set({
                LOCAL:'開啟 Ollama，填入已下載的模型名稱，例如 qwen3。',
                API:'填入 OpenAI API 專案中可使用的聊天模型。',
                CHATGPT:'填入 OpenAI API 專案中可用、支援結構化輸出的模型。'
            }.get(provider,'請選擇 AI 提供者。'))
            key_field.configure(state='disabled' if provider==LOCAL else 'normal')
            if mode.get()=='共用 Ollama':
                local_label.pack(before=feedback)
                local_name.pack(before=feedback)
            else:
                local_label.pack_forget()
                local_name.pack_forget()
        feedback=ttk.Label(d,text='共用經理 AI 可讓 NPC 一起交流；測試連線只會送出一句固定的測試文字。',wraplength=450)
        feedback.pack(pady=(5,0))
        mode.trace_add('write',provider_fields)
        data['provider'].trace_add('write',provider_fields)
        provider_fields()
        ttk.Label(d,textvariable=self.social_status,wraplength=445).pack(pady=4)
        def apply():
            vals={k:v.get().strip() for k,v in data.items()}
            if not Path(vals['folder']).is_dir() or not vals['model']:return messagebox.showerror('設定','請確認資料夾與模型名稱。',parent=d)
            manager=alias.get().strip()
            if not manager or any(m['name']==manager for m in self.cfg['members']):return messagebox.showerror('設定','經理名稱需與成員名稱不同。',parent=d)
            if vals['provider']!=LOCAL and key_field.get().strip():
                set_openai_session_key(key_field.get())
            self.generation+=1;self.cfg.update(vals,alias=manager,social=social.get(),social_mode=mode.get(),
                                               social_model=local_name.get().strip() or 'qwen3',
                                               agent_all_roles=all_roles.get());save(PATH,self.cfg);self.reload_chat();d.destroy()
        ttk.Button(d,text='儲存 AI 與專案設定',command=apply).pack(pady=10)
    def inspect_member(self,i):
        member = self.cfg['members'][i]
        records = []
        for path in sorted((ROOT/'work'/'tasks').glob('*/task.json'),reverse=True):
            record = read(path,{})
            if record.get('folder')!=self.cfg['folder']:
                continue
            historical = next((row['name'] for row in record.get('staff',[]) if row.get('id')==member['id']),member['name'])
            events = [event['text'] for event in record.get('events',[]) if event['who']==historical]
            if events:
                records.append((record['goal'],record['status'],events))
        return studio_ui.member_card(self,member,records,lambda:self.member(i),self.open_characters)

    def member(self,i,*,character_id=None):
        if not self.editable():return
        team=self.cfg['members']
        old=team[i] if i is not None else dict(name=CHARACTERS.get(character_id,'新成員'),
                                               role='NPC',provider='NPC',model='qwen3',character_id=character_id)
        if i is None:
            taken={member['name'] for member in team}|{'阿澪',self.cfg.get('alias','阿澪')}
            if old['name'] in taken:
                old['name'] += ' · 成員'
            if old.get('id') in {member['id'] for member in team}:
                old.pop('id',None)
        d=studio_ui.panel(self,'配置成員' if i is not None else '新增成員','名牌、角色職責、外觀與 AI 供應者','430x525')
        d.grab_set()
        v={}
        for k,title,opts in [('name','名牌',[]),('role','職責及 Skill',['撰寫','核對','NPC']),('provider','指派 AI',[LOCAL,*CLOUD_KEYS,'NPC']),('model','模型名稱',[])]:
            studio_ui.label(d,title,bg=BG).pack(anchor='w',padx=22,pady=(8,2))
            v[k]=tk.StringVar(value=old[k])
            w=ttk.Combobox(d,textvariable=v[k],values=opts,state='readonly',style='Hub.TCombobox') if opts else ttk.Entry(d,textvariable=v[k],style='Hub.TEntry')
            w.pack(fill='x',padx=22)
        studio_ui.label(d,'人物檔',bg=BG).pack(anchor='w',padx=22,pady=(8,2))
        appearance=tk.StringVar(value=CHARACTERS.get(old.get('character_id'),old.get('appearance','機器人')))
        ttk.Combobox(d,textvariable=appearance,values=['機器人',*BASE_CHARACTERS.values()],
                     state='readonly',style='Hub.TCombobox').pack(fill='x',padx=22)
        def apply(remove=False):
            new={k:a.get().strip() for k,a in v.items()}
            if not remove and (not new['name'] or new['name'] in ('阿澪',self.cfg.get('alias','阿澪')) or any(n['name']==new['name'] for j,n in enumerate(team) if j!=i)):return messagebox.showerror('人物卡','請給成員一個獨立名字。',parent=d)
            new['appearance']=appearance.get();new['id']=old.get('id',uuid.uuid4().hex)
            if code := APPEARANCES.get(new['appearance']):
                new['character_id'] = code
            if not remove and new['provider']!='NPC' and not new['model']:return messagebox.showerror('人物卡','請填入服務使用的模型名稱。',parent=d)
            self.generation+=1
            if remove:
                team.pop(i)
            elif i is None:
                team.append(new)
            else:
                team[i] = new
            save(PATH,self.cfg);d.destroy()
        ttk.Button(d,text='儲存配置',command=apply).pack(pady=5)
        if i is not None:ttk.Button(d,text='移出房間',command=lambda:apply(True)).pack(pady=5)
    def history(self):
        from review_panel import open_review
        d=tk.Toplevel(self);d.title('專案任務紀錄')
        ttk.Button(d,text='開啟人工審核與取件',command=lambda:open_review(self)).pack(anchor='w',padx=12,pady=8)
        w=ScrolledText(d,wrap='word');w.pack(fill='both',expand=True)
        for p in sorted((ROOT/'work'/'tasks').glob('*/task.json'),reverse=True):
            r=read(p,{})
            if r.get('folder')!=self.cfg['folder']:continue
            w.insert('end',r.get('goal','')+'  ·  '+r.get('status','')+'\n')
            for e in r.get('events',[]):w.insert('end',f"{e['who']}  {e['text']}\n")
            for s in r.get('sources',[]):w.insert('end',f"[{s['id']}] {s['file']} L{s['line']}  {s['text']}\n")
            w.insert('end',r.get('draft','')+'\n\n')
            try:
                from human_review import detail
                review=detail(p.parent.name,self.cfg['folder'])
            except journal.MemoryUnavailable:
                review=None
            if review:
                w.insert('end',f"人工審核：{review['state']}（v{review['version']}）\n")
                if review['draft']!=r.get('draft'):
                    w.insert('end','最新送審草稿\n'+review['draft']+'\n')
                for event in review['history']:
                    w.insert('end',f"{event['stamp']} UTC · {event['actor']} · {event['state_after']} · {event['reason']}\n" )
        w.configure(state='disabled')
    def scene_people(self):
        people = {'阿澪': ('阿澪', self.cfg.get('alias','阿澪'), self.focus_chat)}
        for index, member in enumerate(self.cfg['members']):
            people[member['name']] = (CHARACTERS.get(member.get('character_id'),member.get('appearance','機器人')), member['name'],
                                      lambda member_index=index: self.inspect_member(member_index))
        for provider, appearance in self.browser_guests.items():
            people['browser:'+provider] = (appearance, provider+' · 瀏覽器', self.open_browser_tasks)
        return people

    def tick(self):
        c = self.canvas
        c.delete('all')
        w,h = max(c.winfo_width(), 30),max(c.winfo_height(), 30)
        scene = self.cfg['scene']
        key = (scene,w,h)
        if key != self.artkey:
            self.backdrop = ImageTk.PhotoImage(ImageOps.fit(self.backgrounds[scene], (w,h), Image.Resampling.LANCZOS))
            self.artkey = key
        c.create_image(0,0,image=self.backdrop,anchor='nw')

        people = self.scene_people()
        now = time.monotonic()
        self.motion.generated_only = bool(self.cfg.get('social'))
        actors = self.motion.update(scene, list(people), now, self.active)
        if len(self.actor_images) > 200:
            self.actor_images.clear()
        browser_states = {}
        for row in self.activity_rows:
            if row['state'] in STATUS_LABELS:
                browser_states.setdefault('browser:'+row['provider'],row['state'])
        self.actor_states = {name:value for name,value in self.actor_states.items() if value[1]>now}
        base_size = min(w*(.30 if len(people)<4 else .235 if len(people)<7 else .185), h*.36, 235)

        # 由遠至近繪圖，依腳底高度做少量透視縮放。
        for j, (name, actor) in enumerate(sorted(actors.items(), key=lambda item: item[1].y)):
            kind, label, callback = people[name]
            actual = 'running' if self.active==name else browser_states.get(name,self.actor_states.get(name,('idle',0))[0])
            code = APPEARANCES.get(kind)
            size = max(48, round(base_size*(.76+actor.y*.30)/4)*4)
            pose,direction,frame = actor.frame(now,actual)
            x,y = actor.x*w, actor.y*h
            tag = 'actor'+str(j)
            shadow_w = size*.16
            c.create_oval(x-shadow_w,y-size*.026,x+shadow_w,y+size*.028,fill='#4c292b',outline='',tags=tag)
            if code:
                imgkey = (code,pose,direction,frame,size)
                if imgkey not in self.actor_images:
                    image = actor_frame(code,pose,direction,frame).resize((size,size), Image.Resampling.NEAREST)
                    self.actor_images[imgkey] = ImageTk.PhotoImage(image)
                c.create_image(x,y+size*2/128,image=self.actor_images[imgkey],anchor='s',tags=tag)
                above = y - size*.93
            else:
                hop = 3 if pose=='walk' and frame%4==1 else 0
                y -= hop
                c.create_rectangle(x-9,y-17,x+9,y,fill='#cbb5df',outline=BG,tags=tag)
                c.create_rectangle(x-14,y-32,x+14,y-13,fill='#d8c4e6',outline=BG,width=2,tags=tag)
                visor = x+3 if direction.endswith('right') else x-3
                c.create_rectangle(visor-7,y-27,visor+7,y-20,fill=BG,outline='',tags=tag)
                above = y-34

            bubble = self.bubbles.get(name)
            if bubble and bubble[1]>now:
                msg=' '.join(bubble[0].split())
                label+='  ·  '+msg[:24]+('…' if len(msg)>24 else '')
            state = actor.status(now, actual)
            if now < actor.preview_until:
                label+='  ·  預覽 '+STATUS_LABELS[state]
            elif state!='idle':
                label+='  ·  '+STATUS_LABELS[state]
            item = c.create_text(x,above,text=label,fill=TEXT,font=('Microsoft JhengHei',10,'bold'),
                                 width=max(95,min(w//4,180)),anchor='s',justify='center',tags=tag)
            l,t,r,b = c.bbox(item)
            plate = self.rounded(c,l-8,t-3,r+8,b+3,9,'#42374a')
            c.addtag_withtag(tag,plate)
            c.tag_lower(plate,item)
            if line := actor.speech(now):
                # 訊息和名牌分開，保留完整句子。氣泡限位在場景內。
                line = 'AI 交流\n'+line if actor.speech_ai else line
                bx = max(105,min(w-105,x))
                speech = c.create_text(bx,max(42,t-12),text=line,fill='#352936',
                                       font=('Microsoft JhengHei',12),width=max(120,min(208,w//3)),
                                       anchor='s',justify='left',tags=tag)
                sl,st,sr,sb = c.bbox(speech)
                speech_bg = self.rounded(c,sl-10,st-6,sr+10,sb+5,10,'#fff4e5')
                c.addtag_withtag(tag,speech_bg)
                c.tag_lower(speech_bg,speech)
            c.tag_bind(tag,'<Button-1>',lambda _, action=callback:action())

        status = scene+'  ·  '+('派工中' if self.busy else '工作室就緒')
        self.canvas_chip(w-14,14,status,'ne','#563d43',lambda _:self.scene())
        if self.system_online:
            self.canvas_chip(14,14,f'瀏覽器已連接 · {len(self.browser_guests)} 個服務','nw',
                             '#4e4257',lambda _:self.open_browser_tasks())
        y = h-14
        recent = next((r for r in self.activity_rows if r['provider']==STUDIO_PROVIDER and r['state']=='approved'),None)
        idle_row = ('最近人工批准',recent['title']) if recent else ('', self.glance.get())
        rows = self.events or [idle_row]
        for who,text in reversed(rows):
            caption = (who+'  ·  ' if who else '')+' '.join(text.split())
            height = self.canvas_chip(14,y,caption[:62]+('…' if len(caption)>62 else ''),'sw',
                '#514152' if not who else '#51435e',lambda _:self.history())
            y -= height+6
        self.after(34,self.tick)

    def open_browser_tasks(self):
        self.open_monitor('page:任務')

    def focus_chat(self):
        self.open_monitor('page:首頁')
        self.entry.focus_set()

    def canvas_chip(self,x,y,text,anchor,color,callback):
        c=self.canvas
        item=c.create_text(x,y,text=text,anchor=anchor,fill=TEXT,
                           font=('Microsoft JhengHei',10),width=max(140,int(c.winfo_width()*.47)))
        l,t,r,b=c.bbox(item)
        bg=self.rounded(c,l-7,t-4,r+7,b+4,9,color)
        c.tag_lower(bg,item)
        for target in (bg,item):c.tag_bind(target,'<Button-1>',callback)
        return b-t+8

    def send(self,offline=False, *, mobile_text=None, direct=False,project_task=False):
        if self.busy:return False
        # 手機交辦走同一個引擎，保留電腦輸入框中尚未送出的草稿。
        msg=mobile_text if mobile_text is not None else self.entry.get('1.0','end').strip()
        if not msg:return False
        folder=Path(self.cfg['folder']);team=[dict(m) for m in self.cfg['members']]
        self.generation+=1;self.bubbles.clear();provider=self.cfg['provider'];modelname=self.cfg['model']
        if not offline and provider==CHATGPT and self.cfg.get('agent_all_roles', True):
            # 本次用經理所選的 GPT 模型完成三個階段，成員平時的供應者設定仍可個別使用。
            for member in team:
                if member['role'] in ('撰寫','核對') and member['provider']!='NPC':
                    member.update(provider=CHATGPT, model=modelname)
        if direct:
            # 手機的單次提問不帶入桌面對話。兩個入口都只走模型問答。
            prior=list(self.quick_thread) if mobile_text is None else []
            if mobile_text is None:
                self.quick_visible=True
                self.quick_thread.append(dict(who='你',text=msg))
                self.layout_chat()
        else:
            prior=self.thread[-10:]
            self.quick_visible=False
            self.say('你',msg)
        if mobile_text is None:
            self.entry.delete('1.0','end')
        self.busy=True;self.active='阿澪'
        self.send_button.config(state='disabled',text='處理中')
        self.project_button.config(state='disabled')
        def work():
            try:
                if direct:
                    answer=answer_question(provider,modelname,msg,prior)
                    self.q.put(('quick','阿澪',answer))
                    return
                if offline:
                    decision={'intent':'task','reply':'開始本機摘錄與逐字核對。','goal':msg}
                elif project_task:
                    decision={'intent':'task','reply':'已交給專案的撰寫與核對角色。','goal':msg,'explicit_project':True}
                else:
                    decision=route(provider,modelname,msg,prior,team)
                self.q.put(('say','阿澪',decision['reply']))
                if decision['intent']=='note':
                    self.q.put(('say','筆記',msg))
                if decision['intent']=='task':
                    if offline:
                        for m in team:
                            if m['provider']!='NPC':m['provider']=EXTRACT
                    out,res=run(decision.get('goal') or msg,folder,team,lambda who,t:self.q.put(('event',who,t)),assignments=decision)
                    self.q.put(('actor_state',res['events'][-1]['who'],TASK_STATES[res['status']]))
                    status=res['status'] if res['status']=='受阻' else res['status']+' · 待人工審核'
                    self.q.put(('say','阿澪',status+' · '+(res.get('review') or res['events'][-1]['text'])+'\n紀錄：'+str(out.relative_to(ROOT))))
            except Exception as e:
                self.q.put(('actor_state','阿澪','error'))
                self.q.put(('quick' if direct else 'say','連線提示',str(e)))
            finally:self.q.put(('done','',''))
        threading.Thread(target=work,daemon=True).start()
        return True

    def receive_mobile(self):
        # HTTP 執行緒只排隊；在 Tk 主執行緒啟動交辦和畫面更新。
        server = self.monitor.device.server
        if server is None:
            return
        request = server.remote.take()
        if request is None:
            return
        if self.busy or self.grab_current():
            server.remote.finish(request,'rejected','電腦正在處理其他工作或設定，請稍後重送。')
            return
        self.remote_work = server.remote,request
        self.remote_message, self.remote_error = '已送到電腦。',False
        server.remote.finish(request,'submitted','已送到電腦，正在處理。')
        if not self.send(offline=request.action=='extract',mobile_text=request.text,direct=request.action=='question',project_task=request.action=='project'):
            server.remote.finish(request,'rejected','目前無法啟動工作。')
            self.remote_work = None

    def drain(self):
        while not self.q.empty():
            op,who,text=self.q.get()
            if op=='actor_state':
                if self.remote_work and text=='error':
                    self.remote_error = True
                deadline = time.monotonic()+8
                self.actor_states[who] = text,deadline
                if actor := self.motion.actors.get(who):
                    actor.next_idle = deadline
                continue
            if op=='agent_probe':who(text);continue
            if op=='social_end':self.chatting=False;continue
            if op in ('social','social_error'):
                if who==self.generation and not self.busy:
                    if op=='social':
                        names,lines = text
                        self.social_status.set('已取得兩位角色的 AI 回覆。')
                        if not self.motion.approach(*names,time.monotonic(),exchange=lines,generated=True):
                            for n,line in zip(names,lines):self.event(n,line)
                    else:
                        self.social_status.set(text)
                        self.event('角色 AI 對話',text)
                continue
            if op=='done':
                if not self.quick_visible and not (self.remote_work and self.remote_work[1].action=='question'):
                    self.source_rows=None
                self.busy=False;self.active='';self.send_button.config(state='normal',text='問 AI')
                self.project_button.config(state='normal')
                if self.remote_work:
                    remote,request = self.remote_work
                    remote.finish(request,'error' if self.remote_error else 'finished',self.remote_message)
                    self.remote_work = None
            elif op in ('say','quick'):
                if op=='say':
                    self.say(who,text)
                elif not self.remote_work:
                    self.quick_thread.append(dict(who=who,text=text))
                    self.layout_chat()
                if self.remote_work and who in ('阿澪','連線提示'):
                    # 回覆只給授權手機，排除顯示給電腦的檔案路徑。
                    self.remote_message = text if op=='quick' else text.split('\n紀錄：',1)[0][:1500]
                    self.remote_error = self.remote_error or who=='連線提示'
            else:self.active=who;self.event(who,text)
        self.receive_mobile()
        self.after(100,self.drain)
