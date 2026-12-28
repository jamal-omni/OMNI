# OMNI for iOS (starter)

An iOS app **cannot be compiled or signed on Linux** — Apple requires Xcode on macOS and an Apple Developer account for distribution.

## Build steps (on a Mac)
1. Open Xcode → Create a new App project named `OMNI` (SwiftUI, iOS 16+).
2. Replace the generated `ContentView.swift` and app entry with the files in `ios/OMNI/`.
3. Set your Team/signing in Signing & Capabilities.
4. Run on a simulator/device; archive and distribute via TestFlight/App Store as desired.

The starter UI talks to the same provider concept: store API keys in the iOS Keychain, never in source.
