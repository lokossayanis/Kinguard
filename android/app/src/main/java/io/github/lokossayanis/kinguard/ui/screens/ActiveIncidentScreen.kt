package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.emergency.ActiveIncident
import io.github.lokossayanis.kinguard.emergency.IncidentState
import io.github.lokossayanis.kinguard.emergency.ReporterRole
import kotlinx.coroutines.delay
import java.text.DateFormat
import java.util.Date

/**
 * The incident this phone reported (#69): where the response stands, the unit and its ETA.
 * Refreshes every 15 s while on screen. Closing it does not cancel an alert that was sent;
 * one still waiting for the network can be cancelled.
 */
@Composable
fun ActiveIncidentScreen(
    incident: ActiveIncident,
    relativeName: String?,
    onRefresh: () -> Unit,
    onCall: () -> Unit,
    locationAllowed: Boolean,
    onAllowLocation: () -> Unit,
    onShare: (Boolean) -> Unit,
    onClose: () -> Unit,
    onBack: () -> Unit,
) {
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(incident.incidentId) {
        while (true) {
            onRefresh()
            now = System.currentTimeMillis()
            delay(REFRESH_MS)
        }
    }
    var confirmClose by rememberSaveable { mutableStateOf(false) }
    val time = remember { DateFormat.getTimeInstance(DateFormat.SHORT) }

    Scaffold(topBar = { KinGuardTopBar(title = stringResource(R.string.active_title), onBack = onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Icon(painterResource(incident.type.iconRes()), contentDescription = null, tint = MaterialTheme.colorScheme.error, modifier = Modifier.size(32.dp))
                    Text(stringResource(incident.type.labelRes()), style = MaterialTheme.typography.headlineSmall)
                }
                if (!incident.delivered) {
                    Text(
                        stringResource(if (incident.failed) R.string.active_failed else R.string.active_queued),
                        color = if (incident.failed) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.tertiary,
                        style = MaterialTheme.typography.bodyLarge,
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
                // Nothing reached the server yet: no "received", no ticked step.
                if (incident.delivered) StateCard(incident)
                if (!incident.failed) StepList(incident.state, delivered = incident.delivered)
                incident.unitName?.let { Text(stringResource(R.string.active_unit, it), style = MaterialTheme.typography.titleMedium) }
                incident.etaMs?.let { eta ->
                    if (incident.state == IncidentState.ASSIGNED || incident.state == IncidentState.EN_ROUTE) {
                        val wait = ((eta - now) / 1000).coerceAtLeast(0)
                        Text(
                            stringResource(R.string.active_eta, time.format(Date(eta)), formatWait(wait)),
                            style = MaterialTheme.typography.titleMedium,
                        )
                    }
                }
                if (incident.delivered && incident.confirmations > 1) {
                    Text(pluralStringResource(R.plurals.active_witnesses, incident.confirmations, incident.confirmations), style = MaterialTheme.typography.bodyLarge)
                }
                if (incident.delivered) {
                    Text(
                        stringResource(R.string.active_sent, time.format(Date(incident.sentAtMs))),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                // Nothing reaches responders before the alert itself: no promise until then.
                if (incident.delivered && incident.isRunning && incident.role == ReporterRole.VICTIM) {
                    SharingRow(incident.isSharing, locationAllowed, onAllowLocation, onShare)
                }
                if (relativeName != null && incident.delivered && incident.isRunning && incident.role == ReporterRole.VICTIM) {
                    Text(stringResource(R.string.active_relative, relativeName), style = MaterialTheme.typography.bodyMedium)
                }
                Button(onClick = onCall, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Text(stringResource(R.string.report_call))
                }
                // Nothing to confirm once it is over, or if it never left.
                OutlinedButton(
                    onClick = { if (incident.isRunning) confirmClose = true else onClose() },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                ) {
                    Text(
                        stringResource(
                            when {
                                !incident.isRunning -> R.string.active_close
                                incident.delivered -> R.string.active_safe
                                else -> R.string.active_cancel
                            },
                        ),
                    )
                }
            }
        }
    }
    if (confirmClose) {
        AlertDialog(
            onDismissRequest = { confirmClose = false },
            title = { Text(stringResource(if (incident.delivered) R.string.active_safe_confirm_title else R.string.active_cancel_title)) },
            text = { Text(stringResource(if (incident.delivered) R.string.active_safe_confirm_body else R.string.active_cancel_body)) },
            confirmButton = {
                TextButton(onClick = {
                    confirmClose = false
                    onClose()
                }) { Text(stringResource(if (incident.delivered) R.string.action_confirm else R.string.active_cancel)) }
            },
            dismissButton = {
                TextButton(onClick = { confirmClose = false }) {
                    Text(stringResource(if (incident.delivered) R.string.action_cancel else R.string.active_cancel_keep))
                }
            },
        )
    }
}

/** Whether responders follow this person, and the switch: also in the notification. */
@Composable
private fun SharingRow(sharing: Boolean, locationAllowed: Boolean, onAllow: () -> Unit, onShare: (Boolean) -> Unit) {
    val (text, button) = when {
        !locationAllowed -> R.string.active_sharing_ask to R.string.report_allow
        sharing -> R.string.active_sharing_on to R.string.active_sharing_stop
        else -> R.string.active_sharing_off to R.string.active_sharing_start
    }
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Icon(painterResource(R.drawable.ic_place), contentDescription = null, tint = MaterialTheme.colorScheme.primary)
        Column {
            Text(stringResource(text), style = MaterialTheme.typography.bodyLarge)
            TextButton(
                onClick = { if (locationAllowed) onShare(!sharing) else onAllow() },
                contentPadding = PaddingValues(0.dp),
                modifier = Modifier.heightIn(min = 48.dp),
            ) { Text(stringResource(button)) }
        }
    }
}

@Composable
private fun StateCard(incident: ActiveIncident) {
    val urgent = incident.state.isOpen
    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (urgent) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
            contentColor = if (urgent) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurfaceVariant,
        ),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Text(
            stringResource(incident.state.messageRes()),
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.padding(16.dp).semantics { liveRegion = LiveRegionMode.Polite },
        )
    }
}

/** The steps of the response, done ones ticked: a person can see how far along it is. */
@Composable
private fun StepList(state: IncidentState, delivered: Boolean) {
    if (!state.isOpen) return
    val steps = listOf(IncidentState.REPORTED, IncidentState.CONFIRMED, IncidentState.ASSIGNED, IncidentState.EN_ROUTE, IncidentState.ARRIVED)
    val reached = if (delivered) steps.indexOf(state) else -1
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        steps.forEachIndexed { i, step ->
            val done = i <= reached
            Text(
                (if (done) "✓  " else "○  ") + stringResource(step.stepRes()),
                style = MaterialTheme.typography.bodyLarge,
                color = if (done) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

private fun IncidentState.stepRes(): Int = when (this) {
    IncidentState.REPORTED -> R.string.step_reported
    IncidentState.CONFIRMED -> R.string.step_confirmed
    IncidentState.ASSIGNED -> R.string.step_assigned
    IncidentState.EN_ROUTE -> R.string.step_en_route
    IncidentState.ARRIVED -> R.string.step_arrived
    IncidentState.CLOSED, IncidentState.DISMISSED -> R.string.step_arrived
}

private const val REFRESH_MS = 15_000L
