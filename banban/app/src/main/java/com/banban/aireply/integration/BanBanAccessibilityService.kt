package com.banban.aireply.integration

import android.accessibilityservice.AccessibilityService
import android.os.Bundle
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import com.banban.aireply.ai.Platform

/**
 * User-authorized AccessibilityService for Instagram/Facebook.
 *
 * Responsibilities (best-effort, UI-dependent):
 *  - Snapshot the visible texts of the social apps so the user can verify
 *    what BanBan can see (Platform screens -> "Visible now").
 *  - Assisted sending: locate the comment box in the *currently open* social
 *    app, type the approved reply, and tap a clearly-labelled send/post
 *    button when one exists.
 *
 * Limits (by design and by platform reality): layouts change, content may be
 * obfuscated, and Android forbids background interaction with other apps.
 * When the heuristics fail, [trySendReply] returns false and the user can
 * paste the reply from History. BanBan never pretends otherwise.
 */
class BanBanAccessibilityService : AccessibilityService() {

    @Volatile
    private var lastSnapshotAt = 0L

    override fun onInterrupt() = Unit

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        val service = instance ?: return
        if (service !== this) return
        val pkg = event?.packageName?.toString() ?: return
        if (pkg != Platform.INSTAGRAM.packageName && pkg != Platform.FACEBOOK.packageName) return

        val now = System.currentTimeMillis()
        if (now - lastSnapshotAt < 1500L) return // throttle event floods
        lastSnapshotAt = now

        val root = rootInActiveWindow ?: return
        val texts = ArrayList<String>()
        collectTexts(root, texts, depth = 0)
        AccessibilityBridge.onVisibleTexts(texts.take(40))
        runCatching { root.recycle() }
    }

    private fun collectTexts(node: AccessibilityNodeInfo, out: MutableList<String>, depth: Int) {
        if (depth > 14 || out.size >= 80) return
        val text = node.text?.toString()?.trim()
        if (!text.isNullOrEmpty()) out.add(text)
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            collectTexts(child, out, depth + 1)
            runCatching { child.recycle() }
        }
    }

    /**
     * Tries to type [replyText] into the visible comment field of the active
     * Instagram/Facebook window and tap send. Returns true only when both
     * the text entry and the send tap happened.
     */
    fun trySendReply(replyText: String): Boolean {
        val root = rootInActiveWindow ?: return false
        return try {
            val editor = findCommentEditor(root) ?: return false
            val focused = runCatching {
                editor.performAction(
                    AccessibilityNodeInfo.ACTION_FOCUS
                )
            }.getOrDefault(false)
            if (!focused) return false

            val args = Bundle().apply {
                putCharSequence(
                    AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,
                    replyText
                )
            }
            val typed = runCatching {
                editor.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
            }.getOrDefault(false)
            if (!typed) return false

            val sendButton = findSendButton(root)
            if (sendButton != null) {
                runCatching { sendButton.performAction(AccessibilityNodeInfo.ACTION_CLICK) }
                    .getOrDefault(false)
            } else {
                false
            }
        } finally {
            runCatching { root.recycle() }
        }
    }

    private fun findCommentEditor(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        var best: AccessibilityNodeInfo? = null
        var bestScore = -1
        fun visit(node: AccessibilityNodeInfo, depth: Int) {
            if (depth > 16) return
            val isEditable = node.isEditable ||
                node.className?.toString()?.contains("EditText") == true
            if (isEditable) {
                val hints = listOf(
                    node.contentDescription?.toString().orEmpty(),
                    node.text?.toString().orEmpty(),
                    node.viewIdResourceName.orEmpty()
                ).joinToString(" ").lowercase()
                var score = 1
                if (hints.contains("comment") || hints.contains("تعليق") ||
                    hints.contains("répondre") || hints.contains("repondre") ||
                    hints.contains("إضافة") || hints.contains("ajouter")
                ) score += 3
                if (node.isFocused) score += 2
                if (score > bestScore) {
                    bestScore = score
                    best = node
                }
            }
            for (i in 0 until node.childCount) {
                val child = node.getChild(i) ?: continue
                visit(child, depth + 1)
                if (child !== best) runCatching { child.recycle() }
            }
        }
        visit(root, 0)
        return best
    }

    private fun findSendButton(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        val labels = listOf("send", "post", "publish", "إرسال", "نشر", "envoyer", "publier")
        var found: AccessibilityNodeInfo? = null
        fun visit(node: AccessibilityNodeInfo, depth: Int) {
            if (found != null || depth > 16) return
            if (node.isClickable) {
                val label = listOf(
                    node.contentDescription?.toString().orEmpty(),
                    node.text?.toString().orEmpty()
                ).joinToString(" ").lowercase().trim()
                if (labels.any { label == it || label.startsWith("$it ") || label.endsWith(" $it") }) {
                    found = node
                    return
                }
            }
            for (i in 0 until node.childCount) {
                val child = node.getChild(i) ?: continue
                visit(child, depth + 1)
                if (child !== found) runCatching { child.recycle() }
            }
        }
        visit(root, 0)
        return found
    }

    companion object {
        @Volatile
        var instance: BanBanAccessibilityService? = null
            private set
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onDestroy() {
        if (instance === this) instance = null
        super.onDestroy()
    }
}
