package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.emergency.IncidentType
import io.github.lokossayanis.kinguard.emergency.ReporterRole
import io.github.lokossayanis.kinguard.emergency.SavedPlace
import io.github.lokossayanis.kinguard.ui.FixState
import io.github.lokossayanis.kinguard.ui.ReportError
import io.github.lokossayanis.kinguard.ui.ReportForm

/**
 * SOS or "I'm a witness" (#69): type, position (live fix with its accuracy, or a saved
 * place), optional landmark, send. The position search starts when the screen opens.
 */
@Composable
fun ReportScreen(
    form: ReportForm,
    places: List<SavedPlace>,
    onType: (IncidentType) -> Unit,
    onPlace: (String) -> Unit,
    onLandmark: (String) -> Unit,
    onAllowLocation: () -> Unit,
    onRetryLocation: () -> Unit,
    onSend: () -> Unit,
    onCall: () -> Unit,
    onBack: () -> Unit,
) {
    val title = stringResource(if (form.role == ReporterRole.VICTIM) R.string.report_title_sos else R.string.report_title_witness)
    Scaffold(
        topBar = { KinGuardTopBar(title = title, onBack = onBack) },
        // Send stays on screen whatever the phone size: no scrolling to reach it in an emergency.
        bottomBar = {
            Surface(tonalElevation = 3.dp, shadowElevation = 8.dp) {
                Box(Modifier.fillMaxWidth().navigationBarsPadding().imePadding(), contentAlignment = Alignment.Center) {
                    Column(Modifier.content().padding(horizontal = 20.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        form.error?.let { error ->
                            Text(
                                stringResource(
                                    when (error) {
                                        ReportError.NO_POSITION -> R.string.report_error_position
                                        ReportError.REJECTED -> R.string.report_error_rejected
                                        ReportError.NOT_PAIRED -> R.string.report_error_paired
                                    },
                                ),
                                color = MaterialTheme.colorScheme.error,
                                style = MaterialTheme.typography.bodyLarge,
                                modifier = Modifier.semantics { liveRegion = LiveRegionMode.Assertive },
                            )
                        }

                        val hasPosition = form.fix is FixState.Found || form.placeId != null
                        Button(
                            onClick = onSend,
                            enabled = form.type != null && hasPosition && !form.sending,
                            colors = ButtonDefaults.buttonColors(
                                containerColor = MaterialTheme.colorScheme.error,
                                contentColor = MaterialTheme.colorScheme.onError,
                            ),
                            modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp),
                        ) {
                            if (form.sending) {
                                CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onError)
                            } else {
                                Text(stringResource(R.string.report_send), style = MaterialTheme.typography.titleLarge)
                            }
                        }
                    }
                }
            }
        },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                SectionHeader(stringResource(R.string.report_what))
                TypeGrid(selected = form.type, onType = onType)

                SectionHeader(stringResource(R.string.report_where))
                PositionStatus(form, places, onAllowLocation, onRetryLocation)
                PlacePicker(places, form.placeId, onPlace)

                OutlinedTextField(
                    value = form.landmark,
                    onValueChange = onLandmark,
                    label = { Text(stringResource(R.string.report_landmark)) },
                    placeholder = { Text(stringResource(R.string.report_landmark_hint)) },
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences, imeAction = ImeAction.Done),
                    modifier = Modifier.fillMaxWidth(),
                )

                TextButton(onClick = onCall, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                    Text(stringResource(R.string.report_call))
                }
            }
        }
    }
}

@Composable
private fun TypeGrid(selected: IncidentType?, onType: (IncidentType) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        IncidentType.entries.chunked(2).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                row.forEach { type ->
                    val on = type == selected
                    OutlinedCard(
                        border = BorderStroke(if (on) 3.dp else 1.dp, if (on) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.outline),
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 96.dp)
                            .selectable(selected = on, role = Role.RadioButton, onClick = { onType(type) }),
                    ) {
                        Column(
                            Modifier.fillMaxWidth().padding(12.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Icon(painterResource(type.iconRes()), contentDescription = null, tint = MaterialTheme.colorScheme.error, modifier = Modifier.size(32.dp))
                            Text(stringResource(type.labelRes()), style = MaterialTheme.typography.titleSmall)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PositionStatus(form: ReportForm, places: List<SavedPlace>, onAllow: () -> Unit, onRetry: () -> Unit) {
    val place = places.firstOrNull { it.id == form.placeId }
    val live = Modifier.semantics { liveRegion = LiveRegionMode.Polite }
    if (place != null) {
        Text(stringResource(R.string.report_place_used, place.label), style = MaterialTheme.typography.bodyLarge, modifier = live)
        return
    }
    when (val fix = form.fix) {
        FixState.Idle, FixState.Locating -> Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
            Text(stringResource(R.string.report_locating), style = MaterialTheme.typography.bodyLarge, modifier = live)
        }
        is FixState.Found -> {
            Text(
                stringResource(R.string.report_located, formatDistance(fix.fix.accuracyM), stringResource(fix.fix.source.labelRes())),
                style = MaterialTheme.typography.bodyLarge,
                modifier = live,
            )
            if (fix.fix.accuracyM > IMPRECISE_M) {
                Text(stringResource(R.string.report_imprecise), color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.bodyLarge)
            }
        }
        FixState.Unavailable -> {
            Text(stringResource(R.string.report_unavailable), color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.bodyLarge, modifier = live)
            OutlinedButton(onClick = onRetry, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.report_retry)) }
        }
        FixState.NoPermission -> {
            val sos = form.role == ReporterRole.VICTIM
            Text(stringResource(if (sos) R.string.report_no_permission_sos else R.string.report_no_permission), style = MaterialTheme.typography.bodyLarge, modifier = live)
            Button(onClick = onAllow, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.report_allow)) }
        }
    }
}

@Composable
private fun PlacePicker(places: List<SavedPlace>, selectedId: String?, onPlace: (String) -> Unit) {
    Text(stringResource(R.string.report_at_place), style = MaterialTheme.typography.titleSmall)
    if (places.isEmpty()) {
        Text(stringResource(R.string.report_no_places), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        return
    }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        places.forEach { place ->
            val on = place.id == selectedId
            OutlinedCard(
                border = BorderStroke(if (on) 3.dp else 1.dp, if (on) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline),
                modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).selectable(selected = on, role = Role.RadioButton, onClick = { onPlace(place.id) }),
            ) {
                Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Icon(painterResource(R.drawable.ic_place), contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                    Column {
                        Text(place.label, style = MaterialTheme.typography.titleSmall)
                        if (place.note.isNotBlank()) {
                            Text(place.note, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}
