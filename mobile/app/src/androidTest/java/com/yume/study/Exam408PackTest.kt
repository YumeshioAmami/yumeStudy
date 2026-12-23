package com.yume.study

import android.content.ContextWrapper
import android.webkit.WebView
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import fi.iki.elonen.NanoHTTPD
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files
import java.util.UUID
import java.util.concurrent.CountDownLatch
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

class Exam408PackTest {
    @Test
    fun traceStepsRenderInTheMessageWebView() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val result = PhysicsRuntime.execute(target, "exam_408_systems",
            """{"scenario":{"model":"paging","references":[1,2,3,4],"frames":3,"algorithm":"clock"}}""")
        val payload = buildJsonObject {
            put("markdown", "![408 图解](/api/v1/files/trace/content)")
            put("figures", buildJsonArray {
                add(buildJsonObject {
                    put("id", "trace")
                    put("name", "页框置换追踪")
                    put("mime_type", EXAM_408_MIME)
                    put("data", result.getValue("artifact").jsonObject.getValue("data"))
                })
            })
        }
        val ready = CountDownLatch(1)
        val values = LinkedBlockingQueue<String>()
        lateinit var web: WebView
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                web = createPhysicsWebView(activity, payload.toString(), false) { if (it > 100) ready.countDown() }
                activity.setContentView(web)
            }
            fun evaluate(script: String): String? {
                scenario.onActivity { web.evaluateJavascript(script) { values.add(it) } }
                return values.poll(5, TimeUnit.SECONDS)
            }
            try {
                assertTrue(ready.await(10, TimeUnit.SECONDS))
                assertEquals("true", evaluate("document.querySelector('.exam408-figure').textContent.includes('访问页 1')"))
                evaluate("document.querySelectorAll('.exam408-steps button')[1].click()")
                assertEquals("true", evaluate("document.querySelector('.exam408-figure').textContent.includes('访问页 2')"))
            } finally {
                scenario.onActivity {
                    (web.parent as? android.view.ViewGroup)?.removeView(web)
                    web.destroy()
                }
            }
        }
    }

    @Test
    fun fourSubjectsRunInAnIndependentTopic() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "exam-408").toFile()
        val preferences = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferences, mode)
        }
        val pack = "postgraduate_408"
        val cases = mapOf(
            "数据结构" to Triple("exam_408_structures",
                """{"scenario":{"model":"huffman","weights":[2,3,7,9]}}""", "weighted_path_length" to "38"),
            "组成原理" to Triple("exam_408_architecture",
                """{"scenario":{"model":"cache","address_bits":8,"capacity_bytes":8,"block_bytes":2,"ways":2,"addresses":[0,4,1,8,4]}}""",
                "hits" to "1"),
            "操作系统" to Triple("exam_408_systems",
                """{"scenario":{"model":"paging","references":[1,2,3,4,1,2,5,1,2,3,4,5],"frames":3,"algorithm":"opt"}}""",
                "faults" to "7"),
            "计算机网络" to Triple("exam_408_network",
                """{"scenario":{"model":"tcp_sequence","initial_seq":4294967294,"segments":[{"syn":true,"payload_bytes":0},{"payload_bytes":4},{"fin":true,"payload_bytes":0}]}}""",
                "next_expected_ack" to "4"),
            "平衡树" to Triple("exam_408_structures",
                """{"scenario":{"model":"balanced_tree","kind":"avl","operations":[{"action":"insert","key":30},{"action":"insert","key":10},{"action":"insert","key":20}]}}""",
                "kind" to "avl"),
            "流水线冒险" to Triple("exam_408_architecture",
                """{"scenario":{"model":"pipeline_hazards","instructions":[{"kind":"load","writes":"R1"},{"kind":"alu","reads":["R1"]}]}}""",
                "cycles" to "7"),
            "页表" to Triple("exam_408_systems",
                """{"scenario":{"model":"tlb_walk","level_bits":[2,2],"offset_bits":4,"addresses":[95,80],"mapping":{"5":9},"tlb_entries":2,"memory_ns":10,"tlb_ns":1}}""",
                "hits" to "1"),
            "丢帧重传" to Triple("exam_408_network",
                """{"scenario":{"model":"arq","protocol":"selective_repeat","sequence_bits":3,"window":4,"lost_index":1,"start":6}}""",
                "lost_frame" to "7"),
        )
        val server = object : NanoHTTPD("127.0.0.1", 0) {
            override fun serve(session: IHTTPSession): Response {
                val post = mutableMapOf<String, String>()
                session.parseBody(post)
                val request = Json.parseToJsonElement(post.getValue("postData")).jsonObject
                val last = request.getValue("messages").jsonArray.last().jsonObject
                val content = last.getValue("content").jsonPrimitive.content
                val message = if (last.getValue("role").jsonPrimitive.content == "tool") {
                    buildJsonObject { put("content", content) }
                } else {
                    val tools = request.getValue("tools").jsonArray.map {
                        it.jsonObject.getValue("function").jsonObject.getValue("name").jsonPrimitive.content
                    }.toSet()
                    val case = cases[content]
                    if (case != null && tools.contains(case.first)) {
                        val expected = cases.values.mapTo(mutableSetOf()) { it.first }
                        check(tools.filter { it.startsWith("exam_408_") }.toSet() == expected)
                        check(tools.none { it.startsWith("exam_math_") })
                        Json.parseToJsonElement("""{"tool_calls":[{"id":"exam408","type":"function","function":{
                            "name":"${case.first}","arguments":${Json.encodeToString(case.second)}}}]}""")
                    } else {
                        buildJsonObject { put("content", if (tools.any { it.startsWith("exam_408_") }) "已启用" else "已停用") }
                    }
                }
                return newFixedLengthResponse(Response.Status.OK, "application/json", """{"choices":[{"message":$message}]}""")
            }
        }
        try {
            server.start()
            StudyRepository(context).use { repository ->
                assertEquals("考研 408 包", repository.toolPackNames()[pack])
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.listeningPort}/v1", "mock", ""))
                repository.savePartner(null, "408")
                val partner = repository.partners().single()
                repository.saveTopic(partner.id, null, "408 试用", setOf(pack))
                val topic = repository.partners().single().topics.single()
                val conversation = topic.selectedConversation!!.id
                assertTrue(repository.learningMaterials(topic.id).isEmpty())
                for ((question, case) in cases) {
                    repository.appendMessage(conversation, question)
                    val reply = repository.generateAssistant(conversation)
                    val result = Json.parseToJsonElement(reply.content).jsonObject
                    assertEquals(case.third.second, result.getValue(case.third.first).jsonPrimitive.content)
                    assertFalse(result.containsKey("error"))
                    val attachment = reply.attachments.single()
                    assertEquals(EXAM_408_MIME, attachment.mimeType)
                    val figure = Json.parseToJsonElement(checkNotNull(repository.figureSource(attachment))).jsonObject
                    assertTrue("frames" in figure || "table" in figure)
                }
                repository.saveTopic(partner.id, topic.id, topic.name, setOf(EXAM_MATH_PACK))
                repository.appendMessage(conversation, "计算机网络")
                assertEquals("已停用", repository.generateAssistant(conversation).content)
            }
        } finally {
            server.stop()
            target.deleteSharedPreferences(preferences)
            directory.deleteRecursively()
        }
    }
}
