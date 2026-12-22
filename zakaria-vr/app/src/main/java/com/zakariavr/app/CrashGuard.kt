package com.zakariavr.app

import android.app.Activity
import android.app.Application
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.text.TextUtils
import android.util.Log
import android.util.TypedValue
import android.view.View
import android.widget.ScrollView
import android.widget.TextView
import java.io.File

/**
 * Crash visibility guard.
 *
 * Any uncaught exception (main thread, GL thread, sensors, …) is:
 *  1. written to logcat (`ZvCrash`) and to `zakaria-vr-crash.txt` in the
 *     app's files dir / external files dir,
 *  2. rendered **on screen** (red-on-black stack trace) when it happens on
 *     the main thread or when an activity explicitly asks for it — so a
 *     remote user can simply screenshot the error instead of reporting
 *     "the app closes by itself".
 */
object CrashGuard {

    private const val TAG = "ZvCrash"
    private const val FILE_NAME = "zakaria-vr-crash.txt"

    @Volatile
    private var installed = false

    @Volatile
    var lastActivity: Activity? = null
        private set

    fun install(app: Application) {
        if (installed) return
        installed = true
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, error ->
            try {
                record(thread, error)
            } catch (_: Throwable) {
            }
            try {
                // any thread (main, GL, sensors…) → render on screen
                showOnMainThread(error)
            } catch (_: Throwable) {
            }
            previous?.uncaughtException(thread, error)
                ?: android.os.Process.killProcess(android.os.Process.myPid())
        }
    }

    fun track(activity: Activity) {
        lastActivity = activity
    }

    private fun record(thread: Thread, error: Throwable) {
        val text = buildString {
            appendLine("${error} (thread=${thread.name})")
            error.stackTrace.take(40).forEach { appendLine("    at $it") }
            error.cause?.let {
                appendLine("caused by: $it")
                it.stackTrace.take(20).forEach { s -> appendLine("    at $s") }
            }
        }
        Log.e(TAG, text)
        val dirs = listOfNotNull(
            lastActivity?.filesDir,
            lastActivity?.cacheDir,
        )
        for (dir in dirs) {
            try {
                File(dir, FILE_NAME).writeText(text)
            } catch (_: Throwable) {
            }
        }
    }

    private fun showOnMainThread(error: Throwable) {
        val activity = lastActivity ?: return
        Handler(Looper.getMainLooper()).post {
            try {
                if (activity.isFinishing || activity.isDestroyed) return@post
                activity.setContentView(errorView(activity, error))
            } catch (_: Throwable) {
            }
        }
    }

    /** Crash file written by the handler — surfaced by MainActivity. */
    fun crashFile(ctx: Context): File = File(ctx.filesDir, FILE_NAME)

    fun readCrash(ctx: Context): String? = try {
        val f = crashFile(ctx)
        if (f.exists()) f.readText() else null
    } catch (_: Throwable) {
        null
    }

    fun clearCrash(ctx: Context) {
        try {
            crashFile(ctx).delete()
        } catch (_: Throwable) {
        }
    }

    /** BRIGHT red-on-white report the user can never mistake for a working view. */
    fun errorView(ctx: Context, error: Throwable): View {
        val scroll = ScrollView(ctx)
        scroll.setBackgroundColor(Color.parseColor("#CC2200"))

        val text = TextView(ctx)
        text.setTextColor(Color.WHITE)
        text.typeface = Typeface.MONOSPACE
        text.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f)
        text.setPadding(dp(ctx, 16), dp(ctx, 16), dp(ctx, 16), dp(ctx, 16))
        text.text = buildString {
            appendLine("ZAKARIA VR — ERROR")
            appendLine("SCREENSHOT THIS RED SCREEN AND SEND IT")
            appendLine("==================")
            appendLine(error.toString())
            appendLine()
            error.stackTrace.take(35).forEach { appendLine("    at $it") }
            error.cause?.let {
                appendLine()
                appendLine("caused by: $it")
                it.stackTrace.take(15).forEach { s -> appendLine("    at $s") }
            }
            appendLine()
            appendLine("Please screenshot this screen.")
            appendLine("(also saved as $FILE_NAME in the app folder)")
        }
        // keep long messages visible
        text.maxLines = 200
        text.ellipsize = null
        text.setTextIsSelectable(true)

        scroll.addView(text)
        return scroll
    }

    private fun dp(ctx: Context, v: Int): Int =
        (v * ctx.resources.displayMetrics.density).toInt()
}
