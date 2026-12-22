package com.zakariavr.vrcore.input

/**
 * Gaze dwell-click state machine (pure Kotlin, unit tested).
 *
 * Look at a target for [dwellMs] and a click fires; moving off target (or a
 * target change) resets the progress. [onHover] is driven by a clock in
 * milliseconds.
 */
class GazeDwell(
    val dwellMs: Long = 900,
    val resetGraceMs: Long = 120,
) {

    interface Listener {
        /** dwellMs elapsed while hovering [targetId]. */
        fun onDwellClick(targetId: Int)

        /** Hover moved from one target to another (or to none, id = -1). */
        fun onHoverChanged(targetId: Int)
    }

    var listener: Listener? = null

    private var currentTarget = -1
    private var targetSinceMs = 0L
    private var lastChangeMs = 0L
    private var pendingTarget = -1
    private var firedFor = -1
    private var nowMs = 0L

    /** Progress 0..1 for the HUD ring. */
    val progress: Float
        get() = if (currentTarget < 0 || nowMs <= targetSinceMs) 0f else {
            ((nowMs - targetSinceMs).toFloat() / dwellMs).coerceIn(0f, 1f)
        }

    /** Feed the current hover target; returns true when a click fired. */
    fun onHover(targetId: Int, timeMs: Long): Boolean {
        nowMs = timeMs
        if (targetId != pendingTarget) {
            // debounce: a new target must persist for the grace period
            if (timeMs - lastChangeMs >= resetGraceMs) {
                pendingTarget = targetId
            }
        }
        if (pendingTarget != currentTarget && timeMs - lastChangeMs >= resetGraceMs) {
            currentTarget = pendingTarget
            targetSinceMs = timeMs
            lastChangeMs = timeMs
            firedFor = -1
            listener?.onHoverChanged(currentTarget)
        }
        if (currentTarget >= 0 && firedFor != currentTarget &&
            timeMs - targetSinceMs >= dwellMs
        ) {
            firedFor = currentTarget
            listener?.onDwellClick(currentTarget)
            targetSinceMs = timeMs   // restart the ring for the next click
            return true
        }
        return false
    }

    /** Force a reset (e.g. after opening a menu). */
    fun reset(timeMs: Long) {
        currentTarget = -1
        pendingTarget = -1
        targetSinceMs = timeMs
        lastChangeMs = timeMs
        firedFor = -1
        listener?.onHoverChanged(-1)
    }

    fun currentTarget(): Int = currentTarget
}
