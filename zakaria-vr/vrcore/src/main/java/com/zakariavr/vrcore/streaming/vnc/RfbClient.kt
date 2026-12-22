package com.zakariavr.vrcore.streaming.vnc

import android.graphics.Bitmap
import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.io.DataInputStream
import java.io.IOException
import java.net.InetSocketAddress
import java.net.Socket
import java.util.concurrent.LinkedBlockingQueue
import java.util.zip.Inflater
import javax.crypto.Cipher
import javax.crypto.spec.DESKeySpec
import javax.crypto.spec.SecretKeySpec

/**
 * Real VNC (RFB) client implementing the protocol from the RFB spec
 * (rfbproto — public documentation).
 *
 * Supported: protocol3.3/3.7/3.8 handshakes, None + VNC-AUTH security,
 * Raw / CopyRect / Hextile / ZRLE / DesktopSize / LastRect encodings,
 * pointer & keyboard input, resize handling. Encodings we do not implement
 * (Tight, JPEG, …) are simply never advertised, so conforming servers fall
 * back to the ones above — no fake frames, no stubs.
 *
 * The reader thread decodes into a reusable ARGB bitmap and hands it to
 * [Listener.onFrame]; input methods are safe from any thread.
 */
class RfbClient(
    private val host: String,
    private val port: Int,
    private val password: String,
    private val listener: Listener,
) {

    interface Listener {
        fun onConnected(width: Int, height: Int, name: String)
        /** [frame] is ARGB_8888, full desktop size, owned by the client. */
        fun onFrame(frame: Bitmap)
        fun onDesktopSize(width: Int, height: Int)
        fun onDisconnected(reason: String)
    }

    @Volatile var running = false
        private set

    private var socket: Socket? = null
    private var out: BufferedOutputStream? = null
    private var thread: Thread? = null

    private var fbW = 0
    private var fbH = 0
    // ping-pong bitmaps: the consumer uploads one while we render into the other
    private var frameA: Bitmap? = null
    private var frameB: Bitmap? = null
    private var useA = true
    private var pixels: IntArray = IntArray(0)

    private var lastBg = 0
    private var lastFg = 0xffffff
    private val inflater = Inflater()
    private val zrleBuf = ByteArray(1 shl 20)

    /** Outgoing input events (drained by the reader/writer loop). */
    private val inputQueue = LinkedBlockingQueue<ByteArray>()

    fun connect() {
        if (running) return
        running = true
        thread = Thread({ run() }, "rfb-$host").also { it.start() }
    }

    fun disconnect() {
        running = false
        try {
            socket?.close()
        } catch (_: Exception) {
        }
        thread?.interrupt()
    }

    // ------------------------------------------------------------ input

    fun sendPointer(x: Int, y: Int, buttons: Int) {
        val m = ByteArray(6)
        m[0] = 5                 // PointerEvent
        m[1] = buttons.toByte()
        m[2] = ((x shr 8) and 0xff).toByte()
        m[3] = (x and 0xff).toByte()
        m[4] = ((y shr 8) and 0xff).toByte()
        m[5] = (y and 0xff).toByte()
        inputQueue.offer(m)
    }

    fun sendKey(down: Boolean, keySym: Int) {
        val m = ByteArray(8)
        m[0] = 4                 // KeyEvent
        m[1] = if (down) 1 else 0
        m[4] = ((keySym shr 24) and 0xff).toByte()
        m[5] = ((keySym shr 16) and 0xff).toByte()
        m[6] = ((keySym shr 8) and 0xff).toByte()
        m[7] = (keySym and 0xff).toByte()
        inputQueue.offer(m)
    }

    // ------------------------------------------------------- protocol run

    private fun run() {
        try {
            val s = Socket()
            socket = s
            s.tcpNoDelay = true
            s.connect(InetSocketAddress(host, port), 5000)
            val input = DataInputStream(BufferedInputStream(s.getInputStream(), 1 shl 16))
            val output = BufferedOutputStream(s.getOutputStream(), 8192)
            out = output

            handshake(input, output)
            listener.onConnected(fbW, fbH, "VNC $host:$port")

            // request the encodings we actually implement
            val encs = intArrayOf(0, 1, 5, 16, 221, -224)   // raw, copyrect, hextile, zrle, desktopsize, lastrect
            val se = ByteArray(4 + encs.size * 4)
            se[0] = 2                                        // SetEncodings
            se[2] = ((encs.size shr 8) and 0xff).toByte()
            se[3] = (encs.size and 0xff).toByte()
            for ((i, e) in encs.withIndex()) {
                se[4 + i * 4] = ((e shr 24) and 0xff).toByte()
                se[4 + i * 4 + 1] = ((e shr 16) and 0xff).toByte()
                se[4 + i * 4 + 2] = ((e shr 8) and 0xff).toByte()
                se[4 + i * 4 + 3] = (e and 0xff).toByte()
            }
            synchronized(output) {
                output.write(se)
                output.flush()
            }

            requestUpdate(full = true)

            while (running) {
                drainInput(output)
                val type = input.readUnsignedByte()
                when (type) {
                    0 -> readFramebufferUpdate(input, output)
                    1 -> readColourMapEntries(input)
                    2 -> { /* bell */ }
                    3 -> {
                        val len = readU32(input).toInt()
                        skipFully(input, len)
                    }
                    else -> throw IOException("unknown server message $type")
                }
            }
        } catch (e: Exception) {
            if (running) {
                listener.onDisconnected(e.message ?: e.javaClass.simpleName)
            }
        } finally {
            running = false
            try {
                socket?.close()
            } catch (_: Exception) {
            }
        }
    }

    private fun drainInput(output: BufferedOutputStream) {
        while (true) {
            val msg = inputQueue.poll() ?: break
            synchronized(output) {
                output.write(msg)
                output.flush()
            }
        }
    }

    private fun requestUpdate(full: Boolean) {
        val out2 = out ?: return
        // FramebufferUpdateRequest: type, incremental, x, y, w, h (u16s)
        val req = ByteArray(10)
        req[0] = 2
        req[1] = if (full) 0 else 1
        req[6] = ((fbW shr 8) and 0xff).toByte()
        req[7] = (fbW and 0xff).toByte()
        req[8] = ((fbH shr 8) and 0xff).toByte()
        req[9] = (fbH and 0xff).toByte()
        synchronized(out2) {
            out2.write(req)
            out2.flush()
        }
    }

    // --------------------------------------------------------- handshake

    private fun handshake(input: DataInputStream, output: BufferedOutputStream) {
        val ver = ByteArray(12)
        fully(input, ver)
        val serverVer = String(ver, 0, 12)
        val minor = when {
            serverVer.startsWith("RFB 003.008") -> "003.008"
            serverVer.startsWith("RFB 003.007") -> "003.007"
            serverVer.startsWith("RFB 003.003") -> "003.003"
            else -> throw IOException("unsupported RFB version: $serverVer")
        }
        output.write("RFB $minor\n".toByteArray(Charsets.US_ASCII))
        output.flush()

        if (minor == "003.003") {
            val sec = readU32(input).toInt()
            when (sec) {
                0 -> throw IOException(readReason(input))
                1 -> Unit
                2 -> vncAuth(input, output)
                else -> throw IOException("unsupported security type $sec")
            }
            if (readU32(input).toInt() != 0) throw IOException(readReason(input))
        } else {
            val n = input.readUnsignedByte()
            if (n == 0) throw IOException(readReason(input))
            val types = ByteArray(n)
            fully(input, types)
            val chosen = when {
                1 in types.toList() -> 1
                2 in types.toList() -> 2
                else -> throw IOException("server offers no supported security type: ${types.toList()}")
            }
            output.write(byteArrayOf(chosen.toByte()))
            output.flush()
            if (chosen == 2) vncAuth(input, output)
            val result = readU32(input).toInt()
            if (result != 0) {
                if (minor == "003.008") throw IOException(readReason(input))
                throw IOException("security handshake failed ($result)")
            }
        }
        // ClientInit: shared flag (every protocol version)
        output.write(byteArrayOf(1))
        output.flush()

        // ServerInit
        fbW = input.readUnsignedShort()
        fbH = input.readUnsignedShort()
        val nameLen = readU32(input).toInt()
        val nameBytes = ByteArray(nameLen)
        fully(input, nameBytes)

        allocFramebuffer(fbW, fbH)

        // SetPixelFormat — PIXELFORMAT is16 bytes after type+3 pad:
        // bits-per-pixel, depth, big-endian, true-colour, red-max(u16), green-max(u16),
        // blue-max(u16), red-shift, green-shift, blue-shift, pad3.
        val pf = ByteArray(20)
        pf[0] = 0
        pf[1] = 0; pf[2] = 0; pf[3] = 0
        pf[4] = 32
        pf[5] = 24
        pf[6] = 0        // little-endian
        pf[7] = 1        // true-colour
        pf[8] = 0xFF.toByte(); pf[9] = 0        // red-max255 (u16 LE)
        pf[10] = 0xFF.toByte(); pf[11] = 0      // green-max255
        pf[12] = 0xFF.toByte(); pf[13] = 0      // blue-max255
        pf[14] = 16      // red-shift
        pf[15] = 8       // green-shift
        pf[16] = 0       // blue-shift
        pf[17] = 0; pf[18] = 0; pf[19] = 0
        synchronized(output) {
            output.write(pf)
            output.flush()
        }
    }

    private fun vncAuth(input: DataInputStream, output: BufferedOutputStream) {
        val challenge = ByteArray(16)
        fully(input, challenge)
        val keyBytes = ByteArray(8)
        val pwd = password.toByteArray(Charsets.UTF_8)
        for (i in 0 until 8) {
            val b = if (i < pwd.size) pwd[i] else 0
            keyBytes[i] = reverseBits(b)
        }
        val key = SecretKeySpec(keyBytes, "DES")
        val cipher = Cipher.getInstance("DES/ECB/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key)
        val response = cipher.doFinal(challenge)
        output.write(response)
        output.flush()
        val result = readU32(input).toInt()
        if (result != 0) throw IOException(readReason(input))
    }

    private fun reverseBits(b: Byte): Byte {
        var x = b.toInt() and 0xFF
        var r = 0
        for (i in 0 until 8) {
            r = (r shl 1) or (x and 1)
            x = x shr 1
        }
        return r.toByte()
    }

    // ------------------------------------------------- framebuffer update

    private fun readFramebufferUpdate(input: DataInputStream, output: BufferedOutputStream) {
        input.readUnsignedByte()                 // padding
        val nRects = input.readUnsignedShort()
        var resized = false
        for (i in 0 until nRects) {
            val x = input.readUnsignedShort()
            val y = input.readUnsignedShort()
            val w = input.readUnsignedShort()
            val h = input.readUnsignedShort()
            val enc = readS32(input)
            when (enc) {
                0 -> readRaw(input, x, y, w, h)
                1 -> readCopyRect(input, x, y, w, h)
                5 -> readHextile(input, x, y, w, h)
                16 -> readZrle(input, x, y, w, h)
                221 -> {
                    fbW = w; fbH = h
                    allocFramebuffer(w, h)
                    resized = true
                    listener.onDesktopSize(w, h)
                }
                -224 -> break                    // LastRect: stop reading
                else -> throw IOException("unsupported encoding $enc")
            }
        }
        // publish the decoded pixels through the ping-pong pair
        val bmp = (if (useA) frameA else frameB) ?: return
        bmp.setPixels(pixels, 0, fbW, 0, 0, fbW, fbH)
        useA = !useA
        listener.onFrame(bmp)
        if (!resized) requestUpdate(full = false)
    }

    private fun readColourMapEntries(input: DataInputStream) {
        input.readUnsignedByte()
        val n = input.readUnsignedShort()
        repeat(n) {
            input.readUnsignedShort(); input.readUnsignedShort(); input.readUnsignedShort()
        }
    }

    private fun allocFramebuffer(w: Int, h: Int) {
        if (w <= 0 || h <= 0) return
        fbW = w; fbH = h
        pixels = IntArray(w * h)
        frameA = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        frameB = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
    }

    private fun readRaw(input: DataInputStream, x: Int, y: Int, w: Int, h: Int) {
        val rowBuf = ByteArray(w * 4)
        for (row in 0 until h) {
            fully(input, rowBuf)
            val py = y + row
            if (py !in 0 until fbH) { skipFully(input, 0); continue }
            var px = x
            var bi = 0
            while (bi < rowBuf.size && px < fbW) {
                if (px >= 0) {
                    val b = rowBuf[bi].toInt() and 0xff
                    val g = rowBuf[bi + 1].toInt() and 0xff
                    val r = rowBuf[bi + 2].toInt() and 0xff
                    pixels[py * fbW + px] = 0xFF000000.toInt() or (r shl 16) or (g shl 8) or b
                }
                px++; bi += 4
            }
        }
    }

    private fun readCopyRect(input: DataInputStream, x: Int, y: Int, w: Int, h: Int) {
        val srcX = input.readUnsignedShort()
        val srcY = input.readUnsignedShort()
        // copy row-wise (handles overlap)
        val tmp = IntArray(w)
        for (row in 0 until h) {
            val sy = srcY + row
            val dy = y + row
            if (sy !in 0 until fbH || dy !in 0 until fbH) continue
            System.arraycopy(pixels, sy * fbW + srcX, tmp, 0, w)
            System.arraycopy(tmp, 0, pixels, dy * fbW + x, w)
        }
    }

    private fun readHextile(input: DataInputStream, x: Int, y: Int, w: Int, h: Int) {
        var tx = 0
        while (tx < w) {
            val tw = minOf(16, w - tx)
            var ty = 0
            while (ty < h) {
                val th = minOf(16, h - ty)
                val flags = input.readUnsignedByte()
                if (flags and 1 != 0) {
                    val raw = ByteArray(tw * th * 4)
                    fully(input, raw)
                    blitPixels(raw, x + tx, y + ty, tw, th)
                } else {
                    if (flags and 2 != 0) lastBg = readPixel(input)
                    if (flags and 4 != 0) lastFg = readPixel(input)
                    fillRect(x + tx, y + ty, tw, th, lastBg)
                    if (flags and 8 != 0) {
                        val nSub = input.readUnsignedByte()
                        repeat(nSub) {
                            var fg = lastFg
                            if (flags and 16 != 0) fg = readPixel(input)
                            val xy = input.readUnsignedByte()
                            val wh = input.readUnsignedByte()
                            val sx = x + tx + (xy shr 4)
                            val sy = y + ty + (xy and 0xf)
                            val sw = (wh shr 4) + 1
                            val sh = (wh and 0xf) + 1
                            fillRect(sx, sy, sw, sh, fg)
                        }
                    }
                }
                ty += th
            }
            tx += tw
        }
    }

    private fun readZrle(input: DataInputStream, x: Int, y: Int, w: Int, h: Int) {
        var len = readU32(input).toInt()
        if (len == 0xFFFF) len = readU32(input).toInt()
        else if (len == 0xFFFFFF) throw IOException("ZRLE length too large")
        val comp = ByteArray(len)
        fully(input, comp)
        inflater.setInput(comp)
        var off = 0
        // decompress into zrleBuf (grow if needed)
        var total = 0
        while (!inflater.finished()) {
            if (total >= zrleBuf.size) break
            val n = inflater.inflate(zrleBuf, total, zrleBuf.size - total)
            if (n == 0) {
                if (inflater.needsInput()) break
                if (inflater.needsDictionary()) break
            }
            total += n
        }
        inflater.reset()

        var ty = 0
        while (ty < h) {
            val th = minOf(64, h - ty)
            var tx = 0
            while (tx < w) {
                val tw = minOf(64, w - tx)
                off = ZRLE.decodeTile(zrleBuf, off, total, pixels, fbW, fbH, x + tx, y + ty, tw, th)
                tx += tw
            }
            ty += th
        }
    }

    private fun readPixel(input: DataInputStream): Int {
        val b = input.readUnsignedByte()
        val g = input.readUnsignedByte()
        val r = input.readUnsignedByte()
        input.readUnsignedByte()
        return 0xFF000000.toInt() or (r shl 16) or (g shl 8) or b
    }

    private fun fillRect(x: Int, y: Int, w: Int, h: Int, color: Int) {
        for (row in y until y + h) {
            if (row !in 0 until fbH) continue
            val base = row * fbW
            for (col in x until x + w) {
                if (col in 0 until fbW) pixels[base + col] = color
            }
        }
    }

    private fun setPixel(x: Int, y: Int, color: Int) {
        if (x in 0 until fbW && y in 0 until fbH) pixels[y * fbW + x] = color
    }

    private fun blitPixels(raw: ByteArray, x: Int, y: Int, w: Int, h: Int) {
        var bi = 0
        for (row in 0 until h) {
            val py = y + row
            if (py in 0 until fbH) {
                var px = x
                val base = py * fbW
                while (bi < raw.size && px < x + w) {
                    if (px >= 0 && px < fbW) {
                        val b = raw[bi].toInt() and 0xff
                        val g = raw[bi + 1].toInt() and 0xff
                        val r = raw[bi + 2].toInt() and 0xff
                        pixels[base + px] = 0xFF000000.toInt() or (r shl 16) or (g shl 8) or b
                    }
                    px++; bi += 4
                }
            } else bi += w * 4
        }
    }

    // ------------------------------------------------------------- io util

    private fun fully(input: DataInputStream, buf: ByteArray) {
        var off = 0
        while (off < buf.size) {
            val n = input.read(buf, off, buf.size - off)
            if (n < 0) throw IOException("connection closed")
            off += n
        }
    }

    private fun skipFully(input: DataInputStream, n: Int) {
        var left = n
        while (left > 0) {
            val skipped = input.skipBytes(left)
            if (skipped <= 0) {
                if (input.read() < 0) throw IOException("connection closed")
                left--
            } else left -= skipped
        }
    }

    private fun readU32(input: DataInputStream): Long {
        val b = ByteArray(4)
        fully(input, b)
        return ((b[0].toLong() and 0xff) shl 24) or
            ((b[1].toLong() and 0xff) shl 16) or
            ((b[2].toLong() and 0xff) shl 8) or
            (b[3].toLong() and 0xff)
    }

    private fun readS32(input: DataInputStream): Int = readU32(input).toInt()

    private fun readReason(input: DataInputStream): String {
        val len = readU32(input).toInt()
        val b = ByteArray(len.coerceIn(0, 4096))
        fully(input, b)
        return String(b, Charsets.UTF_8)
    }
}
