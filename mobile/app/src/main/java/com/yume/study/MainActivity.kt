package com.yume.study

import android.os.Bundle
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.Base64
import java.io.ByteArrayOutputStream
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.AttachFile
import androidx.compose.material.icons.outlined.AccountTree
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.FolderOpen
import androidx.compose.material.icons.automirrored.outlined.StickyNote2
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.MoreVert
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.Stop
import androidx.compose.material3.*
import androidx.compose.foundation.Image
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.input.PasswordVisualTransformation
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

private enum class Page { Partners, Topics, Workspace }

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val study = application as StudyApplication
        setContent { StudyApp(study.repository, study.replies) }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun StudyApp(repository: StudyRepository, replies: ReplyTasks) {
    var partners by remember { mutableStateOf(repository.partners()) }
    var partnerId by rememberSaveable { mutableStateOf<String?>(null) }
    var topicId by rememberSaveable { mutableStateOf<String?>(null) }
    var tab by rememberSaveable { mutableIntStateOf(0) }
    var dialog by remember { mutableStateOf<String?>(null) }
    var editPartner by remember { mutableStateOf<Partner?>(null) }
    var editTopic by remember { mutableStateOf<Topic?>(null) }
    var editConversation by remember { mutableStateOf<Conversation?>(null) }
    var dark by remember { mutableStateOf(repository.darkTheme) }
    var palette by remember { mutableStateOf(repository.palette) }
    var historyOpen by remember { mutableStateOf(false) }
    var workspaceRevision by remember { mutableIntStateOf(0) }
    val partner = partners.firstOrNull { it.id == partnerId }
    val topic = partner?.topics?.firstOrNull { it.id == topicId }
    val page = when {
        topic != null -> Page.Workspace
        partner != null -> Page.Topics
        else -> Page.Partners
    }
    fun back() {
        if (page == Page.Workspace) topicId = null else partnerId = null
    }
    fun refresh() { partners = repository.partners(); workspaceRevision += 1 }
    LaunchedEffect(replies.revision) { refresh() }
    var repliesOpen by remember { mutableStateOf(false) }
    val activeReplies = replies.activeIds
    val conversationTitles = partners.flatMap { it.topics }.flatMap { it.conversations }.associate { it.id to it.title }
    val context = LocalContext.current
    val updateScope = rememberCoroutineScope()
    val uriHandler = androidx.compose.ui.platform.LocalUriHandler.current
    var updateVersion by rememberSaveable { mutableStateOf<String?>(null) }
    var updateStatus by remember { mutableStateOf("") }
    var checkingUpdate by remember { mutableStateOf(false) }
    suspend fun checkUpdate(manual: Boolean) {
        if (checkingUpdate) return
        checkingUpdate = true
        if (manual) updateStatus = "正在检查更新…"
        try {
            @Suppress("DEPRECATION")
            val info = context.packageManager.getPackageInfo(context.packageName, 0)
            val versionCode = if (android.os.Build.VERSION.SDK_INT >= 28) info.longVersionCode else info.versionCode.toLong()
            updateVersion = StudyUpdate.check(versionCode)
            if (manual) updateStatus = if (updateVersion == null) "已是最新版本" else "发现新版"
        } catch (cancelled: kotlinx.coroutines.CancellationException) {
            throw cancelled
        } catch (_: Exception) {
            if (manual) updateStatus = "检查更新失败，请稍后重试"
        } finally {
            checkingUpdate = false
        }
    }
    LaunchedEffect(Unit) { checkUpdate(false) }
    MaterialTheme(colorScheme = palette.scheme(dark)) {
        updateVersion?.let { version ->
            AlertDialog(
                onDismissRequest = { updateVersion = null },
                title = { Text("发现新版 $version") },
                confirmButton = { TextButton(onClick = {
                    uriHandler.openUri(StudyUpdate.downloads)
                    updateVersion = null
                }) { Text("前往下载") } },
                dismissButton = { TextButton(onClick = { updateVersion = null }) { Text("稍后") } },
            )
        }
        BackHandler(page != Page.Partners) { back() }
        Scaffold(containerColor = MaterialTheme.colorScheme.background, topBar = {
            TopAppBar(
                title = { Column {
                    Text(when (page) { Page.Partners -> "yumeStudy"; Page.Topics -> partner?.name ?: "主题"; Page.Workspace -> partner?.name ?: "学习" }, fontWeight = FontWeight.SemiBold, fontSize = 18.sp)
                    if (page == Page.Workspace) Text(topic?.name.orEmpty(), color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp)
                } },
                navigationIcon = { if (page != Page.Partners) IconButton(onClick = { back() }) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, "返回") } },
                actions = {
                    if (activeReplies.isNotEmpty()) Box {
                        TextButton(onClick = { repliesOpen = true }) { Text("生成中 · ${activeReplies.size}") }
                        DropdownMenu(repliesOpen, { repliesOpen = false }) {
                            activeReplies.forEach { id ->
                                DropdownMenuItem(
                                    text = { Text("停止 · ${conversationTitles[id] ?: "对话"}") },
                                    leadingIcon = { Icon(Icons.Outlined.Stop, null) },
                                    onClick = { replies.stop(id); repliesOpen = false },
                                )
                            }
                        }
                    }
                    if (page != Page.Workspace) IconButton(onClick = { editPartner = null; editTopic = null; dialog = if (page == Page.Partners) "newPartner" else "newTopic" }) { Icon(Icons.Outlined.Add, if (page == Page.Partners) "新增伙伴" else "新增主题") }
                    if (page == Page.Workspace) Box {
                        IconButton(onClick = { historyOpen = true }) { Icon(Icons.Outlined.History, "切换对话") }
                        DropdownMenu(historyOpen, { historyOpen = false }) {
                            DropdownMenuItem(text = { Text("切换本主题对话") }, onClick = {}, enabled = false)
                            topic?.conversations?.forEach { conversation -> DropdownMenuItem(
                                text = { Text((if (conversation.id == topic.selectedConversationId) "✓  " else "") + conversation.title) },
                                trailingIcon = { IconButton(onClick = { editConversation = conversation; historyOpen = false }) {
                                    Icon(Icons.Outlined.Edit, "重命名对话", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                                } },
                                onClick = { repository.selectConversation(topic.id, conversation.id); refresh(); tab = 0; historyOpen = false }
                            ) }
                            HorizontalDivider()
                            DropdownMenuItem(text = { Text("＋ 新建对话") }, onClick = {
                                topic?.let { repository.newConversation(it.id); refresh(); tab = 0 }
                                historyOpen = false
                            })
                        }
                    }
                    IconButton(onClick = { dialog = "settings" }) { Icon(Icons.Outlined.Settings, "设置") }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background)
            )
        }, bottomBar = {
            if (page == Page.Workspace && WindowInsets.ime.getBottom(androidx.compose.ui.platform.LocalDensity.current) == 0) {
                val tabs = listOf("对话" to Icons.Outlined.ChatBubbleOutline, "图谱" to Icons.Outlined.AccountTree,
                    "笔记" to Icons.AutoMirrored.Outlined.StickyNote2, "知识库" to Icons.Outlined.FolderOpen)
                NavigationBar {
                    tabs.forEachIndexed { index, (label, icon) ->
                        NavigationBarItem(selected = tab == index, onClick = { tab = index },
                            icon = { Icon(icon, null) }, label = { Text(label) })
                    }
                }
            }
        }) { padding ->
            when (page) {
                Page.Partners -> PartnerList(partners, padding,
                    { partnerId = it.id; topicId = null },
                    { editPartner = it; dialog = "editPartner" },
                    { editPartner = it; dialog = "deletePartner" })
                Page.Topics -> TopicList(partner, padding,
                    { topicId = it.id; tab = 0 },
                    { editTopic = it; dialog = "editTopic" },
                    { editTopic = it; dialog = "deleteTopic" })
                Page.Workspace -> Workspace(tab, checkNotNull(topic), repository, replies, workspaceRevision, padding) { refresh() }
            }
            when (dialog) {
                "settings" -> SettingsDialog(dark, { dark = it; repository.darkTheme = it }, palette,
                    { palette = it; repository.palette = it }, { dialog = "model" },
                    { dialog = "ecosystem" }, { dialog = "about" }) { dialog = null }
                "about" -> AboutDialog(updateStatus, checkingUpdate, { updateScope.launch { checkUpdate(true) } }) { dialog = "settings" }
                "model" -> ModelDialog(repository.modelConfiguration(), { configuration ->
                    repository.saveModelConfiguration(configuration)
                    dialog = "settings"
                }) { dialog = "settings" }
                "ecosystem" -> SyncSettingsDialog(repository, { refresh() }) { dialog = "settings" }
                "newPartner", "editPartner" -> PartnerDialog(
                    if (dialog == "newPartner") "新增伙伴" else "编辑伙伴", editPartner,
                    { name, avatar, personality, tone, style ->
                        repository.savePartner(editPartner?.id, name, avatar, personality, tone, style)
                        refresh()
                        dialog = null
                    },
                    { dialog = null })
                "newTopic", "editTopic" -> TopicDialog(
                    if (dialog == "newTopic") "新建主题" else "编辑主题", editTopic,
                    repository.toolPackNames(),
                    { name, packs ->
                        partner?.let { repository.saveTopic(it.id, editTopic?.id, name, packs.toSet()) }
                        refresh()
                        dialog = null
                    },
                    { dialog = null })
                "deletePartner", "deleteTopic" -> {
                    val deletingPartner = dialog == "deletePartner"
                    val name = if (deletingPartner) editPartner?.name else editTopic?.name
                    AlertDialog(
                        onDismissRequest = { dialog = null },
                        title = { Text("删除「${name.orEmpty()}」？") },
                        text = { Text("其所属的学习数据也会一并删除。") },
                        confirmButton = { TextButton(onClick = {
                            if (deletingPartner) editPartner?.let { repository.deletePartner(it.id) }
                            else editTopic?.let { repository.deleteTopic(it.id) }
                            refresh()
                            dialog = null
                        }) { Text("删除") } },
                        dismissButton = { TextButton(onClick = { dialog = null }) { Text("取消") } },
                    )
                }
            }
            editConversation?.let { conversation ->
                NameDialog("重命名对话", conversation.title, { title ->
                    repository.renameConversation(conversation.id, title)
                    refresh()
                    editConversation = null
                }) { editConversation = null }
            }
        }
    }
}

@Composable
private fun PageHeading(title: String) {
    Text(title, fontSize = 25.sp, fontWeight = FontWeight.Medium, modifier = Modifier.padding(top = 10.dp))
}

@Composable
private fun InitialAvatar(name: String, avatarUrl: String? = null) {
    val bitmap = remember(avatarUrl) {
        runCatching {
            avatarUrl?.substringAfter("base64,")?.let { Base64.decode(it, Base64.DEFAULT) }
                ?.let { bytes -> BitmapFactory.decodeByteArray(bytes, 0, bytes.size) }
        }.getOrNull()
    }
    Box(Modifier.size(44.dp).clip(CircleShape).background(Color(0xFFE0E9DF)), contentAlignment = Alignment.Center) {
        if (bitmap != null) Image(bitmap.asImageBitmap(), contentDescription = "$name 的头像", modifier = Modifier.fillMaxSize(), contentScale = androidx.compose.ui.layout.ContentScale.Crop)
        else Text(name.trim().take(1).ifBlank { "伙" }, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold, fontSize = 17.sp)
    }
}

@Composable
private fun PartnerList(partners: List<Partner>, padding: PaddingValues, open: (Partner) -> Unit, edit: (Partner) -> Unit, delete: (Partner) -> Unit) {
    LazyColumn(Modifier.fillMaxSize().padding(padding).padding(horizontal = 20.dp), contentPadding = PaddingValues(bottom = 24.dp)) {
        item { PageHeading("学习伙伴"); Text("全部伙伴 · ${partners.size} 位", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(vertical = 12.dp)) }
        items(partners, key = { it.id }) { item ->
            var menu by remember { mutableStateOf(false) }
            Row(Modifier.fillMaxWidth().clickable { open(item) }.padding(vertical = 13.dp), verticalAlignment = Alignment.CenterVertically) {
                InitialAvatar(item.name, item.avatarUrl)
                Column(Modifier.weight(1f).padding(start = 12.dp)) {
                    Text(item.name, fontWeight = FontWeight.SemiBold)
                    Text(item.topics.lastOrNull()?.name?.let { "最近主题：$it" } ?: "还没有主题", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(top = 4.dp))
                }
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "伙伴操作", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    DropdownMenu(menu, { menu = false }) {
                        DropdownMenuItem(text = { Text("编辑") }, leadingIcon = { Icon(Icons.Outlined.Edit, null) }, onClick = { menu = false; edit(item) })
                        DropdownMenuItem(text = { Text("删除") }, leadingIcon = { Icon(Icons.Outlined.DeleteOutline, null) }, onClick = { menu = false; delete(item) })
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
    }
}

@Composable
private fun TopicList(partner: Partner?, padding: PaddingValues, open: (Topic) -> Unit, edit: (Topic) -> Unit, delete: (Topic) -> Unit) {
    LazyColumn(Modifier.fillMaxSize().padding(padding).padding(horizontal = 20.dp), contentPadding = PaddingValues(bottom = 24.dp)) {
        item { PageHeading("学习主题"); Text("${partner?.topics?.size ?: 0} 个主题", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(vertical = 12.dp)) }
        items(partner?.topics?.toList() ?: emptyList(), key = { it.id }) { item ->
            var menu by remember { mutableStateOf(false) }
            Row(Modifier.fillMaxWidth().clickable { open(item) }.padding(vertical = 15.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(item.name, fontWeight = FontWeight.SemiBold)
                    Text("最近对话：${item.selectedConversation?.title ?: "还没有对话"}", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(top = 5.dp))
                    Text("${item.conversations.size} 个对话", color = MaterialTheme.colorScheme.primary, fontSize = 11.sp, modifier = Modifier.padding(top = 5.dp))
                }
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "主题操作", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    DropdownMenu(menu, { menu = false }) {
                        DropdownMenuItem(text = { Text("编辑主题") }, leadingIcon = { Icon(Icons.Outlined.Edit, null) }, onClick = { menu = false; edit(item) })
                        DropdownMenuItem(text = { Text("删除主题") }, leadingIcon = { Icon(Icons.Outlined.DeleteOutline, null) }, onClick = { menu = false; delete(item) })
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
    }
}

@Composable
private fun Workspace(tab: Int, topic: Topic, repository: StudyRepository,
    replies: ReplyTasks, revision: Int, padding: PaddingValues, onChanged: () -> Unit) {
    Box(Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding)) {
        when (tab) {
            0 -> ConversationView(topic.selectedConversation, repository, replies, revision)
            1 -> GraphPanel(topic, repository, revision, onChanged)
            2 -> NotesView(topic, repository, revision)
            3 -> KnowledgeFilesView(topic, repository, revision)
        }
    }
}

@Composable
private fun GraphPanel(topic: Topic, repository: StudyRepository, revision: Int, onChanged: () -> Unit) {
    val nodes = remember(topic.id, revision) { repository.graphNodes(topic.id) }
    val edges = remember(topic.id, revision) { repository.graphEdges(topic.id) }
    val routes = remember(topic.id, revision) { repository.routes(topic.id) }
    val notes = remember(topic.id, revision) { repository.notes(topic.id) }
    val activeRoute = routes.firstOrNull { it.id == topic.activeRouteId }
    var manageRoutes by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(topic.name, fontWeight = FontWeight.SemiBold, fontSize = 16.sp)
                Text(activeRoute?.title ?: "自由学习", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp)
            }
            TextButton(onClick = { manageRoutes = true }) { Text("学习路线") }
        }
        KnowledgeGraph(
            topic = topic,
            nodes = nodes,
            edges = edges,
            selectedRoute = activeRoute,
            notes = notes,
            modifier = Modifier.weight(1f),
            onSaveNode = { existing, title, parentId, difficulty, items ->
                repository.saveGraphNode(topic.id, existing?.id, title, parentId, difficulty, items)
                onChanged()
            },
            onDeleteNode = { node -> repository.deleteGraphNode(topic.id, node.id); onChanged() },
        )
    }
    if (manageRoutes) RouteManagerDialog(topic, nodes, routes, activeRoute?.id, repository, onChanged) { manageRoutes = false }
}

@Composable
private fun RouteManagerDialog(
    topic: Topic,
    nodes: List<KnowledgeNode>,
    routes: List<LearningRoute>,
    activeRouteId: String?,
    repository: StudyRepository,
    onChanged: () -> Unit,
    dismiss: () -> Unit,
) {
    var editor by remember { mutableStateOf<LearningRoute?>(null) }
    var creating by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf<LearningRoute?>(null) }
    if (creating || editor != null) {
        RouteEditorDialog(editor, nodes, { title, color, nodeIds ->
            repository.saveRoute(topic.id, editor?.id, title, color, nodeIds)
            creating = false
            editor = null
            onChanged()
        }) { creating = false; editor = null }
    } else {
        AlertDialog(onDismissRequest = dismiss, title = { Text("学习路线") }, text = {
            Column(Modifier.heightIn(max = 480.dp)) {
                TextButton(onClick = {
                    repository.activateRoute(topic.id, null)
                    onChanged()
                    dismiss()
                }) { Text(if (activeRouteId == null) "✓ 自由学习" else "自由学习") }
                if (routes.isEmpty()) Text("当前主题还没有学习路线", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp)
                routes.forEach { route ->
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        TextButton(onClick = {
                            repository.activateRoute(topic.id, route.id)
                            onChanged()
                            dismiss()
                        }, modifier = Modifier.weight(1f)) { Text((if (route.id == activeRouteId) "✓ " else "") + route.title) }
                        IconButton(onClick = { editor = route }) { Icon(Icons.Outlined.Edit, "编辑路线") }
                        IconButton(onClick = { deleting = route }) { Icon(Icons.Outlined.DeleteOutline, "删除路线") }
                    }
                }
            }
        }, confirmButton = { TextButton(onClick = { creating = true }) { Text("新建路线") } },
            dismissButton = { TextButton(onClick = dismiss) { Text("完成") } })
    }
    deleting?.let { route ->
        AlertDialog(onDismissRequest = { deleting = null }, title = { Text("删除「${route.title}」？") },
            confirmButton = { TextButton(onClick = {
                repository.deleteRoute(topic.id, route.id)
                deleting = null
                onChanged()
                dismiss()
            }) { Text("删除") } },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("取消") } })
    }
}

@Composable
private fun RouteEditorDialog(route: LearningRoute?, nodes: List<KnowledgeNode>, save: (String, String, List<String>) -> Unit, dismiss: () -> Unit) {
    var title by remember(route) { mutableStateOf(route?.title.orEmpty()) }
    val colors = listOf("#547658", "#547AA5", "#A66B54", "#8A6DA5", "#B18A3B")
    var color by remember(route) { mutableStateOf(route?.color ?: colors.first()) }
    val originalOrder = route?.nodeIds.orEmpty()
    var selected by remember(route) { mutableStateOf(originalOrder.toSet()) }
    AlertDialog(onDismissRequest = dismiss, title = { Text(if (route == null) "新建路线" else "编辑路线") }, text = {
        Column(Modifier.heightIn(max = 500.dp).verticalScroll(rememberScrollState())) {
            OutlinedTextField(title, { title = it }, label = { Text("路线名称") }, singleLine = true)
            Text("路线颜色", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                colors.forEach { value -> FilterChip(selected = color == value, onClick = { color = value }, label = { Text(value) }) }
            }
            Text("包含节点", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
            nodes.forEach { node -> Row(Modifier.fillMaxWidth().clickable {
                selected = if (node.id in selected) selected - node.id else selected + node.id
            }, verticalAlignment = Alignment.CenterVertically) {
                Checkbox(node.id in selected, { checked -> selected = if (checked) selected + node.id else selected - node.id })
                Text(node.title)
            } }
        }
    }, confirmButton = { TextButton(enabled = title.isNotBlank(), onClick = {
        val ordered = (originalOrder + nodes.map { it.id }).distinct().filter { it in selected }
        save(title.trim(), color, ordered)
    }) { Text("保存") } }, dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}

@Composable
private fun NotesView(topic: Topic, repository: StudyRepository, revision: Int) {
    var notes by remember(topic.id, revision) { mutableStateOf(repository.notes(topic.id)) }
    val nodes = remember(topic.id, revision) { repository.graphNodes(topic.id) }
    var editing by remember { mutableStateOf<StudyNote?>(null) }
    var creating by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf<StudyNote?>(null) }

    fun refresh() { notes = repository.notes(topic.id) }

    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(20.dp)) {
        item {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("笔记", fontSize = 21.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                IconButton(onClick = { creating = true }) { Icon(Icons.Outlined.Add, "新建笔记", tint = MaterialTheme.colorScheme.primary) }
            }
            Text("属于主题「${topic.name}」", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(bottom = 14.dp))
        }
        if (notes.isEmpty()) item { Text("当前主题还没有笔记", color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(vertical = 14.dp)) }
        items(notes, key = { it.id }) { note ->
            var menu by remember(note.id) { mutableStateOf(false) }
            Row(Modifier.fillMaxWidth().clickable { editing = note }.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(note.title, fontWeight = FontWeight.Medium)
                    nodes.find { it.id == note.nodeId }?.let { node ->
                        Text(node.title, color = MaterialTheme.colorScheme.primary, fontSize = 12.sp)
                    }
                    Text(note.body.lineSequence().firstOrNull().orEmpty(), color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp,
                        maxLines = 1, modifier = Modifier.padding(top = 4.dp))
                }
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "笔记操作", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    DropdownMenu(menu, { menu = false }) {
                        DropdownMenuItem(text = { Text("删除笔记") }, leadingIcon = { Icon(Icons.Outlined.DeleteOutline, null) }, onClick = { menu = false; deleting = note })
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
    }
    if (creating || editing != null) {
        NoteDialog(editing, nodes, { title, body, favorite, nodeId ->
            repository.saveNote(topic.id, editing?.id, title, body, favorite, nodeId)
            refresh()
            creating = false
            editing = null
        }) { creating = false; editing = null }
    }
    deleting?.let { note ->
        AlertDialog(onDismissRequest = { deleting = null }, title = { Text("删除「${note.title}」？") },
            confirmButton = { TextButton(onClick = { repository.deleteNote(topic.id, note.id); refresh(); deleting = null }) { Text("删除") } },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("取消") } })
    }
}

@Composable
private fun NoteDialog(note: StudyNote?, nodes: List<KnowledgeNode>, save: (String, String, Boolean, String?) -> Unit, dismiss: () -> Unit) {
    var title by remember(note) { mutableStateOf(note?.title.orEmpty()) }
    var body by remember(note) { mutableStateOf(note?.body.orEmpty()) }
    var favorite by remember(note) { mutableStateOf(note?.favorite ?: false) }
    var nodeId by remember(note) { mutableStateOf(note?.nodeId) }
    var chooseNode by remember { mutableStateOf(false) }
    AlertDialog(onDismissRequest = dismiss, title = { Text(if (note == null) "新建笔记" else "编辑笔记") }, text = {
        Column(Modifier.heightIn(max = 480.dp).verticalScroll(rememberScrollState())) {
            OutlinedTextField(title, { title = it }, label = { Text("标题") }, singleLine = true)
            OutlinedTextField(body, { body = it }, label = { Text("Markdown 正文") }, minLines = 5,
                modifier = Modifier.fillMaxWidth().padding(top = 8.dp))
            if (nodes.isNotEmpty()) Box {
                TextButton(onClick = { chooseNode = true }) {
                    Text("挂载节点：${nodes.find { it.id == nodeId }?.title ?: "未挂载"}")
                }
                DropdownMenu(chooseNode, { chooseNode = false }) {
                    DropdownMenuItem(text = { Text("未挂载") }, onClick = { nodeId = null; chooseNode = false })
                    nodes.forEach { node ->
                        DropdownMenuItem(text = { Text(node.title) }, onClick = { nodeId = node.id; chooseNode = false })
                    }
                }
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(favorite, { favorite = it })
                Text("收藏")
            }
        }
    }, confirmButton = { TextButton(enabled = title.isNotBlank(), onClick = { save(title.trim(), body, favorite, nodeId) }) { Text("保存") } },
        dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}

@Composable
private fun KnowledgeFilesView(topic: Topic, repository: StudyRepository, revision: Int) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var files by remember(topic.id, revision) { mutableStateOf(repository.knowledgeFiles(topic.id)) }
    var scripts by remember(topic.id, revision) { mutableStateOf(repository.scripts(topic.id)) }
    var materials by remember(topic.id, revision) { mutableStateOf(repository.packMaterials(topic.id)) }
    var editingMaterial by remember { mutableStateOf<PackMaterial?>(null) }
    var materialKind by remember { mutableStateOf("") }
    var editingScript by remember { mutableStateOf<SandboxScript?>(null) }
    var scriptDialogOpen by remember { mutableStateOf(false) }
    var deletingScript by remember { mutableStateOf<SandboxScript?>(null) }
    var deleting by remember { mutableStateOf<KnowledgeFile?>(null) }
    var error by remember { mutableStateOf("") }
    var loading by remember { mutableStateOf(false) }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) scope.launch {
            loading = true
            error = ""
            try {
                val stored = WorkspaceAssetStore.saveDocument(context, uri)
                withContext(Dispatchers.IO) {
                    repository.addKnowledgeFile(topic.id, stored.assetId, stored.assetId, stored.name, stored.mime)
                }
                files = repository.knowledgeFiles(topic.id)
            } catch (failure: Exception) {
                error = failure.message ?: "导入资料失败"
            } finally {
                loading = false
            }
        }
    }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(20.dp)) {
        item {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("知识库", fontSize = 21.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                IconButton(enabled = !loading, onClick = { picker.launch(arrayOf("*/*")) }) { Icon(Icons.Outlined.Add, "添加资料", tint = MaterialTheme.colorScheme.primary) }
            }
            Text("属于主题「${topic.name}」", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(bottom = 14.dp))
            Text("资料", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold)
        }
        if (files.isEmpty()) item { Text(if (loading) "正在导入…" else "当前主题还没有资料", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(vertical = 12.dp)) }
        items(files, key = { it.id }) { file ->
            var menu by remember(file.id) { mutableStateOf(false) }
            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(file.name, fontWeight = FontWeight.Medium)
                    Text(file.mimeType, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp, modifier = Modifier.padding(top = 3.dp))
                }
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "资料操作", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    DropdownMenu(menu, { menu = false }) {
                        DropdownMenuItem(text = { Text("移除资料") }, leadingIcon = { Icon(Icons.Outlined.DeleteOutline, null) }, onClick = { menu = false; deleting = file })
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
        item {
            if (topic.packs.isNotEmpty()) {
                Row(Modifier.fillMaxWidth().padding(top = 18.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("工具包学习材料", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                    IconButton(onClick = { editingMaterial = null; materialKind = "configuration" }) {
                        Icon(Icons.Outlined.Add, "添加学习材料", tint = MaterialTheme.colorScheme.primary)
                    }
                }
                Text("配置和流程会随主题同步", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp)
            }
        }
        items(materials, key = { it.id }) { material ->
            var menu by remember(material.id) { mutableStateOf(false) }
            Row(Modifier.fillMaxWidth().padding(vertical = 7.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(material.title, fontWeight = FontWeight.Medium)
                    Text(if (material.kind == "configuration") "学习配置" else "学习流程 · ${material.content["applies_to"]?.jsonPrimitive?.contentOrNull.orEmpty()}",
                        color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp, modifier = Modifier.padding(top = 3.dp))
                }
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "学习材料操作", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    DropdownMenu(menu, { menu = false }) {
                        DropdownMenuItem(text = { Text("编辑") }, leadingIcon = { Icon(Icons.Outlined.Edit, null) }, onClick = { menu = false; editingMaterial = material })
                        DropdownMenuItem(text = { Text("删除") }, leadingIcon = { Icon(Icons.Outlined.DeleteOutline, null) }, onClick = {
                            menu = false
                            repository.deletePackMaterial(material.id)
                            materials = repository.packMaterials(topic.id)
                        })
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
        item {
            Row(Modifier.fillMaxWidth().padding(top = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("代码沙盒", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                IconButton(onClick = { editingScript = null; scriptDialogOpen = true }) {
                    Icon(Icons.Outlined.Add, "新建脚本", tint = MaterialTheme.colorScheme.primary)
                }
            }
            if (scripts.isEmpty()) Text("此主题还没有保存的脚本", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(vertical = 12.dp))
        }
        items(scripts, key = { it.id }) { script ->
            var menu by remember(script.id) { mutableStateOf(false) }
            Row(Modifier.fillMaxWidth().padding(vertical = 7.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(script.name, fontWeight = FontWeight.Medium)
                    Text(script.description, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp, modifier = Modifier.padding(top = 3.dp))
                }
                Box {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Outlined.MoreVert, "脚本操作", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    DropdownMenu(menu, { menu = false }) {
                        DropdownMenuItem(text = { Text("编辑") }, leadingIcon = { Icon(Icons.Outlined.Edit, null) }, onClick = {
                            menu = false; editingScript = script; scriptDialogOpen = true
                        })
                        DropdownMenuItem(text = { Text("删除") }, leadingIcon = { Icon(Icons.Outlined.DeleteOutline, null) }, onClick = {
                            menu = false; deletingScript = script
                        })
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
        if (error.isNotBlank()) item { Text(error, color = MaterialTheme.colorScheme.error, fontSize = 12.sp, modifier = Modifier.padding(top = 10.dp)) }
    }
    deleting?.let { file ->
        AlertDialog(onDismissRequest = { deleting = null }, title = { Text("移除「${file.name}」？") },
            confirmButton = { TextButton(onClick = { repository.deleteKnowledgeFile(file.id); files = repository.knowledgeFiles(topic.id); deleting = null }) { Text("移除") } },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("取消") } })
    }
    deletingScript?.let { script ->
        AlertDialog(onDismissRequest = { deletingScript = null }, title = { Text("删除脚本「${script.name}」？") },
            confirmButton = { TextButton(onClick = {
                repository.deleteScript(script.id)
                scripts = repository.scripts(topic.id)
                deletingScript = null
            }) { Text("删除") } },
            dismissButton = { TextButton(onClick = { deletingScript = null }) { Text("取消") } })
    }
    if (scriptDialogOpen) ScriptDialog(editingScript, save = { name, description, inputs, code ->
        repository.saveScript(topic.id, editingScript, name, description, inputs, code)
        scripts = repository.scripts(topic.id)
        editingScript = null
        scriptDialogOpen = false
    }, dismiss = { scriptDialogOpen = false; editingScript = null })
    if (topic.packs.isNotEmpty() && (editingMaterial != null || materialKind.isNotBlank())) {
        PackMaterialDialog(topic.packs, editingMaterial, if (editingMaterial == null) materialKind else editingMaterial!!.kind,
            repository.toolPackNames(),
            save = { packId, kind, title, content ->
                repository.savePackMaterial(topic.id, editingMaterial, packId, kind, title, content)
                materials = repository.packMaterials(topic.id)
                editingMaterial = null
                materialKind = ""
            }, dismiss = { editingMaterial = null; materialKind = "" })
    }
}

@Composable
private fun ScriptDialog(script: SandboxScript?, save: (String, String, String, String) -> Unit, dismiss: () -> Unit) {
    var name by remember(script) { mutableStateOf(script?.name.orEmpty()) }
    var description by remember(script) { mutableStateOf(script?.description.orEmpty()) }
    var inputs by remember(script) { mutableStateOf(script?.inputs.orEmpty()) }
    var code by remember(script) { mutableStateOf(script?.code.orEmpty()) }
    AlertDialog(onDismissRequest = dismiss, title = { Text(if (script == null) "新建沙盒脚本" else "编辑沙盒脚本") }, text = {
        Column(Modifier.heightIn(max = 560.dp).verticalScroll(rememberScrollState())) {
            OutlinedTextField(name, { name = it }, label = { Text("名称") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(description, { description = it }, label = { Text("用途说明") }, minLines = 2, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
            OutlinedTextField(inputs, { inputs = it }, label = { Text("所需资料与输入说明") }, minLines = 2, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
            OutlinedTextField(code, { code = it }, label = { Text("Python 代码") }, minLines = 8, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
        }
    }, confirmButton = { TextButton(enabled = name.isNotBlank() && description.isNotBlank() && code.isNotBlank(), onClick = {
        save(name.trim(), description.trim(), inputs.trim(), code)
    }) { Text("保存") } }, dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}

@Composable
private fun PackMaterialDialog(packs: Set<String>, material: PackMaterial?, initialKind: String,
                              packNames: Map<String, String>,
                              save: (String, String, String, kotlinx.serialization.json.JsonObject) -> Unit,
                              dismiss: () -> Unit) {
    var packId by remember(material) { mutableStateOf(material?.packId ?: packs.first()) }
    var kind by remember(material) { mutableStateOf(material?.kind ?: initialKind) }
    var title by remember(material) { mutableStateOf(material?.title.orEmpty()) }
    var guidance by remember(material) { mutableStateOf(material?.content?.get("guidance")?.jsonPrimitive?.contentOrNull.orEmpty()) }
    var appliesTo by remember(material) { mutableStateOf(material?.content?.get("applies_to")?.jsonPrimitive?.contentOrNull.orEmpty()) }
    var steps by remember(material) { mutableStateOf(material?.content?.get("steps")?.jsonArray?.joinToString("\n") { it.jsonPrimitive.content }.orEmpty()) }
    var keywords by remember(material) { mutableStateOf(material?.content?.get("keywords")?.jsonArray?.joinToString("\n") { it.jsonPrimitive.content }.orEmpty()) }
    AlertDialog(onDismissRequest = dismiss, title = { Text(if (material == null) "新增工具包学习材料" else "编辑工具包学习材料") }, text = {
        Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState())) {
            Text("所属工具包", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp)
            packs.forEach { id -> Row(Modifier.fillMaxWidth().clickable { packId = id }, verticalAlignment = Alignment.CenterVertically) {
                RadioButton(packId == id, { packId = id })
                Text(packNames[id] ?: id)
            } }
            if (material == null) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(kind == "configuration", { kind = "configuration" }, label = { Text("学习配置") })
                FilterChip(kind == "workflow", { kind = "workflow" }, label = { Text("学习流程") })
            }
            OutlinedTextField(title, { title = it }, label = { Text("标题") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            if (kind == "configuration") {
                OutlinedTextField(guidance, { guidance = it }, label = { Text("指导内容") }, minLines = 4, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
            } else {
                OutlinedTextField(appliesTo, { appliesTo = it }, label = { Text("适用范围") }, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
                OutlinedTextField(steps, { steps = it }, label = { Text("步骤，每行一项") }, minLines = 4, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
                OutlinedTextField(keywords, { keywords = it }, label = { Text("匹配关键词，每行一项") }, minLines = 2, modifier = Modifier.fillMaxWidth().padding(top = 6.dp))
            }
        }
    }, confirmButton = { TextButton(enabled = title.isNotBlank() &&
        (if (kind == "configuration") guidance.isNotBlank() else appliesTo.isNotBlank() && steps.lines().any { it.isNotBlank() }), onClick = {
        val content = if (kind == "configuration") buildJsonObject { put("guidance", guidance.trim()) }
        else buildJsonObject {
            put("applies_to", appliesTo.trim())
            put("steps", kotlinx.serialization.json.buildJsonArray { steps.lines().map(String::trim).filter(String::isNotEmpty).forEach { add(kotlinx.serialization.json.JsonPrimitive(it)) } })
            put("keywords", kotlinx.serialization.json.buildJsonArray { keywords.lines().map(String::trim).filter(String::isNotEmpty).forEach { add(kotlinx.serialization.json.JsonPrimitive(it)) } })
            material?.content?.get("tool_ids")?.let { put("tool_ids", it) }
        }
        save(packId, kind, title.trim(), content)
    }) { Text("保存") } }, dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}

@Composable
private fun ConversationView(conversation: Conversation?, repository: StudyRepository, replies: ReplyTasks, revision: Int) {
    val messages = remember(conversation?.id, revision, replies.revision) { conversation?.let { repository.messages(it.id) }.orEmpty() }
    var input by rememberSaveable(conversation?.id) { mutableStateOf("") }
    val reply = replies.state(conversation?.id)
    val sending = conversation?.id in replies.activeIds
    val liveReply = reply.text
    val activeTool = reply.tool
    val error = reply.error.orEmpty()
    var pendingFiles by rememberSaveable(conversation?.id) { mutableStateOf(emptyList<String>()) }
    val context = LocalContext.current
    val messageList = rememberLazyListState()
    val pickFiles = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { files ->
        pendingFiles = (pendingFiles + files.map { it.toString() }).distinct()
    }
    Column(Modifier.fillMaxSize().imePadding()) {
        LazyColumn(modifier = Modifier.weight(1f).fillMaxWidth(), state = messageList,
            contentPadding = PaddingValues(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item { Text(conversation?.title ?: "请先新建对话", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp) }
            items(messages, key = { it.id }) { message ->
                val fromUser = message.role == "user"
                Row(Modifier.fillMaxWidth(), horizontalArrangement = if (fromUser) Arrangement.End else Arrangement.Start) {
                    Surface(color = if (fromUser) MaterialTheme.colorScheme.tertiaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                        shape = MaterialTheme.shapes.medium) {
                        if (fromUser) Column(Modifier.widthIn(max = 320.dp).padding(13.dp)) {
                            if (message.content.isNotBlank()) {
                                val content = message.content
                                if ('$' in content || "\\(" in content || "\\[" in content) StudyMarkdownText(content)
                                else Text(content, fontSize = 14.sp, lineHeight = 21.sp)
                            }
                            message.attachments.forEach { SaveAttachment(it, repository) }
                        } else AssistantMessageBody(message, repository, revision)
                    }
                }
            }
            if (liveReply.isNotEmpty()) item(key = "live-reply") {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Start) {
                    Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = MaterialTheme.shapes.medium) {
                        StudyMarkdownText(liveReply, Modifier.widthIn(max = 440.dp).padding(13.dp))
                    }
                }
            }
            if (sending) item(key = "reply-status") {
                Text(
                    activeTool ?: if (liveReply.isNotBlank()) "正在生成回复…" else "思考中…",
                    color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp,
                    modifier = Modifier.padding(horizontal = 20.dp, vertical = 4.dp),
                )
            }
        }
        LaunchedEffect(messages.size, liveReply, activeTool, sending) {
            val itemCount = messageList.layoutInfo.totalItemsCount
            if (itemCount > 0) messageList.animateScrollToItem(itemCount - 1)
        }
        if (error.isNotBlank()) Text(error, color = MaterialTheme.colorScheme.error, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 20.dp, vertical = 4.dp))
        if (conversation != null) {
            if (replies.state(conversation.id).stoppedDraft != null) {
                TextButton(onClick = {
                    replies.takeStoppedDraft(conversation.id)?.let { (text, files) ->
                        input = listOf(text, input).filter { it.isNotBlank() }.joinToString("\n")
                        pendingFiles = (files + pendingFiles).distinct()
                    }
                }) { Text("修改后重发") }
            }
            pendingFiles.forEachIndexed { index, file ->
                val uri = android.net.Uri.parse(file)
                val name = remember(file) {
                    runCatching {
                        context.contentResolver.query(uri, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME), null, null, null)
                            ?.use { if (it.moveToFirst()) it.getString(0) else null }
                    }.getOrNull() ?: "附件 ${index + 1}"
                }
                Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(name, Modifier.weight(1f), fontSize = 13.sp)
                    IconButton(enabled = !sending, onClick = { pendingFiles = pendingFiles - file }) {
                        Icon(Icons.Outlined.DeleteOutline, "移除 $name")
                    }
                }
            }
            Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(enabled = !sending, onClick = { pickFiles.launch(arrayOf("*/*")) }) {
                    Icon(Icons.Outlined.AttachFile, "添加附件")
                }
                OutlinedTextField(input, { input = it }, modifier = Modifier.weight(1f),
                    placeholder = { Text("输入消息", fontSize = 13.sp) }, maxLines = 5)
                if (sending) {
                    IconButton(onClick = { replies.stop(conversation.id) }) {
                        Icon(Icons.Outlined.Stop, "停止生成")
                    }
                } else {
                    IconButton(enabled = input.isNotBlank() || pendingFiles.isNotEmpty(), onClick = {
                        replies.send(conversation.id, input.trim(), pendingFiles, context.applicationContext)
                        input = ""
                        pendingFiles = emptyList()
                    }) { Icon(Icons.AutoMirrored.Outlined.Send, "发送") }
                }
            }
        }
    }
}

@Composable
private fun NameDialog(title: String, initial: String, save: (String) -> Unit, dismiss: () -> Unit) {
    var value by remember(initial) { mutableStateOf(initial) }
    AlertDialog(onDismissRequest = dismiss, title = { Text(title) }, text = { OutlinedTextField(value, { value = it }, label = { Text("名称") }, singleLine = true) },
        confirmButton = { TextButton(onClick = { if (value.isNotBlank()) save(value.trim()) }) { Text("保存") } }, dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}

@Composable
private fun PartnerDialog(title: String, partner: Partner?,
                          save: (String, String?, String, String, String) -> Unit, dismiss: () -> Unit) {
    val context = LocalContext.current
    var name by remember(partner) { mutableStateOf(partner?.name.orEmpty()) }
    var avatar by remember(partner) { mutableStateOf(partner?.avatarUrl) }
    var personality by remember(partner) { mutableStateOf(partner?.personality.orEmpty()) }
    var tone by remember(partner) { mutableStateOf(partner?.tone.orEmpty()) }
    var style by remember(partner) { mutableStateOf(partner?.speakingStyle.orEmpty()) }
    var error by remember { mutableStateOf("") }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) runCatching {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            context.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
            val sample = generateSequence(1) { it * 2 }.takeWhile {
                maxOf(bounds.outWidth, bounds.outHeight) / it > 1024
            }.lastOrNull() ?: 1
            val decoded = context.contentResolver.openInputStream(uri)?.use {
                BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = sample })
            } ?: error("无法读取图片")
            val ratio = minOf(1f, 512f / maxOf(decoded.width, decoded.height))
            val resized = if (ratio < 1f) Bitmap.createScaledBitmap(decoded, (decoded.width * ratio).toInt(), (decoded.height * ratio).toInt(), true) else decoded
            val output = ByteArrayOutputStream()
            resized.compress(Bitmap.CompressFormat.JPEG, 82, output)
            avatar = "data:image/jpeg;base64," + Base64.encodeToString(output.toByteArray(), Base64.NO_WRAP)
            error = ""
        }.onFailure { error = it.message ?: "读取头像失败" }
    }
    AlertDialog(onDismissRequest = dismiss, title = { Text(title) }, text = {
        Column(Modifier.verticalScroll(rememberScrollState()), horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            InitialAvatar(name, avatar)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = { picker.launch(arrayOf("image/*")) }) { Text("选择头像") }
                if (avatar != null) TextButton(onClick = { avatar = null }) { Text("移除") }
            }
            OutlinedTextField(name, { name = it }, label = { Text("伙伴名称") }, singleLine = true,
                modifier = Modifier.fillMaxWidth())
            OutlinedTextField(personality, { personality = it }, label = { Text("人格") },
                modifier = Modifier.fillMaxWidth(), maxLines = 4)
            OutlinedTextField(tone, { tone = it }, label = { Text("语气") },
                modifier = Modifier.fillMaxWidth(), maxLines = 4)
            OutlinedTextField(style, { style = it }, label = { Text("说话方式") },
                modifier = Modifier.fillMaxWidth(), maxLines = 4)
            if (error.isNotBlank()) Text(error, color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
        }
    }, confirmButton = { TextButton(enabled = name.isNotBlank(), onClick = { save(name.trim(), avatar, personality, tone, style) }) { Text("保存") } },
        dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}

@Composable
private fun TopicDialog(title: String, topic: Topic?, available: Map<String, String>,
                        save: (String, List<String>) -> Unit, dismiss: () -> Unit) {
    var name by remember(topic) { mutableStateOf(topic?.name.orEmpty()) }
    val packs = remember(topic) { mutableStateListOf<String>().apply { addAll(topic?.packs.orEmpty()) } }
    AlertDialog(onDismissRequest = dismiss, title = { Text(title) }, text = {
        Column {
            OutlinedTextField(name, { name = it }, label = { Text("主题名称") }, singleLine = true)
            Text("工具包", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 13.sp, modifier = Modifier.padding(top = 14.dp, bottom = 4.dp))
            available.forEach { (pack, label) -> Row(Modifier.fillMaxWidth().clickable { if (pack in packs) packs.remove(pack) else packs.add(pack) }, verticalAlignment = Alignment.CenterVertically) {
                Checkbox(pack in packs, { checked -> if (checked) packs.add(pack) else packs.remove(pack) }); Text(label, fontSize = 14.sp)
            } }
        }
    }, confirmButton = { TextButton(onClick = { if (name.isNotBlank()) save(name.trim(), packs.toList()) }) { Text("保存") } }, dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}

@Composable
private fun SettingsDialog(dark: Boolean, onDark: (Boolean) -> Unit, palette: StudyPalette, onPalette: (StudyPalette) -> Unit,
                           openModel: () -> Unit, openSync: () -> Unit,
                           openAbout: () -> Unit, dismiss: () -> Unit) {
    AlertDialog(onDismissRequest = dismiss, title = { Text("设置") }, text = {
        Column {
            var colorsOpen by remember { mutableStateOf(false) }
            Text("外观", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold)
            Box {
                TextButton(onClick = { colorsOpen = true }) { Text("主题颜色 · ${palette.title}") }
                DropdownMenu(colorsOpen, { colorsOpen = false }) {
                    StudyPalette.entries.forEach { option ->
                        DropdownMenuItem(
                            text = { Text(option.title) },
                            leadingIcon = { Text("●", color = option.accent(dark)) },
                            trailingIcon = { if (option == palette) Text("✓") },
                            onClick = { onPalette(option); colorsOpen = false },
                        )
                    }
                }
            }
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) { Text("深色主题"); Switch(dark, onDark) }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Column(Modifier.fillMaxWidth().clickable(onClick = openModel).padding(vertical = 10.dp)) {
                Text("模型连接", fontSize = 14.sp)
                Text("服务地址、模型与密钥", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp, modifier = Modifier.padding(top = 3.dp))
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Column(Modifier.fillMaxWidth().clickable(onClick = openSync).padding(vertical = 10.dp)) {
                Text("yumeCore 生态", fontSize = 14.sp)
                Text("设备发现、配对、授权与同步", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp, modifier = Modifier.padding(top = 3.dp))
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            SettingEntry("关于 yumeStudy", "版本与应用信息", openAbout)
        }
    }, confirmButton = { TextButton(onClick = dismiss) { Text("完成") } })
}

@Composable
private fun AboutDialog(status: String, checking: Boolean, checkUpdate: () -> Unit, back: () -> Unit) {
    val context = LocalContext.current
    @Suppress("DEPRECATION")
    val version = remember(context) { context.packageManager.getPackageInfo(context.packageName, 0).versionName }
    AlertDialog(
        onDismissRequest = back,
        title = { Text("关于 yumeStudy") },
        text = { Column {
            Text("Android 版本 ${version.orEmpty()}")
            TextButton(enabled = !checking, onClick = checkUpdate) { Text("检查更新") }
            if (status.isNotEmpty()) Text(status)
        } },
        confirmButton = { TextButton(onClick = back) { Text("返回设置") } },
    )
}

@Composable
private fun ModelDialog(configuration: ModelConfiguration, save: (ModelConfiguration) -> Unit, dismiss: () -> Unit) {
    var baseUrl by remember(configuration) { mutableStateOf(configuration.baseUrl) }
    var model by remember(configuration) { mutableStateOf(configuration.model) }
    var apiKey by remember(configuration) { mutableStateOf(configuration.apiKey) }
    AlertDialog(
        onDismissRequest = dismiss,
        title = { Text("模型连接") },
        text = {
            Column {
                OutlinedTextField(baseUrl, { baseUrl = it }, label = { Text("兼容 OpenAI 的接口地址") }, singleLine = true)
                OutlinedTextField(model, { model = it }, label = { Text("模型名称") }, singleLine = true, modifier = Modifier.padding(top = 8.dp))
                OutlinedTextField(apiKey, { apiKey = it }, label = { Text("API Key") }, singleLine = true,
                    visualTransformation = PasswordVisualTransformation(), modifier = Modifier.padding(top = 8.dp))
            }
        },
        confirmButton = { TextButton(onClick = { save(ModelConfiguration(baseUrl, model, apiKey)) }) { Text("保存") } },
        dismissButton = { TextButton(onClick = dismiss) { Text("取消") } },
    )
}

@Composable
private fun SyncSettingsDialog(repository: StudyRepository, onSynced: () -> Unit, back: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val discovered by AndroidSyncRuntime.discovered.collectAsState()
    var peers by remember { mutableStateOf(repository.peers()) }
    var pairing by remember { mutableStateOf(repository.pairingEnabled()) }
    var host by rememberSaveable { mutableStateOf("") }
    var port by rememberSaveable { mutableStateOf(AndroidSyncRuntime.localPort.toString()) }
    var busy by remember { mutableStateOf(false) }
    var feedback by remember { mutableStateOf("") }

    fun run(action: suspend () -> String) {
        if (busy) return
        scope.launch {
            busy = true
            feedback = ""
            try { feedback = action() } catch (error: Exception) { feedback = error.message ?: "操作失败" }
            finally { busy = false }
        }
    }

    AlertDialog(
        onDismissRequest = back,
        title = { Text("yumeCore 生态") },
        text = {
            Column(Modifier.heightIn(max = 520.dp)) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                    Column(Modifier.weight(1f)) {
                        Text("允许其他设备配对")
                        Text("关闭后不会接受新的配对请求", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp)
                    }
                    Switch(pairing, enabled = !busy, onCheckedChange = { enabled ->
                        pairing = enabled
                        run { withContext(Dispatchers.IO) { AndroidSyncRuntime.setPairingEnabled(enabled) }; "配对设置已更新" }
                    })
                }
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                Text("发现的设备", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 12.dp))
                if (discovered.isEmpty()) Text("正在局域网中查找设备…", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(vertical = 8.dp))
                discovered.forEach { device ->
                    Row(Modifier.fillMaxWidth().padding(vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(device.productId, fontSize = 13.sp)
                            Text("${device.host}:${device.port}", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp)
                        }
                        TextButton(enabled = !busy && device.deviceId !in peers.map { it.deviceId }, onClick = {
                            run {
                                withContext(Dispatchers.IO) { AndroidSyncRuntime.pair(device) }
                                peers = repository.peers()
                                "设备已配对"
                            }
                        }) { Text(if (device.deviceId in peers.map { it.deviceId }) "已配对" else "配对") }
                    }
                }
                Text("手动输入设备地址", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(host, { host = it }, modifier = Modifier.weight(1f), label = { Text("地址") }, singleLine = true)
                    OutlinedTextField(port, { port = it.filter(Char::isDigit) }, modifier = Modifier.width(96.dp), label = { Text("端口") }, singleLine = true)
                }
                TextButton(enabled = !busy && host.isNotBlank() && port.toIntOrNull() in 1..65535, onClick = {
                    run {
                        withContext(Dispatchers.IO) { AndroidSyncRuntime.pairAddress(host.trim(), port.toInt()) }
                        peers = repository.peers()
                        "设备已配对"
                    }
                }) { Text("按地址配对") }
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                Text("已配对设备", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 8.dp))
                if (peers.isEmpty()) Text("还没有配对设备", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(vertical = 8.dp))
                peers.forEach { peer ->
                    Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(peer.name, fontSize = 13.sp)
                            Text(peer.productId, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp)
                        }
                        TextButton(enabled = !busy, onClick = {
                            run {
                                val result = withContext(Dispatchers.IO) { AndroidSyncRuntime.runLan(context, peer, "both") }
                                onSynced()
                                "同步完成 · 发送 ${result.pushed} · 接收 ${result.pulled} · 附件 ${result.assetsSent + result.assetsReceived}"
                            }
                        }) { Text("同步") }
                    }
                }
                if (feedback.isNotBlank()) Text(feedback, color = if (feedback.contains("失败") || feedback.contains("错误")) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
            }
        },
        confirmButton = { TextButton(onClick = back) { Text("返回设置") } },
    )
}

@Composable
private fun SettingEntry(title: String, subtitle: String, onClick: () -> Unit) {
    Column(Modifier.fillMaxWidth().clickable(onClick = onClick).padding(vertical = 10.dp)) { Text(title, fontSize = 14.sp); Text(subtitle, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 11.sp, modifier = Modifier.padding(top = 3.dp)) }
    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
}
