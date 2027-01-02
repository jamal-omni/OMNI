"""Offline tests for omni.modules.streaming_voice (no network, no mic)."""
import asyncio
import base64
import json
import unittest

from omni.modules import streaming_voice as sv

KEY = {"GEMINI_API_KEY": "test-key-not-real"}


def fake_importer_ok(name):
    assert name == "websockets"
    return object()


def fake_importer_missing(name):
    raise ImportError(name)


class TestAvailability(unittest.TestCase):
    def test_no_key_no_dep(self):
        self.assertFalse(sv.is_available(env={}, importer=fake_importer_missing))
        self.assertEqual(len(sv.missing_requirements(
            env={}, importer=fake_importer_missing)), 2)

    def test_key_but_no_dep(self):
        self.assertFalse(sv.is_available(env=KEY, importer=fake_importer_missing))

    def test_dep_but_no_key(self):
        self.assertFalse(sv.is_available(env={}, importer=fake_importer_ok))

    def test_ready(self):
        self.assertTrue(sv.is_available(env=KEY, importer=fake_importer_ok))
        self.assertEqual(sv.missing_requirements(env=KEY,
                                                 importer=fake_importer_ok), [])

    def test_model_env_override_and_redaction(self):
        env = dict(KEY, OMNI_GEMINI_LIVE_MODEL="my-live-model")
        self.assertEqual(sv.get_model(env), "my-live-model")
        self.assertIn("test-key-not-real", sv.build_ws_url(env))
        self.assertNotIn("test-key-not-real", sv.redacted_url(env))
        self.assertNotIn("test-key-not-real", repr(sv.GeminiLiveClient(env=env)))
        with self.assertRaises(ValueError):
            sv.build_ws_url({})


class TestFraming(unittest.TestCase):
    def test_setup_message(self):
        msg = sv.setup_message(env=dict(KEY, OMNI_GEMINI_LIVE_MODEL="m1"),
                               voice_name="Puck")
        setup = msg["setup"]
        self.assertEqual(setup["model"], "models/m1")
        self.assertEqual(setup["generationConfig"]["responseModalities"], ["AUDIO"])
        self.assertEqual(setup["generationConfig"]["speechConfig"]
                         ["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"], "Puck")
        self.assertIn("OMNI", setup["systemInstruction"]["parts"][0]["text"])
        # Already-prefixed model names are not double-prefixed.
        self.assertEqual(sv.setup_message(model="models/m2")["setup"]["model"],
                         "models/m2")

    def test_audio_chunk_round_trip(self):
        pcm = b"\x01\x00\xff\x7f" * 100
        chunk = sv.audio_chunk_message(pcm)["realtimeInput"]["mediaChunks"][0]
        self.assertEqual(chunk["mimeType"], "audio/pcm;rate=16000")
        self.assertEqual(base64.b64decode(chunk["data"]), pcm)

    def test_audio_chunk_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            sv.audio_chunk_message(b"\x01")  # odd length: not 16-bit PCM
        with self.assertRaises(ValueError):
            sv.audio_chunk_message(b"\x01\x00", sample_rate=8000)
        with self.assertRaises(TypeError):
            sv.audio_chunk_message("not bytes")

    def test_frame_pcm_chunks_sizes(self):
        pcm = b"\x00\x00" * 4800  # 0.3 s at 16 kHz
        frames = list(sv.frame_pcm_chunks(pcm, chunk_ms=100))
        self.assertEqual(len(frames), 3)
        joined = b"".join(base64.b64decode(
            f["realtimeInput"]["mediaChunks"][0]["data"]) for f in frames)
        self.assertEqual(joined, pcm)
        self.assertEqual(list(sv.frame_pcm_chunks(b"")), [])

    def test_text_message(self):
        turn = sv.text_message("hello")["clientContent"]
        self.assertTrue(turn["turnComplete"])
        self.assertEqual(turn["turns"][0]["parts"][0]["text"], "hello")

    def test_parse_server_message(self):
        raw = json.dumps({"serverContent": {
            "modelTurn": {"parts": [{"text": "Hi "},
                                    {"inlineData": {"data": "QUJD"}}]},
            "turnComplete": True,
            "outputTranscription": {"text": "Hi there"}}})
        event = sv.parse_server_message(raw)
        self.assertEqual(event["text"], "Hi ")
        self.assertEqual(event["audio_b64"], ["QUJD"])
        self.assertTrue(event["turn_complete"])
        self.assertEqual(event["output_transcript"], "Hi there")
        self.assertTrue(sv.parse_server_message('{"setupComplete":{}}')
                        ["setup_complete"])
        junk = sv.parse_server_message("not json")
        self.assertEqual(junk["text"], "")
        self.assertFalse(junk["turn_complete"])


class FakeSocket:
    def __init__(self, incoming=()):
        self.sent = []
        self._incoming = list(incoming)

    async def send(self, data):
        self.sent.append(data)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._incoming:
            raise StopAsyncIteration
        return self._incoming.pop(0)


class TestClient(unittest.TestCase):
    def test_connect_sends_setup_then_streams(self):
        sock = FakeSocket(['{"setupComplete":{}}',
                           '{"serverContent":{"turnComplete":true}}'])
        seen_urls = []

        async def connect(url):
            seen_urls.append(url)
            return sock

        client = sv.GeminiLiveClient(env=KEY, connect_fn=connect, allow_cloud=True,
                                     importer=fake_importer_ok)

        async def run():
            ws = await client.connect()
            sent = await client.send_pcm(ws, b"\x00\x00" * 3200)  # 0.2 s
            await client.send_text(ws, "hello")
            events = [e async for e in client.events(ws)]
            return sent, events

        sent, events = asyncio.run(run())
        self.assertIn("key=test-key-not-real", seen_urls[0])
        self.assertIn("setup", json.loads(sock.sent[0]))
        self.assertEqual(sent, 2)
        self.assertIn("clientContent", json.loads(sock.sent[-1]))
        self.assertTrue(events[0]["setup_complete"])
        self.assertTrue(events[1]["turn_complete"])

    def test_connect_without_key_raises(self):
        client = sv.GeminiLiveClient(env={}, importer=fake_importer_ok, allow_cloud=True)
        with self.assertRaises(RuntimeError):
            asyncio.run(client.connect())


class TestWakeLoop(unittest.TestCase):
    def run_loop(self, heard, **kw):
        queue, dispatched, sleeps = list(heard), [], []
        count = sv.always_listening_loop(
            dispatched.append,
            listen_fn=lambda: queue.pop(0) if queue else None,
            sleep_fn=sleeps.append, poll_interval=0.01,
            max_cycles=kw.pop("max_cycles", len(heard)), **kw)
        return count, dispatched, sleeps

    def test_extract_command(self):
        self.assertEqual(sv.extract_command("Omni, open notes"), "open notes")
        self.assertEqual(sv.extract_command("hey omni what time is it"),
                         "what time is it")
        self.assertEqual(sv.extract_command("Omni"), "")
        self.assertIsNone(sv.extract_command("omnivore facts"))
        self.assertIsNone(sv.extract_command(""))
        self.assertIsNone(sv.extract_command(None))

    def test_dispatch_only_on_wake_word(self):
        count, dispatched, sleeps = self.run_loop(
            ["background chatter", "Omni, time", None, "omni: open notes"])
        self.assertEqual(count, 2)
        self.assertEqual(dispatched, ["time", "open notes"])
        self.assertEqual(len(sleeps), 3)  # between polls, not after the last

    def test_bare_wake_word_prompts(self):
        wakes = []
        count, dispatched, _ = self.run_loop(["Omni"], on_wake=lambda: wakes.append(1))
        self.assertEqual((count, dispatched, wakes), (0, [], [1]))

    def test_keyboard_interrupt_is_clean(self):
        def boom():
            raise KeyboardInterrupt
        self.assertEqual(sv.always_listening_loop(
            lambda c: None, listen_fn=boom, sleep_fn=lambda s: None), 0)

    def test_listen_failure_is_skipped(self):
        calls = []

        def flaky():
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("mic busy")
            return "Omni, time"

        dispatched = []
        count = sv.always_listening_loop(
            dispatched.append, listen_fn=flaky, sleep_fn=lambda s: None,
            max_cycles=2)
        self.assertEqual((count, dispatched), (1, ["time"]))


class TestFallback(unittest.TestCase):
    def test_fallback_when_unavailable(self):
        calls = []
        mode, result = sv.run_streaming_or_fallback(
            assistant=object(), env={}, importer=fake_importer_missing,
            fallback_fn=lambda a, **kw: calls.append(a) or 7)
        self.assertEqual((mode, result), ("fallback", 7))
        self.assertEqual(len(calls), 1)

    def test_fallback_when_no_live_runner(self):
        mode, _ = sv.run_streaming_or_fallback(
            assistant=object(), env=KEY, importer=fake_importer_ok,
            fallback_fn=lambda a, **kw: 3)
        self.assertEqual(mode, "fallback")

    def test_streaming_when_runner_supplied(self):
        mode, result = sv.run_streaming_or_fallback(
            assistant=object(), env=KEY, importer=fake_importer_ok,
            live_runner=lambda client: "live", allow_cloud=True,
            fallback_fn=lambda a, **kw: "wrong")
        self.assertEqual((mode, result), ("streaming", "live"))

    def test_streaming_failure_falls_back(self):
        def boom(client):
            raise RuntimeError("socket closed")
        mode, result = sv.run_streaming_or_fallback(
            assistant=object(), env=KEY, importer=fake_importer_ok,
            live_runner=boom, allow_cloud=True, fallback_fn=lambda a, **kw: "recovered")
        self.assertEqual((mode, result), ("fallback", "recovered"))


if __name__ == "__main__":
    unittest.main()
