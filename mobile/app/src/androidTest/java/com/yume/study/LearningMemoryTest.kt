package com.yume.study

import android.content.ContextWrapper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.yume.core.SyncPullRequest
import com.yume.core.WriteOp
import com.yume.core.WriteRequest
import com.yume.core.YumeCore
import com.yume.core.manifest.ManifestLoader
import com.yume.core.storage.openDatabase
import fi.iki.elonen.NanoHTTPD
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.nio.file.Files
import java.util.UUID
import java.util.concurrent.LinkedBlockingQueue

@RunWith(AndroidJUnit4::class)
class LearningMemoryTest {
    @Test
    fun migratesDisabledPackMaterialsAndKeepsDeletions() {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val dir = Files.createTempDirectory(target.cacheDir.toPath(), "learning-memory-upgrade").toFile()
        val preferences = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = dir
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferences, mode)
        }
        val module = "study_workspace"
        val device = UUID.randomUUID().toString()
        context.getSharedPreferences("study_device", 0).edit().putString("device_id", device).commit()
        try {
            val current = Json.parseToJsonElement(context.assets.open("study_workspace.json").bufferedReader().use { it.readText() }).jsonObject
            val entities = current.getValue("entities").jsonArray.mapNotNull { entry ->
                val entity = entry.jsonObject
                when (entity.getValue("name").jsonPrimitive.content) {
                    "memories" -> null
                    "topic_learning_materials" -> JsonObject(entity + mapOf(
                        "name" to JsonPrimitive("topic_pack_materials"),
                        "columns" to JsonObject(entity.getValue("columns").jsonObject + ("pack_id" to JsonPrimitive("TEXT"))),
                    ))
                    else -> entity
                }
            }
            val old = JsonObject(current + mapOf("entities" to JsonArray(entities),
                "migrations" to JsonArray(current.getValue("migrations").jsonArray.dropLast(1))))
            val core = YumeCore(listOf(ManifestLoader.load(old.toString())), openDatabase(dir.resolve("study_workspace.db").path),
                device, "yumeStudy")
            try {
                core.write(WriteRequest(module, "partners", WriteOp.CREATE, buildJsonObject {
                    put("id", "old-partner"); put("name", "伙伴"); put("personality", ""); put("tone", ""); put("speaking_style", "")
                }))
                core.write(WriteRequest(module, "topics", WriteOp.CREATE, buildJsonObject {
                    put("id", "old-topic"); put("partner_id", "old-partner"); put("title", "旧物理主题")
                }))
                core.write(WriteRequest(module, "topic_tool_packs", WriteOp.CREATE, buildJsonObject {
                    put("topic_id", "old-topic"); put("pack_id", "high_school_physics"); put("enabled", 0)
                }))
                for (id in listOf("keep", "removed")) core.write(WriteRequest(module, "topic_pack_materials", WriteOp.CREATE, buildJsonObject {
                    put("id", id); put("topic_id", "old-topic"); put("pack_id", "high_school_physics"); put("kind", "configuration")
                    put("title", "先解释单位"); put("content", """{"guidance":"沿用国际单位制"}""")
                }))
                core.write(WriteRequest(module, "topic_pack_materials", WriteOp.DELETE, buildJsonObject { put("id", "removed") }))
            } finally { core.close() }
            StudyRepository(context).use { repo ->
                val material = repo.learningMaterials("old-topic").single()
                assertEquals("keep", material.id)
                assertEquals("沿用国际单位制", material.content.getValue("guidance").jsonPrimitive.content)
                val snapshot = repo.pull(SyncPullRequest(deviceId = "test-receiver", moduleIds = listOf(module)))
                assertTrue(snapshot.changes.any { it.entityType == "topic_learning_materials" && it.entityId == "keep" })
                assertTrue(snapshot.tombstones.any { it.entityType == "topic_learning_materials" && it.entityId == "removed" })
                repo.deleteLearningMaterial("old-topic", "keep")
            }
            StudyRepository(context).use { assertTrue(it.learningMaterials("old-topic").isEmpty()) }
        } finally {
            target.deleteSharedPreferences(preferences)
            dir.deleteRecursively()
        }
    }

    @Test
    fun persistsPartnerAndTopicMemoriesWithSeparateScopes() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val dir = Files.createTempDirectory(target.cacheDir.toPath(), "learning-memory").toFile()
        val preferences = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = dir
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferences, mode)
        }
        val requests = LinkedBlockingQueue<JsonObject>()
        val responses = LinkedBlockingQueue<String>()
        val server = object : NanoHTTPD("127.0.0.1", 0) {
            override fun serve(session: IHTTPSession): Response {
                val files = mutableMapOf<String, String>()
                session.parseBody(files)
                requests.add(Json.parseToJsonElement(files.getValue("postData")).jsonObject)
                val message = responses.poll() ?: """{"content":"继续学习。"}"""
                return newFixedLengthResponse(Response.Status.OK, "application/json",
                    """{"choices":[{"message":$message}]}""")
            }
        }
        fun setCalls(vararg tools: Pair<String, String>) = responses.add(buildJsonObject {
            put("role", "assistant")
            put("tool_calls", buildJsonArray { tools.forEachIndexed { index, (name, arguments) ->
                add(buildJsonObject {
                    put("id", "test-$index"); put("type", "function")
                    put("function", buildJsonObject { put("name", name); put("arguments", arguments) })
                })
            } })
        }.toString()).let { Unit }
        fun JsonObject.prompt() = getValue("messages").jsonArray.first().jsonObject.getValue("content").jsonPrimitive.content
        fun JsonObject.results() = getValue("messages").jsonArray.map { it.jsonObject }
            .filter { it["role"]?.jsonPrimitive?.content == "tool" }
            .map { Json.parseToJsonElement(it.getValue("content").jsonPrimitive.content).jsonObject }
        val remember = """{"kind":"preference","layer":"pinned","importance":0.9,"content":"给我一个简短复述环节"}"""
        val workflow = """{"action":"upsert","kind":"workflow","title":"运动交点预测","content":{"applies_to":"追及题","steps":["先让我预测交点"],"keywords":["追及"]}}"""
        val duplicate = """{"action":"upsert","kind":"workflow","title":"追车时先预测","content":{"applies_to":"追及题","steps":["先让我预测交点。"],"keywords":["赶上"]}}"""
        try {
            server.start()
            lateinit var topicId: String
            lateinit var partnerId: String
            lateinit var materialId: String
            StudyRepository(context).use { repo ->
                repo.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.listeningPort}/v1", "mock", ""))
                repo.savePartner(null, "伙伴甲")
                partnerId = repo.partners().single().id
                repo.saveTopic(partnerId, null, "力学", emptySet())
                val topic = repo.partners().single().topics.single()
                topicId = topic.id
                val chat = topic.selectedConversation!!.id
                repo.appendMessage(chat, "以后讲追及题先让我预测交点，各主题都给我一个复述环节。")
                setCalls("remember" to remember, "remember" to remember,
                    "manage_learning_materials" to """{"action":"list"}""",
                    "manage_learning_materials" to workflow, "manage_learning_materials" to duplicate)
                repo.generateAssistant(chat)
                val first = requests.remove()
                val tools = first.getValue("tools").jsonArray.map { it.jsonObject.getValue("function").jsonObject.getValue("name").jsonPrimitive.content }
                assertTrue("remember" in tools && "manage_learning_materials" in tools)
                assertFalse("simulate_particle_motion" in tools)
                val results = requests.remove().results()
                assertEquals(results[0]["id"], results[1]["id"])
                assertEquals("created", results[3]["status"]?.jsonPrimitive?.content)
                assertEquals("updated", results[4]["status"]?.jsonPrimitive?.content)
                val saved = repo.learningMaterials(topicId).single()
                materialId = saved.id
                assertEquals(listOf("追及", "赶上"), saved.content.getValue("keywords").jsonArray.map { it.jsonPrimitive.content })
            }
            StudyRepository(context).use { repo ->
                repo.saveTopic(partnerId, topicId, "力学", setOf("high_school_physics"))
                repo.saveTopic(partnerId, topicId, "力学", emptySet())
                assertEquals(materialId, repo.learningMaterials(topicId).single().id)
                repo.newConversation(topicId)
                val chat = repo.partners().single().topics.single().selectedConversation!!.id
                repo.appendMessage(chat, "后车多久能赶上前车？")
                repo.generateAssistant(chat)
                val sameTopic = requests.remove().prompt()
                assertTrue("运动交点预测" in sameTopic && "给我一个简短复述环节" in sameTopic)

                repo.saveTopic(partnerId, null, "几何", emptySet())
                val other = repo.partners().single().topics.single { it.id != topicId }.selectedConversation!!.id
                repo.appendMessage(other, "后车多久能赶上前车？")
                repo.generateAssistant(other)
                val samePartner = requests.remove().prompt()
                assertTrue("给我一个简短复述环节" in samePartner)
                assertFalse("运动交点预测" in samePartner)

                repo.savePartner(null, "伙伴乙")
                val otherPartner = repo.partners().single { it.id != partnerId }.id
                repo.saveTopic(otherPartner, null, "力学", emptySet())
                val isolated = repo.partners().single { it.id == otherPartner }.topics.single().selectedConversation!!.id
                repo.appendMessage(isolated, "后车多久能赶上前车？")
                repo.generateAssistant(isolated)
                val otherPrompt = requests.remove().prompt()
                assertFalse("给我一个简短复述环节" in otherPrompt || "运动交点预测" in otherPrompt)
            }
        } finally {
            server.stop()
            target.deleteSharedPreferences(preferences)
            dir.deleteRecursively()
        }
    }
}
