package zvakaria.gl

import android.graphics.Bitmap
import java.nio.Buffer
import java.nio.FloatBuffer
import java.nio.ShortBuffer

/**
 * Software GLES2.0 stand-in for JVM tests.
 *
 * Records enough state to *execute* the real StereoRenderer draw path and
 * rasterizes triangles (flat/interpolated vertex colour or solid texture)
 * into per-framebuffer float RGB buffers. The test asserts that the default
 * framebuffer — what the user would see — actually contains a lit scene.
 *
 * Not a complete GL: only the subset used by vrcore's renderer.
 */
object FakeGl {

    // ------------------------------------------------------------------ state
    class Program {
        var vsId = 0
        var fsId = 0
        var linked = false
        val attribLoc = HashMap<String, Int>()
        val attribSize = HashMap<Int, Int>()          // loc -> component count
        val uniformLoc = HashMap<String, Int>()
        val uMat4 = HashMap<Int, FloatArray>()
        val u1f = HashMap<Int, Float>()
        val u1i = HashMap<Int, Int>()
        val u4f = HashMap<Int, FloatArray>()
    }

    class Tex {
        var w = 0
        var h = 0
        var argb: Int = 0xFFFFFFFF.toInt()
        var pixels: FloatArray? = null                 // rgb triplets, row0 = bottom
    }

    class Buf {
        var floats: FloatArray = FloatArray(0)
        var shorts: ShortArray = ShortArray(0)
    }

    class Attrib {
        var buf = 0
        var size = 0
        var stride = 0
        var offset = 0
        var enabled = false
    }

    private var nextId = 1
    val programs = HashMap<Int, Program>()
    private val shaders = HashMap<Int, String>()
    private val shaderTypes = HashMap<Int, Int>()
    private val programShaders = HashMap<Int, MutableList<Int>>()
    val buffers = HashMap<Int, Buf>()
    val textures = HashMap<Int, Tex>()
    private val framebuffers = HashMap<Int, Int>()     // fb -> tex
    private val attribs = HashMap<Int, Attrib>()       // loc -> state (global, GL-style)
    private var boundArrayBuf = 0
    private var boundElemBuf = 0
    private var boundTex2D = 0
    private var boundFb = 0
    private var currentProgram = 0

    var vpX = 0; var vpY = 0; var vpW = 0; var vpH = 0
    private var scissorOn = false
    private var scX = 0; var scY = 0; var scW = 0; var scH = 0
    private var clearR = 0f; private var clearG = 0f; private var clearB = 0f

    var defaultW = 0; var defaultH = 0
    var defaultPx: FloatArray = FloatArray(0)

    val errors = ArrayList<Int>()
    var drawCalls = 0
    var triangles = 0
    var points = 0

    fun reset() {
        nextId = 1
        programs.clear(); shaders.clear(); shaderTypes.clear(); programShaders.clear()
        buffers.clear(); textures.clear(); framebuffers.clear(); attribs.clear()
        boundArrayBuf = 0; boundElemBuf = 0; boundTex2D = 0; boundFb = 0; currentProgram = 0
        vpX = 0; vpY = 0; vpW = 0; vpH = 0
        scissorOn = false
        clearR = 0f; clearG = 0f; clearB = 0f
        defaultW = 0; defaultH = 0; defaultPx = FloatArray(0)
        errors.clear(); drawCalls = 0; triangles = 0; points = 0
    }

    // ------------------------------------------------------------- diagnostics
    fun getError(): Int = if (errors.isEmpty()) 0 else errors.removeAt(0)

    fun getString(name: Int): String? = when (name) {
        0x1F01 -> "FakeGL soft-raster"      // GL_RENDERER
        0x1F00 -> "zvakaria-jvm"            // GL_VENDOR
        0x1F02 -> "OpenGL ES2.0 (fake)"     // GL_VERSION
        else -> null
    }

    private fun record(err: Int) {
        if (err !in errors) errors.add(err)
    }

    // ---------------------------------------------------------------- shaders
    fun createShader(type: Int): Int = nextId++.also { shaderTypes[it] = type }

    fun shaderSource(shader: Int, source: String) {
        shaders[shader] = source
    }

    fun compileShader(shader: Int) = Unit // compile always succeeds

    fun getShaderiv(shader: Int, pname: Int, params: IntArray, offset: Int) {
        if (pname == 0x8B81) params[offset] = 1 // GL_COMPILE_STATUS
    }

    fun getShaderInfoLog(shader: Int): String = ""

    fun createProgram(): Int = nextId++.also {
        programs[it] = Program()
        programShaders[it] = mutableListOf()
    }

    fun attachShader(program: Int, shader: Int) {
        programShaders[program]?.add(shader)
    }

    fun linkProgram(program: Int) {
        val p = programs[program] ?: return
        val src = programShaders[program]?.mapNotNull { shaders[it] } ?: return
        val vs = src.firstOrNull { it.contains("attribute") || it.contains("gl_Position") } ?: src.firstOrNull() ?: ""
        val fs = src.firstOrNull { it !== vs } ?: ""
        p.vsId = vs.hashCode()
        // attributes (vertex shader only)
        val attrRe = Regex("""attribute\s+(?:highp\s+|mediump\s+|lowp\s+)?vec(\d)\s+(\w+)\s*;""")
        var loc = 0
        for (m in attrRe.findAll(vs)) {
            val size = m.groupValues[1].toInt()
            val name = m.groupValues[2]
            p.attribLoc[name] = loc
            p.attribSize[loc] = size
            loc++
        }
        // uniforms (either stage)
        val uniRe = Regex("""uniform\s+(?:highp\s+|mediump\s+|lowp\s+)?(?:mat4|vec[234]|float|int|sampler2D)\s+(\w+)\s*;""")
        var uloc = 0
        for (src2 in listOf(vs, fs)) {
            for (m in uniRe.findAll(src2)) {
                val name = m.groupValues[1]
                if (!p.uniformLoc.containsKey(name)) p.uniformLoc[name] = uloc++
            }
        }
        p.linked = true
    }

    fun getProgramiv(program: Int, pname: Int, params: IntArray, offset: Int) {
        if (pname == 0x8B82) params[offset] = if (programs[program]?.linked == true) 1 else 0 // GL_LINK_STATUS
    }

    fun getProgramInfoLog(program: Int): String = ""

    fun deleteShader(shader: Int) {
        shaders.remove(shader); shaderTypes.remove(shader)
    }

    fun deleteProgram(program: Int) {
        programs.remove(program); programShaders.remove(program)
    }

    fun useProgram(program: Int) {
        currentProgram = program
    }

    fun getUniformLocation(program: Int, name: String): Int = programs[program]?.uniformLoc?.get(name) ?: -1

    fun getAttribLocation(program: Int, name: String): Int = programs[program]?.attribLoc?.get(name) ?: -1

    fun uniformMatrix4fv(location: Int, count: Int, transpose: Boolean, value: FloatArray, offset: Int) {
        if (location < 0) return
        val p = programs[currentProgram] ?: return
        p.uMat4[location] = value.copyOfRange(offset, offset + 16)
    }

    fun uniform1f(location: Int, x: Float) {
        if (location < 0) return
        programs[currentProgram]?.u1f?.put(location, x)
    }

    fun uniform1i(location: Int, x: Int) {
        if (location < 0) return
        programs[currentProgram]?.u1i?.put(location, x)
    }

    fun uniform4f(location: Int, x: Float, y: Float, z: Float, w: Float) {
        if (location < 0) return
        programs[currentProgram]?.u4f?.put(location, floatArrayOf(x, y, z, w))
    }

    // ----------------------------------------------------------------- buffers
    fun genBuffers(n: Int, out: IntArray, offset: Int) {
        for (i in 0 until n) {
            val id = nextId++
            buffers[id] = Buf()
            out[offset + i] = id
        }
    }

    fun bindBuffer(target: Int, buffer: Int) {
        when (target) {
            0x8892 -> boundArrayBuf = buffer // GL_ARRAY_BUFFER
            0x8893 -> boundElemBuf = buffer  // GL_ELEMENT_ARRAY_BUFFER
        }
    }

    fun bufferData(target: Int, size: Int, data: Buffer?, usage: Int) {
        val id = when (target) {
            0x8892 -> boundArrayBuf
            0x8893 -> boundElemBuf
            else -> return
        }
        val buf = buffers[id] ?: return
        when (data) {
            is FloatBuffer -> {
                val arr = FloatArray(data.remaining())
                data.duplicate().get(arr)
                buf.floats = arr
            }
            is ShortBuffer -> {
                val arr = ShortArray(data.remaining())
                data.duplicate().get(arr)
                buf.shorts = arr
            }
            else -> buf.floats = FloatArray(size / 4)
        }
    }

    fun deleteBuffers(n: Int, ids: IntArray, offset: Int) {
        for (i in 0 until n) buffers.remove(ids[offset + i])
    }

    fun enableVertexAttribArray(index: Int) {
        if (index < 0) { record(0x0501); return }
        attribs.getOrPut(index) { Attrib() }.enabled = true
    }

    fun disableVertexAttribArray(index: Int) {
        if (index < 0) { record(0x0501); return }
        attribs.getOrPut(index) { Attrib() }.enabled = false
    }

    fun vertexAttribPointer(index: Int, size: Int, type: Int, normalized: Boolean, stride: Int, offset: Int) {
        if (index < 0) { record(0x0501); return }
        val a = attribs.getOrPut(index) { Attrib() }
        a.buf = boundArrayBuf
        a.size = size
        a.stride = stride
        a.offset = offset
    }

    // ---------------------------------------------------------------- textures
    fun genTextures(n: Int, out: IntArray, offset: Int) {
        for (i in 0 until n) {
            val id = nextId++
            textures[id] = Tex()
            out[offset + i] = id
        }
    }

    fun bindTexture(target: Int, texture: Int) {
        if (target == 0x0DE1) boundTex2D = texture // GL_TEXTURE_2D
    }

    fun texParameteri(target: Int, pname: Int, param: Int) = Unit

    fun activeTexture(texture: Int) = Unit

    fun deleteTextures(n: Int, ids: IntArray, offset: Int) {
        for (i in 0 until n) textures.remove(ids[offset + i])
    }

    fun texImage2D(
        target: Int, level: Int, internalformat: Int, width: Int, height: Int,
        border: Int, format: Int, type: Int, pixels: Buffer?,
    ) {
        val tex = textures[boundTex2D] ?: return
        tex.w = width
        tex.h = height
        tex.pixels = FloatArray(width * height * 3) // allocated (empty) colour attachment
    }

    /** GLUtils.texImage2D path: upload a bitmap as a solid colour (test-friendly). */
    fun uploadBitmap(bitmap: Bitmap) {
        val tex = textures[boundTex2D] ?: return
        tex.w = bitmap.width
        tex.h = bitmap.height
        tex.argb = bitmap.argb
        tex.pixels = null // sampled via argb
    }

    // ------------------------------------------------------- framebuffer/renderbuffer
    fun genFramebuffers(n: Int, out: IntArray, offset: Int) {
        for (i in 0 until n) {
            val id = nextId++
            out[offset + i] = id
        }
    }

    fun bindFramebuffer(target: Int, framebuffer: Int) {
        if (target == 0x8D40) boundFb = framebuffer
    }

    fun framebufferTexture2D(target: Int, attachment: Int, textarget: Int, texture: Int, level: Int) {
        framebuffers[boundFb] = texture
    }

    fun framebufferRenderbuffer(target: Int, attachment: Int, rbt: Int, rb: Int) = Unit

    fun checkFramebufferStatus(target: Int): Int =
        if (boundFb != 0 && framebuffers.containsKey(boundFb)) 0x8CD5 else 0x8CD5

    fun deleteFramebuffers(n: Int, ids: IntArray, offset: Int) {
        for (i in 0 until n) framebuffers.remove(ids[offset + i])
    }

    fun genRenderbuffers(n: Int, out: IntArray, offset: Int) {
        for (i in 0 until n) out[offset + i] = nextId++
    }

    fun bindRenderbuffer(target: Int, renderbuffer: Int) = Unit
    fun renderbufferStorage(target: Int, internalformat: Int, width: Int, height: Int) = Unit
    fun deleteRenderbuffers(n: Int, ids: IntArray, offset: Int) = Unit

    // ------------------------------------------------------------ frame control
    fun viewport(x: Int, y: Int, w: Int, h: Int) {
        vpX = x; vpY = y; vpW = w; vpH = h
        if (boundFb == 0 && (defaultW != w || defaultH != h)) {
            defaultW = w; defaultH = h
            defaultPx = FloatArray(w * h * 3)
        }
    }

    fun clearColor(r: Float, g: Float, b: Float, a: Float) {
        clearR = r; clearG = g; clearB = b
    }

    fun clear(mask: Int) {
        val t = target() ?: return
        val (px, w, h) = t
        var i = 0
        while (i < px.size) {
            px[i] = clearR; px[i + 1] = clearG; px[i + 2] = clearB
            i += 3
        }
    }

    fun enable(cap: Int) {
        if (cap == 0x0C11) scissorOn = true // GL_SCISSOR_TEST
    }

    fun disable(cap: Int) {
        if (cap == 0x0C11) scissorOn = false
    }

    fun depthFunc(func: Int) = Unit

    fun scissor(x: Int, y: Int, w: Int, h: Int) {
        scX = x; scY = y; scW = w; scH = h
    }

    // ------------------------------------------------------------------- draws
    fun drawArrays(mode: Int, first: Int, count: Int) {
        when (mode) {
            0x0004 -> { // GL_TRIANGLES
                var i = 0
                while (i + 2 < count) {
                    rasterTri(first + i, first + i + 1, first + i + 2, null)
                    i += 3
                }
            }
            0x0000 -> { // GL_POINTS
                for (i in 0 until count) {
                    rasterPoint(first + i)
                    points++
                }
            }
        }
        drawCalls++
    }

    fun drawElements(mode: Int, count: Int, type: Int, offset: Int) {
        if (mode != 0x0004) return
        val buf = buffers[boundElemBuf] ?: return
        val idx = buf.shorts
        val base = offset / 2
        var i = 0
        while (i + 2 < count) {
            rasterTri(
                idx[base + i].toInt() and 0xFFFF,
                idx[base + i + 1].toInt() and 0xFFFF,
                idx[base + i + 2].toInt() and 0xFFFF,
                null,
            )
            i += 3
        }
        drawCalls++
    }

    // --------------------------------------------------------------- rasterizer
    private fun target(): Triple<FloatArray, Int, Int>? {
        return if (boundFb == 0) {
            if (defaultPx.isEmpty()) null else Triple(defaultPx, defaultW, defaultH)
        } else {
            val texId = framebuffers[boundFb] ?: return null
            val tex = textures[texId] ?: return null
            if (tex.pixels == null) {
                if (tex.w <= 0 || tex.h <= 0) return null
                tex.pixels = FloatArray(tex.w * tex.h * 3)
            }
            Triple(tex.pixels!!, tex.w, tex.h)
        }
    }

    private fun fetch(a: Attrib?, index: Int, comps: Int, out: FloatArray) {
        out[0] = 0f; out[1] = 0f; out[2] = 0f; out[3] = 1f
        if (a == null || !a.enabled || a.buf == 0) return
        val data = buffers[a.buf]?.floats ?: return
        val strideFloats = (if (a.stride == 0) a.size * 4 else a.stride) / 4
        val base = a.offset / 4 + index * strideFloats
        for (i in 0 until comps) {
            val v = base + i
            if (v in data.indices) out[i] = data[v]
        }
    }

    private fun mvpMul(m: FloatArray, x: Float, y: Float, z: Float): FloatArray {
        val w = m[3] * x + m[7] * y + m[11] * z + m[15]
        val cx = m[0] * x + m[4] * y + m[8] * z + m[12]
        val cy = m[1] * x + m[5] * y + m[9] * z + m[13]
        val cz = m[2] * x + m[6] * y + m[10] * z + m[14]
        return floatArrayOf(cx, cy, cz, w)
    }

    /** Per-vertex payload after shading. */
    private class Vtx {
        var sx = 0f; var sy = 0f
        var r = 0f; var g = 0f; var b = 0f
        var u = 0f; var v = 0f
        var ok = false
    }

    private fun prepare(index: Int, useColor: Boolean, useUv: Boolean, posComps: Int, out: Vtx) {
        val p = programs[currentProgram] ?: return
        val aPosLoc = p.attribLoc["aPos"] ?: return
        val posBuf = FloatArray(4)
        fetch(attribs[aPosLoc], index, posComps, posBuf)
        val clip = if (posComps == 3) {
            val m = p.uMat4[p.uniformLoc["uMvp"] ?: -1]
            if (m != null) mvpMul(m, posBuf[0], posBuf[1], posBuf[2])
            else floatArrayOf(posBuf[0], posBuf[1], posBuf[2], 1f)
        } else {
            floatArrayOf(posBuf[0], posBuf[1], 0f, 1f)
        }
        val w = clip[3]
        if (!w.isFinite() || w <= 1e-4f) { out.ok = false; return }
        val ndcX = clip[0] / w
        val ndcY = clip[1] / w
        if (!ndcX.isFinite() || !ndcY.isFinite()) { out.ok = false; return }
        out.sx = vpX + (ndcX + 1f) * 0.5f * vpW
        out.sy = vpY + (ndcY + 1f) * 0.5f * vpH
        if (useColor) {
            val loc = p.attribLoc["aColor"] ?: -1
            val c = FloatArray(4)
            fetch(if (loc >= 0) attribs[loc] else null, index, 3, c)
            out.r = c[0]; out.g = c[1]; out.b = c[2]
        }
        if (useUv) {
            val loc = p.attribLoc["aUv"] ?: -1
            val t = FloatArray(4)
            fetch(if (loc >= 0) attribs[loc] else null, index, 2, t)
            out.u = t[0]; out.v = t[1]
        }
        out.ok = true
    }

    private fun sampleTexture(tex: Tex, u: Float, v: Float, out: FloatArray) {
        val px = tex.pixels
        if (px != null && tex.w > 0 && tex.h > 0) {
            val cx = (u.coerceIn(0f, 1f) * (tex.w - 1)).toInt()
            val cy = (v.coerceIn(0f, 1f) * (tex.h - 1)).toInt()
            val i = (cy * tex.w + cx) * 3
            out[0] = px[i]; out[1] = px[i + 1]; out[2] = px[i + 2]
        } else {
            out[0] = ((tex.argb shr 16) and 0xFF) / 255f
            out[1] = ((tex.argb shr 8) and 0xFF) / 255f
            out[2] = (tex.argb and 0xFF) / 255f
        }
    }

    private fun rasterTri(i0: Int, i1: Int, i2: Int, ignored: Int?) {
        val p = programs[currentProgram] ?: return
        val posComps = p.attribSize[p.attribLoc["aPos"] ?: return] ?: return
        val useColor = p.attribLoc.containsKey("aColor")
        val useUv = p.attribLoc.containsKey("aUv")
        val v0 = Vtx(); val v1 = Vtx(); val v2 = Vtx()
        prepare(i0, useColor, useUv, posComps, v0)
        prepare(i1, useColor, useUv, posComps, v1)
        prepare(i2, useColor, useUv, posComps, v2)
        if (!v0.ok || !v1.ok || !v2.ok) return

        val t = target() ?: return
        val (px, tw, th) = t

        // clip against viewport (and scissor when enabled)
        val minX = maxOf(vpX, if (scissorOn) scX else 0, 0)
        val maxX = minOf(vpX + vpW, if (scissorOn) scX + scW else tw, tw)
        val minY = maxOf(vpY, if (scissorOn) scY else 0, 0)
        val maxY = minOf(vpY + vpH, if (scissorOn) scY + scH else th, th)
        if (minX >= maxX || minY >= maxY) return

        val area = (v1.sx - v0.sx) * (v2.sy - v0.sy) - (v2.sx - v0.sx) * (v1.sy - v0.sy)
        if (kotlin.math.abs(area) < 1e-6f) return // degenerate

        val bx0 = maxOf(minX, kotlin.math.floor(minOf(v0.sx, v1.sx, v2.sx)).toInt())
        val bx1 = minOf(maxX, kotlin.math.ceil(maxOf(v0.sx, v1.sx, v2.sx)).toInt())
        val by0 = maxOf(minY, kotlin.math.floor(minOf(v0.sy, v1.sy, v2.sy)).toInt())
        val by1 = minOf(maxY, kotlin.math.ceil(maxOf(v0.sy, v1.sy, v2.sy)).toInt())

        val sampler = if (useUv) textures[boundTex2D] else null
        // The panel distortion pass must be scissored to the eye's half;
        // drawing the fullscreen warp quad unsissored means one eye
        // overwrites the other on the whole panel.
        if (useUv && sampler != null && framebuffers.containsValue(boundTex2D) && !scissorOn) {
            record(0x9999)
        }
        val bright = if (useUv) (p.u1f[p.uniformLoc["uBright"] ?: -1] ?: 1f) else 1f
        val smp = FloatArray(3)

        var py = by0
        while (py < by1) {
            var pxI = bx0
            while (pxI < bx1) {
                val cx = pxI + 0.5f
                val cy = py + 0.5f
                val w0 = ((v1.sx - v0.sx) * (cy - v0.sy) - (cx - v0.sx) * (v1.sy - v0.sy)) / area
                val w1 = ((v2.sx - v1.sx) * (cy - v1.sy) - (cx - v1.sx) * (v2.sy - v1.sy)) / area
                val w2 = 1f - w0 - w1
                // barycentric (edge functions above give weights for opposite verts)
                if (w0 >= -1e-4f && w1 >= -1e-4f && w2 >= -1e-4f) {
                    val b0 = w1 // weight of v0
                    val b1 = w2 // weight of v1
                    val b2 = w0 // weight of v2
                    var fr: Float; var fg: Float; var fb: Float
                    if (useUv && sampler != null) {
                        val u = v0.u * b0 + v1.u * b1 + v2.u * b2
                        val v = v0.v * b0 + v1.v * b1 + v2.v * b2
                        sampleTexture(sampler, u, v, smp)
                        fr = smp[0] * bright; fg = smp[1] * bright; fb = smp[2] * bright
                    } else {
                        fr = v0.r * b0 + v1.r * b1 + v2.r * b2
                        fg = v0.g * b0 + v1.g * b1 + v2.g * b2
                        fb = v0.b * b0 + v1.b * b1 + v2.b * b2
                    }
                    if (fr.isFinite() && fg.isFinite() && fb.isFinite()) {
                        val idx = (py * tw + pxI) * 3
                        px[idx] = fr; px[idx + 1] = fg; px[idx + 2] = fb
                    }
                }
                pxI++
            }
            py++
        }
        triangles++
    }

    private fun rasterPoint(index: Int) {
        val p = programs[currentProgram] ?: return
        val posComps = p.attribSize[p.attribLoc["aPos"] ?: return] ?: return
        val useColor = p.attribLoc.containsKey("aColor")
        val v = Vtx()
        prepare(index, useColor, false, posComps, v)
        if (!v.ok) return
        val t = target() ?: return
        val (px, tw, th) = t
        val xi = v.sx.toInt()
        val yi = v.sy.toInt()
        if (xi in 0 until tw && yi in 0 until th) {
            val i = (yi * tw + xi) * 3
            px[i] = v.r; px[i + 1] = v.g; px[i + 2] = v.b
        }
    }
}
