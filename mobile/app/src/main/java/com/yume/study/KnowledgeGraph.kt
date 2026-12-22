package com.yume.study

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.Remove
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin
import java.util.UUID

internal data class KnowledgeItem(val id: String, val content: String, val mastery: Float)
internal data class KnowledgeNode(
    val id: String,
    val title: String,
    val parentId: String?,
    val difficulty: Int?,
    val items: List<KnowledgeItem>,
) {
    val mastery = if (items.isEmpty()) 0f else items.map { it.mastery }.average().toFloat()
}

private data class Branch(val node: KnowledgeNode, val position: Offset, val parent: Offset, val hasChildren: Boolean)

private fun placeBranches(nodes: List<KnowledgeNode>): List<Branch> {
    val ids = nodes.mapTo(mutableSetOf()) { it.id }
    val children = nodes.groupBy { it.parentId?.takeIf(ids::contains) }
    val weights = mutableMapOf<String, Int>()
    fun weight(node: KnowledgeNode): Int = children[node.id].orEmpty().sumOf(::weight)
        .coerceAtLeast(1).also { weights[node.id] = it }

    val roots = children[null].orEmpty()
    val spacing = maxOf(136f, roots.sumOf(::weight) * 20f)
    val result = mutableListOf<Branch>()
    fun place(siblings: List<KnowledgeNode>, parent: Offset, start: Double, span: Double, depth: Int) {
        val total = siblings.sumOf { weights.getValue(it.id) }
        var angle = start
        for (node in siblings) {
            val sector = span * weights.getValue(node.id) / total
            val middle = angle + sector / 2
            val distance = spacing * depth
            val position = Offset(distance * cos(middle).toFloat(), distance * sin(middle).toFloat())
            val descendants = children[node.id].orEmpty()
            result.add(Branch(node, position, parent, descendants.isNotEmpty()))
            place(descendants, position, angle, sector, depth + 1)
            angle += sector
        }
    }
    place(roots, Offset.Zero, -PI / 2, 2 * PI, 1)
    return result
}

private const val TopicRadius = 48f
private const val MaxGraphScale = 3f
private const val GraphZoomStep = 1.35f

private fun Branch.radius() = 25f + 4f * (node.difficulty ?: 3)

private fun Branch.halfSize(radius: Float) = if (hasChildren) Offset(radius * 1.5f, radius * .72f)
    else Offset(radius, radius)

private fun graphBounds(branches: List<Branch>, initial: Rect): Rect {
    var left = initial.left
    var top = initial.top
    var right = initial.right
    var bottom = initial.bottom
    for (branch in branches) {
        val halfSize = branch.halfSize(branch.radius())
        left = minOf(left, branch.position.x - halfSize.x)
        top = minOf(top, branch.position.y - halfSize.y)
        right = maxOf(right, branch.position.x + halfSize.x)
        bottom = maxOf(bottom, branch.position.y + halfSize.y)
    }
    return Rect(left, top, right, bottom)
}

@Composable
internal fun KnowledgeGraph(
    topic: Topic,
    nodes: List<KnowledgeNode>,
    edges: List<KnowledgeEdge>,
    selectedRoute: LearningRoute?,
    notes: List<StudyNote>,
    modifier: Modifier = Modifier,
    onSaveNode: (KnowledgeNode?, String, String?, Int?, List<KnowledgeItem>) -> Unit,
    onDeleteNode: (KnowledgeNode) -> Unit,
) {
    val branches = remember(nodes) { placeBranches(nodes) }
    val branchPositions = remember(branches) { branches.associate { it.node.id to it.position } }
    val bounds = remember(branches) { graphBounds(branches, Rect(Offset.Zero, TopicRadius)) }
    val branchChildren = remember(branches) { branches.groupBy { it.node.parentId } }
    val labelOrder = remember(branches) { branches.sortedBy { it.position.getDistanceSquared() } }
    var selected by remember(topic.id) { mutableStateOf<KnowledgeNode?>(null) }
    var editing by remember { mutableStateOf<KnowledgeNode?>(null) }
    var creating by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf<KnowledgeNode?>(null) }
    val colors = MaterialTheme.colorScheme
    val measurer = rememberTextMeasurer()
    val density = androidx.compose.ui.platform.LocalDensity.current.density

    BoxWithConstraints(modifier.fillMaxSize()) {
        val viewport = Size(constraints.maxWidth.toFloat(), constraints.maxHeight.toFloat())
        val center = Offset(viewport.width / 2f, viewport.height / 2f)
        val padding = 48.dp.value * density
        fun scaleToFit(area: Rect) = minOf(
            maxOf(viewport.width - 2 * padding, viewport.width * .5f, 1f) / area.width,
            maxOf(viewport.height - 2 * padding, viewport.height * .5f, 1f) / area.height,
        ) / density
        val fitScale = scaleToFit(bounds).coerceAtMost(1f)
        var scale by remember(topic.id, bounds, viewport, density) { mutableFloatStateOf(fitScale) }
        var pan by remember(topic.id, bounds, viewport, density) { mutableStateOf(Offset.Zero) }

        fun fitGraph() {
            scale = fitScale
            pan = Offset.Zero
        }

        fun position(point: Offset) = center + pan + (point - bounds.center) * (scale * density)
        fun transform(zoom: Float, anchor: Offset = center, drag: Offset = Offset.Zero) {
            val next = (scale * zoom).coerceIn(fitScale, MaxGraphScale)
            pan += drag + (anchor - center - pan) * (1f - next / scale)
            scale = next
        }
        fun nodeFill(node: KnowledgeNode) = lerp(colors.surface, colors.primary, .12f + node.mastery * .48f)
        fun nodeRadius(branch: Branch) = maxOf(branch.radius() * scale, if (branch.hasChildren) 3.5f else 2f) * density

        val overview = scale <= fitScale
        fun branchAt(point: Offset): Branch? {
            return branches.asSequence().filter { branch ->
                val delta = point - position(branch.position)
                val radius = maxOf(nodeRadius(branch), 12f * density)
                val halfSize = branch.halfSize(radius)
                if (branch.hasChildren) kotlin.math.abs(delta.x) <= halfSize.x &&
                    kotlin.math.abs(delta.y) <= halfSize.y
                else delta.getDistanceSquared() <= radius * radius
            }.minByOrNull { (point - position(it.position)).getDistanceSquared() }
        }
        fun focus(point: Offset, next: Float) {
            scale = next
            pan = (bounds.center - point) * (next * density)
        }
        fun focusBranch(branch: Branch) {
            if (!branch.hasChildren) {
                focus(branch.position, maxOf(.8f, scale * GraphZoomStep).coerceAtMost(MaxGraphScale))
                return
            }
            val subtree = mutableListOf(branch)
            var index = 0
            while (index < subtree.size) {
                subtree.addAll(branchChildren[subtree[index++].node.id].orEmpty())
            }
            val area = graphBounds(subtree, Rect(branch.position, branch.position))
            focus(area.center, scaleToFit(area).coerceIn(fitScale, MaxGraphScale))
        }
        Canvas(
            Modifier.fillMaxSize().clipToBounds()
                .semantics { contentDescription = "知识图谱，${nodes.size} 个节点" }
                .pointerInput(topic.id, bounds, viewport, density) {
                    detectTransformGestures { centroid, drag, zoom, _ -> transform(zoom, centroid, drag) }
                }
                .pointerInput(topic.id, branches, bounds, viewport, density) {
                    detectTapGestures(
                        onTap = { selected = branchAt(it)?.node },
                        onDoubleTap = { point ->
                            val branch = branchAt(point)
                            if (branch != null) {
                                focusBranch(branch)
                            } else {
                                transform(GraphZoomStep, point)
                            }
                        },
                    )
                }
        ) {
            val origin = position(Offset.Zero)
            val factor = scale * density
            branches.forEach { branch ->
                val from = position(branch.parent)
                val to = position(branch.position)
                val edge = Path().apply {
                    moveTo(from.x, from.y)
                    quadraticTo((from.x + to.x) / 2, from.y, to.x, to.y)
                }
                drawPath(edge, colors.outlineVariant, style = Stroke((if (overview) .85.dp else 1.5.dp).toPx()))
            }
            edges.forEach { edge ->
                val source = branchPositions[edge.sourceId] ?: return@forEach
                val target = branchPositions[edge.targetId] ?: return@forEach
                drawLine(
                    colors.outline.copy(alpha = if (overview) .4f else 1f),
                    position(source),
                    position(target),
                    strokeWidth = 1.dp.toPx(),
                    pathEffect = PathEffect.dashPathEffect(floatArrayOf(6.dp.toPx(), 4.dp.toPx())),
                )
            }
            selectedRoute?.nodeIds?.zipWithNext()?.forEach { (leftId, rightId) ->
                val left = branchPositions[leftId] ?: return@forEach
                val right = branchPositions[rightId] ?: return@forEach
                drawLine(
                    androidx.compose.ui.graphics.Color(android.graphics.Color.parseColor(selectedRoute.color)),
                    position(left), position(right),
                    strokeWidth = 3.dp.toPx(),
                )
            }

            val title = measurer.measure(
                topic.name, style = TextStyle(color = colors.onPrimary, fontSize = 11.sp),
                maxLines = 3, overflow = TextOverflow.Ellipsis,
                constraints = Constraints(maxWidth = (110 * density).roundToInt().coerceAtLeast(1)),
            )
            val titleSize = Size(title.size.width + 20 * density, title.size.height + 12 * density)
            val titleBounds = Rect(origin - Offset(titleSize.width / 2, titleSize.height / 2), titleSize)
            val labels = mutableMapOf<String, Pair<Rect, TextLayoutResult>>()
            if (!overview) {
                val gap = 3 * density
                val occupied = mutableListOf(titleBounds.inflate(gap))
                val shapes = branches.associate { branch ->
                    val at = position(branch.position)
                    val half = branch.halfSize(nodeRadius(branch))
                    branch.node.id to Rect(at - half, at + half)
                }
                for (branch in labelOrder) {
                    val at = position(branch.position)
                    if (at.x < 0 || at.x > size.width || at.y < 0 || at.y > size.height) continue
                    val half = branch.halfSize(nodeRadius(branch))
                    val layout = measurer.measure(
                        branch.node.title, style = TextStyle(color = colors.onSurface, fontSize = 11.sp),
                        maxLines = 3, overflow = TextOverflow.Ellipsis,
                        constraints = Constraints(maxWidth = (94 * density).roundToInt().coerceAtLeast(1)),
                    )
                    val width = maxOf(layout.size.width + 16 * density, minOf(half.x * 2, 64 * density))
                    val height = layout.size.height + 10 * density
                    val box = Rect(at - Offset(width / 2, height / 2), Size(width, height))
                    val padded = box.inflate(gap)
                    if (padded.left < 0 || padded.top < 0 || padded.right > size.width || padded.bottom > size.height ||
                        occupied.any { it.overlaps(padded) } ||
                        shapes.any { (id, shape) -> id != branch.node.id && shape.overlaps(padded) }) continue
                    labels[branch.node.id] = box to layout
                    occupied.add(padded)
                }
            }
            for (branch in branches) {
                val at = position(branch.position)
                val radius = nodeRadius(branch)
                val half = branch.halfSize(radius)
                if (at.x + half.x < 0 || at.x - half.x > size.width ||
                    at.y + half.y < 0 || at.y - half.y > size.height) continue
                val fill = nodeFill(branch.node)
                val label = labels[branch.node.id]
                if (label != null) {
                    val (box, layout) = label
                    drawRoundRect(fill, box.topLeft, box.size, CornerRadius(8 * density))
                    drawText(layout, topLeft = at - Offset(layout.size.width / 2f, layout.size.height / 2f))
                } else if (branch.hasChildren) {
                    drawRoundRect(fill, at - half, Size(2 * half.x, 2 * half.y), CornerRadius(minOf(14 * factor, half.y)))
                } else {
                    drawCircle(fill, radius, at)
                }
            }
            drawRoundRect(colors.primary, titleBounds.topLeft, titleSize, CornerRadius(8 * density))
            drawText(title, topLeft = origin - Offset(title.size.width / 2f, title.size.height / 2f))


        }
        if (nodes.isEmpty()) {
            Text("当前主题还没有知识节点", color = colors.onSurfaceVariant,
                modifier = Modifier.align(Alignment.TopCenter).padding(20.dp))
        }
        Surface(
            modifier = Modifier.align(Alignment.BottomEnd).padding(12.dp),
            shape = MaterialTheme.shapes.medium,
            color = colors.surface,
            tonalElevation = 3.dp,
            shadowElevation = 2.dp,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = { fitGraph() }) { Text("适应画布") }
                IconButton(enabled = scale > fitScale, onClick = { transform(1f / GraphZoomStep) }) {
                    Icon(Icons.Outlined.Remove, "缩小图谱")
                }
                IconButton(enabled = scale < MaxGraphScale, onClick = { transform(GraphZoomStep) }) {
                    Icon(Icons.Outlined.Add, "放大图谱")
                }
            }
        }
        IconButton(onClick = { creating = true }, modifier = Modifier.align(Alignment.TopEnd).padding(6.dp)) {
            Icon(Icons.Outlined.Add, "新建知识节点", tint = colors.primary)
        }
        selected?.let { node ->
            val branch = branches.firstOrNull { it.node.id == node.id }
            val linkedNotes = notes.filter { it.nodeId == node.id }
            AlertDialog(
                onDismissRequest = { selected = null },
                title = { Text(node.title) },
                text = {
                    androidx.compose.foundation.lazy.LazyColumn {
                        item { Text("难度：${node.difficulty ?: "未设置"}") }
                        if (branch != null) item {
                            TextButton(onClick = { focusBranch(branch); selected = null }) {
                                Text("聚焦此分支")
                            }
                        }
                        items(node.items.size) { index ->
                            val item = node.items[index]
                            Text("${item.content}  ${(item.mastery * 100).roundToInt()}%",
                                modifier = Modifier.padding(vertical = 6.dp))
                        }
                        if (linkedNotes.isNotEmpty()) item { Text("关联笔记", style = MaterialTheme.typography.titleSmall) }
                        items(linkedNotes.size) { index ->
                            val note = linkedNotes[index]
                            var expanded by remember(note.id) { mutableStateOf(false) }
                            TextButton(onClick = { expanded = !expanded }) { Text(note.title) }
                            if (expanded) Text(note.body)
                        }
                    }
                },
                confirmButton = {
                    Row {
                        TextButton(onClick = { selected = null; deleting = node }) { Text("删除") }
                        TextButton(onClick = { selected = null; editing = node }) { Text("编辑") }
                        TextButton(onClick = { selected = null }) { Text("完成") }
                    }
                },
            )
        }
    }
    if (creating || editing != null) {
        GraphNodeEditor(nodes, editing, onSaveNode, { creating = false; editing = null }) {
            creating = false
            editing = null
        }
    }
    deleting?.let { node ->
        AlertDialog(onDismissRequest = { deleting = null }, title = { Text("删除「${node.title}」？") },
            text = { Text("子节点、笔记和学习路线会保留，并调整其节点归属。") },
            confirmButton = { TextButton(onClick = { onDeleteNode(node); deleting = null }) { Text("删除") } },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("取消") } })
    }
}

@Composable
private fun GraphNodeEditor(
    nodes: List<KnowledgeNode>,
    existing: KnowledgeNode?,
    saveNode: (KnowledgeNode?, String, String?, Int?, List<KnowledgeItem>) -> Unit,
    dismiss: () -> Unit,
    onSaved: () -> Unit,
) {
    var title by remember(existing) { mutableStateOf(existing?.title.orEmpty()) }
    var parentId by remember(existing) { mutableStateOf(existing?.parentId) }
    var difficulty by remember(existing) { mutableStateOf(existing?.difficulty?.toString().orEmpty()) }
    var itemText by remember(existing) { mutableStateOf(existing?.items?.joinToString("\n") { it.content }.orEmpty()) }
    var parentMenu by remember { mutableStateOf(false) }
    var difficultyMenu by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    val parents = nodes.filter { it.id != existing?.id }
    AlertDialog(onDismissRequest = dismiss, title = { Text(if (existing == null) "新建知识节点" else "编辑知识节点") }, text = {
        Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState())) {
            OutlinedTextField(title, { title = it }, label = { Text("节点名称") }, singleLine = true)
            Box(Modifier.fillMaxWidth()) {
                TextButton(onClick = { parentMenu = true }) { Text("父节点：${parents.firstOrNull { it.id == parentId }?.title ?: "主题中心"}") }
                DropdownMenu(parentMenu, { parentMenu = false }) {
                    DropdownMenuItem(text = { Text("主题中心") }, onClick = { parentId = null; parentMenu = false })
                    parents.forEach { parent -> DropdownMenuItem(text = { Text(parent.title) }, onClick = { parentId = parent.id; parentMenu = false }) }
                }
            }
            Box(Modifier.fillMaxWidth()) {
                TextButton(onClick = { difficultyMenu = true }) { Text("难度：${difficulty.ifBlank { "未设置" }}") }
                DropdownMenu(difficultyMenu, { difficultyMenu = false }) {
                    DropdownMenuItem(text = { Text("未设置") }, onClick = { difficulty = ""; difficultyMenu = false })
                    (1..5).forEach { value -> DropdownMenuItem(text = { Text(value.toString()) }, onClick = { difficulty = value.toString(); difficultyMenu = false }) }
                }
            }
            OutlinedTextField(itemText, { itemText = it }, label = { Text("知识细项，每行一项") }, minLines = 3,
                modifier = Modifier.fillMaxWidth())
            if (error.isNotBlank()) Text(error, color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
        }
    }, confirmButton = { TextButton(enabled = title.isNotBlank(), onClick = {
        val contents = itemText.lineSequence().map(String::trim).filter(String::isNotEmpty).toList()
        if (contents.distinct().size != contents.size) {
            error = "知识细项不能重复"
            return@TextButton
        }
        val difficultyValue = difficulty.toIntOrNull()
        if (difficultyValue != null && difficultyValue !in 1..5) {
            error = "难度范围为 1–5"
            return@TextButton
        }
        val previous = existing?.items.orEmpty().associateBy { it.content }
        val items = contents.map { content -> previous[content] ?: KnowledgeItem(UUID.randomUUID().toString(), content, 0f) }
        try {
            saveNode(existing, title.trim(), parentId, difficultyValue, items)
            onSaved()
        } catch (failure: Exception) {
            error = failure.message ?: "保存节点失败"
        }
    }) { Text("保存") } }, dismissButton = { TextButton(onClick = dismiss) { Text("取消") } })
}
