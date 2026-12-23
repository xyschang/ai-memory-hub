"""Character controls inside the existing desktop sheets."""
import json
import tkinter as tk
from tkinter import ttk
from companion import SCENES,label,selected_key
from character_library import BASE_CHARACTERS
from sheets import Sheet

def character_menu(app):
    menu=tk.Menu(app,tearoff=False,bg=app.palette['panel'],fg=app.palette['text'],activebackground=app.palette['highlight'],activeforeground=app.palette['text'])
    def choose(key):
        app.settings['companion_id']=key
        app.save_settings();app.release_sources();app.draw()
    if callable(getattr(app.master,'open_characters',None)):
        menu.add_command(label='開啟人物圖鑑…',command=app.master.open_characters)
        menu.add_separator()
    for key in BASE_CHARACTERS:
        menu.add_command(label=label(app.settings,key),command=lambda k=key:choose(k))
    x,y=app.pos(208,300)
    try:menu.tk_popup(round(app.canvas.winfo_rootx()+x),round(app.canvas.winfo_rooty()+y))
    finally:menu.grab_release()

def gallery_tools(app):
    panel=Sheet(app,'圖庫工具',app.palette)
    panel.text('人物名稱',True)
    key=selected_key(app.settings)
    name=panel.entry(label(app.settings,key))
    def rename():
        value=name.get().strip()
        if not value or len(value)>24:panel.status.set('請輸入 1 至 24 個字。');return
        app.settings['character_names'][key]=value
        app.save_settings();panel.status.set('名稱已套用至首頁選單。');app.draw()
    panel.button('儲存人物名稱',rename)
    def reset_size():
        app.reset_zoom()
        panel.status.set('人物大小已還原為 100%。')
    panel.button('還原 100% 人物大小',reset_size)
    def reset_position():
        app.settings['speech_positions'].pop(key,None)
        app.save_settings();app.draw();panel.status.set('已恢復對話框的位置。')
    panel.button('還原對話框位置',reset_position)
    panel.text('人物背景',True)
    def change(scene):
        app.settings.update(scene_id=scene,character_bg_image='',character_bg_media_type='image')
        app.save_settings();app.draw();panel.status.set('已套用'+SCENES[scene])
    for code,title in SCENES.items():panel.button(title,lambda c=code:change(c))
    expanded=False
    panel.text('AI 作圖提示詞',True)
    data=json.loads((Path(__file__).parent/'mobile'/'prompts.json').read_text(encoding='utf-8'))
    medium=tk.StringVar(value='2D');style=tk.StringVar(value='像素')
    def toggle():
        nonlocal expanded
        expanded=not expanded
        for child in container.winfo_children():child.destroy()
        if not expanded:return
        def prompt():
            return '角色：'+(name.get().strip() or '我的角色')+'。'+data['medium'][medium.get()]+data['style'][style.get()]+data['layout']
        preview=tk.StringVar(value=prompt())
        for text,var,options in [('呈現方式',medium,data['medium']),('畫風',style,data['style'])]:
            tk.Label(container,text=text,bg=app.palette['panel'],fg=app.palette['text']).pack(anchor='w')
            control=ttk.Combobox(container,textvariable=var,values=tuple(options),state='readonly',
                                 style='Hub.TCombobox',height=4)
            control.bind('<<ComboboxSelected>>',lambda _:preview.set(prompt()))
            control.pack(fill='x')
            panel.scroll_bind(control)
        def copy():
            preview.set(prompt())
            app.clipboard_clear();app.clipboard_append(preview.get());panel.status.set('已複製完整提示詞。')
        panel.button('複製完整提示詞',copy,True,parent=container)
        body=tk.Label(container,textvariable=preview,bg=app.palette['panel'],fg=app.palette['text'],
                      justify='left',anchor='w',wraplength=240)
        body.pack(fill='x',pady=8)
        body.bind('<Configure>',lambda e:body.configure(wraplength=max(80,e.width-8)))
        name.bind('<KeyRelease>',lambda e:preview.set(prompt()))
        panel.scroll_bind(body)
        def reveal():
            panel.view.update_idletasks()
            panel.view.yview_moveto(container.winfo_y()/max(1,panel.body.winfo_height()))
        container.after_idle(reveal)
    panel.button('展開／收合提示詞選項',toggle)
    container=panel.row()
