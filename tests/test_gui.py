import importlib.util
import unittest
from unittest.mock import Mock, patch

@unittest.skipUnless(importlib.util.find_spec('tkinter'), 'optional Tk unavailable')
class GUIGates(unittest.TestCase):
    def test_voice_review_and_blocked_actions(self):
        from omni.gui import voice_preview
        self.assertEqual(voice_preview('Omni, time')[0],'time')
        for text in [None,'time','Omni','Omni send money','Omni delete file']:
            self.assertIsNone(voice_preview(text)[0])

    def test_cloud_button_needs_explicit_consent(self):
        from omni.gui import cloud_reply
        factory=Mock()
        self.assertIn('not authorized',cloud_reply('gemini','test',factory=factory))
        factory.assert_not_called()
        with patch('omni.gui.offline',return_value=True):
            self.assertIn('blocked',cloud_reply('gemini','test',consent=True,factory=factory))
            factory.assert_not_called()

    def test_cloud_answer_is_not_executed(self):
        from omni.gui import cloud_reply
        brain=Mock();brain.provider.name='gemini';brain.provider.chat.return_value='open calculator'
        with patch('omni.gui.offline',return_value=False):
            self.assertEqual(cloud_reply('gemini','test',consent=True,factory=Mock(return_value=brain)),'open calculator')
        brain.handle.assert_not_called()

    def test_local_route_denies_shell_like_target(self):
        from omni.gui import local_reply
        from omni.assistant import Omni
        with patch('omni.tools.subprocess.Popen') as launch:
            self.assertIn('not in the trusted catalog',local_reply('open notepad & harmless',Omni('local')))
            launch.assert_not_called()

    def test_windows_frozen_default_gui_and_explicit_cli(self):
        from omni.__main__ import main
        import sys
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'platform','win32'),patch('omni.gui.main',return_value=0) as gui:
            self.assertEqual(main([]),0);gui.assert_called_once()
        with patch('omni.gui.main',return_value=0) as gui:
            self.assertEqual(main(['--gui']),0);gui.assert_called_once()
        with patch('omni.gui.main') as gui,patch('builtins.input',return_value='quit'):
            self.assertEqual(main(['--cli']),0);gui.assert_not_called()
