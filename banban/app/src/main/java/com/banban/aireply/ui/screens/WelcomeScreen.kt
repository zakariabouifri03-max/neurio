package com.banban.aireply.ui.screens

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.banban.aireply.R
import com.banban.aireply.ui.components.BanBanCard
import com.banban.aireply.ui.components.BrandMark
import com.banban.aireply.ui.components.GradientButton
import com.banban.aireply.ui.theme.BanBanColors

@Composable
fun WelcomeScreen(onGetStarted: () -> Unit) {
    var scale by remember { mutableFloatStateOf(0.85f) }
    val animatedScale by animateFloatAsState(scale)
    LaunchedEffect(Unit) { scale = 1f }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 22.dp, vertical = 28.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Box(
            modifier = Modifier
                .size(120.dp)
                .scale(animatedScale)
                .clip(CircleShape)
                .background(BanBanColors.BrandGradient),
            contentAlignment = Alignment.Center
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                BrandMark(size = 72)
            }
        }

        Spacer(Modifier.height(14.dp))
        Text(
            stringResource(R.string.welcome_eyebrow),
            color = BanBanColors.AccentPink,
            fontWeight = FontWeight.Bold,
            fontSize = 12.sp,
            letterSpacing = 2.sp
        )
        Spacer(Modifier.height(10.dp))
        Text(
            stringResource(R.string.welcome_title),
            style = MaterialTheme.typography.headlineMedium,
            textAlign = TextAlign.Center
        )
        Spacer(Modifier.height(12.dp))
        Text(
            stringResource(R.string.welcome_subtitle),
            style = MaterialTheme.typography.bodyMedium,
            textAlign = TextAlign.Center
        )

        Spacer(Modifier.height(22.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            PlatformBadge("Instagram", "📸", Modifier.weight(1f))
            PlatformBadge("Facebook", "f", Modifier.weight(1f))
        }

        Spacer(Modifier.height(18.dp))
        FeatureRow(
            icon = "🤖",
            title = stringResource(R.string.welcome_feature_ai_title),
            desc = stringResource(R.string.welcome_feature_ai_desc)
        )
        Spacer(Modifier.height(10.dp))
        FeatureRow(
            icon = "🔒",
            title = stringResource(R.string.welcome_feature_privacy_title),
            desc = stringResource(R.string.welcome_feature_privacy_desc)
        )
        Spacer(Modifier.height(10.dp))
        FeatureRow(
            icon = "⚡",
            title = stringResource(R.string.welcome_feature_honest_title),
            desc = stringResource(R.string.welcome_feature_honest_desc)
        )

        Spacer(Modifier.height(18.dp))
        GradientButton(text = stringResource(R.string.welcome_cta_start), onClick = onGetStarted)

        Spacer(Modifier.height(14.dp))
        Text(
            stringResource(R.string.welcome_note),
            style = MaterialTheme.typography.bodyMedium,
            fontSize = 12.sp,
            textAlign = TextAlign.Center
        )
        Spacer(Modifier.height(10.dp))
        Text(
            stringResource(R.string.privacy_note),
            color = BanBanColors.AccentGreen,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold
        )
    }
}

@Composable
private fun PlatformBadge(name: String, glyph: String, modifier: Modifier) {
    BanBanCard(modifier = modifier) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(36.dp)
                    .clip(CircleShape)
                    .background(BanBanColors.BrandGradient),
                contentAlignment = Alignment.Center
            ) {
                Text(glyph, color = Color.White, fontWeight = FontWeight.Black, fontSize = 16.sp)
            }
            Text(
                name,
                modifier = Modifier.padding(start = 10.dp),
                style = MaterialTheme.typography.titleMedium,
                fontSize = 15.sp
            )
        }
    }
}

@Composable
private fun FeatureRow(icon: String, title: String, desc: String) {
    BanBanCard(modifier = Modifier.fillMaxWidth()) {
        Row {
            Text(icon, fontSize = 24.sp, modifier = Modifier.padding(end = 14.dp))
            Column {
                Text(title, style = MaterialTheme.typography.titleMedium)
                Text(desc, style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}
