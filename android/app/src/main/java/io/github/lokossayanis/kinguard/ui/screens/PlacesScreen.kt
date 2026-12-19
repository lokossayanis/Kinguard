package io.github.lokossayanis.kinguard.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.emergency.SavedPlace
import io.github.lokossayanis.kinguard.ui.FixState
import io.github.lokossayanis.kinguard.ui.PlaceForm

/** My places (#69): list, add, edit, delete. The places never leave the phone outside an alert. */
@Composable
fun PlacesScreen(
    places: List<SavedPlace>,
    onAdd: () -> Unit,
    onEdit: (SavedPlace) -> Unit,
    onDelete: (SavedPlace) -> Unit,
    onBack: () -> Unit,
) {
    var deleting by rememberSaveable { mutableStateOf<String?>(null) }
    Scaffold(topBar = { KinGuardTopBar(title = stringResource(R.string.places_title), onBack = onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Text(stringResource(R.string.places_explain), style = MaterialTheme.typography.bodyLarge)
                Button(onClick = onAdd, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Text(stringResource(R.string.places_add))
                }
                if (places.isEmpty()) {
                    Text(stringResource(R.string.places_empty), color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                places.forEach { place ->
                    OutlinedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                Icon(painterResource(R.drawable.ic_place), contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                Text(place.label, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                            }
                            if (place.note.isNotBlank()) Text(place.note, style = MaterialTheme.typography.bodyMedium)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = { onEdit(place) }, modifier = Modifier.heightIn(min = 48.dp)) {
                                    Text(stringResource(R.string.places_edit))
                                }
                                TextButton(onClick = { deleting = place.id }, modifier = Modifier.heightIn(min = 48.dp)) {
                                    Text(stringResource(R.string.places_delete), color = MaterialTheme.colorScheme.error)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    places.firstOrNull { it.id == deleting }?.let { place ->
        AlertDialog(
            onDismissRequest = { deleting = null },
            title = { Text(stringResource(R.string.places_delete_title, place.label)) },
            text = { Text(stringResource(R.string.places_delete_body)) },
            confirmButton = {
                TextButton(onClick = {
                    onDelete(place)
                    deleting = null
                }) { Text(stringResource(R.string.places_delete), color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text(stringResource(R.string.action_cancel)) } },
        )
    }
}

/** Add or edit one place: a name, directions, and the position taken where the person stands. */
@Composable
fun PlaceEditScreen(
    form: PlaceForm,
    onLabel: (String) -> Unit,
    onNote: (String) -> Unit,
    onLocate: () -> Unit,
    onAllowLocation: () -> Unit,
    onSave: () -> Unit,
    onBack: () -> Unit,
) {
    val title = stringResource(if (form.id == null) R.string.place_title_new else R.string.place_title_edit)
    Scaffold(topBar = { KinGuardTopBar(title = title, onBack = onBack) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.TopCenter) {
            Column(
                Modifier.content().verticalScroll(rememberScrollState()).padding(ContentPadding),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                OutlinedTextField(
                    value = form.label,
                    onValueChange = onLabel,
                    label = { Text(stringResource(R.string.place_label)) },
                    placeholder = { Text(stringResource(R.string.place_label_hint)) },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = form.note,
                    onValueChange = onNote,
                    label = { Text(stringResource(R.string.place_note)) },
                    placeholder = { Text(stringResource(R.string.place_note_hint)) },
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                    modifier = Modifier.fillMaxWidth(),
                )
                val live = Modifier.semantics { liveRegion = LiveRegionMode.Polite }
                when (val fix = form.fix) {
                    FixState.Idle -> Unit
                    FixState.Locating -> Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                        Text(stringResource(R.string.report_locating), modifier = live)
                    }
                    is FixState.Found -> Text(stringResource(R.string.place_position_set, formatDistance(fix.fix.accuracyM)), modifier = live)
                    FixState.Unavailable -> Text(stringResource(R.string.report_unavailable), color = MaterialTheme.colorScheme.tertiary, modifier = live)
                    FixState.NoPermission -> {
                        Text(stringResource(R.string.report_no_permission), modifier = live)
                        Button(onClick = onAllowLocation, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.report_allow)) }
                    }
                }
                OutlinedButton(onClick = onLocate, enabled = form.fix != FixState.Locating, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                    Text(stringResource(R.string.place_position_here))
                }
                if (form.label.isBlank()) {
                    Text(stringResource(R.string.place_need_label), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Button(
                    onClick = onSave,
                    enabled = form.label.isNotBlank() && form.fix is FixState.Found && !form.saving,
                    modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                ) { Text(stringResource(R.string.place_save)) }
            }
        }
    }
}
