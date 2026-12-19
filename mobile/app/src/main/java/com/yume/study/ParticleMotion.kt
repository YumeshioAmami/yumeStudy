package com.yume.study

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

internal const val MOTION_MIME = "application/vnd.yumestudy.kinematics+json"

@Serializable
internal data class MotionState(val position: List<Double>, val velocity: List<Double>, val acceleration: List<Double>)

@Serializable
internal data class MotionSegment(
    @SerialName("start_s") val start: Double,
    @SerialName("end_s") val end: Double,
    val position: List<Double>,
    val velocity: List<Double>,
    val acceleration: List<Double>,
)

@Serializable
internal data class MotionTrack(val name: String, val segments: List<MotionSegment>)

@Serializable
internal data class MotionEvent(
    val kind: String,
    val names: List<String>,
    @SerialName("time_s") val time: Double,
    val position: List<Double>,
    @SerialName("end_s") val end: Double? = null,
)

@Serializable
internal data class MotionReading(val name: String, val state: MotionState?)

@Serializable
internal data class MotionQuery(@SerialName("time_s") val time: Double, val states: List<MotionReading>)

@Serializable
internal data class MotionArtifact(
    val title: String,
    @SerialName("duration_s") val duration: Double,
    @SerialName("ground_y") val ground: Double?,
    val tracks: List<MotionTrack>,
    val events: List<MotionEvent>,
    val queries: List<MotionQuery>,
)
