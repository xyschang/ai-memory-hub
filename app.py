"""桌面啟動入口，同一資料夾可安全重新啟動。"""
import tkinter as tk
from tkinter import messagebox
from studio import ROOT, Studio
from workspace_lock import WorkspaceBusy, desktop_lock

if __name__ == '__main__':
    try:
        with desktop_lock(ROOT/'work'/'desktop.lock'):
            Studio().mainloop()
    except (WorkspaceBusy,OSError) as exc:
        window=tk.Tk()
        window.withdraw()
        messagebox.showwarning('無法開啟工作室',
            '此資料夾已有工作室在執行，請先關閉原視窗。' if isinstance(exc,WorkspaceBusy)
            else '請將工作室解壓縮到可寫入的資料夾。',parent=window)
        window.destroy()
