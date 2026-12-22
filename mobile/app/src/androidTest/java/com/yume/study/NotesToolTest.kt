package com.yume.study

import android.content.Context
import android.content.ContextWrapper
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.*
import org.junit.Test
import java.nio.file.Files
import java.util.UUID

class NotesToolTest {
    @Test
    fun managesLinkedNotesAndRejectsOtherTopics() {
        val app = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(app.cacheDir.toPath(), "notes-tool").toFile()
        val preferences = UUID.randomUUID().toString()
        val context = object : ContextWrapper(app) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = app.getSharedPreferences(preferences, mode)
        }
        try {
            StudyRepository(context).use { repository ->
                repository.savePartner(null, "伙伴")
                val partnerId = repository.partners().single().id
                repository.saveTopic(partnerId, null, "数学", emptySet())
                repository.saveTopic(partnerId, null, "物理", emptySet())
                val topics = repository.partners().single().topics.associate { it.name to it.id }
                val current = topics.getValue("数学")
                val other = topics.getValue("物理")
                val node = repository.saveGraphNode(current, null, "定积分", null, null, emptyList())
                val foreignNode = repository.saveGraphNode(other, null, "速度", null, null, emptyList())
                val foreignNote = repository.saveNote(other, null, "公式", "其他主题", false, foreignNode)
                fun call(arguments: String) = repository.manageNotesTool(current, Json.parseToJsonElement(arguments).jsonObject)
                val created = call("""{"action":"create","title":"积分公式","body_md":"初始正文","node_id":"$node"}""")
                val id = created.getValue("id").jsonPrimitive.content
                assertEquals(node, repository.notes(current).single().nodeId)
                val matches = call("""{"action":"list","query":"公式","node_id":"$node"}""")
                assertFalse("body_md" in matches.getValue("notes").jsonArray.single().jsonObject)
                val updated = call("""{"action":"update","note_id":"$id","body_md":"修改正文","is_favorite":true}""")
                assertEquals(node, updated.getValue("node_id").jsonPrimitive.content)
                val read = call("""{"action":"read","note_id":"$id"}""")
                assertEquals("修改正文", read.getValue("body_md").jsonPrimitive.content)
                assertTrue(repository.notes(current).single().favorite)
                assertThrows(IllegalArgumentException::class.java) {
                    call("""{"action":"update","note_id":"$id","node_id":"$foreignNode"}""")
                }
                assertThrows(IllegalArgumentException::class.java) {
                    call("""{"action":"delete","note_id":"${foreignNote.id}"}""")
                }
                assertEquals(JsonNull, call("""{"action":"update","note_id":"$id","node_id":null}""")["node_id"])
                call("""{"action":"delete","note_id":"$id"}""")
                assertTrue(repository.notes(current).isEmpty())
                assertEquals(foreignNote, repository.notes(other).single())
            }
        } finally {
            app.deleteSharedPreferences(preferences)
            directory.deleteRecursively()
        }
    }
}
