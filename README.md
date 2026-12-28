# OMNI — One Mind, Many Instruments

> A secure, fast, voice-first AI assistant that runs your routines, email, social channels, market watch, games, and PC — with you approving anything risky.

OMNI is built from scratch as a provider-flexible assistant core: **Google Gemini** as the main brain (real-time voice, search grounding, screen understanding), **Grok (xAI)** as a specialist for X/social trends and early market signals, OpenAI as an alternative, and instant local commands that never wait for the cloud.

## What OMNI does

- **Voice PC control** — "Omni, open Doomsday", "Omni, show my PC stats", multi-step tasks by voice or text.
- **Routines & email** — reminders, schedules, daily briefings; read/summarize/draft email (sends only after your approval).
- **Social channel optimization** — performance tracking, best posting times, content ideas, analytics summaries (YouTube and more).
- **Stock-market assistance** — watchlists, market news, and early signals from global events to help you decide. *Analysis only: no AI can guarantee predictions, and OMNI never trades without your approval.*
- **Game assistant** (Doomsday: Last Survivors first) — planning, timers, routine tasks you approve, and reward optimization. You play the skill parts; OMNI handles planning and routines. *No anti-cheat evasion, no spending without approval.*
- **General tasks** — apps, files, browser, office work, notes, search.

## Security model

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
- Optional voice hooks (`omni/voice.py`) for Gemini Live / Grok Voice / OpenAI Realtime / local engines.

## Installation

```bash
git clone <your-repo-url> omni
cd omni
python3 -m omni --help
```

Set your API key(s) as environment variables (never commit them):

```bash
export GEMINI_API_KEY="..."   # main brain
export XAI_API_KEY="..."      # Grok specialist (optional)
export OMNI_PROVIDER=gemini
```

Windows (PowerShell): `$env:GEMINI_API_KEY="..."`

## Usage

```bash
python3 -m omni time
python3 -m omni system info
python3 -m omni open notepad
python3 -m omni note buy milk
python3 -m omni            # interactive mode
python3 -m omni --provider grok "summarize today's market mood"
```

## Executables

| Platform | Package | Notes |
|---|---|---|
| Windows | `dist/OMNI-Windows.zip` | Ready-to-run app + `OMNI.bat` launcher. For a signed `.exe`, run `build_windows.ps1` on Windows (PyInstaller). |
| macOS | `dist/OMNI-macOS.zip` | App + launcher. For a `.app`, run `build_macos.sh` on a Mac. |
| Linux | `dist/OMNI-linux.pyz` | Self-contained zipapp: `python3 OMNI-linux.pyz --help`. `build_linux.sh` builds a native binary with PyInstaller. |
| iOS | `ios/` | SwiftUI starter project — must be built/signed in Xcode on a Mac (Apple requirement). |
| Android | `android/` | Kotlin starter source — build with Android Studio / Gradle. |

## Roadmap

- [x] Core assistant, security gates, provider abstraction, activity log
- [ ] Real-time voice (Gemini Live) + wake word
- [ ] Email + routines module
- [ ] Social analytics module
- [ ] Finance watchlist + global-signal alerts
- [ ] Game assistant module (Doomsday): screen understanding, timers, reward planner
- [ ] Android + iOS companion apps

## License

MIT — see [LICENSE](LICENSE).
