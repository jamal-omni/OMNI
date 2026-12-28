import os
import unittest
from unittest.mock import patch
from omni.voice import safe_sphinx

class VoiceReleaseGate(unittest.TestCase):
    def test_vulnerable_sphinx_refused(self):
        with patch("importlib.metadata.version",return_value="5.0.4"):
            self.assertFalse(safe_sphinx())
    def test_ambient_model_path_refused(self):
        with patch("importlib.metadata.version",return_value="5.1.1"), patch.dict(os.environ,{"POCKETSPHINX_PATH":"untrusted"}):
            self.assertFalse(safe_sphinx())

class NativeCommandGate(unittest.TestCase):
    def test_untrusted_launch_goes_through_registry(self):
        from omni.assistant import Omni
        with patch("omni.tools.subprocess.Popen") as launch:
            self.assertIn("not in the trusted catalog", Omni("local").handle("open notepad & harmless"))
            launch.assert_not_called()
