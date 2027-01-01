# OMNI v0.1.1-rc.5 — UNSIGNED TESTING ONLY

This is an experimental Windows x64 desktop GUI and CLI prototype, not a stable, production-ready or security-certified release. The application has no Windows Authenticode publisher signature. Do not disable Defender, SmartScreen or other Windows protection to run it. Do not use sensitive or production information, real account credentials or production API keys. Start with harmless synthetic commands and OMNI_OFFLINE=1. Offline mode blocks implemented OMNI cloud transports; it is not an OS-level firewall.

Extract the entire ZIP together (do not redistribute the standalone EXE without its accompanying license notices). Verify its SHA-256 against the published checksum and use GitHub artifact attestations for build provenance. A checksum/provenance attestation is not a publisher signature or malware verdict.

The ZIP includes the OMNI MIT license, Python distribution license (including Microsoft Distributable Code conditions), wheel notices, native-runtime notice texts with provenance, a build-dependency SPDX inventory and a frozen-file inventory. These are not a complete independently audited native SBOM. By redistributing Microsoft Distributable Code, comply with the additional Windows conditions in Python-LICENSE.txt; the code is licensed under the applicable third-party terms, not solely the OMNI MIT license.

Double-click `OMNI.exe` for the GUI. It starts in local mode, with quick action buttons, a conversation panel, and local voice transcript review. No cloud or microphone access occurs automatically. Select `Record command` and say “Omni, time”; review the recognized text before sending. Use only synthetic test data.

Advanced commands remain available in Windows PowerShell from the extracted folder:
```powershell
$env:OMNI_OFFLINE = "1"
.\OMNI.exe --version
.\OMNI.exe --self-test
.\OMNI.exe time
```
The self-test never accesses the physical microphone. Live providers, physical microphone, macOS/mobile, independent reproducibility and sensitive-data readiness are not verified. The local voice model is limited to its bundled English model; type commands if speech is unavailable. Report issues using the repository's security reporting instructions; do not publish credentials, raw personal data or audio.
