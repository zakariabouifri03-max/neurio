package com.zakariavr.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Toast
import com.zakariavr.app.ui.Ui

/**
 * Full-screen2D browser (Android WebView) with a URL bar and a
 * "send to VR screen" action. Respects Android security: file access stays
 * inside the WebView sandbox, no extra permissions are requested.
 */
class BrowserActivity : android.app.Activity() {

    private lateinit var webView: WebView
    private lateinit var urlBar: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        AppRuntime.init(application)

        val root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setBackgroundColor(Ui.BG)

        val bar = LinearLayout(this)
        bar.orientation = LinearLayout.HORIZONTAL
        bar.setBackgroundColor(0xFF080B14.toInt())
        bar.setPadding(Ui.dp(8, this), Ui.dp(8, this), Ui.dp(8, this), Ui.dp(8, this))

        urlBar = EditText(this)
        urlBar.setTextColor(Ui.TEXT)
        urlBar.setHintTextColor(Ui.TEXT_DIM)
        urlBar.setBackgroundColor(Ui.PANEL)
        urlBar.setText(AppRuntime.prefs.browserUrl)
        urlBar.isSingleLine = true
        urlBar.layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)

        val go = Ui.button(this, "Go") { navigate() }
        val sendVr = Ui.button(this, "→ VR", accent = false) {
            AppRuntime.pendingWebUrl = urlBar.text.toString()
            AppRuntime.prefs.browserUrl = urlBar.text.toString()
            val target = AppRuntime.targetScreenForNewSource()
            AppRuntime.workspace.patch(target.id) {
                it.copy(
                    source = com.zakariavr.vrcore.workspace.ScreenSource.WEBVIEW,
                    sourceRef = urlBar.text.toString(),
                )
            }
            AppRuntime.syncContent()
            Toast.makeText(this, "Loaded into VR screen", Toast.LENGTH_SHORT).show()
        }
        bar.addView(urlBar)
        bar.addView(go)
        bar.addView(sendVr)

        webView = WebView(this)
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.settings.useWideViewPort = true
        webView.settings.loadWithOverviewMode = true
        webView.webViewClient = WebViewClient()
        webView.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView?, newProgress: Int) {
                title = "ZAKARIA Browser $newProgress%"
            }
        }

        root.addView(bar)
        root.addView(
            webView,
            LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f),
        )
        setContentView(root)

        val start = AppRuntime.prefs.browserUrl
        if (start.isNotEmpty() && start != "https://") webView.loadUrl(start)
    }

    private fun navigate() {
        var u = urlBar.text.toString().trim()
        if (u.isEmpty()) return
        if (!u.contains("://")) u = if (u.contains('.')) "https://$u" else "https://www.google.com/search?q=$u"
        urlBar.setText(u)
        AppRuntime.prefs.browserUrl = u
        webView.loadUrl(u)
    }

    override fun onBackPressed() {
        if (webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        webView.destroy()
        super.onDestroy()
    }

    @Suppress("UNUSED_PARAMETER")
    fun onVideoPicked(uri: Uri) = Unit
}
