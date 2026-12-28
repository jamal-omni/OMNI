"""OMNI core: instant local commands first, provider brain for the rest."""
from .providers import get_provider, Grok, Gemini
import os, re
from .tools import default_registry
from .log import log_event
SOCIAL_FINANCE=re.compile(r"\b(social|trend|trending|viral|hashtag|instagram|youtube|tiktok|twitter|channel growth|finance|financial|stock|stocks|market|markets|shares|trading|invest|investment|crypto|bitcoin|economy|inflation)\b",re.I)
SPECIALIST=("You are OMNI's social and finance specialist (Grok). Give analysis only: trends, signals, "
 "risks and options. Never guarantee predictions or profits, never place trades or spend money; "
 "any trade/purchase needs the user's explicit approval. Reply in the same language as the user. User: ")
class Omni:
    def __init__(self, provider=None, approve=None):
        self.provider=get_provider(provider); self.tools=default_registry(); self.approve=approve
        self._grok=None; self._gemini=None
    def _brain(self,text,force_specialist=False):
        if force_specialist or SOCIAL_FINANCE.search(text):
            if self._grok is None: self._grok=Grok()
            if self._grok.available(): return self._grok.chat(SPECIALIST+text)
        if self.provider.name!="local": return self.provider.chat("Reply in the same language as the user. User: "+text)
        if self._gemini is None: self._gemini=Gemini()
        if self._gemini.available(): return self._gemini.chat("Reply in the same language as the user. User: "+text)
        return self.provider.chat(text)
    def handle(self,text:str)->str:
        t=text.strip(); low=t.lower()
        log_event(f"INPUT {t}")
        if low in ("time","date","what time is it","what is the time"): out=self.tools.run("time")
        elif low in ("system info","system","pc stats","stats"): out=self.tools.run("system_info")
        elif low.startswith("open "): out=self.tools.run("open_app",name=t[5:].strip())
        elif low.startswith("note "): out=self.tools.run("note",text=t[5:].strip())
        elif low=="notes": out=self.tools.run("note")
        elif low.startswith("remind me "): out=self.tools.run("reminder",text=t[10:].strip())
        elif low.startswith("search "): out=self.tools.run("web_search",query=t[7:].strip())
        elif low.startswith(("social ","finance ")): out=self._brain(t.split(" ",1)[1],force_specialist=True)
        elif low in ("tools","help tools"):
            out="\n".join(f"- {n} [{r}] {d}" for n,r,d in self.tools.list())
        else: out=self._brain(t)
        log_event(f"OUTPUT {out[:200]}")
        return out
