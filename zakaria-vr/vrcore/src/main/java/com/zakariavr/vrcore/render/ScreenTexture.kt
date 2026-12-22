package com.zakariavr.vrcore.render

import android.graphics.Bitmap
import android.graphics.SurfaceTexture
import android.opengl.GLES11Ext
import android.opengl.GLES20
import java.nio.ByteBuffer
import java.nio.ByteOrder

/**
 * A GL texture backing one virtual screen. Created/updated/deleted on the GL
 * thread; producers (decoders, WebView, MediaPlayer) hand over frames through
 * thread-safe entry points that are drained by [StereoRenderer] each frame.
 */
interface ScreenTexture {
    /** True when this texture must be sampled with samplerExternalOES. */
    val isExternal: Boolean

    /** GL thread: allocate. */
    fun glCreate()

    /** GL thread: upload pending frames. */
    fun glUpdate()

    /** GL thread: bind to texture unit 0. */
    fun glBind()

    /** GL thread: free. */
    fun glDelete()

    /** Currently bound texture id (0 before [glCreate]). */
    fun textureId(): Int

    /** Texture transform matrix for SurfaceTexture sources (identity otherwise). */
    fun texMatrix(): FloatArray = IDENTITY

    companion object {
        val IDENTITY = floatArrayOf(
            1f, 0f, 0f, 0f,
            0f, 1f, 0f, 0f,
            0f, 0f, 1f, 0f,
            0f, 0f, 0f, 1f,
        )
    }
}

/**
 * Bitmap-backed screen texture. Producers call [submit] from any thread; the
 * GL thread uploads the most recent bitmap (intermediate frames are dropped —
 * the right behaviour for a UI stream).
 */
class BitmapTexture : ScreenTexture {

    override val isExternal: Boolean = false

    private var texId = 0
    private var width = 0
    private var height = 0
    private var pending: Bitmap? = null
    private var shared: Bitmap? = null
    @Volatile private var sharedDirty = false
    private var created = false

    @Synchronized
    fun submit(bmp: Bitmap) {
        val old = pending
        pending = bmp
        // recycle only frames we ourselves replaced and that nobody else owns
        if (old != null && old != bmp && !old.isRecycled) {
            // The previous pending frame was never uploaded; safe to recycle.
            try {
                old.recycle()
            } catch (_: Exception) {
            }
        }
    }

    /**
     * Share a bitmap the producer keeps updating (VNC / WebView pump).
     * Ownership stays with the producer; uploads are serialised against the
     * producer's writes via the texture lock.
     */
    fun submitShared(bmp: Bitmap) {
        synchronized(this) {
            shared = bmp
            sharedDirty = true
        }
    }

    override fun glCreate() {
        texId = GlToolkit.createTexture2D()
        created = true
    }

    override fun glUpdate() {
        if (!created) return
        // shared (persistent) frame first — producer writes are serialised
        // against this upload through the texture lock
        if (sharedDirty) {
            val sharedBmp = synchronized(this) {
                sharedDirty = false
                shared
            }
            if (sharedBmp != null && !sharedBmp.isRecycled) {
                GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, texId)
                android.opengl.GLUtils.texImage2D(GLES20.GL_TEXTURE_2D, 0, sharedBmp, 0)
                width = sharedBmp.width
                height = sharedBmp.height
            }
        }
        val bmp = synchronized(this) { pending } ?: return
        if (bmp.isRecycled) return
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, texId)
        // GLUtils copies the pixels synchronously, then we recycle the frame.
        android.opengl.GLUtils.texImage2D(GLES20.GL_TEXTURE_2D, 0, bmp, 0)
        width = bmp.width
        height = bmp.height
        synchronized(this) {
            if (pending === bmp) pending = null
        }
        try {
            bmp.recycle()
        } catch (_: Exception) {
        }
    }

    override fun glBind() {
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, texId)
    }

    override fun glDelete() {
        GlToolkit.deleteTexture(texId)
        texId = 0
        created = false
    }

    override fun textureId(): Int = texId
}

/**
 * SurfaceTexture-backed screen texture for MediaPlayer/decoder output.
 * The producer renders into the Surface; [glUpdate] latches the latest frame.
 */
class OesVideoTexture : ScreenTexture {

    override val isExternal: Boolean = true

    private var texId = 0
    private var surfaceTexture: SurfaceTexture? = null
    private val matrix = FloatArray(16)
    private var pendingUpdate = false

    fun surface(): android.view.Surface? = surfaceTexture?.let { android.view.Surface(it) }

    fun hasSurface(): Boolean = surfaceTexture != null

    override fun glCreate() {
        texId = GlToolkit.createTextureOes()
        surfaceTexture = SurfaceTexture(texId)
        pendingUpdate = true
    }

    override fun glUpdate() {
        val st = surfaceTexture ?: return
        if (pendingUpdate) {
            st.updateTexImage()
            st.getTransformMatrix(matrix)
            pendingUpdate = false
        }
    }

    /** Call after the producer queues a frame (any thread). */
    fun markFrameAvailable() {
        pendingUpdate = true
    }

    fun setDefaultBufferSize(w: Int, h: Int) {
        surfaceTexture?.setDefaultBufferSize(w, h)
    }

    override fun glBind() {
        GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, texId)
    }

    override fun glDelete() {
        surfaceTexture?.release()
        surfaceTexture = null
        GlToolkit.deleteTexture(texId)
        texId = 0
    }

    override fun textureId(): Int = texId

    override fun texMatrix(): FloatArray = if (surfaceTexture != null) matrix else ScreenTexture.IDENTITY
}
