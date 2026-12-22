package com.zakariavr.vrcore.render

import com.zakariavr.vrcore.math.Vec3
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.tan

/**
 * Geometry for one floating screen: a subdivided quad that can bend into a
 * cylindrical arc around the user (pure math — unit tested for flat and curved
 * cases, including ray hit-testing).
 *
 * Local frame: origin at screen centre, +X right, +Y up, plane z = 0 with the
 * surface normal pointing at +Z (towards a user standing at the origin after
 * placement). Curved screens bend their edges towards the user.
 */
object ScreenGeometry {

    /** Maximum total bend at curvature = 1, in radians. */
    const val MAX_BEND_RADIANS = 2.1f   // ~120°

    /** Radius of the cylinder for a given width/curvature; 0 means "flat". */
    fun cylinderRadius(widthM: Float, curvature: Float): Float {
        if (curvature <= 0.01f) return 0f
        val bend = (curvature.coerceIn(0f, 1f) * MAX_BEND_RADIANS).coerceAtMost(2.9f)
        val half = (widthM / 2f).coerceAtLeast(0.01f)
        return half / tan(bend / 2f)
    }

    /**
     * Interleaved [x, y, z, u, v] vertices for a (segX × segY) grid.
     * UV v = 0 at the bottom of the screen (GL texture origin).
     */
    fun build(widthM: Float, heightM: Float, curvature: Float, segX: Int = 18, segY: Int = 10): FloatArray {
        val sx = segX.coerceAtLeast(1)
        val sy = segY.coerceAtLeast(1)
        val r = cylinderRadius(widthM, curvature)
        val out = FloatArray((sx + 1) * (sy + 1) * 5)
        var o = 0
        for (iy in 0..sy) {
            val fv = iy.toFloat() / sy
            val y = (0.5f - fv) * heightM          // top row first
            for (ix in 0..sx) {
                val fu = ix.toFloat() / sx
                val x = (fu - 0.5f) * widthM
                val (px, pz) = if (r > 0f) {
                    val theta = x / r
                    (r * sin(theta)) to (r * (1f - cos(theta)))
                } else x to 0f
                out[o++] = px
                out[o++] = y
                out[o++] = pz
                out[o++] = fu
                out[o++] = 1f - fv
            }
        }
        return out
    }

    /** Triangle indices for the grid produced by [build]. */
    fun indices(segX: Int, segY: Int): ShortArray {
        val sx = segX.coerceAtLeast(1)
        val sy = segY.coerceAtLeast(1)
        val idx = ShortArray(sx * sy * 6)
        var o = 0
        for (iy in 0 until sy) {
            for (ix in 0 until sx) {
                val tl = (iy * (sx + 1) + ix).toShort()
                val tr = (tl + 1).toShort()
                val bl = ((iy + 1) * (sx + 1) + ix).toShort()
                val br = (bl + 1).toShort()
                idx[o++] = tl; idx[o++] = bl; idx[o++] = tr
                idx[o++] = tr; idx[o++] = bl; idx[o++] = br
            }
        }
        return idx
    }

    /**
     * Intersect a ray (origin/direction in the screen's **local** frame) with
     * the surface. Returns the local hit point, or null when the ray misses.
     */
    fun rayIntersect(
        origin: Vec3,
        dir: Vec3,
        widthM: Float,
        heightM: Float,
        curvature: Float,
    ): Vec3? {
        val r = cylinderRadius(widthM, curvature)
        val hit = (if (r > 0f) rayCylinder(origin, dir, r) else rayPlane(origin, dir)) ?: return null
        val halfW = widthM / 2f + 1e-3f
        val onWidth = if (r > 0f) {
            val theta = atan2(hit.x, r - hit.z)   // arc angle of the hit
            kotlin.math.abs(theta * r) <= halfW
        } else kotlin.math.abs(hit.x) <= halfW
        if (!onWidth) return null
        if (kotlin.math.abs(hit.y) > heightM / 2f + 1e-3f) return null
        return hit
    }

    private fun rayPlane(o: Vec3, d: Vec3): Vec3? {
        if (kotlin.math.abs(d.z) < 1e-6f) return null
        val t = -o.z / d.z
        if (t <= 0f) return null
        return o + d * t
    }

    private fun rayCylinder(o: Vec3, d: Vec3, r: Float): Vec3? {
        // cylinder: x² + (z - r)² = r² (vertical axis through (0, ·, r))
        val oz = o.z - r
        val a = d.x * d.x + d.z * d.z
        if (a < 1e-9f) return null
        val b = 2f * (o.x * d.x + oz * d.z)
        val c = o.x * o.x + oz * oz - r * r
        val disc = b * b - 4f * a * c
        if (disc < 0f) return null
        val sq = kotlin.math.sqrt(disc)
        val t1 = (-b - sq) / (2f * a)
        val t2 = (-b + sq) / (2f * a)
        var best = Float.NaN
        for (candidate in floatArrayOf(t1, t2)) {
            if (candidate > 1e-4f && (best.isNaN() || candidate < best)) {
                val p = o + d * candidate
                if (p.z <= r + 1e-3f) best = candidate   // front-facing half only
            }
        }
        if (best.isNaN()) return null
        return o + d * best
    }

    /**
     * Places a local point into world space for a screen at [yawDeg]/[pitchDeg]
     * and [distanceM] (0,0,-distance is straight ahead).
     */
    fun place(local: Vec3, yawDeg: Float, pitchDeg: Float, distanceM: Float, rollDeg: Float = 0f): Vec3 {
        val yaw = Math.toRadians(yawDeg.toDouble()).toFloat()
        val pitch = Math.toRadians(pitchDeg.toDouble()).toFloat()
        val roll = Math.toRadians(rollDeg.toDouble()).toFloat()
        var p = local
        if (roll != 0f) {
            val c = cos(roll); val s = sin(roll)
            p = Vec3(p.x * c - p.y * s, p.x * s + p.y * c, p.z)
        }
        val cp = cos(pitch); val sp = sin(pitch)
        val pitched = Vec3(p.x, p.y * cp - p.z * sp, p.y * sp + p.z * cp)
        val cy = cos(yaw); val sy = sin(yaw)
        val yawed = Vec3(pitched.x * cy + pitched.z * sy, pitched.y, -pitched.x * sy + pitched.z * cy)
        val center = Vec3(-sy * cp * distanceM, sp * distanceM, -cy * cp * distanceM)
        return yawed + center
    }

    /**
     * Column-major model matrix R = Ry(yaw)·Rx(pitch)·Rz(roll) with translation
     * placing the screen centre at [distanceM] ahead.
     */
    fun modelMatrix(yawDeg: Float, pitchDeg: Float, rollDeg: Float, distanceM: Float): FloatArray {
        val yaw = Math.toRadians(yawDeg.toDouble()).toFloat()
        val pitch = Math.toRadians(pitchDeg.toDouble()).toFloat()
        val roll = Math.toRadians(rollDeg.toDouble()).toFloat()
        val cy = cos(yaw); val sy = sin(yaw)
        val cp = cos(pitch); val sp = sin(pitch)
        val cr = cos(roll); val sr = sin(roll)
        val r00 = cy * cr + sy * sp * sr
        val r01 = -cy * sr + sy * sp * cr
        val r02 = sy * cp
        val r10 = cp * sr
        val r11 = cp * cr
        val r12 = -sp
        val r20 = -sy * cr + cy * sp * sr
        val r21 = sy * sr + cy * sp * cr
        val r22 = cy * cp
        val tx = -sy * cp * distanceM
        val ty = sp * distanceM
        val tz = -cy * cp * distanceM
        return floatArrayOf(
            r00, r10, r20, 0f,
            r01, r11, r21, 0f,
            r02, r12, r22, 0f,
            tx, ty, tz, 1f,
        )
    }
}
