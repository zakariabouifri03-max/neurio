// JVM test stubs for android.opengl — backed by zvakaria.gl.FakeGl.
@file:Suppress("unused")

package android.opengl

import android.graphics.Bitmap
import zvakaria.gl.FakeGl

/** Constant used by screen textures for external (SurfaceTexture) sampling. */
object GLES11Ext {
    const val GL_TEXTURE_EXTERNAL_OES = 0x8D65
}

object GLUtils {
    @JvmStatic
    fun texImage2D(target: Int, level: Int, bitmap: Bitmap, unused: Int) {
        FakeGl.uploadBitmap(bitmap)
    }
}

/**
 * Minimal GLSurfaceView: only the nested Renderer interface matters for the
 * vrcore sources compiled in tests.
 */
class GLSurfaceView(context: Any?) {
    interface Renderer {
        fun onSurfaceCreated(gl: javax.microedition.khronos.opengles.GL10?, config: javax.microedition.khronos.egl.EGLConfig?)
        fun onSurfaceChanged(gl: javax.microedition.khronos.opengles.GL10?, width: Int, height: Int)
        fun onDrawFrame(gl: javax.microedition.khronos.opengles.GL10?)
    }
}

object GLES20 {
    // ---- constants (values mirror the real GLES2.h) ----
    const val GL_NO_ERROR = 0
    const val GL_POINTS = 0x0000
    const val GL_TRIANGLES = 0x0004
    const val GL_LEQUAL = 0x0203
    const val GL_SRC_ALPHA = 0x0302
    const val GL_ONE_MINUS_SRC_ALPHA = 0x0303
    const val GL_DEPTH_TEST = 0x0B71
    const val GL_SCISSOR_TEST = 0x0C11
    const val GL_BLEND = 0x0BE2
    const val GL_CULL_FACE = 0x0B44
    const val GL_TEXTURE_2D = 0x0DE1
    const val GL_UNSIGNED_BYTE = 0x1401
    const val GL_SHORT = 0x1402
    const val GL_FLOAT = 0x1406
    const val GL_VENDOR = 0x1F00
    const val GL_RENDERER = 0x1F01
    const val GL_VERSION = 0x1F02
    const val GL_NEAREST = 0x2600
    const val GL_LINEAR = 0x2601
    const val GL_TEXTURE_MAG_FILTER = 0x2800
    const val GL_TEXTURE_MIN_FILTER = 0x2801
    const val GL_TEXTURE_WRAP_S = 0x2802
    const val GL_TEXTURE_WRAP_T = 0x2803
    const val GL_CLAMP_TO_EDGE = 0x812F
    const val GL_RGBA = 0x1908
    const val GL_RGB = 0x1907
    const val GL_ALPHA = 0x1906
    const val GL_COLOR_BUFFER_BIT = 0x00004000
    const val GL_DEPTH_BUFFER_BIT = 0x00000100
    const val GL_FRAMEBUFFER = 0x8D40
    const val GL_RENDERBUFFER = 0x8D41
    const val GL_COLOR_ATTACHMENT0 = 0x8CE0
    const val GL_DEPTH_ATTACHMENT = 0x8D00
    const val GL_DEPTH_COMPONENT16 = 0x81A5
    const val GL_FRAMEBUFFER_COMPLETE = 0x8CD5
    const val GL_ARRAY_BUFFER = 0x8892
    const val GL_ELEMENT_ARRAY_BUFFER = 0x8893
    const val GL_STATIC_DRAW = 0x88E4
    const val GL_DYNAMIC_DRAW = 0x88E8
    const val GL_FRAGMENT_SHADER = 0x8B30
    const val GL_VERTEX_SHADER = 0x8B31
    const val GL_COMPILE_STATUS = 0x8B81
    const val GL_LINK_STATUS = 0x8B82
    const val GL_TEXTURE0 = 0x84C0

    // ---- state calls ----
    @JvmStatic fun glGetError(): Int = FakeGl.getError()
    @JvmStatic fun glGetString(name: Int): String? = FakeGl.getString(name)
    @JvmStatic fun glViewport(x: Int, y: Int, w: Int, h: Int) = FakeGl.viewport(x, y, w, h)
    @JvmStatic fun glClearColor(r: Float, g: Float, b: Float, a: Float) = FakeGl.clearColor(r, g, b, a)
    @JvmStatic fun glClear(mask: Int) = FakeGl.clear(mask)
    @JvmStatic fun glEnable(cap: Int) = FakeGl.enable(cap)
    @JvmStatic fun glDisable(cap: Int) = FakeGl.disable(cap)
    @JvmStatic fun glDepthFunc(func: Int) = FakeGl.depthFunc(func)
    @JvmStatic fun glScissor(x: Int, y: Int, w: Int, h: Int) = FakeGl.scissor(x, y, w, h)

    // ---- shaders/programs ----
    @JvmStatic fun glCreateShader(type: Int): Int = FakeGl.createShader(type)
    @JvmStatic fun glShaderSource(shader: Int, source: String) = FakeGl.shaderSource(shader, source)
    @JvmStatic fun glCompileShader(shader: Int) = FakeGl.compileShader(shader)
    @JvmStatic fun glGetShaderiv(shader: Int, pname: Int, params: IntArray, offset: Int) = FakeGl.getShaderiv(shader, pname, params, offset)
    @JvmStatic fun glGetShaderInfoLog(shader: Int): String = FakeGl.getShaderInfoLog(shader)
    @JvmStatic fun glCreateProgram(): Int = FakeGl.createProgram()
    @JvmStatic fun glAttachShader(program: Int, shader: Int) = FakeGl.attachShader(program, shader)
    @JvmStatic fun glLinkProgram(program: Int) = FakeGl.linkProgram(program)
    @JvmStatic fun glGetProgramiv(program: Int, pname: Int, params: IntArray, offset: Int) = FakeGl.getProgramiv(program, pname, params, offset)
    @JvmStatic fun glGetProgramInfoLog(program: Int): String = FakeGl.getProgramInfoLog(program)
    @JvmStatic fun glDeleteShader(shader: Int) = FakeGl.deleteShader(shader)
    @JvmStatic fun glDeleteProgram(program: Int) = FakeGl.deleteProgram(program)
    @JvmStatic fun glUseProgram(program: Int) = FakeGl.useProgram(program)
    @JvmStatic fun glGetUniformLocation(program: Int, name: String): Int = FakeGl.getUniformLocation(program, name)
    @JvmStatic fun glGetAttribLocation(program: Int, name: String): Int = FakeGl.getAttribLocation(program, name)
    @JvmStatic fun glUniformMatrix4fv(location: Int, count: Int, transpose: Boolean, value: FloatArray, offset: Int) =
        FakeGl.uniformMatrix4fv(location, count, transpose, value, offset)
    @JvmStatic fun glUniform1f(location: Int, x: Float) = FakeGl.uniform1f(location, x)
    @JvmStatic fun glUniform1i(location: Int, x: Int) = FakeGl.uniform1i(location, x)
    @JvmStatic fun glUniform4f(location: Int, x: Float, y: Float, z: Float, w: Float) = FakeGl.uniform4f(location, x, y, z, w)

    // ---- buffers ----
    @JvmStatic fun glGenBuffers(n: Int, buffers: IntArray, offset: Int) = FakeGl.genBuffers(n, buffers, offset)
    @JvmStatic fun glBindBuffer(target: Int, buffer: Int) = FakeGl.bindBuffer(target, buffer)
    @JvmStatic fun glBufferData(target: Int, size: Int, data: java.nio.Buffer?, usage: Int) = FakeGl.bufferData(target, size, data, usage)
    @JvmStatic fun glDeleteBuffers(n: Int, buffers: IntArray, offset: Int) = FakeGl.deleteBuffers(n, buffers, offset)
    @JvmStatic fun glEnableVertexAttribArray(index: Int) = FakeGl.enableVertexAttribArray(index)
    @JvmStatic fun glDisableVertexAttribArray(index: Int) = FakeGl.disableVertexAttribArray(index)
    @JvmStatic fun glVertexAttribPointer(index: Int, size: Int, type: Int, normalized: Boolean, stride: Int, offset: Int) =
        FakeGl.vertexAttribPointer(index, size, type, normalized, stride, offset)

    // ---- textures ----
    @JvmStatic fun glGenTextures(n: Int, textures: IntArray, offset: Int) = FakeGl.genTextures(n, textures, offset)
    @JvmStatic fun glBindTexture(target: Int, texture: Int) = FakeGl.bindTexture(target, texture)
    @JvmStatic fun glTexParameteri(target: Int, pname: Int, param: Int) = FakeGl.texParameteri(target, pname, param)
    @JvmStatic fun glActiveTexture(texture: Int) = FakeGl.activeTexture(texture)
    @JvmStatic fun glDeleteTextures(n: Int, textures: IntArray, offset: Int) = FakeGl.deleteTextures(n, textures, offset)
    @JvmStatic fun glTexImage2D(
        target: Int, level: Int, internalformat: Int, width: Int, height: Int,
        border: Int, format: Int, type: Int, pixels: java.nio.Buffer?,
    ) = FakeGl.texImage2D(target, level, internalformat, width, height, border, format, type, pixels)

    // ---- framebuffer/renderbuffer ----
    @JvmStatic fun glGenFramebuffers(n: Int, framebuffers: IntArray, offset: Int) = FakeGl.genFramebuffers(n, framebuffers, offset)
    @JvmStatic fun glBindFramebuffer(target: Int, framebuffer: Int) = FakeGl.bindFramebuffer(target, framebuffer)
    @JvmStatic fun glFramebufferTexture2D(target: Int, attachment: Int, textarget: Int, texture: Int, level: Int) =
        FakeGl.framebufferTexture2D(target, attachment, textarget, texture, level)
    @JvmStatic fun glFramebufferRenderbuffer(target: Int, attachment: Int, renderbuffertarget: Int, renderbuffer: Int) =
        FakeGl.framebufferRenderbuffer(target, attachment, renderbuffertarget, renderbuffer)
    @JvmStatic fun glCheckFramebufferStatus(target: Int): Int = FakeGl.checkFramebufferStatus(target)
    @JvmStatic fun glDeleteFramebuffers(n: Int, framebuffers: IntArray, offset: Int) = FakeGl.deleteFramebuffers(n, framebuffers, offset)
    @JvmStatic fun glGenRenderbuffers(n: Int, renderbuffers: IntArray, offset: Int) = FakeGl.genRenderbuffers(n, renderbuffers, offset)
    @JvmStatic fun glBindRenderbuffer(target: Int, renderbuffer: Int) = FakeGl.bindRenderbuffer(target, renderbuffer)
    @JvmStatic fun glRenderbufferStorage(target: Int, internalformat: Int, width: Int, height: Int) =
        FakeGl.renderbufferStorage(target, internalformat, width, height)
    @JvmStatic fun glDeleteRenderbuffers(n: Int, renderbuffers: IntArray, offset: Int) = FakeGl.deleteRenderbuffers(n, renderbuffers, offset)

    // ---- draws ----
    @JvmStatic fun glDrawArrays(mode: Int, first: Int, count: Int) = FakeGl.drawArrays(mode, first, count)
    @JvmStatic fun glDrawElements(mode: Int, count: Int, type: Int, offset: Int) = FakeGl.drawElements(mode, count, type, offset)
}
