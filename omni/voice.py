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
import os
import re
import shutil
import subprocess
import sys

WAKE_WORD = "omni"
INSTALL_HINT = ("Voice input needs the optional packages: "
                "pip install -r requirements-voice.txt "
                "(SpeechRecognition + PyAudio), plus a microphone.")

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


def _speak_windows(text):
    try:
        import win32com.client  # type: ignore
        win32com.client.Dispatch("SAPI.SpVoice").Speak(text)
        return True
    except Exception:
        pass
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        return False
    env = dict(os.environ, OMNI_SPEAK_TEXT=text)
    script = ("Add-Type -AssemblyName System.Speech; "
              "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
              ".Speak($env:OMNI_SPEAK_TEXT)")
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
            ok = _speak_windows(text)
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


def listen(timeout=8, phrase_time_limit=15):
    """Listen once and return recognized text, or None.

    Needs optional SpeechRecognition + PyAudio and a microphone.
    Returns None (with a printed hint) when unavailable or nothing heard.
    """
    try:
        import speech_recognition as sr  # type: ignore
    except Exception:
        print(INSTALL_HINT)
        return None
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.listen(source, timeout=timeout,
                                      phrase_time_limit=phrase_time_limit)
    except Exception as exc:
        print(f"Could not listen ({exc}). Check microphone permission.")
        return None
    try:
        return recognizer.recognize_google(audio)
    except Exception:
        print("Sorry, I did not catch that.")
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
