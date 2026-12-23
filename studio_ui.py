"""工作室的對話、人物卡、衣櫃及功能面板。集中管理視窗外觀。"""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageSequence, ImageTk
from companion import CHARACTERS, STATUS_LABELS, sprite
from studio_motion import ACTIONS
from actor_art import actor_frame, artwork

BG = '#191823'
SURFACE = '#272432'
CARD = '#342d40'
TEXT = '#f7eff5'
MUTED = '#c8bacd'
ACCENT = '#f4cdaa'
FONT = 'Microsoft JhengHei'


def install_theme(root):
    """修改表單與選單配色可從這裡開始。"""
    root.option_add('*TCombobox*Listbox.background', SURFACE)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', '#66516c')
    style = ttk.Style(root)
    style.configure('Hub.TCombobox', padding=6, arrowsize=14, foreground=TEXT,
                    fieldbackground=CARD, background='#5d4b65', arrowcolor=ACCENT)
    style.map('Hub.TCombobox', fieldbackground=[('readonly',CARD)], foreground=[('readonly',TEXT)],
              selectbackground=[('readonly','#584662')], selectforeground=[('readonly',TEXT)])
    style.configure('Hub.TEntry', padding=7, foreground=TEXT, fieldbackground=CARD, insertcolor=TEXT)
    style.configure('Hub.Vertical.TScrollbar',background='#55465f',troughcolor=SURFACE,
                    bordercolor=SURFACE,arrowcolor=ACCENT)


def label(parent, text, *, size=10, fg=MUTED, bg=SURFACE, bold=False, **opts):
    return tk.Label(parent,text=text,bg=bg,fg=fg,font=(FONT,size,'bold' if bold else 'normal'),**opts)


def panel(app, title, subtitle, size):
    """共用系統視窗外框，內容沿用工作室的暮色主題。"""
    window = tk.Toplevel(app, bg=BG)
    window.title(title)
    window.geometry(size)
    window.transient(app)
    window.bind('<Escape>',lambda _:window.destroy())
    header = tk.Frame(window,bg=BG)
    header.pack(fill='x',padx=22,pady=(19,13))
    label(header,title,size=20,fg=TEXT,bg=BG,bold=True,anchor='w').pack(fill='x')
    label(header,subtitle,fg=ACCENT,bg=BG,anchor='w',wraplength=520,justify='left').pack(fill='x',pady=(4,0))
    return window


def text_panel(parent):
    """加上可選取的長文和捲軸，全部顏色在上方常數。"""
    card = tk.Frame(parent,bg=SURFACE)
    card.pack(fill='both',expand=True,padx=20,pady=(0,14))
    scroll = ttk.Scrollbar(card,style='Hub.Vertical.TScrollbar')
    scroll.pack(side='right',fill='y',padx=(2,7),pady=7)
    text = tk.Text(card,bg=SURFACE,fg=TEXT,relief='flat',wrap='word',padx=13,pady=10,width=34,height=10,
                   borderwidth=0,highlightthickness=0,font=(FONT,11),yscrollcommand=scroll.set)
    text.pack(side='left',fill='both',expand=True)
    scroll.configure(command=text.yview)
    text.tag_configure('assistant',foreground=ACCENT,font=(FONT,10,'bold'),spacing1=9,lmargin1=4)
    text.tag_configure('speaker',foreground='#e9ceee',font=(FONT,10,'bold'),spacing1=9,lmargin1=20)
    text.tag_configure('reply',foreground=TEXT,lmargin1=4,lmargin2=4,rmargin=15,spacing3=12)
    text.tag_configure('message',foreground=TEXT,background=CARD,lmargin1=20,lmargin2=20,rmargin=16,spacing3=10)
    return text


def transcript(app, project, messages, *, title='專案對話'):
    window = panel(app,title,f'{project}　·　{len(messages)} 則訊息','640x545')
    window.minsize(400,315)
    actions = tk.Frame(window,bg=BG)
    actions.pack(side='bottom',fill='x',padx=20,pady=(0,15))
    body = text_panel(window)
    if not messages:
        body.insert('end','目前沒有專案對話。可從工作室右欄開始交談。','reply')
    for item in messages:
        sender = item['who']=='你'
        body.insert('end',item['who']+'\n','speaker' if sender else 'assistant')
        body.insert('end',item['text']+'\n','message' if sender else 'reply')
    body.configure(state='disabled')
    body.see('end')
    def copy():
        app.clipboard_clear()
        app.clipboard_append(body.get('1.0','end-1c'))
        copied.configure(text='已複製')
    copied = ttk.Button(actions,text='複製完整對話',command=copy)
    copied.pack(side='left')
    ttk.Button(actions,text='關閉',command=window.destroy).pack(side='right')
    return window


def member_card(app, member, records, configure, show_character):
    source = '未配置模型' if member['provider']=='NPC' else f"{member['provider']}　·　{member['model']}"
    window = panel(app,member['name'],f"{member['role']}　/　{source}",'585x525')
    window.minsize(410,380)
    title = tk.Frame(window,bg=CARD)
    title.pack(fill='x',padx=20,pady=(0,10))
    code = member.get('character_id') or next((key for key,name in CHARACTERS.items()
                                               if name==member.get('appearance')),None)
    if code in CHARACTERS:
        image = actor_frame(code,'idle','right',0)
        picture = ImageTk.PhotoImage(image.resize((120,120),Image.Resampling.NEAREST),master=window)
        art = tk.Label(title,image=picture,bg=CARD)
        art.image = picture
        art.pack(side='left',padx=5,pady=4)
    bio = tk.Frame(title,bg=CARD)
    bio.pack(side='left',fill='both',expand=True,padx=13,pady=10)
    label(bio,'人物檔',bg=CARD,anchor='w').pack(fill='x')
    label(bio,CHARACTERS.get(code,member.get('appearance','機器人')),bg=CARD,fg=TEXT,size=16,bold=True,anchor='w').pack(fill='x')
    label(bio,f'{len(records)} 筆專案任務',fg=ACCENT,bg=CARD,anchor='w').pack(fill='x',pady=5)
    actions = tk.Frame(window,bg=BG)
    actions.pack(side='bottom',fill='x',padx=20,pady=(0,15))
    body = text_panel(window)
    if not records:
        body.insert('end','目前沒有這位成員的專案任務紀錄。','reply')
    for goal,status,items in records:
        body.insert('end',f'{status}  ·  {goal}\n','assistant')
        body.insert('end','\n'.join(items)+'\n','reply')
    body.configure(state='disabled')
    ttk.Button(actions,text='配置成員',command=lambda:(window.destroy(),configure())).pack(side='left')
    if code in CHARACTERS:
        ttk.Button(actions,text='查看人物素材',command=lambda:(window.destroy(),show_character(code))).pack(side='left',padx=7)
    ttk.Button(actions,text='關閉',command=window.destroy).pack(side='right')
    return window


def action_panel(app, anchor, title, options):
    """以工作室內建小面板代替 Windows 的白底下拉選單。"""
    old = getattr(app,'action_window',None)
    if old and old.winfo_exists():
        same = old.title()==title
        old.destroy()
        if same:
            return
    menu = tk.Toplevel(app,bg=SURFACE)
    app.action_window = menu
    menu.title(title)
    menu.transient(app)
    menu.resizable(False,False)
    menu.bind('<Escape>',lambda _:menu.destroy())
    label(menu,title,fg=ACCENT,size=13,bold=True,anchor='w').pack(fill='x',padx=12,pady=(10,5))
    for caption, description, action in options:
        row = tk.Frame(menu,bg=SURFACE)
        row.pack(fill='x',padx=11,pady=4)
        ttk.Button(row,text=caption,command=lambda fn=action:(menu.destroy(),fn())).pack(fill='x')
        if description:
            label(row,description,anchor='w').pack(fill='x',pady=(2,1))
    menu.update_idletasks()
    x = min(anchor.winfo_rootx(),menu.winfo_screenwidth()-menu.winfo_reqwidth()-24)
    y = min(anchor.winfo_rooty()+anchor.winfo_height()+7,menu.winfo_screenheight()-menu.winfo_reqheight()-50)
    menu.geometry(f'+{max(0,x)}+{max(0,y)}')


def preview_frames(root,code,pose):
    # 依角色原始待機、狀態與步行素材建立預覽影格。
    if pose == 'idle':
        with Image.open(root/sprite('idle',code,portrait=True)) as source:
            return decode(source)
    if pose in STATUS_LABELS:
        with Image.open(root/sprite(pose,code)) as source:
            return decode(source)
    if pose == 'back':
        return [(actor_frame(code,'idle','back-right',0),1000)]
    if pose == 'turn':
        directions = ('right','back-right','left','back-left')
        return [(actor_frame(code,'turn',face,n),duration)
                for face in directions
                for n,duration in ((3,55),(2,55),(1,55),(0,650),(1,55),(2,55),(3,55))]
    if pose in ('walk','walk-back'):
        direction = 'back-right' if pose=='walk-back' else 'right'
        # 預覽以原始動畫內的影格數為準，保留預設驗收頁的節奏。
        frames = artwork(code,'walk-back.webp' if pose=='walk-back' else 'walk.webp')
        return [(actor_frame(code,'walk',direction,n),145) for n in range(len(frames))]
    return [(actor_frame(code,pose,'right',n),130) for n in range(3)]

def decode(source):
    # WebP 在解碼當前影格後才提供該影格的持續時間。
    decoded = []
    for frame in ImageSequence.Iterator(source):
        rgba = frame.convert('RGBA')
        decoded.append((rgba,max(30,frame.info.get('duration',120))))
    return decoded


def character_collection(app,selected):
    """可單獨入場的人物檔。預覽、場景與右欄使用同一人物識別。"""
    window = panel(app,'人物圖鑑','選擇人物，預覽動作、加入團隊或顯示在右欄。','835x620')
    window.minsize(650,530)
    content = tk.Frame(window,bg=BG)
    content.pack(fill='both',expand=True,padx=20,pady=(0,16))
    content.columnconfigure(0,weight=2)
    content.columnconfigure(1,weight=3)
    content.rowconfigure(0,weight=1)
    sidebar = tk.Frame(content,bg=SURFACE)
    sidebar.grid(row=0,column=0,sticky='nsew',padx=(0,10))
    detail = tk.Frame(content,bg=SURFACE)
    detail.grid(row=0,column=1,sticky='nsew')
    tk.Label(sidebar,text='搜尋人物',bg=SURFACE,fg=ACCENT).pack(anchor='w',padx=10,pady=(10,2))
    query = tk.StringVar()
    search = ttk.Entry(sidebar,textvariable=query,style='Hub.TEntry')
    search.pack(fill='x',padx=10,pady=(0,7))
    listbox = tk.Listbox(sidebar,bg=CARD,fg=TEXT,selectbackground='#66516c',selectforeground=TEXT,
                         relief='flat',borderwidth=0,highlightthickness=0,exportselection=False,width=30)
    rail = ttk.Scrollbar(sidebar,orient='vertical',command=listbox.yview,style='Hub.Vertical.TScrollbar')
    listbox.configure(yscrollcommand=rail.set)
    rail.pack(side='right',fill='y',padx=(0,7),pady=(0,8))
    listbox.pack(fill='both',expand=True,padx=(10,0),pady=(0,8))

    title = label(detail,'',bg=SURFACE,fg=TEXT,bold=True,size=14,anchor='w')
    title.pack(fill='x',padx=12,pady=(12,2))
    note = label(detail,'',bg=SURFACE,anchor='w',wraplength=400,justify='left')
    note.pack(fill='x',padx=12,pady=(0,7))
    pose_choices = {'正面散步':'walk','背面散步':'walk-back','轉身':'turn','背後視角':'back','交流':'talk'}
    pose_choices.update({caption:key for key,caption in STATUS_LABELS.items()})
    pose = tk.StringVar(value='正面散步')
    picker = ttk.Combobox(detail,textvariable=pose,values=tuple(pose_choices),
                          state='readonly',style='Hub.TCombobox')
    picker.pack(fill='x',padx=12)
    stage = tk.Label(detail,bg='#3a2d43',height=20)
    stage.pack(fill='both',expand=True,padx=12,pady=8)
    actions = tk.Frame(detail,bg=SURFACE)
    actions.pack(fill='x',padx=12,pady=(0,10))
    visible = []
    code = selected
    pending = None
    pictures = []

    def stop():
        nonlocal pending
        if pending is not None:
            window.after_cancel(pending)
            pending = None

    def show(index):
        nonlocal pending
        photo,delay = pictures[index]
        stage.configure(image=photo,height=0)
        if len(pictures)>1:
            pending = window.after(delay,show,(index+1)%len(pictures))

    def refresh_details():
        member = next((item for item in app.cfg['members'] if item.get('character_id')==code),None)
        member_button.configure(text='配置團隊人物' if member else '加入團隊')
        if member:
            note.configure(text=f"已加入 · {member['name']}　{member['role']}　{member['provider']}")
        else:
            note.configure(text='含站姿、正背步態、交流和六種任務狀態')

    def redraw(*_):
        stop()
        if not code:
            return
        title.configure(text=CHARACTERS[code])
        refresh_details()
        sequence = preview_frames(Path(__file__).resolve().parent,code,pose_choices[pose.get()])
        pictures[:] = [(ImageTk.PhotoImage(image.resize((256,256),Image.Resampling.NEAREST),master=window),delay)
                       for image,delay in sequence]
        show(0)

    def select_item(*_):
        nonlocal code
        indexes = listbox.curselection()
        if indexes:
            code = visible[indexes[0]]
            redraw()

    def filter_list(*_):
        nonlocal code
        keyword = query.get().strip().casefold()
        visible[:] = [key for key,name in CHARACTERS.items()
                      if not keyword or keyword in name.casefold() or keyword in key.casefold()]
        listbox.delete(0,'end')
        for key in visible:
            listbox.insert('end',CHARACTERS[key])
        if not visible:
            stop()
            code = None
            stage.configure(image='')
            title.configure(text='沒有相符的人物')
            note.configure(text='')
            member_button.state(['disabled'])
            portrait_button.state(['disabled'])
            return
        index = visible.index(code) if code in visible else 0
        code = visible[index]
        listbox.selection_set(index)
        listbox.see(index)
        member_button.state(['!disabled'])
        portrait_button.state(['!disabled'])
        redraw()

    def use_portrait():
        note.configure(text='已顯示在右欄及跟隨電腦的手機畫面。' if app.use_profile_portrait(code) else '未能儲存人物設定。')

    member_button = ttk.Button(actions,text='加入團隊',command=lambda:app.add_profile(code))
    member_button.pack(side='left')
    portrait_button = ttk.Button(actions,text='顯示在右欄',command=use_portrait)
    portrait_button.pack(side='left',padx=5)
    query.trace_add('write',filter_list)
    picker.bind('<<ComboboxSelected>>',redraw)
    listbox.bind('<<ListboxSelect>>',select_item)
    window.bind('<FocusIn>',lambda e:refresh_details() if code and e.widget is window else None)
    window.bind('<Destroy>',lambda e:stop() if e.widget is window else None,add='+')
    filter_list()
    return window
