import os, unittest
os.environ.pop("GEMINI_API_KEY", None); os.environ.pop("XAI_API_KEY", None)
from omni.assistant import Omni
from omni.voice import is_wake_word, strip_wake_word, speak, voice_loop

class TestWakeWord(unittest.TestCase):
    def test_detect(self):
        self.assertTrue(is_wake_word("Omni, open notepad"))
        self.assertTrue(is_wake_word("omni what time is it"))
        self.assertFalse(is_wake_word("open notepad"))
        self.assertFalse(is_wake_word("omnivore facts"))
        self.assertFalse(is_wake_word(""))
        self.assertFalse(is_wake_word(None))
    def test_strip(self):
        self.assertEqual(strip_wake_word("Omni, open notepad"), "open notepad")
        self.assertEqual(strip_wake_word("omni: time"), "time")
        self.assertEqual(strip_wake_word("time"), "time")
        self.assertEqual(strip_wake_word("Omni"), "")

class TestSpeak(unittest.TestCase):
    def test_runner(self):
        heard = []
        self.assertTrue(speak("hello", _runner=lambda t: heard.append(t) or True))
        self.assertEqual(heard, ["hello"])
        self.assertFalse(speak("", _runner=lambda t: True))
    def test_fallback_no_engine(self):
        # Force the no-engine path: runner reports failure -> speak returns
        # runner result; empty text never speaks.
        self.assertFalse(speak("hi", _runner=lambda t: False))

def fake_loop(commands, confirm=None):
    spoken, queue = [], list(commands)
    handled = voice_loop(
        Omni(provider="local"),
        listen_fn=lambda: queue.pop(0) if queue else None,
        speak_fn=lambda t: spoken.append(t) or True,
        confirm_fn=confirm,
        max_turns=len(commands))
    return handled, spoken

class TestVoiceLoop(unittest.TestCase):
    def test_wake_and_command(self):
        handled, spoken = fake_loop(["Omni, time"])
        self.assertEqual(handled, 1)
        self.assertTrue(any("20" in s for s in spoken))  # spoken date/time reply
    def test_risky_needs_approval_denied(self):
        handled, spoken = fake_loop(["Omni, delete everything"],
                                    confirm=lambda a: "no")
        self.assertEqual(handled, 1)
        self.assertTrue(any("Cancelled" in s for s in spoken))
    def test_risky_approved(self):
        handled, spoken = fake_loop(["Omni, trade now"],
                                    confirm=lambda a: "yes")
        self.assertEqual(handled, 1)
        self.assertFalse(any("Cancelled" in s for s in spoken))
    def test_quit(self):
        handled, spoken = fake_loop(["Omni, goodbye", "Omni, time"])
        self.assertTrue(any("Goodbye" in s for s in spoken))

if __name__ == "__main__":
    unittest.main()
