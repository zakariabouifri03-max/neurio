package com.zakariavr.vrcore.workspace

/**
 * Minimal JSON reader/writer (pure Kotlin — no org.json, so the code also runs
 * in plain-JVM unit tests). Supports objects, arrays, strings, numbers,
 * booleans and null — everything ZAKARIA VR needs to persist layouts/settings.
 */
object MiniJson {

    sealed class Value {
        data class Obj(val fields: LinkedHashMap<String, Value>) : Value()
        data class Arr(val items: MutableList<Value>) : Value()
        data class Str(val value: String) : Value()
        data class Num(val value: Double) : Value()
        data class Bool(val value: Boolean) : Value()
        object Null : Value()

        fun obj(): Obj = this as? Obj ?: error("not an object: $this")
        fun arr(): Arr = this as? Arr ?: error("not an array: $this")
        fun str(): String = (this as? Str)?.value ?: error("not a string: $this")
        fun num(): Double = (this as? Num)?.value ?: error("not a number: $this")
        fun float(): Float = num().toFloat()
        fun int(): Int = num().toInt()
        fun bool(): Boolean = (this as? Bool)?.value ?: error("not a bool: $this")
        fun optStr(def: String = ""): String = (this as? Str)?.value ?: def
        fun optFloat(def: Float): Float = (this as? Num)?.value?.toFloat() ?: def
        fun optInt(def: Int): Int = (this as? Num)?.value?.toInt() ?: def
        fun optBool(def: Boolean): Boolean = (this as? Bool)?.value ?: def
    }

    // ---------------------------------------------------------------- write

    fun write(value: Value): String = StringBuilder().also { write(value, it) }.toString()

    private fun write(value: Value, sb: StringBuilder) {
        when (value) {
            is Value.Obj -> {
                sb.append('{')
                var first = true
                for ((k, v) in value.fields) {
                    if (!first) sb.append(',')
                    first = false
                    writeString(k, sb); sb.append(':'); write(v, sb)
                }
                sb.append('}')
            }
            is Value.Arr -> {
                sb.append('[')
                for ((i, v) in value.items.withIndex()) {
                    if (i > 0) sb.append(',')
                    write(v, sb)
                }
                sb.append(']')
            }
            is Value.Str -> writeString(value.value, sb)
            is Value.Num -> {
                val d = value.value
                if (d == Math.floor(d) && kotlin.math.abs(d) < 9e15) {
                    sb.append(d.toLong().toString())
                } else {
                    sb.append(d.toString())
                }
            }
            is Value.Bool -> sb.append(if (value.value) "true" else "false")
            Value.Null -> sb.append("null")
        }
    }

    private fun writeString(s: String, sb: StringBuilder) {
        sb.append('"')
        for (c in s) {
            when (c) {
                '"' -> sb.append("\\\"")
                '\\' -> sb.append("\\\\")
                '\n' -> sb.append("\\n")
                '\r' -> sb.append("\\r")
                '\t' -> sb.append("\\t")
                else -> if (c < ' ') sb.append("\\u%04x".format(c.code)) else sb.append(c)
            }
        }
        sb.append('"')
    }

    // Convenience builders -------------------------------------------------

    fun obj(vararg pairs: Pair<String, Value>): Value.Obj =
        Value.Obj(LinkedHashMap<String, Value>().apply { pairs.forEach { put(it.first, it.second) } })

    fun arr(vararg items: Value): Value.Arr = Value.Arr(items.toMutableList())
    fun str(s: String): Value.Str = Value.Str(s)
    fun num(n: Number): Value.Num = Value.Num(n.toDouble())
    fun bool(b: Boolean): Value.Bool = Value.Bool(b)

    // ----------------------------------------------------------------- read

    fun parse(text: String): Value {
        val p = Parser(text)
        val v = p.parseValue()
        p.skipWs()
        require(p.eof()) { "trailing data at ${p.pos}" }
        return v
    }

    private class Parser(private val s: String) {
        var pos = 0

        fun eof(): Boolean = pos >= s.length

        fun skipWs() {
            while (pos < s.length && s[pos].isWhitespace()) pos++
        }

        fun peek(): Char {
            skipWs()
            require(!eof()) { "unexpected end of input" }
            return s[pos]
        }

        fun parseValue(): Value = when (peek()) {
            '{' -> parseObject()
            '[' -> parseArray()
            '"' -> Value.Str(parseString())
            't' -> literal("true", Value.Bool(true))
            'f' -> literal("false", Value.Bool(false))
            'n' -> literal("null", Value.Null)
            else -> parseNumber()
        }

        private fun literal(lit: String, v: Value): Value {
            require(s.startsWith(lit, pos)) { "bad literal at $pos" }
            pos += lit.length
            return v
        }

        private fun parseObject(): Value.Obj {
            expect('{')
            val fields = LinkedHashMap<String, Value>()
            if (peek() == '}') { pos++; return Value.Obj(fields) }
            while (true) {
                val key = parseString()
                expect(':')
                fields[key] = parseValue()
                when (peek()) {
                    ',' -> pos++
                    '}' -> { pos++; return Value.Obj(fields) }
                    else -> throw IllegalArgumentException("expected , or } at $pos")
                }
            }
        }

        private fun parseArray(): Value.Arr {
            expect('[')
            val items = mutableListOf<Value>()
            if (peek() == ']') { pos++; return Value.Arr(items) }
            while (true) {
                items.add(parseValue())
                when (peek()) {
                    ',' -> pos++
                    ']' -> { pos++; return Value.Arr(items) }
                    else -> throw IllegalArgumentException("expected , or ] at $pos")
                }
            }
        }

        private fun parseString(): String {
            expect('"')
            val sb = StringBuilder()
            while (true) {
                require(!eof()) { "unterminated string" }
                val c = s[pos++]
                when (c) {
                    '"' -> return sb.toString()
                    '\\' -> {
                        val e = s[pos++]
                        when (e) {
                            '"' -> sb.append('"')
                            '\\' -> sb.append('\\')
                            '/' -> sb.append('/')
                            'n' -> sb.append('\n')
                            'r' -> sb.append('\r')
                            't' -> sb.append('\t')
                            'b' -> sb.append('\b')
                            'f' -> sb.append(0x0C.toChar())
                            'u' -> {
                                val hex = s.substring(pos, pos + 4)
                                pos += 4
                                sb.append(hex.toInt(16).toChar())
                            }
                            else -> throw IllegalArgumentException("bad escape")
                        }
                    }
                    else -> sb.append(c)
                }
            }
        }

        private fun parseNumber(): Value.Num {
            val start = pos
            while (pos < s.length && (s[pos].isDigit() || s[pos] in "-+.eE")) pos++
            return Value.Num(s.substring(start, pos).toDouble())
        }

        private fun expect(c: Char) {
            require(peek() == c) { "expected '$c' at $pos" }
            pos++
        }
    }
}
