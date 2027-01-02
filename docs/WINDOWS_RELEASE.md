# Windows 0.1.1 RC5 (unsigned testing candidate)

The Windows x64 executable opens the desktop GUI by default. Use `OMNI.exe --cli` for the interactive terminal. The native workflow pins CPython 3.13.18 and verifies the hashes of the runtime and wheels, including PocketSphinx 5.1.1.

On the RC5 feature branch, the GitHub-hosted Windows runner runs the offline tests, builds the executable, checks commands with synthetic inputs and verifies bundled speech decoding without opening the microphone. It also checks that the GUI opens with no arguments and closes normally. The workflow records the build wheels, checksum, third-party notices, revision and GitHub build provenance. A complete native dependency inventory and Windows publisher signature require separate verification.

## Testing-only release gate

The maintainer has elected a no-cost unsigned testing prerelease. The public ZIP must contain the tested executable and required notices, hashes, inventories, testing limitations and verified provenance. It must not be marked as the latest stable release or described as signed. A stable release still requires the additional signature and acceptance gates below.

1. Verify the Windows workflow passed and inspect artifact and attestation.
2. Verify real Windows desktop launch and push-to-talk microphone with the user's consent; no real user audio is required in CI. Review Defender scan where available. Validate OS ACL/credential storage and production provider integration before sensitive deployment.
3. Sign the exact tested EXE with a legitimate publisher code-signing certificate or managed signing service. For a local Windows certificate use the provided sign_windows.ps1 with the explicit certificate thumbprint, installed SignTool path and CA-provided RFC3161 HTTPS timestamp endpoint. It refuses absent, invalid, untrusted or untimestamped signatures. Re-test the signed executable, compare hashes, and update provenance to cover signed bytes before distribution. Never install a self-signed root on users' computers.
4. Only after approval and verification, create a distinct immutable tagged release; retain historical v0.1.0 for provenance but mark it obsolete. Never modify old assets in place.

This candidate is not publicly trusted until Authenticode verification succeeds. Windows Defender/SmartScreen and publisher reputation are independent controls. Native Windows runner tests do not demonstrate physical microphone, macOS, iOS, Android, live provider or production readiness.

RC1 used CPython 3.11.9. Do not publish RC1. RC5 uses the portable Windows x64 runtime from the Astral python-build-standalone release 20261215 and verifies the archive SHA-256 before extraction.
