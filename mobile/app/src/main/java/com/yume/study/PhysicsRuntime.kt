package com.yume.study

import android.annotation.SuppressLint
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import java.io.ByteArrayInputStream
import java.io.FileNotFoundException

internal const val PHYSICS_PACK = "high_school_physics"
internal const val MATH_PACK = "high_school_math"
internal const val EXAM_MATH_PACK = "postgraduate_math"
internal const val MOTION_TOOL = "simulate_particle_motion"
internal const val OSCILLATION_TOOL = "physics_oscillation"
private const val ASSETS = "physics-runtime"
private const val ORIGIN = "https://physics-runtime.yumestudy.invalid"

internal object PhysicsRuntime {
    private val lock = Mutex()
    private var page: ComputePage? = null
    private var nextId = 0

    suspend fun execute(context: Context, name: String, arguments: String): JsonObject = lock.withLock {
        withContext(Dispatchers.Main.immediate) {
            val current = page ?: ComputePage(context.applicationContext).also { page = it }
            val id = nextId++
            val response = try {
                withTimeoutOrNull(30_000) {
                    current.ready.await()
                    current.run(id, name, arguments)
                } ?: error("Python 运行超时。")
            } catch (error: Exception) {
                withContext(NonCancellable) {
                    page = null
                    current.close()
                }
                throw error
            }
            check(response.error.isEmpty()) { response.error }
            Json.parseToJsonElement(response.result).jsonObject
        }
    }

    private data class Response(val result: String, val error: String)

    @SuppressLint("SetJavaScriptEnabled")
    private class ComputePage(context: Context) {
        val ready = CompletableDeferred<Unit>()
        private var pending: Pair<Int, CompletableDeferred<Response>>? = null
        private var rendererGone = false
        private val main = Handler(Looper.getMainLooper())
        private val view = WebView(context).apply {
            settings.javaScriptEnabled = true
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.blockNetworkLoads = true
            addJavascriptInterface(object {
                @JavascriptInterface
                fun receive(id: Int, result: String, error: String) {
                    main.post {
                        pending?.takeIf { it.first == id }?.second?.complete(Response(result, error))
                    }
                }
            }, "StudyPhysics")
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = true

                override fun onPageFinished(view: WebView, url: String) {
                    if (url == "$ORIGIN/index.html") ready.complete(Unit)
                }

                override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                    rendererGone = true
                    val error = IllegalStateException("物理计算进程已退出。")
                    ready.completeExceptionally(error)
                    pending?.second?.completeExceptionally(error)
                    if (page === this@ComputePage) page = null
                    view.destroy()
                    return true
                }

                override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse {
                    val url = request.url
                    val name = url.lastPathSegment
                    if (request.method != "GET" || url.scheme != "https" || url.host != "physics-runtime.yumestudy.invalid" ||
                        name == null || url.path != "/$name" || !name.matches(Regex("[A-Za-z0-9._-]+"))) {
                        return emptyResponse(403, "Forbidden")
                    }
                    val mime = when (name.substringAfterLast('.')) {
                        "html" -> "text/html"
                        "js" -> "application/javascript"
                        "json" -> "application/json"
                        "py" -> "text/plain"
                        "wasm" -> "application/wasm"
                        else -> "application/octet-stream"
                    }
                    val stream = try {
                        context.assets.open("$ASSETS/$name")
                    } catch (_: FileNotFoundException) {
                        return emptyResponse(404, "Not Found")
                    }
                    val headers = if (name in setOf("worker.js", "sandbox-worker.js")) mapOf(
                        "Content-Security-Policy" to "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'",
                    ) else emptyMap()
                    return WebResourceResponse(mime, "UTF-8", 200, "OK", headers, stream)
                }
            }
            loadUrl("$ORIGIN/index.html")
        }

        suspend fun run(id: Int, name: String, arguments: String): Response {
            val result = CompletableDeferred<Response>()
            pending = id to result
            try {
                view.evaluateJavascript("typeof window.runTool === 'function' && " +
                    "(window.runTool($id, ${JsonPrimitive(name)}, ${JsonPrimitive(arguments)}), true)") {
                    if (it != "true") result.completeExceptionally(IllegalStateException("物理计算页面未能启动。"))
                }
                return result.await()
            } finally {
                pending = null
            }
        }

        fun close() {
            if (!rendererGone) view.destroy()
        }
    }

    private fun emptyResponse(code: Int, reason: String) =
        WebResourceResponse("text/plain", "UTF-8", code, reason, emptyMap(), ByteArrayInputStream(byteArrayOf()))
}
