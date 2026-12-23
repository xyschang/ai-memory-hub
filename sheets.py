"""In-window sheets for settings and connection workflows."""
import tkinter as tk
import math


def rounded(canvas,x,y,right,bottom,r,fill):
    r=min(r,(right-x)/2,(bottom-y)/2)
    points=[]
    for cx,cy,start in ((right-r,y+r,-90),(right-r,bottom-r,0),(x+r,bottom-r,90),(x+r,y+r,180)):
        for deg in range(start,start+91,10):
            angle=math.radians(deg)
            points.extend([cx+r*math.cos(angle),cy+r*math.sin(angle)])
    return canvas.create_polygon(points,fill=fill,outline='')


class SheetButton(tk.Canvas):
    def __init__(self,parent,sheet,label,command,active):
        self.label,self.command,self.active,self.sheet=label,command,active,sheet
        self.font=sheet.app.ui_font(14,active)
        self.over=False
        self.pressed=False
        super().__init__(parent,width=self.font.measure(label)+24,height=42,
                         bg=sheet.c['panel'],highlightthickness=0,bd=0,takefocus=True,cursor='hand2')
        self.bind('<Configure>',self.paint)
        for ev in ('<Enter>','<FocusIn>'):self.bind(ev,lambda e:self.hover(True))
        for ev in ('<Leave>','<FocusOut>'):self.bind(ev,lambda e:self.hover(False))
        self.bind('<ButtonPress-1>',self.press)
        self.bind('<ButtonRelease-1>',self.release)
        self.bind('<Return>',lambda e:self.invoke());self.bind('<space>',lambda e:self.invoke())

    def hover(self,value):
        self.over=value;self.paint()

    def invoke(self):
        return self.command()

    def press(self, _):
        self.pressed=True
        self.focus_set()
        self.paint()

    def release(self, event):
        armed=self.pressed
        self.pressed=False
        self.paint()
        if armed and 0<=event.x<self.winfo_width() and 0<=event.y<self.winfo_height():
            self.invoke()

    def paint(self,event=None):
        w,h=self.winfo_width(),self.winfo_height()
        self.delete('all')
        c=self.sheet.c
        # 壓下時向內縮並變色，放開回到同一個點擊範圍。
        inset=2 if self.pressed else 0
        color='highlight' if self.pressed or self.active else 'hover' if self.over else 'task'
        rounded(self,inset,1+inset,w-inset,h-1-inset,14,c[color])
        self.create_text(w/2,h/2+inset/2,text=self.label,font=self.font,fill=c['accent' if self.active else 'text'])


class Sheet:
    def __init__(self, app, title, colors):
        if getattr(app,'sheet',None):
            app.sheet.close()
        self.app,self.c=app,colors
        self.previous_focus=app.focus_get()
        self.menu=None
        app.sheet=self
        self.shell=tk.Canvas(app,bg=colors['outer'],highlightthickness=0,bd=0)
        self.frame=tk.Frame(self.shell,bg=colors['panel'])
        self.shell.bind('<Configure>',lambda e:(self.shell.delete('shell'),self.shell.addtag_withtag('shell',
            rounded(self.shell,0,0,e.width,e.height,24,colors['panel']))))
        self.frame.place(x=10,y=6,relwidth=1,width=-20,relheight=1,height=-14)
        self.relheight=.82
        self.shell.place(relx=.025,rely=.987,relwidth=.95,relheight=self.relheight,anchor='sw')
        cap=tk.Canvas(self.frame,height=17,bg=colors['panel'],highlightthickness=0)
        cap.pack(fill='x')
        cap.bind('<Configure>',lambda e: (cap.delete('all'),cap.create_line(e.width/2-17,9,e.width/2+17,9,
                     fill=colors['muted'],width=4,capstyle='round')))
        head=self.row(self.frame)
        tk.Label(head,text=title,bg=colors['panel'],fg=colors['text'],
                 font=app.ui_font(23,True)).pack(side='left')
        self.button('完成',self.close,parent=head,side='right')
        self.menu=self.row(self.frame)
        self.status=tk.StringVar()
        self.note=tk.Label(self.frame,textvariable=self.status,bg=colors['panel'],fg=colors['accent'],
                           font=app.ui_font(13),anchor='w',justify='left')
        self.note.pack(side='bottom',fill='x',padx=14,pady=(0,6))
        wrap=tk.Frame(self.frame,bg=colors['panel']);wrap.pack(fill='both',expand=True,padx=(12,6),pady=(8,0))
        self.view=tk.Canvas(wrap,bg=colors['panel'],bd=0,highlightthickness=0)
        self.bar=tk.Canvas(wrap,width=10,bg=colors['panel'],highlightthickness=0)
        def indicate(first,last):
            height=self.bar.winfo_height()
            self.bar.delete('all')
            if float(last)-float(first)<.998:
                rounded(self.bar,3,float(first)*height,7,max(float(first)*height+5,float(last)*height),2,colors['border'])
        def scroll_to(e):
            self.view.yview_moveto(e.y/max(1,self.bar.winfo_height())-(self.view.yview()[1]-self.view.yview()[0])/2)
        self.bar.bind('<Button-1>',scroll_to);self.bar.bind('<B1-Motion>',scroll_to)
        self.bar.bind('<Configure>',lambda e:indicate(*self.view.yview()))
        self.view.configure(yscrollcommand=indicate);self.bar.pack(side='right',fill='y')
        self.view.pack(fill='both',expand=True)
        self.body=tk.Frame(self.view,bg=colors['panel'])
        self.item=self.view.create_window(0,0,window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda e:self.view.configure(scrollregion=self.view.bbox('all')))
        self.view.bind('<Configure>',self.resize)
        self.wraps=[]
        self.view.focus_set()
        self.view.bind('<Prior>',lambda e:self.view.yview_scroll(-1,'pages'))
        self.view.bind('<Next>',lambda e:self.view.yview_scroll(1,'pages'))
        self.scroll_bind(self.view)
        app.draw()

    def row(self,parent=None):
        parent=parent or self.body
        r=tk.Frame(parent,bg=self.c['panel'])
        r.pack(fill='x',padx=8,pady=4)
        return r

    def resize(self,event):
        self.view.itemconfigure(self.item,width=event.width)
        width=max(100,event.width-22)
        self.note.configure(wraplength=width)
        for widget in self.wraps:
            if widget.winfo_exists():widget.configure(wraplength=width)

    def scroll_bind(self,w):
        def wheel(e):
            dy=1 if getattr(e,'num',0)==5 or getattr(e,'delta',0)<0 else -1
            self.view.yview_scroll(dy*3,'units')
            return 'break'
        for event in ('<MouseWheel>','<Button-4>','<Button-5>'):
            w.bind(event,wheel)

    def text(self,value,heading=False,accent=False):
        w=tk.Label(self.body,text=value,bg=self.c['panel'],
                   fg=self.c['accent' if accent else 'text' if heading else 'muted'],
                   font=self.app.ui_font(16 if heading else 14,heading),justify='left',anchor='w',
                   wraplength=max(210,self.view.winfo_width()-22))
        w.pack(fill='x',padx=8,pady=(12 if heading else 4,3))
        self.wraps.append(w);self.scroll_bind(w)
        return w

    def button(self,label,command,active=False,parent=None,side=None):
        w=SheetButton(parent or self.body,self,label,command,active)
        if side:
            w.pack(side=side,padx=2,expand=parent is self.menu,fill='x' if parent is self.menu else 'none')
        else:
            w.pack(fill='x',padx=8,pady=3)
        self.scroll_bind(w)
        return w

    def entry(self,value=''):
        w=tk.Entry(self.body,bg=self.c['task'],fg=self.c['text'],insertbackground=self.c['text'],
                   relief='flat',font=self.app.ui_font(16))
        w.insert(0,value);w.pack(fill='x',padx=8,pady=5,ipady=8);return w

    def clear(self):
        for w in self.body.winfo_children()+self.menu.winfo_children():w.destroy()
        self.wraps.clear();self.status.set('');self.view.yview_moveto(0)

    def close(self):
        self.app.sheet=None
        self.shell.destroy()
        self.status=None
        if self.previous_focus and self.previous_focus.winfo_exists():self.previous_focus.focus_set()
        self.app.draw()
