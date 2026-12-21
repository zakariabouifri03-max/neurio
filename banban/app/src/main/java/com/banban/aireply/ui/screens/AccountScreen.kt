package com.banban.aireply.ui.screens

import android.content.Intent
import android.widget.Toast
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import com.banban.aireply.R
import com.banban.aireply.ui.components.BanBanCard
import com.banban.aireply.ui.components.BanBanTextField
import com.banban.aireply.ui.components.GhostButton
import com.banban.aireply.ui.components.GradientButton
import com.banban.aireply.ui.components.SectionTitle
import com.banban.aireply.ui.components.TagChip
import com.banban.aireply.ui.theme.BanBanColors
import com.banban.aireply.viewmodel.BanBanViewModel
import java.io.File

@Composable
fun AccountScreen(viewModel: BanBanViewModel) {
    val settings by viewModel.settings.collectAsState()
    val hasPassword by viewModel.hasPassword.collectAsState()
    val context = LocalContext.current

    var currentPassword by remember { mutableStateOf("") }
    var newPassword by remember { mutableStateOf("") }
    var passwordMessage by remember { mutableStateOf<String?>(null) }
    var showClearConfirm by remember { mutableStateOf(false) }
    var showResetConfirm by remember { mutableStateOf(false) }

    fun exportData() {
        runCatching {
            val dir = File(context.cacheDir, "exports").apply { mkdirs() }
            val file = File(dir, "banban-account-export.json").apply {
                writeText(viewModel.exportJson())
            }
            val uri = FileProvider.getUriForFile(context, "com.banban.aireply.fileprovider", file)
            val intent = Intent(Intent.ACTION_SEND).apply {
                type = "application/json"
                putExtra(Intent.EXTRA_STREAM, uri)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            context.startActivity(Intent.createChooser(intent, context.getString(R.string.export_data)))
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Text(stringResource(R.string.account_title), style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(16.dp))

        SectionTitle(stringResource(R.string.account_section_profile))
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            BanBanTextField(
                value = settings.accountName,
                onValueChange = viewModel::setAccountName,
                label = stringResource(R.string.account_name)
            )
            BanBanTextField(
                value = settings.accountHandle,
                onValueChange = viewModel::setAccountHandle,
                label = stringResource(R.string.account_handle),
                hint = "@banban.shop"
            )
            BanBanTextField(
                value = settings.brandName,
                onValueChange = viewModel::setBrandName,
                label = stringResource(R.string.brand_name)
            )
        }

        Spacer(Modifier.height(20.dp))
        SectionTitle(stringResource(R.string.account_section_security))
        BanBanCard {
            Text(stringResource(R.string.password_desc), style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(10.dp))
            TagChip(
                if (hasPassword) "🔒 " + stringResource(R.string.password_set)
                else "🔓 " + stringResource(R.string.password_new),
                if (hasPassword) BanBanColors.AccentGreen else BanBanColors.TextSecondary
            )
            Spacer(Modifier.height(12.dp))
            if (hasPassword) {
                BanBanTextField(
                    value = currentPassword,
                    onValueChange = { currentPassword = it },
                    label = stringResource(R.string.password_current),
                    isPassword = true
                )
                Spacer(Modifier.height(10.dp))
            }
            BanBanTextField(
                value = newPassword,
                onValueChange = { newPassword = it },
                label = stringResource(R.string.password_new),
                isPassword = true
            )
            Spacer(Modifier.height(12.dp))
            if (passwordMessage != null) {
                Text(
                    passwordMessage!!,
                    color = BanBanColors.AccentAmber,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.padding(bottom = 8.dp)
                )
            }
            GradientButton(
                text = stringResource(R.string.password_set),
                onClick = {
                    passwordMessage = when {
                        hasPassword && !viewModel.verifyPassword(currentPassword) ->
                            context.getString(R.string.password_wrong)
                        newPassword.length < 4 ->
                            context.getString(R.string.password_too_short)
                        else -> {
                            viewModel.setPassword(newPassword)
                            newPassword = ""
                            currentPassword = ""
                            context.getString(R.string.password_saved)
                        }
                    }
                }
            )
            if (hasPassword) {
                Spacer(Modifier.height(8.dp))
                GhostButton(
                    text = stringResource(R.string.password_remove),
                    onClick = {
                        if (viewModel.verifyPassword(currentPassword)) {
                            viewModel.clearPassword()
                            passwordMessage = null
                        } else {
                            passwordMessage = context.getString(R.string.password_wrong)
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }

        Spacer(Modifier.height(20.dp))
        SectionTitle(stringResource(R.string.account_section_data))
        BanBanCard {
            GradientButton(text = stringResource(R.string.export_data), onClick = ::exportData)
            Spacer(Modifier.height(10.dp))
            GhostButton(
                text = stringResource(R.string.clear_history),
                onClick = { showClearConfirm = true },
                modifier = Modifier.fillMaxWidth(),
                color = BanBanColors.AccentAmber
            )
            Spacer(Modifier.height(8.dp))
            GhostButton(
                text = stringResource(R.string.reset_all),
                onClick = { showResetConfirm = true },
                modifier = Modifier.fillMaxWidth(),
                color = BanBanColors.AccentRed
            )
        }

        Spacer(Modifier.height(20.dp))
        SectionTitle(stringResource(R.string.about_title))
        BanBanCard {
            Text(stringResource(R.string.about_desc), style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(10.dp))
            Text(
                stringResource(R.string.privacy_note),
                color = BanBanColors.AccentGreen,
                fontWeight = FontWeight.SemiBold
            )
        }
        Spacer(Modifier.height(24.dp))
    }

    if (showClearConfirm) {
        ConfirmDialog(
            message = stringResource(R.string.clear_history_confirm),
            onDismiss = { showClearConfirm = false },
            onConfirm = {
                viewModel.clearHistory()
                showClearConfirm = false
                Toast.makeText(context, context.getString(R.string.cleared_done), Toast.LENGTH_SHORT).show()
            }
        )
    }
    if (showResetConfirm) {
        ConfirmDialog(
            message = stringResource(R.string.reset_all_confirm),
            onDismiss = { showResetConfirm = false },
            onConfirm = {
                viewModel.resetAll()
                showResetConfirm = false
                Toast.makeText(context, context.getString(R.string.cleared_done), Toast.LENGTH_SHORT).show()
            }
        )
    }
}

@Composable
private fun ConfirmDialog(message: String, onDismiss: () -> Unit, onConfirm: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = BanBanColors.SurfaceRaised,
        title = { Text(message, color = BanBanColors.TextPrimary) },
        confirmButton = {
            GhostButton(text = stringResource(R.string.delete), onClick = onConfirm)
        },
        dismissButton = {
            GhostButton(text = stringResource(R.string.cancel), onClick = onDismiss)
        }
    )
}
