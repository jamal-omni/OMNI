import json, os, unittest
from unittest.mock import Mock, patch
from omni.assistant import Omni
from omni.providers import Claude, get_provider, PLUGINS
from omni.privacy import request_json
from urllib.request import Request

class PluginTests(unittest.TestCase):
    def test_four_independent_adapters(self):
        with patch.dict(os.environ, {}, clear=True):
            for name in PLUGINS:
                p=get_provider(name,credential='fake-key')
                self.assertEqual(p.name,name)
                self.assertTrue(p.available())
                self.assertFalse(get_provider(name).available())
                self.assertEqual(dict(os.environ),{})
    def test_claude_exact_request_and_text_only(self):
        with patch.dict(os.environ, {}, clear=True), patch('omni.providers.request_json',return_value={'content':[{'type':'text','text':'open calculator'}, {'type':'thinking','thinking':'hidden'}]}) as http:
            self.assertEqual(get_provider('claude',credential='fake-key').chat('dummy'),'open calculator')
            req, provider=http.call_args.args
            self.assertEqual(provider,'claude')
            self.assertEqual(req.full_url,'https://api.anthropic.com/v1/messages')
            self.assertEqual(req.get_header('X-api-key'),'fake-key')
            self.assertNotIn('fake-key',req.data.decode())
            self.assertEqual(json.loads(req.data)['messages'],[{'role':'user','content':'dummy'}])
            self.assertEqual(json.loads(req.data)['max_tokens'],1024)
    def test_no_key_no_transport(self):
        with patch.dict(os.environ,{},clear=True), patch('omni.providers.request_json') as transport:
            self.assertIn('No API key',Claude().chat('dummy'))
            transport.assert_not_called()
    def test_offline_and_no_consent(self):
        with patch.dict(os.environ,{'OMNI_OFFLINE':'1','ANTHROPIC_API_KEY':'fake'},clear=True), patch('omni.providers.request_json') as transport:
            self.assertEqual(Omni('claude',allow_cloud=True,credential='fake').provider.name,'local')
            self.assertIn('blocked',Claude().chat('dummy'))
            transport.assert_not_called()
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(Omni('claude',credential='fake').provider.name,'local')
    def test_destination_and_error_no_fallback(self):
        with patch.dict(os.environ,{},clear=True), patch('omni.providers.request_json',side_effect=RuntimeError('SECRET')) as http:
            result=get_provider('claude',credential='fake').chat('dummy')
            self.assertNotIn('SECRET',result)
            http.assert_called_once()
            with self.assertRaises(ValueError):request_json(Request('https://other.invalid/v1/messages'),'claude',opener=Mock())
    def test_all_cloud_adapters_mocked(self):
        cases={'gemini':{'candidates':[{'content':{'parts':[{'text':'ok'}]}}]},'claude':{'content':[{'type':'text','text':'ok'}]},'grok':{'choices':[{'message':{'content':'ok'}}]},'openai':{'choices':[{'message':{'content':'ok'}}]}}
        with patch.dict(os.environ,{},clear=True):
            for name,payload in cases.items():
                with patch('omni.providers.request_json',return_value=payload) as http:
                    self.assertEqual(get_provider(name,credential='fake').chat('dummy'),'ok')
                    self.assertEqual(http.call_args.args[1],name)

@unittest.skipUnless(__import__('importlib').util.find_spec('tkinter'),'optional Tk unavailable')
class PluginGUI(unittest.TestCase):
    def fake_app(self):
        from omni.gui import Desktop
        app=Mock();app.busy=False;app.text.return_value='my draft';app.provider.get.return_value='claude';app.session_keys={}
        app.root=Mock()
        return Desktop,app
    def test_no_key_and_canceled_are_not_sent(self):
        from omni.gui import Desktop
        _,app=self.fake_app()
        with patch.dict(os.environ,{},clear=True),patch('omni.gui.messagebox.askyesno') as confirm:
            Desktop.send_cloud(app)
            confirm.assert_not_called();app.start.assert_not_called();app.fill.assert_not_called()
        app.session_keys={'claude':'fake'}
        with patch.dict(os.environ,{},clear=True),patch('omni.gui.messagebox.askyesno',return_value=False):
            Desktop.send_cloud(app)
            app.start.assert_not_called();app.fill.assert_not_called()
    def test_consent_keeps_draft_and_selected_adapter(self):
        Desktop,app=self.fake_app();app.session_keys={'claude':'fake'}
        with patch.dict(os.environ,{},clear=True),patch('omni.gui.messagebox.askyesno',return_value=True),patch('omni.gui.cloud_reply',return_value='response') as answer:
            Desktop.send_cloud(app)
            app.fill.assert_not_called()
            job=app.start.call_args.args[1]
            self.assertEqual(job(),'response')
            answer.assert_called_once_with('claude','my draft',consent=True,credential='fake')
