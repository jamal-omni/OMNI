# OMNI security status

Development prototype, not a security certification. See ../PRIVACY.md.

## Desktop
- Local by default; cloud text requires explicit --allow-cloud and a single selected provider. OMNI_OFFLINE=1 disables implemented cloud transports. OS-wide isolation needs an external network policy.
- Registry unknown capabilities deny by default. Known sensitive placeholders never execute transactions. App names resolve to fixed absolute native executable paths; no command interpreter or arbitrary user arguments.
- Microphone recording is push-to-talk; no voice-only sensitive approval. Cloud STT must be selected explicitly and never falls back to another vendor.
- SMTP library requires an immutable exact message preview via a trusted callback, validated TLS and no bare Boolean approval. CLI is triage-only.
- REST uses HTTPS, fixed destination hosts, no redirects or ambient proxies, bounded responses and generic failure text. Live network transport is disabled pending verification.
- Metadata logging is opt-in, bounded, no raw conversation content; it is not a tamper-evident security audit.
- JSON storage uses unique private temporary files and atomic replacement. Concurrent writers, Windows ACLs, encryption and migration still require work.

## Releases
Build from a clean version-controlled revision, stage only explicit public files, verify manifest and hashes and test the packaged executable. Never ship local config, keys or caches. Require review of dependency and platform-specific lockfiles, signing, SBOM, provenance, security scans and target-OS acceptance before a public release. Do not quietly replace historical assets.

## Reporting
Do not post secrets or detailed exploitation steps in public issues. Use GitHub private vulnerability reporting if enabled or request a private maintainer contact. No security-response SLA is established.
