"""OMNI voice control: text-to-speech, speech-to-text, wake word, voice loop.

Stdlib-first and lightweight:
- speak() uses the OS voice already installed (Windows SAPI, macOS `say`,
  Linux espeak/spd-say). No downloads needed for speech output.
- listen() uses the optional SpeechRecognition + PyAudio packages when
  installed (see requirements-voice.txt); without them it returns None
  with a clear install hint instead of failing.
- Risky actions (delete/send/spend/trade/purchase...) are never
  auto-approved by voice: the loop asks for explicit confirmation.
No shell injection: speech text is passed as list arguments or via an
environment variable, never interpolated into a shell command.
"""
import array
import base64
import io
import json
import os
import re
import urllib.request
import wave
import shutil
import subprocess
import sys

WAKE_WORD = "omni"
INSTALL_HINT = ("Voice input needs the optional packages: "
                "pip install -r requirements-voice.txt "
                "(SpeechRecognition + PyAudio), plus a microphone.")

def get_language(env=None):
    """OMNI_LANGUAGE env: 'auto' (default) or e.g. en-US, ur-PK, ar-SA."""
    env = os.environ if env is None else env
    return (env.get('OMNI_LANGUAGE') or 'auto').strip() or 'auto'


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
_YES = {"yes", "yeah", "yep", "confirm", "approved", "approve", "ok", "okay", "do it"}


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
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        return False
    env = dict(os.environ, OMNI_SPEAK_TEXT=text,
               OMNI_SPEAK_LANG=language or detect_language(text))
    # Pick a matching installed Windows voice if available, else default.
    script = ("Add-Type -AssemblyName System.Speech; "
              "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "try { $v=$s.GetInstalledVoices() | Where-Object "
              "{ $_.VoiceInfo.Culture.Name -eq $env:OMNI_SPEAK_LANG } | "
              "Select-Object -First 1; if ($v) { $s.SelectVoice($v.VoiceInfo.Name) } } "
              "catch {}; $s.Speak($env:OMNI_SPEAK_TEXT)")
    try:
        subprocess.run([ps, "-NoProfile", "-Command", script],
                       env=env, timeout=60, check=False,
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
        elif sys.platform == "darwin" and shutil.which("say"):
            subprocess.run(["say", text], timeout=60, check=False)
            ok = True
        else:
            for exe, args in (("spd-say", ["-w"]), ("espeak", []), ("espeak-ng", [])):
                path = shutil.which(exe)
                if path:
                    subprocess.run([path, *args, text], timeout=60, check=False,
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
    Returns WAV bytes (original on any parse problem).
    """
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


def transcribe_gemini(wav_bytes, env=None, _opener=None):
    """Transcribe WAV with Gemini; key only from GEMINI_API_KEY env."""
    env = os.environ if env is None else env
    key = env.get('GEMINI_API_KEY', '')
    if not key:
        return None
    model = env.get('OMNI_GEMINI_MODEL', 'gemini-flash-latest')
    body = json.dumps({'contents': [{'parts': [
        {'text': TRANSCRIBE_PROMPT},
        {'inline_data': {'mime_type': 'audio/wav',
                         'data': base64.b64encode(wav_bytes).decode()}}]}]}).encode()
    req = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        data=body, headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    opener = _opener or urllib.request.urlopen
    with opener(req, timeout=30) as r:
        data = json.loads(r.read())
    return data['candidates'][0]['content']['parts'][0]['text'].strip()


def transcribe_audio(wav_bytes, recognizer=None, sr_module=None, env=None,
                     gemini_fn=None, google_fn=None):
    """Transcription order: Gemini (if key) -> Google free recognizer."""
    env = os.environ if env is None else env
    normalized = normalize_wav_bytes(wav_bytes)
    if env.get('GEMINI_API_KEY'):
        try:
            text = (gemini_fn or transcribe_gemini)(normalized, env=env)
            if text:
                return text
        except Exception as exc:
            print(f'Gemini transcription failed ({exc}); trying fallback.')
    if google_fn is not None:
        return google_fn(normalized)
    if recognizer is None or sr_module is None:
        return None
    frames, rate, width = _wav_params(normalized)
    audio = sr_module.AudioData(frames, rate, width)
    lang = get_language(env)
    langs = [lang] if lang != 'auto' else ['en-US', 'ur-PK', 'ar-SA']
    last = None
    for code in langs:
        try:
            return recognizer.recognize_google(audio, language=code)
        except Exception as exc:
            last = exc
    raise last


def listen(timeout=8, phrase_time_limit=10):
    """Listen once and return recognized text, or None.

    Sensitive settings + gain normalization for quiet mics; Gemini
    transcription when GEMINI_API_KEY is set, else Google free recognizer.
    """
    try:
        import speech_recognition as sr  # type: ignore
    except Exception:
        print(INSTALL_HINT)
        return None
    recognizer = configure_recognizer(sr.Recognizer())
    try:
        with sr.Microphone() as source:
            print('Listening...')
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.listen(source, timeout=timeout,
                                      phrase_time_limit=phrase_time_limit)
    except Exception as exc:
        print(f'Could not listen ({exc}). Check microphone permission/device.')
        return None
    try:
        text = transcribe_audio(audio.get_wav_data(), recognizer=recognizer, sr_module=sr)
    except Exception:
        print('Sorry, I did not catch that. Please speak closer to the microphone.')
        return None
    if text:
        print(f'Heard: {text}')
        return text
    print('Sorry, I did not catch that.')
    return None


def _is_risky(command):
    first = command.strip().lower().split(" ", 1)[0] if command.strip() else ""
    return first in _RISKY_VERBS


def voice_loop(assistant, listen_fn=None, speak_fn=None, confirm_fn=None,
               max_turns=None, require_wake_word=False):
    """Voice loop: listen -> wake word -> handle -> speak.

    Approval-required commands always ask for explicit confirmation;
    they are never auto-approved. Returns commands handled.
    listen_fn/speak_fn/confirm_fn are injectable for testing.
    """
    listen_fn = listen_fn or listen
    speak_fn = speak_fn or speak

    def confirm(action):
        speak_fn(f"This needs your approval: {action}. Say yes to confirm.")
        if confirm_fn is not None:
            answer = confirm_fn(action)
        else:
            answer = listen_fn()
            if answer is None:
                try:
                    answer = input(f"Approve '{action}'? [yes/no] ")
                except (EOFError, KeyboardInterrupt):
                    answer = ""
        return bool(answer) and str(answer).strip().lower() in _YES

    handled = 0
    speak_fn("OMNI voice control ready. Say 'Omni' followed by your command.")
    while max_turns is None or handled < max_turns:
        try:
            heard = listen_fn()
        except KeyboardInterrupt:
            break
        if not heard:
            if max_turns is not None:
                handled += 1
            continue
        if require_wake_word and not is_wake_word(heard):
            continue
        command = strip_wake_word(heard)
        if not command:
            speak_fn("Yes? What would you like me to do?")
            continue
        if command.lower() in ("quit", "exit", "stop listening", "goodbye"):
            speak_fn("Goodbye.")
            break
        if _is_risky(command) and not confirm(command):
            speak_fn("Cancelled. Nothing was executed.")
            handled += 1
            continue
        reply = assistant.handle(command)
        speak_fn(reply)
        handled += 1
    return handled
