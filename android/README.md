# OMNI for Android (starter companion)

A single-file Kotlin companion in `MainActivity.kt`: OMNI dark/cyan UI,
chat transcript + input, push-to-talk **Voice** button (system speech
recognizer), optional spoken replies (device TTS), and Gemini REST chat
(`gemini-flash-latest`, `generateContent`).

**Honest status:** this is starter source, not a finished/store-ready app.
It was written to be dropped into a new Android Studio project; it has
not been compiled or device-tested in this repo (no Android SDK here).
No Gradle project, icon, or signing config is included yet.

## Build (Android Studio)

1. Android Studio → **New Project → Empty Views Activity**, name `OMNI`,
   package `com.jamal.omni`, language Kotlin, **minimum SDK 23+**
   (required for the Android KeyStore AES key used below).
2. Replace the generated `MainActivity.kt` with this folder's file
   (keep the `com.jamal.omni` package line, or adjust it to your package).
3. In `AndroidManifest.xml` add:
   ```xml
   <uses-permission android:name="android.permission.INTERNET" />
   <uses-permission android:name="android.permission.RECORD_AUDIO" />
   <!-- Lets Android 11+ see the speech-recognition service: -->
   <queries>
       <intent>
           <action android:name="android.speech.RecognitionService" />
       </intent>
   </queries>
   ```
   No storage permission is needed or requested.
4. Run on a device/emulator (▶). For a release APK/AAB use
   **Build → Generate Signed App Bundle / APK** with your own keystore.

## API key handling

- The user pastes their own Gemini API key in-app. It is encrypted with
  AES/GCM using a non-exportable **Android KeyStore** key; only the
  ciphertext is kept in private SharedPreferences. Nothing is in source.
- The key is sent only as the `x-goog-api-key` header to Google's
  `generativelanguage.googleapis.com` endpoint.
- Microphone permission is requested only when **Voice** is first tapped;
  typing works without it.

## Known starter limits

- Single-turn chat (no conversation memory sent to the model yet).
- Voice uses the system recognizer UI; no wake word / always-listening
  on mobile, and recognition quality/language depend on the device.
- Uses the deprecated `startActivityForResult` for simplicity; migrate
  to the Activity Result API when growing this into a full project.
- No offline mode: chat needs internet and a valid Gemini key.

## Privacy hardening (untested source)
Before distribution configure the manifest application with android:allowBackup="false" and android:usesCleartextTraffic="false", and verify backup exclusions on target Android versions. Key deletion and save failure handling are implemented in the starter source; test them on-device. The system recognizer receives an offline preference, not a guarantee; an explicit warning precedes recording and the transcript is reviewed before sending to Gemini. Redirects are disabled. No mobile build or security claim is established.
