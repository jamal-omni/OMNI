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
    def test_voice_cannot_approve(self):
        handled, spoken = fake_loop(["Omni, trade now"],
                                    confirm=lambda a: "yes")
        self.assertEqual(handled, 1)
        self.assertTrue(any("Cancelled" in s for s in spoken))
    def test_quit(self):
        handled, spoken = fake_loop(["Omni, goodbye", "Omni, time"])
        self.assertTrue(any("Goodbye" in s for s in spoken))

if __name__ == "__main__":
    unittest.main()

import array, io, wave
from omni.voice import configure_recognizer, normalize_wav_bytes, transcribe_audio

def make_wav(samples, rate=44100):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(array.array('h', samples).tobytes())
    return buf.getvalue()

def wav_peak_rate(data):
    with wave.open(io.BytesIO(data), 'rb') as w:
        rate = w.getframerate(); frames = w.readframes(w.getnframes())
    s = array.array('h'); s.frombytes(frames)
    return max(abs(x) for x in s), rate

class TestImprovedListening(unittest.TestCase):
    def test_gain_normalization_quiet(self):
        peak, _ = wav_peak_rate(normalize_wav_bytes(make_wav([100, -500, 9000, 200]*50)))
        self.assertGreater(peak, 20000); self.assertLessEqual(peak, 28000)
    def test_gain_capped(self):
        peak, _ = wav_peak_rate(normalize_wav_bytes(make_wav([10, -20]*100)))
        self.assertLessEqual(peak, 240)  # max_gain 12x
    def test_8khz_headset_upsampled(self):
        peak, rate = wav_peak_rate(normalize_wav_bytes(make_wav([500, -500]*400, rate=8000)))
        self.assertEqual(rate, 16000); self.assertGreater(peak, 500)
    def test_threshold_config(self):
        class R: pass
        r = configure_recognizer(R())
        self.assertEqual(r.energy_threshold, 150)
        self.assertTrue(r.dynamic_energy_threshold)
    def test_gemini_first_when_key(self):
        calls = []
        text = transcribe_audio(make_wav([100]*100), env={'GEMINI_API_KEY': 'x'}, backend='gemini', allow_cloud=True,
            gemini_fn=lambda wav, env=None: calls.append('gemini') or 'omni time',
            google_fn=lambda wav: calls.append('google') or 'wrong')
        self.assertEqual(text, 'omni time'); self.assertEqual(calls, ['gemini'])
    def test_google_explicit_selection_disabled(self):
        text = transcribe_audio(make_wav([100]*100), env={}, backend='google', allow_cloud=True,
            gemini_fn=lambda wav, env=None: 'wrong',
            google_fn=lambda wav: 'omni time')
        self.assertIsNone(text)
    def test_gemini_failure_does_not_fall_back(self):
        def boom(wav, env=None): raise RuntimeError('down')
        text = transcribe_audio(make_wav([100]*100), env={'GEMINI_API_KEY': 'x'}, backend='gemini', allow_cloud=True,
            gemini_fn=boom, google_fn=lambda wav: 'fallback ok')
        self.assertIsNone(text)

from omni.voice import get_language, detect_language, TRANSCRIBE_PROMPT
class TestMultilingual(unittest.TestCase):
    def test_language_config(self):
        self.assertEqual(get_language({}), 'auto')
        self.assertEqual(get_language({'OMNI_LANGUAGE': 'ur-PK'}), 'ur-PK')
        self.assertEqual(get_language({'OMNI_LANGUAGE': 'ar-SA'}), 'ar-SA')
    def test_detect(self):
        self.assertEqual(detect_language('what time is it'), 'en-US')
        self.assertEqual(detect_language('وقت کیا ہے'), 'ur-PK')
        self.assertEqual(detect_language('كم الساعة'), 'ar-SA')
    def test_prompt_autodetect_no_translate(self):
        self.assertIn('auto-detect', TRANSCRIBE_PROMPT)
        self.assertIn('Do not translate', TRANSCRIBE_PROMPT)
    def test_legacy_google_backend_disabled(self):
        seen = []
        class FakeRec:
            def recognize_google(self, audio, language=None):
                seen.append(language); return 'ok'
        class FakeSR:
            class AudioData:
                def __init__(self, *a): pass
        text = transcribe_audio(make_wav([100]*100), recognizer=FakeRec(),
                                sr_module=FakeSR, env={'OMNI_LANGUAGE': 'ur-PK'}, backend='google', allow_cloud=True)
        self.assertIsNone(text); self.assertEqual(seen, [])
