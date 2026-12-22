package com.yume.study

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

@Composable
internal fun AssistantMessageBody(message: Message, repository: StudyRepository, revision: Int) {
    val payload by produceState<String?>(null, message, repository, revision) {
        value = withContext(Dispatchers.IO) {
            buildJsonObject {
                put("markdown", message.content)
                put("figures", buildJsonArray {
                    for (attachment in message.attachments) {
                        if (attachment.mimeType !in FIGURE_MIME_TYPES) continue
                        val data = repository.figureSource(attachment)?.let { source ->
                            runCatching { Json.parseToJsonElement(source) }.getOrNull()
                        }
                        add(buildJsonObject {
                            put("id", attachment.id)
                            put("name", attachment.name)
                            put("mime_type", attachment.mimeType)
                            put("data", data ?: JsonNull)
                        })
                    }
                })
            }.toString()
        }
    }
    Column(Modifier.widthIn(max = 440.dp).fillMaxWidth().padding(13.dp)) {
        val json = payload
        if (json == null) Text(message.content, fontSize = 14.sp, lineHeight = 21.sp)
        else StudyMarkdownView(json)
        message.attachments.filter { it.mimeType !in FIGURE_MIME_TYPES }.forEach { attachment ->
            SaveAttachment(attachment, repository)
        }
    }
}

@Composable
internal fun SaveAttachment(attachment: MessageAttachment, repository: StudyRepository) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var status by remember(attachment.id) { mutableStateOf("") }
    val save = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument(
        attachment.mimeType.ifBlank { "application/octet-stream" },
    )) { uri ->
        if (uri != null) scope.launch {
            try {
                withContext(Dispatchers.IO) {
                    val source = repository.attachmentFile(attachment) ?: error("附件尚未同步到本机。")
                    val sink = context.contentResolver.openOutputStream(uri) ?: error("无法写入选定位置。")
                    sink.use { output -> source.inputStream().use { it.copyTo(output) } }
                }
                status = "已保存"
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                status = error.message ?: "保存失败"
            }
        }
    }
    PreviewFileButton(attachment.name, attachment.mimeType) { repository.attachmentFile(attachment)?.readBytes() }
    TextButton(onClick = {
        if (repository.attachmentFile(attachment) == null) status = "附件尚未同步到本机。"
        else save.launch(attachment.name)
    }) { Text("保存 ${attachment.name}") }
    if (status.isNotEmpty()) Text(status, style = MaterialTheme.typography.bodySmall)
}
