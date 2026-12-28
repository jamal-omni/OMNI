import Foundation
import Security

/// Minimal Gemini REST client (generateContent) + Keychain key storage.
/// Starter code — see ../README.md for honest status (not compiled here).
enum GeminiClient {
    static let model = "gemini-flash-latest"

    enum GeminiError: LocalizedError {
        case noKey, badResponse(Int, String), emptyReply
        var errorDescription: String? {
            switch self {
            case .noKey: return "No Gemini key saved yet — paste one above and tap Save key."
            case .badResponse(let code, _):
                return "Gemini request failed (HTTP \(code))."
            case .emptyReply: return "Gemini returned an empty reply."
            }
        }
    }

    private struct RequestBody: Encodable {
        struct Content: Encodable { let parts: [Part] }
        struct Part: Encodable { let text: String }
        let contents: [Content]
    }

    private struct ResponseBody: Decodable {
        struct Candidate: Decodable { let content: Content }
        struct Content: Decodable { let parts: [Part] }
        struct Part: Decodable { let text: String? }
        let candidates: [Candidate]
    }

    private final class RejectRedirects: NSObject, URLSessionTaskDelegate {
        func urlSession(_ session: URLSession, task: URLSessionTask,
                        willPerformHTTPRedirection response: HTTPURLResponse,
                        newRequest request: URLRequest,
                        completionHandler: @escaping (URLRequest?) -> Void) {
            completionHandler(nil)
        }
    }

    static func chat(prompt: String) async throws -> String {
        guard let key = KeychainStore.load(), !key.isEmpty else {
            throw GeminiError.noKey
        }
        var request = URLRequest(url: URL(
            string: "https://generativelanguage.googleapis.com/v1beta/models/\(model):generateContent")!)
        request.httpMethod = "POST"
        request.timeoutInterval = 30
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue(key, forHTTPHeaderField: "x-goog-api-key") // header only, never URL
        request.httpBody = try JSONEncoder().encode(
            RequestBody(contents: [.init(parts: [.init(text: prompt)])]))

        let session = URLSession(configuration: .ephemeral, delegate: RejectRedirects(), delegateQueue: nil)
        defer { session.finishTasksAndInvalidate() }
        let (data, response) = try await session.data(for: request)
        guard data.count <= 4 * 1024 * 1024 else { throw GeminiError.emptyReply }
        let code = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200...299).contains(code) else {
            throw GeminiError.badResponse(code, "")
        }
        let decoded = try JSONDecoder().decode(ResponseBody.self, from: data)
        let text = decoded.candidates.first?.content.parts
            .compactMap(\.text).joined()
            .trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        guard !text.isEmpty else { throw GeminiError.emptyReply }
        return text
    }
}

/// Stores the user's own Gemini API key in the iOS Keychain
/// (this-device-only), never in source or UserDefaults.
enum KeychainStore {
    private static let service = "com.jamal.omni"
    private static let account = "gemini-api-key"

    private static var baseQuery: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: service,
         kSecAttrAccount as String: account]
    }

    static func save(_ key: String) -> Bool {
        let data = Data(key.utf8)
        let attributes: [String: Any] = [
            kSecValueData as String: data,
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
        ]
        let status = SecItemUpdate(baseQuery as CFDictionary, attributes as CFDictionary)
        if status == errSecItemNotFound {
            return SecItemAdd(baseQuery.merging(attributes) { _, new in new } as CFDictionary, nil) == errSecSuccess
        }
        return status == errSecSuccess
    }

    static func delete() -> Bool {
        let result = SecItemDelete(baseQuery as CFDictionary)
        return result == errSecSuccess || result == errSecItemNotFound
    }

    static func load() -> String? {
        var query = baseQuery
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess,
              let data = item as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }
}
