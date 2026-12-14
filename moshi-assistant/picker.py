import queue
import datetime as dt
import sqlite3
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
from feeds import CATEGORIES, source, fetch, propose, apply_batch
from library import BANKS, LABELS, query, preview, position


class Picker:
    def __init__(self, editor, label, button, colors):
        self.editor=editor
        self.bank=bank=editor.bank
        self.stamp=editor.current['stamp']
        self.rows=[]
        self.checked=set()
        self.win=w=tk.Toplevel(editor.root)
        w.transient(editor.root)
        w.title('获取新内容   /   '+LABELS[bank])
        w.resizable(False,False)
        w.grab_set()
        ink,muted,green,paper,white=colors
        w.config(bg=white,padx=22,pady=18)
        label(w,'获取新内容   ·   '+LABELS[bank],21,ink,True).pack(anchor='w')
        toolbar=tk.Frame(w,bg=white)
        toolbar.pack(fill='x',pady=(16,10))
        self.category=ttk.Combobox(toolbar,state='readonly',values=CATEGORIES[bank],width=17)
        self.category.current(0)
        self.category.pack(side='left',ipady=4)
        self.category.bind('<<ComboboxSelected>>',self.clear)
        label(toolbar,'   最多获取（条） ',13,muted).pack(side='left')
        self.limit=ttk.Combobox(toolbar,state='readonly',values=(1,10,30,50,100,500),width=5)
        self.limit.current(1)
        self.limit.pack(side='left',ipady=4)
        self.limit.bind('<<ComboboxSelected>>',self.clear)
        self.include=tk.BooleanVar()
        self.overwrite=tk.Checkbutton(toolbar,text='允许覆盖已修改的条目',variable=self.include,
                                     command=self.clear,bg=white,activebackground=white)
        self.overwrite.pack(side='left',padx=10)
        self.online=button(toolbar,'联网刷新',lambda:self.start(True),paper,green)
        self.online.pack(side='right')
        self.generate=button(toolbar,'获取内容',self.start)
        self.generate.pack(side='right',padx=8)
        self.source=label(w,'',13,muted)
        self.source.pack(fill='x')
        main=tk.Frame(w,bg=white)
        main.pack(pady=15)
        left=tk.Frame(main,bg=white,width=460,height=426)
        left.pack(side='left',padx=(0,18))
        left.pack_propagate(False)
        self.tree=ttk.Treeview(left,columns=('check','pos','text'),show='headings',selectmode='browse')
        for name,title,width in [('check','选用',54),('pos','月日' if bank=='history' else '序号',56),('text','可选内容',328)]:
            self.tree.column(name,width=width,anchor='w' if name=='text' else 'center')
            self.tree.heading(name,text=title,anchor='w' if name=='text' else 'center')
        scroll=ttk.Scrollbar(left,command=self.tree.yview)
        scroll.pack(side='right',fill='y')
        self.tree.config(yscrollcommand=scroll.set)
        self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.show)
        self.tree.bind('<Button-1>',self.click)
        self.tree.bind('<space>',self.toggle)
        right=tk.Frame(main,bg=paper,width=400,height=426)
        right.pack(side='right')
        right.pack_propagate(False)
        self.screen=tk.Label(right,bg=paper,fg=muted,text='选择左侧条目，预览更新后的显示效果')
        self.screen.place(x=0,y=0,width=400,height=300)
        self.old=label(right,'',14,ink)
        self.old.config(wraplength=370,justify='left')
        self.old.place(x=14,y=302,width=372,height=58)
        self.new=label(right,'',14,green,True)
        self.new.config(wraplength=370,justify='left')
        self.new.place(x=14,y=362,width=372,height=62)
        self.status=label(w,'',13,muted)
        self.status.pack(fill='x')
        bottom=tk.Frame(w,bg=white)
        bottom.pack(fill='x',pady=(14,0))
        button(bottom,'全选',lambda:self.all(True),paper,green).pack(side='left')
        button(bottom,'取消全选',lambda:self.all(False),white,muted).pack(side='left')
        self.accept=button(bottom,'',self.apply)
        self.accept.config(disabledforeground='#c7e7dc')
        self.accept.pack(side='right')
        button(bottom,'取消',w.destroy,white,muted).pack(side='right',padx=10)
        self.clear()
        w.update_idletasks()
        w.geometry(f'+{max(0,editor.root.winfo_rootx()+65)}+{max(0,editor.root.winfo_rooty())}')
        w.bind('<Escape>',lambda _:w.destroy())

    def clear(self,event=None):
        self.tree.delete(*self.tree.get_children())
        self.checked.clear()
        self.rows=[]
        self.count()
        self.old.config(text='')
        self.new.config(text='')
        self.screen.config(image='')
        self.source.config(text='来源：'+source(self.bank,self.category.get(),self.stamp)[0]+'    /    预览时间按轮播顺序计算')
        scope = '历史事件仅替换同月同日的条目。' if self.stamp else f'从第 {self.editor.current["pos"]+1} 条开始，按栏目顺序匹配。'
        self.status.config(text=scope+'默认使用已下载的数据。如需重新下载，请选择“联网刷新”。')

    def start(self,force=False):
        self.clear()
        category=self.category.get()
        entries=query(self.editor.db,self.bank)
        pos=self.editor.current['pos']
        entries=entries[pos:]+entries[:pos]
        known={r[0] for r in self.editor.db.execute('SELECT identity FROM seen WHERE bank=?',(self.bank,))}
        args=(self.bank,category,self.stamp,force)
        limit,include=int(self.limit.get()),self.include.get()
        self.status.config(text='正在获取内容，并检查重复条目、字体支持和排版…')
        self.busy(True)
        result=queue.Queue()
        def worker():
            try:
                candidates,mode,origin=fetch(*args)
                rows,stats=propose(entries,known,candidates,limit,include)
                result.put((rows,stats,mode,origin))
            except Exception as error:
                result.put(str(error))
        threading.Thread(target=worker,daemon=True).start()
        self.win.after(80,self.poll,result)

    def busy(self,active):
        for widget in (self.category,self.limit):
            widget.config(state='disabled' if active else 'readonly')
        for widget in (self.generate,self.online,self.overwrite):
            widget.config(state='disabled' if active else 'normal')

    def poll(self,result):
        if result.empty():
            self.win.after(80,self.poll,result)
            return
        self.busy(False)
        data=result.get()
        if isinstance(data,str):
            self.status.config(text='获取失败：'+data[:74])
            return
        self.rows,stats,mode,self.origin=data
        self.source.config(text=self.source['text']+'    /    '+mode)
        for i,(entry,text,lines) in enumerate(self.rows):
            key=entry['stamp'] or f"{entry['pos']+1:03}"
            if entry['original']!=entry['body']:key+=' *'
            self.tree.insert('','end',iid=str(i),values=('□',key,text))
        self.status.config(text=f'可选 {len(self.rows)} 条   ·   已排除：重复 {stats["重复"]}、缺字 {stats["缺字"]}、格式不符或超长 {stats["格式或超长"]}   ·   请核对内容后勾选')
        if self.rows:self.tree.selection_set('0')

    def show(self,event=None):
        sel=self.tree.selection()
        if not sel:return
        entry,text,lines=self.rows[int(sel[0])]
        when=self.editor.when
        if entry['stamp']:
            date=entry['stamp']
            try:
                when=when.replace(month=int(date[:2]),day=int(date[2:]))
            except ValueError:
                when=when.replace(year=2024,month=2,day=29)
        else:
            steps=(entry['pos']-position(self.bank,when)) % BANKS[self.bank][-1]
            when+=dt.timedelta(hours=steps) if self.bank=='facts' else dt.timedelta(days=steps)
        _,pixels=preview(self.bank,text,when)
        self.photo=ImageTk.PhotoImage(Image.frombytes('1',(400,300),pixels))
        self.screen.config(image=self.photo)
        self.old.config(text='原内容   '+entry['body'])
        self.new.config(text='新内容   '+text)

    def click(self,event):
        row=self.tree.identify_row(event.y)
        if row and self.tree.identify_column(event.x)=='#1':
            self.tree.selection_set(row)
            self.toggle()

    def toggle(self,event=None):
        for row in self.tree.selection():
            self.checked.symmetric_difference_update([int(row)])
            self.tree.set(row,'check','☑' if int(row) in self.checked else '□')
        self.count()
        return 'break'

    def all(self,active):
        self.checked=set(range(len(self.rows))) if active else set()
        for row in self.tree.get_children():
            self.tree.set(row,'check','☑' if active else '□')
        self.count()

    def count(self):
        self.accept.config(text=f'替换所选内容（{len(self.checked)} 条）',state='normal' if self.checked else 'disabled')

    def apply(self):
        selected=[self.rows[i] for i in sorted(self.checked)]
        changed=sum(r['original']!=r['body'] for r,_,_ in selected)
        if not selected or not messagebox.askyesno('确认替换',
            f'将替换电脑上的 {len(selected)} 条内容，其中 {changed} 条已修改。设备内容不会改变。\n是否继续？',parent=self.win,default='no'):return
        try:
            apply_batch(self.editor.db,selected,self.origin)
        except (ValueError,sqlite3.Error) as error:
            messagebox.showerror('未能保存本次修改',str(error),parent=self.win)
            return
        self.win.destroy()
        self.editor.changed.set(True)
        self.editor.search.set('')
        self.editor.focus(selected[0][0]['pos'])
        self.editor.note.config(text=f'已在电脑上替换 {len(selected)} 条。设备内容尚未更新。')
