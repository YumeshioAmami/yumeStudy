package com.yume.study

import android.content.ContextWrapper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.buildJsonObject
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
import java.util.concurrent.CountDownLatch
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class ModelStreamingTest {
    @Test
    fun deliversSseTextBeforeTheProviderFinishesTheResponse() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val server = ServerSocket(0)
        val firstDelta = CountDownLatch(1)
        val requests = LinkedBlockingQueue<String>()
        val serverErrors = LinkedBlockingQueue<Throwable>()
        val provider = Thread {
            try {
                server.accept().use { socket ->
                    val input = socket.getInputStream()
                    fun readLine(): String {
                        val bytes = ByteArrayOutputStream()
                        while (true) {
                            val byte = input.read()
                            if (byte < 0 || byte == 10) break
                            if (byte != 13) bytes.write(byte)
                        }
                        return bytes.toString(StandardCharsets.US_ASCII.name())
                    }
                    readLine()
                    var length = 0
                    while (true) {
                        val line = readLine()
                        if (line.isEmpty()) break
                        if (line.startsWith("Content-Length:", true)) length = line.substringAfter(':').trim().toInt()
                    }
                    requests.add(ByteArray(length).also { java.io.DataInputStream(input).readFully(it) }.toString(Charsets.UTF_8))
                    val events = listOf("速度", "为 4 m/s", "，方向向东。").map { text ->
                        "data: " + buildJsonObject {
                            put("choices", kotlinx.serialization.json.buildJsonArray {
                                add(buildJsonObject {
                                    put("delta", buildJsonObject { put("content", text) })
                                    put("finish_reason", kotlinx.serialization.json.JsonNull)
                                })
                            })
                        } + "\n\n"
                    } + listOf("data: [DONE]\n\n")
                    val responseBody = events.joinToString("").toByteArray(Charsets.UTF_8)
                    val header = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: ${responseBody.size}\r\nConnection: close\r\n\r\n"
                        .toByteArray(StandardCharsets.US_ASCII)
                    socket.getOutputStream().apply {
                        write(header)
                        write(events.first().toByteArray(Charsets.UTF_8))
                        flush()
                    }
                    check(firstDelta.await(5, TimeUnit.SECONDS)) { "SSE 第一段文字没有在剩余响应前到达。" }
                    socket.getOutputStream().apply {
                        write(events.drop(1).joinToString("").toByteArray(Charsets.UTF_8))
                        flush()
                    }
                }
            } catch (error: Throwable) {
                serverErrors.offer(error)
            }
        }.apply { start() }

        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "model-stream").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        try {
            StudyRepository(context).use { repository ->
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.localPort}/v1", "mock", ""))
                repository.savePartner(null, "Streaming partner")
                val partnerId = repository.partners().single().id
                repository.saveTopic(partnerId, null, "Streaming topic", emptySet())
                val conversationId = checkNotNull(repository.partners().single().topics.single().selectedConversationId)
                repository.appendMessage(conversationId, "用户问题")
                val deltas = StringBuilder()
                val response = repository.generateAssistant(conversationId, onDelta = { text, reset ->
                    if (reset) deltas.clear() else deltas.append(text)
                    if (deltas.isNotEmpty()) firstDelta.countDown()
                })
                assertEquals("速度为 4 m/s，方向向东。", response.content)
                assertEquals(response.content, deltas.toString())
                assertEquals(response, repository.messages(conversationId).last())
                assertTrue(requests.remove().contains("\"stream\":true"))
            }
        } finally {
            server.close()
            provider.join(2_000)
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
        assertTrue(serverErrors.toString(), serverErrors.isEmpty())
    }
}
