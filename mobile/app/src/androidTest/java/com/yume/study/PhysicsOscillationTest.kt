package com.yume.study

import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PhysicsOscillationTest {
    @Test
    fun usesTheDesktopParametersAndProducesTheSameReadings() = runBlocking {
        val spring = run("""{"scenario":{"model":"oscillator","mass_kg":1,"stiffness_n_m":4,"damping_kg_s":0.3,"initial_m":0.2,"drive_n":0.4,"drive_hz":0.25,"duration_s":2}}""")
        val pendulum = run("""{"scenario":{"model":"pendulum","length_m":1.5,"angle_deg":30}}""")
        val resonance = run("""{"scenario":{"model":"resonance","mass_kg":1,"stiffness_n_m":4,"damping_kg_s":0.3}}""")

        assertReadings(spring, 0.3183098861837907, -0.10629855896763303)
        assertReadings(pendulum, 2.4581730898052037, -0.42563350578275855)
        assertReadings(resonance, 0.31651432878522495, 1.6713740352130007)

        val springFrames = figure(spring).getValue("scene").jsonObject.getValue("frames").jsonArray
        assertEquals(81, springFrames.size)
        assertEquals(-0.1859258656851978, springFrames.last().jsonObject.getValue("displacement_m").jsonPrimitive.double, 1e-12)
        val pendulumScene = figure(pendulum).getValue("scene").jsonObject
        assertEquals("pendulum", pendulumScene.getValue("kind").jsonPrimitive.content)
        assertEquals(81, pendulumScene.getValue("frames").jsonArray.size)
        val resonanceFigure = figure(resonance)
        assertEquals(JsonNull, resonanceFigure.getValue("scene"))
        val points = resonanceFigure.getValue("plots").jsonArray.single().jsonObject
            .getValue("curves").jsonArray.single().jsonObject.getValue("points").jsonArray
        assertEquals(162, points.size)
        assertTrue(points.any { it.jsonArray[0].jsonPrimitive.double == 0.31651432878522495 })
    }

    @Test
    fun describesModelParametersWithoutCreatingAnAttachment() = runBlocking {
        val response = run("""{"describe_model":"pendulum"}""")
        assertNull(response["artifact"])
        val schema = response.getValue("summary").jsonObject.getValue("scenario_schema").jsonObject
        val required = schema.getValue("required").jsonArray.map { it.jsonPrimitive.content }
        assertEquals(listOf("model", "length_m"), required)
        val angle = schema.getValue("properties").jsonObject.getValue("angle_deg").jsonObject
        assertEquals(180.0, angle.getValue("exclusiveMaximum").jsonPrimitive.double, 0.0)
    }

    private suspend fun run(input: String) =
        PhysicsRuntime.execute(InstrumentationRegistry.getInstrumentation().targetContext, OSCILLATION_TOOL, input)

    private fun figure(result: JsonObject) = result.getValue("artifact").jsonObject.getValue("data").jsonObject

    private fun assertReadings(result: JsonObject, first: Double, second: Double) {
        val values = result.getValue("summary").jsonObject.getValue("readings").jsonArray.map {
            it.jsonObject.getValue("value").jsonPrimitive.double
        }
        assertEquals(2, values.size)
        assertEquals(first, values[0], 1e-12)
        assertEquals(second, values[1], 1e-12)
    }
}
