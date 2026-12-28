"""OMNI core: instant local commands first, provider brain for the rest."""
from .providers import get_provider
from .tools import default_registry
from .log import log_event
class Omni:
    def __init__(self, provider=None, approve=None):
        self.provider=get_provider(provider); self.tools=default_registry(); self.approve=approve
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
        elif low in ("tools","help tools"):
            out="\n".join(f"- {n} [{r}] {d}" for n,r,d in self.tools.list())
        else: out=self.provider.chat("Reply in the same language as the user. User: "+t)
        log_event(f"OUTPUT {out[:200]}")
        return out
