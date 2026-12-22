package com.yume.study

import android.content.ContextWrapper
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import fi.iki.elonen.NanoHTTPD
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayInputStream
import java.nio.file.Files
import java.util.Base64
import java.util.UUID
import java.util.zip.ZipInputStream

@RunWith(AndroidJUnit4::class)
class SandboxRuntimeTest {
    @Test
    fun createsEditablePptxDocxAndPdfFromSelectedInputsAndStartsTheNextRunFresh() = runBlocking {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val code = """
            import json
            from pathlib import Path
            from docx import Document
            from reportlab.pdfgen import canvas
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
            from PIL import Image
            from pptx import Presentation
            from pptx.chart.data import CategoryChartData
            from pptx.enum.chart import XL_CHART_TYPE
            from pptx.enum.shapes import MSO_SHAPE
            from pptx.util import Inches
            from pypdf import PdfReader
            import js
            assert not hasattr(js, "fetch")
            manifest = json.loads(Path("inputs.json").read_text())
            assert [item["name"] for item in manifest] == ["力学.txt"]
            content = Path(manifest[0]["path"]).read_text()
            doc = Document()
            doc.add_paragraph(content)
            doc.save("output/物理.docx")
            pdf = canvas.Canvas("output/读数.pdf")
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
            pdf.setFont("STSong-Light", 16)
            pdf.drawString(40, 750, content)
            pdf.save()
            assert content in PdfReader("output/读数.pdf").pages[0].extract_text()
            Image.new("RGB", (4, 4), "green").save("output/图.png")
            presentation = Presentation()
            slide = presentation.slides.add_slide(presentation.slide_layouts[6])
            shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(0.5), Inches(5), Inches(1))
            shape.text = content
            data = CategoryChartData()
            data.categories = ["0 s", "1 s", "2 s"]
            data.add_series("Distance", [0, 4, 8])
            slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(2), Inches(5), Inches(3), data)
            slide.shapes.add_picture("output/图.png", Inches(6.5), Inches(2), Inches(1))
            presentation.save("output/运动课件.pptx")
        """.trimIndent()
        val request = buildJsonObject {
            put("code", code)
            put("inputs", buildJsonArray {
                add(buildJsonObject {
                    put("id", "example")
                    put("name", "力学.txt")
                    put("path", "input/example.txt")
                    put("data", Base64.getEncoder().encodeToString("速度为每秒四米".encodeToByteArray()))
                })
            })
        }
        val files = PhysicsRuntime.execute(context, "run_code", request.toString()).getValue("files").jsonArray
            .associate { item ->
                val file = item.jsonObject
                file.getValue("name").jsonPrimitive.content to Base64.getDecoder().decode(file.getValue("data").jsonPrimitive.content)
            }
        assertEquals(setOf("物理.docx", "读数.pdf", "图.png", "运动课件.pptx"), files.keys)
        val pptEntries = mutableMapOf<String, String>()
        ZipInputStream(ByteArrayInputStream(files.getValue("运动课件.pptx"))).use { zip ->
            generateSequence { zip.nextEntry }.forEach { entry ->
                pptEntries[entry.name] = if (entry.name == "ppt/slides/slide1.xml") zip.readBytes().decodeToString() else ""
            }
        }
        assertTrue(pptEntries.getValue("ppt/slides/slide1.xml").contains("速度为每秒四米"))
        assertTrue("ppt/charts/chart1.xml" in pptEntries && "ppt/media/image1.png" in pptEntries)
        val pdfFile = Files.createTempFile(context.cacheDir.toPath(), "physics", ".pdf").toFile()
        try {
            pdfFile.writeBytes(files.getValue("读数.pdf"))
            PdfRenderer(ParcelFileDescriptor.open(pdfFile, ParcelFileDescriptor.MODE_READ_ONLY)).use { pdf ->
                assertEquals(1, pdf.pageCount)
            }
        } finally {
            pdfFile.delete()
        }
        assertArrayEquals(byteArrayOf(-119, 80, 78, 71), files.getValue("图.png").copyOf(4))
        val document = ZipInputStream(ByteArrayInputStream(files.getValue("物理.docx"))).use { zip ->
            generateSequence { zip.nextEntry }.first { it.name == "word/document.xml" }
            zip.readBytes().decodeToString()
        }
        assertTrue(document.contains("速度为每秒四米"))

        val next = buildJsonObject {
            put("code", "from pathlib import Path\nassert not list(Path('input').iterdir())\nassert not list(Path('output').iterdir())\nprint('运行正常')")
            put("inputs", buildJsonArray {})
        }
        val fresh = PhysicsRuntime.execute(context, "run_code", next.toString())
        assertTrue(fresh.getValue("files").jsonArray.isEmpty())
        assertEquals("运行正常", fresh.getValue("stdout").jsonPrimitive.content)
    }

    @Test
    fun reusesSavedScriptInAnotherConversationAndRejectsOtherTopics() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "sandbox-conversation").toFile()
        val preferencesName = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferencesName, mode)
        }
        val allowed = WorkspaceAssetStore.saveGeneratedDocument(context, "速度.txt", "text/plain", "速度为每秒四米".encodeToByteArray())
        val forbidden = WorkspaceAssetStore.saveGeneratedDocument(context, "私有.txt", "text/plain", "不可读取".encodeToByteArray())
        val previous = WorkspaceAssetStore.saveGeneratedDocument(context, "旧对话.txt", "text/plain", "另一条对话".encodeToByteArray())
        val uploaded = WorkspaceAssetStore.saveGeneratedDocument(context, "补充.txt", "text/plain", "用时两秒".encodeToByteArray())
        val script = """
            import json
            from pathlib import Path
            from pptx import Presentation
            manifest = json.loads(Path("inputs.json").read_text())
            assert [item["name"] for item in manifest] == ["速度.txt", "补充.txt"]
            text = "，".join(Path(item["path"]).read_text() for item in manifest)
            Path("output/结果.txt").write_text(text)
            deck = Presentation()
            slide = deck.slides.add_slide(deck.slide_layouts[5])
            slide.shapes.title.text = text
            deck.save("output/实验课件.pptx")
        """.trimIndent()
        lateinit var scriptId: String
        lateinit var forbiddenScript: String
        lateinit var conversationId: String
        lateinit var topicId: String
        val server = object : NanoHTTPD(0) {
            override fun serve(session: IHTTPSession): Response {
                session.headers["content-type"] = "application/json; charset=utf-8"
                val body = mutableMapOf<String, String>()
                session.parseBody(body)
                val request = Json.parseToJsonElement(body.getValue("postData")).jsonObject
                val messages = request.getValue("messages").jsonArray
                val last = messages.last().jsonObject
                val message = if (last.getValue("role").jsonPrimitive.content == "user") {
                    check(uploaded.assetId in last.getValue("content").jsonPrimitive.content)
                    buildJsonObject {
                        put("role", "assistant")
                        put("tool_calls", buildJsonArray {
                            listOf(
                                Triple("forbidden-file", scriptId, listOf(forbidden.assetId)),
                                Triple("run", scriptId, listOf(allowed.assetId, uploaded.assetId)),
                                Triple("forbidden-conversation", scriptId, listOf(previous.assetId)),
                                Triple("forbidden-script", forbiddenScript, listOf(allowed.assetId)),
                            ).forEach { (id, script, files) ->
                                add(buildJsonObject {
                                    put("id", id)
                                    put("type", "function")
                                    put("function", buildJsonObject {
                                        put("name", "run_code")
                                        put("arguments", buildJsonObject {
                                            put("script_id", script)
                                            put("input_file_ids", buildJsonArray { files.forEach { add(JsonPrimitive(it)) } })
                                        }.toString())
                                    })
                                })
                            }
                        })
                    }
                } else {
                    val results = messages.takeLast(4).map { it.jsonObject.getValue("content").jsonPrimitive.content }
                    val files = Json.parseToJsonElement(results[1]).jsonObject.getValue("files").jsonArray
                    val link = files.first().jsonObject.getValue("markdown").jsonPrimitive.content
                    buildJsonObject { put("content", "执行完毕。\n\n$link\n\n" + results.filterIndexed { index, _ -> index != 1 }.joinToString("\n")) }
                }
                val response = buildJsonObject {
                    put("choices", buildJsonArray { add(buildJsonObject { put("message", message) }) })
                }
                return newFixedLengthResponse(Response.Status.OK, "application/json; charset=utf-8", response.toString())
            }
        }
        server.start()
        try {
            StudyRepository(context).use { repository ->
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.listeningPort}/v1", "mock", ""))
                repository.savePartner(null, "脚本验证")
                val partnerId = repository.partners().single().id
                repository.saveTopic(partnerId, null, "力学", emptySet())
                repository.saveTopic(partnerId, null, "光学", emptySet())
                val topics = repository.partners().single().topics.associateBy { it.name }
                val current = topics.getValue("力学")
                topicId = current.id
                val other = topics.getValue("光学")
                repository.createKnowledgeFolder(current.id, "", "实验记录")
                repository.createKnowledgeFolder(current.id, "实验记录", "第一次")
                repository.addKnowledgeFile(current.id, allowed.assetId, allowed.assetId, allowed.name, allowed.mime, "实验记录/第一次")
                assertEquals("实验记录/第一次", repository.knowledgeFiles(current.id).single { it.id == allowed.assetId }.folder)
                repository.addKnowledgeFile(other.id, forbidden.assetId, forbidden.assetId, forbidden.name, forbidden.mime)
                repository.appendMessage(checkNotNull(current.selectedConversationId), "", listOf(previous))
                scriptId = repository.saveScript(current.id, null, "复制读数", "输出读数", "选择速度资料", script)
                assertEquals("复制读数.py", repository.knowledgeFiles(current.id).single { it.id == scriptId }.name)
                repository.moveKnowledgeFile(current.id, scriptId, "实验记录")
                forbiddenScript = repository.saveScript(other.id, null, "其他主题", "其他主题", "", script)
                repository.newConversation(current.id)
                conversationId = checkNotNull(repository.partners().single().topics.single { it.id == current.id }.selectedConversationId)
                assertNotEquals(current.selectedConversationId, conversationId)
            }
            StudyRepository(context).use { repository ->
                repository.appendMessage(conversationId, "", listOf(uploaded))
                val reply = repository.generateAssistant(conversationId)
                assertEquals(2, Regex("输入文件不属于当前主题或对话").findAll(reply.content).count())
                assertTrue(reply.content.contains("脚本不属于当前主题"))
                val attachment = reply.attachments.single { it.name == "结果.txt" }
                assertEquals("结果.txt", attachment.name)
                assertTrue(reply.content.contains("[打开文件](/api/v1/files/${attachment.id}/content)"))
                assertEquals("速度为每秒四米，用时两秒", checkNotNull(repository.attachmentFile(attachment)).readText())
                val messages = repository.messages(conversationId)
                assertEquals("", messages.first().content)
                assertEquals(uploaded.assetId, messages.first().attachments.single().id)
                assertEquals(reply.copy(attachments = emptyList()), messages.last().copy(attachments = emptyList()))
                assertEquals(reply.attachments.toSet(), messages.last().attachments.toSet())
                repository.moveKnowledgeFile(topicId, allowed.assetId, "")
                assertEquals("", repository.knowledgeFiles(topicId).single { it.id == allowed.assetId }.folder)
                assertEquals("实验记录", repository.knowledgeFiles(topicId).single { it.id == scriptId }.folder)
                val deck = reply.attachments.single { it.name == "实验课件.pptx" }
                val entry = repository.knowledgeFiles(topicId).single { it.id == deck.id }
                assertEquals("application/vnd.openxmlformats-officedocument.presentationml.presentation", entry.mimeType)
                val deckFile = checkNotNull(repository.attachmentFile(deck))
                assertTrue(deckFile.exists())
                repository.removeKnowledgeEntry(topicId, deck.id)
                assertFalse(repository.knowledgeFiles(topicId).any { it.id == deck.id })
                assertTrue(repository.messages(conversationId).last().attachments.any { it.id == deck.id })
            }
        } finally {
            server.stop()
            target.deleteSharedPreferences(preferencesName)
            directory.deleteRecursively()
        }
    }
}
