import os, unittest
os.environ.pop("GEMINI_API_KEY",None); os.environ.pop("XAI_API_KEY",None)
from omni.assistant import Omni
from omni.security import classify, gate, Risk
from omni.tools import default_registry
from omni.providers import get_provider
class TestSecurity(unittest.TestCase):
    def test_safe(self): self.assertIs(classify("open_app"),Risk.SAFE)
    def test_approval(self):
        for a in ("delete","send_email","spend","trade","purchase"):
            self.assertIs(classify(a),Risk.APPROVAL); self.assertFalse(gate(a)); self.assertTrue(gate(a,lambda x:True))
    def test_blocked(self): self.assertFalse(gate("evade_anti_cheat",lambda x:True))
class TestTools(unittest.TestCase):
    def test_time_and_sysinfo(self):
        r=default_registry(); self.assertTrue(r.run("time")); self.assertIn("Python",r.run("system_info"))
    def test_risky_not_auto_run(self):
        r=default_registry(); self.assertIn("Approval required",r.run("trade"))
        self.assertIn("nothing executed",r.run("trade",approve=lambda x:True))
    def test_unknown(self): self.assertIn("Unknown",default_registry().run("nope"))
class TestAssistant(unittest.TestCase):
    def test_instant_commands(self):
        o=Omni(provider="local"); self.assertTrue(o.handle("time")); self.assertIn("Python",o.handle("system info"))
    def test_local_fallback(self): self.assertIn("local",Omni(provider="local").handle("hello there"))
    def test_provider_no_key(self): self.assertIn("No API key",get_provider("grok").chat("hi"))
if __name__=="__main__": unittest.main()
