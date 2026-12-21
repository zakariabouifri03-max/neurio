package com.banban.aireply.ui.screens

import android.widget.Toast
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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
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
import com.banban.aireply.ai.Platform
import com.banban.aireply.data.db.ReplyStatus
import com.banban.aireply.integration.IntegrationManager
import com.banban.aireply.ui.components.BanBanCard
import com.banban.aireply.ui.components.BrandMark
import com.banban.aireply.ui.components.EmptyState
import com.banban.aireply.ui.components.GhostButton
import com.banban.aireply.ui.components.GradientButton
import com.banban.aireply.ui.components.ReplyRecordCard
import com.banban.aireply.ui.components.SectionTitle
import com.banban.aireply.ui.components.StatTile
import com.banban.aireply.ui.components.SwitchRow
import com.banban.aireply.ui.theme.BanBanColors
import com.banban.aireply.viewmodel.BanBanViewModel
import kotlinx.coroutines.delay

@Composable
fun PlatformScreen(platform: Platform, viewModel: BanBanViewModel) {
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current
    val settings by viewModel.settings.collectAsState()
    val all by viewModel.allReplies.collectAsState()
    val accessibilityOn by viewModel.accessibilityEnabled.collectAsState()
    val notificationOn by viewModel.notificationEnabled.collectAsState()
    val visibleTexts by viewModel.visibleTexts.collectAsState()

    var tick by remember { mutableLongStateOf(0L) }
    LaunchedEffect(platform) {
        while (true) {
            viewModel.refreshIntegrationState()
            tick++
            delay(2000)
        }
    }

    val platformRecords = remember(all, platform) { all.filter { it.platform == platform.code } }
    val sent = platformRecords.count { it.status == ReplyStatus.SENT.code }
    val pending = platformRecords.count { it.status == ReplyStatus.PENDING_APPROVAL.code }
    val todayStart = remember {
        java.util.Calendar.getInstance().apply {
            set(java.util.Calendar.HOUR_OF_DAY, 0); set(java.util.Calendar.MINUTE, 0)
            set(java.util.Calendar.SECOND, 0); set(java.util.Calendar.MILLISECOND, 0)
        }.timeInMillis
    }
    val today = platformRecords.count { it.createdAt >= todayStart }
    val appInstalled = remember(platform, tick) {
        IntegrationManager.isAppInstalled(context, platform.packageName)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            BrandMark(44)
            Column(modifier = Modifier.padding(start = 12.dp)) {
                Text(platform.displayName, style = MaterialTheme.typography.titleLarge)
                Text(
                    if (notificationOn || accessibilityOn) stringResource(R.string.connected_ok)
                    else stringResource(R.string.not_connected),
                    color = if (notificationOn || accessibilityOn) BanBanColors.AccentGreen else BanBanColors.AccentAmber,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }

        Spacer(Modifier.height(16.dp))

        BanBanCard {
            SwitchRow(
                title = stringResource(R.string.platform_enabled),
                checked = settings.isPlatformEnabled(platform.code),
                onCheckedChange = { enabled ->
                    if (platform == Platform.INSTAGRAM) viewModel.setInstagramEnabled(enabled)
                    else viewModel.setFacebookEnabled(enabled)
                }
            )
        }

        Spacer(Modifier.height(14.dp))
        SectionTitle(stringResource(R.string.connection_title))
        BanBanCard {
            ConnectionRow(
                title = stringResource(R.string.notification_enable),
                desc = stringResource(R.string.notification_desc),
                enabled = notificationOn,
                buttonText = stringResource(R.string.notification_enable),
                onClick = { IntegrationManager.openNotificationListenerSettings(context) }
            )
            ConnectionRow(
                title = stringResource(R.string.accessibility_enable),
                desc = stringResource(R.string.accessibility_desc),
                enabled = accessibilityOn,
                buttonText = stringResource(R.string.accessibility_enable),
                onClick = { IntegrationManager.openAccessibilitySettings(context) }
            )
            if (!appInstalled) {
                Text(
                    stringResource(R.string.app_not_installed),
                    color = BanBanColors.AccentAmber,
                    style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.padding(top = 8.dp)
                )
            } else {
                Spacer(Modifier.height(10.dp))
                GradientButton(
                    text = stringResource(R.string.open_platform_app),
                    onClick = { IntegrationManager.launchApp(context, platform.packageName) }
                )
            }
        }

        Spacer(Modifier.height(16.dp))
        SectionTitle(stringResource(R.string.platform_stats_title))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            StatTile(stringResource(R.string.stat_today), today, BanBanColors.Primary, Modifier.weight(1f))
            StatTile(stringResource(R.string.stat_sent), sent, BanBanColors.AccentGreen, Modifier.weight(1f))
            StatTile(stringResource(R.string.stat_pending), pending, BanBanColors.AccentAmber, Modifier.weight(1f))
        }

        Spacer(Modifier.height(16.dp))
        SectionTitle(stringResource(R.string.how_detection_title))
        BanBanCard {
            Text(stringResource(R.string.how_detection_body), style = MaterialTheme.typography.bodyMedium)
        }

        Spacer(Modifier.height(16.dp))
        SectionTitle(stringResource(R.string.visible_now_title))
        if (visibleTexts.isEmpty()) {
            EmptyState(stringResource(R.string.visible_now_empty))
        } else {
            BanBanCard {
                visibleTexts.take(12).forEach { text ->
                    Text("• $text", style = MaterialTheme.typography.bodyMedium)
                    Spacer(Modifier.height(4.dp))
                }
            }
        }

        Spacer(Modifier.height(16.dp))
        SectionTitle(stringResource(R.string.recent_activity))
        if (platformRecords.isEmpty()) {
            EmptyState(stringResource(R.string.empty_history))
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                platformRecords.take(8).forEach { record ->
                    ReplyRecordCard(
                        record = record,
                        showActions = record.status == ReplyStatus.PENDING_APPROVAL.code,
                        onApprove = { viewModel.approve(record.id) },
                        onReject = { viewModel.reject(record.id) },
                        onDelete = { viewModel.deleteRecord(record.id) },
                        onCopy = { text ->
                            clipboard.setText(AnnotatedString(text))
                            Toast.makeText(context, context.getString(R.string.copied), Toast.LENGTH_SHORT).show()
                        }
                    )
                }
            }
        }

        Spacer(Modifier.height(16.dp))
        BanBanCard {
            Text(stringResource(R.string.official_api_note), style = MaterialTheme.typography.bodyMedium)
        }
        Spacer(Modifier.height(24.dp))
    }
}

@Composable
private fun ConnectionRow(
    title: String,
    desc: String,
    enabled: Boolean,
    buttonText: String,
    onClick: () -> Unit
) {
    Column(modifier = Modifier.padding(vertical = 8.dp)) {
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            Text(
                if (enabled) "🟢" else "⚪",
                fontSize = 16.sp
            )
            Text(
                title,
                style = MaterialTheme.typography.bodyLarge,
                modifier = Modifier.padding(start = 10.dp)
            )
        }
        Text(desc, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(top = 4.dp))
        if (!enabled) {
            Spacer(Modifier.height(8.dp))
            GhostButton(text = buttonText, onClick = onClick)
        }
    }
}
