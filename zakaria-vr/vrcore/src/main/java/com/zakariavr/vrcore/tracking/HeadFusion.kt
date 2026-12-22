package com.zakariavr.vrcore.tracking

import com.zakariavr.vrcore.math.Quat
import com.zakariavr.vrcore.math.Vec3
import kotlin.math.cos
import kotlin.math.sin

/**
 * Pure-Kotlin head-orientation fusion (no Android dependencies, fully unit tested).
 *
 * Inputs are Android sensor callbacks, pushed in by [com.zakariavr.vrcore.tracking.HeadTracker]:
 *  - TYPE_GAME_ROTATION_VECTOR / TYPE_ROTATION_VECTOR  -> absolute orientation quaternions
 *  - TYPE_GYROSCOPE                                    -> body-frame angular velocity
 *
 * Between absolute updates the pose is propagated by gyro dead-reckoning, and the value
 * returned by [orientation] is extrapolated [predictionMs] into the future to hide the
 * display pipeline latency (the standard mobile-VR trick).
 *
 * All quaternions are sensor-frame -> world-frame (device orientation). The rendering view
 * matrix is the inverse of the recentered pose.
 */
class HeadFusion(
    var predictionMs: Float = 30f,
) {

    /** Latest absolute orientation (sensor -> world). */
    private var base = Quat.IDENTITY

    /** Accumulated gyro rotation applied on top of [base] since its last absolute update. */
    private var gyroDelta = Quat.IDENTITY

    private var lastAbsoluteNs = 0L
    private var lastGyroNs = 0L
    private var lastGyro = Vec3.ZERO

    /** Re-centring offset: world' = offset * world. */
    private var recenterOffset = Quat.IDENTITY

    /** True once at least one absolute update has arrived. */
    var initialized = false
        private set

    /** Milliseconds of extrapolation actually applied at the last [orientation] call. */
    var lastPredictionMs = 0f
        private set

    fun onRotationVector(q: FloatArray, timestampNs: Long) {
        val incoming = Quat(q[0], q[1], q[2], q[3]).normalized()
        if (!initialized) {
            base = incoming
            gyroDelta = Quat.IDENTITY
            initialized = true
        } else {
            // Fold the dead-reckoned delta into the base, then snap to the fresh
            // absolute reading (the absolute source is drift-free over long spans).
            base = incoming
            gyroDelta = Quat.IDENTITY
        }
        lastAbsoluteNs = timestampNs
        lastGyroNs = 0L
    }

    fun onGyro(gx: Float, gy: Float, gz: Float, timestampNs: Long) {
        if (!initialized) return
        if (lastGyroNs == 0L) {
            lastGyroNs = timestampNs
            lastGyro = Vec3(gx, gy, gz)
            return
        }
        val dt = (timestampNs - lastGyroNs) / 1e9f
        lastGyroNs = timestampNs
        if (dt <= 0f || dt > 0.25f) {
            // Sensor gap: restart integration from the current rate.
            lastGyro = Vec3(gx, gy, gz)
            return
        }
        val axis = Vec3(gx, gy, gz)
        val speed = axis.length()
        if (speed > 1e-4f) {
            gyroDelta = (gyroDelta * Quat.fromAxisAngle(axis / speed, speed * dt)).normalized()
        }
        lastGyro = axis
    }

    /**
     * Orientation at [timeNs] (or "now" when 0), including gyro dead-reckoning,
     * [predictionMs] of extrapolation, and the re-centring offset.
     */
    fun orientationAt(timeNs: Long): Quat {
        if (!initialized) return Quat.IDENTITY
        val predicted = if (timeNs > lastGyroNs && lastGyroNs > 0) {
            val dt = (timeNs - lastGyroNs) / 1e9f
            val speed = lastGyro.length()
            if (speed > 1e-4f && dt in 0f..0.5f) {
                (gyroDelta * Quat.fromAxisAngle(lastGyro / speed, speed * dt)).normalized()
            } else gyroDelta
        } else gyroDelta
        val world = (base * predicted).normalized()
        return (recenterOffset * world).normalized()
    }

    /** Orientation right now, extrapolated by [predictionMs]. */
    fun orientation(): Quat {
        lastPredictionMs = predictionMs
        return orientationAt(lastGyroNs + (predictionMs * 1e6).toLong())
    }

    /**
     * Make the current facing the new "straight ahead": subsequent [orientation]
     * calls return IDENTITY (plus pitch/roll of the real head) at this instant.
     */
    fun recenter() {
        if (!initialized) return
        val now = orientationAt(lastGyroNs + (predictionMs * 1e6).toLong())
        // orientation() = offset * world; to land on identity we need
        // offset' = world⁻¹ = now⁻¹ * offset (keep the previous offset!).
        recenterOffset = now.conjugate() * recenterOffset
    }

    /** Re-centre keeping the current pitch/roll (only yaw is levelled). */
    fun recenterYaw() {
        if (!initialized) return
        val now = orientationAt(lastGyroNs + (predictionMs * 1e6).toLong())
        val ypr = now.toYawPitchRoll()
        val levelled = Quat.fromEuler(ypr[0], 0f, 0f)
        // premultiply so only yaw is levelled and any previous offset survives
        recenterOffset = levelled.conjugate() * recenterOffset
    }

    /** Sensor-space angular velocity as last seen (rad/s), for diagnostics. */
    fun currentGyro(): Vec3 = lastGyro

    companion object {
        /**
         * Integrates a body-frame angular velocity over [dtSeconds] starting from [q].
         * Exposed for tests and for manual propagation helpers.
         */
        fun integrate(q: Quat, gyro: Vec3, dtSeconds: Float): Quat {
            val speed = gyro.length()
            if (speed < 1e-6f || dtSeconds <= 0f) return q
            return (q * Quat.fromAxisAngle(gyro / speed, speed * dtSeconds)).normalized()
        }

        /** Small-angle exponential smoothing of two quaternions (used for jitter kill). */
        fun smooth(previous: Quat, current: Quat, factor: Float): Quat =
            Quat.slerp(previous, current, factor.coerceIn(0f, 1f))

        /** Builds a rotation-vector float array (x, y, z, w, accuracy) — helper for tests. */
        fun rotationVectorOf(q: Quat): FloatArray =
            floatArrayOf(q.x, q.y, q.z, q.w, 0f)

        /** Yaw-only rotation matrix helper used by environment sun-angles in tests. */
        fun yawQuat(yawRad: Float): Quat = Quat.fromAxisAngle(Vec3.UP, yawRad)

        /** Angle in radians between two orientations. */
        fun angleBetween(a: Quat, b: Quat): Float {
            val d = kotlin.math.abs(a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w)
            return 2f * kotlin.math.acos(d.coerceAtMost(1f))
        }

        /** Convenience: quaternion from (axis, angle) — mirrors math helpers for tests. */
        fun axisAngle(axis: Vec3, angle: Float): Quat = Quat.fromAxisAngle(axis, angle)

        /** Rotate the standard forward vector by [q] (rendering uses the inverse). */
        fun forwardOf(q: Quat): Vec3 = q.rotate(Vec3.FORWARD)

        /** Roll of a rotation about Z at a given time — kept for telemetry tests. */
        fun rollAt(q: Quat): Float = q.toYawPitchRoll()[2]

        /** Pitch of a rotation about X. */
        fun pitchAt(q: Quat): Float = q.toYawPitchRoll()[1]

        /** Yaw of a rotation about Y. */
        fun yawAt(q: Quat): Float = q.toYawPitchRoll()[0]

        /** Builds a prediction horizon in nanoseconds from milliseconds. */
        fun predictionNs(ms: Float): Long = (ms * 1e6).toLong()

        /** Sine/cosine pair helper (shared by environment code and tests). */
        fun sincos(angle: Float): FloatArray = floatArrayOf(sin(angle), cos(angle))
    }
}
