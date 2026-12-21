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
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.banban.aireply.R
import com.banban.aireply.ai.AiEngine
import com.banban.aireply.ai.Personality
import com.banban.aireply.ai.ReplyContext
import com.banban.aireply.ai.ReplyLength
import com.banban.aireply.ai.ResponseLanguage
import com.banban.aireply.ui.components.BanBanCard
import com.banban.aireply.ui.components.BanBanTextField
import com.banban.aireply.ui.components.PillChip
import com.banban.aireply.ui.components.SectionTitle
import com.banban.aireply.ui.components.SwitchRow
import com.banban.aireply.ui.components.TagChip
import com.banban.aireply.ui.components.intentLabel
import com.banban.aireply.ui.theme.BanBanColors
import com.banban.aireply.viewmodel.BanBanViewModel

private val PREVIEW_SAMPLES = listOf(
    "How much does this cost?",
    "بشحال هادا؟",
    "C'est combien avec la livraison ?",
    "This bag is beautiful 😍",
    "bghit ntalab daba"
)

@Composable
fun AiSettingsScreen(viewModel: BanBanViewModel) {
    val settings by viewModel.settings.collectAsState()

    val personalities = listOf(
        Personality.FRIENDLY to (R.string.personality_friendly to R.string.personality_friendly_desc),
        Personality.PROFESSIONAL to (R.string.personality_professional to R.string.personality_professional_desc),
        Personality.FUNNY to (R.string.personality_funny to R.string.personality_funny_desc),
        Personality.SALES to (R.string.personality_sales to R.string.personality_sales_desc)
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Text(stringResource(R.string.ai_title), style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(16.dp))

        SectionTitle(stringResource(R.string.ai_personality))
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            personalities.chunked(2).forEach { pair ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                    pair.forEach { (personality, labels) ->
                        val selected = settings.personality == personality
                        BanBanCard(
                            modifier = Modifier.weight(1f),
                            onClick = { viewModel.setPersonality(personality) }
                        ) {
                            Text(
                                if (selected) "●" else "○",
                                color = if (selected) BanBanColors.AccentGreen else BanBanColors.TextSecondary,
                                fontWeight = FontWeight.Bold
                            )
                            Text(stringResource(labels.first), style = MaterialTheme.typography.titleMedium)
                            Text(stringResource(labels.second), style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                    if (pair.size == 1) Spacer(Modifier.weight(1f))
                }
            }
        }

        Spacer(Modifier.height(18.dp))
        SectionTitle(stringResource(R.string.reply_length))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PillChip(stringResource(R.string.length_short), settings.replyLength == ReplyLength.SHORT) {
                viewModel.setReplyLength(ReplyLength.SHORT)
            }
            PillChip(stringResource(R.string.length_detailed), settings.replyLength == ReplyLength.DETAILED) {
                viewModel.setReplyLength(ReplyLength.DETAILED)
            }
        }

        Spacer(Modifier.height(18.dp))
        SectionTitle(stringResource(R.string.response_language))
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.horizontalScroll(rememberScrollState())
        ) {
            PillChip(stringResource(R.string.lang_auto), settings.responseLanguage == ResponseLanguage.AUTO) {
                viewModel.setResponseLanguage(ResponseLanguage.AUTO)
            }
            PillChip(stringResource(R.string.lang_en), settings.responseLanguage == ResponseLanguage.ENGLISH) {
                viewModel.setResponseLanguage(ResponseLanguage.ENGLISH)
            }
            PillChip(stringResource(R.string.lang_fr), settings.responseLanguage == ResponseLanguage.FRENCH) {
                viewModel.setResponseLanguage(ResponseLanguage.FRENCH)
            }
            PillChip(stringResource(R.string.lang_ar), settings.responseLanguage == ResponseLanguage.ARABIC) {
                viewModel.setResponseLanguage(ResponseLanguage.ARABIC)
            }
            PillChip(stringResource(R.string.lang_darija), settings.responseLanguage == ResponseLanguage.DARIJA) {
                viewModel.setResponseLanguage(ResponseLanguage.DARIJA)
            }
        }

        Spacer(Modifier.height(14.dp))
        BanBanCard {
            SwitchRow(
                title = stringResource(R.string.use_emoji),
                checked = settings.useEmoji,
                onCheckedChange = viewModel::setUseEmoji
            )
        }

        Spacer(Modifier.height(18.dp))
        SectionTitle(stringResource(R.string.store_name))
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            BanBanTextField(
                value = settings.storeName,
                onValueChange = viewModel::setStoreName,
                label = stringResource(R.string.store_name),
                hint = stringResource(R.string.store_name_hint)
            )
            BanBanTextField(
                value = settings.productName,
                onValueChange = viewModel::setProductName,
                label = stringResource(R.string.product_name),
                hint = stringResource(R.string.product_name_hint)
            )
            BanBanTextField(
                value = settings.priceInfo,
                onValueChange = viewModel::setPriceInfo,
                label = stringResource(R.string.price_info),
                hint = stringResource(R.string.price_info_hint)
            )
            BanBanTextField(
                value = settings.signature,
                onValueChange = viewModel::setSignature,
                label = stringResource(R.string.signature),
                hint = stringResource(R.string.signature_hint)
            )
        }

        Spacer(Modifier.height(20.dp))
        SectionTitle(stringResource(R.string.ai_preview_title))
        Text(stringResource(R.string.ai_preview_subtitle), style = MaterialTheme.typography.bodyMedium)
        Spacer(Modifier.height(10.dp))

        val previewContext = remember(settings) {
            ReplyContext(
                personality = settings.personality,
                length = settings.replyLength,
                preferredLanguage = settings.responseLanguage,
                storeName = settings.storeName,
                productName = settings.productName,
                priceInfo = settings.priceInfo,
                signature = settings.signature,
                useEmoji = settings.useEmoji
            )
        }
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            PREVIEW_SAMPLES.forEach { sample ->
                val analysis = remember(sample) { AiEngine.analyze(sample) }
                val reply = remember(sample, previewContext) {
                    AiEngine.generateReply(sample, previewContext, analysis)
                }
                BanBanCard {
                    Text(sample, style = MaterialTheme.typography.bodyLarge)
                    Spacer(Modifier.height(6.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        TagChip(intentLabel(analysis.intent.code), BanBanColors.AccentPink)
                        TagChip(analysis.language.displayName, BanBanColors.Primary)
                    }
                    if (reply != null) {
                        Spacer(Modifier.height(8.dp))
                        Text(reply.text, style = MaterialTheme.typography.bodyMedium, color = BanBanColors.TextPrimary)
                    }
                }
            }
        }
        Spacer(Modifier.height(24.dp))
    }
}
