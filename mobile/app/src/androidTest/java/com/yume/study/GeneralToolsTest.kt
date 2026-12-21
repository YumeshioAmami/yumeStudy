package com.yume.study

import android.webkit.WebView
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.util.concurrent.CountDownLatch
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

class GeneralToolsTest {
    @Test
    fun searchesBingOverTheDeviceNetwork() {
        assumeTrue(InstrumentationRegistry.getArguments().getString("liveSearch") == "true")
        val payload = StudyWebSearch.execute("""{"query":"教育部 普通高中 英语 课程标准 site:moe.gov.cn"}""")
        val results = Json.parseToJsonElement(payload).jsonObject.getValue("results").jsonArray
        assertTrue("Bing returned no search entries", results.isNotEmpty())
        assertTrue(results.size <= 5)
        assertTrue(results.all { it.jsonObject.getValue("url").jsonPrimitive.content.startsWith("http") })
    }

    @Test
    fun parsesBingResultFeed() {
        val results = StudyWebSearch.parseFeed("""
            <rss version="2.0"><channel><item>
              <title>教育 &amp; 学习</title><link>https://example.org/</link>
              <description>课程 &lt;b&gt;摘要&lt;/b&gt;</description>
            </item></channel></rss>
        """.trimIndent())
        val row = results.single()
        assertEquals("教育 & 学习", row.getValue("title").jsonPrimitive.content)
        assertEquals("https://example.org/", row.getValue("url").jsonPrimitive.content)
        assertEquals("课程 摘要", row.getValue("snippet").jsonPrimitive.content)
    }

    @Test
    fun drawingSchemaAndRendererAgree() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val definition = target.assets.open("physics-runtime/drawing-tool.json").bufferedReader().use { it.readText() }
        assertTrue(definition.contains("draw_diagram"))
        val drawing = PhysicsRuntime.execute(target, "draw_diagram", """
            {"title":"地图与疆域","elements":[
              {"kind":"rect","x":18,"y":20,"width":180,"height":80,"tone":"blue"},
              {"kind":"polyline","points":[[198,60],[300,60]],"arrow":true},
              {"kind":"text","x":310,"y":60,"text":"模型只保留部分信息"}]}
        """.trimIndent())
        val artifact = drawing.getValue("artifact").jsonObject
        assertEquals(DRAWING_MIME, artifact.getValue("mime_type").jsonPrimitive.content)
        val payload = buildJsonObject {
            put("markdown", "![学习图解](/api/v1/files/drawing/content)")
            put("figures", buildJsonArray {
                add(buildJsonObject {
                    put("id", "drawing")
                    put("name", "地图与疆域")
                    put("mime_type", DRAWING_MIME)
                    put("data", artifact.getValue("data"))
                })
            })
        }
        val ready = CountDownLatch(1)
        val observed = LinkedBlockingQueue<String>()
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            lateinit var view: WebView
            scenario.onActivity { activity ->
                view = createPhysicsWebView(activity, payload.toString(), true) { if (it > 100) ready.countDown() }
                activity.setContentView(view)
            }
            try {
                assertTrue(ready.await(10, TimeUnit.SECONDS))
                scenario.onActivity {
                    view.evaluateJavascript("""
                      !!document.querySelector('.study-drawing svg rect') &&
                      !!document.querySelector('.study-drawing svg polyline[marker-end]') &&
                      document.querySelector('.study-drawing svg text').textContent === '模型只保留部分信息'
                    """.trimIndent()) { observed.add(it) }
                }
                assertEquals("true", observed.poll(5, TimeUnit.SECONDS))
            } finally {
                scenario.onActivity {
                    (view.parent as? android.view.ViewGroup)?.removeView(view)
                    view.destroy()
                }
            }
        }
    }
}
