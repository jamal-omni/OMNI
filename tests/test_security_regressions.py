"""Regression probes for the independent security audit; never use real keys."""
import asyncio
import io
import os
from pathlib import Path
import ssl
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request

from omni.assistant import Omni
from omni.privacy import request_json, NoRedirect, child_env
from omni.providers import Gemini, Grok, OpenAI
from omni.security import Risk, classify
from omni.tools import Registry, _open_app
from omni.voice import transcribe_audio, voice_loop
from omni.log import log_event
from omni.storage import write_json, read_json
from omni.modules.email_routines import DraftReply, send
from omni.modules.streaming_voice import GeminiLiveClient

KEYS={"GEMINI_API_KEY":"fake-test-key","XAI_API_KEY":"fake-xai",
      "OPENAI_API_KEY":"fake-openai","OMNI_PROVIDER":"gemini"}

class PrivacyTests(unittest.TestCase):
    def test_local_never_egresses_with_keys(self):
        with patch.dict(os.environ,KEYS,clear=True), patch("socket.socket",side_effect=AssertionError("socket forbidden")), patch("socket.getaddrinfo",side_effect=AssertionError("DNS forbidden")):
            o=Omni("local",allow_cloud=True)
            for prompt in ("hello","stock market","social trends","finance markets"):
                self.assertIn("[OMNI local]",o.handle(prompt))
            self.assertEqual(Omni().provider.name,"local")
    def test_offline_transport_blocks_cloud(self):
        with patch.dict(os.environ,{**KEYS,"OMNI_OFFLINE":"1"},clear=True), patch("urllib.request.build_opener") as connect:
            for provider in (Gemini(),Grok(),OpenAI()):
                self.assertIn("blocked",provider.chat("private"))
            self.assertEqual(Omni("gemini",allow_cloud=True).provider.name,"local")
            with self.assertRaises(PermissionError):
                request_json(Request("https://api.x.ai/test"),"grok")
            connect.assert_not_called()
    def test_request_refuses_wrong_origin_and_redirect(self):
        with patch.dict(os.environ,{},clear=True):
            for url in ("https://evil.example/test","http://api.x.ai/test","https://api.x.ai:444/test"):
                with self.assertRaises(ValueError):
                    request_json(Request(url),"grok")
            with self.assertRaises(ValueError):
                NoRedirect().redirect_request(Request("https://api.x.ai"),None,302,"",{},"https://evil.example")
    def test_error_does_not_expose_key(self):
        with patch.dict(os.environ,KEYS,clear=True), patch("omni.providers.request_json",side_effect=ValueError(KEYS["GEMINI_API_KEY"])):
            self.assertNotIn(KEYS["GEMINI_API_KEY"],Gemini().chat("private"))
    def test_environment_excludes_keys(self):
        with patch.dict(os.environ,{**KEYS,"SMTP_PASSWORD":"secret","PATH":"/untrusted"},clear=True):
            self.assertFalse(set(KEYS)&set(child_env()))
            self.assertNotIn("SMTP_PASSWORD",child_env())
            self.assertNotIn("PATH",child_env())
    def test_voice_no_cloud_without_explicit_consent(self):
        gem,google=Mock(),Mock()
        self.assertIsNone(transcribe_audio(b"",env=KEYS,backend="gemini",gemini_fn=gem,google_fn=google))
        self.assertIsNone(transcribe_audio(b"",env={**KEYS,"OMNI_OFFLINE":"1"},backend="google",allow_cloud=True,google_fn=google))
        gem.assert_not_called(); google.assert_not_called()
    def test_mute_and_unwoken_speech_do_not_dispatch(self):
        assistant=Mock()
        listen=Mock(return_value="Omni time")
        voice_loop(assistant,listen_fn=listen,speak_fn=Mock(),activate_fn=lambda:False,max_turns=2)
        listen.assert_not_called(); assistant.handle.assert_not_called()
        voice_loop(assistant,listen_fn=lambda:"background speech",speak_fn=Mock(),max_turns=1)
        assistant.handle.assert_not_called()

class ActionTests(unittest.TestCase):
    def test_untrusted_app_not_executed(self):
        with patch("omni.tools.subprocess.Popen") as launch:
            for name in ("cmd","powershell","notepad && harmless","https://example.test","../notepad","notepad.exe"):
                self.assertIn("not in",_open_app(name))
            launch.assert_not_called()
    def test_trusted_app_direct_fixed_call(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"notepad.exe"; p.touch()
            with patch("omni.tools._app_catalog",return_value={"notepad":p}),patch("omni.tools.subprocess.Popen") as launch:
                self.assertIn("Opening",_open_app("notepad"))
                launch.assert_called_once_with([str(p)],shell=False,env=child_env())
    def test_unknown_registry_tool_blocked(self):
        f=Mock(); r=Registry(); r.register("novel_sensitive_action",f)
        self.assertEqual(classify("novel_sensitive_action"),Risk.BLOCKED)
        self.assertIn("Blocked",r.run("novel_sensitive_action",approve=lambda _:True)); f.assert_not_called()
    def test_smtp_rejects_boolean_and_plaintext(self):
        factory=Mock()
        cfg={"host":"smtp.example.test","from":"a@example.test","smtp_factory":factory}
        draft=DraftReply("b@example.test","subject","body")
        self.assertEqual(send(draft,True,cfg)["status"],"blocked")
        self.assertEqual(send(draft,lambda _:True,{**cfg,"use_tls":False})["status"],"blocked")
        factory.assert_not_called()
    def test_smtp_tls_failure_never_sends_credentials(self):
        smtp=Mock(); smtp.starttls.side_effect=ssl.SSLError("test")
        context=Mock(); context.__enter__=Mock(return_value=smtp); context.__exit__=Mock(return_value=False)
        cfg={"host":"smtp.example.test","from":"a@example.test","smtp_factory":Mock(return_value=context),"username":"fake","password":"fake"}
        self.assertEqual(send(DraftReply("b@example.test","subject","body"),lambda _:True,cfg)["status"],"failed")
        smtp.login.assert_not_called(); smtp.send_message.assert_not_called()

class StorageTests(unittest.TestCase):
    def test_metadata_has_no_content_and_private_mode(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"private"/"activity.jsonl"
            self.assertIsNone(log_event("INPUT private\nforged event", path=p))
            self.assertFalse(p.exists())
            self.assertEqual(log_event("command_completed",path=p),str(p))
            self.assertNotIn("private",p.read_text())
            if os.name!="nt": self.assertEqual(p.stat().st_mode&0o777,0o600)
    def test_storage_atomic_private_and_refuses_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"private"/"data.json"
            write_json(p,{"items":[1]})
            self.assertEqual(read_json(p),{"items":[1]})
            if os.name!="nt":
                self.assertEqual(p.stat().st_mode&0o777,0o600)
                link=p.with_name("link"); link.symlink_to(p)
                with self.assertRaises(ValueError): write_json(link,{"items":[]})
                self.assertEqual(read_json(p),{"items":[1]})
    def test_live_consent_and_general_awaitable(self):
        class Sock:
            async def send(self, msg): pass
        async def connected(): return Sock()
        class Awaitable:
            def __await__(self): return connected().__await__()
        connect=Mock(return_value=Awaitable())
        with self.assertRaises(PermissionError):
            asyncio.run(GeminiLiveClient(env=KEYS,connect_fn=connect).connect())
        connect.assert_not_called()
        sock=asyncio.run(GeminiLiveClient(env=KEYS,connect_fn=connect,allow_cloud=True).connect())
        self.assertIsInstance(sock,Sock)
