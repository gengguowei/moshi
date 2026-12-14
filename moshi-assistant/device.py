import queue
from contextlib import redirect_stdout
import os
import updater
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import content_pack as pack
from library import ROOT
from probe import ports


class Device:
    def __init__(self,editor,label,button,colors):
        ink,muted,green,paper,white=colors
        self.editor=editor
        self.running=False
        self.available=set()
        self.win=w=tk.Toplevel(editor.root)
        w.title('墨时助手   /   更新设备')
        w.transient(editor.root)
        w.resizable(False,False)
        w.grab_set()
        w.config(bg=white,padx=24,pady=22)
        w.protocol('WM_DELETE_WINDOW',self.close)
        label(w,'更新设备',21,ink,True).pack(anchor='w')
        label(w,'请使用 USB 数据线连接墨水屏。检测时设备会重启，操作完成前请勿断开连接。',14,muted).pack(anchor='w',pady=(6,15))
        top=tk.Frame(w,bg=white)
        top.pack(fill='x')
        label(top,'设备端口   ',14).pack(side='left')
        self.port=ttk.Combobox(top,state='readonly',width=12)
        self.port.pack(side='left',ipady=4)
        self.scan=button(top,'重新查找',self.refresh,paper,green)
        self.scan.pack(side='left',padx=8)
        self.inspect=button(top,'检测设备',lambda:self.start('inspect'),paper,green)
        self.inspect.pack(side='left')
        self.state=label(w,'',14,green,True)
        self.state.pack(anchor='w',pady=(16,6))
        self.output=tk.Text(w,bg=paper,fg=ink,bd=0,width=74,height=10,wrap='char',
                            font=('Microsoft YaHei UI',-14),padx=10,pady=8,state='disabled')
        self.output.pack(fill='x')
        self.progress=ttk.Progressbar(w,mode='determinate',maximum=4)
        self.progress.pack(fill='x',pady=(5,16))
        actions=tk.Frame(w,bg=white)
        actions.pack(fill='x')
        self.buttons=[self.inspect,self.scan]
        for name,mode in [('恢复备份','restore'),('从文件更新','file'),('用本地内容更新','local')]:
            b=button(actions,name,lambda m=mode:self.start(m),green if mode=='local' else paper,
                     white if mode=='local' else green)
            b.pack(side='right' if mode=='local' else 'left',padx=3)
            self.buttons.append(b)
        self.refresh()
        self.append('检测设备：查看固件版本，对比 P5 设备与电脑上的内容。')
        self.append('用本地内容更新：将电脑上已保存的四个栏目写入设备。')
        self.append('从文件更新：使用已导出的内容包（.mshi）。')
        self.append('恢复备份：将设备恢复到之前的内容或固件版本。')
        w.after(1500,self.watch_ports)
        w.update_idletasks()
        x=editor.root.winfo_rootx()+(editor.root.winfo_width()-w.winfo_reqwidth())//2
        y=editor.root.winfo_rooty()+(editor.root.winfo_height()-w.winfo_reqheight())//2
        w.geometry(f'+{max(0,x)}+{max(0,y)}')
        w.bind('<Escape>',lambda _:self.close())

    def close(self):
        if not self.running:self.win.destroy()

    def watch_ports(self):
        if not self.running:
            options=set(ports())
            if options!=self.available:self.refresh(options)
        self.win.after(1500,self.watch_ports)

    def refresh(self,options=None):
        options=set(ports()) if options is None else options
        new=options-self.available
        self.available=options
        self.port.config(values=sorted(options))
        current=self.port.get()
        if len(new)==1 or (len(options)==1 and current in options):
            self.port.set(next(iter(new or options)))
            text='已选择 USB 端口。请确认设备后再继续。'
        elif not options:
            self.port.set('')
            text='未找到设备。请检查数据线、电源和 CH340 驱动。'
        elif len(options)==1:
            self.port.set('')
            text='端口连接已更改，请重新选择墨水屏连接的端口。'
        else:
            if current not in options:self.port.set('')
            text='发现多个端口。请选择墨水屏端口，或重新连接数据线以识别新端口。'
        self.state.config(text=text,fg='#0c6857')


    def append(self,line):
        self.output.config(state='normal')
        self.output.insert('end',line+'\n')
        self.output.see('end')
        self.output.config(state='disabled')

    def start(self,mode):
        port=self.port.get()
        if self.running or not port:
            self.state.config(text='请先选择墨水屏连接的端口。')
            return
        path=None
        blob=None
        if mode in ('restore','file'):
            path=filedialog.askopenfilename(parent=self.win,initialdir=str(ROOT/'backups' if mode=='restore' else ROOT),
                filetypes=[('设备备份','*.bin *.mshi')] if mode=='restore' else [('内容包','*.mshi')])
            if not path:return
        try:
            if mode=='local':blob=pack.build(self.editor.db)
            if mode=='file':
                blob=Path(path).read_bytes()
                pack.decode(blob)
        except Exception as e:
            messagebox.showerror('内容检查失败',str(e),parent=self.win)
            return
        if mode!='inspect':
            action=('恢复本机备份 '+Path(path).name if mode=='restore' else
                    '更新全部四个栏目（内容版本：'+pack.identifier(blob)+'）')
            detail=('设备将退回旧版固件及其原始内容。' if mode=='restore' and Path(path).suffix=='.bin'
                    else '此操作将替换设备上的四个栏目。若设备仍使用 P4 固件，助手会先升级至 P5。')
            if not messagebox.askyesno('确认更新设备',f'端口：{port}\n{action}\n\n{detail}\n'
                    '请保持设备供电。确定要继续吗？',default='no',parent=self.win):return
        self.running=True
        self.mode=mode
        self.output.config(state='normal')
        self.output.delete('1.0','end')
        self.output.config(state='disabled')
        self.stage(1,'连接设备')
        for b in self.buttons:b.config(state='disabled')
        self.port.config(state='disabled')
        self.messages=queue.Queue()
        threading.Thread(target=self.worker,args=(port,mode,path,blob),daemon=True).start()
        self.win.after(100,self.poll)

    def stage(self,index,name):
        self.progress.config(value=index-1)
        self.state.config(text=f'步骤 {index} / 4    {name}',fg='#0c6857')

    def worker(self,port,mode,path,blob):
        try:
            def stage(index,name):
                self.messages.put((index,name))
            with open(os.devnull,'w') as sink,redirect_stdout(sink):
                result=updater.run(port,blob,Path(path) if mode=='restore' else None,self.messages.put,stage)
            self.messages.put(result)
        except Exception as error:
            if isinstance(error,(ValueError,RuntimeError)):
                message=str(error)
            elif isinstance(error,PermissionError):
                message='无法访问端口或备份文件，请关闭占用端口的程序并检查文件权限。'
            else:
                message='请检查 USB 连接，关闭占用端口的程序，然后重新检测设备。'
            self.messages.put(message)
            self.messages.put(False)

    def poll(self):
        while not self.messages.empty():
            item=self.messages.get_nowait()
            if isinstance(item,tuple):
                self.stage(*item)
            elif isinstance(item,bytes) or item is False:
                self.running=False
                if item is False:
                    self.state.config(text='操作未完成，请查看下方说明。',fg='#9d3d2d')
                else:
                    self.progress.config(value=4)
                    title={'inspect':'检测完成','restore':'恢复完成'}.get(self.mode,'更新完成')
                    if self.mode=='inspect' and item.startswith(b'MSHI'):
                        records=iter(pack.decode(item))
                        differences=sum(next(records).decode()!=row[0] for bank in pack.COUNTS
                            for row in self.editor.db.execute('SELECT body FROM entries WHERE bank=? ORDER BY pos',(bank,)))
                        title+='  ·  '+(f'有 {differences} 条内容与本地不同' if differences else '设备与本地内容一致')
                    self.state.config(text=title)
                for b in self.buttons:b.config(state='normal')
                self.port.config(state='readonly')
                return
            else:self.append(item)
        self.win.after(100,self.poll)
