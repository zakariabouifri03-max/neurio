package com.banban.aireply.ui.screens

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
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.banban.aireply.R
import com.banban.aireply.ui.components.BanBanCard
import com.banban.aireply.ui.components.BanBanTextField
import com.banban.aireply.ui.components.EmptyState
import com.banban.aireply.ui.components.GhostButton
import com.banban.aireply.ui.components.GradientButton
import com.banban.aireply.ui.components.PillChip
import com.banban.aireply.ui.components.SectionTitle
import com.banban.aireply.ui.components.SwitchRow
import com.banban.aireply.ui.components.TagChip
import com.banban.aireply.ui.theme.BanBanColors
import com.banban.aireply.viewmodel.BanBanViewModel

@Composable
fun AutoReplySettingsScreen(viewModel: BanBanViewModel) {
    val settings by viewModel.settings.collectAsState()
    val rules by viewModel.keywordRules.collectAsState()
    var showAddDialog by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Text(stringResource(R.string.autoreply_title), style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(16.dp))

        BanBanCard {
            SwitchRow(
                title = stringResource(R.string.autoreply_master),
                description = stringResource(R.string.autoreply_master_desc),
                checked = settings.autoReplyEnabled,
                onCheckedChange = viewModel::setAutoReplyEnabled
            )
            SwitchRow(
                title = stringResource(R.string.manual_approval),
                description = stringResource(R.string.manual_approval_desc),
                checked = settings.manualApproval,
                onCheckedChange = viewModel::setManualApproval
            )
            SwitchRow(
                title = stringResource(R.string.spam_protection),
                description = stringResource(R.string.spam_protection_desc),
                checked = settings.spamProtection,
                onCheckedChange = viewModel::setSpamProtection
            )
            SwitchRow(
                title = stringResource(R.string.notify_new),
                description = stringResource(R.string.notify_new_desc),
                checked = settings.notifyOnNewComment,
                onCheckedChange = viewModel::setNotifyOnNewComment
            )
        }

        Spacer(Modifier.height(16.dp))
        BanBanCard {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.delay_title), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                Text("${settings.delaySeconds} ${stringResource(R.string.seconds_unit)}", fontWeight = FontWeight.Bold, color = BanBanColors.Primary)
            }
            Slider(
                value = settings.delaySeconds.toFloat(),
                onValueChange = { viewModel.setDelaySeconds(it.toInt()) },
                valueRange = 0f..120f,
                steps = 23,
                colors = SliderDefaults.colors(
                    thumbColor = BanBanColors.Primary,
                    activeTrackColor = BanBanColors.Primary,
                    inactiveTrackColor = BanBanColors.SurfaceSoft
                )
            )
            Text(stringResource(R.string.delay_hint), style = MaterialTheme.typography.bodyMedium)

            Spacer(Modifier.height(16.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.dedupe_title), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                Text("${settings.dedupeWindowMinutes} ${stringResource(R.string.minutes_unit)}", fontWeight = FontWeight.Bold, color = BanBanColors.Primary)
            }
            Slider(
                value = settings.dedupeWindowMinutes.toFloat(),
                onValueChange = { viewModel.setDedupeWindowMinutes(it.toInt()) },
                valueRange = 5f..1440f,
                steps = 27,
                colors = SliderDefaults.colors(
                    thumbColor = BanBanColors.Primary,
                    activeTrackColor = BanBanColors.Primary,
                    inactiveTrackColor = BanBanColors.SurfaceSoft
                )
            )
            Text(stringResource(R.string.dedupe_hint), style = MaterialTheme.typography.bodyMedium)
        }

        Spacer(Modifier.height(20.dp))
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
            Text(
                stringResource(R.string.keyword_rules_title),
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.weight(1f)
            )
            GhostButton(text = stringResource(R.string.add_rule), onClick = { showAddDialog = true })
        }
        Text(stringResource(R.string.keyword_rules_desc), style = MaterialTheme.typography.bodyMedium)
        Spacer(Modifier.height(10.dp))

        if (rules.isEmpty()) {
            EmptyState(stringResource(R.string.no_rules))
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                rules.forEach { rule ->
                    BanBanCard {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                "“${rule.keyword}”",
                                style = MaterialTheme.typography.titleMedium,
                                modifier = Modifier.weight(1f)
                            )
                            TagChip(
                                if (rule.platform == "ALL") stringResource(R.string.platform_all) else rule.platform,
                                BanBanColors.Primary
                            )
                        }
                        Spacer(Modifier.height(6.dp))
                        Text(rule.reply, style = MaterialTheme.typography.bodyMedium, color = BanBanColors.TextPrimary)
                        Spacer(Modifier.height(8.dp))
                        Row {
                            SwitchRow(
                                title = if (rule.enabled) stringResource(R.string.enabled_label) else stringResource(R.string.disabled_label),
                                checked = rule.enabled,
                                onCheckedChange = { viewModel.toggleKeywordRule(rule) }
                            )
                        }
                        Spacer(Modifier.height(8.dp))
                        GhostButton(
                            text = stringResource(R.string.delete),
                            onClick = { viewModel.deleteKeywordRule(rule.id) }
                        )
                    }
                }
            }
        }
        Spacer(Modifier.height(24.dp))
    }

    if (showAddDialog) {
        AddKeywordDialog(
            onDismiss = { showAddDialog = false },
            onAdd = { keyword, reply, platform ->
                viewModel.addKeywordRule(keyword, reply, platform)
                showAddDialog = false
            }
        )
    }
}

@Composable
private fun AddKeywordDialog(
    onDismiss: () -> Unit,
    onAdd: (String, String, String) -> Unit
) {
    var keyword by remember { mutableStateOf("") }
    var reply by remember { mutableStateOf("") }
    var platformChoice by remember { mutableIntStateOf(0) } // 0 all, 1 IG, 2 FB
    val platforms = listOf("ALL", "instagram", "facebook")

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = BanBanColors.SurfaceRaised,
        title = { Text(stringResource(R.string.add_rule), color = BanBanColors.TextPrimary) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                BanBanTextField(value = keyword, onValueChange = { keyword = it }, label = stringResource(R.string.keyword_label))
                BanBanTextField(
                    value = reply, onValueChange = { reply = it },
                    label = stringResource(R.string.reply_label),
                    singleLine = false, minLines = 2
                )
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    modifier = Modifier.horizontalScroll(rememberScrollState())
                ) {
                    PillChip(stringResource(R.string.platform_all), platformChoice == 0) { platformChoice = 0 }
                    PillChip("Instagram", platformChoice == 1) { platformChoice = 1 }
                    PillChip("Facebook", platformChoice == 2) { platformChoice = 2 }
                }
            }
        },
        confirmButton = {
            GradientButton(
                text = stringResource(R.string.add_rule),
                onClick = { if (keyword.isNotBlank() && reply.isNotBlank()) onAdd(keyword, reply, platforms[platformChoice]) },
                enabled = keyword.isNotBlank() && reply.isNotBlank()
            )
        },
        dismissButton = {
            GhostButton(text = stringResource(R.string.cancel), onClick = onDismiss)
        }
    )
}
