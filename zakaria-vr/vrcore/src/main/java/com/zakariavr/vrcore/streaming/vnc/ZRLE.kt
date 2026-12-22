package com.zakariavr.vrcore.streaming.vnc

/**
 * ZRLE rectangle-tile decoder — pure Kotlin (no Android imports) so the
 * protocol logic is unit-testable off-device.
 *
 * Spec: rfbproto.rst §7.8 "ZRLE". One zlib stream per connection (the
 * caller inflates), tiles of up to 64×64 scanned left-to-right,
 * top-to-bottom. Each tile starts with a sub-encoding byte:
 *
 *   bit 7      = RLE flag
 *   bits 0..6  = palette size (0 = none,1 = solid,2..16 = palette)
 *
 * Sub-encodings used here (our pixel format has depth24 → CPIXEL =3 bytes,
 * little-endian true-colour → wire order B,G,R):
 *   0        raw                (count ×3 bytes)
 *   1        solid              (1 CPIXEL)
 *   2..16    packed palette     (palette CPIXELs + MSB-first indices,
 *                                bits1/2/4 per pixel, rows byte-aligned)
 *   128      plain RLE          (CPIXEL + run lengths,255 continues)
 *   130..255 palette RLE        (palette, then indices <128 or runs)
 */
object ZRLE {

    /**
     * Decode one tile into [dest] (row-major, [destW] wide).
     * [x]/[y] are absolute framebuffer coordinates of the tile origin.
     * Returns the number of bytes consumed from [buf].
     */
    fun decodeTile(
        buf: ByteArray,
        start: Int,
        end: Int,
        dest: IntArray,
        destW: Int,
        destH: Int,
        x: Int,
        y: Int,
        tw: Int,
        th: Int,
    ): Int {
        var i = start
        val sub = buf[i].toInt() and 0xff
        i++
        val rle = sub and 0x80 != 0
        val paletteSize = sub and 0x7f
        val count = tw * th

        fun set(px: Int, py: Int, color: Int) {
            if (px in 0 until destW && py in 0 until destH) dest[py * destW + px] = color
        }

        fun fill(tx: Int, ty: Int, w: Int, h: Int, color: Int) {
            for (row in ty until ty + h) {
                if (row !in 0 until destH) continue
                val base = row * destW
                for (col in tx until tx + w) {
                    if (col in 0 until destW) dest[base + col] = color
                }
            }
        }

        fun cpixel(at: Int): Int {
            val b = buf[at].toInt() and 0xff
            val g = buf[at + 1].toInt() and 0xff
            val r = buf[at + 2].toInt() and 0xff
            return 0xFF000000.toInt() or (r shl 16) or (g shl 8) or b
        }

        when {
            paletteSize == 0 && !rle -> {
                // raw pixels
                var p = 0
                while (p < count && i + 3 <= end) {
                    set(x + (p % tw), y + (p / tw), cpixel(i))
                    i += 3; p++
                }
            }

            paletteSize == 1 && !rle -> {
                val c = cpixel(i); i += 3
                fill(x, y, tw, th, c)
            }

            paletteSize in 2..16 && !rle -> {
                val pal = IntArray(paletteSize)
                for (k in 0 until paletteSize) {
                    pal[k] = cpixel(i); i += 3
                }
                val bits = when {
                    paletteSize == 2 -> 1
                    paletteSize <= 4 -> 2
                    else -> 4
                }
                val rowBytes = (tw * bits + 7) / 8
                for (row in 0 until th) {
                    var bitPos = 0
                    for (col in 0 until tw) {
                        val byteIdx = i + row * rowBytes + (bitPos shr 3)
                        if (byteIdx >= end) break
                        val shift = 8 - bits - (bitPos and 7)
                        val idx = (buf[byteIdx].toInt() shr shift) and ((1 shl bits) - 1)
                        if (idx < pal.size) set(x + col, y + row, pal[idx])
                        bitPos += bits
                    }
                }
                i += rowBytes * th
            }

            !rle -> {
                // palette sizes17..127 are not defined by the spec — fall back
                // to raw-style consumption so a hostile server cannot desync us
                var p = 0
                while (p < count && i + 3 <= end) {
                    set(x + (p % tw), y + (p / tw), cpixel(i))
                    i += 3; p++
                }
            }

            paletteSize == 0 -> {
                // plain RLE
                var p = 0
                while (p < count && i + 3 <= end) {
                    val c = cpixel(i); i += 3
                    var run = 1
                    while (i < end) {
                        val b = buf[i].toInt() and 0xff
                        i++
                        run += b
                        if (b != 255) break
                    }
                    repeat(run) {
                        if (p < count) {
                            set(x + (p % tw), y + (p / tw), c)
                            p++
                        }
                    }
                }
            }

            else -> {
                // palette RLE (paletteSize130..255 → palette of sub-128)
                val palSize = paletteSize
                val pal = IntArray(palSize)
                for (k in 0 until palSize) {
                    pal[k] = cpixel(i); i += 3
                }
                var p = 0
                while (p < count && i < end) {
                    var b = buf[i].toInt() and 0xff
                    i++
                    if (b < 128) {
                        if (b < palSize) set(x + (p % tw), y + (p / tw), pal[b])
                        p++
                    } else {
                        val idx = b and 0x7f
                        var run = 1
                        while (i < end) {
                            b = buf[i].toInt() and 0xff
                            i++
                            run += b
                            if (b != 255) break
                        }
                        val color = if (idx < palSize) pal[idx] else 0
                        repeat(run) {
                            if (p < count) {
                                set(x + (p % tw), y + (p / tw), color)
                                p++
                            }
                        }
                    }
                }
            }
        }
        return i
    }
}
