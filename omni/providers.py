"""Provider abstraction. Keys come from environment variables or an explicitly supplied session credential."""
import os, json, urllib.request
from .privacy import offline, request_json, model_id


def valid_api_key(value):
    """Accept only a single visible ASCII token suitable for an HTTP header."""
    return (isinstance(value, str) and 0 < len(value) < 4096
            and all("!" <= char <= "~" for char in value))


def _reply_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing provider text")
    return value


class Provider:
    name="local"
    def chat(self, prompt:str)->str: raise NotImplementedError
class LocalEcho(Provider):
    name="local"
    def chat(self,prompt): return f"[OMNI local] I heard: {prompt}"
class _HTTP(Provider):
    env=""; url=""; model=""
    def __init__(self, model=None):
        self.key=os.environ.get(self.env,"")
        self.model=model_id(model or self.model)
    def available(self): return valid_api_key(self.key)
    def chat(self,prompt):
        if offline(): return "[OMNI offline] Cloud request blocked."
        if not self.available(): return f"[{self.name}] No API key set or invalid key. Check {self.env}."
        body=json.dumps({"model":self.model,"messages":[{"role":"user","content":prompt}]}).encode()
        req=urllib.request.Request(self.url,data=body,headers={"Content-Type":"application/json","Authorization":f"Bearer {self.key}"})
        try:
            data=request_json(req,self.name)
            return _reply_text(data["choices"][0]["message"]["content"])
        except Exception: return f"[{self.name}] Request failed (details withheld for privacy)."
class Grok(_HTTP):
    name="grok"; env="XAI_API_KEY"; url="https://api.x.ai/v1/chat/completions"; model="grok-4.3"
    def __init__(self, model=None):
        super().__init__(model or os.environ.get("OMNI_GROK_MODEL","grok-4.3"))
class OpenAI(_HTTP):
    name="openai"; env="OPENAI_API_KEY"; url="https://api.openai.com/v1/chat/completions"; model="gpt-4o-mini"
    def __init__(self, model=None):
        super().__init__(model or os.environ.get("OMNI_OPENAI_MODEL",self.model))
class Gemini(Provider):
    name="gemini"
    def __init__(self, model=None):
        self.key=os.environ.get("GEMINI_API_KEY","")
        self.model=model_id(model or os.environ.get("OMNI_GEMINI_MODEL","gemini-flash-latest"))
    def available(self): return valid_api_key(self.key)
    def chat(self,prompt):
        if offline(): return "[OMNI offline] Cloud request blocked."
        if not self.available(): return "[gemini] No API key set or invalid key. Check GEMINI_API_KEY."
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body=json.dumps({"contents":[{"parts":[{"text":prompt}]}]}).encode()
        req=urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","x-goog-api-key":self.key})
        try:
            data=request_json(req,self.name)
            parts = data["candidates"][0]["content"]["parts"]
            return _reply_text("".join(part["text"] for part in parts
                                       if "text" in part and not part.get("thought")))
        except Exception: return "[gemini] Request failed (details withheld for privacy)."
class Claude(Provider):
    name="claude"
    def __init__(self, model=None):
        self.key=os.environ.get("ANTHROPIC_API_KEY","")
        self.model=model_id(model or os.environ.get("OMNI_CLAUDE_MODEL","claude-haiku-5-5"))
    def available(self): return valid_api_key(self.key)
    def chat(self,prompt):
        if offline(): return "[OMNI offline] Cloud request blocked."
        if not self.available(): return "[claude] No API key set or invalid key. Check ANTHROPIC_API_KEY."
        try:
            body=json.dumps({"model":self.model,"max_tokens":1024,"messages":[{"role":"user","content":prompt}]}).encode()
            req=urllib.request.Request("https://api.anthropic.com/v1/messages",data=body,headers={"Content-Type":"application/json","x-api-key":self.key,"anthropic-version":"2026-10-21"})
            data=request_json(req,self.name)
            text="\n".join(block["text"] for block in data["content"] if block.get("type")=="text")
            return _reply_text(text)
        except Exception: return "[claude] Request failed (details withheld for privacy)."

# Built-in adapters, not executable third-party code. No dynamic imports.
PLUGINS = {
    "gemini": ("Gemini", "GEMINI_API_KEY", "https://aistudio.google.com/apikey", "OMNI_GEMINI_MODEL"),
    "claude": ("Claude", "ANTHROPIC_API_KEY", "https://platform.claude.com/", "OMNI_CLAUDE_MODEL"),
    "grok": ("Grok", "XAI_API_KEY", "https://console.x.ai/", "OMNI_GROK_MODEL"),
    "openai": ("ChatGPT / OpenAI API", "OPENAI_API_KEY", "https://platform.openai.com/api-keys", "OMNI_OPENAI_MODEL"),
}
def get_provider(name=None, *, credential=None):
    name=(name or os.environ.get("OMNI_PROVIDER","local")).lower()
    if offline(): name="local"
    provider={"gemini":Gemini,"claude":Claude,"grok":Grok,"openai":OpenAI,"local":LocalEcho}.get(name,LocalEcho)()
    if name in PLUGINS and credential is not None:
        provider.key=credential
    return provider
