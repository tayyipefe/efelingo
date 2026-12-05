// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of the pure parts of tv/app/src/main/kotlin/com/efe/altyazitr/play/Psn.kt; the two requests to Sony are
// made by the app (Play/PsnSignIn.swift).
import Foundation

/// Where a PSN sign-in ended and why; each is told to the person differently.
public enum PsnFailure: Error, Equatable {
    case noCode, refused, rateLimited, http, network, badResponse
}

/// The PSN account ID that PS5 pairing needs. The person signs in on Sony's own page; the app never sees the password.
/// The flow and the client values come from chiaki-ng (gui/src/psnaccountid.cpp) by way of CouchSubs' PsnAccount.
public enum Psn {
    static let CLIENT_ID = "ba495a24-818c-472b-b12d-ff231c1b5745"
    static let CLIENT_SECRET = "mvaiZkRsAsI1IBkY"
    public static let TOKEN_URL = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/token"
    static let AUTHORIZE_URL = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/authorize"
    static let SCOPE =
        "psn:clientapp referenceDataService:countryConfig.read pushNotification:webSocket.desktop.connect sessionManager:remotePlaySession.system.update"
    public static let REDIRECT_PREFIX = "https://remoteplay.dl.playstation.net/remoteplay/redirect"

    /// Sony's sign-in page, opened in the app's own web view.
    public static func authorizeUrl() -> String {
        AUTHORIZE_URL + "?" + query([
            ("service_entity", "urn:service-entity:psn"),
            ("response_type", "code"),
            ("client_id", CLIENT_ID),
            ("redirect_uri", REDIRECT_PREFIX),
            ("scope", SCOPE),
            ("request_locale", "en_US"),
            ("ui", "pr"),
            ("service_logo", "ps"),
            ("layout_type", "popup"),
            ("smcid", "remoteplay"),
            ("prompt", "always"),
            ("PlatformPrivacyWs1", "minimal"),
        ])
    }

    public static func isRedirect(_ url: String) -> Bool { url.hasPrefix(REDIRECT_PREFIX) }

    /// Google refuses to sign in inside a web view, so Sony's "Google" button cannot work here.
    public static func isGoogleSignIn(_ url: String) -> Bool {
        URLComponents(string: url)?.host?.lowercased() == "accounts.google.com"
    }

    /// The one-time code in the address Sony sends the page to after the sign-in.
    public static func codeFromRedirect(_ url: String) -> String? { isRedirect(url) ? queryValue(url, "code") : nil }

    /// Sony's error when it did not finish the sign-in (such as "access_denied: ..."), else nil.
    public static func errorFromRedirect(_ url: String) -> String? {
        guard isRedirect(url), let error = queryValue(url, "error"), !error.isEmpty else { return nil }
        let description = queryValue(url, "error_description")?.replacingOccurrences(of: "+", with: " ")
        return error + ((description ?? "").isEmpty ? "" : ": \(description!)")
    }

    /// The form that trades the one-time code for a token.
    public static func tokenForm(_ code: String) -> String {
        query([("grant_type", "authorization_code"), ("code", code), ("scope", SCOPE), ("redirect_uri", REDIRECT_PREFIX)])
    }

    /// The address that tells whose a token is.
    public static func tokenInfoUrl(_ accessToken: String) -> String { "\(TOKEN_URL)/\(encode(accessToken))" }

    public static var basicAuth: String {
        "Basic " + Data("\(CLIENT_ID):\(CLIENT_SECRET)".utf8).base64EncodedString()
    }

    /// The decimal user_id as 8 little-endian bytes.
    public static func accountIdBytes(_ userId: String) -> [UInt8]? {
        guard !userId.isEmpty, userId.allSatisfy({ ("0"..."9").contains($0) }), let value = UInt64(userId) else { return nil }
        return (0..<8).map { UInt8(truncatingIfNeeded: value >> (8 * UInt64($0))) }
    }

    /// The stored form, the same as the desktop apps': base64.
    public static func accountIdText(_ bytes: [UInt8]) -> String { Data(bytes).base64EncodedString() }

    /// A base64 account ID: whitespace is dropped and it must decode to exactly 8 bytes (12 characters).
    public static func accountIdFromBase64(_ text: String?) -> [UInt8]? {
        guard let text else { return nil }
        let trimmed = text.filter { !$0.isWhitespace }
        guard trimmed.count == 12, let data = Data(base64Encoded: trimmed), data.count == 8 else { return nil }
        return [UInt8](data)
    }

    /// What the person reads when the sign-in failed.
    public static func problemText(_ failure: PsnFailure?) -> String {
        switch failure {
        case .refused: return "Sony girişi kabul etmedi. Yeniden dene."
        case .rateLimited: return "Sony çok fazla deneme olduğunu söyledi. Biraz bekleyip yeniden dene."
        case .network: return "Sony'ye ulaşılamadı. İnternet bağlantısını kontrol et."
        case .noCode: return "Sony girişi tamamlamadı. Yeniden dene."
        default: return "Sony'den beklenmeyen bir cevap geldi. Biraz sonra yeniden dene."
        }
    }

    /// The failure for an answer that was not 2xx.
    public static func failure(status: Int, body: String) -> PsnFailure {
        let error = errorBody(body)
        if status == 429 || looksRateLimited(error) { return .rateLimited }
        if status == 400 || status == 401 || status == 403 { return .refused }
        return .http
    }

    /// The access token in Sony's token answer, or the failure it says.
    public static func accessToken(_ answer: [String: Any]) -> Result<String, PsnFailure> {
        if let token = answer["access_token"] as? String { return .success(token) }
        guard let error = sonyError(answer) else { return .failure(.badResponse) }
        return .failure(looksRateLimited(error) ? .rateLimited : .refused)
    }

    /// The account ID in Sony's token information answer.
    public static func accountId(_ info: [String: Any]) -> [UInt8]? {
        switch info["user_id"] {
        case let text as String: return accountIdBytes(text)
        case let number as NSNumber: return accountIdBytes(number.stringValue)
        default: return nil
        }
    }

    static func looksRateLimited(_ text: String?) -> Bool {
        guard let text = text?.lowercased() else { return false }
        return ["too many", "too_many", "rate limit"].contains { text.contains($0) }
    }

    private static func errorBody(_ text: String) -> String? {
        if text.trimmed.isEmpty { return nil }
        if let data = text.data(using: .utf8), let root = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any],
           let error = sonyError(root) { return error }
        return String(text.trimmed.prefix(200))
    }

    private static func sonyError(_ root: [String: Any]) -> String? {
        func text(_ name: String) -> String? {
            switch root[name] {
            case let value as String: return value
            case let value as NSNumber: return value.stringValue
            default: return nil
            }
        }
        guard let error = text("error"), !error.isEmpty else { return nil }
        let description = text("error_description") ?? ""
        let code = text("error_code") ?? ""
        return error + (description.isEmpty ? "" : ": \(description)") + (code.isEmpty ? "" : " (\(code))")
    }

    private static func queryValue(_ url: String, _ wanted: String) -> String? {
        guard let question = url.firstIndex(of: "?") else { return nil }
        let raw = url[url.index(after: question)...].split(separator: "#").first.map(String.init) ?? ""
        for pair in raw.split(separator: "&") where !pair.isEmpty {
            let parts = pair.split(separator: "=", maxSplits: 1, omittingEmptySubsequences: false)
            let name = String(parts[0]).removingPercentEncoding ?? String(parts[0])
            if name == wanted {
                guard parts.count > 1 else { return "" }
                return String(parts[1]).removingPercentEncoding ?? String(parts[1])
            }
        }
        return nil
    }

    /// Encodes like the Mac app's URLComponents: characters allowed in a query (":" and "/" too) stay as they are.
    static func query(_ items: [(String, String)]) -> String {
        items.map { encode($0.0) + "=" + encode($0.1) }.joined(separator: "&")
    }

    private static let allowed = Set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~:/?@!$'()*,;".utf8)

    static func encode(_ text: String) -> String {
        var result = ""
        for byte in text.utf8 {
            if allowed.contains(byte) { result.append(Character(Unicode.Scalar(byte))) } else { result += String(format: "%%%02X", byte) }
        }
        return result
    }
}
