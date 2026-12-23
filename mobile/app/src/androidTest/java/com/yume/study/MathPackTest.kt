package com.yume.study

import androidx.test.platform.app.InstrumentationRegistry
import android.content.ContextWrapper
import android.os.SystemClock
import android.view.InputDevice
import android.view.MotionEvent
import android.webkit.WebView
import androidx.test.core.app.ActivityScenario
import fi.iki.elonen.NanoHTTPD
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.double
import kotlinx.serialization.json.float
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files
import java.util.UUID
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class MathPackTest {
    @Test
    fun postgraduateDensityShowsRegionAndSwitchableSurface() = runBlocking {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val data = PhysicsRuntime.execute(instrumentation.targetContext, "exam_math_distributions",
            """{"scenario":{"model":"continuous_density","density":"2","support":[{"variable":"x","lower":0,"upper":"y"},{"variable":"y","lower":0,"upper":1}],"event":[{"variable":"x","lower":0,"upper":1},{"variable":"y","lower":0,"upper":"1/4"}]}}""")
            .getValue("artifact").jsonObject.getValue("data")
        assertTrue(data.jsonObject.getValue("rows").toString().contains("""["事件概率","1/16"]"""))
        val payload = buildJsonObject {
            put("markdown", "![数学图解](/api/v1/files/density/content)")
            put("figures", buildJsonArray {
                add(buildJsonObject {
                    put("id", "density")
                    put("name", "联合密度")
                    put("mime_type", MATH_MIME)
                    put("data", data)
                })
            })
        }
        val ready = CountDownLatch(1)
        val results = LinkedBlockingQueue<String>()
        lateinit var view: WebView
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                view = createPhysicsWebView(activity, payload.toString(), false) { if (it > 100) ready.countDown() }
                activity.setContentView(view)
            }
            fun evaluate(script: String): String? {
                scenario.onActivity { view.evaluateJavascript(script) { results.add(it) } }
                return results.poll(5, TimeUnit.SECONDS)
            }
            try {
                assertTrue(ready.await(10, TimeUnit.SECONDS))
                assertEquals("true", evaluate("""document.querySelectorAll('.math-chart-region').length === 2 &&
                    [...document.querySelectorAll('select[aria-label="选择图表"] option')].some(o => o.textContent === 'x 的边缘密度')"""))
                evaluate("""[...document.querySelectorAll('button')].find(b => b.textContent === '3D').click()""")
                assertEquals("true", evaluate("""!!document.querySelector('.math-spatial-canvas polygon') &&
                    !document.querySelector('.math-spatial-canvas').closest('[hidden]')"""))
            } finally {
                scenario.onActivity {
                    (view.parent as? android.view.ViewGroup)?.removeView(view)
                    view.destroy()
                }
            }
        }
    }

    @Test
    fun postgraduatePackageRunsIndependently() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "exam-math-pack").toFile()
        val preferences = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferences, mode)
        }
        val offered = LinkedBlockingQueue<Set<String>>()
        val cases = mapOf(
            "极限" to Triple("exam_math_limits", """{"scenario":{"model":"limit","expression_text":"(x-sin(x))/x^3"}}""", "1/6"),
            "二次型" to Triple("exam_math_spectral", """{"scenario":{"model":"quadratic_form","coefficients":[[1,2],[2,1]]}}""", "(1, 1, 0)"),
            "估计" to Triple("exam_math_statistics", """{"scenario":{"model":"estimation","population":"uniform_0_theta","samples":[1,1,3]}}""", """["最大似然估计","3"]"""),
            "整数数列" to Triple("exam_math_limits", """{"scenario":{"model":"limit","expression_text":"cos(2*pi*n)","variable":"n","at":"oo"}}""", "极限 = 1"),
            "约束退化" to Triple("exam_math_differential", """{"scenario":{"model":"multivariable","mode":"stationary","expression_text":"x","constraint":"x^2+y^2"}}""", "退化约束候选点，f = 0"),
            "零系数幂级数" to Triple("exam_math_series", """{"scenario":{"model":"series","power_series":true,"expression_text":"2^n*(1+(-1)^n)"}}""", "收敛半径 = 1/2"),
            "基变换" to Triple("exam_math_linear_systems", """{"scenario":{"model":"basis_change","old_basis":[[1,0],[0,1]],"new_basis":[[1,1],[1,-1]],"coordinates":[3,1]}}""", """["新基下的坐标","[2, 1]"]"""),
            "正态检验" to Triple("exam_math_statistics", """{"scenario":{"model":"hypothesis","samples":[1,1,3,3],"null":1,"known_sigma":1}}""", "0.0455002639"),
            "闭三角形最值" to Triple("exam_math_differential", """{"scenario":{"model":"triangle_extrema","function":"x^3+y^3-(x+y)^2+3","vertices":[[0,0],[3,0],[0,3]]}}""", "最小值 = 17/27"),
            "估计量评价" to Triple("exam_math_statistics", """{"scenario":{"model":"uniform_order_estimator","trials":1}}""", "最小均方误差系数 = 3/2"),
            "曲率圆" to Triple("exam_math_differential", """{"scenario":{"model":"curvature","first":"t^2","second":"t","at":0}}""", "y**2 + (x - 1/2)**2 = 1/4"),
            "球面切平面" to Triple("exam_math_differential", """{"scenario":{"model":"multivariable","expression_text":"x^2+y^2+z^2","variables":["x","y","z"],"at":[1,0,0]}}""", "等值面的局部分支"),
            "切平面" to Triple("exam_math_differential", """{"scenario":{"model":"multivariable","expression_text":"x^2+y^2","at":[1,2]}}""", "z = 2*x + 4*y - 5"),
            "二维正态" to Triple("exam_math_distributions", """{"scenario":{"model":"bivariate_normal","rho":"1/2","given_y":2}}""", "N(1, 3/4)"),
            "双样本区间" to Triple("exam_math_statistics", """{"scenario":{"model":"two_sample_interval","mode":"variance_ratio","samples":[0,1,2],"second":[0,2,4],"confidence":"0.9"}}""", "[0.01315789474, 4.75]"),
        )
        val server = object : NanoHTTPD("127.0.0.1", 0) {
            override fun serve(session: IHTTPSession): Response {
                val body = mutableMapOf<String, String>()
                session.parseBody(body)
                val request = Json.parseToJsonElement(body.getValue("postData")).jsonObject
                val last = request.getValue("messages").jsonArray.last().jsonObject
                val message = if (last.text("role") == "tool") {
                    val output = Json.parseToJsonElement(last.text("content")).jsonObject
                    buildJsonObject { put("content", output["inline_markdown"]?.jsonPrimitive?.content.orEmpty()) }
                } else {
                    val names = request.getValue("tools").jsonArray.map {
                        it.jsonObject.getValue("function").jsonObject.text("name")
                    }.toSet()
                    offered.add(names)
                    val case = cases[last.text("content")]
                    buildJsonObject {
                        if (case == null || case.first !in names) put("content", "收到")
                        else put("tool_calls", buildJsonArray {
                            add(buildJsonObject {
                                put("id", "exam-math")
                                put("type", "function")
                                put("function", buildJsonObject {
                                    put("name", case.first)
                                    put("arguments", case.second)
                                })
                            })
                        })
                    }
                }
                return newFixedLengthResponse(Response.Status.OK, "application/json", """{"choices":[{"message":$message}]}""")
            }
        }
        try {
            server.start()
            StudyRepository(context).use { repository ->
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.listeningPort}/v1", "mock", ""))
                repository.savePartner(null, "考研")
                val partner = repository.partners().single()
                repository.saveTopic(partner.id, null, "数学一", setOf(EXAM_MATH_PACK))
                val topic = repository.partners().single().topics.single()
                val conversation = topic.selectedConversation!!.id
                assertTrue(repository.learningMaterials(topic.id).isEmpty())
                for ((question, case) in cases) {
                    repository.appendMessage(conversation, question)
                    val reply = repository.generateAssistant(conversation)
                    val names = offered.remove()
                    assertEquals(12, names.count { it.startsWith("exam_math_") })
                    assertFalse("math_function_plot" in names)
                    val attachment = reply.attachments.single()
                    assertEquals(MATH_MIME, attachment.mimeType)
                    assertTrue(checkNotNull(repository.figureSource(attachment)).contains(case.third))
                }
                repository.saveTopic(partner.id, topic.id, topic.name, setOf(EXAM_MATH_PACK, MATH_PACK))
                repository.appendMessage(conversation, "检查一起启用")
                repository.generateAssistant(conversation)
                val both = offered.remove()
                assertTrue("exam_math_limits" in both && "math_function_plot" in both)
                repository.saveTopic(partner.id, topic.id, topic.name, setOf(MATH_PACK))
                repository.appendMessage(conversation, "检查停用考研包")
                repository.generateAssistant(conversation)
                val highSchool = offered.remove()
                assertTrue("math_function_plot" in highSchool)
                assertFalse(highSchool.any { it.startsWith("exam_math_") })
            }
        } finally {
            server.stop()
            target.deleteSharedPreferences(preferences)
            directory.deleteRecursively()
        }
    }

    @Test
    fun allTwelveMathToolsRunLocally() = runBlocking {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val cases = listOf(
            Triple("math_sets", """{"scenario":{"model":"intervals","a":[-2,1],"b":[0,3],"a_closed":[true,false],"b_closed":[false,true],"proposition":"x","threshold":0.5}}""", "1/4"),
            Triple("math_equations", """{"relation":{"left":"(x^2-1)/(x-1)","right":"2","operator":">="}}""", "Interval.open(1, oo)"),
            Triple("math_function_plot", """{"x_min":-2,"x_max":4,"functions":[{"label":"f","expression":"1/(x-1)"},{"label":"g","expression":"1"}],"queries":[1,2]}""", "未定义"),
            Triple("math_trigonometry", """{"scenario":{"model":"triangle","kind":"ssa","a":1,"b":1.7320508075688772,"A":30}}""", "解的组数"),
            Triple("math_vectors_complex", """{"scenario":{"model":"complex","z":[3,4],"w":[1,-1],"operation":"multiply"}}""", "7 + I"),
            Triple("math_conics", """{"scenario":{"model":"conic","kind":"ellipse","a":5,"b":3,"line":[1,0,5]}}""", "相切"),
            Triple("math_spatial", """{"scenario":{"model":"spatial","mode":"point_plane","u":[1,1,3],"v":[1,2,2],"offset":3}}""", "垂足"),
            Triple("math_sequences", """{"scenario":{"model":"sequence","kind":"recurrence","first":2,"count":5,"recurrence":"2*a+1"}}""", "88"),
            Triple("math_derivative", """{"expression":"x^3-3*x","x_min":-1,"x_max":3,"tangent_at":0}""", "切线 y = -3*x"),
            Triple("math_probability", """{"scenario":{"model":"bayes","priors":[0.5,0.5],"likelihoods":[0.75,0.25]}}""", "3/4"),
            Triple("math_distributions", """{"scenario":{"model":"distribution","kind":"hypergeometric","population":5,"successes":2,"n":2,"trials":200,"seed":12}}""", "Var(X) = 9/25"),
            Triple("math_statistics", """{"scenario":{"model":"independence","table":[[20,10],[10,20]]}}""", "χ² = 20/3"),
        )
        for ((tool, parameters, expected) in cases) {
            val result = PhysicsRuntime.execute(context, tool, parameters)
            val artifact = result.getValue("artifact").jsonObject
            assertEquals(MATH_MIME, artifact.text("mime_type"))
            val data = artifact.getValue("data").jsonObject
            assertTrue("$tool should contain $expected", data.toString().contains(expected))
            when (tool) {
                "math_function_plot" -> {
                    val plot = data.getValue("plots").jsonArray.single().jsonObject
                    assertEquals(listOf(1.0), plot.getValue("vertical_lines").jsonArray.map { it.jsonPrimitive.double })
                    assertEquals(3, plot.getValue("curves").jsonArray.size)
                }
                "math_trigonometry" -> assertEquals(2, data.getValue("rows").jsonArray.size)
                "math_spatial" -> assertEquals(2.0, data.getValue("readings").jsonArray.single().jsonObject
                    .getValue("value").jsonPrimitive.double, 1e-12)
            }
        }
        val skew = PhysicsRuntime.execute(context, "math_spatial",
            """{"scenario":{"model":"spatial","mode":"line_line","u":[1,0,0],"v":[0,1,0],"origin":[0,0,0],"second_origin":[1,1,2]}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertEquals(listOf(90.0, 2.0), skew.getValue("readings").jsonArray
            .map { it.jsonObject.getValue("value").jsonPrimitive.double })
        assertEquals("位置关系：异面", skew.getValue("equations").jsonArray.single().jsonPrimitive.content)
        val circle = PhysicsRuntime.execute(context, "math_conics",
            """{"scenario":{"model":"conic","kind":"circle","a":3,"second_circle":{"center":[2,0],"radius":1}}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertTrue(circle.getValue("rows").toString().contains("""["两圆位置关系","内切",""]"""))
        val frustum = PhysicsRuntime.execute(context, "math_spatial",
            """{"scenario":{"model":"solid","kind":"pyramidal_frustum","sides":4,"width":4,"top_width":2,"height":3}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        val readings = frustum.getValue("readings").jsonArray.map { it.jsonObject.getValue("value").jsonPrimitive.double }
        assertEquals(20 + 12 * kotlin.math.sqrt(10.0), readings[0], 1e-12)
        assertEquals(28.0, readings[1], 1e-12)
        val stratified = PhysicsRuntime.execute(context, "math_statistics",
            """{"scenario":{"model":"stratified_summary","strata":[{"size":32,"mean":173.5,"variance":17},{"size":18,"mean":163.83,"variance":30.03}]}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertEquals(listOf(50.0, 170.0188, 43.23525056), stratified.getValue("readings").jsonArray
            .map { it.jsonObject.getValue("value").jsonPrimitive.double })
        val conditions = PhysicsRuntime.execute(context, "math_sets",
            """{"scenario":{"model":"conditions","p":{"left":"x","right":"2","operator":">"},"q":{"left":"x","right":"1","operator":">"}}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertTrue(conditions.getValue("rows").toString().contains("Interval.Lopen(1, 2)"))
        val bisection = PhysicsRuntime.execute(context, "math_equations",
            """{"bisection":{"expression":"x^2+x-1","x_min":0,"x_max":1}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        val bracket = bisection.getValue("readings").jsonArray.map { it.jsonObject.getValue("value").jsonPrimitive.double }
        assertTrue(bracket[1] <= 1e-6)
        assertEquals((kotlin.math.sqrt(5.0) - 1) / 2, bracket[0], bracket[1])
        val venn = PhysicsRuntime.execute(context, "math_sets",
            """{"scenario":{"model":"finite_sets","a":[1,2],"b":[2,3],"universe":[1,2,3,4]}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        val marks = venn.getValue("plots").jsonArray.single().jsonObject.getValue("markers").jsonArray
        assertEquals(4, marks.size)
        assertTrue(marks.all { it.jsonObject.getValue("label").jsonPrimitive.content.endsWith("：1") })
        val amGm = PhysicsRuntime.execute(context, "math_equations",
            """{"am_gm":{"mode":"fixed_product","value":9,"x_min":4}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertEquals(6.25, amGm.getValue("readings").jsonArray.single().jsonObject
            .getValue("value").jsonPrimitive.double, 1e-12)
        val cusp = PhysicsRuntime.execute(context, "math_derivative",
            """{"expression":"abs(x)","x_min":-2,"x_max":2,"tangent_at":0,"secant_steps":[-0.5,0.5]}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertEquals(listOf("差商左极限 = -1", "差商右极限 = 1", "切线斜率不存在。"),
            cusp.getValue("equations").jsonArray.takeLast(3).map { it.jsonPrimitive.content })
        val cubic = PhysicsRuntime.execute(context, "math_derivative",
            """{"cubic_family":{"a":1,"c":[0,-3]}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertTrue(cubic.getValue("rows").toString().contains("x₁ 极大，x₂ 极小"))
        val groups = PhysicsRuntime.execute(context, "math_probability",
            """{"scenario":{"model":"grouped_selection","sizes":[4,5],"count":3,"minimums":[1,1]}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertEquals("选择 3 人的方案数 = 70", groups.getValue("equations").jsonArray.single().jsonPrimitive.content)
        val projection = PhysicsRuntime.execute(context, "math_spatial",
            """{"scenario":{"model":"vector_projection","vector":[2,3,4],"direction":[1,1,0],"onto":"plane"}}""")
            .getValue("artifact").jsonObject.getValue("data").jsonObject
        assertEquals(listOf("投影", "-1/2", "1/2", "4"), projection.getValue("rows").jsonArray.last()
            .jsonArray.map { it.jsonPrimitive.content })
    }

    @Test
    fun plotsBothQuadraticsAndReopensResultsAfterDisablingThePack() = runBlocking {
        val target = InstrumentationRegistry.getInstrumentation().targetContext
        val directory = Files.createTempDirectory(target.cacheDir.toPath(), "math-pack").toFile()
        val preferences = UUID.randomUUID().toString()
        val context = object : ContextWrapper(target) {
            override fun getFilesDir() = directory
            override fun getSharedPreferences(name: String, mode: Int) = target.getSharedPreferences(preferences, mode)
        }
        val offered = LinkedBlockingQueue<Set<String>>()
        val server = object : NanoHTTPD("127.0.0.1", 0) {
            override fun serve(session: IHTTPSession): Response {
                val body = mutableMapOf<String, String>()
                session.parseBody(body)
                val request = Json.parseToJsonElement(body.getValue("postData")).jsonObject
                val messages = request.getValue("messages").jsonArray.map { it.jsonObject }
                val last = messages.last()
                val tool = "math_function_plot"
                val message = if (last.text("role") == "tool") {
                    val output = Json.parseToJsonElement(last.text("content")).jsonObject
                    buildJsonObject {
                        put("content", "先看图像。\n\n" + if ("inline_markdown" in output)
                            output.text("inline_markdown") + "\n\n再核对读数。" else output.text("error"))
                    }
                } else {
                    val names = request.getValue("tools").jsonArray.map {
                        it.jsonObject.getValue("function").jsonObject.text("name")
                    }.toSet()
                    offered.add(names)
                    val c = if ("改参" in last.text("content")) 0 else -3
                    Json.parseToJsonElement(
                        """{"role":"assistant","tool_calls":[{"id":"quadratic","type":"function","function":{"name":"$tool","arguments":"{\"a\":1,\"b\":-2,\"c\":$c,\"x_min\":-3,\"x_max\":5,\"queries\":[2]}"}}]}"""
                    ).jsonObject
                }
                return newFixedLengthResponse(Response.Status.OK, "application/json",
                    """{"choices":[{"message":$message}]}""")
            }
        }
        try {
            server.start()
            lateinit var conversationId: String
            StudyRepository(context).use { repository ->
                repository.saveModelConfiguration(ModelConfiguration("http://127.0.0.1:${server.listeningPort}/v1", "mock", ""))
                repository.savePartner(null, "Math")
                val partner = repository.partners().single()
                repository.saveTopic(partner.id, null, "函数", setOf(MATH_PACK))
                val topic = repository.partners().single().topics.single()
                conversationId = topic.selectedConversation!!.id
                repository.saveLearningMaterial(topic.id, null, "configuration", "数学读数与适用条件", buildJsonObject {
                    put("guidance", "明确绘图区间和定义域。")
                })
                val materials = repository.learningMaterials(topic.id)
                for ((prompt, values) in listOf("画二次函数" to listOf(-4.0, -1.0, 3.0, -3.0),
                    "改参后重新画" to listOf(-1.0, 0.0, 2.0, 0.0))) {
                    repository.appendMessage(conversationId, prompt)
                    val reply = repository.generateAssistant(conversationId)
                    val definitions = offered.remove()
                    assertTrue("math_function_plot" in definitions)
                    assertEquals(12, definitions.count { it.startsWith("math_") })
                    assertFalse(OSCILLATION_TOOL in definitions)
                    val attachment = reply.attachments.single()
                    assertEquals(MATH_MIME, attachment.mimeType)
                    assertTrue("![数学图解](/api/v1/files/${attachment.id}/content)" in reply.content)
                    val data = Json.parseToJsonElement(checkNotNull(repository.figureSource(attachment))).jsonObject
                    assertEquals(values, data.getValue("readings").jsonArray.map { it.jsonObject.getValue("value").jsonPrimitive.double })
                    assertEquals(4, data.getValue("plots").jsonArray.single().jsonObject.getValue("markers").jsonArray.size)
                }
                repository.saveTopic(partner.id, topic.id, topic.name, emptySet())
                repository.appendMessage(conversationId, "停用后再画")
                assertTrue(repository.generateAssistant(conversationId).attachments.isEmpty())
                assertFalse("math_function_plot" in offered.remove())
                repository.saveTopic(partner.id, topic.id, topic.name, setOf(MATH_PACK))
                assertEquals(materials.toSet(), repository.learningMaterials(topic.id).toSet())
            }
            StudyRepository(context).use { reopened ->
                val results = reopened.messages(conversationId).flatMap { it.attachments }
                assertEquals(2, results.size)
                assertTrue(results.all { reopened.figureSource(it)?.contains("查询点") == true })
                val message = reopened.messages(conversationId).single { results.first() in it.attachments }
                val attachment = results.first()
                val payload = buildJsonObject {
                    put("markdown", message.content)
                    put("figures", buildJsonArray {
                        add(buildJsonObject {
                            put("id", attachment.id)
                            put("name", attachment.name)
                            put("mime_type", attachment.mimeType)
                            put("data", Json.parseToJsonElement(checkNotNull(reopened.figureSource(attachment))))
                        })
                    })
                }
                verifyInlineChart(payload)
            }
        } finally {
            server.stop()
            target.deleteSharedPreferences(preferences)
            directory.deleteRecursively()
        }
    }

    @Test
    fun spatialFigureSwitchesAndRotatesWithTouch() = runBlocking {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val data = PhysicsRuntime.execute(instrumentation.targetContext, "math_spatial",
            """{"scenario":{"model":"vector_projection","vector":[2,3,4],"direction":[1,1,0],"onto":"plane"}}""")
            .getValue("artifact").jsonObject.getValue("data")
        val payload = buildJsonObject {
            put("markdown", "![数学图解](/api/v1/files/projection/content)")
            put("figures", buildJsonArray {
                add(buildJsonObject {
                    put("id", "projection")
                    put("name", "空间投影")
                    put("mime_type", MATH_MIME)
                    put("data", data)
                })
            })
        }
        val ready = CountDownLatch(1)
        val result = LinkedBlockingQueue<String>()
        lateinit var view: WebView
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                view = createPhysicsWebView(activity, payload.toString(), false) { if (it > 100) ready.countDown() }
                activity.setContentView(view)
            }
            fun evaluate(script: String): String {
                scenario.onActivity { view.evaluateJavascript(script) { result.add(it) } }
                return checkNotNull(result.poll(5, TimeUnit.SECONDS))
            }
            fun click(label: String) {
                evaluate("""Array.from(document.querySelectorAll('.physics-card button'))
                    .find(button => button.textContent === '$label').click()""")
            }
            fun shape() = evaluate("document.querySelector('.math-spatial-canvas polyline').getAttribute('points')")
            try {
                assertTrue("Spatial figure did not render", ready.await(10, TimeUnit.SECONDS))
                assertEquals("true", evaluate("!!document.querySelector('.physics-chart')"))
                click("3D")
                assertEquals("true", evaluate("!document.querySelector('.math-spatial-canvas').closest('[hidden]')"))
                val original = shape()
                val (x, y) = Json.parseToJsonElement(evaluate("""(() => {
                    const canvas = document.querySelector('.math-spatial-canvas')
                    const { left, top, width, height } = canvas.getBoundingClientRect()
                    return [(left + width / 2) / innerWidth, (top + height / 2) / innerWidth]
                })()""")).jsonArray.map { it.jsonPrimitive.float }
                val start = SystemClock.uptimeMillis()
                for ((action, dx, dy) in listOf(
                    Triple(MotionEvent.ACTION_DOWN, 0f, 0f),
                    Triple(MotionEvent.ACTION_MOVE, .1f, .05f),
                    Triple(MotionEvent.ACTION_MOVE, .2f, .1f),
                    Triple(MotionEvent.ACTION_UP, .2f, .1f),
                )) {
                    scenario.onActivity {
                        val event = MotionEvent.obtain(start, SystemClock.uptimeMillis(), action,
                            view.width * (x + dx), view.width * (y + dy), 0)
                        event.source = InputDevice.SOURCE_TOUCHSCREEN
                        view.dispatchTouchEvent(event)
                        event.recycle()
                    }
                    delay(35)
                }
                assertNotEquals(original, shape())
                click("俯视")
                val top = shape()
                assertNotEquals(original, top)
                click("2D")
                assertEquals("true", evaluate("!!document.querySelector('.physics-chart')"))
                click("3D")
                assertEquals(top, shape())
                click("复位")
                assertEquals(original, shape())
            } finally {
                scenario.onActivity {
                    (view.parent as? android.view.ViewGroup)?.removeView(view)
                    view.destroy()
                }
            }
        }
    }

    private fun JsonObject.text(key: String) = getValue(key).jsonPrimitive.content

    private fun verifyInlineChart(payload: JsonObject) {
        val ready = CountDownLatch(1)
        val result = LinkedBlockingQueue<String>()
        lateinit var view: WebView
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                view = createPhysicsWebView(activity, payload.toString(), false) { if (it > 56) ready.countDown() }
                activity.setContentView(view)
            }
            try {
                assertTrue("Saved math diagram did not render", ready.await(10, TimeUnit.SECONDS))
                val check = """Array.from(document.querySelectorAll('.math-markers li'))
                    .map(item => item.textContent).includes('查询点（2, -3）') &&
                    !!document.querySelector('.physics-chart polyline') &&
                    document.querySelector('.physics-card').nextElementSibling.textContent === '再核对读数。'"""
                scenario.onActivity { view.evaluateJavascript(check) { result.add(it) } }
                assertEquals("true", result.poll(5, TimeUnit.SECONDS))
            } finally {
                scenario.onActivity {
                    (view.parent as? android.view.ViewGroup)?.removeView(view)
                    view.destroy()
                }
            }
        }
    }
}
