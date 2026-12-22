package com.zakariavr.vrcore.render

/**
 * Cardboard-style barrel-distortion mesh (pure math, unit tested).
 *
 * The eye scene is rendered into an FBO with a symmetric projection whose
 * tan(halfFov) equals the texture's edge mapping. Each grid vertex samples the
 * texture at (u, v) and is placed at the distorted position
 *
 *     r2 = u² + v²
 *     f  = 1 + k1·r² + k2·r⁴
 *     pos = (u·f, v·f)
 *
 * i.e. content is pushed outward with radius so that the VR lens — which
 * compresses the periphery — reconstructs a straight image. Vertices beyond
 * ±1 are simply clipped by the viewport (the correct behaviour: the rendered
 * FOV is intentionally wider than what fits on screen).
 *
 * The distortion polynomial follows Google's Cardboard SDK (Apache-2.0).
 */
class DistortionMesh(
    k1: Float,
    k2: Float,
    grid: Int = 33,
) {
    val grid: Int = grid.coerceIn(3, 255)
    val k1: Float
    val k2: Float

    private val positions: FloatArray   // x,y pairs
    private val texCoords: FloatArray   // u,v pairs in [0,1] for GL
    private val indices: ShortArray

    init {
        this.k1 = k1
        this.k2 = k2
        val n = this.grid
        positions = FloatArray(n * n * 2)
        texCoords = FloatArray(n * n * 2)
        for (iy in 0 until n) {
            for (ix in 0 until n) {
                val i = (iy * n + ix) * 2
                val u = (ix.toFloat() / (n - 1)) * 2f - 1f
                val v = (iy.toFloat() / (n - 1)) * 2f - 1f
                val r2 = u * u + v * v
                val f = 1f + this.k1 * r2 + this.k2 * r2 * r2
                positions[i] = u * f
                positions[i + 1] = v * f
                texCoords[i] = (u + 1f) * 0.5f
                texCoords[i + 1] = (v + 1f) * 0.5f   // GL texture y=0 is the bottom; mesh v=-1 is the bottom
            }
        }
        val quadCount = (n - 1) * (n - 1)
        indices = ShortArray(quadCount * 6)
        var o = 0
        for (iy in 0 until n - 1) {
            for (ix in 0 until n - 1) {
                val tl = (iy * n + ix).toShort()
                val tr = (iy * n + ix + 1).toShort()
                val bl = ((iy + 1) * n + ix).toShort()
                val br = ((iy + 1) * n + ix + 1).toShort()
                indices[o++] = tl; indices[o++] = bl; indices[o++] = tr
                indices[o++] = tr; indices[o++] = bl; indices[o++] = br
            }
        }
    }

    fun positions(): FloatArray = positions
    fun texCoords(): FloatArray = texCoords
    fun indices(): ShortArray = indices
    fun indexCount(): Int = indices.size

    companion object {
        /**
         * Applies the same warp to a 2D point (used for projecting gaze rays onto
         * the physical screen during input hit-testing, and by unit tests).
         */
        fun warp(u: Float, v: Float, k1: Float, k2: Float): FloatArray {
            val r2 = u * u + v * v
            val f = 1f + k1 * r2 + k2 * r2 * r2
            return floatArrayOf(u * f, v * f)
        }

        /** Identity distortion (k1=k2=0) — the fallback for unsupported viewers. */
        fun identity(grid: Int = 33) = DistortionMesh(0f, 0f, grid)
    }
}
