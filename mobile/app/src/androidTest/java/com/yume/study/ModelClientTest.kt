package com.yume.study

import android.content.ContextWrapper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayOutputStream
import java.net.ServerSocket
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.util.UUID
import java.util.concurrent.LinkedBlockingQueue

@RunWith(AndroidJUnit4::class)
class ModelClientTest {
    @Test
    fun honorsConversationTitleToolCallsAndManualTitles() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val server = ServerSocket(0)
        val requests = LinkedBlockingQueue<String>()
        val mockServer = Thread {
            repeat(2) { index ->
                server.accept().use { socket ->
                    val input = socket.getInputStream()
                    fun readLine(): String {
                        val bytes = ByteArrayOutputStream()
                        while (true) {
                            val next = input.read()
                            if (next < 0 || next == 10) break
                            if (next != 13) bytes.write(next)
                        }
                        return bytes.toString(StandardCharsets.US_ASCII.name())
                    }
                    readLine()
                    var contentLength = 0
                    while (true) {
                        val line = readLine()
                        if (line.isEmpty()) break
                        if (line.startsWith("Content-Length:", ignoreCase = true)) contentLength = line.substringAfter(':').trim().toInt()
                    }
                    requests.add(java.io.DataInputStream(input).let { stream ->
                        ByteArray(contentLength).apply(stream::readFully).toString(Charsets.UTF_8)
                    })
                    val responseText = if (index == 0) {
                        """{"choices":[{"message":{"role":"assistant","tool_calls":[{"id":"call_1","type":"function","function":{"name":"manage_sandbox_scripts","arguments":"{\"action\":\"create\",\"name\":\"Velocity summary\",\"description\":\"Summarize motion data\",\"inputs\":\"CSV files\",\"code\":\"print('ready')\"}"}},{"id":"call_2","type":"function","function":{"name":"manage_learning_materials","arguments":"{\"action\":\"create\",\"pack_id\":\"high_school_physics\",\"kind\":\"configuration\",\"title\":\"Mechanics guide\",\"content\":{\"guidance\":\"Use SI units and explain assumptions.\"}}"}},{"id":"call_3","type":"function","function":{"name":"rename_conversation","arguments":"{\"title\":\"运动分析\"}"}}]}}]}"""
                    } else """{"choices":[{"message":{"content":"Let's study motion."}}]}"""
                    val response = if (index == 0) {
                        val existing = Json.parseToJsonElement(responseText).jsonObject
                            .getValue("choices").jsonArray.single().jsonObject
                            .getValue("message").jsonObject.getValue("tool_calls").jsonArray
                        buildJsonObject {
                            put("choices", buildJsonArray { add(buildJsonObject {
                                put("message", buildJsonObject {
                                    put("role", "assistant")
                                    put("tool_calls", buildJsonArray {
                                        existing.forEach { add(it) }
                                        add(buildJsonObject {
                                            put("id", "refraction")
                                            put("type", "function")
                                            put("function", buildJsonObject {
                                                put("name", "physics_ray_optics")
                                                put("arguments", """{"scenario":{"model":"refraction","index_in":1,"index_out":1.5,"incident_deg":30}}""")
                                            })
                                        })
                                        add(buildJsonObject {
                                            put("id", "spring")
                                            put("type", "function")
                                            put("function", buildJsonObject {
                                                put("name", OSCILLATION_TOOL)
                                                put("arguments", """{"scenario":{"model":"oscillator","mass_kg":1,"stiffness_n_m":4,"initial_m":0.2,"duration_s":2}}""")
                                            })
                                        })
                                        add(buildJsonObject {
                                            put("id", "motion")
                                            put("type", "function")
                                            put("function", buildJsonObject {
                                                put("name", MOTION_TOOL)
                                                put("arguments", """{"duration_s":3,"ground_y":0,"query_times_s":[0.5,2,2.5],"particles":[{"name":"A","position":[0,20],"velocity":[4,0],"phases":[{"acceleration":[0,-10]}]},{"name":"B","position":[0,20],"phases":[{"acceleration":[0,-10]}]}]}""")
                                            })
                                        })
                                    })
                                })
                            }) })
                        }.toString()
                    } else {
                        val request = Json.parseToJsonElement(requests.last()).jsonObject
                        val results = request.getValue("messages").jsonArray.takeLast(3).map {
                            val content = it.jsonObject.getValue("content").jsonPrimitive.content
                            Json.parseToJsonElement(content).jsonObject.getValue("inline_markdown").jsonPrimitive.content
                        }
                        val (refraction, spring, motion) = results
                        buildJsonObject {
                            put("choices", buildJsonArray { add(buildJsonObject {
                                put("message", buildJsonObject {
                                    put("content", "Let's study motion.\n\n$motion\n\nBoth land at 2 s.\n\nSpring motion:\n\n$spring\n\nSpring motion explained.\n\nRefraction:\n\n$refraction")
                                })
                            }) })
                        }.toString()
                    }.toByteArray()
                    val header = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: ${response.size}\r\nConnection: close\r\n\r\n"
                        .toByteArray(StandardCharsets.US_ASCII)
                    socket.getOutputStream().apply { write(header); write(response); flush() }
                }
            }
        }.apply { start() }
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "conversation-title").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        try {
            StudyRepository(context).use { repository ->
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.localPort}/v1", "mock", ""))
                repository.savePartner(null, "Title partner")
                val partner = repository.partners().single()
                repository.saveTopic(partner.id, null, "Motion", setOf("high_school_physics"))
                val topic = repository.partners().single().topics.single()
                val conversation = topic.selectedConversation!!
                val pack = "high_school_physics"
                repository.savePackMaterial(topic.id, null, pack, "workflow", "匀速运动流程", buildJsonObject {
                    put("applies_to", "运动学")
                    put("steps", buildJsonArray { add(JsonPrimitive("画出位移图")) })
                    put("keywords", buildJsonArray { add(JsonPrimitive("匀速运动")) })
                })
                repository.savePackMaterial(topic.id, null, pack, "workflow", "光学流程", buildJsonObject {
                    put("applies_to", "折射")
                    put("steps", buildJsonArray { add(JsonPrimitive("标出法线")) })
                })
                repository.savePackMaterial(topic.id, null, pack, "configuration", "单位约定", buildJsonObject {
                    put("guidance", "使用国际单位制")
                })
                repository.saveTopic(partner.id, null, "Another topic", setOf(pack))
                val otherTopic = repository.partners().single().topics.single { it.id != topic.id }
                repository.savePackMaterial(otherTopic.id, null, pack, "configuration", "其他主题专用", buildJsonObject {
                    put("guidance", "不要出现在当前对话")
                })
                repository.appendMessage(conversation.id, "讲讲匀速运动")
                val reply = repository.generateAssistant(conversation.id)
                val request = Json.parseToJsonElement(requests.remove()).jsonObject
                val toolNames = request.getValue("tools").jsonArray.map {
                    it.jsonObject.getValue("function").jsonObject.getValue("name").jsonPrimitive.content
                }
                assertTrue(toolNames.containsAll(listOf(MOTION_TOOL, OSCILLATION_TOOL, "physics_ray_optics", "physics_circuits", "physics_parameter_study")))
                val modelResult = Json.parseToJsonElement(requests.remove()).jsonObject.getValue("messages").jsonArray.last()
                    .jsonObject.getValue("content").jsonPrimitive.content
                val firstReading = Json.parseToJsonElement(modelResult).jsonObject.getValue("queries").jsonArray.first()
                    .jsonObject.getValue("states").jsonArray.first().jsonObject.getValue("state").jsonObject
                assertEquals(18.75, firstReading.getValue("position").jsonArray[1].jsonPrimitive.double, 1e-10)
                val savedReply = repository.messages(conversation.id).last()
                assertEquals(reply.copy(attachments = emptyList()), savedReply.copy(attachments = emptyList()))
                assertEquals(reply.attachments.toSet(), savedReply.attachments.toSet())
                val attachment = savedReply.attachments.single { it.mimeType == MOTION_MIME }
                assertTrue("motion.\n\n![物理图解](/api/v1/files/${attachment.id}/content)\n\nBoth land" in savedReply.content)
                val physicsFigures = savedReply.attachments.filter { it.mimeType == PHYSICS_MIME }.associateWith {
                    Json.parseToJsonElement(checkNotNull(repository.figureSource(it))).jsonObject
                }
                val (springAttachment, springFigure) = physicsFigures.entries.single {
                    it.value.getValue("title").jsonPrimitive.content == "振动与共振"
                }
                assertTrue("Spring motion:\n\n![物理图解](/api/v1/files/${springAttachment.id}/content)\n\nSpring motion explained." in savedReply.content)
                val scene = springFigure.getValue("scene").jsonObject
                assertEquals("spring", scene.getValue("kind").jsonPrimitive.content)
                assertEquals(81, scene.getValue("frames").jsonArray.size)
                assertEquals(0.3183098861837907, springFigure.getValue("readings").jsonArray.first().jsonObject
                    .getValue("value").jsonPrimitive.double, 1e-12)
                val (opticsAttachment, opticsFigure) = physicsFigures.entries.single {
                    it.value.getValue("title").jsonPrimitive.content == "光线传播与成像"
                }
                assertTrue("Refraction:\n\n![物理图解](/api/v1/files/${opticsAttachment.id}/content)" in savedReply.content)
                val refraction = opticsFigure.getValue("readings").jsonArray.map { it.jsonObject }
                    .single { it.getValue("label").jsonPrimitive.content == "折射角" }
                assertEquals(19.471220634490688, refraction.getValue("value").jsonPrimitive.double, 1e-12)
                val artifact = checkNotNull(repository.motionArtifact(attachment))
                val landings = artifact.events.filter { it.kind == "landing" }
                assertEquals(listOf(2.0, 2.0), landings.map { it.time })
                assertEquals(listOf(8.0, 0.0), landings.map { it.position.first() })
                assertTrue(artifact.queries.last().states.all { it.state == null })
                val system = request.getValue("messages").jsonArray.first().jsonObject
                assertEquals("system", system.getValue("role").jsonPrimitive.content)
                val prompt = system.getValue("content").jsonPrimitive.content
                assertTrue("Title partner" in prompt && "单位约定" in prompt && "匀速运动流程" in prompt)
                assertFalse("光学流程" in prompt || "其他主题专用" in prompt)
                val unmatchedWorkflow = repository.packMaterials(topic.id).single { it.title == "光学流程" }
                assertTrue(unmatchedWorkflow.content.getValue("keywords").jsonArray.isEmpty())
                assertTrue(unmatchedWorkflow.content.getValue("tool_ids").jsonArray.isEmpty())
                val script = repository.scripts(topic.id)
                val titled = repository.partners().single().topics.single { it.id == topic.id }.conversations.single()
                assertEquals("运动分析", titled.title)
                assertEquals(false, titled.titleIsManual)
                assertEquals("Velocity summary", script.single().name)
                assertTrue(repository.packMaterials(topic.id).any { it.title == "Mechanics guide" })
                repository.renameConversation(conversation.id, "我的标题")
                assertEquals(false, repository.renameConversation(conversation.id, "AI 改名", manual = false))
                assertEquals("我的标题", repository.partners().single().topics.single { it.id == topic.id }.conversations.single().title)
            }
        } finally {
            server.close()
            mockServer.join(2_000)
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }

    @Test
    fun savesAnOpenAiCompatibleAssistantReplyToTheCurrentConversation() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val server = ServerSocket(0)
        val mockServer = Thread {
            server.accept().use { socket ->
                val input = socket.getInputStream()
                fun readLine(): String {
                    val bytes = ByteArrayOutputStream()
                    while (true) {
                        val next = input.read()
                        if (next < 0) break
                        if (next == 10) break
                        if (next != 13) bytes.write(next)
                    }
                    return bytes.toString(StandardCharsets.US_ASCII.name())
                }
                readLine()
                var contentLength = 0
                while (true) {
                    val line = readLine()
                    if (line.isEmpty()) break
                    if (line.startsWith("Content-Length:", ignoreCase = true)) {
                        contentLength = line.substringAfter(':').trim().toInt()
                    }
                }
                var remaining = contentLength
                while (remaining > 0) {
                    val skipped = input.skip(remaining.toLong()).toInt()
                    if (skipped <= 0) break
                    remaining -= skipped
                }
                val response = """{"choices":[{"message":{"content":"MockReply"}}]}""".toByteArray()
                val header = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: ${response.size}\r\nConnection: close\r\n\r\n"
                    .toByteArray(StandardCharsets.US_ASCII)
                socket.getOutputStream().apply { write(header); write(response); flush() }
            }
        }.apply { start() }
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "model-client").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        try {
            StudyRepository(context).use { repository ->
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.localPort}/v1", "mock", ""))
                repository.savePartner(null, "Model partner")
                val partner = repository.partners().single()
                repository.saveTopic(partner.id, null, "Model topic", emptySet())
                val conversationId = checkNotNull(repository.partners().single().topics.single().selectedConversationId)
                repository.appendMessage(conversationId, "Question")
                val response = repository.generateAssistant(conversationId)
                assertEquals("assistant", response.role)
                assertEquals("MockReply", response.content)
                assertEquals(listOf("Question", "MockReply"), repository.messages(conversationId).map { it.content })
            }
        } finally {
            server.close()
            mockServer.join(2_000)
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }
}
