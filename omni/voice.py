"""Optional voice hooks. Core runs without them; install extras to enable.
Speech-to-text / text-to-speech are pluggable: wire your preferred engine
(e.g. Gemini Live, Grok Voice, OpenAI Realtime, or a local engine) here."""
def listen(): raise NotImplementedError("Voice input not configured. Use text mode or wire an STT engine in omni/voice.py.")
def speak(text): print(f"[OMNI speaks] {text}")
