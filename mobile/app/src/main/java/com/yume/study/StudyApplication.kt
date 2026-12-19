package com.yume.study

import android.app.Application
import android.net.wifi.WifiManager
import androidx.compose.runtime.*
import kotlinx.coroutines.*

class StudyApplication : Application() {
    internal val repository by lazy { StudyRepository(this) }
    internal val replies by lazy { ReplyTasks(repository) }
    private var multicastLock: WifiManager.MulticastLock? = null

    override fun onCreate() {
        super.onCreate()
        val wifi = getSystemService(WIFI_SERVICE) as WifiManager
        multicastLock = wifi.createMulticastLock("yumeStudy-core-discovery").apply {
            setReferenceCounted(false)
            acquire()
        }
        AndroidSyncRuntime.start(this, repository)
    }

    override fun onTerminate() {
        AndroidSyncRuntime.stop()
        multicastLock?.release()
        repository.close()
        super.onTerminate()
    }
}

internal class ReplyTasks(private val repository: StudyRepository) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val jobs = mutableStateMapOf<String, Job>()
    private val states = mutableStateMapOf<String, State>()
    var revision by mutableIntStateOf(0)
        private set
    val activeIds: Set<String> get() = jobs.keys.toSet()

    data class State(val text: String = "", val tool: String? = null, val error: String? = null, val stoppedDraft: Pair<String, List<String>>? = null)

    fun state(id: String?) = states[id] ?: State()

    fun send(id: String, prompt: String, files: List<String>, context: android.content.Context) {
        if (id in jobs) return
        states[id] = State()
        val job = scope.launch(start = CoroutineStart.LAZY) {
            try {
                val documents = withContext(Dispatchers.IO) {
                    files.map { WorkspaceAssetStore.saveDocument(context, android.net.Uri.parse(it)) }
                }
                repository.appendMessage(id, prompt, documents)
                revision++
                repository.generateAssistant(
                    id,
                    onDelta = { text, reset -> withContext(Dispatchers.Main.immediate) {
                        val current = state(id)
                        states[id] = current.copy(text = if (reset) "" else current.text + text, tool = if (text.isNotBlank()) null else current.tool)
                    } },
                    onTool = { tool -> withContext(Dispatchers.Main.immediate) {
                        states[id] = state(id).copy(tool = tool)
                    } },
                )
                states.remove(id)
            } catch (cancelled: CancellationException) {
                states[id] = state(id).copy(text = "", tool = null, error = "已停止生成", stoppedDraft = prompt to files)
                throw cancelled
            } catch (failure: Exception) {
                states[id] = state(id).copy(tool = null, error = failure.message ?: "模型请求失败")
            } finally {
                jobs.remove(id)
                revision++
            }
        }
        jobs[id] = job
        job.start()
    }

    fun takeStoppedDraft(id: String): Pair<String, List<String>>? {
        val draft = state(id).stoppedDraft ?: return null
        states.remove(id)
        return draft
    }

    fun stop(id: String) {
        jobs[id]?.cancel()
    }
}
