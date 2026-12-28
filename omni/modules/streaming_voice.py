"""OMNI streaming voice: Gemini Live websocket client + wake-word loop.

What this is
------------
* A small, dependency-optional client *structure* for the Gemini Live
  (BidiGenerateContent) websocket API: setup message, 16 kHz 16-bit PCM
  audio framing (base64 ``realtimeInput`` chunks), text turns, and
  defensive parsing of server messages.
* An always-listening wake-word loop that polls an injectable ``listen``
  callable, detects "omni", and dispatches the following command.
* A fallback path to the existing turn-based loop in ``omni.voice``
  whenever streaming is unavailable or fails.

Honest limits
-------------
* NOT live-tested against Google's servers from this codebase: the wire
  shapes follow the documented Gemini Live protocol, but model names and
  fields change -- set ``OMNI_GEMINI_LIVE_MODEL`` to a current Live model
  and verify against Google's docs before relying on it.
* Microphone capture / speaker playback of the streamed audio are NOT
  wired here (that needs PyAudio or similar, deliberately optional).
  ``run_streaming_or_fallback`` therefore only streams when the caller
  supplies a ``live_runner`` that owns capture/playback; otherwise it
  falls back to ``omni.voice.voice_loop``.
* The API key comes only from the ``GEMINI_API_KEY`` environment
  variable. It is placed in the websocket URL query (as the API
  requires), so that URL must never be logged -- see ``redacted_url``.
* Wake-word detection here is transcript-based polling, not a dedicated
  low-power wake-word engine; it inherits the accuracy/latency of
  whatever ``listen`` callable is injected (default: ``omni.voice.listen``).
"""
import asyncio
import base64
import importlib
import json
import os
import re
import time

WAKE_WORD = "omni"
SAMPLE_RATE = 16000  # Gemini Live expects 16 kHz PCM input.
DEFAULT_LIVE_MODEL = "gemini-2.0-flash-live-001"  # override via env; names change.
WS_ENDPOINT = ("wss://generativelanguage.googleapis.com/ws/"
               "google.ai.generativelanguage.v1beta."
               "GenerativeService.BidiGenerateContent")
DEFAULT_SYSTEM_INSTRUCTION = (
    "You are OMNI (One Mind, Many Instruments), a concise voice assistant. "
    "Reply briefly and naturally. Never claim a risky action (delete, send, "
    "spend, trade, purchase) is done without explicit user approval.")
INSTALL_HINT = ("Streaming voice needs the optional 'websockets' package "
                "(pip install websockets) and GEMINI_API_KEY set in the "
                "environment. Falling back to the standard voice loop.")


def _env(env):
    return os.environ if env is None else env


def get_api_key(env=None):
    return (_env(env).get("GEMINI_API_KEY") or "").strip()


def get_model(env=None, model=None):
    return (model or _env(env).get("OMNI_GEMINI_LIVE_MODEL")
            or DEFAULT_LIVE_MODEL).strip()


def _websockets_available(importer=None):
    try:
        (importer or importlib.import_module)("websockets")
        return True
    except Exception:
        return False


def missing_requirements(env=None, importer=None):
    """Human-readable list of what's missing for streaming (empty = ready)."""
    missing = []
    if not get_api_key(env):
        missing.append("GEMINI_API_KEY is not set")
    if not _websockets_available(importer):
        missing.append("optional 'websockets' package is not installed "
                       "(pip install websockets)")
    return missing


def is_available(env=None, importer=None):
    """True only if a key is set AND the optional websockets dep imports."""
    return not missing_requirements(env=env, importer=importer)


def build_ws_url(env=None):
    """Websocket URL including the key. Never log the return value."""
    key = get_api_key(env)
    if not key:
        raise ValueError("GEMINI_API_KEY is not set")
    return f"{WS_ENDPOINT}?key={key}"


def redacted_url(env=None):
    return f"{WS_ENDPOINT}?key=<redacted>"


def setup_message(model=None, env=None, system_instruction=None,
                  response_modalities=("AUDIO",), voice_name=None):
    """First message sent after connecting: model + generation config."""
    name = get_model(env, model)
    if not name.startswith("models/"):
        name = f"models/{name}"
    generation = {"responseModalities": list(response_modalities)}
    if voice_name:
        generation["speechConfig"] = {"voiceConfig": {
            "prebuiltVoiceConfig": {"voiceName": voice_name}}}
    return {"setup": {
        "model": name,
        "generationConfig": generation,
        "systemInstruction": {"parts": [
            {"text": system_instruction or DEFAULT_SYSTEM_INSTRUCTION}]},
    }}


def audio_chunk_message(pcm_bytes, sample_rate=SAMPLE_RATE):
    """Frame raw 16-bit mono PCM as one base64 realtimeInput chunk."""
    if not isinstance(pcm_bytes, (bytes, bytearray, memoryview)):
        raise TypeError("pcm_bytes must be bytes-like raw PCM")
    data = bytes(pcm_bytes)
    if len(data) % 2:
        raise ValueError("16-bit PCM must have an even byte length")
    if sample_rate != SAMPLE_RATE:
        raise ValueError(f"Gemini Live input must be {SAMPLE_RATE} Hz PCM; "
                         f"resample {sample_rate} Hz audio before framing")
    return {"realtimeInput": {"mediaChunks": [{
        "mimeType": f"audio/pcm;rate={sample_rate}",
        "data": base64.b64encode(data).decode("ascii"),
    }]}}


def frame_pcm_chunks(pcm_bytes, chunk_ms=100, sample_rate=SAMPLE_RATE):
    """Yield audio_chunk_message dicts of ~chunk_ms each (last may be short)."""
    if chunk_ms <= 0:
        raise ValueError("chunk_ms must be positive")
    step = int(sample_rate * 2 * chunk_ms / 1000)  # 16-bit mono = 2 bytes/sample
    step -= step % 2
    data = bytes(pcm_bytes)
    for start in range(0, len(data), step):
        yield audio_chunk_message(data[start:start + step], sample_rate)


def text_message(text):
    """A typed user turn (also useful to prime/test a live session)."""
    return {"clientContent": {
        "turns": [{"role": "user", "parts": [{"text": str(text)}]}],
        "turnComplete": True}}


def parse_server_message(raw):
    """Normalize one server frame to a plain dict; never raises on shape.

    Returns keys: setup_complete, turn_complete, interrupted, text,
    audio_b64 (list of base64 PCM chunks, typically 24 kHz output),
    input_transcript, output_transcript, raw (the decoded object).
    """
    try:
        msg = json.loads(raw) if isinstance(raw, (str, bytes)) else dict(raw)
    except Exception:
        return {"setup_complete": False, "turn_complete": False,
                "interrupted": False, "text": "", "audio_b64": [],
                "input_transcript": "", "output_transcript": "", "raw": raw}
    content = msg.get("serverContent") or {}
    texts, audio = [], []
    for part in ((content.get("modelTurn") or {}).get("parts") or []):
        if part.get("text"):
            texts.append(part["text"])
        inline = part.get("inlineData") or part.get("inline_data") or {}
        if inline.get("data"):
            audio.append(inline["data"])
    return {
        "setup_complete": "setupComplete" in msg,
        "turn_complete": bool(content.get("turnComplete")),
        "interrupted": bool(content.get("interrupted")),
        "text": "".join(texts),
        "audio_b64": audio,
        "input_transcript": (content.get("inputTranscription") or {}).get("text", ""),
        "output_transcript": (content.get("outputTranscription") or {}).get("text", ""),
        "raw": msg,
    }


class GeminiLiveClient:
    """Minimal async Gemini Live client. ``connect_fn`` is injectable for
    tests: an async callable(url) -> websocket-like object with
    ``send(str)``, ``recv()`` and async iteration / ``close()``."""

    def __init__(self, env=None, model=None, system_instruction=None,
                 connect_fn=None, importer=None):
        self._env = env
        self.model = get_model(env, model)
        self.system_instruction = system_instruction
        self._connect_fn = connect_fn
        self._importer = importer

    def __repr__(self):  # never leak the key
        return f"GeminiLiveClient(model={self.model!r}, url={redacted_url()!r})"

    def is_available(self):
        return is_available(env=self._env, importer=self._importer)

    def missing_requirements(self):
        return missing_requirements(env=self._env, importer=self._importer)

    async def connect(self):
        """Open the websocket and send the setup message; returns the socket."""
        missing = self.missing_requirements()
        if missing and self._connect_fn is None:
            raise RuntimeError("Gemini Live unavailable: " + "; ".join(missing))
        if not get_api_key(self._env):
            raise RuntimeError("Gemini Live unavailable: GEMINI_API_KEY is not set")
        connect = self._connect_fn
        if connect is None:
            websockets = (self._importer or importlib.import_module)("websockets")
            connect = websockets.connect
        ws = connect(build_ws_url(self._env))
        if asyncio.iscoroutine(ws):
            ws = await ws
        await ws.send(json.dumps(setup_message(
            model=self.model, system_instruction=self.system_instruction)))
        return ws

    async def send_pcm(self, ws, pcm_bytes, chunk_ms=100):
        sent = 0
        for frame in frame_pcm_chunks(pcm_bytes, chunk_ms=chunk_ms):
            await ws.send(json.dumps(frame))
            sent += 1
        return sent

    async def send_text(self, ws, text):
        await ws.send(json.dumps(text_message(text)))

    async def events(self, ws):
        """Yield parse_server_message dicts until the socket closes."""
        async for raw in ws:
            yield parse_server_message(raw)


def extract_command(text, wake_word=WAKE_WORD):
    """Command after the wake word, '' if bare wake word, None if absent."""
    if not text:
        return None
    match = re.search(rf"\b{re.escape(wake_word)}\b[\s,.:!-]*",
                      str(text), flags=re.I)
    if not match:
        return None
    return str(text)[match.end():].strip()


def always_listening_loop(dispatch, listen_fn=None, wake_word=WAKE_WORD,
                          poll_interval=0.25, max_cycles=None,
                          sleep_fn=None, on_wake=None):
    """Poll ``listen_fn``; on "<wake_word> <command>" call dispatch(command).

    Bare wake word calls ``on_wake()`` if given (e.g. to prompt "Yes?").
    Sleeps ``poll_interval`` between polls, stops cleanly on
    KeyboardInterrupt, and after ``max_cycles`` polls if set (for tests).
    A failing listen poll is skipped, not fatal. Returns commands dispatched.
    """
    if listen_fn is None:
        from omni.voice import listen as listen_fn  # lazy: optional mic deps
    sleep_fn = sleep_fn or time.sleep
    dispatched = cycles = 0
    while max_cycles is None or cycles < max_cycles:
        cycles += 1
        try:
            heard = listen_fn()
        except KeyboardInterrupt:
            break
        except Exception:
            heard = None
        command = extract_command(heard, wake_word)
        if command:
            dispatch(command)
            dispatched += 1
        elif command == "" and on_wake is not None:
            on_wake()
        if max_cycles is None or cycles < max_cycles:
            try:
                sleep_fn(poll_interval)
            except KeyboardInterrupt:
                break
    return dispatched


def run_streaming_or_fallback(assistant, env=None, live_runner=None,
                              fallback_fn=None, importer=None, **fallback_kwargs):
    """Stream if possible, else run the omni.voice turn-based loop.

    ``live_runner(client)`` must own mic capture/playback (not wired here);
    without it, or on any streaming failure, we fall back and say why.
    Returns ("streaming"|"fallback", result).
    """
    client = GeminiLiveClient(env=env, importer=importer)
    if live_runner is not None and client.is_available():
        try:
            return "streaming", live_runner(client)
        except KeyboardInterrupt:
            raise
        except Exception as exc:  # degrade, don't die
            print(f"Streaming voice failed ({exc}); using standard voice loop.")
    else:
        reasons = client.missing_requirements()
        if live_runner is None and not reasons:
            reasons = ["no live_runner supplied (mic capture/playback not wired)"]
        print(INSTALL_HINT if reasons else "Using standard voice loop.")
        if reasons:
            print("Reason: " + "; ".join(reasons))
    if fallback_fn is None:
        from omni.voice import voice_loop as fallback_fn
    return "fallback", fallback_fn(assistant, **fallback_kwargs)
