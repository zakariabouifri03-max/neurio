package com.banban.aireply.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.Typography
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

object BanBanColors {
    val Background = Color(0xFF07050D)
    val Surface = Color(0xFF120C22)
    val SurfaceRaised = Color(0xFF1A1230)
    val SurfaceSoft = Color(0xFF241845)
    val Primary = Color(0xFF8B5CF6)
    val PrimaryDeep = Color(0xFF6D28D9)
    val AccentPink = Color(0xFFEC4899)
    val AccentAmber = Color(0xFFF59E0B)
    val AccentGreen = Color(0xFF34D399)
    val AccentRed = Color(0xFFF87171)
    val TextPrimary = Color(0xFFF6F1FF)
    val TextSecondary = Color(0xFFB9AED6)
    val Stroke = Color(0xFF2E2154)

    val BrandGradient = Brush.linearGradient(
        listOf(Color(0xFF7C3AED), Color(0xFF8B5CF6), Color(0xFFEC4899))
    )
    val CardGlow = Brush.linearGradient(
        listOf(Color(0xFF2A1654), Color(0xFF170D2E))
    )
}

private val DarkScheme = darkColorScheme(
    primary = BanBanColors.Primary,
    onPrimary = Color.White,
    secondary = BanBanColors.AccentPink,
    onSecondary = Color.White,
    tertiary = BanBanColors.AccentAmber,
    background = BanBanColors.Background,
    onBackground = BanBanColors.TextPrimary,
    surface = BanBanColors.Surface,
    onSurface = BanBanColors.TextPrimary,
    surfaceVariant = BanBanColors.SurfaceRaised,
    onSurfaceVariant = BanBanColors.TextSecondary,
    outline = BanBanColors.Stroke,
    error = BanBanColors.AccentRed
)

private val BanBanTypography = Typography(
    headlineMedium = TextStyle(
        fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.Bold,
        fontSize = 28.sp, lineHeight = 34.sp, color = BanBanColors.TextPrimary
    ),
    titleLarge = TextStyle(
        fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.Bold,
        fontSize = 22.sp, lineHeight = 27.sp, color = BanBanColors.TextPrimary
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.SemiBold,
        fontSize = 17.sp, lineHeight = 22.sp, color = BanBanColors.TextPrimary
    ),
    bodyLarge = TextStyle(
        fontFamily = FontFamily.SansSerif, fontSize = 16.sp, lineHeight = 23.sp,
        color = BanBanColors.TextPrimary
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif, fontSize = 14.sp, lineHeight = 20.sp,
        color = BanBanColors.TextSecondary
    ),
    labelLarge = TextStyle(
        fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.SemiBold,
        fontSize = 14.sp, color = BanBanColors.TextPrimary
    )
)

private val BanBanShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(24.dp),
    extraLarge = RoundedCornerShape(32.dp)
)

@Composable
fun BanBanTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    // BanBan is dark-first by design (black + purple premium palette).
    // Even in light system mode we keep the brand dark theme for consistency.
    MaterialTheme(
        colorScheme = DarkScheme,
        typography = BanBanTypography,
        shapes = BanBanShapes,
        content = content
    )
}
