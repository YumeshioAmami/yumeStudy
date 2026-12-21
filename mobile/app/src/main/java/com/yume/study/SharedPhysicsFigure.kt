package com.yume.study

import android.content.Context
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import java.io.ByteArrayInputStream
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

internal const val PHYSICS_MIME = "application/vnd.yumestudy.physics+json"
internal const val MATH_MIME = "application/vnd.yumestudy.math+json"
internal const val EXAM_408_MIME = "application/vnd.yumestudy.exam408+json"
internal const val DRAWING_MIME = "application/vnd.yumestudy.drawing+json"
internal val FIGURE_MIME_TYPES = setOf(MOTION_MIME, PHYSICS_MIME, MATH_MIME, EXAM_408_MIME, DRAWING_MIME)
private const val figureOrigin = "https://figure.yumestudy.invalid/"

@Composable
internal fun StudyMarkdownText(text: String, modifier: Modifier = Modifier) {
    val json = remember(text) { buildJsonObject { put("markdown", text) }.toString() }
    StudyMarkdownView(json, modifier)
}

@Composable
internal fun StudyMarkdownView(json: String, modifier: Modifier = Modifier) {
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    key(dark) {
        var height by remember { mutableIntStateOf(82) }
        AndroidView(
            factory = { context ->
                createPhysicsWebView(context, json, dark) { height = it.coerceAtLeast(20) + 2 }
            },
            modifier = modifier.fillMaxWidth().height(height.dp),
            update = { view ->
                if (view.tag != json) {
                    view.tag = json
                    view.renderMessage(json)
                }
            },
            onRelease = WebView::destroy,
        )
    }
}

private fun WebView.renderMessage(json: String) {
    evaluateJavascript("window.renderStudyMessage?.($json)", null)
}

internal fun createPhysicsWebView(context: Context, json: String, dark: Boolean, onHeight: (Int) -> Unit): WebView {
    val page = figureHtml(json, dark).toByteArray(Charsets.UTF_8)
    return WebView(context).apply {
        tag = json
        setBackgroundColor(android.graphics.Color.TRANSPARENT)
        isVerticalScrollBarEnabled = true
        isHorizontalScrollBarEnabled = false
        settings.apply {
            javaScriptEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            blockNetworkLoads = true
        }
        webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView, url: String) {
                val latest = view.tag as? String ?: return
                if (latest != json) view.renderMessage(latest)
            }

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = true

            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse {
                if (request.isForMainFrame && request.url.toString() == figureOrigin) {
                    return WebResourceResponse("text/html", "UTF-8", ByteArrayInputStream(page))
                }
                val (name, type) = when (request.url.toString()) {
                    "${figureOrigin}figure.js" -> "figure.js" to "application/javascript"
                    "${figureOrigin}figure.css" -> "figure.css" to "text/css"
                    else -> return WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden",
                        emptyMap(), ByteArrayInputStream(byteArrayOf()))
                }
                return WebResourceResponse(type, "UTF-8", context.assets.open("physics/$name"))
            }
        }
        webChromeClient = object : WebChromeClient() {
            override fun onReceivedTitle(view: WebView, title: String?) {
                title?.toIntOrNull()?.let(onHeight)
            }
        }
        loadUrl(figureOrigin)
    }
}

private fun figureHtml(json: String, dark: Boolean): String {
    val source = json.replace("<", "\\u003c")
    val ink = if (dark) "#e3e7df" else "#293a31"
    val surface = if (dark) "#252d27" else "#faf8f3"
    val line = if (dark) "#46544a" else "#d7e1d7"
    return """
        <!doctype html>
        <html lang="zh-CN">
        <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src $figureOrigin; style-src $figureOrigin 'unsafe-inline'; font-src data:;">
        <link rel="stylesheet" href="figure.css">
        <style>
        :root { color-scheme:${if (dark) "dark" else "light"}; --surface:$surface; --control:$surface; --page:$surface; --line:$line;
          --muted:$ink; --accent:$ink; color:$ink; font: 14px/1.5 system-ui, sans-serif; }
        body { margin:0; }
        .message { display:flow-root; overflow-wrap:anywhere; }
        .message > :first-child { margin-block-start:0; }
        .message > :last-child { margin-block-end:0; }
        pre, .katex-display { overflow-x:auto; }
        pre { background:var(--surface); padding:0.5rem; border-radius:6px; }
        .message .physics-card { box-sizing:border-box; inline-size:100%; margin:0; }
        button, select, summary { min-height:32px; }
        .physics-query input { min-height:32px; }
        </style>
        </head>
        <body><div class="message" id="figure"></div>
        <script id="physics-data" type="application/json">$source</script>
        <script src="figure.js" defer></script></body>
        </html>
    """.trimIndent()
}
