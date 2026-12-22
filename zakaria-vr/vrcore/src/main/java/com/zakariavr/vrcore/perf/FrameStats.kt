package com.zakariavr.vrcore.perf

/**
 * Frame-pacing statistics (pure Kotlin, unit tested): FPS, average/percentile
 * frame time and hitch detection. Renderers call [onFrame] every frame; the UI
 * polls [snapshot].
 */
class FrameStats(private val window: Int = 120) {

    data class Snapshot(
        val fps: Float,
        val avgMs: Float,
        val worstMs: Float,
        val p95Ms: Float,
        val hitches: Int,
        val frames: Long,
    )

    private val times = ArrayDeque<Float>(window)
    private var totalFrames = 0L
    private var hitchCount = 0
    private var lastNs = 0L

    /** Frame-time budget considered a hitch (default: below 30 fps). */
    var hitchThresholdMs = 33.3f

    fun onFrame(nowNs: Long) {
        totalFrames++
        if (lastNs != 0L) {
            val ms = (nowNs - lastNs) / 1e6f
            if (ms in 0f..2000f) {
                if (ms > hitchThresholdMs) hitchCount++
                times.addLast(ms)
                if (times.size > window) times.removeFirst()
            }
        }
        lastNs = nowNs
    }

    fun snapshot(): Snapshot {
        if (times.isEmpty()) return Snapshot(0f, 0f, 0f, 0f, hitchCount, totalFrames)
        val sorted = times.sorted()
        val sum = times.sum()
        return Snapshot(
            fps = 1000f / (sum / times.size),
            avgMs = sum / times.size,
            worstMs = sorted.last(),
            p95Ms = sorted[(sorted.size * 0.95).toInt().coerceAtMost(sorted.size - 1)],
            hitches = hitchCount,
            frames = totalFrames,
        )
    }

    fun reset() {
        times.clear()
        totalFrames = 0
        hitchCount = 0
        lastNs = 0
    }
}
