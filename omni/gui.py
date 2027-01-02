"""Desktop interface for OMNI. Local by default; no cloud or microphone at startup."""
import io
from contextlib import redirect_stdout, redirect_stderr
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog, font as tkfont

from . import __version__, voice
from .assistant import Omni
from .privacy import offline, HOSTS
from .providers import PLUGINS, get_provider, valid_api_key
from .modules.cli import parse_module_command, run_module_command

BG = '#101927'
PANEL = '#182637'
CARD = '#203247'
INK = '#EDF5FD'
MUTED = '#A8BED3'
ACCENT = '#5BE1D5'
BORDER = '#354B63'


def _local_input(command):
    text = command.strip()
    if not text:
        raise ValueError('Enter a command.')
    if len(text) > 32000:
        raise ValueError('Command too long.')
    try:
        return text, parse_module_command(text)
    except ValueError as exc:
        raise ValueError('Invalid command quoting.') from exc


def local_reply(command, assistant):
    """Use the existing local command router and module dispatcher, never a shell."""
    try:
        text, words = _local_input(command)
    except ValueError as exc:
        return str(exc)
    return local_words(words, assistant, original=text)


def local_words(words, assistant, original=None):
    """Module argument list for file picker and fixed buttons, no shell parsing."""
    captured=io.StringIO()
    with redirect_stdout(captured), redirect_stderr(captured):
        code=run_module_command(words)
    if code is not None:
        return captured.getvalue().strip() or 'No items yet.'
    return assistant.handle(original if original is not None else ' '.join(words))


def cloud_reply(provider, text, *, consent=False, factory=Omni, credential=None):
    """Cloud consent is per message; cloud output is displayed, never executed."""
    if not consent: return 'Cloud request not authorized.'
    if provider not in HOSTS or offline(): return 'Cloud request blocked. Local mode is active.'
    if not text.strip() or len(text)>32000: return 'Enter a message up to 32,000 characters.'
    brain=factory(provider=provider, allow_cloud=True, **({"credential":credential} if credential is not None else {}))
    if brain.provider.name != provider: return 'Selected cloud provider unavailable.'
    # Do not use Omni.handle: cloud questions must not be interpreted as local actions.
    return brain.provider.chat('Reply in the same language as the user. User: '+text)


def voice_preview(heard):
    """Voice input can populate the composer; it never executes a command."""
    if not heard or not voice.is_wake_word(heard):
        return None, 'No command recognized. Select Record and say “Omni, time”.'
    command=voice.strip_wake_word(heard)
    if not command: return None, 'Say Omni followed by a command.'
    if voice._is_risky(command): return None, 'Sensitive voice instruction blocked. Nothing executed.'
    return command, 'Voice recognized. Review the text, then choose Send local.'


class Desktop:
    def __init__(self, root, *, assistant=None, listen=None, speaker=None):
        self.root=root
        self.assistant=assistant or Omni(provider='local', allow_cloud=False)
        self.listen=listen or voice.listen
        self.speaker=speaker or voice.speak
        self.events=queue.Queue(); self.busy=False; self.last_reply=''; self.controls=[]
        self.root.title('OMNI | Desktop testing preview')
        self.root.configure(bg=BG)
        w=min(1080,max(780,self.root.winfo_screenwidth()-50)); h=min(700,max(590,self.root.winfo_screenheight()-110))
        self.root.geometry(f'{w}x{h}+20+20'); self.root.minsize(780,590)
        self.root.protocol('WM_DELETE_WINDOW',self.close)
        self.status=tk.StringVar(value='Ready · Local mode')
        self.provider=tk.StringVar(value='gemini')
        self.plugin_status=tk.StringVar(); self.session_keys={}
        self._fonts = {}
        self._font_scale = self._scale(w, h)
        self.build(); self.refresh_plugin()
        self.root.bind('<Configure>', self._resize)
        self.add('OMNI', 'Welcome. Click a quick action, type a local command, or record one voice command.\nLocal mode supports built-in commands, not a full offline AI model. Cloud text is optional and requires explicit consent.')
        self.root.after(80,self.drain)

    def _scale(self, width, height):
        # Respect the display scale up to the space available for the full control set.
        maximum = min(width / 800, height / 590) * (96 / 72)
        return min(float(self.root.tk.call('tk', 'scaling')), maximum)

    def _font(self, size=10, bold=False):
        key = (size, bold)
        if key not in self._fonts:
            self._fonts[key] = tkfont.Font(
                root=self.root, family='Segoe UI', size=-round(size * self._font_scale),
                weight='bold' if bold else 'normal')
        return self._fonts[key]

    def _resize(self, event):
        if event.widget is not self.root:
            return
        self._font_scale = self._scale(event.width, event.height)
        for (size, _), font in self._fonts.items():
            pixels = -round(size * self._font_scale)
            if font.cget('size') != pixels:
                font.configure(size=pixels)

    def label(self, parent, text, *, size=10, fg=INK, bg=PANEL, bold=False, **kw):
        return tk.Label(parent,text=text,font=self._font(size,bold),fg=fg,bg=bg,anchor='w',**kw)

    def button(self, parent, text, action, *, primary=False, width=None):
        b=tk.Button(parent,text=text,command=action,font=self._font(10,primary),
                    bg=ACCENT if primary else CARD,fg=BG if primary else INK,
                    activebackground='#9DEFE4' if primary else BORDER,activeforeground=BG if primary else INK,
                    relief='flat',borderwidth=0,highlightthickness=1,highlightbackground=BORDER,
                    padx=12,pady=6,anchor='w',cursor='hand2',takefocus=True,**({'width':width} if width else {}))
        self.controls.append(b); return b

    def build(self):
        self.root.grid_columnconfigure(0,weight=1); self.root.grid_rowconfigure(1,weight=1)
        header=tk.Frame(self.root,bg=BG,padx=22,pady=12); header.grid(row=0,column=0,sticky='ew')
        tk.Label(header,text='◉',font=self._font(26,True),fg=ACCENT,bg=BG).pack(side='left',padx=(0,14))
        title=tk.Frame(header,bg=BG); title.pack(side='left')
        self.label(title,'OMNI',size=23,bg=BG,bold=True).pack(anchor='w')
        self.label(title,'ONE MIND · MANY INSTRUMENTS',size=9,fg=MUTED,bg=BG).pack(anchor='w')
        tk.Label(header,text='TESTING PREVIEW  '+__version__,fg=ACCENT,bg=CARD,font=self._font(10,True),padx=12,pady=9).pack(side='right')
        wrap=tk.Frame(self.root,bg=BG,padx=20,pady=0); wrap.grid(row=1,column=0,sticky='nsew')
        sidebar=tk.Frame(wrap,bg=PANEL,padx=12,pady=10,width=220); sidebar.pack(side='left',fill='y',padx=(0,14))
        self.label(sidebar,'QUICK ACTIONS',size=10,fg=ACCENT,bold=True).pack(fill='x',pady=(0,10))
        self.quick={}
        for label, command in [('Current time','time'),('System information','system info'),('Open Calculator','open calculator'),('Open Notepad','open notepad'),('My quick notes','notes'),('Routines due','routine due'),('Finance watchlist','finance list'),('View game timers','game timers')]:
            b=self.button(sidebar,label,lambda c=command:self.submit_local(c)); b.pack(fill='x',pady=2); self.quick[command]=b
        self.button(sidebar,'Review an email (.eml)',self.pick_email).pack(fill='x',pady=2)
        self.label(sidebar,'These actions stay local.\nOpened apps have their own behavior.',size=9,fg=MUTED,justify='left',wraplength=205).pack(fill='x',pady=(12,0))
        main=tk.Frame(wrap,bg=PANEL,padx=14,pady=10); main.pack(side='left',fill='both',expand=True)
        main.grid_columnconfigure(0,weight=1);main.grid_rowconfigure(2,weight=1)
        h=tk.Frame(main,bg=PANEL); h.grid(row=0,column=0,sticky='ew',pady=(0,5))
        self.label(h,'Conversation',size=16,bold=True).pack(side='left')
        self.button(h,'Clear chat',self.clear).pack(side='right')
        self.label(main,'LOCAL FIRST  ·  No automatic cloud requests  ·  Microphone off until selected',size=9,fg=MUTED,wraplength=530).grid(row=1,column=0,sticky='ew',pady=(0,5))
        pane=tk.Frame(main,bg=BG,highlightthickness=1,highlightbackground=BORDER); pane.grid(row=2,column=0,sticky='nsew')
        scroll=ttk.Scrollbar(pane);scroll.pack(side='right',fill='y')
        self.transcript=tk.Text(pane,height=7,width=32,wrap='word',bg=BG,fg=INK,font=self._font(),bd=0,padx=14,pady=12,insertbackground=INK,yscrollcommand=scroll.set,state='disabled',highlightthickness=0)
        self.transcript.pack(side='left',fill='both',expand=True);scroll.configure(command=self.transcript.yview)
        self.transcript.tag_config('OMNI',foreground=ACCENT,font=self._font(10,True))
        self.transcript.tag_config('You',foreground='#A5C7FF',font=self._font(10,True))
        self.transcript.tag_config('System',foreground='#FFCF89',font=self._font(10,True))
        self.transcript.tag_config('body',foreground=INK,spacing1=2,spacing3=11)
        self.label(main,'Type a command or use the microphone',fg=MUTED,size=10).grid(row=3,column=0,sticky='ew',pady=(8,4))
        self.compose=tk.Text(main,height=2,width=32,wrap='word',bg=CARD,fg=INK,insertbackground=INK,font=self._font(),bd=0,padx=10,pady=8,highlightbackground=BORDER,highlightthickness=1)
        self.compose.grid(row=4,column=0,sticky='ew');self.compose.bind('<Control-Return>',lambda e:(self.send_local(),'break')[1])
        self.compose.bind('<Tab>',lambda e:(e.widget.tk_focusNext().focus_set(),'break')[1])
        self.compose.bind('<Shift-Tab>',lambda e:(e.widget.tk_focusPrev().focus_set(),'break')[1])
        row=tk.Frame(main,bg=PANEL);row.grid(row=5,column=0,sticky='ew',pady=(7,3))
        self.record=self.button(row,'Record command',self.record_command);self.record.pack(side='left',padx=(0,7))
        self.button(row,'Speak reply',self.speak_last).pack(side='left')
        self.button(row,'Discard draft',lambda:self.fill('')).pack(side='left',padx=4)
        self.send=self.button(row,'Send local',self.send_local,primary=True);self.send.pack(side='right')
        opts=tk.Frame(main,bg=PANEL);opts.grid(row=6,column=0,sticky='ew',pady=2)
        self.label(opts,'AI plugin:',fg=MUTED,size=9).pack(side='left',padx=(0,5))
        self.combo=ttk.Combobox(opts,textvariable=self.provider,values=tuple(PLUGINS),state='readonly',width=7,font=self._font());self.combo.pack(side='left'); self.combo.bind('<<ComboboxSelected>>',lambda e:self.refresh_plugin())
        self.button(opts,'Set up',self.plugin_setup).pack(side='left',padx=4)
        self.cloud_button=self.button(opts,'Ask cloud…',self.send_cloud);self.cloud_button.pack(side='right')
        tk.Label(main,textvariable=self.plugin_status,fg=MUTED,bg=PANEL,font=self._font(9),anchor='w').grid(row=7,column=0,sticky='ew')
        bottom=tk.Frame(self.root,bg=BG,padx=22,pady=7);bottom.grid(row=2,column=0,sticky='ew')
        tk.Label(bottom,textvariable=self.status,fg=ACCENT,bg=BG,font=self._font(10,True),anchor='w').pack(side='left')
        tk.Label(bottom,text='Testing only · No sensitive or production data',fg=MUTED,bg=BG,font=self._font(9)).pack(side='right')
        self.compose.focus_set()

    def add(self, who, text):
        if not isinstance(text,str):text=str(text)
        self.transcript.configure(state='normal');self.transcript.insert('end',who+'\n',who)
        self.transcript.insert('end',text[:32000]+'\n\n','body');self.transcript.configure(state='disabled');self.transcript.see('end')
        if who=='OMNI':self.last_reply=text[:32000]

    def clear(self):
        if self.busy:return
        self.transcript.configure(state='normal');self.transcript.delete('1.0','end');self.transcript.configure(state='disabled');self.last_reply='';self.status.set('Ready · Local mode')

    def text(self): return self.compose.get('1.0','end-1c').strip()
    def fill(self,text):self.compose.delete('1.0','end');self.compose.insert('1.0',text);self.compose.focus_set()

    def start(self, kind, function, status):
        if self.busy:return False
        self.busy=True;self.status.set(status)
        for b in self.controls:b.configure(state='disabled')
        self.combo.configure(state='disabled')
        def worker():
            try: result=function(); self.events.put((kind,result,None))
            except Exception: self.events.put((kind,None,'Operation could not complete. Check the app or microphone settings.'))
        threading.Thread(target=worker,daemon=True).start();return True

    def drain(self):
        try: kind,result,error=self.events.get_nowait()
        except queue.Empty: pass
        else:
            self.busy=False
            for b in self.controls:b.configure(state='normal')
            self.combo.configure(state='readonly'); self.refresh_plugin()
            self.status.set('Ready · Local mode')
            if error:self.add('System',error)
            elif kind=='voice':
                value,msg=voice_preview(result);self.add('System',msg)
                if value:
                    if self.text():self.add('System','Voice preview (draft preserved): '+value)
                    else:self.fill(value)
            elif kind=='speak':
                if not result:self.add('System','No local speech engine available. Reply remains on screen.')
            else:self.add('OMNI',result)
        self.root.after(80,self.drain)

    def submit_local(self,command):
        if not command.strip() or self.busy:
            return False
        try:
            text, words = _local_input(command)
        except ValueError as exc:
            self.add('System', str(exc))
            return False
        self.add('You', text)
        return self.start('reply', lambda: local_words(words, self.assistant, original=text),
                          'Working · Local mode')

    def send_local(self):
        if self.submit_local(self.text()):
            self.fill('')

    def refresh_plugin(self):
        provider=self.provider.get()
        if offline(): state='Offline · cloud disabled'
        else:
            try:
                state='Key available' if get_provider(provider,credential=self.session_keys.get(provider)).available() else 'Setup needed'
            except Exception: state='Invalid configuration'
        self.plugin_status.set(PLUGINS[provider][0]+' · '+state+' · No connection until Send')
    def plugin_setup(self):
        if self.busy:return
        name=self.provider.get(); label,env,url,model=PLUGINS[name]
        if offline():
            messagebox.showinfo(label,'Offline mode blocks cloud requests. Local buttons still work.',parent=self.root);return
        answer=messagebox.askyesnocancel(label+' setup',f'Get your own API key from {url} (API billing may be separate from a chat subscription).\n\nYes: enter a masked key for this session only.\nNo: forget the session key (an environment key, if set, is unchanged).\nCancel: keep current settings.\n\nEnvironment alternative: {env}; model override: {model}.',parent=self.root)
        if answer is True:
            key=simpledialog.askstring(label,'API key (memory only; not saved):',show='*',parent=self.root)
            if valid_api_key(key):
                self.session_keys[name]=key
            elif key is not None:messagebox.showwarning(label,'Key not saved. Enter a visible ASCII key without spaces.',parent=self.root)
        elif answer is False:self.session_keys.pop(name,None)
        self.refresh_plugin()
    def send_cloud(self):
        if self.busy:return
        message=self.text();provider=self.provider.get()
        if not message:return
        if len(message)>32000:self.add('System','Draft too long (maximum 32,000 characters).');return
        if offline():self.add('System','OMNI_OFFLINE is enabled; cloud requests are blocked.');return
        if provider not in HOSTS:return
        credential=self.session_keys.get(provider)
        try: available=get_provider(provider,credential=credential).available()
        except Exception:available=False
        if not available:
            self.add('System','Selected AI plugin needs setup. Choose Set up; your draft is intact.');return
        if not messagebox.askyesno('Send this text to a cloud provider?',f'This sends ONLY the entered draft and a small instruction prefix to {PLUGINS[provider][0]} at {HOSTS[provider]}. The provider may retain data or charge for usage. Never send sensitive information. Continue with this one request?',parent=self.root):return
        self.add('You',f'[{provider} cloud] '+message)
        self.start('reply',lambda:cloud_reply(provider,message,consent=True,credential=credential),f'Cloud request · {provider}')
        # Deliberately retain the draft on success or error. Discard draft is explicit.

    def pick_email(self):
        if self.busy:return
        if not messagebox.askyesno('Local email review','Choose an .eml file for local analysis. No email will be sent. Use synthetic data only for testing.',parent=self.root):return
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('Email file','*.eml')]);
        if path:self.add('You','Review selected email locally');self.start('reply',lambda:local_words(['email','triage',path],self.assistant),'Working · Local mode')

    def record_command(self):
        if self.busy:return
        self.add('System','Recording one local command. Say “Omni, time”. No audio is uploaded.');self.start('voice',lambda:self.listen(timeout=5,phrase_time_limit=8,backend='local',allow_cloud=False),'MIC ON · Recording one command (local)')

    def speak_last(self):
        if self.last_reply and not self.busy:
            reply=self.last_reply;self.start('speak',lambda:self.speaker(reply),'Speaking through local OS voice')

    def close(self):
        if self.busy:
            if not messagebox.askyesno('Close OMNI','An operation is in progress. Close OMNI and stop this session?',parent=self.root):return
        self.session_keys.clear(); self.root.destroy()


def main():
    root=tk.Tk();Desktop(root);root.mainloop();return 0


def self_test():
    """Exercise actual widgets without physical audio, cloud requests or app launches."""
    root=tk.Tk()
    calls=[]
    def fake_listen(**kw):calls.append(kw);return 'Omni, time'
    app=Desktop(root,listen=fake_listen,speaker=lambda _:True)
    root.geometry('820x600+20+20'); root.update_idletasks(); root.update()
    for widget in (*app.controls, app.combo, app.compose):
        assert widget.winfo_ismapped() and widget.winfo_rooty()+widget.winfo_height() <= root.winfo_rooty()+root.winfo_height() and widget.winfo_rootx()+widget.winfo_width() <= root.winfo_rootx()+root.winfo_width(), 'Control clipped at 820x600'
    def idle():
        deadline=time.monotonic()+8
        while app.busy and time.monotonic()<deadline:root.update();time.sleep(.025)
        assert not app.busy
    try:
        assert not calls and app.assistant.provider.name=='local'
        app.quick['time'].invoke();idle();assert 'time' in app.transcript.get('1.0','end') and app.last_reply
        app.quick['system info'].invoke();idle();assert 'Python' in app.last_reply
        app.fill('open notepad & harmless');app.send.invoke();idle();assert 'not in the trusted catalog' in app.last_reply
        app.record.invoke();idle();assert app.text()=='time' and calls==[{'timeout':5,'phrase_time_limit':8,'backend':'local','allow_cloud':False}]
        assert voice_preview('Omni delete file')[0] is None and voice_preview('time')[0] is None
        app.send.invoke();idle();assert app.text()=='' and app.last_reply
        app.fill('keep me');app.record.invoke();idle();assert app.text()=='keep me'
        app.clear();assert app.last_reply=='' and app.transcript.get('1.0','end').strip()==''
        print('PASS: GUI startup, quick actions, rejected app target, explicit local microphone simulation, transcript review, send and clear')
        return 0
    finally:root.destroy()
