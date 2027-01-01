# OMNI desktop prototype privacy notice

This notice describes the desktop development source, not historical downloads or the separate uncompiled mobile starters. It is not a claim of regulatory compliance.

## Local operation and consent

OMNI defaults to local commands and echo (no local generative model). Setting OMNI_OFFLINE=1 blocks the implemented desktop cloud request and SMTP paths. This setting is not an OS firewall or sandbox, and independently launched programs, OS TTS and third-party integrations have their own behavior. Use an OS network policy to require device-wide isolation.

Cloud text requires selecting a provider and the --allow-cloud option; the selected provider receives the exact text prompt and a small instruction prefix. OMNI does not switch providers based on keywords or retry with a different service. Avoid entering credentials, personal records, sensitive documents, or confidential data.

| Recipient | Data when enabled | Purpose |
|---|---|---|
| Google Gemini API | Prompt, API authentication header; activated WAV for Gemini STT | Text reply or transcription |
| xAI API | Prompt and API authentication header | Text reply |
| Anthropic Claude API | Prompt and API authentication header | Text reply |
| OpenAI API | Prompt and API authentication header | Text reply |
| Configured SMTP server (library only) | Approved message, address, subject and SMTP credentials | Email delivery |

Provider usage, storage, retention, data location, age and regional restrictions, training and deletion vary by account and provider. OMNI has no control over upstream retention or deletion. Check [Gemini API terms](https://ai.google.dev/gemini-api/terms), [OpenAI data controls](https://platform.openai.com/docs/guides/your-data), [Anthropic privacy information](https://privacy.anthropic.com/) and [xAI documentation](https://docs.x.ai/) before use. Do not use free services for sensitive records; review the actual account terms and obtain required permissions before deployment.

## Graphical interface

The GUI opens in local mode with no microphone or cloud request. Conversation text exists in memory in the window and can be cleared. The GUI exposes a separate optional cloud text button that displays its provider and requires consent for each message; output is displayed, not executed as commands. The selected plugin may be configured with a masked API key kept only in process memory until forgotten or the program exits. Session keys are not written to disk, passed as command-line arguments or inserted into the prompt; the app cannot promise secure memory erasure. An environment key may remain available after the session override is forgotten. No API calls happen just by selecting a plugin or entering a key. Draft text remains in the composer after a cloud request; Discard draft clears it, while Clear chat clears conversation only. The Record command button captures a single bounded local speech segment and requires the wake word, then puts the recognized text into the composer for review; no audio is uploaded through the GUI. Speak last reply uses the installed OS voice only when selected.

## Microphone

Recording requires pressing Enter and is bounded; a wake-word check occurs after transcription. Cloud transcription sends the entire activated segment, not just speech after "Omni." Local speech recognition uses the optional PocketSphinx integration. Legacy Google free-recognizer transport is disabled. No automatic cloud fallback, continuous recording, or voice-only approval. Use q or Ctrl+C to stop; close the application or revoke OS microphone permission to hard-mute. Installed speech engines and third-party recognition packages have their own privacy behavior.

## Local files and activity

Notes are session-only. Routine, watchlist and game data are local JSON in ~/.omni. They may contain user-entered sensitive text; they are not encrypted. Atomic writes use restrictive permissions on POSIX; Windows ACLs and existing files require review. Do not run simultaneous writers. Keep backups; corrupt data is not silently overwritten.

Logging is off by default. OMNI_LOG_METADATA=1 enables bounded, content-free activity metadata in ~/.omni/activity-v2.jsonl (timestamp, event ID and capability). It is not tamper-evident; no conversation content is written by this log. The previous ~/.omni/activity.log may contain raw historical prompts: review/remove it yourself if no longer needed. No automatic historical deletion is performed. The new log stops growing at roughly 1 MiB; users may delete the file manually. Local JSON files may be copied for export and manually deleted after closing OMNI; this does not delete external provider records.

## Secrets and incident response

Use scoped, short-lived credentials where offered; do not store API keys in repo files or distribute them in executables. Session credentials and environment variables are transitional, not a secure vault. Do not paste credentials in the chat composer. Review your OS credential manager and rotate exposed keys. Report vulnerabilities privately via the repository owner's GitHub security reporting channel if enabled; otherwise seek a private contact rather than posting credentials or exploit details publicly.
