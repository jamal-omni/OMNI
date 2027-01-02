"""Voice regressions using synthetic audio, mock recognition and no real devices."""
import io
import json
import os
import sys
import unittest
import wave
from contextlib import ExitStack, redirect_stdout
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from omni import voice
from omni.modules import streaming_voice as streaming


def wav(rate=16000, channels=1, frames=64):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as dest:
        dest.setnchannels(channels)
        dest.setsampwidth(2)
        dest.setframerate(rate)
        dest.writeframes(b"\x02\x00" * frames * channels)
    return buffer.getvalue()


class RecordingTests(unittest.TestCase):
    def setUp(self):
        self.sr = MagicMock()
        self.rec = self.sr.Recognizer.return_value
        self.rec.listen.return_value.get_wav_data.return_value = wav()
        self.rec.recognize_sphinx.return_value = "Omni time"
        self.log = io.StringIO()
        stack = ExitStack()
        self.addCleanup(stack.close)
        for ctx in (patch.dict(sys.modules, {"speech_recognition": self.sr}),
                    patch.dict(os.environ, {}, clear=True),
                    patch.object(voice, "safe_sphinx", return_value=True),
                    patch.object(voice, "request_json", side_effect=AssertionError("network disabled")),
                    redirect_stdout(self.log)):
            stack.enter_context(ctx)

    def test_local_one_bounded_recording_releases_mic_before_decode(self):
        os.environ["OMNI_OFFLINE"] = "1"
        mic = self.sr.Microphone.return_value

        def recognize(audio, language):
            mic.__exit__.assert_called_once()
            self.assertEqual(language, "en-US")
            return "Omni time"

        self.rec.recognize_sphinx.side_effect = recognize
        self.assertEqual(voice.listen(timeout=5, phrase_time_limit=8), "Omni time")
        self.rec.listen.assert_called_once_with(mic.__enter__.return_value, timeout=5, phrase_time_limit=8)
        voice.request_json.assert_not_called()
        self.assertNotIn("Omni time", self.log.getvalue())

    def test_no_recording_for_missing_key_or_disabled_backend(self):
        for backend in ("google", "unsupported", "gemini"):
            with self.subTest(backend=backend):
                self.assertIsNone(voice.listen(backend=backend, allow_cloud=True))
                self.sr.Microphone.assert_not_called()

    def test_unusable_key_blocks_microphone_and_request(self):
        for key in ("   ", "fixture\nvalue"):
            os.environ["GEMINI_API_KEY"] = key
            self.assertIsNone(voice.listen(backend="gemini", allow_cloud=True))
            self.sr.Microphone.assert_not_called()
            voice.request_json.assert_not_called()

    def test_preflight_invalid_locale_or_model(self):
        os.environ.update(OMNI_LANGUAGE="bad locale", GEMINI_API_KEY="fixture", OMNI_GEMINI_MODEL="bad model")
        self.assertIsNone(voice.listen())
        self.assertIsNone(voice.listen(backend="gemini", allow_cloud=True))
        self.sr.Microphone.assert_not_called()

    def test_missing_runtime_consent_or_offline_blocks_cloud_microphone(self):
        os.environ["GEMINI_API_KEY"] = "fixture"
        self.assertIsNone(voice.listen(backend="gemini"))
        os.environ["OMNI_OFFLINE"] = "1"
        self.assertIsNone(voice.listen(backend="gemini", allow_cloud=True))
        voice.safe_sphinx.return_value = False
        self.assertIsNone(voice.listen())
        self.sr.Microphone.assert_not_called()

    def test_reject_unbounded_recording(self):
        for name in ("timeout", "phrase_time_limit"):
            for value in (None, True, 0, -1, float("nan"), float("inf")):
                with self.subTest(name=name, value=value):
                    with self.assertRaises(ValueError):
                        voice.listen(**{name: value})
        self.sr.Microphone.assert_not_called()

    def test_missing_library_returns_to_typing(self):
        with patch.dict(sys.modules, {"speech_recognition": None}):
            self.assertIsNone(voice.listen())
        self.sr.Microphone.assert_not_called()

    def test_recognizer_initialization_failure(self):
        self.sr.Recognizer.side_effect = OSError("fixture device name")
        self.assertIsNone(voice.listen())
        self.sr.Microphone.assert_not_called()
        self.assertNotIn("fixture device name", self.log.getvalue())

    def test_device_and_decode_failure_release_microphone(self):
        self.rec.listen.side_effect = TimeoutError()
        self.assertIsNone(voice.listen())
        self.rec.recognize_sphinx.assert_not_called()
        self.rec.listen.side_effect = None
        self.rec.recognize_sphinx.side_effect = ValueError("fixture transcript")
        self.assertIsNone(voice.listen())
        self.assertEqual(self.sr.Microphone.return_value.__exit__.call_count, 2)
        self.assertNotIn("fixture transcript", self.log.getvalue())

    def test_activated_loop_stops_after_user_quits(self):
        assistant = Mock()
        with patch("builtins.input", side_effect=["", "q"]):
            self.assertEqual(voice.voice_loop(assistant, speak_fn=Mock()), 1)
        self.rec.listen.assert_called_once()
        assistant.handle.assert_called_once_with("time")

    def test_offline_native_self_test_accepts_expected_phrase_only(self):
        self.sr.UnknownValueError = LookupError
        with (patch.dict(sys.modules, {"pyaudio": Mock()}),
              patch("importlib.metadata.version", return_value="fixture")):
            for phrase, status in [("HELLO   WORLD", 0), ("wrong", 1)]:
                self.rec.recognize_sphinx.side_effect = [LookupError(), phrase]
                with patch("builtins.open", return_value=io.BytesIO(wav())):
                    self.assertEqual(voice.native_self_test("fixture.wav"), status)
        self.sr.Microphone.assert_not_called()


class AudioTests(unittest.TestCase):
    def test_wavs_over_size_cap_after_normalization_are_not_sent(self):
        gemini = Mock(return_value="unexpected")
        clip = wav(rate=8000, frames=1024 * 1024)
        self.assertLess(len(clip), 4 * 1024 * 1024)
        self.assertIsNone(voice.transcribe_audio(
            clip, backend="gemini", env={"GEMINI_API_KEY": "fixture"},
            allow_cloud=True, gemini_fn=gemini))
        gemini.assert_not_called()

    def test_cloud_transcription_respects_limit_at_direct_entry(self):
        with patch.object(voice, "request_json", return_value={}) as request:
            self.assertIsNone(voice.transcribe_gemini(
                b"0" * (4 * 1024 * 1024 + 1),
                env={"GEMINI_API_KEY": "fixture"}, allow_cloud=True))
            request.assert_not_called()

    def test_explicit_gemini_transcription_sends_wav_once(self):
        body = {"candidates": [{"content": {"parts": [{"text": "  Omni time  "}]}}]}
        with patch.object(voice, "request_json", return_value=body) as request:
            result = voice.transcribe_audio(wav(), env={"GEMINI_API_KEY": "fixture"},
                                            backend="gemini", allow_cloud=True)
            self.assertEqual(result, "Omni time")
            request.assert_called_once()
            req, provider = request.call_args.args
            self.assertEqual(provider, "gemini")
            self.assertNotIn("fixture", req.full_url)
            inline = json.loads(req.data)["contents"][0]["parts"][1]["inline_data"]
            self.assertEqual(inline["mime_type"], "audio/wav")

    def test_transcript_only_contains_visible_speech(self):
        parts = [{"thought": True, "text": "not the command"}, {"text": "Omni "}, {"text": "time"}]
        body = {"candidates": [{"content": {"parts": parts}}]}
        with patch.object(voice, "request_json", return_value=body):
            self.assertEqual(voice.transcribe_audio(
                wav(), env={"GEMINI_API_KEY": "fixture"}, backend="gemini",
                allow_cloud=True), "Omni time")

    def test_stereo_audio_downmix_preserves_duration(self):
        with wave.open(io.BytesIO(voice.normalize_wav_bytes(wav(channels=2))), "rb") as source:
            self.assertEqual((source.getnchannels(), source.getnframes()), (1, 64))

    def test_reject_unknown_backend(self):
        with self.assertRaises(ValueError):
            voice.transcribe_audio(wav(), backend="unknown")

    def test_windows_fallback_uses_sanitized_environment(self):
        with (patch.dict(sys.modules, {"win32com": None}),
              patch.dict(os.environ, {"GEMINI_API_KEY": "fixture"}, clear=True),
              patch.object(voice.Path, "is_file", return_value=True),
              patch("subprocess.run") as run):
            self.assertTrue(voice._speak_windows("fixture reply"))
            self.assertNotIn("GEMINI_API_KEY", run.call_args.kwargs["env"])
            self.assertNotIn("fixture reply", run.call_args.args[0])
            run.side_effect = TimeoutError()
            self.assertFalse(voice._speak_windows("fixture reply"))

    def test_no_actual_speech_engine_invoked(self):
        for platform in ("win32", "linux", "darwin"):
            with (self.subTest(platform=platform), patch.object(sys, "platform", platform),
                  patch.object(voice, "_speak_windows", return_value=True),
                  patch.object(voice.Path, "is_file", return_value=True),
                  patch.object(voice.Path, "is_symlink", return_value=False),
                  patch("subprocess.run")):
                self.assertTrue(voice.speak("fixture"))
        with (patch.object(sys, "platform", "win32"), patch.object(voice, "_speak_windows", return_value=False),
              redirect_stdout(io.StringIO()) as captured):
            self.assertFalse(voice.speak("fixture"))
            self.assertIn("fixture", captured.getvalue())


class StreamingTests(unittest.IsolatedAsyncioTestCase):
    async def test_setup_failure_closes_injected_socket(self):
        ws = Mock(send=AsyncMock(side_effect=OSError("setup failed")), close=AsyncMock())
        client = streaming.GeminiLiveClient(env={"GEMINI_API_KEY": "fixture"}, allow_cloud=True,
                                           connect_fn=Mock(return_value=ws))
        with self.assertRaises(OSError):
            await client.connect()
        ws.close.assert_awaited_once()

    async def test_revoked_consent_or_offline_blocks_existing_transport(self):
        ws = Mock(send=AsyncMock())
        for env, consent in [({"OMNI_OFFLINE": "1"}, True), ({}, False)]:
            client = streaming.GeminiLiveClient(env=env, allow_cloud=consent)
            with self.assertRaises(PermissionError):
                await client.send_pcm(ws, b"\x00\x00")
            with self.assertRaises(PermissionError):
                await client.send_text(ws, "fixture")
        ws.send.assert_not_awaited()

    async def test_invalid_pcm_rejected_before_first_partial_send(self):
        client = streaming.GeminiLiveClient(env={}, allow_cloud=True)
        ws = Mock(send=AsyncMock())
        with self.assertRaises(ValueError):
            await client.send_pcm(ws, b"\x00" * 3201)
        ws.send.assert_not_awaited()

    async def test_offline_interrupt_stops_next_audio_chunk(self):
        client = streaming.GeminiLiveClient(env={}, allow_cloud=True)
        ws = Mock(send=AsyncMock(side_effect=lambda _: setattr(client, "allow_cloud", False)))
        with self.assertRaises(PermissionError):
            await client.send_pcm(ws, b"\x00" * 6400)
        ws.send.assert_awaited_once()

    async def test_no_network_transport_by_default(self):
        client = streaming.GeminiLiveClient(env={"GEMINI_API_KEY": "fixture"}, allow_cloud=True)
        with self.assertRaises(RuntimeError):
            await client.connect()
