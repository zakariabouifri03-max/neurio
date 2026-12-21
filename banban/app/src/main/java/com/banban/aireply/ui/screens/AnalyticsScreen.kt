package com.banban.aireply.ui.screens

import androidx.compose.foundation.Canvas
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
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.banban.aireply.R
import com.banban.aireply.data.db.ReplyStatus
import com.banban.aireply.ui.components.BanBanCard
import com.banban.aireply.ui.components.EmptyState
import com.banban.aireply.ui.components.FractionBar
import com.banban.aireply.ui.components.SectionTitle
import com.banban.aireply.ui.components.intentLabel
import com.banban.aireply.ui.components.languageLabel
import com.banban.aireply.ui.components.platformLabel
import com.banban.aireply.ui.theme.BanBanColors
import com.banban.aireply.viewmodel.BanBanViewModel
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale

@Composable
fun AnalyticsScreen(viewModel: BanBanViewModel) {
    val all by viewModel.allReplies.collectAsState()
    val context = LocalContext.current

    val dayFormat = remember { SimpleDateFormat("EEE", Locale.getDefault()) }
    val last7 = remember(all) {
        val cal = Calendar.getInstance()
        (6 downTo 0).map { offset ->
            val dayCal = (cal.clone() as Calendar).apply { add(Calendar.DAY_OF_YEAR, -offset) }
            val start = (dayCal.clone() as Calendar).apply {
                set(Calendar.HOUR_OF_DAY, 0); set(Calendar.MINUTE, 0)
                set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0)
            }.timeInMillis
            val end = start + 24 * 60 * 60 * 1000L
            val count = all.count {
                it.createdAt in start until end && it.status == ReplyStatus.SENT.code
            }
            dayFormat.format(dayCal.time) to count
        }
    }

    val total = all.size
    val sent = all.count { it.status == ReplyStatus.SENT.code }
    val avgPerDay = if (last7.isNotEmpty()) last7.sumOf { it.second } / 7.0 else 0.0

    val byIntent = remember(all) { all.groupBy { it.intent }.mapValues { it.value.size } }
    val byLanguage = remember(all) { all.groupBy { it.language }.mapValues { it.value.size } }
    val byPlatform = remember(all) { all.groupBy { it.platform }.mapValues { it.value.size } }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Text(stringResource(R.string.analytics_title), style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(16.dp))

        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            SummaryTile(stringResource(R.string.analytics_total), total, Modifier.weight(1f))
            SummaryTile(stringResource(R.string.analytics_sent), sent, Modifier.weight(1f))
            SummaryTile(
                stringResource(R.string.analytics_avg),
                String.format(Locale.getDefault(), "%.1f", avgPerDay),
                Modifier.weight(1f)
            )
        }

        Spacer(Modifier.height(18.dp))
        SectionTitle(stringResource(R.string.analytics_last7))
        if (all.isEmpty()) {
            EmptyState(stringResource(R.string.analytics_empty))
        } else {
            BanBanCard {
                WeekChart(last7)
            }
        }

        if (all.isNotEmpty()) {
            Spacer(Modifier.height(18.dp))
            SectionTitle(stringResource(R.string.analytics_by_intent))
            BanBanCard {
                val maxIntent = byIntent.values.maxOrNull() ?: 1
                byIntent.entries.sortedByDescending { it.value }.forEach { (code, count) ->
                    FractionBar(intentLabel(code), count, maxIntent, BanBanColors.Primary)
                }
            }

            Spacer(Modifier.height(18.dp))
            SectionTitle(stringResource(R.string.analytics_by_language))
            BanBanCard {
                val maxLang = byLanguage.values.maxOrNull() ?: 1
                byLanguage.entries.sortedByDescending { it.value }.forEach { (code, count) ->
                    FractionBar(languageLabel(code), count, maxLang, BanBanColors.AccentPink)
                }
            }

            Spacer(Modifier.height(18.dp))
            SectionTitle(stringResource(R.string.analytics_by_platform))
            BanBanCard {
                val maxPlatform = byPlatform.values.maxOrNull() ?: 1
                byPlatform.entries.sortedByDescending { it.value }.forEach { (code, count) ->
                    FractionBar(platformLabel(code), count, maxPlatform, BanBanColors.AccentAmber)
                }
            }
        }
        Spacer(Modifier.height(24.dp))
    }
}

@Composable
private fun SummaryTile(label: String, value: Any, modifier: Modifier) {
    BanBanCard(modifier = modifier) {
        Text("$value", fontSize = 22.sp, fontWeight = FontWeight.Black, color = BanBanColors.Primary)
        Text(label, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun WeekChart(days: List<Pair<String, Int>>) {
    val max = (days.maxOfOrNull { it.second } ?: 1).coerceAtLeast(1)
    Column {
        Canvas(
            modifier = Modifier
                .fillMaxWidth()
                .height(150.dp)
        ) {
            val barCount = days.size
            val gap = 14f
            val barWidth = (size.width - gap * (barCount - 1)) / barCount.coerceAtLeast(1)
            days.forEachIndexed { index, (_, count) ->
                val heightRatio = count.toFloat() / max.toFloat()
                val barHeight = (size.height * 0.82f * heightRatio).coerceAtLeast(6f)
                val x = index * (barWidth + gap)
                val y = size.height - barHeight
                drawRoundRect(
                    color = if (count == max) BanBanColors.AccentPink else BanBanColors.Primary,
                    topLeft = Offset(x, y),
                    size = Size(barWidth, barHeight),
                    cornerRadius = CornerRadius(10f, 10f)
                )
            }
        }
        Spacer(Modifier.height(8.dp))
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            days.forEach { (label, count) ->
                Column(horizontalAlignment = androidx.compose.ui.Alignment.CenterHorizontally) {
                    Text(label, style = MaterialTheme.typography.bodyMedium, fontSize = 11.sp)
                    Text("$count", fontWeight = FontWeight.Bold, color = BanBanColors.TextPrimary, fontSize = 12.sp)
                }
            }
        }
    }
}

