package com.yume.study

import android.content.Context
import android.content.ContextWrapper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.nio.file.Files
import java.security.MessageDigest
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class StudyRepositoryTest {
    @Test
    fun motionUsesTheNewPhaseAtTheBoundaryAndFindsASharedTrajectory() = runBlocking {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val result = PhysicsRuntime.execute(context, MOTION_TOOL, """
            {
                "duration_s":4,"query_times_s":[1,2,3],
                "particles":[
                    {"name":"A","phases":[{"until_s":2,"acceleration":[2,0]},{}]},
                    {"name":"B","start_s":2,"position":[4,0],"velocity":[4,0]}
                ]
            }
        """).getValue("artifact").jsonObject.getValue("data")
        val motion = Json.decodeFromJsonElement(MotionArtifact.serializer(), result)
        assertEquals(null, motion.queries[0].states[1].state)
        assertEquals(listOf(4.0, 0.0), motion.queries[1].states[0].state?.position)
        assertEquals(listOf(4.0, 0.0), motion.queries[1].states[0].state?.velocity)
        assertEquals(listOf(0.0, 0.0), motion.queries[1].states[0].state?.acceleration)
        assertEquals(listOf(8.0, 0.0), motion.queries[2].states[0].state?.position)
        val overlap = motion.events.single()
        assertEquals("overlap", overlap.kind)
        assertEquals(2.0, overlap.time, 1e-10)
        assertEquals(4.0, checkNotNull(overlap.end), 1e-10)
    }

    @Test
    fun preservesGraphParentsAndRouteReferencesWhenEditingAndDeletingNodes() {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "graph-route-test").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        try {
            StudyRepository(context).use { repository ->
                repository.savePartner(null, "Graph partner")
                val partnerId = repository.partners().single().id
                repository.saveTopic(partnerId, null, "Physics", emptySet())
                val topicId = repository.partners().single().topics.single().id
                repository.saveGraphNode(topicId, null, "Motion", null, 3, listOf(
                    KnowledgeItem(UUID.randomUUID().toString(), "Position", 0.4f),
                ))
                val root = repository.graphNodes(topicId).single()
                repository.saveGraphNode(topicId, null, "Velocity", root.id, 4, listOf(
                    KnowledgeItem(UUID.randomUUID().toString(), "Change over time", 0.2f),
                ))
                val child = repository.graphNodes(topicId).single { it.title == "Velocity" }
                org.junit.Assert.assertThrows(IllegalArgumentException::class.java) {
                    repository.saveGraphNode(topicId, root.id, root.title, child.id, root.difficulty, root.items)
                }
                repository.saveRoute(topicId, null, "Mechanics", "#547658", listOf(root.id, child.id))
                val route = repository.routes(topicId).single()
                repository.activateRoute(topicId, route.id)
                repository.deleteGraphNode(topicId, child.id)
                assertEquals(listOf(root.id), repository.routes(topicId).single().nodeIds)
                assertEquals(route.id, repository.partners().single().topics.single().activeRouteId)
                repository.deleteRoute(topicId, route.id)
                assertEquals(null, repository.partners().single().topics.single().activeRouteId)
            }
        } finally {
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }

    @Test
    fun restoresTheSelectedConversationAndKeepsMessagesInTheirConversation() {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "workspace-test").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) =
                target.getSharedPreferences(preferencesName, mode)
        }
        try {
            var partnerId = ""
            var topicId = ""
            var newConversationId = ""
            var firstConversationId = ""
            var noteId = ""
            var scriptId = ""
            var attachmentId = ""
            val attachmentBytes = "mobile knowledge file".toByteArray()
            val attachmentSha = MessageDigest.getInstance("SHA-256").digest(attachmentBytes)
                .joinToString("") { "%02x".format(it) }
            StudyRepository(context).use { repository ->
                repository.savePartner(null, "Study partner", "data:image/jpeg;base64,dGVzdA==")
                partnerId = repository.partners().single().id
                repository.saveTopic(partnerId, null, "Physics", setOf("high_school_physics"))
                val topic = repository.partners().single().topics.single()
                topicId = topic.id
                repository.saveScript(topicId, null, "Read measurements", "Analyze a data file", "CSV file", "print('ready')")
                val script = repository.scripts(topicId).single()
                scriptId = script.id
                repository.saveScript(topicId, script, "Read measurements", "Analyze measurement data", "CSV file", "print('updated')")
                firstConversationId = checkNotNull(topic.selectedConversationId)
                assertTrue(repository.messages(firstConversationId).isEmpty())
                repository.appendMessage(firstConversationId, "First conversation")
                repository.saveNote(topicId, null, "Study note", "Initial body", false)
                val note = repository.notes(topicId).single()
                noteId = note.id
                repository.saveNote(topicId, noteId, "Study note", "Updated body", true)
                attachmentId = UUID.randomUUID().toString()
                WorkspaceAssetStore.saveIncoming(context, attachmentSha, attachmentId, "text/plain", attachmentBytes)
                repository.addKnowledgeFile(topicId, attachmentId, attachmentId, "lesson.txt", "text/plain")

                repository.newConversation(topicId)
                newConversationId = checkNotNull(repository.partners().single().topics.single().selectedConversationId)
                assertTrue(repository.messages(newConversationId).isEmpty())
                repository.appendMessage(newConversationId, "Second conversation")
                repository.selectConversation(topicId, firstConversationId)

                repository.saveTopic(partnerId, null, "Chemistry", emptySet())
                repository.darkTheme = true
            }
            StudyRepository(context).use { repository ->
                val topics = repository.partners().single().topics.associateBy { it.name }
                val physics = topics.getValue("Physics")
                assertTrue(repository.darkTheme)
                assertEquals(firstConversationId, physics.selectedConversationId)
                assertEquals(setOf("high_school_physics"), physics.packs)
                assertTrue(topics.getValue("Chemistry").packs.isEmpty())
                assertEquals("First conversation", repository.messages(firstConversationId).single().content)
                assertEquals("Second conversation", repository.messages(newConversationId).single().content)
                assertEquals("data:image/jpeg;base64,dGVzdA==", repository.partners().single().avatarUrl)
                assertEquals("Analyze measurement data", repository.scripts(topicId).single().description)
                assertEquals("Updated body", repository.notes(topicId).single().body)
                assertTrue(repository.notes(topicId).single().favorite)
                assertEquals(setOf("lesson.txt", "Read measurements.py"), repository.knowledgeFiles(topicId).map { it.name }.toSet())
                assertEquals(attachmentBytes.toList(), WorkspaceAssetStore.file(context, attachmentId)?.readBytes()?.toList())
                repository.deleteNote(noteId)
                repository.deleteKnowledgeFile(attachmentId)
                repository.deleteScript(scriptId)
                assertTrue(repository.notes(topicId).isEmpty())
                assertTrue(repository.knowledgeFiles(topicId).isEmpty())
                assertTrue(repository.scripts(topicId).isEmpty())

                repository.saveTopic(partnerId, topicId, "Mechanics", emptySet())
                assertTrue(repository.partners().single().topics.single { it.id == topicId }.packs.isEmpty())
                repository.deletePartner(partnerId)
                assertTrue(repository.partners().isEmpty())
                assertTrue(repository.messages(firstConversationId).isEmpty())
                assertTrue(repository.messages(newConversationId).isEmpty())
            }
        } finally {
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }
}
