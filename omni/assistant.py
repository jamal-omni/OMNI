"""OMNI core: instant local commands first, provider brain for the rest."""
from .providers import get_provider
import re
from .tools import default_registry
from .log import log_event
SOCIAL_FINANCE=re.compile(r"\b(social|trend|trending|viral|hashtag|instagram|youtube|tiktok|twitter|channel growth|finance|financial|stock|stocks|market|markets|shares|trading|invest|investment|crypto|bitcoin|economy|inflation)\b",re.I)
SPECIALIST=("You are OMNI's social and finance specialist (Grok). Give analysis only: trends, signals, "
 "risks and options. Never guarantee predictions or profits, never place trades or spend money; "
 "any trade/purchase needs the user's explicit approval. Reply in the same language as the user. User: ")
class Omni:
    def __init__(self, provider=None, approve=None, *, allow_cloud=False, credential=None):
        from .privacy import offline
        self.provider=get_provider(provider, credential=credential) if credential is not None and allow_cloud else get_provider(provider); self.tools=default_registry(); self.approve=approve
        self.allow_cloud=bool(allow_cloud and not offline() and self.provider.name!="local")
        if not self.allow_cloud: self.provider=get_provider("local")
    def _brain(self,text,force_specialist=False):
        if self.provider.name=="local": return self.provider.chat(text)
        prompt= SPECIALIST if self.provider.name=="grok" and (force_specialist or SOCIAL_FINANCE.search(text)) else "Reply in the same language as the user. User: "
        return self.provider.chat(prompt+text)
    def handle(self,text:str)->str:
        t=text.strip(); low=t.lower()
        if not t: return "Enter a command."
        if len(t)>32000: return "Command too long."
        if low in ("time","date","what time is it","what is the time"): out=self.tools.run("time")
        elif low in ("system info","system","pc stats","stats"): out=self.tools.run("system_info")
        elif low.startswith("open "): out=self.tools.run("open_app",approve=self.approve,name=t[5:].strip())
        elif low.startswith("note "): out=self.tools.run("note",text=t[5:].strip())
        elif low=="notes": out=self.tools.run("note")
        elif low.startswith("remind me "): out=self.tools.run("reminder",text=t[10:].strip())
        elif low.startswith("search "): out=self.tools.run("web_search",query=t[7:].strip())
        elif low.startswith(("social ","finance ")): out=self._brain(t.split(" ",1)[1],force_specialist=True)
        elif low in ("tools","help tools"):
            out="\n".join(f"- {n} [{r}] {d}" for n,r,d in self.tools.list())
        else: out=self._brain(t)
        log_event("command_completed", capability="assistant")
        return out
