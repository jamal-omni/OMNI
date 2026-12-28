"""Tool registry with security gates + built-in safe tools."""
import datetime, platform, shutil, subprocess, sys
from .security import classify, gate, Risk
class Tool:
    def __init__(self,name,fn,description=""):
        self.name=name; self.fn=fn; self.description=description; self.risk=classify(name)
class Registry:
    def __init__(self): self.tools={}
    def register(self,name,fn,description=""):
        self.tools[name]=Tool(name,fn,description); return fn
    def run(self,name,approve=None,**kw):
        t=self.tools.get(name)
        if not t: return f"Unknown tool: {name}"
        if not gate(name,approve):
            return (f"Blocked: '{name}' is not allowed." if t.risk is Risk.BLOCKED
                    else f"Approval required for '{name}'. Not executed.")
        return t.fn(**kw)
    def list(self): return [(t.name,t.risk.value,t.description) for t in self.tools.values()]
def _time(): return datetime.datetime.now().strftime("%A %Y-%m-%d %H:%M:%S")
def _sysinfo(): return f"{platform.system()} {platform.release()} | {platform.machine()} | Python {platform.python_version()}"
def _open_app(name=""):
    if not name: return "Tell me which app to open."
    exe=shutil.which(name)
    try:
        if sys.platform.startswith("win"): subprocess.Popen(["cmd","/c","start","",name],shell=False)
        elif sys.platform=="darwin": subprocess.Popen(["open","-a",name])
        elif exe: subprocess.Popen([exe])
        else: return f"App not found on PATH: {name}"
        return f"Opening {name}..."
    except Exception as e: return f"Could not open {name}: {e}"
_notes=[]
def _note(text=""):
    if text: _notes.append(text)
    return f"Notes ({len(_notes)}): " + ("; ".join(_notes) if _notes else "none")
def _reminder(text="",when=""): return f"Reminder stub saved: '{text}' at {when or 'unspecified time'} (connect a scheduler to activate)."
def _web_search(query=""): return f"Web search stub for '{query}' (connect Gemini Search grounding or Grok X Search to activate)."
def default_registry():
    r=Registry()
    r.register("time",_time,"Current date and time")
    r.register("system_info",_sysinfo,"OS / machine / Python info")
    r.register("open_app",_open_app,"Open an application by name")
    r.register("note",_note,"Add/list quick notes")
    r.register("reminder",_reminder,"Reminder stub")
    r.register("web_search",_web_search,"Web search stub")
    # Risky placeholders: registered so the gate is visible; never auto-run.
    for a in ("delete","send_email","spend","trade","purchase"):
        r.register(a,lambda a=a,**k:f"{a} executed (approved).",f"{a} (approval required)")
    return r
