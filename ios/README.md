# OMNI for iOS (starter companion)

SwiftUI companion in `OMNI/`: OMNI dark/cyan UI, chat transcript + input,
push-to-talk **voice button** (`SFSpeechRecognizer`), optional spoken
replies (`AVSpeechSynthesizer`), and Gemini REST chat
(`gemini-flash-latest`, `generateContent`).

- `OMNIApp.swift` — app entry, forced dark scheme.
- `ContentView.swift` — chat UI, key entry, voice/send controls.
- `GeminiClient.swift` — Gemini REST client + Keychain key storage.
- `SpeechRecognizer.swift` — mic capture + transcription.

**Honest status:** starter source only. An iOS app **cannot be compiled
or signed on Linux** — this code has not been built or device-tested
here. Apple requires Xcode on macOS, and an Apple Developer account for
TestFlight/App Store distribution. No Xcode project is included yet.

## Build steps (on a Mac)

1. Xcode → **Create a new App project** named `OMNI` (SwiftUI, iOS 16+).
2. Replace/add the four Swift files from `ios/OMNI/` into the app target
   (delete the generated `ContentView.swift` / app entry first, or
   overwrite them; keep only one `@main`).
3. In the target's **Info** tab add usage descriptions (required, or the
   app crashes when voice is tapped):
   - `NSMicrophoneUsageDescription` — "OMNI uses the microphone for voice commands."
   - `NSSpeechRecognitionUsageDescription` — "OMNI transcribes your voice commands."
4. Set your Team/signing in **Signing & Capabilities**.
5. Run on a simulator/device; archive and distribute via
   TestFlight/App Store as desired. (Speech recognition needs a real
   device or a simulator with mic input configured.)

## API key handling

- The user pastes their own Gemini API key in-app; it is stored in the
  **iOS Keychain** (`kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`),
  never in source or `UserDefaults`.
- The key is sent only as the `x-goog-api-key` header to Google's
  `generativelanguage.googleapis.com` endpoint.
- Mic/speech permission is requested only when the voice button is
  first tapped; typing works without it.

## Known starter limits

- Single-turn chat (no conversation memory sent to the model yet).
- Push-to-talk only: no wake word / always-listening on iOS, and
  recognition language follows the device locale.
- No offline mode: chat needs internet and a valid Gemini key.

## Privacy hardening (untested source)
The starter requests on-device recognition and refuses speech when unavailable. Stop records a transcript for review, not automatic sending. Keychain save/delete status is checked, Gemini redirects are rejected and error details are withheld. Verify real device behavior, App Transport Security, permissions, backup policy and privacy disclosures before distribution.
