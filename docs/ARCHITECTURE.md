# OMNI architecture (development)

- Local CLI/voice router invokes a small fixed tool registry. Unknown capabilities are blocked. Explicit local module CLI commands parse data with no cloud dependency. The voice router is not the full module CLI.
- Cloud text is an optional, explicitly consented single-provider path; model output is text, never executed as a tool command.
- Push-to-talk voice supports selected speech recognition backends, then checks the wake word before dispatch. The live network path and default always-listening capture are disabled.
- Local JSON storage uses bounded reads and atomic unique temporary writes. Metadata logging is opt-in.
- SMTP is a separate, explicitly approved library boundary, not a tool callable from model output.
- Source and artifacts are not interchangeable: staged builds and packaged smoke tests verify a revision. Native/mobile platform validation and signing remain outstanding.
