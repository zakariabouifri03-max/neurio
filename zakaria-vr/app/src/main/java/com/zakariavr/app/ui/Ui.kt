package com.zakariavr.app.ui

import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.Space
import android.widget.TextView

/**
 * Tiny styling toolkit for the ZAKARIA VR dark/futuristic UI built with
 * framework widgets only (no AndroidX — this build environment has no access
 * to Google's Maven repository, see docs/ARCHITECTURE.md).
 */
object Ui {

    const val BG = 0xFF05070C.toInt()
    const val PANEL = 0xFF0B1020.toInt()
    const val PANEL_STROKE = 0xFF1D2A44.toInt()
    const val ACCENT = 0xFF00E5FF.toInt()
    const val ACCENT_DIM = 0xFF0091A8.toInt()
    const val TEXT = 0xFFE8F4FF.toInt()
    const val TEXT_DIM = 0xFF7C8FA8.toInt()
    const val DANGER = 0xFFFF4D6D.toInt()
    const val OK = 0xFF2CE59A.toInt()

    fun dp(v: Int, ctx: android.content.Context): Int =
        (v * ctx.resources.displayMetrics.density).toInt()

    fun label(ctx: android.content.Context, text: String, sizeSp: Int = 14, color: Int = TEXT): TextView {
        val t = TextView(ctx)
        t.text = text
        t.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, sizeSp.toFloat())
        t.setTextColor(color)
        t.setPadding(0, 0, 0, dp(4, ctx))
        return t
    }

    fun title(ctx: android.content.Context, text: String): TextView {
        val t = TextView(ctx)
        t.text = text
        t.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 22f)
        t.setTextColor(ACCENT)
        t.typeface = Typeface.create("sans-serif-medium", Typeface.BOLD)
        t.letterSpacing = 0.12f
        t.setPadding(0, 0, 0, dp(10, ctx))
        return t
    }

    fun card(ctx: android.content.Context): LinearLayout {
        val ll = LinearLayout(ctx)
        ll.orientation = LinearLayout.VERTICAL
        val bg = GradientDrawable()
        bg.setColor(PANEL)
        bg.cornerRadius = dp(10, ctx).toFloat()
        bg.setStroke(dp(1, ctx), PANEL_STROKE)
        ll.background = bg
        ll.setPadding(dp(16, ctx), dp(14, ctx), dp(16, ctx), dp(14, ctx))
        val lp = LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT,
        )
        lp.bottomMargin = dp(10, ctx)
        ll.layoutParams = lp
        return ll
    }

    fun button(
        ctx: android.content.Context,
        text: String,
        accent: Boolean = true,
        onClick: () -> Unit,
    ): Button {
        val b = Button(ctx)
        b.text = text
        b.setAllCaps(false)
        b.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14f)
        b.setTextColor(if (accent) Color.BLACK else TEXT)
        val bg = GradientDrawable()
        bg.cornerRadius = dp(8, ctx).toFloat()
        if (accent) {
            bg.setColor(ACCENT)
        } else {
            bg.setColor(PANEL)
            bg.setStroke(dp(1, ctx), PANEL_STROKE)
        }
        b.background = bg
        b.setPadding(dp(14, ctx), dp(8, ctx), dp(14, ctx), dp(8, ctx))
        b.setOnClickListener { onClick() }
        return b
    }

    fun hRow(ctx: android.content.Context, vararg views: View): LinearLayout {
        val row = LinearLayout(ctx)
        row.orientation = LinearLayout.HORIZONTAL
        row.gravity = Gravity.CENTER_VERTICAL
        for (v in views) row.addView(v)
        return row
    }

    /** Labelled slider returning its SeekBar; [onChanged] gets 0..1000. */
    fun slider(
        ctx: android.content.Context,
        text: String,
        progress: Int,
        onChanged: (Int) -> Unit,
    ): LinearLayout {
        val wrap = LinearLayout(ctx)
        wrap.orientation = LinearLayout.VERTICAL
        val cap = label(ctx, text, 13, TEXT_DIM)
        val bar = SeekBar(ctx)
        bar.max = 1000
        bar.progress = progress
        bar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(sb: SeekBar?, p: Int, fromUser: Boolean) = onChanged(p)
            override fun onStartTrackingTouch(sb: SeekBar?) = Unit
            override fun onStopTrackingTouch(sb: SeekBar?) = Unit
        })
        wrap.addView(cap)
        wrap.addView(bar)
        val lp = LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT,
        )
        lp.bottomMargin = dp(8, ctx)
        wrap.layoutParams = lp
        return wrap
    }

    fun space(ctx: android.content.Context, h: Int): Space {
        val s = Space(ctx)
        s.layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, h)
        return s
    }

    fun scrollable(ctx: android.content.Context): android.widget.ScrollView {
        val sv = android.widget.ScrollView(ctx)
        sv.isFillViewport = true
        val pad = dp(16, ctx)
        sv.setPadding(pad, pad, pad, pad)
        sv.setBackgroundColor(BG)
        return sv
    }

    fun vlist(ctx: android.content.Context): LinearLayout {
        val ll = LinearLayout(ctx)
        ll.orientation = LinearLayout.VERTICAL
        return ll
    }
}
