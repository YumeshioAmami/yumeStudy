package com.yume.study

import android.util.Base64
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import org.jsoup.Jsoup
import org.jsoup.parser.Parser
import java.util.Locale
import java.util.concurrent.TimeUnit

internal object StudyWebSearch {
    const val TOOL = "search_web"

    private val endpoint = "https://www.bing.com/search".toHttpUrl()
    private val client = OkHttpClient.Builder().callTimeout(20, TimeUnit.SECONDS).build()

    fun execute(arguments: String): String {
        val query = Json.parseToJsonElement(arguments).jsonObject["query"]?.jsonPrimitive?.contentOrNull?.trim()
        require(!query.isNullOrEmpty()) { "请输入搜索关键词。" }
        val url = endpoint.newBuilder().addQueryParameter("q", query).build()
        val results = parsePage(fetch(url), url.toString())
        val rows = results.ifEmpty {
            parseFeed(fetch(url.newBuilder().addQueryParameter("format", "rss").build()))
        }
        return buildJsonObject { put("results", buildJsonArray { rows.forEach { add(it) } }) }.toString()
    }

    private fun fetch(url: HttpUrl): String {
        val request = Request.Builder().url(url)
            .header("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36")
            .header("Accept-Language", Locale.getDefault().toLanguageTag())
            .header("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")
            .build()
        return try {
            client.newCall(request).execute().use { response ->
                check(response.isSuccessful) { "搜索服务返回 HTTP ${response.code}。" }
                checkNotNull(response.body).string()
            }
        } catch (error: java.io.IOException) {
            throw IllegalStateException("联网搜索暂不可用。", error)
        }
    }

    private fun parsePage(html: String, url: String) = Jsoup.parse(html, url)
        .select("li.b_algo").asSequence().mapNotNull { row ->
            val link = row.selectFirst("h2 a[href]") ?: return@mapNotNull null
            searchResult(link.text(), link.absUrl("href"), row.selectFirst(".b_caption p")?.text().orEmpty())
        }.take(5).toList()

    internal fun parseFeed(feed: String): List<JsonObject> {
        val channel = checkNotNull(Jsoup.parse(feed, "", Parser.xmlParser()).selectFirst("rss > channel")) {
            "搜索服务未返回有效的结果。"
        }
        return channel.select("item").asSequence().mapNotNull { row ->
            val link = row.selectFirst("link")?.text() ?: return@mapNotNull null
            val title = row.selectFirst("title")?.text() ?: return@mapNotNull null
            val snippet = Jsoup.parseBodyFragment(row.selectFirst("description")?.text().orEmpty()).text()
            searchResult(title, link, snippet)
        }.take(5).toList()
    }

    private fun searchResult(title: String, link: String, snippet: String): JsonObject? {
        val url = runCatching { link.toHttpUrl() }.getOrNull() ?: return null
        if (title.isBlank()) return null
        val redirect = url.queryParameter("u")
        val target = if (url.host.endsWith(".bing.com") && url.encodedPath == "/ck/a" &&
            redirect?.startsWith("a1") == true) {
            runCatching { Base64.decode(redirect.drop(2), Base64.URL_SAFE).decodeToString().toHttpUrl() }.getOrDefault(url)
        } else url
        return buildJsonObject {
            put("title", title)
            put("url", target.toString())
            put("snippet", snippet)
        }
    }
}
