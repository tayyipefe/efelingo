// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.net.http.SslError
import android.os.Bundle
import android.util.Log
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.RenderProcessGoneDetail
import android.webkit.SslErrorHandler
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebStorage
import android.webkit.WebView
import android.webkit.WebViewClient

/**
 * Sony's PSN sign-in page in a web view. The person types the password into Sony's page; the app never reads it.
 * When Sony sends the page to the redirect address, the one-time code goes back with setResult ([EXTRA_CODE]) and the
 * page's cookies and storage are wiped. On failure the result is RESULT_CANCELED with a Turkish [EXTRA_PROBLEM].
 */
class PsnLoginActivity : Activity() {
    private var web: WebView? = null
    private var done = false

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        val view = try {
            WebView(this)
        } catch (error: RuntimeException) {
            // no web view installed, or it is being updated
            Log.w(TAG, "web view unavailable", error)
            end(null, "Bu telefonda web sayfası açılamadı. Android System WebView güncel mi?")
            return
        }
        web = view
        // JavaScript only because Sony's page is a script page; nothing of ours runs in it
        view.settings.javaScriptEnabled = true
        view.settings.domStorageEnabled = true
        val cookies = CookieManager.getInstance()
        cookies.setAcceptCookie(true)
        // Sony's sign-in sets cookies from its other domains
        cookies.setAcceptThirdPartyCookies(view, true)
        view.webViewClient = Client()
        setContentView(view)
        // a fresh sign-in: nothing of an earlier one is left
        WebStorage.getInstance().deleteAllData()
        cookies.removeAllCookies { if (!done) view.loadUrl(Psn.authorizeUrl()) }
    }

    override fun onDestroy() {
        drop()
        wipe()
        super.onDestroy()
    }

    /** Takes the web view off the screen and frees it. */
    private fun drop() {
        web?.let { view ->
            (view.parent as? ViewGroup)?.removeView(view)
            view.destroy()
        }
        web = null
    }

    private fun wipe() {
        try {
            WebStorage.getInstance().deleteAllData()
            CookieManager.getInstance().removeAllCookies(null)
        } catch (error: RuntimeException) {
            Log.w(TAG, "web data not wiped", error)
        }
    }

    /** Ends with the code (success) or a problem to show (null: the person just left). */
    private fun end(code: String?, problem: String?) {
        if (done) return
        done = true
        val result = Intent().putExtra(EXTRA_CODE, code).putExtra(EXTRA_PROBLEM, problem)
        setResult(if (code != null) RESULT_OK else RESULT_CANCELED, result)
        finish()
    }

    /** True when the address ends the sign-in (Sony's redirect, or Google's page that cannot work here). */
    private fun caught(url: String): Boolean {
        if (Psn.isGoogleSignIn(url)) {
            end(null, "Google ile giriş burada çalışmaz. PSN hesabının e-postası ve şifresiyle gir.")
            return true
        }
        if (!Psn.isRedirect(url)) return false
        val code = Psn.codeFromRedirect(url)
        if (!code.isNullOrEmpty()) {
            Log.i(TAG, "PSN sign-in done")
            end(code, null)
        } else {
            Log.w(TAG, "PSN sign-in not finished: ${Psn.errorFromRedirect(url) ?: "no code"}")
            end(null, "Sony girişi tamamlamadı. Yeniden dene.")
        }
        return true
    }

    private inner class Client : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean =
            request.isForMainFrame && caught(request.url.toString())

        override fun onPageStarted(view: WebView, url: String, favicon: Bitmap?) {
            // not every redirect (such as the one after a form post) passes shouldOverrideUrlLoading
            if (caught(url)) view.stopLoading()
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (!request.isForMainFrame || Psn.isRedirect(request.url.toString())) return
            Log.w(TAG, "sign-in page error ${error.errorCode} on ${request.url.host}")
            end(null, "Sony'nin giriş sayfası açılmadı. İnternet bağlantısını kontrol edip yeniden dene.")
        }

        @SuppressLint("WebViewClientOnReceivedSslError")
        override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
            handler.cancel()
            Log.w(TAG, "sign-in page SSL error ${error.primaryError}")
            end(null, "Sony'nin giriş sayfası güvenli açılamadı. Telefonun saati doğru mu?")
        }

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            // returning true keeps the app alive; the dead web view must go, and the sign-in ends
            drop()
            end(null, "Giriş sayfası kapandı. Yeniden dene.")
            return true
        }
    }

    companion object {
        const val EXTRA_CODE = "code"
        const val EXTRA_PROBLEM = "problem"
        private const val TAG = "AltyaziTR"
    }
}
