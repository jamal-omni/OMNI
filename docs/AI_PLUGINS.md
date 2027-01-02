# OMNI AI plugin hub (development candidate)

OMNI ships four built-in **text** adapters, not executable third-party plugins. Start in local mode, choose time or Calculator without keys or microphone, or choose an AI plugin and Set up. The dialog identifies the official provider console and environment alternative. A masked session key is held in process memory only, never written to a settings file, included in the prompt or inherited by launched tools. Forget a session key using Set up → No (environment credentials, if configured, remain available); close OMNI to end the session.

| Plugin | Environment key | Model override |
|---|---|---|
| Gemini | GEMINI_API_KEY | OMNI_GEMINI_MODEL |
| Claude | ANTHROPIC_API_KEY | OMNI_CLAUDE_MODEL |
| Grok | XAI_API_KEY | OMNI_GROK_MODEL |
| ChatGPT via OpenAI API | OPENAI_API_KEY | OMNI_OPENAI_MODEL |

Key availability does not mean successful authentication. Each cloud request requires deliberate selection and consent with its expected destination. OMNI sends only the current draft plus a small instruction prefix; earlier conversation is not uploaded automatically. Responses are text only and never execute actions. The draft remains in place after a cloud send; use Discard draft to clear it. Voice input with an existing draft displays the transcription separately instead of overwriting it.

API use may cost money and may require separate billing from an existing chat subscription. OMNI does not supply credits or keys, and is not endorsed by any model vendor. Check your provider's model access, data policy, charges and retention. Model IDs can change; override locally if necessary. OMNI_OFFLINE=1 blocks implemented cloud traffic. No implicit provider switching, retries, or key sharing.

Claude uses the [Messages API](https://platform.claude.com/docs/en/api/messages/create) at api.anthropic.com with a 1024-token output cap. API behavior is covered by mock tests only. Live API access, billing, physical microphone, signed Store installation, accessibility and real user adoption remain to be verified. This development branch is not a signed public release.

CLI: `python -m omni --provider claude --allow-cloud "Explain a rainbow"` (key configured locally). To run the GUI from source: `python -m omni --gui`.
