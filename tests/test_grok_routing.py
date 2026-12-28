import os, unittest
from unittest.mock import patch
from omni.assistant import Omni
from omni.providers import Grok
class Fake:
    def __init__(self,tag): self.tag=tag; self.name=tag; self.prompts=[]
    def available(self): return True
    def chat(self,p): self.prompts.append(p); return self.tag
class T(unittest.TestCase):
    def make(self, provider):
        o=Omni(provider=provider, allow_cloud=True)
        o.provider=Fake(provider)
        return o
    def test_stock_routes_selected_grok(self):
        o=self.make("grok")
        self.assertEqual(o.handle("what is happening in the stock market?"),"grok")
        self.assertIn("analysis only",o.provider.prompts[0])
    def test_social_does_not_switch_provider(self):
        o=self.make("gemini")
        self.assertEqual(o.handle("social grow my channel"),"gemini")
    def test_general_routes_selected_gemini(self):
        o=self.make("gemini")
        self.assertEqual(o.handle("tell me a joke"),"gemini")
    def test_no_consent_stays_local(self):
        self.assertEqual(Omni(provider="gemini").provider.name,"local")
    def test_grok_model_env(self):
        with patch.dict(os.environ,{"OMNI_GROK_MODEL":"grok-4.20-0309-non-reasoning"}):
            self.assertEqual(Grok().model,"grok-4.20-0309-non-reasoning")
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(Grok().model,"grok-4.3"); self.assertFalse(Grok().available())
if __name__=="__main__": unittest.main()
