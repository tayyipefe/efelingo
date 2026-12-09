// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/play/PsnLoginActivity.kt and the requests of Psn.kt.
import EfelingoCore
import SwiftUI
import WebKit

/// Sony's PSN sign-in page in a web view of its own (nothing is kept: a fresh, non-persistent store). The person types
/// the password into Sony's page; the app never reads it. When Sony sends the page to the redirect address, the
/// one-time code goes back; on failure a Turkish problem.
struct PsnSignInView: UIViewRepresentable {
    let finished: (_ code: String?, _ problem: String?) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(finished) }

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.navigationDelegate = context.coordinator
        if let url = URL(string: Psn.authorizeUrl()) { view.load(URLRequest(url: url)) }
        return view
    }

    func updateUIView(_ view: WKWebView, context: Context) {}

    final class Coordinator: NSObject, WKNavigationDelegate {
        private let finished: (String?, String?) -> Void
        private var done = false

        init(_ finished: @escaping (String?, String?) -> Void) { self.finished = finished }

        private func end(_ code: String?, _ problem: String?) {
            if done { return }
            done = true
            finished(code, problem)
        }

        /// True when the address ends the sign-in (Sony's redirect, or Google's page that cannot work here).
        private func caught(_ url: String) -> Bool {
            if Psn.isGoogleSignIn(url) {
                end(nil, "Google ile giriş burada çalışmaz. PSN hesabının e-postası ve şifresiyle gir.")
                return true
            }
            if !Psn.isRedirect(url) { return false }
            if let code = Psn.codeFromRedirect(url), !code.isEmpty {
                logger.info("PSN sign-in done")
                end(code, nil)
            } else {
                logger.warning("PSN sign-in not finished")
                end(nil, Psn.problemText(.noCode))
            }
            return true
        }

        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                     decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            if let url = action.request.url?.absoluteString, action.targetFrame?.isMainFrame != false, caught(url) {
                decisionHandler(.cancel)
                return
            }
            decisionHandler(.allow)
        }

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            // a cancelled redirect also ends here
            if done || (error as NSError).code == NSURLErrorCancelled { return }
            end(nil, "Sony'nin giriş sayfası açılmadı. İnternet bağlantısını kontrol edip yeniden dene.")
        }
    }
}

enum PsnSignIn {
    /// The account ID (8 bytes) for a one-time code; the access token is used once and dropped. Blocks: never on the
    /// main thread.
    static func accountId(code: String) -> Result<[UInt8], PsnFailure> {
        let token = request("POST", Psn.TOKEN_URL, form: Psn.tokenForm(code))
        guard case let .success(answer) = token else {
            if case let .failure(failure) = token { return .failure(failure) }
            return .failure(.badResponse)
        }
        let accessToken: String
        switch Psn.accessToken(answer) {
        case let .success(value): accessToken = value
        case let .failure(failure): return .failure(failure)
        }
        switch request("GET", Psn.tokenInfoUrl(accessToken), form: nil) {
        case let .success(info):
            guard let id = Psn.accountId(info) else { return .failure(.badResponse) }
            return .success(id)
        case let .failure(failure):
            return .failure(failure)
        }
    }

    private static func request(_ method: String, _ url: String, form: String?) -> Result<[String: Any], PsnFailure> {
        guard let address = URL(string: url) else { return .failure(.badResponse) }
        var request = URLRequest(url: address, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
        request.httpMethod = method
        request.setValue(Psn.basicAuth, forHTTPHeaderField: "Authorization")
        if let form {
            request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
            request.httpBody = Data(form.utf8)
        }
        let done = DispatchSemaphore(value: 0)
        var result: Result<[String: Any], PsnFailure> = .failure(.network)
        let session = URLSession(configuration: .ephemeral)
        session.dataTask(with: request) { data, response, error in
            defer { done.signal() }
            guard error == nil, let http = response as? HTTPURLResponse, let data else { return }
            let body = String(data: data, encoding: .utf8) ?? ""
            if !(200...299).contains(http.statusCode) {
                result = .failure(Psn.failure(status: http.statusCode, body: body))
                return
            }
            guard let object = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else {
                result = .failure(.badResponse)
                return
            }
            result = .success(object)
        }.resume()
        _ = done.wait(timeout: .now() + 35)
        session.finishTasksAndInvalidate()
        return result
    }
}
