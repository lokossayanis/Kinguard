package io.github.lokossayanis.kinguard.ui.screens

import android.text.format.DateUtils
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.capture.MonitoredApp
import io.github.lokossayanis.kinguard.data.queue.ActivityRow
import io.github.lokossayanis.kinguard.data.queue.ItemStatus
import io.github.lokossayanis.kinguard.ui.UiState

enum class ProtectionStatus { PROTECTING, PAUSED, NEEDS_ACCESS }

fun UiState.protectionStatus(): ProtectionStatus = when {
    !notificationAccess -> ProtectionStatus.NEEDS_ACCESS
    settings.paused -> ProtectionStatus.PAUSED
    else -> ProtectionStatus.PROTECTING
}

@Composable
fun HomeScreen(
    state: UiState,
    onOpenAccess: () -> Unit,
    onResume: () -> Unit,
    onCheckMessage: () -> Unit,
    onOpenSettings: () -> Unit,
) {
    Scaffold(
        topBar = {
            KinGuardTopBar(title = stringResource(R.string.app_name)) {
                IconButton(onClick = onOpenSettings) {
                    Icon(painterResource(R.drawable.ic_settings), contentDescription = stringResource(R.string.home_settings))
                }
            }
        },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                StatusSection(state, onOpenAccess, onResume)
                Facts(state)
                TrustedPersonRow(state, onOpenSettings)
                Button(onClick = onCheckMessage, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Text(stringResource(R.string.home_check_message))
                }
                SectionHeader(stringResource(R.string.home_activity))
                ActivityList(state.recent)
            }
        }
    }
}

@Composable
private fun StatusSection(state: UiState, onOpenAccess: () -> Unit, onResume: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    when (state.protectionStatus()) {
        ProtectionStatus.PROTECTING -> StatusCard(
            icon = R.drawable.ic_shield_check,
            title = stringResource(R.string.status_protecting_title),
            body = stringResource(R.string.status_protecting_body),
            container = colors.primaryContainer,
            onContainer = colors.onPrimaryContainer,
        )
        ProtectionStatus.PAUSED -> StatusCard(
            icon = R.drawable.ic_shield_pause,
            title = stringResource(R.string.status_paused_title),
            body = stringResource(R.string.status_paused_body),
            container = colors.tertiaryContainer,
            onContainer = colors.onTertiaryContainer,
        ) {
            Button(
                onClick = onResume,
                colors = ButtonDefaults.buttonColors(containerColor = colors.tertiary, contentColor = colors.onTertiary),
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            ) { Text(stringResource(R.string.status_resume)) }
        }
        ProtectionStatus.NEEDS_ACCESS -> StatusCard(
            icon = R.drawable.ic_shield_alert,
            title = stringResource(R.string.status_permission_title),
            body = stringResource(R.string.status_permission_body),
            container = colors.errorContainer,
            onContainer = colors.onErrorContainer,
        ) {
            Button(
                onClick = onOpenAccess,
                colors = ButtonDefaults.buttonColors(containerColor = colors.error, contentColor = colors.onError),
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            ) { Text(stringResource(R.string.status_permission_button)) }
        }
    }
}

@Composable
private fun Facts(state: UiState) {
    val watched = MonitoredApp.entries.filter { state.settings.isEnabled(it) }.joinToString(", ") { it.displayName }
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(
            stringResource(R.string.status_watching, watched.ifEmpty { stringResource(R.string.status_watching_none) }),
            style = MaterialTheme.typography.bodyLarge,
        )
        Text(
            stringResource(R.string.status_last_checked, relativeTime(state.settings.lastSentAt) ?: stringResource(R.string.status_never)),
            style = MaterialTheme.typography.bodyLarge,
        )
        if (state.pendingCount > 0) {
            Text(
                pluralStringResource(R.plurals.status_pending, state.pendingCount, state.pendingCount),
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.tertiary,
            )
        }
        state.pairing?.accountName?.let {
            Text(stringResource(R.string.status_account, it), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun TrustedPersonRow(state: UiState, onOpenSettings: () -> Unit) {
    val person = state.settings.trustedPerson
    if (person != null) {
        Text(stringResource(R.string.home_trusted, person.name), style = MaterialTheme.typography.bodyLarge)
    } else {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(stringResource(R.string.home_trusted_missing), style = MaterialTheme.typography.bodyLarge)
            OutlinedButton(onClick = onOpenSettings, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                Text(stringResource(R.string.home_trusted_add))
            }
        }
    }
}

@Composable
private fun ActivityList(rows: List<ActivityRow>) {
    if (rows.isEmpty()) {
        Text(stringResource(R.string.home_activity_empty), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        return
    }
    Column {
        rows.forEachIndexed { index, row ->
            if (index > 0) HorizontalDivider()
            Row(
                Modifier.fillMaxWidth().padding(vertical = 12.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f)) {
                    Text(channelLabel(row.channel), style = MaterialTheme.typography.bodyLarge)
                    Text(
                        relativeTime(row.capturedAt).orEmpty(),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                val (label, color) = when (row.status) {
                    ItemStatus.SENT -> stringResource(R.string.activity_sent) to MaterialTheme.colorScheme.primary
                    ItemStatus.REJECTED -> stringResource(R.string.activity_rejected) to MaterialTheme.colorScheme.error
                    else -> stringResource(R.string.activity_pending) to MaterialTheme.colorScheme.tertiary
                }
                Text(label, style = MaterialTheme.typography.labelLarge, color = color)
            }
        }
    }
}

@Composable
private fun channelLabel(channel: String): String =
    if (channel == MonitoredApp.MANUAL_CHANNEL) stringResource(R.string.channel_manual)
    else MonitoredApp.entries.firstOrNull { it.channel == channel }?.displayName ?: channel

@Composable
private fun relativeTime(at: Long?): String? {
    at ?: return null
    return DateUtils.getRelativeTimeSpanString(at, System.currentTimeMillis(), DateUtils.MINUTE_IN_MILLIS).toString()
}
