import datetime as dt
import os
from library import ROOT
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk, filedialog
from pathlib import Path
import content_pack
from PIL import Image, ImageTk
from picker import Picker
from device import Device
from library import LABELS, BJ, BANKS, position, preview, open_db, query, save

INK, MUTED, GREEN, PAPER, DARK = '#192f2c','#536d67','#0c6857','#f4f6f3','#143b35'
WHITE = '#ffffff'


def font(size=14, bold=False):
    return ('Microsoft YaHei UI', -size, 'bold' if bold else 'normal')


def label(parent, text, size=14, color=INK, bold=False):
    return tk.Label(parent,text=text,font=font(size,bold),bg=parent['bg'],fg=color,anchor='w')


def button(parent,text,command,bg=GREEN,fg=WHITE):
    return tk.Button(parent,text=text,command=command,font=font(14,True),fg=fg,bg=bg,
                     activebackground='#c7e7dc',activeforeground=INK,relief='flat',
                     borderwidth=0,padx=12,pady=7,cursor='hand2')


class Editor:
    def __init__(self, root, db):
        self.root,self.db = root,db
        self.bank,self.current = 'words',None
        self.when = dt.datetime.now(BJ).replace(minute=0,second=0,microsecond=0)
        root.title('墨时助手   /   本地内容库')
        root.geometry('1110x728')
        root.minsize(1000,690)
        root.configure(bg=PAPER)
        root.protocol('WM_DELETE_WINDOW',self.close)
        nav = tk.Frame(root,bg=DARK,width=184)
        nav.pack(side='left',fill='y')
        nav.pack_propagate(False)
        label(nav,'墨时助手',24,WHITE,True).pack(anchor='w',padx=20,pady=(26,2))
        label(nav,'轮播内容管理',13,'#b3d6cb').pack(anchor='w',padx=20)
        label(nav,'内容分类',13,'#a5d0c1').pack(anchor='w',padx=20,pady=(28,10))
        self.tabs={}
        for b,name in LABELS.items():
            tab=button(nav,f'{name}    {BANKS[b][-1]}',lambda b=b:self.switch(b),DARK)
            tab.config(anchor='w',pady=12)
            tab.pack(fill='x',padx=10,pady=2)
            self.tabs[b]=tab
        button(nav,'获取新内容',self.pick,'#c7e7dc',DARK).pack(fill='x',padx=14,pady=(24,10))
        button(nav,'导出内容包',self.export,'#286456').pack(fill='x',padx=14)
        button(nav,'更新设备',self.device,'#286456').pack(fill='x',padx=14,pady=10)
        button(nav,'打开数据文件夹',lambda:os.startfile(ROOT),DARK,'#c6dfd6').pack(side='bottom',anchor='w',padx=8,pady=(0,14))
        self.summary=label(nav,'',14,WHITE,True)
        self.summary.pack(side='bottom',anchor='w',padx=20,pady=5)
        self.usage=label(nav,'',13,'#b3d6cb')
        self.usage.pack(side='bottom',anchor='w',padx=20,pady=3)

        right=tk.Frame(root,bg=PAPER)
        right.pack(side='right',fill='y',padx=22,pady=22)
        top=tk.Frame(right,bg=PAPER)
        top.pack(fill='x',pady=(0,13))
        label(top,'屏幕预览',19,INK,True).pack(side='left')
        label(top,'400 × 300  ·  传感器读数为示例',13,MUTED).pack(side='right')
        self.screen=tk.Label(right,bg=WHITE,bd=0,width=400,height=300)
        self.screen.pack()
        self.blank=ImageTk.PhotoImage(Image.new('1',(400,300),1))
        self.screen.config(image=self.blank)
        self.info=label(right,'',13,MUTED)
        self.info.pack(fill='x',pady=(8,16))
        self.heading=label(right,'',17,INK,True)
        self.heading.pack(fill='x',pady=(0,8))
        self.edit=tk.Text(right,width=1,height=4,wrap='char',font=font(16),padx=12,pady=9,
                          relief='flat',undo=True,spacing2=3,highlightthickness=1,
                          highlightbackground='#ccd8d3',highlightcolor=GREEN)
        self.edit.pack(fill='x')
        self.edit.bind('<<Modified>>',self.modified)
        self.note=label(right,'',13,GREEN)
        self.note.pack(fill='x',pady=8)
        actions=tk.Frame(right,bg=PAPER)
        actions.pack(fill='x')
        self.commit=button(actions,'保存到电脑',self.commit_edit)
        self.commit.config(disabledforeground='#c7e7dc')
        self.commit.pack(side='right')
        self.reset=button(actions,'恢复原文',self.restore,'#dfe9e4',INK)
        self.reset.pack(side='left')
        self.cancel=button(actions,'取消编辑',lambda:self.load(self.current),PAPER,MUTED)
        self.cancel.pack(side='left')
        root.bind('<Control-s>',lambda e:self.commit_edit())

        mid=tk.Frame(root,bg=WHITE,padx=20,pady=22)
        mid.pack(fill='both',expand=True)
        self.title=label(mid,'',22,INK,True)
        self.title.pack(fill='x')
        row=tk.Frame(mid,bg=WHITE)
        row.pack(fill='x',pady=(14,9))
        label(row,'北京时间',13,MUTED).pack(side='left')
        self.date=tk.StringVar(value=self.when.strftime('%Y-%m-%d %H:00'))
        date=tk.Entry(row,textvariable=self.date,font=font(14),width=18,relief='solid',bd=1,justify='center')
        date.pack(side='left',padx=8,ipady=5)
        date.bind('<Return>',lambda e:self.jump())
        button(row,'查看对应内容',self.jump,'#e2f1ea',GREEN).pack(side='left')
        self.search=tk.StringVar()
        bar=tk.Frame(mid,bg=PAPER)
        bar.pack(fill='x',pady=(6,0))
        label(bar,'  搜索  ',14,MUTED).pack(side='left')
        search=tk.Entry(bar,textvariable=self.search,font=font(15),bg=PAPER,relief='flat',width=10)
        search.pack(side='left',expand=True,fill='x',ipady=9)
        button(bar,'清空',lambda:self.search.set(''),PAPER,GREEN).pack(side='right')
        root.bind('<Control-f>',lambda e:search.focus_set())
        self.search.trace_add('write',lambda *_:self.refresh())
        opts=tk.Frame(mid,bg=WHITE)
        opts.pack(fill='x',pady=7)
        self.count=label(opts,'',13,MUTED)
        self.count.pack(side='left')
        self.changed=tk.BooleanVar()
        tk.Checkbutton(opts,text='仅显示已修改条目',variable=self.changed,command=self.refresh,
                       bg=WHITE,fg=INK,font=font(13),activebackground=WHITE).pack(side='right')
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('Treeview',font=font(14),rowheight=39,borderwidth=0,foreground=INK)
        style.configure('Treeview.Heading',font=font(13,True),background=PAPER,foreground=MUTED,relief='flat')
        style.map('Treeview',background=[('selected','#d6eee5')],foreground=[('selected',GREEN)])
        self.tree=ttk.Treeview(mid,columns=('idx','content'),show='headings',selectmode='browse')
        self.tree.column('idx',width=65,stretch=False,anchor='center')
        self.tree.column('content',width=180)
        self.tree.heading('content',text='正文',anchor='w')
        self.tree.tag_configure('edited',foreground=GREEN,font=font(14,True))
        scroll=ttk.Scrollbar(mid,command=self.tree.yview)
        scroll.pack(side='right',fill='y')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.select)
        self.switch('words')

    def device(self):
        if self.dirty():
            messagebox.showinfo('尚未保存','请先保存或取消当前编辑。')
            return
        self.panel=Device(self,label,button,(INK,MUTED,GREEN,PAPER,WHITE))
        return self.panel

    def export(self):
        if self.dirty():
            messagebox.showinfo('尚未保存','请先保存或取消当前编辑。')
            return
        try:
            blob=content_pack.build(self.db)
            code=content_pack.identifier(blob)
            dest=filedialog.asksaveasfilename(title='导出全部四个栏目的内容',
                initialfile=f'Moshi-{code}.mshi',defaultextension='.mshi',
                filetypes=[('墨时内容包','*.mshi')])
            if not dest:return
            path=Path(dest)
            if path.suffix.lower()!='.mshi':
                raise ValueError('请选择 .mshi 文件名')
            with path.open('xb') as out:
                out.write(blob)
            if path.read_bytes()!=blob:
                raise ValueError('导出后回读不一致，请勿使用此文件')
            messagebox.showinfo('导出成功',f'{path.name}\n{len(blob):,} 字节，已校验。\n请通过“更新设备”将内容包写入墨水屏。')
        except FileExistsError:
            messagebox.showerror('文件已存在','为保留已有内容包，请使用其他文件名。')
        except (ValueError,OSError,sqlite3.Error) as error:
            messagebox.showerror('无法导出',str(error))

    def pick(self):
        if self.dirty():
            messagebox.showinfo('尚未保存','请先保存或取消编辑，再获取新内容。')
            return
        return Picker(self,label,button,(INK,MUTED,GREEN,PAPER,WHITE))

    def text(self):
        return self.edit.get('1.0','end-1c')

    def dirty(self):
        return self.current is not None and self.text()!=self.current['body']

    def leave(self):
        return not self.dirty() or messagebox.askyesno('尚未保存','当前修改尚未保存。确定要放弃修改吗？',default='no')

    def close(self):
        if getattr(self,'panel',None) and self.panel.running:return
        if self.leave():
            self.db.close()
            self.root.destroy()

    def switch(self,b):
        if not self.leave():return
        self.bank=b
        self.title.config(text=LABELS[b])
        self.tree.heading('idx',text='日期' if b=='history' else '序号')
        for key,tab in self.tabs.items():
            tab.config(bg='#286456' if key==b else DARK)
        self.locate()

    def jump(self):
        try:
            value=self.date.get().strip()
            when=dt.datetime.strptime(value,'%Y-%m-%d %H:%M' if ':' in value else '%Y-%m-%d %H').replace(minute=0)
            if not 2024<=when.year<=2040:raise ValueError
        except ValueError:
            messagebox.showerror('日期格式','请输入 2024 至 2040 年间的日期和时间，例如 2026-12-14 08:00。')
            return
        if self.leave():
            self.when=when
            self.date.set(when.strftime('%Y-%m-%d %H:00'))
            self.locate()

    def locate(self):
        self.changed.set(False)
        self.search.set('')
        self.focus(position(self.bank,self.when))

    def refresh(self):
        rows=query(self.db,self.bank,self.search.get(),self.changed.get())
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            changed=r['body']!=r['original']
            key=r['stamp'][:2]+'/'+r['stamp'][2:] if r['stamp'] else f"{r['pos']+1:03}"
            self.tree.insert('','end',iid=str(r['pos']),values=(key+(' *' if changed else ''),r['body']),
                             tags=('edited',) if changed else ())
        self.count.config(text=f'共 {len(rows)} 条' if rows else '没有匹配的条目')
        n,size=self.db.execute('SELECT sum(body<>original),sum(length(cast(body as blob))) FROM entries').fetchone()
        used=(size+content_pack.START+3)&~3
        self.usage.config(text=f'容量 {used/1024:.1f} / 160 KiB' if used<=content_pack.CAPACITY else f'超出 {used-content_pack.CAPACITY} 字节',
                          fg='#b3d6cb' if used<=content_pack.CAPACITY else '#ffd29e')
        self.summary.config(text=f'本地已修改 {n} 条')
        if self.current is not None and self.current['bank']==self.bank:
            self.highlight(self.current['pos'])

    def highlight(self,pos):
        key=str(pos)
        if self.tree.exists(key):
            self.tree.selection_set(key)
            self.tree.focus(key)
            self.tree.see(key)

    def select(self,event):
        sel=self.tree.selection()
        if not sel:return
        pos=int(sel[0])
        if self.current is not None and pos==self.current['pos']:return
        if self.leave():self.focus(pos)
        else:
            self.tree.selection_remove(*sel)
            self.highlight(self.current['pos'])

    def focus(self,pos):
        self.load(self.db.execute('SELECT * FROM entries WHERE bank=? AND pos=?',(self.bank,pos)).fetchone())
        self.highlight(pos)

    def load(self,row):
        self.current=row
        self.edit.delete('1.0','end')
        self.edit.insert('1.0',row['body'])
        self.edit.edit_reset()
        self.edit.edit_modified(False)
        key=row['stamp']
        self.heading.config(text='编辑内容   ·   '+(key[:2]+' 月 '+key[2:]+' 日' if row['stamp'] else '第 '+str(row['pos']+1)+' 条'))
        self.redraw()

    def modified(self,event):
        if self.edit.edit_modified():
            self.edit.edit_modified(False)
            self.redraw()

    def redraw(self):
        text=self.text()
        dirty=self.dirty()
        changed=self.current['original']!=self.current['body']
        self.cancel.config(state='normal' if dirty else 'disabled')
        self.reset.config(state='normal' if changed else 'disabled')
        self.commit.config(state='disabled')
        scheduled=position(self.bank,self.when)==self.current['pos']
        try:
            lines,raw=preview(self.bank,text,self.when)
            self.photo=ImageTk.PhotoImage(Image.frombytes('1',(400,300),raw))
            self.screen.config(image=self.photo,text='')
            self.info.config(text=('该时段的轮播内容' if scheduled else '所选条目预览')+f'    ·    {lines} 行    ·    {len(text.encode())} / 127 字节')
            self.note.config(text='修改尚未保存' if dirty else '已保存到电脑' if changed else '与初始内容一致',fg=GREEN)
            self.commit.config(state='normal' if dirty else 'disabled')
        except ValueError as error:
            self.screen.config(image=self.blank,text='请调整正文后预览',compound='center',fg=MUTED,font=font())
            self.info.config(text='无法显示')
            self.note.config(text=str(error),fg='#ad422d')

    def commit_edit(self):
        if not self.dirty():return
        try:
            save(self.db,self.current,self.text())
        except (ValueError,sqlite3.Error) as error:
            self.note.config(text=str(error),fg='#ad422d')
            return
        self.focus(self.current['pos'])
        self.refresh()

    def restore(self):
        if messagebox.askyesno('恢复原文','确定要恢复以下初始内容吗？此操作会覆盖当前修改。\n\n'+self.current['original']):
            self.edit.delete('1.0','end')
            self.edit.insert('1.0',self.current['original'])
            self.commit_edit()


if __name__=='__main__':
    root=tk.Tk()
    try:
        Editor(root,open_db())
    except Exception as error:
        messagebox.showerror('启动失败',str(error))
        raise
    root.mainloop()
