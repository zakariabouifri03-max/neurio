package com.banban.aireply

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.banban.aireply.ai.Platform
import com.banban.aireply.ui.screens.AccountScreen
import com.banban.aireply.ui.screens.AiSettingsScreen
import com.banban.aireply.ui.screens.AnalyticsScreen
import com.banban.aireply.ui.screens.AutoReplySettingsScreen
import com.banban.aireply.ui.screens.DashboardScreen
import com.banban.aireply.ui.screens.HistoryScreen
import com.banban.aireply.ui.screens.PlatformScreen
import com.banban.aireply.ui.screens.WelcomeScreen
import com.banban.aireply.ui.theme.BanBanColors
import com.banban.aireply.ui.theme.BanBanTheme
import com.banban.aireply.viewmodel.BanBanViewModel

object Routes {
    const val WELCOME = "welcome"
    const val DASHBOARD = "dashboard"
    const val INSTAGRAM = "instagram"
    const val FACEBOOK = "facebook"
    const val AI_SETTINGS = "ai_settings"
    const val HISTORY = "history"
    const val ANALYTICS = "analytics"
    const val AUTO_REPLY = "autoreply"
    const val ACCOUNT = "account"
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            BanBanTheme {
                BanBanApp()
            }
        }
    }
}

private data class Tab(
    val route: String,
    val labelRes: Int,
    val glyph: String
)

@Composable
private fun BanBanApp() {
    val navController = rememberNavController()
    val viewModel: BanBanViewModel = viewModel()
    val welcomeSeen by viewModel.welcomeSeen.collectAsState()
    val backStack by navController.currentBackStackEntryAsState()
    val currentRoute = backStack?.destination?.route

    val tabs = listOf(
        Tab(Routes.DASHBOARD, R.string.nav_home, "⌂"),
        Tab(Routes.INSTAGRAM, R.string.nav_instagram, "◎"),
        Tab(Routes.FACEBOOK, R.string.nav_facebook, "f"),
        Tab(Routes.AI_SETTINGS, R.string.nav_ai, "✦"),
        Tab(Routes.HISTORY, R.string.nav_history, "☰")
    )
    val showBar = currentRoute != null && currentRoute != Routes.WELCOME

    Scaffold(
        containerColor = BanBanColors.Background,
        bottomBar = {
            if (showBar) {
                NavigationBar(containerColor = BanBanColors.Surface) {
                    tabs.forEach { tab ->
                        val selected = currentRoute == tab.route
                        NavigationBarItem(
                            selected = selected,
                            onClick = {
                                navController.navigate(tab.route) {
                                    popUpTo(navController.graph.findStartDestination().id) {
                                        saveState = true
                                    }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = {
                                Text(
                                    tab.glyph,
                                    color = if (selected) Color.White else BanBanColors.TextSecondary,
                                    style = MaterialTheme.typography.titleMedium
                                )
                            },
                            label = {
                                Text(
                                    stringResource(tab.labelRes),
                                    color = if (selected) Color.White else BanBanColors.TextSecondary
                                )
                            },
                            colors = NavigationBarItemDefaults.colors(
                                indicatorColor = BanBanColors.PrimaryDeep,
                                selectedIconColor = Color.White,
                                unselectedIconColor = BanBanColors.TextSecondary,
                                selectedTextColor = Color.White,
                                unselectedTextColor = BanBanColors.TextSecondary
                            )
                        )
                    }
                }
            }
        }
    ) { padding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(BanBanColors.Background)
                .padding(padding)
        ) {
            NavHost(
                navController = navController,
                startDestination = if (welcomeSeen) Routes.DASHBOARD else Routes.WELCOME
            ) {
                composable(Routes.WELCOME) {
                    WelcomeScreen(
                        onGetStarted = {
                            viewModel.markWelcomeSeen()
                            navController.navigate(Routes.DASHBOARD) {
                                popUpTo(Routes.WELCOME) { inclusive = true }
                            }
                        }
                    )
                }
                composable(Routes.DASHBOARD) {
                    DashboardScreen(
                        viewModel = viewModel,
                        onOpenAnalytics = { navController.navigate(Routes.ANALYTICS) },
                        onOpenAutoReply = { navController.navigate(Routes.AUTO_REPLY) },
                        onOpenAccount = { navController.navigate(Routes.ACCOUNT) }
                    )
                }
                composable(Routes.INSTAGRAM) {
                    PlatformScreen(platform = Platform.INSTAGRAM, viewModel = viewModel)
                }
                composable(Routes.FACEBOOK) {
                    PlatformScreen(platform = Platform.FACEBOOK, viewModel = viewModel)
                }
                composable(Routes.AI_SETTINGS) {
                    AiSettingsScreen(viewModel = viewModel)
                }
                composable(Routes.HISTORY) {
                    HistoryScreen(viewModel = viewModel)
                }
                composable(Routes.ANALYTICS) {
                    AnalyticsScreen(viewModel = viewModel)
                }
                composable(Routes.AUTO_REPLY) {
                    AutoReplySettingsScreen(viewModel = viewModel)
                }
                composable(Routes.ACCOUNT) {
                    AccountScreen(viewModel = viewModel)
                }
            }
        }
    }
}

