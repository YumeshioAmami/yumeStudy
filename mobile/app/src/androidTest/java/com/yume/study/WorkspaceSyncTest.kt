package com.yume.study

import android.content.ContextWrapper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.yume.core.GrantRequest
import com.yume.core.ReadRequest
import com.yume.core.SyncChange
import com.yume.core.SyncPullRequest
import com.yume.core.SyncPushRequest
import com.yume.core.WriteOp
import com.yume.core.WriteRequest
import com.yume.core.YumeCore
import com.yume.core.manifest.ManifestLoader
import com.yume.core.storage.openDatabase
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.net.HttpURLConnection
import java.net.URL
import java.nio.file.Files
import java.time.Instant
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class WorkspaceSyncTest {
    @Test
    fun phoneInitiatedPairingUsesTheRegisteredIdentityAndSyncsBothWays() {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val phone = (target.applicationContext as StudyApplication).repository
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "workspace-peer").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val remote = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        val phoneName = "From phone ${UUID.randomUUID()}"
        val desktopName = "From peer ${UUID.randomUUID()}"
        try {
            StudyRepository(remote).use { peerRepository ->
                peerRepository.setPairingEnabled(true)
                peerRepository.savePartner(null, desktopName)
                phone.savePartner(null, phoneName)
                val server = PeerServer(remote, peerRepository, peerRepository.deviceId, 0)
                server.start()
                try {
                    val pairing = AndroidSyncRuntime.pairAddress("127.0.0.1", server.listeningPort)
                    assertEquals(phone.deviceId, peerRepository.peers().single().deviceId)
                    val peer = phone.peers().single { it.id == pairing.peerId }
                    assertEquals(peerRepository.deviceId, peer.deviceId)
                    val first = AndroidSyncRuntime.runLan(target, peer, "both")
                    assertTrue(first.pushed >= 1)
                    assertEquals(1, first.pulled)
                    assertTrue(peerRepository.partners().any { it.name == phoneName })
                    assertTrue(phone.partners().any { it.name == desktopName })
                    assertEquals(SyncRunResult(), AndroidSyncRuntime.runLan(target, peer, "both"))
                } finally {
                    server.stop()
                }
            }
        } finally {
            phone.partners().filter { it.name == phoneName || it.name == desktopName }.forEach { phone.deletePartner(it.id) }
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }

    @Test
    fun desktopJsonWithoutCharsetPreservesChineseConversationTitles() {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "workspace-http").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        try {
            StudyRepository(context).use { phone ->
                val module = "study_workspace"
                phone.createPeer("desktop-peer", "yumeStudy", "desktop", "Desktop", "desktop", "test-token")
                phone.grantModules("desktop-peer", "yumeStudy")
                phone.savePartner(null, "同步测试")
                phone.saveTopic(phone.partners().single().id, null, "物理", emptySet())
                val topic = phone.partners().single().topics.single()
                val conversation = checkNotNull(topic.selectedConversation)
                val title = "弹簧振动与共振"
                val change = SyncChange(module, "conversations", conversation.id, Instant.now().plusSeconds(1).toString(),
                    buildJsonObject {
                        put("id", conversation.id)
                        put("topic_id", topic.id)
                        put("title", title)
                        put("title_is_manual", 1)
                    })
                val payload = Json.encodeToString(SyncPushRequest("desktop", changes = listOf(change)))
                val server = PeerServer(context, phone, phone.deviceId, 0)
                server.start()
                try {
                    val url = URL("http://127.0.0.1:${server.listeningPort}/peer/v1/push")
                    val connection = url.openConnection() as HttpURLConnection
                    try {
                        connection.requestMethod = "POST"
                        connection.setRequestProperty("Content-Type", "application/json")
                        connection.setRequestProperty("X-YF-Peer-Token", "test-token")
                        connection.connectTimeout = 5_000
                        connection.readTimeout = 5_000
                        connection.doOutput = true
                        connection.outputStream.use { it.write(payload.encodeToByteArray()) }
                        assertEquals(200, connection.responseCode)
                        connection.inputStream.close()
                    } finally {
                        connection.disconnect()
                    }
                    assertEquals(title, phone.partners().single().topics.single().selectedConversation?.title)
                } finally {
                    server.stop()
                }
            }
        } finally {
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }

    @Test
    fun workspaceRecordsAndAttachmentReferencesRequireAStudyGrant() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(context.cacheDir.toPath(), "workspace-sync").toFile()
        val module = "study_workspace"
        val manifest = context.assets.open("$module.json").bufferedReader().use {
            ManifestLoader.load(it.readText())
        }
        try {
            val desktop = YumeCore(listOf(manifest), openDatabase(directory.resolve("desktop.db").path), "desktop", "yumeStudy")
            val phone = YumeCore(listOf(manifest), openDatabase(directory.resolve("phone.db").path), "phone", "yumeStudy")
            desktop.createPeer("paired-phone", "yumeStudy", "phone", "Phone", "android", "test-token")
            desktop.createPeer("other-product", "yumeFriend", "friend", "Friend", "android", "test-token")
            try {
                desktop.write(WriteRequest(module, "graph_nodes", WriteOp.CREATE, buildJsonObject {
                    put("id", "node")
                    put("topic_id", "topic")
                    put("title", "Motion")
                    put("items", """[{"id":"item","content":"Velocity","mastery":0.5}]""")
                    put("difficulty", 4)
                }))
                desktop.write(WriteRequest(module, "notes", WriteOp.CREATE, buildJsonObject {
                    put("id", "note")
                    put("topic_id", "topic")
                    put("node_id", "node")
                    put("title", "Notes")
                    put("body_md", "## Velocity")
                    put("is_favorite", 1)
                }))
                desktop.write(WriteRequest(module, "files", WriteOp.CREATE, buildJsonObject {
                    put("id", "course-folder")
                    put("topic_id", "topic")
                    put("name", "课件")
                    put("mime_type", FOLDER_MIME)
                }))
                desktop.write(WriteRequest(module, "files", WriteOp.CREATE, buildJsonObject {
                    put("id", "file")
                    put("topic_id", "topic")
                    put("name", "worksheet.pdf")
                    put("mime_type", "application/pdf")
                    put("asset_id", "worksheet-asset")
                    put("folder", "课件")
                    put("in_library", 1)
                }))
                val pull = SyncPullRequest("phone", moduleIds = listOf(module))
                assertTrue(desktop.pullForPeer("paired-phone", pull).changes.isEmpty())
                assertFalse(desktop.peerCanAccessAsset("paired-phone", "worksheet-asset", write = false))
                assertThrows(IllegalArgumentException::class.java) {
                    desktop.grant("other-product", GrantRequest(module, permission = "write"))
                }

                desktop.grant("paired-phone", GrantRequest(module, permission = "write"))
                val batch = desktop.pullForPeer("paired-phone", pull)
                assertEquals(setOf("graph_nodes", "notes", "files"), batch.changes.map { it.entityType }.toSet())
                assertTrue(desktop.peerCanAccessAsset("paired-phone", "worksheet-asset", write = false))
                phone.push(SyncPushRequest("desktop", batch.cursor, batch.changes, batch.tombstones))
                for (entity in listOf("graph_nodes", "notes", "files")) {
                    assertEquals(desktop.read(ReadRequest(module, entity)), phone.read(ReadRequest(module, entity)))
                }

                desktop.write(WriteRequest(module, "notes", WriteOp.DELETE, buildJsonObject { put("id", "note") }))
                val deletion = desktop.pullForPeer("paired-phone", pull.copy(cursor = batch.cursor))
                assertEquals("note", deletion.tombstones.single().entityId)
                phone.push(SyncPushRequest("desktop", deletion.cursor, deletion.changes, deletion.tombstones))
                assertTrue(phone.read(ReadRequest(module, "notes")).items.isEmpty())

                desktop.revokeGrant("paired-phone", module)
                assertFalse(desktop.peerCanAccessAsset("paired-phone", "worksheet-asset", write = false))
                assertTrue(desktop.pullForPeer("paired-phone", pull).changes.isEmpty())
            } finally {
                phone.close()
                desktop.close()
            }
        } finally {
            directory.deleteRecursively()
        }
    }
}
