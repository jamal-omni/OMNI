import AVFoundation
import SwiftUI

/// OMNI iOS companion: dark/cyan branding, chat, voice button, and a
/// user-entered Gemini key kept in the Keychain. Starter — see README.
struct ContentView: View {
    private struct Message: Identifiable {
        let id = UUID()
        let fromUser: Bool
        let text: String
    }

    private let bg = Color(red: 0.02, green: 0.04, blue: 0.08)       // #050B14
    private let surface = Color(red: 0.04, green: 0.11, blue: 0.18)  // #0B1B2E
    private let cyan = Color(red: 0.0, green: 0.9, blue: 1.0)        // #00E5FF

    @State private var messages: [Message] = [
        Message(fromUser: false, text: "OMNI ready. Ask me anything.")
    ]
    @State private var input = ""
    @State private var keyField = ""
    @State private var status = KeychainStore.load() == nil
        ? "Paste your Gemini API key below, then tap Save key."
        : "Gemini key saved on this device."
    @State private var isThinking = false
    @State private var speakReplies = false
    @StateObject private var speech = SpeechRecognizer()
    private let synthesizer = AVSpeechSynthesizer()

    var body: some View {
        ZStack {
            bg.ignoresSafeArea()
            VStack(spacing: 12) {
                Text("OMNI").font(.largeTitle.bold()).foregroundStyle(cyan)
                Text("One Mind, Many Instruments")
                    .font(.subheadline).foregroundStyle(.secondary)
                Text(status).font(.caption).foregroundStyle(.secondary)

                HStack {
                    SecureField("Gemini API key (Keychain)", text: $keyField)
                        .textFieldStyle(.roundedBorder)
                    Button("Save key") {
                        let key = keyField.trimmingCharacters(in: .whitespaces)
                        guard !key.isEmpty else { status = "Enter a key first."; return }
                        if KeychainStore.save(key) {
                            keyField = ""
                            status = "Key saved (Keychain, this device only)."
                        } else { status = "Key save failed." }
                    }
                    .foregroundStyle(cyan)
                }

                Button("Delete saved key") {
                    status = KeychainStore.delete() ? "Saved key deleted." : "Key deletion failed."
                    keyField = ""
                }
                Text("Send uploads text to Google Gemini. Review before sending. Avoid sensitive information.")
                    .font(.caption).foregroundStyle(.secondary)

                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 8) {
                            ForEach(messages) { message in
                                Text("\(message.fromUser ? "You" : "OMNI"): \(message.text)")
                                    .foregroundStyle(message.fromUser ? .white : cyan)
                                    .frame(maxWidth: .infinity, alignment: .leading)
                                    .padding(10)
                                    .background(surface, in: RoundedRectangle(cornerRadius: 10))
                                    .id(message.id)
                            }
                            if isThinking {
                                ProgressView().tint(cyan)
                            }
                        }
                    }
                    .onChange(of: messages.count) { _ in
                        if let last = messages.last {
                            withAnimation { proxy.scrollTo(last.id, anchor: .bottom) }
                        }
                    }
                }

                Toggle("Speak replies", isOn: $speakReplies)
                    .foregroundStyle(.white).tint(cyan)

                HStack(spacing: 8) {
                    TextField("Ask OMNI...", text: $input)
                        .textFieldStyle(.roundedBorder)
                        .onSubmit { submit(input) }
                    Button {
                        if speech.isListening {
                            speech.stop()
                            input = speech.transcript
                        } else {
                            speech.start()
                        }
                    } label: {
                        Image(systemName: speech.isListening ? "mic.fill" : "mic")
                            .foregroundStyle(speech.isListening ? .red : cyan)
                            .font(.title2)
                    }
                    .accessibilityLabel(speech.isListening ? "Stop and review" : "Voice input")
                    Button("Send to Gemini") { submit(input) }
                        .buttonStyle(.borderedProminent).tint(cyan)
                        .disabled(isThinking)
                }
                if let error = speech.errorMessage {
                    Text(error).font(.caption).foregroundStyle(.orange)
                }
            }
            .padding()
        }
        .preferredColorScheme(.dark)
        .onChange(of: speech.transcript) { heard in
            if speech.isListening { input = heard }
        }
    }

    private func submit(_ raw: String) {
        let prompt = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !prompt.isEmpty, !isThinking else { return }
        input = ""
        messages.append(Message(fromUser: true, text: prompt))
        isThinking = true
        status = "Thinking..."
        Task {
            let reply: String
            do {
                reply = try await GeminiClient.chat(prompt: prompt)
            } catch {
                reply = "Request failed (details withheld for privacy)."
            }
            messages.append(Message(fromUser: false, text: reply))
            isThinking = false
            status = "Ready."
            if speakReplies {
                synthesizer.speak(AVSpeechUtterance(string: reply))
            }
        }
    }
}
