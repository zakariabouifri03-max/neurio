// JVM test stub for android.util.Log.
@file:Suppress("unused")

package android.util

object Log {
    @JvmStatic fun v(tag: String, msg: String): Int = println("V/$tag: $msg").let { 0 }
    @JvmStatic fun d(tag: String, msg: String): Int = println("D/$tag: $msg").let { 0 }
    @JvmStatic fun i(tag: String, msg: String): Int = println("I/$tag: $msg").let { 0 }
    @JvmStatic fun w(tag: String, msg: String): Int = println("W/$tag: $msg").let { 0 }
    @JvmStatic fun e(tag: String, msg: String): Int = System.err.println("E/$tag: $msg").let { 0 }
    @JvmStatic fun w(tag: String, msg: String, tr: Throwable): Int = System.err.println("W/$tag: $msg $tr").let { 0 }
    @JvmStatic fun e(tag: String, msg: String, tr: Throwable): Int =
        System.err.println("E/$tag: $msg").also { tr.printStackTrace(System.err) }.let { 0 }
}
