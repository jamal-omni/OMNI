import SwiftUI

struct ContentView: View {
    @State private var input = ""
    @State private var output = "OMNI ready. One Mind, Many Instruments."

    var body: some View {
        VStack(spacing: 16) {
            Text("OMNI").font(.largeTitle).bold()
            Text("One Mind, Many Instruments").foregroundStyle(.secondary)
            Text(output).frame(maxWidth: .infinity, alignment: .leading)
            HStack {
                TextField("Ask OMNI...", text: $input)
                    .textFieldStyle(.roundedBorder)
                Button("Send") {
                    // TODO: call Gemini/Grok provider; keys from Keychain only.
                    output = "You said: \(input)"
                    input = ""
                }
            }
        }
        .padding()
    }
}
