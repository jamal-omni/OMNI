# OMNI — One Mind, Many Instruments

> [!WARNING]
> **Release status:** The public v0.1.0 downloads and the current default-branch code predate the security and privacy remediation. Do not rely on them for sensitive data or production use, and avoid supplying real API keys. A signed Windows replacement has not yet been published.

> [!NOTE]
> **New Windows testing prerelease:** [OMNI v0.1.1 RC3 — UNSIGNED TESTING ONLY](https://github.com/jamal-omni/OMNI/releases/tag/v0.1.1-rc.3) includes the security/privacy remediation and native Windows test evidence. Download the complete ZIP and verify its checksums/provenance; it does not have an Authenticode publisher signature. Do not disable Windows protections or use sensitive data. [Tested source and feature status](https://github.com/jamal-omni/OMNI/tree/3d10434b1084054d701ed5b0c7c8647a06542808). This prerelease does not replace the latest stable release.

> [!NOTE]
> **OMNI product website:** [Explore the desktop assistant, interactive demo, provider guide and release status](https://omni-desktop-assistant.engr-ameena-3056.chatgpt.site/). The website is informational only and is not a signed installer or connected AI service. [RC5 multi-AI GUI development (draft PR #2)](https://github.com/jamal-omni/OMNI/pull/2) adds selectable Gemini, Claude, Grok and OpenAI API adapters; the Windows native build passed, but live providers, physical microphone and Store installation remain unverified. [Website and growth-plan source (draft PR #3)](https://github.com/jamal-omni/OMNI/pull/3). The default branch application and public RC3 prerelease remain unchanged.

OMNI is an experimental, voice-first AI assistant prototype. The feature descriptions below describe the original design, not independently verified security or privacy guarantees.

OMNI is built from scratch as a provider-flexible assistant core: **Google Gemini** as the main brain (real-time voice, search grounding, screen understanding), **Grok (xAI)** as a specialist for X/social trends and early market signals, OpenAI as an alternative, and instant local commands that never wait for the cloud.

## What OMNI does

- **Voice PC control** — "Omni, open my game", "Omni, show my PC stats", multi-step tasks by voice or text.
- **Routines & email** — reminders, schedules, daily briefings; read/summarize/draft email (sends only after your approval).
- **Social channel optimization** — performance tracking, best posting times, content ideas, analytics summaries (YouTube and more).
- **Stock-market assistance** — watchlists, market news, and early signals from global events to help you decide. *Analysis only: no AI can guarantee predictions, and OMNI never trades without your approval.*
- **Game assistant** — planning, timers, routine tasks you approve, and reward optimization. You play the skill parts; OMNI handles planning and routines. *No anti-cheat evasion, no spending without approval.*
- **General tasks** — apps, files, browser, office work, notes, search.

## Intended security model (historical)

The following original design claims are not security guarantees for v0.1.0. See the release status warning above.

- Safe actions (open app, time, system info, notes) run instantly.
- Risky actions — **delete, send, spend, trade, purchase** — always require your approval first.
- Blocked actions (anti-cheat evasion, credential theft, security bypass) are refused outright.
- API keys live **only in environment variables**, never in code or config files.
- Every input/output is written to an append-only activity log (`~/.omni/activity.log`).

See [docs/SECURITY.md](docs/SECURITY.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Architecture

```
Voice/Text ──► Instant local commands ──► Tools (security-gated)
     │                                        ▲
     └──► Brain provider (Gemini main,        │
          Grok specialist, OpenAI alt,        │
          local fallback) ── tool calls ──────┘
```

- Pure Python 3.10+ standard library core — no installs needed to run.
- Provider abstraction: swap brains with one environment variable.
- Voice control (`omni/voice.py`): wake word "Omni", spoken replies via the built-in OS voice, optional microphone input. Streaming Gemini Live core is in `omni/modules/streaming_voice.py` (partial, see Modules).

## Installation

```bash
git clone <your-repo-url> omni
cd omni
python3 -m omni --help
```

### Gemini setup (main brain)

1. Go to [aistudio.google.com](https://aistudio.google.com), sign in, click **Get API key → Create API key** (free tier works for testing).
2. Set the key as an environment variable — **never commit it** to this repo or put it in code/config:

```bash
export GEMINI_API_KEY="..."   # main brain
export XAI_API_KEY="..."      # Grok specialist (optional)
export OMNI_PROVIDER=gemini
# Optional: override the model (default: gemini-flash-latest)
export OMNI_GEMINI_MODEL=gemini-flash-latest
```

Windows (PowerShell): `$env:GEMINI_API_KEY="..."`

Without a key, OMNI still runs its local instant commands and replies gracefully that no key is set.

> **Status (2026-12-28):** Gemini brain tested online with `gemini-flash-latest` — OMNI introduced itself and confirmed it is fully online.

## Usage

```bash
python3 -m omni time
python3 -m omni system info
python3 -m omni open notepad
python3 -m omni note buy milk
python3 -m omni            # interactive mode
python3 -m omni --provider grok "summarize today's market mood"
```

## Voice control

```bash
python3 -m omni say "Hello, I am OMNI"   # test spoken output
python3 -m omni --voice                  # voice mode (or: python3 -m omni voice)
```

Then say e.g. **"Omni, what time is it"**, **"Omni, open notepad"**, **"Omni, goodbye"** to stop.

- **Spoken replies** use the voice already built into your OS — Windows SAPI, macOS `say`, Linux espeak/spd-say. Nothing to install.
- **Microphone input** needs the optional packages (core stays stdlib-only):

```bash
pip install -r requirements-voice.txt   # SpeechRecognition + PyAudio
```

  On Windows this installs from wheels; on macOS you may first need `brew install portaudio`, on Linux `sudo apt install portaudio19-dev`. Allow microphone permission for your terminal/Python when the OS asks. Without these packages OMNI prints a clear install hint instead of failing.
- **Security:** risky voice commands (delete, send, spend, trade, purchase...) always ask for your explicit "yes" confirmation first — voice never auto-approves them.
- **Improved listening:** sensitive mic settings (low energy threshold, ambient-noise adjustment, longer listen window) plus automatic gain normalization, so quiet laptop microphones are heard better. 8 kHz Bluetooth headset audio is upsampled safely.
- **Multilingual voice:** speak in Urdu, Arabic, English, or other world languages. Gemini transcription auto-detects the language and transcribes in the original (no translation); OMNI replies in the same language. Set `OMNI_LANGUAGE` (e.g. `ur-PK`, `ar-SA`, `en-US`; default `auto`) to pin the free-recognizer fallback language — in auto mode it tries English, Urdu, then Arabic. Spoken replies pick a matching installed Windows voice when available, otherwise the default voice (install extra voices in Windows Settings for Urdu/Arabic speech). Wake word stays "Omni".
- **Transcription:** if `GEMINI_API_KEY` is set in your environment, OMNI transcribes speech with Gemini (`gemini-flash-latest`) for better accuracy; otherwise it uses the free Google recognizer on the amplified audio. The key is read from the environment only — never commit it.
- **Honest status:** the core voice loop (wake word → command → spoken reply) is done and tested. Always-listening streaming voice core exists with fallback; live Gemini Live mic/playback testing is pending.

## Historical release archive

**[v0.1.0 release archive and security warning](https://github.com/jamal-omni/OMNI/releases/tag/v0.1.0)**

These downloads lack the security and privacy fixes. They are retained for historical reference, not recommended for current use.

| Platform | Download | Notes |
|---|---|---|
| Windows | `OMNI-Windows.exe` | Historical Windows executable; not the hardened, signed replacement. |
| Windows (source pkg) | `OMNI-Windows.zip` | App + `OMNI.bat` launcher + build script. |
| Linux | `OMNI-Linux.pyz` | Self-contained zipapp, tested: `./OMNI-Linux.pyz --version`. |
| macOS | `OMNI-macOS.zip` | Launcher + build script; build `.app` on a Mac. |
| iOS | `ios/` in repo | SwiftUI companion source — build/sign in Xcode on a Mac. |
| Android | `android/` in repo | Kotlin companion source — build in Android Studio. |

## Grok (social & finance specialist)
OMNI routes social/trend and finance/market/stock questions to Grok; everything else goes to Gemini.
Setup: create a key at console.x.ai (the $5 **Prototype** starting point is enough to begin; pay-as-you-go after that),
then set `XAI_API_KEY` in your environment — never commit the key. Optional `OMNI_GROK_MODEL` (default `grok-4.3`,
tested online 2026-12-28). Try: `omni social "trending topics for a cartoon channel"` or `omni finance "global signals affecting markets today"`.
Analysis only — no guaranteed predictions, no auto-trading; trades/purchases always need your explicit approval.


## Modules

- **Email + routines** (`omni/modules/email_routines.py`): parse .eml/text, triage (urgent/action/info/newsletter), extractive summary + action items, draft replies. Sending is blocked unless you explicitly approve **and** SMTP config is supplied. Routines: named schedules (`daily 08:00`, `weekdays 09:00`, `every 2 hours`...) stored locally; OMNI reports what is due. CLI: `omni email triage mail.eml`, `omni routine list|due|add ...`.
- **Social analytics** (`omni/modules/social_analytics.py`): import channel metrics from CSV/JSON, engagement rate, growth %, best-post ranking, and a Grok optimization prompt built from your real numbers. CLI: `omni social metrics.csv`.
- **Finance watchlist** (`omni/modules/finance_watchlist.py`): local watchlist + alert rules (above/below/% change), alert checking against prices you supply, position risk notes, Grok global-signal prompt. Analysis only — no guaranteed predictions, no auto-trading, not financial advice. CLI: `omni finance add AAPL`, `omni finance check AAPL=210`.
- **Game assistant** (`omni/modules/game_assistant.py`): timers, reward planner (ranks tasks by reward-per-minute and fits your available time), session/learning notes. Screen understanding is approval-gated and not wired to capture yet. No anti-cheat evasion, no spending without your approval. CLI: `omni game timer upgrade 30`, `omni game plan 45`.
- **Streaming voice** (`omni/modules/streaming_voice.py`): Gemini Live websocket client core (setup/framing) + always-listening wake-word loop, with graceful fallback to the standard voice loop. Partial: needs `GEMINI_API_KEY` + `pip install websockets`, mic capture/playback wiring and live testing still pending. CLI: `omni stream` reports readiness.
- **Mobile companions** (`android/`, `ios/`): dark/cyan OMNI starters with chat, push-to-talk voice, and your own Gemini key stored in secure device storage (Android KeyStore / iOS Keychain). Starter source only — build in Android Studio / Xcode; not store-signed or device-tested yet.

## Roadmap

- [x] Core assistant, security gates, provider abstraction, activity log
- [x] Gemini brain wiring (`gemini-flash-latest`, tested online 2026-12-28)
- [x] Voice control core: wake word "Omni", spoken replies (built-in OS voice), optional mic input, approval gate in voice mode
- [~] Real-time streaming voice core (Gemini Live client + always-listening wake-word loop, fallback to standard voice; live mic/playback testing pending)
- [x] Email + routines module (triage/summary/drafts, approval-gated sending, routine schedules)
- [x] Grok social/finance specialist routing (grok-4.3, tested online 2026-12-28)
- [x] Social analytics module (CSV/JSON metrics, engagement/growth, Grok prompt)
- [x] Finance watchlist + alert rules + Grok global-signal prompt (analysis only)
- [x] Game assistant module: timers, reward planner, session notes (screen understanding approval-gated stub)
- [~] Android + iOS companion starters (chat + push-to-talk voice + secure key storage; device build/testing pending)

## License

MIT — see [LICENSE](LICENSE).
