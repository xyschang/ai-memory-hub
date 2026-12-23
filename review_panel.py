"""桌面審核可檢視逐版草稿、引文與裁定。"""
import getpass
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from functools import partial

import human_review as review
import journal


def open_review(app,task_id=None):
    window=tk.Toplevel(app)
    window.title('人工審核')
    window.geometry('890x680')
    folder=app.cfg['folder']
    split=tk.PanedWindow(window,orient='horizontal',showhandle=True)
    split.pack(fill='both',expand=True,padx=12,pady=10)
    listing=tk.Listbox(split,width=38,exportselection=False)
    split.add(listing, minsize=180)
    pane=ttk.Frame(split)
    split.add(pane,minsize=410)
    heading=ttk.Label(pane,wraplength=490)
    heading.pack(fill='x')
    artifact=ScrolledText(pane,wrap='word',height=19)
    artifact.pack(fill='both',expand=True,pady=(7,3))
    ttk.Label(pane,text='審核或修訂理由').pack(anchor='w')
    reason=ttk.Entry(pane)
    reason.pack(fill='x',pady=(3,5))
    draft=ScrolledText(pane,wrap='word',height=8)
    commands=ttk.Frame(pane)
    commands.pack(fill='x')
    # 取件與重新載入另列，避免較窄的審核視窗截斷按鈕。
    files=ttk.Frame(pane)
    files.pack(fill='x',pady=(6,0))
    notice=ttk.Label(pane,wraplength=500)
    notice.pack(fill='x',pady=6)
    rows=[]
    item=None

    def select(_=None):
        nonlocal item
        indices=listing.curselection()
        item=None
        if indices:
            try:
                item=review.detail(rows[indices[0]]['task_id'],folder)
            except journal.MemoryUnavailable as exc:
                notice.configure(text=str(exc))
        artifact.configure(state='normal')
        artifact.delete('1.0','end')
        draft.pack_forget()
        for control in controls.values():
            control.state(['disabled'])
        if item:
            heading.configure(text=f"{item['title']}　v{item['version']}　{item['state']}")
            artifact.insert('end',f"任務 ID：{item['task_id']}\n\n")
            from task_followup import latest_changes
            changes=latest_changes(item)
            if changes:
                artifact.insert('end','【本次修改】\n'+changes+'\n\n')
            if item['state']==review.DECISIONS['approve']:
                controls['export'].state(['!disabled'])
            artifact.insert('end',item['draft']+'\n\n【來源引文】\n')
            for src in item['sources']:
                artifact.insert('end',f"[{src['id']}] {src['file']} 第 {src['line']} 行\n{src['text']}\n")
            artifact.insert('end','\n【審核歷史】\n')
            for event in item['history']:
                artifact.insert('end',f"v{event['version']}｜{event['stamp']} UTC｜{event['actor']}｜{event['state_before']} → {event['state_after']}\n{event['reason']}\n")
                if event['draft_before']!=event['draft_after']:
                    artifact.insert('end',f"前版草稿\n{event['draft_before']}\n後版草稿\n{event['draft_after']}\n")
            if item['state']==review.PENDING:
                for key in review.DECISIONS:
                    controls[key].state(['!disabled'])
            if item['state']==review.DECISIONS['return']:
                draft.delete('1.0','end')
                draft.insert('end',item['draft'])
                draft.pack(fill='x',before=commands)
                controls['revision'].state(['!disabled'])
                controls['ai'].state(['!disabled'])
        else:
            heading.configure(text='目前專案沒有可顯示的人工審核項目。')
        artifact.configure(state='disabled')

    def refresh():
        active=item['task_id'] if item else task_id
        listing.delete(0,'end')
        rows.clear()
        try:
            review.reconcile(folder)
            rows.extend(review.listing(folder))
        except journal.MemoryUnavailable as exc:
            notice.configure(text=str(exc))
        for i,row in enumerate(rows):
            listing.insert('end',f"{row['state']} · {row['title']}")
            if row['task_id']==active or (active is None and i==0):
                listing.selection_set(i)
        select()

    def decision(action):
        if not item:
            return
        try:
            review.apply(item['task_id'],item['version'],action,reason.get(),getpass.getuser(),
                         folder=folder,draft=draft.get('1.0','end-1c') if action=='revision' else None)
        except (ValueError,journal.MemoryUnavailable) as exc:
            notice.configure(text=str(exc))
            return
        reason.delete(0,'end')
        notice.configure(text='已保存人工審核紀錄。')
        refresh()

    def export():
        if not item:
            return
        try:
            path=review.export_approved(item['task_id'],item['version'],folder)
        except OSError as exc:
            notice.configure(text=f"v{item['version']} 交付檔尚未備妥。排除寫入問題後，按取件重試。{exc}")
        except (review.ReviewConflict,journal.MemoryUnavailable) as exc:
            notice.configure(text=str(exc))
        else:
            notice.configure(text=f'已取得批准文件：{path}')

    controls={}
    for key,text in (('approve','批准'),('reject','拒絕'),('return','退回修訂'),('revision','提交修訂版本')):
        controls[key]=ttk.Button(commands,text=text,command=partial(decision,key))
        controls[key].pack(side='left',padx=(0,5))
    controls['export']=ttk.Button(files,text='取得已批准文件',command=export)
    controls['export'].pack(side='left',padx=(0,5))
    def ai_revision():
        if not item:
            return
        from task_followup import revise
        selected,version=item['task_id'],item['version']
        manager=(app.cfg['provider'],app.cfg['model'])
        def work(emit):
            state=revise(selected,version,folder,manager,emit)
            return f"v{state['version']} 已送審，可查看本次修改。"
        def finished(message):
            if window.winfo_exists():
                refresh()
                notice.configure(text=message)
        if app.start_followup(work,finished):
            notice.configure(text='撰寫與核對角色正在處理本次退回理由…')
    controls['ai']=ttk.Button(files,text='交給角色修訂',command=ai_revision)
    controls['ai'].pack(side='left')
    ttk.Button(files,text='重新載入',command=refresh).pack(side='right')
    listing.bind('<<ListboxSelect>>',select)
    refresh()
    return window
