# OMNI — One Mind, Many Instruments

A provider-flexible desktop assistant **prototype** with local commands and optional cloud text and voice. This development revision contains security hardening; it is not certified for sensitive or production workloads.

Explore the [OMNI website and interactive demo](https://omni-desktop-assistant.engr-ameena-3056.chatgpt.site/) or browse its [source](website/). The demo runs locally in your browser. It does not connect to an AI provider or install the desktop app.

> [!WARNING]
> RC5 is for development and testing with synthetic data. The [published Windows RC3 preview](https://github.com/jamal-omni/OMNI/releases/tag/v0.1.1-rc.3) is an older unsigned build. Its [tested source](https://github.com/jamal-omni/OMNI/tree/3d10434b1084054d701ed5b0c7c8647a06542808) differs from this revision. Verify the complete ZIP and provenance before testing. Keep Windows protections enabled and avoid real credentials. The historical v0.1.0 downloads predate these fixes.

## Feature status

| Feature | Status |
|---|---|
| Time, system info, session notes, allowlisted applications | Implemented; app availability varies by OS |
| Local text mode | Local echo and commands, not an offline language model |
| Gemini, Claude, Grok, OpenAI text | Optional, one explicitly selected provider; no live provider verification in this revision |
| Microphone voice | Explicit recording activation and wake-word check; optional local STT or separately selected cloud STT; real hardware testing pending |
| Email | Local .eml triage, summaries and drafts; SMTP library requires exact preview approval and authenticated TLS; sending not wired to CLI |
| Routines | Local schedule storage and due-time calculation; no background scheduler |
| Social and finance | Local analysis of supplied metrics/prices, watchlists and prompts; no live feeds, search grounding or trading |
| Games | Local timers, task planning and notes; no PC/game automation, screen capture or purchasing |
| Streaming voice | Experimental framing and injectable test transport; real network and always-listening disabled pending verification |
| Mobile | Uncompiled Android/iOS starter source, not production apps |

## Run from source

Python 3.10+ (standard library core).

    git clone https://github.com/jamal-omni/OMNI.git
    cd OMNI
    python -m omni --help
    python -m omni time
    python -m omni system info
    python -m omni open notepad
    python -m omni note buy milk
    python -m omni

Local mode is the default. Having a cloud key does not consent to cloud uploads. Set OMNI_OFFLINE=1 to block implemented desktop cloud transports even when cloud options are requested. It is not an operating-system network sandbox; separately launched applications and OS speech services have their own behavior.

## Optional cloud text

Set a provider API key in your current shell; do not commit or paste it into a conversation.

    export GEMINI_API_KEY="..."
    python -m omni --provider gemini --allow-cloud "Explain photosynthesis"

Windows PowerShell uses $env:GEMINI_API_KEY="...". For Claude use ANTHROPIC_API_KEY and --provider claude; for Grok use XAI_API_KEY and --provider grok; for OpenAI use OPENAI_API_KEY and --provider openai. Select models with the documented environment variables. There is no automatic cross-provider fallback or live market/search tool. Avoid confidential or personal data; see [privacy notice](PRIVACY.md) and applicable provider terms.

## Optional voice

Install reviewed microphone dependencies only if needed:

    python -m pip install -r requirements-voice.txt
    python -m omni --voice

Press Enter before each bounded recording, then say "Omni, time." Type q at the activation prompt or press Ctrl+C to stop. Local STT requires PocketSphinx and appropriate language models. The Windows x64 test bundle includes the English model; speech quality and actual devices are unverified. With no local recognizer, use typed commands instead. Spoken output uses installed OS voices; speech recognition and audio hardware require platform testing.

To explicitly send an activated recording to Gemini:

    python -m omni --provider gemini --allow-cloud --voice --stt gemini

The legacy Google free-recognizer backend is disabled pending secure transport verification. Use cloud voice only with consent of nearby speakers. Voice does not approve sensitive operations. There is no built-in always-listening cloud microphone mode.

## Local modules

    python -m omni email triage mail.eml
    python -m omni routine add morning "daily 08:00" "review tasks"
    python -m omni routine due
    python -m omni social metrics.csv
    python -m omni finance add AAPL
    python -m omni finance check AAPL=210
    python -m omni game timer upgrade 30
    python -m omni game plan 45
    python -m omni stream

The CLI handles these local module commands in interactive mode as well. Voice supports the simple assistant router only. No model text is automatically executed as commands. Reminder, search and risky transaction placeholders do not perform the indicated action.

Quote paths with spaces, for example `social "my metrics.csv"`. The CLI and local GUI treat a `social` command containing a CSV or JSON filename as a local import, even when cloud text is enabled. An ambiguous path produces usage guidance so a mistyped filename stays on the device. For general questions, omit the filename.

## Graphical desktop preview

When a Windows RC5 test executable is built, double-click it to open the desktop GUI. Quick actions use the local router; Record command captures one local English command and shows a transcript for review; Speak last reply uses the local OS voice. The AI plugin selector offers Gemini, Claude, Grok and ChatGPT via the OpenAI API. Set up a masked session-only API key or use an environment key; the selected provider shows key availability without contacting a service. Cloud text is a separate button with consent per message and the selected destination shown. Drafts stay available until explicitly discarded. See [AI plugins](docs/AI_PLUGINS.md). No microphone or cloud request at startup. The interface does not add an offline generative model or make unfinished features work. From source use `python -m omni --gui` (Tk installed); from a terminal use `OMNI.exe --cli` or any existing command.

## Windows testing prerelease

Version 0.1.1-rc.5 is a **development candidate, not a published or signed release** with source hardening. Do not use sensitive or production data. See [testing instructions and limitations](TESTING-ONLY.md) and [Windows release checks](docs/WINDOWS_RELEASE.md). GitHub provenance and checksums are not Windows publisher signatures.

## Builds and verification

**Historical warning:** v0.1.0 public downloads predate parts of the advertised source and lack these fixes. Do not rely on them for privacy or current functionality. They have not been replaced.

    python -m unittest discover -s tests -v
    python build_release.py --format zipapp

The zipapp build stages a fixed allowlist and smoke-tests the resulting artifact. Native builds require a separately reviewed and preinstalled PyInstaller; use build_release.py --format native on the target OS. Build scripts do not install or upgrade dependencies automatically. Release signing, immutable provenance, SBOM, platform-specific dependency locks and Windows/macOS/device tests remain required before distribution.

See [security model](docs/SECURITY.md), [architecture](docs/ARCHITECTURE.md), [privacy notice](PRIVACY.md), and [license](LICENSE).
