// JVM test stubs for android.graphics used by the texture pipeline.
@file:Suppress("unused")

package android.graphics

class Bitmap(val width: Int, val height: Int) {
    var isRecycled: Boolean = false
        private set

    /** Solid colour the fake GL uploads (white by default). */
    var argb: Int = 0xFFFFFFFF.toInt()

    fun recycle() {
        isRecycled = true
    }

    companion object {
        @JvmStatic
        fun createBitmap(width: Int, height: Int, config: Any?): Bitmap = Bitmap(width, height)
    }
}

class SurfaceTexture(texName: Int) {
    fun updateTexImage() = Unit
    fun getTransformMatrix(matrix: FloatArray) {
        matrix.fill(0f)
        matrix[0] = 1f
        matrix[5] = 1f
        matrix[10] = 1f
        matrix[15] = 1f
    }
    fun setDefaultBufferSize(width: Int, height: Int) = Unit
    fun release() = Unit
}
