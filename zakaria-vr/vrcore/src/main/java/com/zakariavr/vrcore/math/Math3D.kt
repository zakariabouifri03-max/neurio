package com.zakariavr.vrcore.math

import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** Immutable 3-vector. */
data class Vec3(val x: Float, val y: Float, val z: Float) {

    operator fun plus(o: Vec3) = Vec3(x + o.x, y + o.y, z + o.z)
    operator fun minus(o: Vec3) = Vec3(x - o.x, y - o.y, z - o.z)
    operator fun unaryMinus() = Vec3(-x, -y, -z)
    operator fun times(s: Float) = Vec3(x * s, y * s, z * s)
    operator fun div(s: Float) = Vec3(x / s, y / s, z / s)

    fun dot(o: Vec3): Float = x * o.x + y * o.y + z * o.z

    fun cross(o: Vec3): Vec3 = Vec3(
        y * o.z - z * o.y,
        z * o.x - x * o.z,
        x * o.y - y * o.x,
    )

    fun length(): Float = sqrt(x * x + y * y + z * z)

    fun normalized(): Vec3 {
        val len = length()
        return if (len < 1e-8f) ZERO else this / len
    }

    companion object {
        val ZERO = Vec3(0f, 0f, 0f)
        val UP = Vec3(0f, 1f, 0f)
        val FORWARD = Vec3(0f, 0f, -1f)
    }
}

/** Unit quaternion for 3D rotation (x, y, z, w). */
data class Quat(val x: Float, val y: Float, val z: Float, val w: Float) {

    operator fun times(o: Quat): Quat = Quat(
        w * o.x + x * o.w + y * o.z - z * o.y,
        w * o.y - x * o.z + y * o.w + z * o.x,
        w * o.z + x * o.y - y * o.x + z * o.w,
        w * o.w - x * o.x - y * o.y - z * o.z,
    )

    fun conjugate(): Quat = Quat(-x, -y, -z, w)

    fun normalized(): Quat {
        val len = sqrt(x * x + y * y + z * z + w * w)
        return if (len < 1e-8f) IDENTITY else Quat(x / len, y / len, z / len, w / len)
    }

    /** Rotate a vector by this quaternion: q * v * q^-1. */
    fun rotate(v: Vec3): Vec3 {
        // t = 2 * (q_v cross v)
        val tx = 2f * (y * v.z - z * v.y)
        val ty = 2f * (z * v.x - x * v.z)
        val tz = 2f * (x * v.y - y * v.x)
        // v + w*t + (q_v cross t)
        return Vec3(
            v.x + w * tx + (y * tz - z * ty),
            v.y + w * ty + (z * tx - x * tz),
            v.z + w * tz + (x * ty - y * tx),
        )
    }

    fun rotateInverse(v: Vec3): Vec3 = conjugate().rotate(v)

    fun toMat4(): Mat4 {
        val xx = x * x; val yy = y * y; val zz = z * z
        val xy = x * y; val xz = x * z; val yz = y * z
        val wx = w * x; val wy = w * y; val wz = w * z
        return Mat4(
            floatArrayOf(
                1f - 2f * (yy + zz), 2f * (xy + wz), 2f * (xz - wy), 0f,
                2f * (xy - wz), 1f - 2f * (xx + zz), 2f * (yz + wx), 0f,
                2f * (xz + wy), 2f * (yz - wx), 1f - 2f * (xx + yy), 0f,
                0f, 0f, 0f, 1f,
            ),
        )
    }

    /** Yaw (Y), pitch (X), roll (Z) in radians, applied Z then X then Y. */
    fun toYawPitchRoll(): FloatArray {
        val sinp = 2f * (w * x - y * z)
        val pitch = if (kotlin.math.abs(sinp) >= 1f)
            Math.copySign(Math.PI.toFloat() / 2f, sinp)
        else kotlin.math.asin(sinp)
        val yaw = kotlin.math.atan2(2f * (w * y + x * z), 1f - 2f * (x * x + y * y))
        val roll = kotlin.math.atan2(2f * (w * z + x * y), 1f - 2f * (x * x + z * z))
        return floatArrayOf(yaw, pitch, roll)
    }

    companion object {
        val IDENTITY = Quat(0f, 0f, 0f, 1f)

        fun fromAxisAngle(axis: Vec3, angleRad: Float): Quat {
            val half = angleRad * 0.5f
            val s = sin(half)
            val a = axis.normalized()
            return Quat(a.x * s, a.y * s, a.z * s, cos(half))
        }

        fun fromEuler(yaw: Float, pitch: Float, roll: Float): Quat {
            val qy = fromAxisAngle(Vec3.UP, yaw)
            val qx = fromAxisAngle(Vec3(1f, 0f, 0f), pitch)
            val qz = fromAxisAngle(Vec3(0f, 0f, 1f), roll)
            return (qy * qx * qz).normalized()
        }

        fun fromRotationMatrix(m: Mat4): Quat {
            val t = m[0] + m[5] + m[10]
            return when {
                t > 0f -> {
                    val s = kotlin.math.sqrt(t + 1f) * 2f
                    Quat((m[9] - m[6]) / s, (m[2] - m[8]) / s, (m[4] - m[1]) / s, 0.25f * s)
                }
                m[0] > m[5] && m[0] > m[10] -> {
                    val s = kotlin.math.sqrt(1f + m[0] - m[5] - m[10]) * 2f
                    Quat(0.25f * s, (m[1] + m[4]) / s, (m[2] + m[8]) / s, (m[9] - m[6]) / s)
                }
                m[5] > m[10] -> {
                    val s = kotlin.math.sqrt(1f + m[5] - m[0] - m[10]) * 2f
                    Quat((m[1] + m[4]) / s, 0.25f * s, (m[6] + m[9]) / s, (m[2] - m[8]) / s)
                }
                else -> {
                    val s = kotlin.math.sqrt(1f + m[10] - m[0] - m[5]) * 2f
                    Quat((m[2] + m[8]) / s, (m[6] + m[9]) / s, 0.25f * s, (m[4] - m[1]) / s)
                }
            }.normalized()
        }

        fun slerp(a: Quat, b: Quat, t: Float): Quat {
            var bx = b.x; var by = b.y; var bz = b.z; var bw = b.w
            var cosTheta = a.x * bx + a.y * by + a.z * bz + a.w * bw
            if (cosTheta < 0f) {
                bx = -bx; by = -by; bz = -bz; bw = -bw
                cosTheta = -cosTheta
            }
            if (cosTheta > 0.9995f) {
                return Quat(
                    a.x + t * (bx - a.x), a.y + t * (by - a.y),
                    a.z + t * (bz - a.z), a.w + t * (bw - a.w),
                ).normalized()
            }
            val theta = kotlin.math.acos(cosTheta)
            val sinTheta = sin(theta)
            val wa = sin((1f - t) * theta) / sinTheta
            val wb = sin(t * theta) / sinTheta
            return Quat(
                wa * a.x + wb * bx, wa * a.y + wb * by,
                wa * a.z + wb * bz, wa * a.w + wb * bw,
            )
        }
    }
}

/**
 * 4x4 matrix in **column-major** OpenGL order (m[col*4 + row]).
 * Backed by a plain FloatArray for direct upload with glUniformMatrix4fv.
 */
class Mat4(val m: FloatArray) {

    init {
        require(m.size == 16) { "Mat4 needs 16 floats" }
    }

    operator fun get(index: Int): Float = m[index]

    operator fun times(o: Mat4): Mat4 {
        val a = m; val b = o.m
        val r = FloatArray(16)
        for (col in 0 until 4) {
            for (row in 0 until 4) {
                var sum = 0f
                for (k in 0 until 4) sum += a[k * 4 + row] * b[col * 4 + k]
                r[col * 4 + row] = sum
            }
        }
        return Mat4(r)
    }

    fun transform(v: Vec3): Vec3 {
        val a = m
        val x = a[0] * v.x + a[4] * v.y + a[8] * v.z + a[12]
        val y = a[1] * v.x + a[5] * v.y + a[9] * v.z + a[13]
        val z = a[2] * v.x + a[6] * v.y + a[10] * v.z + a[14]
        return Vec3(x, y, z)
    }

    fun transformPoint(v: Vec3): Vec3 {
        val a = m
        val x = a[0] * v.x + a[4] * v.y + a[8] * v.z + a[12]
        val y = a[1] * v.x + a[5] * v.y + a[9] * v.z + a[13]
        val z = a[2] * v.x + a[6] * v.y + a[10] * v.z + a[14]
        val w = a[3] * v.x + a[7] * v.y + a[11] * v.z + a[15]
        return if (kotlin.math.abs(w) < 1e-8f) Vec3(x, y, z) else Vec3(x / w, y / w, z / w)
    }

    /** Inverse for general matrices (Gauss-Jordan with partial pivoting). */
    fun invert(): Mat4 {
        val inv = FloatArray(16)
        val a = m
        inv[0] = a[5] * a[10] * a[15] - a[5] * a[11] * a[14] - a[9] * a[6] * a[15] +
            a[9] * a[7] * a[14] + a[13] * a[6] * a[11] - a[13] * a[7] * a[10]
        inv[4] = -a[4] * a[10] * a[15] + a[4] * a[11] * a[14] + a[8] * a[6] * a[15] -
            a[8] * a[7] * a[14] - a[12] * a[6] * a[11] + a[12] * a[7] * a[10]
        inv[8] = a[4] * a[9] * a[15] - a[4] * a[11] * a[13] - a[8] * a[5] * a[15] +
            a[8] * a[7] * a[13] + a[12] * a[5] * a[11] - a[12] * a[7] * a[9]
        inv[12] = -a[4] * a[9] * a[14] + a[4] * a[10] * a[13] + a[8] * a[5] * a[14] -
            a[8] * a[6] * a[13] - a[12] * a[5] * a[10] + a[12] * a[6] * a[9]
        inv[1] = -a[1] * a[10] * a[15] + a[1] * a[11] * a[14] + a[9] * a[2] * a[15] -
            a[9] * a[3] * a[14] - a[13] * a[2] * a[11] + a[13] * a[3] * a[10]
        inv[5] = a[0] * a[10] * a[15] - a[0] * a[11] * a[14] - a[8] * a[2] * a[15] +
            a[8] * a[3] * a[14] + a[12] * a[2] * a[11] - a[12] * a[3] * a[10]
        inv[9] = -a[0] * a[9] * a[15] + a[0] * a[11] * a[13] + a[8] * a[1] * a[15] -
            a[8] * a[3] * a[13] - a[12] * a[1] * a[11] + a[12] * a[3] * a[9]
        inv[13] = a[0] * a[9] * a[14] - a[0] * a[10] * a[13] - a[8] * a[1] * a[14] +
            a[8] * a[2] * a[13] + a[12] * a[1] * a[10] - a[12] * a[2] * a[9]
        inv[2] = a[1] * a[6] * a[15] - a[1] * a[7] * a[14] - a[5] * a[2] * a[15] +
            a[5] * a[3] * a[14] + a[13] * a[2] * a[7] - a[13] * a[3] * a[6]
        inv[6] = -a[0] * a[6] * a[15] + a[0] * a[7] * a[14] + a[4] * a[2] * a[15] -
            a[4] * a[3] * a[14] - a[12] * a[2] * a[7] + a[12] * a[3] * a[6]
        inv[10] = a[0] * a[5] * a[15] - a[0] * a[7] * a[13] - a[4] * a[1] * a[15] +
            a[4] * a[3] * a[13] + a[12] * a[1] * a[7] - a[12] * a[3] * a[5]
        inv[14] = -a[0] * a[5] * a[14] + a[0] * a[6] * a[13] + a[4] * a[1] * a[14] -
            a[4] * a[2] * a[13] - a[12] * a[1] * a[6] + a[12] * a[2] * a[5]
        inv[3] = -a[1] * a[6] * a[11] + a[1] * a[7] * a[10] + a[5] * a[2] * a[11] -
            a[5] * a[3] * a[10] - a[9] * a[2] * a[7] + a[9] * a[3] * a[6]
        inv[7] = a[0] * a[6] * a[11] - a[0] * a[7] * a[10] - a[4] * a[2] * a[11] +
            a[4] * a[3] * a[10] + a[8] * a[2] * a[7] - a[8] * a[3] * a[6]
        inv[11] = -a[0] * a[5] * a[11] + a[0] * a[7] * a[9] + a[4] * a[1] * a[11] -
            a[4] * a[3] * a[9] - a[8] * a[1] * a[7] + a[8] * a[3] * a[5]
        inv[15] = a[0] * a[5] * a[10] - a[0] * a[6] * a[9] - a[4] * a[1] * a[10] +
            a[4] * a[2] * a[9] + a[8] * a[1] * a[6] - a[8] * a[2] * a[5]
        var det = a[0] * inv[0] + a[1] * inv[4] + a[2] * inv[8] + a[3] * inv[12]
        if (kotlin.math.abs(det) < 1e-12f) return IDENTITY
        det = 1f / det
        for (i in 0 until 16) inv[i] *= det
        return Mat4(inv)
    }

    fun transposed(): Mat4 = Mat4(
        floatArrayOf(
            m[0], m[4], m[8], m[12],
            m[1], m[5], m[9], m[13],
            m[2], m[6], m[10], m[14],
            m[3], m[7], m[11], m[15],
        ),
    )

    fun copy() = Mat4(m.copyOf())

    companion object {
        val IDENTITY = Mat4(
            floatArrayOf(
                1f, 0f, 0f, 0f,
                0f, 1f, 0f, 0f,
                0f, 0f, 1f, 0f,
                0f, 0f, 0f, 1f,
            ),
        )

        fun translation(x: Float, y: Float, z: Float) = Mat4(
            floatArrayOf(
                1f, 0f, 0f, 0f,
                0f, 1f, 0f, 0f,
                0f, 0f, 1f, 0f,
                x, y, z, 1f,
            ),
        )

        fun translation(v: Vec3) = translation(v.x, v.y, v.z)

        fun scale(s: Float) = Mat4(
            floatArrayOf(
                s, 0f, 0f, 0f,
                0f, s, 0f, 0f,
                0f, 0f, s, 0f,
                0f, 0f, 0f, 1f,
            ),
        )

        fun rotation(q: Quat): Mat4 = q.toMat4()

        /**
         * Right-handed perspective projection (OpenGL clip space, z in [-1, 1]).
         * [fovY] in radians.
         */
        fun perspective(fovY: Float, aspect: Float, near: Float, far: Float): Mat4 {
            val f = (1.0 / kotlin.math.tan(fovY / 2.0)).toFloat()
            val nf = 1f / (near - far)
            return Mat4(
                floatArrayOf(
                    f / aspect, 0f, 0f, 0f,
                    0f, f, 0f, 0f,
                    0f, 0f, (far + near) * nf, -1f,
                    0f, 0f, 2f * far * near * nf, 0f,
                ),
            )
        }

        /** Compose translate * rotate * scale. */
        fun trs(t: Vec3, r: Quat, s: Float): Mat4 = translation(t) * rotation(r) * scale(s)
    }
}
