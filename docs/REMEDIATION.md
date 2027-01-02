# Audit remediation and release gate

Development patch; scope is the independent OMNI security/privacy audit. Do not promote the branch or historical downloads to production based only on these offline tests.

| Audit ID | Development change | Remaining validation / work |
|---|---|---|
| 01 | Fixed app IDs, absolute executable paths, no interpreter, minimal child environment | Real Windows/macOS launch and PATH/ACL review |
| 02 | Local default, dedicated offline switch, explicit cloud consent, no keyword provider switching, outbound REST restrictions | OS-level isolation and live transport integration tests |
| 03 | Push-to-talk, mandatory wake check, opt-in Gemini STT, no legacy Google fallback, no voice-only approval | Real mic/device tests; local multilingual STT; offline wake detector if continuous mode is ever added |
| 04 | Historical download warning, development version and embedded build revision, packaged smoke tests | Publish entirely new signed release only after platform verification |
| 05 | Explicit source allowlist, external staging, bounded manifest and deterministic zipapp, package test | Native packaging platform checks and artifact scanning |
| 06 | Opt-in content-free JSON metadata, POSIX permissions, size cap | Windows ACLs, existing logs, rotation/deletion UI, integrity and encryption |
| 07 | Unknown tools default blocked, placeholders never execute, sensitive voice commands cancelled | Full typed capability schema and one-use authenticated approval before introducing real action tools |
| 08 | Mandatory verified STARTTLS and exact immutable approval preview | Real SMTP integration, OAuth, certificate-failure tests against disposable server, authenticated UI |
| 09 | No implicit dependency installs; pinned direct voice dependencies; sanitized launch env; cross-platform CI definition | Platform lockfiles with hashes, secret/dependency scanning, SBOM, signing, provenance and OS vault |
| 10 | Fixed HTTPS destinations, no redirects, bounded responses, generic provider errors, cloud disabled by default | Live provider testing and separate review of mobile clients |
| 11 | Explicit privacy notice and cloud consent, no automatic provider switching | Applicable account-specific terms/legal review, redaction, data deletion UI |
| 12 | Mobile starters are outside the RC5 desktop changes | Verify key handling, review speech before upload, check on-device recognition and remote speech warnings, restrict redirects and test native builds on actual devices |
| 13 | Honest feature-status matrix, no claimed real-time data or autonomous operation | Implement verified read-only data connectors before higher-risk automation |
| 14 | False-success placeholders removed, local terminal module dispatch consistent | Unified typed UI/voice dispatcher, real scheduler, explicit status model |
| 15 | Generic awaitables handled; malformed frame handling; real streaming and default always-listening disabled | Secure actual WebSocket lifecycle, mic/speaker and cancellation tests |
| 16 | Bounded JSON/HTTP input, atomic unique temp writes, CLI validation, documented configuration and speech failures | Storage locks/migration/recovery, quotas, OS/device and installed build acceptance |

## Release checklist

- [ ] Review patch and cross-platform CI results. Test Windows/macOS native builds and hardware voice with synthetic data only.
- [ ] Validate the actual provider account policies and selected cloud destinations, SMTP and local-only behavior.
- [ ] Implement OS credential storage, Windows ACL checks, locked dependencies and scan the full dependency tree/artifacts.
- [ ] Build from a clean reviewed commit; compare manifest and checksums, generate SBOM/provenance, sign/notarize executables.
- [ ] Create a new immutable tagged release after acceptance; never silently replace v0.1.0.
- [ ] Publish updated privacy disclosures and private security-reporting route; obtain independent review before sensitive/production usage.
