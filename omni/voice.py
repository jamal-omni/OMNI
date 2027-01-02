"""Push-to-talk voice, explicit STT selection and local OS speech output.
Cloud transcription is disabled by default; the wake word is checked
after the explicitly activated recording. No voice-only sensitive approval.
"""
import array
import base64
import io
import json
import os
import re
import urllib.request
import wave
from pathlib import Path
import subprocess
import sys

from .privacy import offline, child_env, request_json, model_id
from .providers import valid_api_key

WAKE_WORD = "omni"
MAX_WAV_BYTES = 4 * 1024 * 1024
INSTALL_HINT = ("Voice input needs the optional packages: "
                "pip install -r requirements-voice.txt "
                "(SpeechRecognition + PyAudio), plus a microphone.")

def get_language(env=None):
    """OMNI_LANGUAGE env: 'auto' (default) or e.g. en-US, ur-PK, ar-SA."""
    env = os.environ if env is None else env
    return (env.get('OMNI_LANGUAGE') or 'auto').strip() or 'auto'


def _local_language(env=None):
    language = get_language(env)
    locale = "en-US" if language == "auto" else language
    if not re.fullmatch(r"[a-z]{2,3}-[A-Z]{2}", locale):
        raise ValueError("Invalid language")
    return locale


def _gemini_model(env):
    return model_id(env.get("OMNI_GEMINI_MODEL", "gemini-flash-latest"))


def detect_language(text):
    """Rough script-based detection for reply/TTS voice choice."""
    if not text:
        return 'en-US'
    if any('\u0600' <= c <= '\u06ff' for c in text):
        # Urdu-specific letters vs Arabic
        return 'ur-PK' if any(c in 'ٹڈڑےھںؤ' for c in text) else 'ar-SA'
    return 'en-US'


TRANSCRIBE_PROMPT = ('Transcribe this audio exactly in its original language '
                     '(auto-detect the language; it may be English, Urdu, Arabic, '
                     'or any world language). Do not translate. '
                     'Reply with only the transcript.')


_RISKY_VERBS = ("delete", "send", "spend", "trade", "purchase", "buy",
                "sell", "transfer", "shutdown", "restart")



def is_wake_word(text):
    """True if the utterance starts with the wake word 'omni'."""
    if not text:
        return False
    return bool(re.match(r"^\s*omni\b", text.strip().lower()))


def strip_wake_word(text):
    """Remove a leading 'omni' (and punctuation) from an utterance."""
    if not text:
        return ""
    return re.sub(r"^\s*omni\b[\s,.:!-]*", "", text.strip(), flags=re.I).strip()


def _speak_windows(text, language=None):
    try:
        import win32com.client  # type: ignore
        win32com.client.Dispatch("SAPI.SpVoice").Speak(text)
        return True
    except Exception:
        pass
    ps = Path(os.environ.get("SystemRoot", r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    if not ps.is_file():
        return False
    env = dict(child_env(), OMNI_SPEAK_TEXT=text,
               OMNI_SPEAK_LANG=language or detect_language(text))
    # Pick a matching installed Windows voice if available, else default.
    script = ("Add-Type -AssemblyName System.Speech; "
              "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "try { $v=$s.GetInstalledVoices() | Where-Object "
              "{ $_.VoiceInfo.Culture.Name -eq $env:OMNI_SPEAK_LANG } | "
              "Select-Object -First 1; if ($v) { $s.SelectVoice($v.VoiceInfo.Name) } } "
              "catch {}; $s.Speak($env:OMNI_SPEAK_TEXT)")
    try:
        subprocess.run([str(ps), "-NoProfile", "-Command", script],
                       env=env, timeout=60, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def speak(text, _runner=None):
    """Speak text aloud with the built-in OS voice.

    Returns True if spoken, False if no speech engine is available
    (the text is still printed so nothing is lost).
    _runner is a test hook: callable(text)->bool replacing the OS engine.
    """
    text = (text or "").strip()
    if not text:
        return False
    if _runner is not None:
        return bool(_runner(text))
    ok = False
    try:
        if sys.platform.startswith("win"):
            ok = _speak_windows(text, language=detect_language(text))
        elif sys.platform == "darwin" and Path("/usr/bin/say").is_file():
            subprocess.run(["/usr/bin/say", "--", text], timeout=60, check=True, env=child_env())
            ok = True
        else:
            for exe, args in (("spd-say", ["-w"]), ("espeak", []), ("espeak-ng", [])):
                path = Path("/usr/bin")/exe
                if path.is_file() and not path.is_symlink():
                    subprocess.run([str(path), *args, "--", text], timeout=60, check=True, env=child_env(),
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    ok = True
                    break
    except Exception:
        ok = False
    if not ok:
        print(f"[OMNI speaks] {text}")
        print("(No speech engine found on this system; text shown instead.)")
    return ok


# --- Improved listening: sensitivity, gain, transcription ---

def configure_recognizer(recognizer):
    """Tune recognizer for quiet microphones (low RMS laptop mics)."""
    recognizer.energy_threshold = 150
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.8
    recognizer.phrase_threshold = 0.3
    recognizer.non_speaking_duration = 0.5
    return recognizer


def normalize_wav_bytes(wav_bytes, target_peak=28000, max_gain=12.0):
    """Amplify quiet 16-bit WAV toward target_peak; upsample <16kHz to 16kHz.

    Handles 8 kHz Bluetooth headset audio gracefully instead of crashing.
    Returns the original bytes on a parse error or None for oversized audio.
    """
    if len(wav_bytes) > MAX_WAV_BYTES:
        return None
    try:
        with wave.open(io.BytesIO(wav_bytes), 'rb') as w:
            channels, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
            frames = w.readframes(w.getnframes())
        if width != 2 or not frames:
            return wav_bytes
        samples = array.array('h'); samples.frombytes(frames)
        if channels > 1:  # downmix to mono
            samples = array.array('h', [int(sum(samples[i:i+channels])/channels)
                                        for i in range(0, len(samples)-channels+1, channels)])
            channels = 1
        if rate < 16000 and rate > 0:  # linear upsample (e.g. 8kHz headset)
            # Account for the 44-byte PCM header before allocating the result.
            if 44 + 2 * (len(samples) * 16000 // rate) > MAX_WAV_BYTES:
                return None
            ratio = 16000 / rate; out = array.array('h')
            for i in range(int(len(samples)*ratio)):
                pos = i / ratio; lo = int(pos); hi = min(lo+1, len(samples)-1)
                out.append(int(samples[lo] + (samples[hi]-samples[lo])*(pos-lo)))
            samples, rate = out, 16000
        peak = max((abs(s) for s in samples), default=0)
        if 0 < peak < target_peak:
            gain = min(target_peak / peak, max_gain)
            samples = array.array('h', [max(-32767, min(32767, int(s*gain))) for s in samples])
        buf = io.BytesIO()
        with wave.open(buf, 'wb') as w:
            w.setnchannels(channels); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(samples.tobytes())
        return buf.getvalue()
    except Exception:
        return wav_bytes


def _wav_params(wav_bytes):
    with wave.open(io.BytesIO(wav_bytes), 'rb') as w:
        return w.readframes(w.getnframes()), w.getframerate(), w.getsampwidth()


def transcribe_gemini(wav_bytes, env=None, _opener=None, *, allow_cloud=False):
    """Transcribe WAV with Gemini; key only from GEMINI_API_KEY env."""
    env = os.environ if env is None else env
    key = env.get('GEMINI_API_KEY', '')
    if not valid_api_key(key) or not allow_cloud or offline(env) or len(wav_bytes) > MAX_WAV_BYTES:
        return None
    model = _gemini_model(env)
    body = json.dumps({'contents': [{'parts': [
        {'text': TRANSCRIBE_PROMPT},
        {'inline_data': {'mime_type': 'audio/wav',
                         'data': base64.b64encode(wav_bytes).decode()}}]}]}).encode()
    req = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        data=body, headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    data = request_json(req, "gemini", env=env, opener=_opener)
    parts = data["candidates"][0]["content"]["parts"]
    text = "".join(part["text"] for part in parts if "text" in part and not part.get("thought"))
    return text.strip() or None


def transcribe_audio(wav_bytes, recognizer=None, sr_module=None, env=None,
                     gemini_fn=None, google_fn=None, *, backend="local",
                     allow_cloud=False):
    """One explicit backend; never retry speech with another provider."""
    env = os.environ if env is None else env
    if backend not in {"local", "gemini", "google"}:
        raise ValueError("Unknown transcription backend")
    if backend!="local" and (offline(env) or not allow_cloud):
        return None
    normalized = normalize_wav_bytes(wav_bytes)
    if not normalized or len(normalized) > MAX_WAV_BYTES:
        return None
    if backend=="gemini":
        if not valid_api_key(env.get("GEMINI_API_KEY")): return None
        try:
            if gemini_fn: return gemini_fn(normalized, env=env)
            return transcribe_gemini(normalized, env=env, allow_cloud=True)
        except Exception:
            return None
    if backend=="google":
        # Legacy recognizer transport is not enabled until HTTPS/redirect behavior is verified.
        return None
    if recognizer is None or sr_module is None: return None
    frames, rate, width = _wav_params(normalized)
    audio = sr_module.AudioData(frames, rate, width)
    if not safe_sphinx(): raise RuntimeError("Patched local recognizer required")
    return recognizer.recognize_sphinx(audio, language=_local_language(env))


def safe_sphinx():
    """Reject known vulnerable PocketSphinx releases and ambient model overrides."""
    from importlib.metadata import version
    try:
        packaged=version("pocketsphinx")
        match=re.fullmatch(r"(\d+)\.(\d+)\.(\d+)",packaged)
        if not match or tuple(map(int,match.groups())) < (5,1,1):
            return False
        if os.environ.get("POCKETSPHINX_PATH"):
            return False
        import pocketsphinx
        return True
    except Exception:
        return False


def native_self_test(fixture_path=None):
    """Verify bundled speech imports and decode synthetic audio without the mic."""
    try:
        import speech_recognition as sr
        import pyaudio
        if not safe_sphinx():
            raise RuntimeError("Patched local recognizer unavailable")
        from importlib.metadata import version
        rec=sr.Recognizer()
        with io.BytesIO() as out:
            with wave.open(out,"wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
                w.writeframes(b"\0"*64000)
            raw=out.getvalue()
        try:
            transcribe_audio(raw, recognizer=rec, sr_module=sr,
                             env={"OMNI_LANGUAGE":"en-US","OMNI_OFFLINE":"1"})
        except sr.UnknownValueError:
            pass  # silence is intentionally not intelligible speech
        print("PASS: bundled offline recognition, silence fixture; microphone not activated")
        if fixture_path is not None:
            with open(fixture_path, "rb") as source:
                fixture=source.read(MAX_WAV_BYTES+1)
            if len(fixture)>MAX_WAV_BYTES:
                raise ValueError("Oversized self-test fixture")
            result=transcribe_audio(fixture, recognizer=rec, sr_module=sr,
                                    env={"OMNI_LANGUAGE":"en-US","OMNI_OFFLINE":"1"})
            if "hello world" not in " ".join((result or "").lower().split()):
                print("FAIL: synthetic phrase did not decode as hello world")
                return 1
            print("PASS: synthetic phrase hello world")
        print("PocketSphinx",version("pocketsphinx"),"SpeechRecognition",version("SpeechRecognition"),"PyAudio",version("PyAudio"))
        return 0
    except Exception as exc:
        print("FAIL: bundled voice self-test:",type(exc).__name__)
        return 1


def _recording_ready(backend, allow_cloud):
    """Validate the intended recognizer before requesting microphone access."""
    try:
        if backend == "local":
            _local_language()
            if not safe_sphinx():
                print("Local speech needs PocketSphinx 5.1.1+ and trusted bundled language models; typing still works.")
                return False
            return True
        if backend == "gemini" and allow_cloud and not offline():
            _gemini_model(os.environ)
            if valid_api_key(os.environ.get("GEMINI_API_KEY")):
                return True
    except ValueError:
        print("Check the speech recognition language or model setting.")
        return False
    print("Speech backend unavailable. Check the selection, consent, offline mode and key.")
    return False


def listen(timeout=8, phrase_time_limit=10, *, backend="local", allow_cloud=False):
    """Record one activated command; callers must provide activation/consent."""
    for duration in (timeout, phrase_time_limit):
        if type(duration) not in (int, float) or not 0 < duration < float("inf"):
            raise ValueError("Recording durations must be positive and finite")
    if not _recording_ready(backend, allow_cloud):
        return None
    try:
        import speech_recognition as sr  # type: ignore
    except Exception:
        print(INSTALL_HINT)
        return None
    try:
        recognizer = configure_recognizer(sr.Recognizer())
        with sr.Microphone() as source:
            print('Listening...')
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.listen(source, timeout=timeout,
                                      phrase_time_limit=phrase_time_limit)
    except Exception:
        print('Could not listen. Check microphone permission/device.')
        return None
    try:
        text = transcribe_audio(audio.get_wav_data(), recognizer=recognizer, sr_module=sr,
                                backend=backend, allow_cloud=allow_cloud)
    except Exception:
        print('Sorry, I did not catch that. Please speak closer to the microphone.')
        return None
    if text:
        print('Speech recognized.')
        return text
    print('Sorry, I did not catch that.')
    return None


def _is_risky(command):
    return any(re.search(r"\b"+re.escape(verb)+r"\b", command, re.I) for verb in _RISKY_VERBS)


def voice_loop(assistant, listen_fn=None, speak_fn=None, confirm_fn=None,
               max_turns=None, require_wake_word=True, *,
               backend="local", allow_cloud=False, activate_fn=None):
    """Push-to-talk by default. Each recording follows an explicit activation.
    Voice approvals are disabled; privileged operations are not voice actions.
    Injected listen/activation functions are for trusted host integrations/tests.
    """
    speak_fn = speak_fn or speak
    if getattr(getattr(assistant,"provider",None),"name",None)=="local": allow_cloud=False
    if listen_fn is None:
        if backend != "local" and (offline() or not allow_cloud):
            print("Cloud speech blocked. Select local speech or explicitly opt in.")
            return 0
        def default_activate():
            try:
                return input("Press Enter to record one command; q to stop: ").strip()== ""
            except (EOFError, KeyboardInterrupt):
                return False
        activate_fn = activate_fn or default_activate
        listen_fn = lambda: listen(backend=backend, allow_cloud=allow_cloud)
    else:
        activate_fn = activate_fn or (lambda: True)
    handled = attempts = 0
    speak_fn("OMNI voice ready. Activate recording and say Omni followed by a command.")
    while max_turns is None or attempts < max_turns:
        try:
            if not activate_fn(): break
            attempts += 1
            heard = listen_fn()
        except (KeyboardInterrupt, EOFError):
            break
        if not heard or (require_wake_word and not is_wake_word(heard)): continue
        command = strip_wake_word(heard)
        if not command: continue
        if command.lower() in ("quit", "exit", "stop listening", "goodbye"):
            speak_fn("Goodbye."); break
        if _is_risky(command):
            speak_fn("Cancelled. Sensitive operations require a separate typed review.")
            handled += 1; continue
        speak_fn(assistant.handle(command))
        handled += 1
    return handled
