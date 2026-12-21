package com.banban.aireply.ui.screens

import android.content.Intent
import android.widget.Toast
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
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import com.banban.aireply.R
import com.banban.aireply.data.db.ReplyRecordEntity
import com.banban.aireply.data.db.ReplyStatus
import com.banban.aireply.ui.components.BanBanTextField
import com.banban.aireply.ui.components.EditReplyDialog
import com.banban.aireply.ui.components.EmptyState
import com.banban.aireply.ui.components.GhostButton
import com.banban.aireply.ui.components.PillChip
import com.banban.aireply.ui.components.ReplyRecordCard
import com.banban.aireply.viewmodel.BanBanViewModel
import java.io.File

@Composable
fun HistoryScreen(viewModel: BanBanViewModel) {
    val all by viewModel.allReplies.collectAsState()
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current

    var query by remember { mutableStateOf("") }
    var filter by remember { mutableStateOf("ALL") } // ALL | PENDING | SENT | SPAM
    var editingRecord by remember { mutableStateOf<ReplyRecordEntity?>(null) }

    val filtered = remember(all, query, filter) {
        all.filter { record ->
            val matchesFilter = when (filter) {
                "PENDING" -> record.status == ReplyStatus.PENDING_APPROVAL.code
                "SENT" -> record.status == ReplyStatus.SENT.code
                "SPAM" -> record.status == ReplyStatus.BLOCKED_SPAM.code
                else -> true
            }
            val matchesQuery = query.isBlank() ||
                record.commentText.contains(query, ignoreCase = true) ||
                record.replyText.contains(query, ignoreCase = true) ||
                record.author.contains(query, ignoreCase = true)
            matchesFilter && matchesQuery
        }
    }

    fun copyText(text: String) {
        clipboard.setText(AnnotatedString(text))
        Toast.makeText(context, context.getString(R.string.copied), Toast.LENGTH_SHORT).show()
    }

    fun exportJson() {
        runCatching {
            val dir = File(context.cacheDir, "exports").apply { mkdirs() }
            val file = File(dir, "banban-export.json").apply {
                writeText(viewModel.exportJson())
            }
            val uri = FileProvider.getUriForFile(
                context, "com.banban.aireply.fileprovider", file
            )
            val intent = Intent(Intent.ACTION_SEND).apply {
                type = "application/json"
                putExtra(Intent.EXTRA_STREAM, uri)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            context.startActivity(Intent.createChooser(intent, context.getString(R.string.export_history)))
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            Text(
                stringResource(R.string.history_title),
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.weight(1f)
            )
            GhostButton(text = stringResource(R.string.export_history), onClick = ::exportJson)
        }
        Spacer(Modifier.height(14.dp))
        BanBanTextField(
            value = query,
            onValueChange = { query = it },
            label = stringResource(R.string.search_label),
            hint = stringResource(R.string.history_search_hint)
        )
        Spacer(Modifier.height(12.dp))
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.horizontalScroll(rememberScrollState())
        ) {
            PillChip(stringResource(R.string.filter_all), filter == "ALL") { filter = "ALL" }
            PillChip(stringResource(R.string.filter_pending), filter == "PENDING") { filter = "PENDING" }
            PillChip(stringResource(R.string.filter_sent), filter == "SENT") { filter = "SENT" }
            PillChip(stringResource(R.string.filter_spam), filter == "SPAM") { filter = "SPAM" }
        }
        Spacer(Modifier.height(16.dp))

        if (filtered.isEmpty()) {
            EmptyState(stringResource(R.string.empty_history))
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                filtered.forEach { record ->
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
