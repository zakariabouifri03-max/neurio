package com.banban.aireply.ui.components

import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.banban.aireply.R
import com.banban.aireply.ai.CommentIntent
import com.banban.aireply.data.db.ReplyRecordEntity
import com.banban.aireply.data.db.ReplyStatus
import com.banban.aireply.ui.theme.BanBanColors

@Composable
fun BrandMark(size: Int = 64) {
    Box(
        modifier = Modifier
            .size(size.dp)
            .clip(RoundedCornerShape((size * 0.32f).dp))
            .background(BanBanColors.BrandGradient),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = "B·B",
            color = Color.White,
            fontWeight = FontWeight.Black,
            fontSize = (size * 0.36f).sp
        )
    }
}

@Composable
fun BanBanCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    content: @Composable () -> Unit
) {
    Card(
        modifier = modifier
            .fillMaxWidth()
            .then(if (onClick != null) Modifier.clickable { onClick() } else Modifier)
            .border(1.dp, BanBanColors.Stroke, RoundedCornerShape(20.dp)),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = BanBanColors.Surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp)
    ) {
        Column(modifier = Modifier.padding(16.dp).animateContentSize()) { content() }
    }
}

@Composable
fun SectionTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        style = MaterialTheme.typography.titleMedium,
        modifier = modifier.padding(bottom = 10.dp, top = 4.dp)
    )
}

@Composable
fun GradientButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.fillMaxWidth().height(52.dp),
        shape = RoundedCornerShape(16.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = BanBanColors.PrimaryDeep,
            contentColor = Color.White,
            disabledContainerColor = BanBanColors.SurfaceSoft,
            disabledContentColor = BanBanColors.TextSecondary
        )
    ) {
        Text(text, fontWeight = FontWeight.Bold, fontSize = 16.sp)
    }
}

@Composable
fun GhostButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    color: Color = BanBanColors.TextPrimary
) {
    Button(
        onClick = onClick,
        modifier = modifier.height(44.dp),
        shape = RoundedCornerShape(14.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = BanBanColors.SurfaceSoft,
            contentColor = color
        )
    ) {
        Text(text, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
    }
}

@Composable
fun SwitchRow(
    title: String,
    description: String? = null,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.bodyLarge)
            if (!description.isNullOrBlank()) {
                Text(description, style = MaterialTheme.typography.bodyMedium)
            }
        }
        Spacer(Modifier.width(12.dp))
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            colors = SwitchDefaults.colors(
                checkedThumbColor = Color.White,
                checkedTrackColor = BanBanColors.Primary,
                uncheckedThumbColor = BanBanColors.TextSecondary,
                uncheckedTrackColor = BanBanColors.SurfaceSoft,
                uncheckedBorderColor = BanBanColors.Stroke
            )
        )
    }
}

@Composable
fun BanBanTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    hint: String? = null,
    singleLine: Boolean = true,
    minLines: Int = 1,
    isPassword: Boolean = false
) {
    Column(modifier = modifier.fillMaxWidth()) {
        Text(label, style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(bottom = 6.dp))
        OutlinedTextField(
            value = value,
            onValueChange = onValueChange,
            placeholder = { if (hint != null) Text(hint, color = BanBanColors.TextSecondary) },
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(14.dp),
            singleLine = singleLine,
            minLines = minLines,
            visualTransformation = if (isPassword) androidx.compose.ui.text.input.PasswordVisualTransformation() else androidx.compose.ui.text.input.VisualTransformation.None,
            colors = OutlinedTextFieldDefaults.colors(
                focusedTextColor = BanBanColors.TextPrimary,
                unfocusedTextColor = BanBanColors.TextPrimary,
                focusedBorderColor = BanBanColors.Primary,
                unfocusedBorderColor = BanBanColors.Stroke,
                focusedContainerColor = BanBanColors.SurfaceRaised,
                unfocusedContainerColor = BanBanColors.SurfaceRaised,
                cursorColor = BanBanColors.Primary
            )
        )
    }
}

@Composable
fun PillChip(
    text: String,
    selected: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(50.dp))
            .background(if (selected) BanBanColors.PrimaryDeep else BanBanColors.SurfaceSoft)
            .border(1.dp, if (selected) BanBanColors.Primary else BanBanColors.Stroke, RoundedCornerShape(50.dp))
            .clickable { onClick() }
            .padding(horizontal = 14.dp, vertical = 8.dp),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text,
            color = if (selected) Color.White else BanBanColors.TextSecondary,
            fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
            fontSize = 13.sp
        )
    }
}

@Composable
fun TagChip(text: String, color: Color) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(50.dp))
            .background(color.copy(alpha = 0.16f))
            .border(1.dp, color.copy(alpha = 0.45f), RoundedCornerShape(50.dp))
            .padding(horizontal = 9.dp, vertical = 3.dp)
    ) {
        Text(text, color = color, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
fun StatTile(
    label: String,
    value: Int,
    accent: Color,
    modifier: Modifier = Modifier
) {
    BanBanCard(modifier = modifier) {
        Text("$value", fontSize = 26.sp, fontWeight = FontWeight.Black, color = accent)
        Text(label, style = MaterialTheme.typography.bodyMedium, fontSize = 12.sp)
    }
}

@Composable
fun EmptyState(text: String) {
    BanBanCard {
        Text(text, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
fun FractionBar(label: String, count: Int, max: Int, color: Color) {
    val fraction = if (max <= 0) 0f else count.toFloat() / max.toFloat()
    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(label, style = MaterialTheme.typography.bodyMedium, color = BanBanColors.TextPrimary)
            Text("$count", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.height(6.dp))
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(9.dp)
                .clip(RoundedCornerShape(50.dp))
                .background(BanBanColors.SurfaceSoft)
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(fraction.coerceIn(0f, 1f))
                    .height(9.dp)
                    .clip(RoundedCornerShape(50.dp))
                    .background(color)
            )
        }
    }
}

@Composable
fun statusLabel(statusCode: String): String {
    val resId = when (ReplyStatus.fromCode(statusCode)) {
        ReplyStatus.PENDING_APPROVAL -> R.string.status_pending
        ReplyStatus.SENT -> R.string.status_sent
        ReplyStatus.REJECTED -> R.string.status_rejected
        ReplyStatus.BLOCKED_SPAM -> R.string.status_spam
        ReplyStatus.SKIPPED_DUPLICATE -> R.string.status_duplicate
        ReplyStatus.FAILED -> R.string.status_failed
    }
    return stringResource(resId)
}

@Composable
fun statusColor(statusCode: String): Color = when (ReplyStatus.fromCode(statusCode)) {
    ReplyStatus.PENDING_APPROVAL -> BanBanColors.AccentAmber
    ReplyStatus.SENT -> BanBanColors.AccentGreen
    ReplyStatus.REJECTED -> BanBanColors.TextSecondary
    ReplyStatus.BLOCKED_SPAM -> BanBanColors.AccentRed
    ReplyStatus.SKIPPED_DUPLICATE -> BanBanColors.TextSecondary
    ReplyStatus.FAILED -> Color(0xFFFB923C)
}

@Composable
fun intentLabel(intentCode: String): String {
    val resId = when (CommentIntent.fromCode(intentCode)) {
        CommentIntent.PRICE_INQUIRY -> R.string.intent_price
        CommentIntent.ORDER_PURCHASE -> R.string.intent_order
        CommentIntent.SHIPPING_QUESTION -> R.string.intent_shipping
        CommentIntent.AVAILABILITY -> R.string.intent_availability
        CommentIntent.PRODUCT_QUESTION -> R.string.intent_product
        CommentIntent.COMPLIMENT -> R.string.intent_compliment
        CommentIntent.GREETING -> R.string.intent_greeting
        CommentIntent.THANKS -> R.string.intent_thanks
        CommentIntent.NEGATIVE -> R.string.intent_negative
        CommentIntent.SPAM -> R.string.intent_spam
        CommentIntent.GENERAL_QUESTION -> R.string.intent_question
        CommentIntent.ENGAGEMENT -> R.string.intent_engagement
        CommentIntent.OTHER -> R.string.intent_other
    }
    return stringResource(resId)
}

@Composable
fun languageLabel(languageCode: String): String {
    val resId = when (languageCode) {
        "fr" -> R.string.lang_fr
        "ar" -> R.string.lang_ar
        "darija" -> R.string.lang_darija
        else -> R.string.lang_en
    }
    return stringResource(resId)
}

@Composable
fun platformLabel(platformCode: String): String = when (platformCode) {
    "instagram" -> "Instagram"
    "facebook" -> "Facebook"
    else -> stringResource(R.string.source_manual)
}

@Composable
fun ReplyRecordCard(
    record: ReplyRecordEntity,
    showActions: Boolean = true,
    onApprove: () -> Unit = {},
    onReject: () -> Unit = {},
    onDelete: () -> Unit = {},
    onCopy: (String) -> Unit = {},
    onEdit: () -> Unit = {}
) {
    BanBanCard {
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
            TagChip(platformLabel(record.platform), BanBanColors.Primary)
            TagChip(intentLabel(record.intent), BanBanColors.AccentPink)
            TagChip(languageLabel(record.language), BanBanColors.TextSecondary)
            if (record.viaKeywordRule) {
                TagChip(stringResource(R.string.via_keyword), BanBanColors.AccentAmber)
            }
        }
        Spacer(Modifier.height(10.dp))
        if (record.author.isNotBlank()) {
            Text(record.author, style = MaterialTheme.typography.labelLarge, fontSize = 13.sp)
        }
        Text(record.commentText, style = MaterialTheme.typography.bodyLarge, fontSize = 15.sp)
        if (record.replyText.isNotBlank()) {
            Spacer(Modifier.height(8.dp))
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(BanBanColors.SurfaceRaised)
                    .padding(12.dp)
            ) {
                Text(record.replyText, style = MaterialTheme.typography.bodyMedium, color = BanBanColors.TextPrimary)
            }
        }
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            TagChip(statusLabel(record.status), statusColor(record.status))
            Spacer(Modifier.weight(1f))
            if (record.replyText.isNotBlank()) {
                Text(
                    stringResource(R.string.copy),
                    color = BanBanColors.Primary,
                    fontWeight = FontWeight.Bold,
                    fontSize = 13.sp,
                    modifier = Modifier.clickable { onCopy(record.replyText) }.padding(horizontal = 8.dp, vertical = 6.dp)
                )
            }
            if (showActions) {
                if (record.status == ReplyStatus.PENDING_APPROVAL.code) {
                    Text(
                        stringResource(R.string.edit_reply),
                        color = BanBanColors.TextSecondary,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 13.sp,
                        modifier = Modifier.clickable { onEdit() }.padding(horizontal = 8.dp, vertical = 6.dp)
                    )
                    Text(
                        stringResource(R.string.reject),
                        color = BanBanColors.AccentRed,
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        modifier = Modifier.clickable { onReject() }.padding(horizontal = 8.dp, vertical = 6.dp)
                    )
                    Text(
                        stringResource(R.string.approve),
                        color = BanBanColors.AccentGreen,
                        fontWeight = FontWeight.Black,
                        fontSize = 13.sp,
                        modifier = Modifier.clickable { onApprove() }.padding(horizontal = 8.dp, vertical = 6.dp)
                    )
                } else {
                    Text(
                        stringResource(R.string.delete),
                        color = BanBanColors.AccentRed,
                        fontSize = 13.sp,
                        modifier = Modifier.clickable { onDelete() }.padding(horizontal = 8.dp, vertical = 6.dp)
                    )
                }
            }
        }
    }
}


@Composable
fun EditReplyDialog(
    initialText: String,
    onDismiss: () -> Unit,
    onSave: (String) -> Unit
) {
    var draft by remember { mutableStateOf(initialText) }
    androidx.compose.material3.AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = BanBanColors.SurfaceRaised,
        title = { Text(stringResource(R.string.edit_reply), color = BanBanColors.TextPrimary) },
        text = {
            BanBanTextField(
                value = draft,
                onValueChange = { draft = it },
                label = stringResource(R.string.reply_label),
                singleLine = false,
                minLines = 3
            )
        },
        confirmButton = {
            Text(
                stringResource(R.string.save),
                color = BanBanColors.Primary,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.clickable { onSave(draft) }.padding(8.dp)
            )
        },
        dismissButton = {
            Text(
                stringResource(R.string.cancel),
                color = BanBanColors.TextSecondary,
                modifier = Modifier.clickable { onDismiss() }.padding(8.dp)
            )
        }
    )
}
