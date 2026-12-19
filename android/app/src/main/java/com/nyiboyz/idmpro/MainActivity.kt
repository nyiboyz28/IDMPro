package com.nyiboyz.idmpro

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.google.zxing.integration.android.IntentIntegrator

/**
 * IDM Pro by Nyiboyz — Android companion app.
 *
 * The download engine runs in the desktop app (Server mode). This
 * app connects to it over the home Wi-Fi with the full responsive
 * UI: scan the server QR code once, log in, then download, manage
 * the library and save finished files to the phone. Links shared
 * from other apps land in the download box automatically.
 *
 * Personal, non-commercial use only. Copyright (c) 2026 Nyiboyz.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var pendingSharedText: String? = null

    private val prefs by lazy {
        getSharedPreferences("idmpro", Context.MODE_PRIVATE)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        webView = WebView(this).apply {
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.allowFileAccess = false
            settings.mediaPlaybackRequiresUserGesture = false
            webViewClient = object : WebViewClient() {
                override fun onPageFinished(view: WebView?, url: String?) {
                    injectSharedText()
                }
            }
            webChromeClient = object : WebChromeClient() {
                override fun onShowFileChooser(
                    view: WebView?,
                    callback: ValueCallback<Array<Uri>>?,
                    params: FileChooserParams?
                ): Boolean {
                    filePathCallback?.onReceiveValue(null)
                    filePathCallback = callback
                    val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                        type = "text/plain"
                        addCategory(Intent.CATEGORY_OPENABLE)
                    }
                    @Suppress("DEPRECATION")
                    startActivityForResult(
                        Intent.createChooser(intent, "Import links .txt"), 42
                    )
                    return true
                }
            }
            setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
                val fileName = URLUtil.guessFileName(url, contentDisposition, mimeType)
                val request = DownloadManager.Request(Uri.parse(url)).apply {
                    setMimeType(mimeType)
                    addRequestHeader("User-Agent", userAgent)
                    CookieManager.getInstance().getCookie(url)?.let {
                        addRequestHeader("Cookie", it)
                    }
                    setTitle(fileName)
                    setDescription("IDM Pro by Nyiboyz")
                    setNotificationVisibility(
                        DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED
                    )
                    setDestinationInExternalPublicDir(
                        Environment.DIRECTORY_DOWNLOADS, fileName
                    )
                }
                val manager = getSystemService(DOWNLOAD_SERVICE) as DownloadManager
                manager.enqueue(request)
                Toast.makeText(
                    this@MainActivity, "Saving $fileName to Downloads",
                    Toast.LENGTH_SHORT
                ).show()
            }
        }
        setContentView(webView)

        handleShareIntent(intent)
        val savedUrl = prefs.getString("server_url", null)
        if (savedUrl.isNullOrBlank()) {
            showConnectDialog()
        } else {
            webView.loadUrl(savedUrl)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleShareIntent(intent)
        injectSharedText()
    }

    private fun handleShareIntent(intent: Intent?) {
        if (intent?.action == Intent.ACTION_SEND &&
            intent.type?.startsWith("text/") == true
        ) {
            pendingSharedText =
                intent.getStringExtra(Intent.EXTRA_TEXT)?.trim()
        }
    }

    private fun injectSharedText() {
        val text = pendingSharedText ?: return
        val escaped = text
            .replace("\\", "\\\\").replace("'", "\\'")
            .replace("\n", "\\n").replace("\r", "")
        webView.evaluateJavascript(
            """
            (function(){
              var box=document.getElementById('urls');
              if(box){
                box.value=[box.value.trim(),'$escaped'].filter(Boolean).join('\n');
                box.scrollIntoView({behavior:'smooth'});
                box.focus();
              }
            })();
            """.trimIndent(), null
        )
        pendingSharedText = null
    }

    private fun showConnectDialog() {
        val padding = (20 * resources.displayMetrics.density).toInt()
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding / 2, padding, 0)
        }
        val message = TextView(this).apply {
            text = "Start IDM Pro on your PC in Server mode, then scan " +
                "the QR code in Guide → Phone / server mode, or type " +
                "the Wi-Fi address shown there.\n\n" +
                "IDM Pro by Nyiboyz · Personal, non-commercial use only"
        }
        val input = EditText(this).apply {
            hint = "http://192.168.1.10:5000"
            setText(prefs.getString("server_url", ""))
            inputType = android.text.InputType.TYPE_TEXT_VARIATION_URI
        }
        layout.addView(message)
        layout.addView(input)

        AlertDialog.Builder(this)
            .setTitle("Connect to IDM Pro")
            .setView(layout)
            .setPositiveButton("Connect") { _, _ ->
                connect(input.text.toString())
            }
            .setNeutralButton("Scan QR code") { _, _ ->
                IntentIntegrator(this)
                    .setPrompt("Scan the IDM Pro server QR code")
                    .setBeepEnabled(false)
                    .setOrientationLocked(false)
                    .initiateScan()
            }
            .setCancelable(false)
            .show()
    }

    private fun connect(rawUrl: String) {
        var url = rawUrl.trim()
        if (url.isEmpty()) {
            showConnectDialog()
            return
        }
        if (!url.startsWith("http://") && !url.startsWith("https://")) {
            url = "http://$url"
        }
        prefs.edit().putString("server_url", url).apply()
        webView.loadUrl(url)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(
        requestCode: Int, resultCode: Int, data: Intent?
    ) {
        val scan = IntentIntegrator.parseActivityResult(
            requestCode, resultCode, data
        )
        if (scan != null) {
            if (scan.contents != null) connect(scan.contents)
            else if (prefs.getString("server_url", null).isNullOrBlank()) {
                showConnectDialog()
            }
            return
        }
        if (requestCode == 42) {
            val result = if (resultCode == Activity.RESULT_OK) {
                WebChromeClient.FileChooserParams.parseResult(resultCode, data)
            } else null
            filePathCallback?.onReceiveValue(result)
            filePathCallback = null
            return
        }
        super.onActivityResult(requestCode, resultCode, data)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (webView.canGoBack()) webView.goBack()
        else super.onBackPressed()
    }

    /** Long-press the app icon area in future: change server. */
    fun changeServer() {
        prefs.edit().remove("server_url").apply()
        showConnectDialog()
    }
}
