package com.yume.study

import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayInputStream

private const val previewOrigin = "https://preview.yumestudy.invalid/"
private val pdfResource = Regex("pdf/(cmaps/[A-Za-z0-9_-]+\\.bcmap|standard_fonts/[A-Za-z0-9_.-]+\\.(pfb|ttf))")

@Composable
internal fun PreviewFileButton(name: String, mime: String, read: () -> ByteArray?) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var bytes by remember(name) { mutableStateOf<ByteArray?>(null) }
    var status by remember(name) { mutableStateOf("") }
    TextButton(onClick = {
        status = "正在读取…"
        scope.launch {
            try {
                bytes = withContext(Dispatchers.IO) { read() ?: error("文件尚未同步到本机。") }
                status = ""
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                status = error.message ?: "无法预览"
            }
        }
    }) { Text("预览 $name") }
    if (status.isNotEmpty()) Text(status, style = MaterialTheme.typography.bodySmall)
    bytes?.let { data ->
        Dialog(onDismissRequest = { bytes = null }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
            Surface(Modifier.fillMaxSize()) {
                Column {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(name, Modifier.weight(1f).padding(12.dp), maxLines = 2)
                        TextButton(onClick = { bytes = null }) { Text("关闭") }
                    }
                    AndroidView(factory = {
                        WebView(context).apply {
                            settings.javaScriptEnabled = true
                            settings.allowFileAccess = false
                            settings.allowContentAccess = false
                            settings.blockNetworkLoads = true
                            webViewClient = object : WebViewClient() {
                                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = true
                                override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse {
                                    val url = request.url.toString()
                                    if (!url.startsWith(previewOrigin)) return forbidden()
                                    val path = request.url.path?.removePrefix("/") ?: return forbidden()
                                    if (path == "document") return WebResourceResponse(mime.ifBlank { "application/octet-stream" }, null, ByteArrayInputStream(data))
                                    val type = when {
                                        path == "index.html" -> "text/html"
                                        path == "yumestudy.js" || path == "pdf.worker.min.mjs" -> "application/javascript"
                                        pdfResource.matches(path) -> "application/octet-stream"
                                        else -> return forbidden()
                                    }
                                    return WebResourceResponse(type, null, context.assets.open("preview/$path"))
                                }
                            }
                            loadUrl(previewOrigin + "index.html?name=" + java.net.URLEncoder.encode(name, "UTF-8") + "&mime=" + java.net.URLEncoder.encode(mime, "UTF-8"))
                        }
                    }, modifier = Modifier.fillMaxWidth().weight(1f), onRelease = WebView::destroy)
                }
            }
        }
    }
}

private fun forbidden() = WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", emptyMap(), ByteArrayInputStream(byteArrayOf()))
