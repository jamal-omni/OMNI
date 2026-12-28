"""Provider abstraction. Keys come ONLY from environment variables."""
import os, json, urllib.request
from .privacy import offline, request_json, model_id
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
        if model: self.model=model
    def available(self): return bool(self.key)
    def chat(self,prompt):
        if offline(): return "[OMNI offline] Cloud request blocked."
        if not self.key: return f"[{self.name}] No API key set. Set {self.env} in your environment."
        body=json.dumps({"model":self.model,"messages":[{"role":"user","content":prompt}]}).encode()
        req=urllib.request.Request(self.url,data=body,headers={"Content-Type":"application/json","Authorization":f"Bearer {self.key}"})
        try:
            data=request_json(req,self.name)
            return data["choices"][0]["message"]["content"]
        except Exception: return f"[{self.name}] Request failed (details withheld for privacy)."
class Grok(_HTTP):
    name="grok"; env="XAI_API_KEY"; url="https://api.x.ai/v1/chat/completions"; model="grok-4.3"
    def __init__(self, model=None):
        super().__init__(model or os.environ.get("OMNI_GROK_MODEL","grok-4.3"))
class OpenAI(_HTTP): name="openai"; env="OPENAI_API_KEY"; url="https://api.openai.com/v1/chat/completions"; model="gpt-4o-mini"
class Gemini(Provider):
    name="gemini"
    def __init__(self, model=None):
        self.key=os.environ.get("GEMINI_API_KEY","")
        self.model=model_id(model or os.environ.get("OMNI_GEMINI_MODEL","gemini-flash-latest"))
    def available(self): return bool(self.key)
    def chat(self,prompt):
        if offline(): return "[OMNI offline] Cloud request blocked."
        if not self.key: return "[gemini] No API key set. Set GEMINI_API_KEY in your environment."
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body=json.dumps({"contents":[{"parts":[{"text":prompt}]}]}).encode()
        req=urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","x-goog-api-key":self.key})
        try:
            data=request_json(req,self.name)
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except Exception: return "[gemini] Request failed (details withheld for privacy)."
def get_provider(name=None):
    name=(name or os.environ.get("OMNI_PROVIDER","local")).lower()
    if offline(): name="local"
    return {"gemini":Gemini,"grok":Grok,"openai":OpenAI,"local":LocalEcho}.get(name,LocalEcho)()
