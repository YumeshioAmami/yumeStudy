package com.yume.study

import android.webkit.WebView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class PhysicsFigureTest {
    @Test
    fun rendersMarkdownAndPlaysTheInlineSpringFigureOffline() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val ready = CountDownLatch(1)
        lateinit var view: WebView
        val scenario = ActivityScenario.launch(MainActivity::class.java)
        scenario.onActivity { activity ->
            view = createPhysicsWebView(activity, """
                {
                  "markdown":"## 每 0.5 s 的读数\n\n| t/s | x/m | | --- | --- | | 0.5 | 18.75 |\n\n位移为 ${'$'}x=vt$。\n\n![弹簧](/api/v1/files/spring/content)\n\n**继续讲解**",
                  "figures":[{"id":"spring","name":"弹簧振子.json","mime_type":"application/vnd.yumestudy.physics+json","data":{
                  "title":"弹簧振子", "readings":[{"label":"周期","value":2,"unit":"s"}],
                  "plots":[{"x":"时间 / s","y":"位移 / m","curves":[{"label":"位移","points":[[0,0],[1,0.2]]}]}],
                  "equations":["x = A cos(ωt)"], "note":"", "columns":[], "rows":[],
                  "scene":{"kind":"spring","duration_s":1,"frames":[
                    {"time_s":0,"displacement_m":0},{"time_s":1,"displacement_m":0.2}
                  ]}}}]
                }
            """.trimIndent(), false) { if (it > 56) ready.countDown() }
            activity.setContentView(view)
        }
        fun runScript(source: String): String? {
            val result = LinkedBlockingQueue<String>()
            instrumentation.runOnMainSync { view.evaluateJavascript(source) { result.add(it) } }
            return result.poll(5, TimeUnit.SECONDS)
        }
        try {
            val rendered = ready.await(10, TimeUnit.SECONDS)
            assertTrue(
                "Bundled scene did not report a height: " +
                    if (rendered) "ready" else runScript("[document.readyState, document.title, document.body.innerText, typeof React]"),
                rendered,
            )
            assertTrue(runScript("!!document.querySelector('.scene-spring')") == "true")
            assertTrue(runScript("document.querySelector('tbody tr td:last-child')?.textContent === '18.75'") == "true")
            assertTrue(runScript("!!document.querySelector('.katex')") == "true")
            assertTrue(runScript("Array.from(document.styleSheets).some(s => Array.from(s.cssRules).some(r => r.cssText.includes('KaTeX_Main')))") == "true")
            assertTrue(runScript("document.querySelector('.physics-card').nextElementSibling?.textContent === '继续讲解'") == "true")
            runScript("document.querySelector('.scene-controls button').click()")
            val deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5)
            var finished = false
            while (!finished && System.nanoTime() < deadline) {
                finished = runScript("document.querySelector('.scene-controls output').textContent === '1 s'") == "true"
            }
            assertTrue("Spring scene did not advance to the final frame", finished)
            runScript("document.querySelector('.physics-view-switch button:last-child').click()")
            assertTrue(runScript("!!document.querySelector('.physics-chart polyline')") == "true")
            runScript("document.querySelector('summary').click()")
            assertTrue(runScript("!!document.querySelector('details[open] .physics-equation')") == "true")
        } finally {
            scenario.onActivity {
                (view.parent as? android.view.ViewGroup)?.removeView(view)
                view.destroy()
            }
            scenario.close()
        }
    }
}
