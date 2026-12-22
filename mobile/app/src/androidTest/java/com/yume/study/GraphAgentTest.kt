package com.yume.study

import android.content.ContextWrapper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assert.assertEquals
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
class GraphAgentTest {
    @Test
    fun updatesGraphAndMasteryAndSavesRequestedRoutesThroughChat() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val server = ServerSocket(0)
        val requests = LinkedBlockingQueue<String>()
        val mockServer = Thread {
            repeat(8) { index ->
                server.accept().use { socket ->
                    val input = socket.getInputStream()
                    fun readLine(): String {
                        val line = ByteArrayOutputStream()
                        while (true) {
                            val byte = input.read()
                            if (byte < 0 || byte == 10) break
                            if (byte != 13) line.write(byte)
                        }
                        return line.toString(StandardCharsets.US_ASCII.name())
                    }
                    readLine()
                    var length = 0
                    while (true) {
                        val header = readLine()
                        if (header.isEmpty()) break
                        if (header.startsWith("Content-Length:", true)) length = header.substringAfter(':').trim().toInt()
                    }
                    requests.add(ByteArray(length).also { java.io.DataInputStream(input).readFully(it) }.toString(Charsets.UTF_8))
                    val calls = when (index) {
                        0 -> listOf(toolCall("create", "create_graph", buildJsonObject {
                            put("outline", "运动学完整大纲")
                            put("nodes", buildJsonArray {
                                add(buildJsonObject {
                                    put("key", "motion")
                                    put("title", "运动状态")
                                    put("difficulty", 2)
                                    put("items", buildJsonArray { add(JsonPrimitive("位置")); add(JsonPrimitive("速度")) })
                                })
                                add(buildJsonObject {
                                    put("key", "uniform")
                                    put("title", "匀速直线运动")
                                    put("parent_key", "motion")
                                    put("items", buildJsonArray { add(JsonPrimitive("速度保持不变")) })
                                })
                            })
                            put("edges", buildJsonArray {
                                add(buildJsonObject { put("source", "uniform"); put("target", "motion") })
                            })
                        }))
                        1 -> {
                            val last = kotlinx.serialization.json.Json.parseToJsonElement(requests.last()).jsonObject
                                .getValue("messages").jsonArray.last().jsonObject
                            val graph = kotlinx.serialization.json.Json.parseToJsonElement(last.getValue("content").jsonPrimitive.content).jsonObject
                                .getValue("graph").jsonArray.map { it.jsonObject }
                            val root = graph.single { it.getValue("title").jsonPrimitive.content == "运动状态" }
                            val positionId = root.getValue("items").jsonArray.first().jsonObject
                                .getValue("id").jsonPrimitive.content
                            listOf(
                                toolCall("mastery", "update_mastery", buildJsonObject {
                                    put("node_id", root.getValue("id").jsonPrimitive.content)
                                    put("items", buildJsonArray {
                                        add(buildJsonObject { put("item_id", positionId); put("mastery", 0.75) })
                                    })
                                }),
                                toolCall("rename-node", "update_graph_node", buildJsonObject {
                                    put("node_id", root.getValue("id").jsonPrimitive.content)
                                    put("title", "运动描述量")
                                }),
                            )
                        }
                        4 -> {
                            val request = Json.parseToJsonElement(requests.last()).jsonObject
                            val system = request.getValue("messages").jsonArray.first().jsonObject
                                .getValue("content").jsonPrimitive.content
                            val nodes = Json.parseToJsonElement(system.substringAfterLast("\n以下是当前主题上下文的 JSON 数据。\n"))
                                .jsonObject.getValue("知识图谱").jsonArray.map { it.jsonObject }
                            listOf(toolCall("route", "create_route", buildJsonObject {
                                put("title", "运动学入门")
                                put("node_ids", buildJsonArray {
                                    for (title in listOf("运动描述量", "匀速直线运动", "补充节点 13")) {
                                        add(nodes.single { it.getValue("title").jsonPrimitive.content == title }.getValue("id"))
                                    }
                                })
                            }))
                        }
                        6 -> listOf(toolCall("invalid-route", "create_route", buildJsonObject {
                            put("title", "无效路线")
                            put("node_ids", buildJsonArray { add(JsonPrimitive("outside-current-topic")) })
                        }))
                        else -> emptyList()
                    }
                    val deltas = if (calls.isNotEmpty()) {
                        val first = buildJsonArray {
                            calls.forEachIndexed { callIndex, element ->
                                val call = element.jsonObject
                                val function = call.getValue("function").jsonObject
                                val name = function.getValue("name").jsonPrimitive.content
                                val arguments = function.getValue("arguments").jsonPrimitive.content
                                val nameSplit = (name.length / 2).coerceAtLeast(1)
                                val argumentSplit = (arguments.length / 2).coerceAtLeast(1)
                                add(buildJsonObject {
                                    put("index", callIndex)
                                    put("id", call.getValue("id"))
                                    put("type", "function")
                                    put("function", buildJsonObject {
                                        put("name", name.take(nameSplit))
                                        put("arguments", arguments.take(argumentSplit))
                                    })
                                })
                            }
                        }
                        val second = buildJsonArray {
                            calls.forEachIndexed { callIndex, element ->
                                val function = element.jsonObject.getValue("function").jsonObject
                                val name = function.getValue("name").jsonPrimitive.content
                                val arguments = function.getValue("arguments").jsonPrimitive.content
                                add(buildJsonObject {
                                    put("index", callIndex)
                                    put("function", buildJsonObject {
                                        put("name", name.drop((name.length / 2).coerceAtLeast(1)))
                                        put("arguments", arguments.drop((arguments.length / 2).coerceAtLeast(1)))
                                    })
                                })
                            }
                        }
                        listOf(
                            buildJsonObject {
                                put("choices", buildJsonArray { add(buildJsonObject {
                                    put("delta", buildJsonObject { put("role", "assistant"); put("tool_calls", first) })
                                }) })
                            },
                            buildJsonObject {
                                put("choices", buildJsonArray { add(buildJsonObject {
                                    put("delta", buildJsonObject { put("tool_calls", second) })
                                }) })
                            },
                        )
                    } else {
                        val parts = when (index) {
                            2 -> listOf("图谱已", "更新。")
                            3 -> listOf("速度描述物体的位置变化。")
                            5 -> listOf("路线已保存。")
                            else -> listOf("路线未保存。")
                        }
                        parts.map { text ->
                            buildJsonObject {
                                put("choices", buildJsonArray {
                                    add(buildJsonObject { put("delta", buildJsonObject { put("content", text) }) })
                                })
                            }
                        }
                    }
                    val frames = deltas.joinToString("") { "data: $it\n\n" }
                    val done = "data: [DONE]\n\n"
                    val header = ("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\n" +
                        "Content-Length: ${frames.toByteArray().size + done.toByteArray().size}\r\nConnection: close\r\n\r\n")
                        .toByteArray(StandardCharsets.US_ASCII)
                    socket.getOutputStream().apply {
                        write(header)
                        deltas.forEach { delta -> write("data: $delta\n\n".encodeToByteArray()); flush() }
                        write(done.encodeToByteArray())
                        flush()
                    }
                }
            }
        }.apply { start() }
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "graph-agent").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        try {
            StudyRepository(context).use { repository ->
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.localPort}/v1", "mock", ""))
                repository.savePartner(null, "Graph partner")
                val partnerId = repository.partners().single().id
                repository.saveTopic(partnerId, null, "Kinematics", emptySet())
                val topic = repository.partners().single().topics.single()
                val conversationId = checkNotNull(topic.selectedConversationId)
                repository.appendMessage(conversationId, "我同意建图。先整理运动学大纲并创建图谱。")

                val reply = repository.generateAssistant(conversationId)

                assertEquals("图谱已更新。", reply.content)
                val firstRequest = kotlinx.serialization.json.Json.parseToJsonElement(requests.remove()).jsonObject
                val toolDefinitions = firstRequest.getValue("tools").jsonArray.map {
                    it.jsonObject.getValue("function").jsonObject
                }
                val toolNames = toolDefinitions.map { it.getValue("name").jsonPrimitive.content }
                assertEquals(toolNames.distinct(), toolNames)
                val firstTools = toolDefinitions.associateBy { it.getValue("name").jsonPrimitive.content }
                assertTrue(firstTools.keys.containsAll(listOf("create_graph", "update_graph_node", "update_mastery", "create_route")))
                assertTrue(firstTools.getValue("create_graph").getValue("description").jsonPrimitive.content.contains("用户明确同意"))
                assertTrue(firstTools.getValue("update_mastery").getValue("description").jsonPrimitive.content.contains("新的掌握度证据"))
                val contextText = firstRequest.getValue("messages").jsonArray.first().jsonObject
                    .getValue("content").jsonPrimitive.content
                assertTrue(contextText.contains("用户同意建图后"))
                assertTrue(contextText.contains("只有用户明确要求规划或新建学习路线时"))
                val graph = repository.graphNodes(topic.id)
                assertEquals(2, graph.size)
                val root = graph.single { it.title == "运动描述量" }
                val child = graph.single { it.title == "匀速直线运动" }
                assertEquals(root.id, child.parentId)
                assertEquals(listOf(0.75f, 0f), root.items.map { it.mastery })
                assertEquals("位置", root.items.first().content)
                assertEquals(0.375f, root.mastery, 1e-6f)
                assertEquals(root.id, repository.partners().single().topics.single().lastStudiedNodeId)
                assertEquals(setOf(child.id to root.id), repository.graphEdges(topic.id)
                    .map { it.sourceId to it.targetId }.toSet())
                val secondRequest = kotlinx.serialization.json.Json.parseToJsonElement(requests.remove()).jsonObject
                assertEquals(1, secondRequest.getValue("messages").jsonArray.count {
                    it.jsonObject["role"]?.jsonPrimitive?.content == "tool"
                })
                val thirdRequest = kotlinx.serialization.json.Json.parseToJsonElement(requests.remove()).jsonObject
                assertEquals(3, thirdRequest.getValue("messages").jsonArray.count {
                    it.jsonObject["role"]?.jsonPrimitive?.content == "tool"
                })
                assertEquals(reply, repository.messages(conversationId).last())

                val extraNodeIds = (1..13).map { index ->
                    repository.saveGraphNode(topic.id, null, "补充节点 $index", null, null, emptyList())
                }
                val oldRoute = repository.saveRoute(topic.id, null, "原路线", "#547AA5", listOf(child.id))
                repository.activateRoute(topic.id, oldRoute)
                repository.appendMessage(conversationId, "速度是什么意思？")
                assertEquals("速度描述物体的位置变化。", repository.generateAssistant(conversationId).content)
                assertEquals(listOf("原路线"), repository.routes(topic.id).map { it.title })

                repository.appendMessage(conversationId, "帮我规划一条运动学入门路线，覆盖现有图谱。")
                assertEquals("路线已保存。", repository.generateAssistant(conversationId).content)
                val newRoute = repository.routes(topic.id).single { it.title == "运动学入门" }
                assertEquals(listOf(root.id, child.id, extraNodeIds.last()), newRoute.nodeIds)
                assertEquals("#547658", newRoute.color)
                assertEquals(oldRoute, repository.partners().single().topics.single().activeRouteId)

                repository.appendMessage(conversationId, "请再创建一条路线。")
                assertEquals("路线未保存。", repository.generateAssistant(conversationId).content)
                assertEquals(setOf(oldRoute, newRoute.id), repository.routes(topic.id).map { it.id }.toSet())
            }
        } finally {
            server.close()
            mockServer.join(2_000)
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }

    private fun toolCall(id: String, name: String, arguments: kotlinx.serialization.json.JsonObject) = buildJsonObject {
        put("id", id)
        put("type", "function")
        put("function", buildJsonObject {
            put("name", name)
            put("arguments", arguments.toString())
        })
    }
}
