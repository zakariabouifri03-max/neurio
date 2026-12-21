package com.banban.aireply.ui.screens

import android.widget.Toast
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animateIntAsState
import androidx.compose.animation.fadeIn
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.banban.aireply.R
import com.banban.aireply.ai.AiEngine
import com.banban.aireply.ai.Platform
import com.banban.aireply.data.db.ReplyRecordEntity
import com.banban.aireply.data.db.ReplyStatus
import com.banban.aireply.ui.components.BanBanCard
import com.banban.aireply.ui.components.BanBanTextField
import com.banban.aireply.ui.components.BrandMark
import com.banban.aireply.ui.components.EditReplyDialog
import com.banban.aireply.ui.components.EmptyState
import com.banban.aireply.ui.components.GhostButton
import com.banban.aireply.ui.components.GradientButton
import com.banban.aireply.ui.components.PillChip
import com.banban.aireply.ui.components.ReplyRecordCard
import com.banban.aireply.ui.components.SectionTitle
import com.banban.aireply.ui.components.StatTile
import com.banban.aireply.ui.components.SwitchRow
import com.banban.aireply.ui.components.TagChip
import com.banban.aireply.ui.components.intentLabel
import com.banban.aireply.ui.components.languageLabel
import com.banban.aireply.ui.theme.BanBanColors
import com.banban.aireply.viewmodel.BanBanViewModel
import java.util.Calendar

private val SAMPLE_COMMENTS = listOf(
    "How much does this cost?",
    "بشحال هادا؟ واش كاين التوصيل؟",
    "C'est combien avec la livraison ?",
    "bghit ntalab, chhal taman dialo?",
    "This is so beautiful 😍",
    "I want to order one, how do I pay?"
)

@Composable
fun DashboardScreen(
    viewModel: BanBanViewModel,
    onOpenAnalytics: () -> Unit,
    onOpenAutoReply: () -> Unit,
    onOpenAccount: () -> Unit
) {
    val settings by viewModel.settings.collectAsState()
    val all by viewModel.allReplies.collectAsState()
    val pending by viewModel.pendingReplies.collectAsState()
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current

    var editingRecord by remember { mutableStateOf<ReplyRecordEntity?>(null) }
    var testComment by remember { mutableStateOf("") }
    var testAuthor by remember { mutableStateOf("") }
    var testPlatform by remember { mutableStateOf(Platform.INSTAGRAM) }
    var preview by remember { mutableStateOf<com.banban.aireply.ai.GeneratedReply?>(null) }
    var previewComment by remember { mutableStateOf("") }

    val todayStart = remember {
        Calendar.getInstance().apply {
            set(Calendar.HOUR_OF_DAY, 0); set(Calendar.MINUTE, 0)
            set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0)
        }.timeInMillis
    }
    val todayCount = all.count { it.createdAt >= todayStart }
    val sentCount = all.count { it.status == ReplyStatus.SENT.code }
    val spamCount = all.count { it.status == ReplyStatus.BLOCKED_SPAM.code }

    val animatedToday by animateIntAsState(todayCount)
    val animatedPending by animateIntAsState(pending.size)
    val animatedSent by animateIntAsState(sentCount)
    val animatedSpam by animateIntAsState(spamCount)

    fun copyText(text: String) {
        clipboard.setText(AnnotatedString(text))
        Toast.makeText(context, context.getString(R.string.copied), Toast.LENGTH_SHORT).show()
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            BrandMark(48)
            Spacer(Modifier.height(0.dp))
            Column(modifier = Modifier.padding(start = 12.dp)) {
                Text(
                    settings.accountName.ifBlank { stringResource(R.string.home_greeting) },
                    style = MaterialTheme.typography.titleLarge
                )
                Text("BanBan AI Auto Reply", style = MaterialTheme.typography.bodyMedium)
            }
        }

        Spacer(Modifier.height(18.dp))

        BanBanCard {
            SwitchRow(
                title = stringResource(R.string.auto_reply_master),
                description = stringResource(R.string.manual_approval_desc),
                checked = settings.autoReplyEnabled,
                onCheckedChange = viewModel::setAutoReplyEnabled
            )
            SwitchRow(
                title = stringResource(R.string.manual_approval),
                checked = settings.manualApproval,
                onCheckedChange = viewModel::setManualApproval
            )
        }

        Spacer(Modifier.height(14.dp))

        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            StatTile(stringResource(R.string.stat_today), animatedToday, BanBanColors.Primary, Modifier.weight(1f))
            StatTile(stringResource(R.string.stat_pending), animatedPending, BanBanColors.AccentAmber, Modifier.weight(1f))
        }
        Spacer(Modifier.height(10.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            StatTile(stringResource(R.string.stat_sent), animatedSent, BanBanColors.AccentGreen, Modifier.weight(1f))
            StatTile(stringResource(R.string.stat_spam), animatedSpam, BanBanColors.AccentRed, Modifier.weight(1f))
        }

        Spacer(Modifier.height(16.dp))
        SectionTitle(stringResource(R.string.quick_links))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            ShortcutCard(stringResource(R.string.link_analytics), "📊", Modifier.weight(1f), onOpenAnalytics)
            ShortcutCard(stringResource(R.string.link_autoreply), "⚡", Modifier.weight(1f), onOpenAutoReply)
            ShortcutCard(stringResource(R.string.link_account), "👤", Modifier.weight(1f), onOpenAccount)
        }

        Spacer(Modifier.height(20.dp))
        SectionTitle(stringResource(R.string.pending_title))
        if (pending.isEmpty()) {
            EmptyState(stringResource(R.string.no_pending))
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                pending.take(5).forEach { record ->
                    ReplyRecordCard(
                        record = record,
                        onApprove = { viewModel.approve(record.id) },
                        onReject = { viewModel.reject(record.id) },
                        onDelete = { viewModel.deleteRecord(record.id) },
                        onCopy = ::copyText,
                        onEdit = { editingRecord = record }
                    )
                }
            }
        }

        Spacer(Modifier.height(20.dp))
        SectionTitle(stringResource(R.string.quick_test_title))
        BanBanCard {
            Text(stringResource(R.string.quick_test_subtitle), style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(12.dp))
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.horizontalScroll(rememberScrollState())
            ) {
                PillChip("Instagram", testPlatform == Platform.INSTAGRAM) { testPlatform = Platform.INSTAGRAM }
                PillChip("Facebook", testPlatform == Platform.FACEBOOK) { testPlatform = Platform.FACEBOOK }
                PillChip(stringResource(R.string.source_manual), testPlatform == Platform.MANUAL) { testPlatform = Platform.MANUAL }
            }
            Spacer(Modifier.height(12.dp))
            BanBanTextField(
                value = testAuthor,
                onValueChange = { testAuthor = it },
                label = stringResource(R.string.author_hint)
            )
            Spacer(Modifier.height(10.dp))
            BanBanTextField(
                value = testComment,
                onValueChange = { testComment = it; preview = null },
                label = stringResource(R.string.quick_test_title),
                hint = stringResource(R.string.quick_test_hint),
                singleLine = false,
                minLines = 2
            )
            Spacer(Modifier.height(10.dp))
            Text(stringResource(R.string.sample_title), style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(6.dp))
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.horizontalScroll(rememberScrollState())
            ) {
                SAMPLE_COMMENTS.forEach { sample ->
                    PillChip(sample.take(28) + if (sample.length > 28) "…" else "", testComment == sample) {
                        testComment = sample; preview = null
                    }
                }
            }
            Spacer(Modifier.height(14.dp))
            GradientButton(
                text = stringResource(R.string.generate_reply),
                onClick = {
                    if (testComment.isNotBlank()) {
                        preview = viewModel.generatePreview(testComment, testAuthor, testPlatform)
                        previewComment = testComment
                        if (preview == null && AiEngine.isSpam(testComment)) {
                            Toast.makeText(context, context.getString(R.string.status_spam), Toast.LENGTH_SHORT).show()
                        }
                    }
                },
                enabled = testComment.isNotBlank()
            )

            AnimatedVisibility(
                visible = preview != null,
                enter = fadeIn() + slideInVertically()
            ) {
                val p = preview
                if (p != null) {
                    Spacer(Modifier.height(14.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            TagChip(
                                "${stringResource(R.string.detected_intent)}: ${intentLabel(p.intent.code)}",
                                BanBanColors.AccentPink
                            )
                            TagChip(
                                "${stringResource(R.string.detected_language)}: ${languageLabel(p.language.code)}",
                                BanBanColors.Primary
                            )
                        }
                        if (p.isSpamBlocked) {
                            Text(stringResource(R.string.status_spam), color = BanBanColors.AccentRed)
                        } else {
                            BanBanCard {
                                Text(p.text, style = MaterialTheme.typography.bodyLarge)
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                GhostButton(
                                    text = stringResource(R.string.copy),
                                    onClick = { copyText(p.text) },
                                    modifier = Modifier.weight(1f)
                                )
                                GradientButton(
                                    text = stringResource(R.string.queue_reply),
                                    onClick = {
                                        viewModel.processManual(testPlatform, testAuthor, previewComment.ifBlank { testComment })
                                        preview = null
                                    },
                                    modifier = Modifier.weight(1.4f)
                                )
                            }
                        }
                    }
                }
            }
        }

        Spacer(Modifier.height(20.dp))
        SectionTitle(stringResource(R.string.recent_activity))
        if (all.isEmpty()) {
            EmptyState(stringResource(R.string.empty_history))
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                all.take(6).forEach { record ->
                    ReplyRecordCard(
                        record = record,
                        showActions = false,
                        onCopy = ::copyText
                    )
                }
            }
        }
        Spacer(Modifier.height(24.dp))
    }

    editingRecord?.let { record ->
        EditReplyDialog(
            initialText = record.replyText,
            onDismiss = { editingRecord = null },
            onSave = { newText ->
                viewModel.updateReplyText(record.id, newText)
                editingRecord = null
            }
        )
    }
}

@Composable
private fun ShortcutCard(title: String, icon: String, modifier: Modifier, onClick: () -> Unit) {
    BanBanCard(modifier = modifier, onClick = onClick) {
        Text(icon, fontSize = 22.sp)
        Spacer(Modifier.height(6.dp))
        Text(title, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
    }
}
