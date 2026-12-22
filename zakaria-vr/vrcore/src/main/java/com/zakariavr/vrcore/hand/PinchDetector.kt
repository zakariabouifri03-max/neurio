package com.zakariavr.vrcore.hand

/**
 * Camera-based pinch detector (pure Kotlin — runs on plain NV21 frames so it
 * is unit tested with synthetic images).
 *
 * This is a **deliberately honest, lightweight** detector: it segments
 * skin-toned pixels (YCbCr rule on NV21 chroma), tracks the blob's horizontal
 * extent, and reports a pinch when the extent collapses (thumb-to-index
 * closing) while a hand is present. It is NOT a 21-landmark hand tracker —
 * full landmark tracking needs an ML model and a clear camera view; see
 * docs/LIMITATIONS.md. It works when the phone's rear camera faces outward
 * from the viewer and can see the user's hand (the way CardboardXR uses it).
 *
 * Frame layout: NV21 — Y (width×height) followed by interleaved V,U at
 * half resolution, chroma stride = width bytes.
 */
class PinchDetector(
    private val width: Int,
    private val height: Int,
) {

    data class Result(
        val handDetected: Boolean,
        val pinch: Boolean,
        /** Hand centre in normalised [0,1] image coords (drives the virtual cursor). */
        val cx: Float,
        val cy: Float,
        /** How closed the fingers look, 0 (open) .. 1 (closed). */
        val pinchAmount: Float,
    )

    /** Minimum fraction of sampled pixels that must be skin. */
    var minCoverage = 0.012f

    /** Blob must shrink below this fraction of its open baseline to pinch. */
    var pinchRatio = 0.55f

    /** EMA of the blob width while the hand is open (pixels). */
    var openWidthEma = 0f

    private var frames = 0
    private var lastCx = 0.5f
    private var lastCy = 0.5f
    private var pinchHold = 0
    private var lastPinch = false

    fun reset() {
        openWidthEma = 0f
        frames = 0
        pinchHold = 0
        lastPinch = false
    }

    /** Analyse one NV21 frame. */
    fun analyze(nv21: ByteArray): Result {
        val step = 4
        val ySize = width * height
        var count = 0
        var sumX = 0
        var sumY = 0
        var minX = width
        var maxX = 0
        var row = 0
        while (row < height) {
            var col = 0
            while (col < width) {
                val yi = row * width + col
                if (yi < ySize) {
                    val lum = nv21[yi].toInt() and 0xFF
                    var skin = lum in 45..245
                    if (skin) {
                        val ci = ySize + (row / 2) * width + (col / 2) * 2
                        if (ci + 1 < nv21.size) {
                            val vv = nv21[ci].toInt() and 0xFF      // V (Cr)
                            val uu = nv21[ci + 1].toInt() and 0xFF // U (Cb)
                            skin = uu in 77..130 && vv in 133..180
                        }
                    }
                    if (skin) {
                        count++
                        sumX += col
                        sumY += row
                        if (col < minX) minX = col
                        if (col > maxX) maxX = col
                    }
                }
                col += step
            }
            row += step
        }
        frames++
        val sampled = ((width / step) * (height / step)).coerceAtLeast(1)
        val coverage = count.toFloat() / sampled

        if (count < 8 || coverage < minCoverage) {
            if (frames % 15 == 0 && openWidthEma > 0f) openWidthEma *= 0.9f
            pinchHold = 0
            lastPinch = false
            return Result(false, false, lastCx, lastCy, 0f)
        }

        val blobW = (maxX - minX).toFloat().coerceAtLeast(1f)
        val cx = (sumX.toFloat() / count) / width
        val cy = (sumY.toFloat() / count) / height
        lastCx = cx
        lastCy = cy

        if (openWidthEma <= 0f) openWidthEma = blobW

        val ratio = (blobW / openWidthEma).coerceIn(0f, 2f)
        val amount = (1f - ratio).coerceIn(0f, 1f)
        val closed = ratio < pinchRatio && coverage < minCoverage * 8

        return if (!closed) {
            // open hand: let the baseline follow the widest recent width
            openWidthEma = openWidthEma * 0.9f + blobW * 0.1f
            pinchHold = 0
            lastPinch = false
            Result(true, false, cx, cy, amount)
        } else {
            pinchHold++
            val pinch = pinchHold >= 2
            lastPinch = pinch
            Result(true, pinch, cx, cy, amount.coerceAtLeast(0.55f))
        }
    }

    /** Whether the last frame reported a pinch (for edge-triggered consumers). */
    fun lastPinch(): Boolean = lastPinch
}
