import ctypes, json, queue, threading, tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
import sqlite3, sys, traceback, time
from engine import Engine, Reader, ROOT, HISTORY, Item, parse_entry
from youdao_luna import translate_youdao

BG='#141b29'
PANEL='#202b3d'
INK='#f2f5fc'
SUB='#abbcd0'
MINT='#7ee2c5'
GOLD='#ffce87'
FONT='Microsoft YaHei UI'
KO='Malgun Gothic'
CHOICE=ROOT/'preferences.json'
DEMO='게다가 오랜만에 먹어서 그런가, 더 맛있는 것 같아.'
ENGINES = ('Google', '有道')

def translate(text, engine, request_id, results):
    try:
        if engine == '有道':
            value=translate_youdao(text)
        else:
            query=urlencode(dict(client='gtx',sl='ko',tl='ja',dt='t',q=text))
            with urlopen('https://translate.googleapis.com/translate_a/single?'+query,timeout=5) as response:
                data=json.load(response)
            value=''.join(segment[0] or '' for segment in data[0]).strip()
        if not value:
            raise ValueError('empty translation')
    except Exception:
        results.put((request_id, None, engine+' 暂时不可用，可以换一个引擎。'))
    else:
        results.put((request_id, (engine,text), value))

def label(parent,text,color=INK,size=10,**opts):
    return tk.Label(parent,text=text,bg=parent.cget('bg'),fg=color,font=(FONT,size),anchor='w',**opts)

def button(parent,title,cmd,fg=INK):
    return tk.Button(parent,text=title,command=cmd,fg=fg,bg=PANEL,activeforeground=MINT,
                     activebackground='#30445c',font=(FONT,10),relief='flat',bd=0,padx=9,pady=5,cursor='hand2')

class App:
    def __init__(self,win,engine,testing=False):
        self.win=win
        self.engine=engine
        self.testing=testing
        self.reader=None
        self.source=''
        self.items=[]
        self.sentence=''
        self.speaker=''
        self.mode='伴读'
        self.focused=None
        self.paused=False
        self.translation_engine=None
        self.translation_request=0
        self.translation_cache={}
        self.approved_engines=set()
        self.results=queue.Queue()
        self.pending=None
        self.library=None
        self.history=[]
        self.index=-1
        self.preferred=''
        self.bridge=sqlite3.connect(ROOT/'lookup.sqlite',timeout=0.25)
        with self.bridge:
            self.bridge.execute('CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY,word TEXT,sentence TEXT,stamp REAL,answer TEXT)')
            self.bridge.execute('DELETE FROM requests WHERE stamp < ?', (time.time()-10,))
        if CHOICE.exists() and not testing:
            try:
                prefs=json.loads(CHOICE.read_text(encoding='utf8'))
                self.preferred=prefs.get('file','')
            except (OSError,ValueError): pass
        win.title('月读  ·  달빛')
        win.configure(bg=BG)
        scale=max(1,win.winfo_fpixels('1i')/96)
        width=min(round(482*scale),win.winfo_screenwidth()-55)
        height=min(round(546*scale),win.winfo_screenheight()-120)
        win.geometry(f'{width}x{height}+35+45')
        win.minsize(round(420*scale),round(350*scale))
        win.attributes('-topmost',True)
        self.pin=True
        head=tk.Frame(win,bg=BG)
        head.pack(fill='x',padx=14,pady=(12,7))
        label(head,'달빛   月读',MINT,14).pack(side='left')
        self.pinbtn=button(head,'置顶 ✓',self.toggle_pin)
        self.pinbtn.pack(side='right',padx=(5,0))
        button(head,'收藏夹',self.saved).pack(side='right')
        self.pausebtn=button(head,'暂停',self.pause)
        self.pausebtn.pack(side='right',padx=5)
        self.jpbtn=tk.Menubutton(head,text='日译 ▾',fg=INK,bg=PANEL,activeforeground=MINT,
                                activebackground='#30445c',font=(FONT,10),relief='flat',
                                bd=0,padx=9,pady=5,cursor='hand2')
        self.jpbtn.pack(side='right')
        self.jp_menu=tk.Menu(self.jpbtn,tearoff=False,postcommand=self.translation_menu)
        self.jpbtn.config(menu=self.jp_menu)
        line=tk.Frame(win,bg=BG)
        line.pack(fill='x',padx=14,pady=(0,8))
        self.status=label(line,'等待台词',SUB,9)
        self.status.pack(side='left')
        button(line,'来源',self.pick).pack(side='right')
        self.name=label(line,'',MINT,10)
        self.name.pack(side='right',padx=8)
        self.text=tk.Text(win,height=3,bg=PANEL,fg=INK,font=(KO,13),relief='flat',padx=13,pady=10,
                          wrap='word',selectbackground='#316a79',selectforeground='white',cursor='hand2',spacing2=3)
        self.text.pack(fill='x',padx=14)
        self.text.tag_configure('focus',foreground=GOLD,underline=1)
        self.text.tag_configure('hint',foreground=MINT)
        self.text.bind('<ButtonRelease-1>',self.lookup)
        self.jpline=label(win,'',GOLD,10,justify='left',wraplength=475)
        self.jpline.pack(fill='x',padx=16)
        nav=tk.Frame(win,bg=BG)
        nav.pack(fill='x',padx=14,pady=(1,7))
        self.modes={}
        for mode in ['沉浸','伴读','精读']:
            b=button(nav,mode,lambda m=mode:self.change(m))
            b.pack(side='left',padx=(0,4))
            self.modes[mode]=b
        button(nav,'最新',lambda:self.navigate(-1)).pack(side='right')
        button(nav,'下一句',lambda:self.navigate(1)).pack(side='right',padx=4)
        button(nav,'上一句',lambda:self.navigate(-2)).pack(side='right')
        self.footer=label(win,'点韩文查词，拖选短语查语法。☆ 收藏时会带上原句。',SUB,9)
        self.footer.pack(side='bottom',padx=14,pady=7,fill='x')
        self.canvas=tk.Canvas(win,bg=BG,highlightthickness=0)
        self.canvas.pack(fill='both',expand=True,padx=14)
        self.cards=tk.Frame(self.canvas,bg=BG)
        self.box=self.canvas.create_window((0,0),window=self.cards,anchor='nw')
        self.cards.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',self.resize)
        win.bind('<MouseWheel>',lambda e:self.canvas.yview_scroll(-int(e.delta/120),'units') if self.cards.winfo_height()>self.canvas.winfo_height() else None)
        win.bind('<Escape>',lambda e:self.change(self.mode))
        win.bind('<Control-s>',lambda e:self.save_first())
        self.change('伴读')
        if not testing: self.start()
    def resize(self,e):
        self.canvas.itemconfigure(self.box,width=e.width)
        self.jpline.configure(wraplength=max(300,e.width-12))
    def start(self):
        paths=sorted(HISTORY.glob('*.txt'),reverse=True)
        selected=next((p for p in paths if p.name==self.preferred),None)
        if paths and (not selected or paths[0].name>selected.name):
            selected=paths[0]
        if selected: self.connect(selected)
        else: self.display('示例',DEMO)
        self.tick()
    def connect(self,path):
        if self.translation_engine: self.choose_engine(None)
        self.reader=Reader(path)
        self.source=path.name
        self.history=[]
        self.index=-1
        self.sentence=''
        self.paused=False
        self.pausebtn.config(text='暂停')
        self.status.config(text='等待新句 · '+path.stem[-8:])
        self.display('示例',DEMO)
        self.read()
    def read(self):
        if not self.reader or self.paused: return
        try: new=self.reader.poll()
        except OSError:
            self.status.config(text='日志不可用，请点「来源」')
            return
        for name,text in new:
            items=self.engine.analyze(text)
            self.engine.record(self.source,self.reader.offset,text,items)
            self.history.append((name,text))
        if new:
            self.history=self.history[-150:]
            self.display(*self.history[-1])
            self.index=len(self.history)-1
            self.status.config(text='跟随中 · '+self.source[11:19].replace('-',':'))
    def answer_requests(self):
        rows=self.bridge.execute('SELECT id,word,sentence FROM requests WHERE answer IS NULL AND stamp>?',(time.time()-4,)).fetchall()
        for uid,word,sentence in rows:
            if word not in sentence: sentence=word
            start=sentence.index(word)
            matches=self.match_selection(sentence,start,start+len(word),True)
            answer=json.dumps([(i.word,i.ja,i.zh) for i in matches[:10]])
            with self.bridge:
                self.bridge.execute('UPDATE requests SET answer=? WHERE id=?',(answer,uid))
            if sentence.strip().endswith(self.sentence) and matches:
                self.focused=matches
                self.render(matches)

    def tick(self):
        try:
            self.read()
            self.answer_requests()
            if self.pending and time.monotonic()>self.pending:
                self.pending=None
                threading.Thread(target=translate,args=(self.sentence,self.translation_engine,
                                 self.translation_request,self.results),daemon=True).start()
            while not self.results.empty():
                request_id,cache_key,result=self.results.get()
                if cache_key:
                    if len(self.translation_cache)>=256:
                        self.translation_cache.pop(next(iter(self.translation_cache)))
                    self.translation_cache[cache_key]=result
                if request_id==self.translation_request:
                    self.jpline.config(text=result)
            files=sorted(HISTORY.glob('*.txt'),reverse=True)
            if files and not self.reader: self.connect(files[0])
            if files and files[0].name>self.source:
                self.status.config(text='发现新日志 · 点「来源」切换')
        except Exception as exc:
            self.status.config(text='读取异常 · '+type(exc).__name__)
            (ROOT/'error.log').write_text(traceback.format_exc(),encoding='utf8')
        finally: self.win.after(350,self.tick)
    def pick(self):
        path=filedialog.askopenfilename(parent=self.win,title='选 Luna 的原文日志 · 文件名是启动时间',initialdir=HISTORY,filetypes=[('Luna 原文','*.txt')])
        if path:
            self.connect(Path(path))
            if not self.testing: CHOICE.write_text(json.dumps(dict(file=self.source)),encoding='utf8')
    def toggle_pin(self):
        self.pin=not self.pin
        self.win.attributes('-topmost',self.pin)
        self.pinbtn.config(text='置顶 ✓' if self.pin else '置顶')
    def translation_menu(self):
        menu=self.jp_menu
        menu.delete(0,'end')
        for engine in (None,*ENGINES):
            mark='✓  ' if engine==self.translation_engine else ''
            menu.add_command(label=mark+(engine or '关闭日译'),command=lambda choice=engine:self.choose_engine(choice))

    def choose_engine(self,engine):
        if engine and engine not in self.approved_engines:
            if not messagebox.askyesno('开启在线日译？',
                f'显示的韩语台词会发送到 {engine} 翻译。请确认当前来源是游戏日志。',
                parent=self.win):
                return
            self.approved_engines.add(engine)
        self.translation_engine=engine
        self.jpbtn.config(text=(engine+' ▾') if engine else '日译 ▾',fg=MINT if engine else INK)
        self.schedule()

    def schedule(self):
        self.translation_request+=1
        self.pending=None
        if not self.translation_engine or not self.sentence:
            self.jpline.config(text='')
            return
        cached=self.translation_cache.get((self.translation_engine,self.sentence))
        if cached is None:
            self.pending=time.monotonic()+0.45
        self.jpline.config(text=cached or '日译中…')
    def pause(self):
        self.paused=not self.paused
        self.pausebtn.config(text='继续' if self.paused else '暂停')
        self.status.config(text=('已暂停 · ' if self.paused else '跟随中 · ')+self.source[11:19].replace('-',':'))
        if not self.paused and self.history:
            self.index=len(self.history)-1
            self.display(*self.history[-1])
    def navigate(self,direction):
        if not self.history: return
        if direction==-1:
            if self.paused: self.pause()
            return
        if not self.paused: self.pause()
        self.index=max(0,min(len(self.history)-1,self.index+(-1 if direction==-2 else 1)))
        self.display(*self.history[self.index])
    def display(self,speaker,text):
        self.speaker,self.sentence=speaker,text
        self.name.config(text=speaker[:12])
        self.items=self.engine.analyze(text)
        self.text.config(state='normal')
        self.text.delete('1.0','end')
        self.text.insert('1.0',text)
        self.text.config(state='disabled',height=max(2,min(5,1+len(text)//24)))
        self.schedule()
        self.change(self.mode)
    def change(self,mode):
        self.mode=mode
        for key,b in self.modes.items(): b.config(fg=MINT if key==mode else SUB)
        self.focused=None
        items=list({i.word:i for i in reversed(self.items)}.values())[::-1]
        if mode=='沉浸': items=[]
        if mode=='伴读':
            candidates=[i for i in items if not self.engine.stats(i)[1]]
            grammar=[i for i in candidates if i.kind=='语法']
            words=[i for i in candidates if i.kind=='单词']
            words.sort(key=lambda i:(len(i.word)==1,self.engine.stats(i)[0],-len(i.word)))
            items=(grammar[:1]+words+grammar[1:])[:2]
        self.render(items)
    def lookup(self,e):
        sel=self.text.tag_ranges('sel')
        start,end=sel if sel else (self.text.index('@%d,%d'%(e.x,e.y)),None)
        a=len(self.text.get('1.0',start))
        b=len(self.text.get('1.0',end)) if end else a+1
        hit=self.match_selection(self.sentence,a,b,bool(sel))
        if hit:
            if not sel and self.focused and hit[0] == self.focused[0]:
                self.change(self.mode)
                return
            self.focused=hit
            self.render(hit)

    def match_selection(self,sentence,a,b,selected_range):
        hit=[i for i in self.engine.analyze(sentence) if i.start<b and i.end>a]
        selected=sentence[a:b].strip()
        hit.sort(key=lambda i:(i.kind!=('语法' if selected_range else '单词'),i.start))
        if selected_range and selected:
            ja,zh,hanja,note=self.engine.lookup(selected,'')
            if (ja or zh) and all(i.word!=selected for i in hit):
                hit.insert(0,Item(selected,ja,zh,a,b,'单词',hanja,note))
        if not hit and selected:
            hit=[Item(selected,'','辞书未收录，可收藏原句。',a,b,'摘录')]
        return hit
    def render(self,items):
        self.visible=items
        for w in self.cards.winfo_children(): w.destroy()
        self.canvas.yview_moveto(0)
        for tag in ['hint','focus']: self.text.tag_remove(tag,'1.0','end')
        if not items:
            label(self.cards,'在上方韩文中点词或划选短语即可查看。',SUB).pack(pady=20)
        for item in items:
            self.text.tag_add('focus' if self.focused else 'hint','1.0+%dc'%item.start,'1.0+%dc'%item.end)
            self.card(item)
        self.footer.config(text='再点同一个词或按 Esc 收起 · Ctrl+S 收藏首条' if self.focused else '点韩文查词，拖选短语查语法。☆ 收藏时会带上原句。')
    def card(self,item):
        card=tk.Frame(self.cards,bg=PANEL,padx=11,pady=7)
        card.pack(fill='x',pady=(0,6))
        top=tk.Frame(card,bg=PANEL)
        top.pack(fill='x')
        hits,known=self.engine.stats(item)
        label(top,item.kind,GOLD if item.kind=='语法' else MINT,9).pack(side='left')
        tk.Label(top,text=item.word,font=(KO,12,'bold'),bg=PANEL,fg=INK).pack(side='left',padx=6)
        if item.hanja:
            origin = f'候选：{item.hanja}' if item.hanja_note else item.hanja
            tk.Label(top,text=f'（{origin}）',font=(KO,10),bg=PANEL,fg=GOLD).pack(side='left')
        liked=self.engine.db.execute('SELECT 1 FROM saved WHERE word=? AND sentence=?',(item.word,self.sentence)).fetchone()
        star=button(top,'★ 已存' if liked else '☆ 收藏',lambda:self.save(item,star),GOLD)
        star.pack(side='right')
        button(top,'已掌握 ✓' if known else '掌握',lambda:self.mark(item),MINT if known else SUB).pack(side='right')
        if hits: label(top,str(hits)+' 句',SUB,9).pack(side='right')
        width=max(380,self.canvas.winfo_width()-32,self.win.winfo_width()-66)
        if item.hanja_note:
            tk.Label(card,text=item.hanja_note,font=(KO,9),fg=GOLD,bg=PANEL,
                     wraplength=width,justify='left',anchor='w').pack(fill='x')
        for gloss,color in [(item.ja,INK),(item.zh,SUB)]:
            if not gloss: continue
            value=gloss if self.mode=='精读' or self.focused else gloss.split(' / ')[0].split('。')[0]
            tk.Label(card,text=value,font=('Yu Gothic UI' if color==INK else FONT,10),fg=color,bg=PANEL,
                     wraplength=width,justify='left',anchor='w').pack(fill='x')
    def save(self,item,btn=None):
        self.engine.save(item,self.sentence,self.speaker,self.source)
        if btn: btn.config(text='★ 已存')
        else: self.render(self.visible)
        self.footer.config(text='已收藏 · '+item.word+' 和当前原句')
        if self.library and self.library.winfo_exists(): self.refresh()
    def save_first(self):
        if self.visible: self.save(self.visible[0])
    def mark(self,item):
        self.engine.toggle(item)
        if self.focused: self.render(self.focused)
        else: self.change(self.mode)
    def saved(self):
        if self.library and self.library.winfo_exists():
            self.library.lift()
            return
        self.library=tk.Toplevel(self.win,bg=BG)
        self.library.title('月读 · 收藏夹')
        self.library.geometry('650x430')
        self.library.attributes('-topmost',True)
        label(self.library,'收藏的表达与原句',MINT,13).pack(anchor='w',padx=16,pady=9)
        self.entries=tk.Text(self.library,bg=PANEL,fg=INK,font=(FONT,11),wrap='word',padx=12,pady=12,relief='flat')
        self.entries.pack(fill='both',expand=True,padx=14,pady=(0,12))
        self.entries.tag_configure('key',foreground=GOLD)
        self.entries.tag_configure('sub',foreground=SUB)
        self.refresh()
    def refresh(self):
        rows=self.engine.db.execute('SELECT word,ja,zh,sentence,speaker,source FROM saved ORDER BY rowid DESC').fetchall()
        self.entries.config(state='normal')
        self.entries.delete('1.0','end')
        if not rows: self.entries.insert('end','点 ☆ 收藏，就能在这里重看。')
        for word,ja,zh,sentence,speaker,source in rows:
            self.entries.insert('end',word+'   ·   '+source+'\n','key')
            self.entries.insert('end',ja+'\n'+zh+'\n','sub')
            self.entries.insert('end',(speaker+'  ' if speaker else '')+sentence+'\n\n')
        self.entries.config(state='disabled')

if __name__=='__main__':
    try:
        ctypes.windll.user32.SetProcessDPIAware()
        mutex=ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\DalbitKoreanReader')
        if ctypes.windll.kernel32.GetLastError()==183:
            ctypes.windll.user32.MessageBoxW(0,'月读已在运行，请从任务栏切换。','月读',64)
            sys.exit()
        win=tk.Tk()
        win.withdraw()
        app=App(win,Engine())
        win.deiconify()
        win.mainloop()
    except Exception:
        (ROOT/'error.log').write_text(traceback.format_exc(),encoding='utf8')
        ctypes.windll.user32.MessageBoxW(0,'启动失败，详情已写入 '+str(ROOT/'error.log'),'月读',16)
