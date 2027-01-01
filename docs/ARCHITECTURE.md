# OMNI Architecture

## Layers
1. **Input** — text CLI today; voice hooks in `omni/voice.py` (STT/TTS pluggable).
2. **Instant router** (`omni/assistant.py`) — local commands (time, system info, open app, notes) run with zero cloud latency.
3. **Brain providers** (`omni/providers.py`) — Gemini (main), Grok (specialist: X/social + finance signals), OpenAI (alternative), LocalEcho (offline fallback). Keys only from environment variables.
4. **Tool registry** (`omni/tools.py`) — every capability is a named tool with a risk class.
5. **Security gate** (`omni/security.py`) — safe = auto-run; approval = ask user; blocked = refuse.
6. **Activity log** (`omni/log.py`) — append-only audit trail.

## Modules (planned)
Routines/email, social optimization, finance signals, game assistant — each registers its own tools through the same gate, so no module can bypass approval rules.

## Design rules
- Stdlib-only core; optional extras never break the core.
- Provider-flexible: no vendor lock-in.
- Approval before any irreversible or money-moving action.
