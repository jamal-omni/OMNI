"""Tool registry with security gates + built-in safe tools."""
import datetime, platform, subprocess, sys, os
from pathlib import Path
from .privacy import child_env
from .security import classify, gate, Risk
class Tool:
    def __init__(self,name,fn,description=""):
        self.name=name; self.fn=fn; self.description=description; self.risk=classify(name)
class Registry:
    def __init__(self): self.tools={}
    def register(self,name,fn,description=""):
        self.tools[name]=Tool(name,fn,description); return fn
    def run(self,tool_name,approve=None,**kw):
        t=self.tools.get(tool_name)
        if not t: return f"Unknown tool: {tool_name}"
        if not gate(tool_name,approve):
            return (f"Blocked: '{tool_name}' is not allowed." if t.risk is Risk.BLOCKED
                    else f"Approval required for '{tool_name}'. Not executed.")
        return t.fn(**kw)
    def list(self): return [(t.name,t.risk.value,t.description) for t in self.tools.values()]
def _time(): return datetime.datetime.now().strftime("%A %Y-%m-%d %H:%M:%S")
def _sysinfo(): return f"{platform.system()} {platform.release()} | {platform.machine()} | Python {platform.python_version()}"
# Typed app IDs, no user-controlled arguments or PATH lookup.
def _app_catalog():
    if sys.platform.startswith("win"):
        root=Path(os.environ.get("SystemRoot", r"C:\Windows"))
        return {"notepad": root/"System32"/"notepad.exe",
                "calculator": root/"System32"/"calc.exe",
                "paint": root/"System32"/"mspaint.exe"}
    if sys.platform=="darwin":
        return {"calculator":Path("/System/Applications/Calculator.app/Contents/MacOS/Calculator"),
                "textedit":Path("/System/Applications/TextEdit.app/Contents/MacOS/TextEdit")}
    return {"calculator":Path("/usr/bin/gnome-calculator"),
            "text editor":Path("/usr/bin/gedit")}
def _open_app(name=""):
    app=_app_catalog().get(name.strip().lower())
    if not app: return "App not in the trusted catalog. Use tools for supported commands."
    try:
        if not app.is_absolute() or not app.is_file() or app.is_symlink():
            return "Trusted application is not installed."
        subprocess.Popen([str(app)], shell=False, env=child_env())
        return f"Opening {name}..."
    except (OSError, ValueError): return "Could not open the trusted application."
def _session_notes():
    """Create a private, in-memory notepad for one assistant registry."""
    notes = ()

    def note(text=""):
        nonlocal notes
        if text:
            notes = (*notes, text)
        return f"Notes ({len(notes)}): " + ("; ".join(notes) if notes else "none")

    return note
def _reminder(text="",when=""): return f"Reminder not scheduled: '{text}' at {when or 'unspecified time'} (connect a scheduler to activate)."
def _web_search(query=""): return f"Web search stub for '{query}' (connect Gemini Search grounding or Grok X Search to activate)."
def default_registry():
    r=Registry()
    r.register("time",_time,"Current date and time")
    r.register("system_info",_sysinfo,"OS / machine / Python info")
    r.register("open_app",_open_app,"Open an application by name")
    r.register("note",_session_notes(),"Add/list quick notes")
    r.register("reminder",_reminder,"Reminder stub")
    r.register("web_search",_web_search,"Web search stub")
    # Risky placeholders: registered so the gate is visible; never auto-run.
    for a in ("delete","send_email","spend","trade","purchase"):
        r.register(a,lambda a=a,**k:f"{a} is not implemented; nothing executed (approval received).",f"{a} (approval required)")
    return r
